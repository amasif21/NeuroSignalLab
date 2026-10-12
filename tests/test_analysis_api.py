import json
import pytest
from fastapi.testclient import TestClient
from neurosignal_lab.api.app import create_app
from neurosignal_lab.config import Settings
from neurosignal_lab.services import RecordingService

HEADERS={"Origin":"http://127.0.0.1","X-Neurosignal-Request":"1"}


@pytest.fixture
def client_record(edf_factory,tmp_path):
    workspace=tmp_path/"workspace"
    record=RecordingService(workspace).import_edf(edf_factory())
    with TestClient(create_app(Settings(workspace=workspace)),base_url="http://127.0.0.1") as client:
        yield client,f"/api/v1/recordings/{record.recording_id}",workspace


def test_analysis_reports_explicit_units_and_configuration(client_record):
    client,path,_=client_record
    result=client.post(path+"/analysis",json={"channels":[0],"start":0,"stop":2},headers=HEADERS)
    assert result.status_code==200
    data=result.json()
    assert data["processing"]["output_unit"]=="V"
    assert data["frequency_bin_spacing_hz"]==1
    assert data["frequency_hz"][-1]==80
    assert data["not_primary_experiment"] is True
    assert len(data["traces"][0]["psd_volts_squared_per_hz"])==81


@pytest.mark.parametrize("headers",[{}, {"Origin":"null","X-Neurosignal-Request":"1"},
    {"Origin":"https://evil.example","X-Neurosignal-Request":"1"},
    {"Origin":"http://127.0.0.1"},{"Origin":"http://localhost","X-Neurosignal-Request":"1"},
    {"Origin":"http://127.0.0.1:8001","X-Neurosignal-Request":"1"}])
def test_cross_origin_missing_origin_and_missing_custom_header_rejected(client_record,headers):
    client,path,_=client_record
    result=client.post(path+"/analysis",json={"channels":[0],"start":0,"stop":2},headers=headers)
    assert result.status_code==403
    assert result.json()["error"]["request_id"]==result.headers["x-request-id"]


def test_request_size_format_and_invalid_scientific_configuration(client_record):
    client,path,_=client_record
    assert client.post(path+"/analysis",content="x",headers=HEADERS).status_code==403
    assert client.post(path+"/analysis",json={"padding":"x"*9000},headers=HEADERS).status_code==413
    request={"channels":[0],"start":0,"stop":2,"processing":{"low_hz":8,"high_hz":100}}
    assert client.post(path+"/analysis",json=request,headers=HEADERS).status_code==422
    request["processing"]={"low_hz":8,"high_hz":30};request["stop"]=.05
    assert client.post(path+"/analysis",json=request,headers=HEADERS).status_code==422


def test_held_out_signal_is_not_available_to_exploration(edf_factory,tmp_path):
    workspace=tmp_path/"workspace"
    source=edf_factory("S003R04.edf",labels=tuple(f"C{i}" for i in range(64)))
    from neurosignal_lab.services import sha256_file
    manifest=tmp_path/"manifest.txt"
    manifest.write_text(f"{sha256_file(source)} S003/S003R04.edf")
    service=RecordingService(workspace)
    record=service.import_edf(source,dataset="eegmmidb",manifest=manifest,manifest_entry="S003/S003R04.edf")
    protocol=service.catalog.path("experiments","primary","protocol.json")
    protocol.parent.mkdir(parents=True)
    protocol.write_text(json.dumps({"assignment":{"final_test":["S003"]},
        "sources":[{"participant_id":"S003","sha256":sha256_file(source)}]}))
    with TestClient(create_app(Settings(workspace=workspace)),base_url="http://127.0.0.1") as client:
        path=f"/api/v1/recordings/{record.recording_id}"
        assert client.get(path).status_code==200 # structural metadata remains visible
        assert client.get(path+"/waveform?channels=0&start=0&stop=1").status_code==422
        assert client.post(path+"/analysis",json={"channels":[0],"start":0,"stop":2},headers=HEADERS).status_code==422
        # Byte identity protects a generic re-import without dataset labels too.
        generic=service.import_edf(source)
        generic_path=f"/api/v1/recordings/{generic.recording_id}"
        assert client.get(generic_path).status_code==200
        assert client.get(generic_path+"/waveform?channels=0&start=0&stop=1").status_code==422
        assert client.post(generic_path+"/analysis",json={"channels":[0],"start":0,"stop":2},headers=HEADERS).status_code==422
