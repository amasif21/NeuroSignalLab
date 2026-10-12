"""Small primary-case application orchestrator; scientific functions stay separate.

All artifacts are immutable JSON/NPZ under a contained workspace. The primary
protocol and assignments are frozen before any expanded-cohort signal analysis.
No executable model serialization or generic workflow engine is introduced.
"""

from collections import Counter
from dataclasses import asdict
from datetime import datetime,timezone
from importlib.metadata import distributions, version
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import warnings
from uuid import uuid4

import mne
from neurosignal_lab.domain import ScientificError

import numpy as np

from neurosignal_lab.datasets.eegmmidb import interpret
from neurosignal_lab.domain import IngestionError
from neurosignal_lab.features import FeatureConfig,extract_features
from neurosignal_lab.ingestion.edf import inspect_edf
from neurosignal_lab.ml import participant_assignment,development_cv,fit_partition,validate_features
from neurosignal_lab.processing import ProcessingConfig,process_signal
from neurosignal_lab.samples import EpochConfig,construct_samples
from neurosignal_lab.services import RecordingService,manifest_checksum,sha256_file
from neurosignal_lab.storage import Catalog

CHANNELS=("C3..","Cz..","C4..")
PROCESSING=ProcessingConfig(low_hz=8,high_hz=30)
EPOCH=EpochConfig()
FEATURES=FeatureConfig()
SEED=20261007


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def digest(document):
    return hashlib.sha256(json.dumps(document,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def method():
    return {"schema_version":1,"question":"Imagined left versus right fist in unseen participants",
            "prediction_unit":"one completed known-cue trial; offline full-recording context",
            "channels":list(CHANNELS),"processing":asdict(PROCESSING),"epoch":asdict(EPOCH),
            "features":asdict(FEATURES),"primary_metric":"participant_mean_balanced_accuracy",
            "class_encoding":{"T1":0,"T2":1},"reference":"as_recorded_unknown",
            "artifact_policy":"no amplitude-based rejection; explicit structural/time exclusions only",
            "baseline":"DummyClassifier(strategy=prior)",
            "candidate":{"class":"StandardScaler + LogisticRegression","C":1.0,"regularization":"L2",
                         "solver":"lbfgs","class_weight":"balanced","max_iter":1000,"tol":1e-6},
            "development_cv":{"method":"GroupKFold","folds":5,"shuffle":True,"seed":SEED},
            "secondary_metrics":["pooled_balanced_accuracy","accuracy","precision_right","recall_right","f1_right","roc_auc_right","confusion_matrix_left_right"],
            "uncertainty":"participant scores and sample SD; not an IID epoch confidence interval",
            "hyperparameter_search":False,"seed":SEED}


class PrimaryCase:
    def __init__(self,workspace):
        self.catalog=Catalog(workspace)
        self.recordings=RecordingService(workspace)

    def path(self,name):
        return self.catalog.path("experiments","primary",name)

    def read(self,name):
        return json.loads(self.path(name).read_text(encoding="utf-8"))

    def publish(self,name,document):
        target=self.path(name)
        target.parent.mkdir(parents=True,exist_ok=True)
        temporary=self.path(uuid4().hex+".tmp")
        try:
            with temporary.open("x",encoding="utf-8") as stream:
                json.dump(document,stream,indent=2,allow_nan=False)
            target.hardlink_to(temporary)
        finally:
            temporary.unlink(missing_ok=True)

    def scientific_code_hashes(self):
        root=Path(__file__).parent
        names=("domain.py","ingestion/edf.py","datasets/eegmmidb.py","processing.py",
               "spectral.py","samples.py","features.py","ml.py","experiments.py",
               "services.py","storage.py")
        return {name:sha256_file(root/name) for name in names}

    @staticmethod
    def numerical_environment():
        return {"python":sys.version,
                "packages":{name:version(name) for name in ("numpy","scipy","mne","scikit-learn")}}

    def prepare(self,audit_path):
        if self.path("protocol.json").exists():
            raise ScientificError("Primary protocol already exists; it cannot be overwritten.")
        audit=json.loads(Path(audit_path).read_text(encoding="utf-8"))
        expected={f"S{i:03d}/S{i:03d}R{r:02d}.edf" for i in range(1,31) for r in (4,8,12)}
        records=audit["recordings"]
        if (not audit["complete_candidate_scan"] or len(records)!=90
                or {r["entry"] for r in records}!=expected
                or any(r["status"]!="structurally_compatible" for r in records)):
            raise ScientificError("A complete compatible prespecified cohort audit is required; review exceptions first.")
        if len({r["sha256"] for r in records})!=len(records):
            raise ScientificError("Duplicate source content in the candidate cohort requires review.")
        source_manifest=self.catalog.path("recordings","eegmmidb","1.0.0","SHA256SUMS.txt")
        if sha256_file(source_manifest)!=audit["manifest_sha256"]:
            raise ScientificError("Source manifest changed since the cohort audit.")
        participants=sorted({r["participant_id"] for r in records})
        feasibility={p:Counter() for p in participants}
        for r in records:
            path=self.catalog.path("recordings","eegmmidb","1.0.0",*r["entry"].split("/"))
            if sha256_file(path)!=r["sha256"] or r["sha256"]!=manifest_checksum(source_manifest,r["entry"]):
                raise ScientificError("Cohort recording failed verification.")
            # Re-read structural metadata only; no signal arrays/features.
            metadata=inspect_edf(path)
            identity=interpret(path.name,metadata)
            if identity.participant_id!=r["participant_id"]:
                raise ScientificError("Audited identity mismatch.")
            labels=[c.original_label for c in metadata.channels]
            if any(label not in labels for label in CHANNELS):
                raise ScientificError("Required candidate feature channel absent; review required.")
            for a in metadata.annotations:
                if a.description in {"T1","T2"} and a.duration_seconds>=EPOCH.stop_seconds:
                    feasibility[identity.participant_id][a.description]+=1
        if any(set(counts)!={"T1","T2"} for counts in feasibility.values()):
            raise ScientificError("Proposed epoch rule leaves a participant without both classes; review required.")
        assignment=participant_assignment(participants)
        # Freeze both assignment and methodology here, before ANY EEG model outcomes.
        protocol={"experiment_id":"primary","assignment_frozen_at":timestamp(),"methodology_frozen_at":timestamp(),
                  "outcomes_inspected_at_freeze":False,"assignment":assignment,"method":method(),
                  "prospective_class_counts":{p:dict(v) for p,v in feasibility.items()},
                  "audit_sha256":sha256_file(Path(audit_path)),"source_manifest_sha256":audit["manifest_sha256"],
                  "scientific_code_sha256":self.scientific_code_hashes(),
                  "numerical_environment":self.numerical_environment(),
                  "sources":[{k:r[k] for k in ("entry","participant_id","sha256","source_url")} for r in records]}
        protocol["protocol_sha256"]=digest(protocol)
        self.publish("protocol.json",protocol)
        return protocol

    def protocol(self):
        protocol=self.read("protocol.json")
        content={k:v for k,v in protocol.items() if k!="protocol_sha256"}
        if (digest(content)!=protocol["protocol_sha256"] or digest(protocol["method"])!=digest(method())
                or protocol["scientific_code_sha256"]!=self.scientific_code_hashes()
                or protocol["numerical_environment"]!=self.numerical_environment()):
            raise ScientificError("Frozen protocol was changed or current methodology differs; do not reuse the primary experiment.")
        return protocol

    def build(self,side):
        protocol=self.protocol()
        if side not in {"development","final_test"}:
            raise ScientificError("Invalid cohort side.")
        if side=="final_test" and not self.path("final-access.json").exists():
            raise ScientificError("Final cohort access requires a recorded final evaluation start.")
        rows,manifest,ledger,histories,recording_ids=[],[],[],[],[]
        names=None
        source_manifest=self.catalog.path("recordings","eegmmidb","1.0.0","SHA256SUMS.txt")
        for r in protocol["sources"]:
            if r["participant_id"] not in protocol["assignment"][side]:
                continue
            path=self.catalog.path("recordings","eegmmidb","1.0.0",*r["entry"].split("/"))
            if sha256_file(path)!=r["sha256"]:
                raise ScientificError("Frozen source recording changed.")
            imported=self.recordings.import_edf(path,dataset="eegmmidb",source_reference=r["source_url"],
                manifest=source_manifest,manifest_entry=r["entry"],manifest_reference="https://physionet.org/files/eegmmidb/1.0.0/SHA256SUMS.txt")
            recording_ids.append(imported.recording_id)
            labels=[c.original_label for c in imported.metadata.channels]
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                with mne.io.read_raw_edf(path,preload=False,infer_types=False,stim_channel=None,verbose="WARNING") as raw:
                    values=raw.get_data(picks=[labels.index(c) for c in CHANNELS])
            if caught:
                raise ScientificError("Signal reader warning requires review before model evaluation.")
            processed,fs,history=process_signal(values,imported.metadata.reader_sampling_hz,PROCESSING)
            arrays,samples,events=construct_samples(processed,fs,imported.metadata.annotations,
                imported.dataset_identity,imported.recording_id,r["sha256"],EPOCH)
            for epoch in arrays:
                features,current_names=extract_features(epoch,fs,CHANNELS,FEATURES)
                if names is not None and current_names!=names:
                    raise ScientificError("Feature schema changed between recordings.")
                rows.append(features);names=current_names
            manifest.extend(samples);ledger.extend(events)
            histories.append({"recording_id":imported.recording_id,"source_sha256":r["sha256"],"processing":history})
            del values,processed,arrays
        X=np.asarray(rows)
        validate_features(X,manifest,names)
        snapshot=self.recordings.create_version(f"Primary {side} frozen sources",recording_ids)
        return X,manifest,names,{"samples":manifest,"all_events":ledger,"processing":histories,
                                 "dataset_snapshot":snapshot,"feature_names":list(names)}

    def environment(self):
        repository=Path(__file__).resolve().parents[2]
        files=[*sorted((repository/"src").rglob("*.py")),repository/"pyproject.toml"]
        return {"python":sys.version,"packages":{d.metadata["Name"]:d.version for d in distributions()},
                "git_revision":subprocess.check_output(["git","rev-parse","HEAD"],cwd=repository,text=True).strip(),
                "git_dirty":bool(subprocess.check_output(["git","status","--porcelain"],cwd=repository)),
                "source_code":{p.relative_to(repository).as_posix():{"sha256":sha256_file(p),"text":p.read_text(encoding="utf-8")} for p in files}}

    def save_features(self,name,X):
        # Exclusive file creation; NumPy output is numeric, never pickle.
        with self.path(name).open("xb") as stream:
            np.save(stream,X,allow_pickle=False)

    def develop(self):
        protocol=self.protocol()
        if self.path("development.json").exists() or self.path("final-access.json").exists():
            raise ScientificError("Primary development is already recorded or final access has begun.")
        started=timestamp();clock=time.perf_counter()
        X,manifest,names,lineage=self.build("development")
        folds=development_cv(X,manifest,names,protocol["assignment"])
        self.save_features("development-features.npy",X)
        result={"experiment_id":"primary","stage":"development_cv","protocol_sha256":protocol["protocol_sha256"],
                "started_at":started,"finished_at":timestamp(),"elapsed_seconds":time.perf_counter()-clock,
                "feature_array_sha256":sha256_file(self.path("development-features.npy")),
                "lineage":lineage,"folds":folds,"environment":self.environment()}
        self.publish("development.json",result)
        return result

    def final(self):
        protocol=self.protocol();development=self.read("development.json")
        if development["protocol_sha256"]!=protocol["protocol_sha256"]:
            raise ScientificError("Development protocol mismatch.")
        if any(m["warnings"] for fold in development["folds"] for m in fold["models"].values()):
            raise ScientificError("Development training warnings require review before final access.")
        # Exclusive marker is published BEFORE touching final waveform data. A
        # crash leaves a visible locked attempt, not permission for silent retry.
        self.publish("final-access.json",{"started_at":timestamp(),"protocol_sha256":protocol["protocol_sha256"]})
        clock=time.perf_counter()
        Xtest,test_manifest,names,lineage=self.build("final_test")
        if sha256_file(self.path("development-features.npy"))!=development["feature_array_sha256"]:
            raise ScientificError("Development feature artifact changed.")
        Xtrain=np.load(self.path("development-features.npy"),allow_pickle=False)
        train_manifest=development["lineage"]["samples"]
        if list(names)!=development["lineage"]["feature_names"]:
            raise ScientificError("Train/test feature order mismatch.")
        X=np.concatenate([Xtrain,Xtest]);samples=train_manifest+test_manifest
        evaluated=fit_partition(X,samples,names,np.arange(len(Xtrain)),np.arange(len(Xtrain),len(X)))
        self.save_features("final-features.npy",Xtest)
        result={"experiment_id":"primary","stage":"reserved_final_test","protocol_sha256":protocol["protocol_sha256"],
                "started_at":self.read("final-access.json")["started_at"],"finished_at":timestamp(),
                "elapsed_seconds":time.perf_counter()-clock,"lineage":lineage,"evaluation":evaluated,
                "feature_array_sha256":sha256_file(self.path("final-features.npy")),"environment":self.environment()}
        self.publish("final.json",result)
        return result

    def reproduce_predictions(self):
        """Exact frozen-feature replay, never parameter tuning or a new primary result."""
        protocol=self.protocol();development=self.read("development.json");final=self.read("final.json")
        arrays=[]
        for side,result in (("development",development),("final",final)):
            path=self.path(side+"-features.npy")
            if sha256_file(path)!=result["feature_array_sha256"]:
                raise ScientificError("Feature artifact integrity failed.")
            arrays.append(np.load(path,allow_pickle=False))
        X=np.concatenate(arrays);manifest=development["lineage"]["samples"]+final["lineage"]["samples"]
        evaluated=fit_partition(X,manifest,development["lineage"]["feature_names"],
                                np.arange(len(arrays[0])),np.arange(len(arrays[0]),len(X)))
        replayed_folds=development_cv(arrays[0],development["lineage"]["samples"],
            development["lineage"]["feature_names"],protocol["assignment"])
        pairs=[(evaluated,final["evaluation"]),*zip(replayed_folds,development["folds"],strict=True)]
        for current_partition,original_partition in pairs:
            for key in ("train_sample_ids","test_sample_ids","train_participants","test_participants"):
                if current_partition[key]!=original_partition[key]:
                    raise ScientificError("Reproduced evaluation partition differs.")
            for model,current in current_partition["models"].items():
                original=original_partition["models"][model]
                if current["warnings"]!=original["warnings"]:
                    raise ScientificError("Reproduction warnings differ.")
                for a,b in zip(current["predictions"],original["predictions"],strict=True):
                    if (any(a[key]!=b[key] for key in ("sample_id","participant_id","label","prediction"))
                            or not np.isclose(a["probability_right"],b["probability_right"],rtol=1e-9,atol=1e-12)):
                        raise ScientificError("Frozen-feature prediction reproduction differs.")
        return {"scope":"refit/replay from verified frozen features; not full EDF recomputation",
                "verified":True,"protocol_sha256":protocol["protocol_sha256"],"checked_at":timestamp()}

    def reproduce_from_sources(self):
        """Reconstruct both saved feature matrices from verified original EDF bytes.

        This is an explicitly labelled reproducibility check after the primary
        final result, using the unchanged frozen code/configuration. No new
        import/snapshot/result is published and no tuning is performed.
        """
        protocol=self.protocol()
        for side in ("development","final"):
            result=self.read(side+".json")
            expected=np.load(self.path(side+"-features.npy"),allow_pickle=False)
            reconstructed=[];reconstructed_ids=[]
            members=result["lineage"]["dataset_snapshot"]["recordings"]
            # Saved sample order follows the prespecified source order, not UUID
            # order in a snapshot. Use the processing manifest's recording order.
            members_by_id={m["recording_id"]:m for m in members}
            for history in result["lineage"]["processing"]:
                member=members_by_id[history["recording_id"]]
                source=next(r for r in protocol["sources"] if r["sha256"]==member["sha256"])
                path=self.catalog.path("recordings","eegmmidb","1.0.0",*source["entry"].split("/"))
                if sha256_file(path)!=member["sha256"]:
                    raise ScientificError("Original recording integrity failed during reproduction.")
                metadata=inspect_edf(path);identity=interpret(path.name,metadata)
                labels=[c.original_label for c in metadata.channels]
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    with mne.io.read_raw_edf(path,preload=False,infer_types=False,stim_channel=None,verbose="WARNING") as raw:
                        values=raw.get_data(picks=[labels.index(c) for c in CHANNELS])
                if caught:
                    raise ScientificError("Reader warnings during reproduction require review.")
                processed,fs,_=process_signal(values,metadata.reader_sampling_hz,PROCESSING)
                arrays,samples,_=construct_samples(processed,fs,metadata.annotations,identity,
                    member["recording_id"],member["sha256"],EPOCH)
                reconstructed.extend(extract_features(epoch,fs,CHANNELS,FEATURES)[0] for epoch in arrays)
                reconstructed_ids.extend(s["sample_id"] for s in samples)
            if reconstructed_ids!=[s["sample_id"] for s in result["lineage"]["samples"]]:
                raise ScientificError("Reconstructed sample identities differ.")
            if not np.allclose(np.asarray(reconstructed),expected,rtol=1e-10,atol=1e-12):
                raise ScientificError("Reconstructed EDF features differ.")
        replay=self.reproduce_predictions()
        return {**replay,"scope":"EDF checksums -> samples -> features -> refitted models -> predictions",
                "features_rtol":1e-10,"features_atol":1e-12}
