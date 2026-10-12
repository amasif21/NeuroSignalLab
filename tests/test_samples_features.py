from dataclasses import replace
import numpy as np
import pytest

from neurosignal_lab.domain import Annotation,DatasetIdentity,Interpretation
from neurosignal_lab.features import time_features,extract_features,FeatureConfig
from neurosignal_lab.samples import construct_samples,EpochConfig


def events():
    annotations=tuple(Annotation(i,0,float(i*5),float(i*5),4.1,code) for i,code in enumerate(("T0","T1","T2")))
    meanings=("rest","left_fist_imagery","right_fist_imagery")
    identity=DatasetIdentity("EEGMMIDB","1.0.0","S001","04","eeg","source",
                             tuple(Interpretation(i,a.description,meanings[i]) for i,a in enumerate(annotations)))
    return annotations,identity


def test_event_samples_exact_half_open_interval_and_identity():
    annotations,identity=events()
    source=np.arange(15*160,dtype=float)[None]
    arrays,manifest,ledger=construct_samples(source,160,annotations,identity,"import-a","a"*64)
    assert len(arrays)==2 and len(ledger)==3
    assert arrays[0].shape==(1,480)
    assert np.array_equal(arrays[0],source[:,960:1440])
    assert [s["label"] for s in manifest]==[0,1]
    assert manifest[1]["stop_sample_exclusive"]==2240
    assert ledger[0]["reason"]=="rest_not_binary_target"
    assert all(s["participant_id"]=="S001" and s["acquisition_run_id"]=="04" for s in manifest)
    assert manifest[0]["original_description"]=="T1"
    _,second,_=construct_samples(source,160,annotations,identity,"another-import","a"*64)
    assert second[0]["sample_id"]==manifest[0]["sample_id"] # duplicate imports cannot evade sample identity


def test_short_task_boundary_and_off_grid_are_explicit_exclusions():
    annotations,identity=events()
    annotations=(annotations[0],replace(annotations[1],duration_seconds=2),replace(annotations[2],onset_seconds=10.001))
    arrays,manifest,ledger=construct_samples(np.zeros((1,2400)),160,annotations,identity,"id","hash")
    assert not arrays and not manifest
    assert [e["reason"] for e in ledger]==["rest_not_binary_target","epoch_exceeds_task_duration","epoch_not_on_sample_grid"]
    annotations,identity=events()
    _,_,ledger=construct_samples(np.zeros((1,1000)),160,annotations,identity,"id","hash")
    assert ledger[-1]["reason"]=="outside_recording"


def test_no_run_agnostic_or_inconsistent_labels():
    annotations,identity=events()
    with pytest.raises(ValueError,match="candidate"):
        construct_samples(np.zeros((1,2400)),160,annotations,replace(identity,acquisition_run_id="03"),"id","hash")
    annotations=(annotations[0],replace(annotations[1],description="unexpected"),annotations[2])
    with pytest.raises(ValueError,match="Ambiguous"):
        construct_samples(np.zeros((1,2400)),160,annotations,identity,"id","hash")


def test_time_statistics_have_known_values_and_units():
    result=time_features([[-2,0,2,0]],160)
    assert result["mean_V"][0]==0
    assert result["variance_V2"][0]==2
    assert result["std_V"][0]==pytest.approx(np.sqrt(2))
    assert result["rms_V"][0]==pytest.approx(np.sqrt(2))
    assert result["peak_to_peak_V"][0]==4


def test_features_channel_major_power_and_no_metadata_columns():
    time=np.arange(480)/160
    values=np.array([20e-6*np.sin(2*np.pi*10*time),10e-6*np.sin(2*np.pi*20*time)])
    features,names=extract_features(values,160,("C3..","C4.."))
    assert len(names)==len(features)==4
    assert features[0]==pytest.approx(np.log10((20e-6)**2/2))
    assert features[3]==pytest.approx(np.log10((10e-6)**2/2))
    assert names[0]=="C3..:log10_power_V2:alpha_8_12"
    assert all("participant" not in n and "label" not in n for n in names)
    zeros,_=extract_features(np.zeros_like(values),160,("C3..","C4.."))
    assert np.all(zeros==-24)
    with pytest.raises(ValueError):
        extract_features(values,160,("C3..","C3.."))
