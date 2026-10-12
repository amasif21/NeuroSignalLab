import json
from pathlib import Path

import pytest

from neurosignal_lab.experiments import PrimaryCase,digest,method
from neurosignal_lab.services import sha256_file


def test_exclusive_artifacts_and_protocol_tampering_fail_closed(tmp_path):
    case=PrimaryCase(tmp_path)
    document={"method":method(),"assignment":{"development":["S001"],"final_test":["S002"]},
              "scientific_code_sha256":case.scientific_code_hashes(),
              "numerical_environment":case.numerical_environment()}
    document["protocol_sha256"]=digest(document)
    case.publish("protocol.json",document)
    assert case.protocol()==json.loads(json.dumps(document))
    with pytest.raises(FileExistsError):case.publish("protocol.json",document)
    with pytest.raises(ValueError,match="access requires"):
        case.build("final_test")
    document["method"]["primary_metric"]="changed_after_freeze"
    case.path("protocol.json").write_text(json.dumps(document))
    with pytest.raises(ValueError,match="Frozen protocol"):
        case.protocol()


def test_prepare_rejects_incomplete_audit_before_freezing(tmp_path):
    path=tmp_path/"audit.json"
    path.write_text(json.dumps({"complete_candidate_scan":False,"recordings":[]}))
    case=PrimaryCase(tmp_path/"workspace")
    with pytest.raises(ValueError,match="complete compatible"):
        case.prepare(path)
    assert not case.path("protocol.json").exists()


@pytest.mark.integration
def test_synthetic_full_primary_lifecycle_and_reproduction(edf_factory,tmp_path):
    """Independent binary EDFs exercise real readers, catalog, models and artifacts.

    Signal discrimination is NOT asserted; this tests methodology and lineage.
    """
    labels=("C3..","Cz..","C4..",*(f"channel{i}" for i in range(61)))
    template=edf_factory(labels=labels,records=15,events=[(0,0,4,"T0"),(4,4,4.1,"T1"),(9,9,4.1,"T2")]).read_bytes()
    root=tmp_path/"workspace"
    data=root/"recordings/eegmmidb/1.0.0"
    entries=[];lines=[]
    for participant in range(1,31):
        for run in (4,8,12):
            pid=f"S{participant:03d}";entry=f"{pid}/{pid}R{run:02d}.edf"
            path=data/entry;path.parent.mkdir(parents=True,exist_ok=True)
            raw=bytearray(template)
            raw[8:88]=entry.encode().ljust(80,b" ") # distinct content identity, no physiological claim
            path.write_bytes(raw)
            checksum=sha256_file(path)
            entries.append({"entry":entry,"participant_id":pid,"sha256":checksum,
                            "status":"structurally_compatible","source_url":"synthetic:"+entry})
            lines.append(f"{checksum} {entry}\n")
    (data/"SHA256SUMS.txt").write_text("".join(lines))
    audit=tmp_path/"audit.json"
    audit.write_text(json.dumps({"complete_candidate_scan":True,"recordings":entries,
                                "manifest_sha256":sha256_file(data/"SHA256SUMS.txt")}))
    case=PrimaryCase(root)
    protocol=case.prepare(audit)
    assert len(protocol["assignment"]["development"])==24
    assert len(protocol["assignment"]["final_test"])==6
    assert not protocol["outcomes_inspected_at_freeze"]
    development=case.develop()
    assert len(development["lineage"]["samples"])==144
    reserved=set(protocol["assignment"]["final_test"])
    assert not reserved&{s["participant_id"] for s in development["lineage"]["samples"]}
    final=case.final()
    assert len(final["lineage"]["samples"])==36
    assert protocol["methodology_frozen_at"]<development["started_at"]<final["started_at"]
    assert not set(final["evaluation"]["train_participants"])&set(final["evaluation"]["test_participants"])
    assert case.reproduce_predictions()["verified"]
    assert case.reproduce_from_sources()["verified"]
    with pytest.raises(FileExistsError):case.final()
    with pytest.raises(ValueError):case.develop()
    with pytest.raises(ValueError):case.prepare(audit)
    assert case.read("final.json")==final
    # Public result views must reflect stored calculations, not UI constants.
    from fastapi.testclient import TestClient
    from neurosignal_lab.api.app import create_app
    from neurosignal_lab.config import Settings
    with TestClient(create_app(Settings(workspace=root)),base_url="http://127.0.0.1") as client:
        records=client.get("/api/v1/experiments").json()
        assert [r["sample_count"] for r in records]==[144,36]
        assert records[1]["metrics"]["logistic_regression"]["participant_mean_balanced_accuracy"]==pytest.approx(
            final["evaluation"]["models"]["logistic_regression"]["metrics"]["participant_mean_balanced_accuracy"])
        assert client.get("/api/v1/experiments/primary-final").json()==final
        assert client.get("/api/v1/experiments/unknown").status_code==404
