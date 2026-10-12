import numpy as np
import pytest
from fastapi.testclient import TestClient

from neurosignal_lab.api.app import create_app
from neurosignal_lab.config import Settings
from neurosignal_lab.domain import IngestionError
from neurosignal_lab.ingestion.waveform import WaveformLimits, display_points, read_waveform
from neurosignal_lab.services import RecordingService


def test_calibration_channel_order_and_exclusive_time_bounds(edf_factory):
    path = edf_factory(labels=("C4", "C3"), physical_ranges=[(-100,100),(200,-100)])
    result = read_waveform(path, [1,0], 0, 3/160)
    assert [t["original_label"] for t in result["traces"]] == ["C3","C4"]
    assert result["traces"][0]["values_volts"] == pytest.approx([200e-6,50e-6,-100e-6])
    assert result["traces"][1]["values_volts"] == pytest.approx([-100e-6,0,100e-6])
    assert result["traces"][0]["sample_indices"] == [0,1,2]
    assert result["stop_sample_exclusive"] == 3
    result = read_waveform(path, [0], .001, .02)
    assert result["traces"][0]["sample_indices"] == [1,2,3]
    assert read_waveform(path,[0],2.99,3)["stop_sample_exclusive"] == 480


@pytest.mark.parametrize("channels,start,stop", [([],0,1),([0,0],0,1),([-1],0,1),([2],0,1),
    ([True],0,1),([0],-1,1),([0],1,1),([0],0,4),([0],0,float("inf")),([0],float("nan"),1)])
def test_invalid_selections_rejected(edf_factory,channels,start,stop):
    with pytest.raises(IngestionError):
        read_waveform(edf_factory(),channels,start,stop)


def test_no_implicit_mixed_rate_resampling_or_unknown_unit_conversion(edf_factory):
    with pytest.raises(IngestionError,match="Mixed-rate"):
        read_waveform(edf_factory(rates=[160,80]),[0],0,1)
    with pytest.raises(IngestionError,match="unknown physical units"):
        read_waveform(edf_factory(units=["?","uV"]),[0],0,1)


def test_display_envelope_keeps_impulses_and_returns_original_samples():
    values = np.zeros(1000)
    values[33], values[72] = 9, -8
    indices = display_points(values,20)
    assert len(indices) <= 20
    assert 33 in indices and 72 in indices
    assert np.all(np.diff(indices)>0)
    assert values[indices].max() == 9 and values[indices].min() == -8


def test_display_budgets_enforced(edf_factory):
    path=edf_factory()
    with pytest.raises(IngestionError,match="duration budget"):
        read_waveform(path,[0],0,2,WaveformLimits(seconds=1))
    with pytest.raises(IngestionError,match="decoded display budget"):
        read_waveform(path,[0],0,2,WaveformLimits(input_values=10))
    result=read_waveform(path,[0],0,2,WaveformLimits(output_points_per_channel=10))
    assert result["display_reduction"] == "minmax_envelope"
    assert len(result["traces"][0]["values_volts"]) <= 10


def test_service_integrity_and_safe_api(edf_factory,tmp_path):
    workspace=tmp_path/"workspace"
    service=RecordingService(workspace)
    record=service.import_edf(edf_factory())
    path=f"/api/v1/recordings/{record.recording_id}/waveform"
    with TestClient(create_app(Settings(workspace=workspace)),base_url="http://127.0.0.1") as client:
        result=client.get(path,params={"channels":0,"start":0,"stop":1})
        assert result.status_code==200
        assert result.json()["sha256"]==record.provenance.sha256
        for params in ({"channels":0,"start":0,"stop":4},{"channels":0,"start":"nan","stop":1}):
            assert client.get(path,params=params).status_code==422
        assert client.get("/api/v1/recordings/unknown/waveform?channels=0&start=0&stop=1").status_code==404
        managed=service.catalog.path("recordings","managed",record.provenance.sha256+".edf")
        managed.write_bytes(b"tampered")
        response=client.get(path,params={"channels":0,"start":0,"stop":1})
        assert response.status_code==422
        assert str(tmp_path) not in response.text


def test_offline_explorer_assets_and_path_bounds(tmp_path):
    with TestClient(create_app(Settings(workspace=tmp_path/"workspace")),base_url="http://127.0.0.1") as client:
        page=client.get("/")
        assert page.status_code==200
        assert "Source waveform explorer" in page.text
        assert "script-src 'self'" in page.headers["content-security-policy"]
        assert page.headers["cache-control"]=="no-store"
        for name in ("app.js","style.css"):
            assert client.get("/assets/"+name).status_code==200
        for name in ("app.py","..%2Fapp.py","index.html"):
            assert client.get("/assets/"+name).status_code==404
    assert not (tmp_path/"workspace").exists()
