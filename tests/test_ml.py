from copy import deepcopy
import numpy as np
import pytest
from neurosignal_lab.ml import participant_assignment,validate_features,validate_boundary,fit_partition,development_cv


def dataset():
    manifest=[]
    for group in range(1,7):
        for event in range(4):
            manifest.append({"sample_id":f"{group}:{event}","source_sha256":f"source{group}",
                             "participant_id":f"S{group:03d}","acquisition_run_id":"04",
                             "label":event%2,"original_description":"T1" if event%2==0 else "T2",
                             "first_sample":event*500,"stop_sample_exclusive":event*500+480})
    X=np.asarray([[s["label"]*2+i/100, i%3] for i,s in enumerate(manifest)])
    names=("C3..:log10_power_V2:alpha","C4..:log10_power_V2:beta")
    return X,manifest,names


def test_assignment_reproducible_order_independent_and_development_subjects_protected():
    ids=[f"S{i:03d}" for i in range(1,31)]
    assignment=participant_assignment(ids)
    assert assignment==participant_assignment(list(reversed(ids)))
    assert len(assignment["final_test"])==6
    assert {"S001","S002"}<=set(assignment["development"])
    assert not set(assignment["development"])&set(assignment["final_test"])


@pytest.mark.parametrize("failure",["participant","target","duplicate","overlap","content","column"])
def test_invalid_methodology_rejected(failure):
    X,manifest,names=dataset()
    if failure=="participant":manifest[0]["participant_id"]=""
    if failure=="target":manifest[0]["label"]=1
    if failure=="duplicate":manifest[1]["sample_id"]=manifest[0]["sample_id"]
    if failure=="overlap":manifest[1]["first_sample"]=2
    if failure=="content":manifest[4]["source_sha256"]=manifest[0]["source_sha256"]
    if failure=="column":names=("participant_id",names[1])
    with pytest.raises(ValueError):validate_features(X,manifest,names)


def test_no_epoch_random_split_and_no_reserved_subject_in_cv():
    X,manifest,names=dataset()
    _,_,groups=validate_features(X,manifest,names)
    with pytest.raises(ValueError,match="participant-overlapping"):
        validate_boundary([0,2,4],[1,3,5],groups,manifest)
    assignment={"development":[f"S{i:03d}" for i in range(1,6)],"final_test":["S006"]}
    with pytest.raises(ValueError,match="reserved"):
        development_cv(X,manifest,names,assignment)


def test_scaler_only_sees_train_and_baseline_uses_identical_test_samples():
    X,manifest,names=dataset()
    train=np.arange(16);test=np.arange(16,24)
    X[test]+=10000
    result=fit_partition(X,manifest,names,train,test)
    models=result["models"]
    assert models["logistic_regression"]["explanation"]["training_mean"]==pytest.approx(X[train].mean(axis=0))
    assert models["logistic_regression"]["explanation"]["training_mean"]!=pytest.approx(X.mean(axis=0))
    assert [p["sample_id"] for p in models["dummy_prior"]["predictions"]]==[p["sample_id"] for p in models["logistic_regression"]["predictions"]]
    assert models["dummy_prior"]["metrics"]["participant_mean_balanced_accuracy"]==.5
    assert all(not m["warnings"] for m in models.values())


def test_group_cv_each_participant_tested_once_and_deterministic():
    X,manifest,names=dataset()
    assignment={"development":[f"S{i:03d}" for i in range(1,7)],"final_test":["S007"]}
    results=development_cv(X,manifest,names,assignment,folds=3)
    assert results==development_cv(X,manifest,names,assignment,folds=3)
    tested=[]
    for fold in results:
        assert not set(fold["train_participants"])&set(fold["test_participants"])
        tested.extend(fold["test_participants"])
    assert sorted(tested)==assignment["development"]
def test_primary_metric_weights_participants_and_differs_from_pooled_score():
    from neurosignal_lab.ml import classification_metrics
    y=np.array([0,0,1,1,0,1])
    prediction=np.array([0,0,1,0,1,1])
    groups=np.array(["S001"]*4+["S002"]*2)
    result=classification_metrics(y,prediction,np.where(prediction==1,.8,.2),groups)
    # S001 recalls 1 and .5 -> .75; S002 recalls 0 and 1 -> .5.
    assert result["participant_balanced_accuracy"]=={"S001":.75,"S002":.5}
    assert result["participant_mean_balanced_accuracy"]==.625
    assert result["pooled_balanced_accuracy"]==pytest.approx(2/3)
    assert result["accuracy"]==pytest.approx(2/3)
    assert result["precision_right"]==pytest.approx(2/3)
    assert result["recall_right"]==pytest.approx(2/3)
    assert result["f1_right"]==pytest.approx(2/3)
    assert result["roc_auc_right"]==pytest.approx(2/3)
    assert result["confusion_matrix_left_right"]==[[2,1],[1,2]]
