"""Participant-aware evaluation of explicit numeric features; no persistence/web."""

import hashlib
import math
import re
import warnings

from neurosignal_lab.domain import ScientificError

import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score,balanced_accuracy_score,confusion_matrix,f1_score,precision_score,recall_score,roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def participant_assignment(participants,seed="neurosignal-primary-20261007",test_fraction=.2):
    """Stable hash ordering avoids platform RNG variation; no data/scores used."""
    participants=list(participants)
    if (len(set(participants))!=len(participants) or len(participants)<10
            or not {"S001","S002"}<=set(participants)
            or any(not re.fullmatch(r"S\d{3}",p) for p in participants)
            or not 0<test_fraction<.5):
        raise ScientificError("Invalid or insufficient eligible participant set for the initial protocol.")
    candidates=[p for p in participants if p not in {"S001","S002"}]
    candidates.sort(key=lambda p:hashlib.sha256(f"{seed}:{p}".encode()).hexdigest())
    test=sorted(candidates[:math.ceil(len(participants)*test_fraction)])
    return {"development":sorted(set(participants)-set(test)),"final_test":test,
            "algorithm":"sha256(seed:participant), ascending; exclude S001/S002 from test candidates",
            "seed":seed,"target_test_fraction":test_fraction}


def validate_features(X,manifest,names):
    X=np.asarray(X,dtype=float)
    if (X.ndim!=2 or X.shape!=(len(manifest),len(names)) or not len(manifest)
            or not names or len(set(names))!=len(names) or not np.isfinite(X).all()):
        raise ScientificError("Invalid feature matrix or column identity.")
    # This evaluator deliberately accepts only the defined log-power family.
    # Labels, IDs, paths and other arbitrary metadata columns are rejected.
    pattern=r"[^:]+:log10_power_V2:[A-Za-z][A-Za-z0-9_]*"
    if any(not re.fullmatch(pattern,name) for name in names):
        raise ScientificError("Unapproved predictive feature column; metadata must stay outside X.")
    if len({s["sample_id"] for s in manifest})!=len(manifest):
        raise ScientificError("Duplicate sample identity.")
    sources={}
    intervals={}
    for s in manifest:
        if not re.fullmatch(r"S\d{3}",s["participant_id"]) or s["label"] not in (0,1):
            raise ScientificError("Missing participant or invalid target.")
        if s["original_description"]!={0:"T1",1:"T2"}[s["label"]] or s["acquisition_run_id"] not in {"04","08","12"}:
            raise ScientificError("Target differs from its approved source annotation semantics.")
        key=s["source_sha256"]
        owner=(s["participant_id"],s["acquisition_run_id"])
        if key in sources and sources[key]!=owner:
            raise ScientificError("Duplicate content claims conflicting participant/run identities.")
        sources[key]=owner
        first,last=s["first_sample"],s["stop_sample_exclusive"]
        if type(first) is not int or type(last) is not int or not 0<=first<last:
            raise ScientificError("Invalid sample interval.")
        intervals.setdefault(key,[]).append((first,last))
    for spans in intervals.values():
        spans.sort()
        if any(b[0]<a[1] for a,b in zip(spans,spans[1:])):
            raise ScientificError("Duplicate or overlapping samples are not permitted in this event-level protocol.")
    y=np.asarray([s["label"] for s in manifest],dtype=int)
    groups=np.asarray([s["participant_id"] for s in manifest])
    for group in np.unique(groups):
        if set(y[groups==group])!={0,1}:
            raise ScientificError("Each participant needs both target classes for the primary participant metric.")
    return X,y,groups


def validate_boundary(train,test,groups,manifest):
    train=np.asarray(train,dtype=int);test=np.asarray(test,dtype=int)
    if (not len(train) or not len(test) or len(set(train))!=len(train) or len(set(test))!=len(test)
            or np.any(train<0) or np.any(test<0) or np.any(train>=len(groups)) or np.any(test>=len(groups))
            or set(train)&set(test) or set(groups[train])&set(groups[test])):
        raise ScientificError("Invalid or participant-overlapping evaluation boundary.")
    for field in ("sample_id","source_sha256"):
        if {manifest[i][field] for i in train}&{manifest[i][field] for i in test}:
            raise ScientificError("Duplicate samples/content cross an evaluation boundary.")


def classification_metrics(y,prediction,probability,groups):
    participant={str(g):float(balanced_accuracy_score(y[groups==g],prediction[groups==g])) for g in np.unique(groups)}
    scores=np.asarray(list(participant.values()))
    return {"participant_mean_balanced_accuracy":float(scores.mean()),
            "participant_sd_balanced_accuracy":float(scores.std(ddof=1)) if len(scores)>1 else None,
            "participant_balanced_accuracy":participant,
            "pooled_balanced_accuracy":float(balanced_accuracy_score(y,prediction)),
            "accuracy":float(accuracy_score(y,prediction)),"precision_right":float(precision_score(y,prediction,zero_division=0)),
            "recall_right":float(recall_score(y,prediction,zero_division=0)),"f1_right":float(f1_score(y,prediction,zero_division=0)),
            "roc_auc_right":float(roc_auc_score(y,probability)),"confusion_matrix_left_right":confusion_matrix(y,prediction,labels=[0,1]).tolist()}


def fit_partition(X,manifest,names,train,test,seed=20261007,C=1.0):
    X,y,groups=validate_features(X,manifest,names)
    train=np.asarray(train,dtype=int);test=np.asarray(test,dtype=int)
    validate_boundary(train,test,groups,manifest)
    if not math.isfinite(C) or C<=0:
        raise ScientificError("Logistic Regression C must be positive and finite.")
    models={"dummy_prior":DummyClassifier(strategy="prior"),
            "logistic_regression":Pipeline([("scale",StandardScaler()),("model",LogisticRegression(
                C=C,solver="lbfgs",max_iter=1000,tol=1e-6,class_weight="balanced",random_state=seed))])}
    results={}
    for name,model in models.items():
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            model.fit(X[train],y[train])
            pred=model.predict(X[test]);prob=model.predict_proba(X[test])[:,1]
        result={"metrics":classification_metrics(y[test],pred,prob,groups[test]),
                "predictions":[{"sample_id":manifest[i]["sample_id"],"participant_id":str(groups[i]),
                                "label":int(y[i]),"prediction":int(p),"probability_right":float(q)} for i,p,q in zip(test,pred,prob)],
                "warnings":[f"{w.category.__name__}: {w.message}" for w in caught]}
        if name=="logistic_regression":
            scale=model.named_steps["scale"];estimator=model.named_steps["model"]
            result["explanation"]={"feature_names":list(names),"coefficients_per_training_sd":estimator.coef_[0].tolist(),
                                   "intercept":float(estimator.intercept_[0]),"training_mean":scale.mean_.tolist(),
                                   "training_scale":scale.scale_.tolist(),"positive_class":"right_fist_imagery",
                                   "interpretation":"Conditional association in standardized log-power features; not causality or anatomical localization."}
        results[name]=result
    return {"train_sample_ids":[manifest[i]["sample_id"] for i in train],
            "test_sample_ids":[manifest[i]["sample_id"] for i in test],
            "train_participants":sorted(set(groups[train])),"test_participants":sorted(set(groups[test])),"models":results}


def development_cv(X,manifest,names,assignment,folds=5,seed=20261007):
    X,y,groups=validate_features(X,manifest,names)
    development=set(assignment["development"]);reserved=set(assignment["final_test"])
    if development&reserved or set(groups)!=development or set(groups)&reserved:
        raise ScientificError("CV input must contain exactly development participants and no reserved participants.")
    if type(folds) is not int or not 2<=folds<=len(development):
        raise ScientificError("Invalid participant CV fold count.")
    splitter=GroupKFold(n_splits=folds,shuffle=True,random_state=seed)
    return [fit_partition(X,manifest,names,train,test,seed) for train,test in splitter.split(X,y,groups)]
