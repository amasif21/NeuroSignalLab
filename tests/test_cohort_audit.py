"""Offline tests for explicit acquisition and structural audit contracts."""

import hashlib
import importlib.util
import io
from pathlib import Path

import pytest

from neurosignal_lab.domain import IngestionError
from neurosignal_lab.storage import Catalog

SPEC = importlib.util.spec_from_file_location("cohort_audit", Path(__file__).resolve().parents[1] / "scripts/audit_cohort.py")
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def test_exact_prespecified_scope_and_no_path_injection(tmp_path):
    assert len(audit.FILES) == 90
    assert audit.FILES[0] == "S001/S001R04.edf"
    assert audit.FILES[-1] == "S030/S030R12.edf"
    for entry in ("../secret", "S031/S031R04.edf", "S001/S001R03.edf"):
        with pytest.raises(ValueError):
            audit.source_path(Catalog(tmp_path), entry)


def test_download_is_verified_before_publication_and_existing_source_is_immutable(tmp_path):
    catalog = Catalog(tmp_path)
    data = b"independent bytes"
    checksum = hashlib.sha256(data).hexdigest()
    calls = []
    def opener(url, timeout):
        calls.append(url)
        return io.BytesIO(data)
    entry = audit.FILES[0]
    assert audit.acquire_file(catalog, entry, checksum, opener=opener)
    assert not audit.acquire_file(catalog, entry, checksum, opener=opener)
    assert calls == [audit.BASE_URL + entry]
    with pytest.raises(IngestionError, match="Existing source"):
        audit.acquire_file(catalog, entry, "0" * 64, opener=opener)
    assert audit.source_path(catalog, entry).read_bytes() == data


def test_bad_download_does_not_publish_or_leave_temporary_data(tmp_path):
    catalog = Catalog(tmp_path)
    with pytest.raises(IngestionError, match="Downloaded checksum"):
        audit.acquire_file(catalog, audit.FILES[0], "0" * 64,
                           opener=lambda *a, **k: io.BytesIO(b"incorrect"))
    assert not audit.source_path(catalog, audit.FILES[0]).exists()
    assert list((tmp_path / "temporary").iterdir()) == []


def test_real_reader_audit_preserves_annotations_and_never_constructs_epochs(edf_factory):
    path = edf_factory("S001R04.edf", labels=tuple(f"C{i}" for i in range(64)))
    result = audit.inspect_candidate(path)
    assert result["status"] == "structurally_compatible"
    assert result["annotation_counts"] == {"T0": 1, "T1": 1, "T2": 1}
    assert len(result["metadata"]["channels"]) == 64
    assert result["identity"]["participant_id"] == "S001"
    assert "epochs" not in result


def test_timing_not_on_sample_grid_requires_review(edf_factory):
    path = edf_factory("S001R04.edf", labels=tuple(f"C{i}" for i in range(64)),
                       events=[(0, 0, 1, "T0"), (1, 1.001, .9, "T1"), (2, 2, 1, "T2")])
    result = audit.inspect_candidate(path)
    assert result["status"] == "review_required"
    assert "off_sample_grid_annotation:1" in result["review_findings"]
