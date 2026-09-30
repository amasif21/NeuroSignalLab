"""Optional local integration coverage; these tests never acquire data."""

from collections import Counter
from pathlib import Path

import pytest

from neurosignal_lab.services import RecordingService, manifest_checksum, sha256_file
from neurosignal_lab.domain import IngestionError

ROOT = Path(__file__).resolve().parents[1] / "workspace/recordings/eegmmidb/1.0.0"
EXPECTED = [
    ("S001R04.edf", 20000, 8, 7), ("S001R08.edf", 20000, 8, 7), ("S001R12.edf", 20000, 7, 8),
    ("S002R04.edf", 19680, 7, 8), ("S002R08.edf", 19680, 8, 7), ("S002R12.edf", 19680, 8, 7),
]


@pytest.mark.real_data
@pytest.mark.parametrize(("filename", "samples", "left", "right"), EXPECTED)
def test_approved_real_recording_integrity_structure_and_mapping(tmp_path, filename, samples, left, right):
    entry = filename[:4] + "/" + filename
    source = ROOT / entry
    manifest = ROOT / "SHA256SUMS.txt"
    if not source.exists() or not manifest.exists():
        pytest.skip("Approved local EEGMMIDB fixture absent; no download attempted")
    before = sha256_file(source)
    assert before == manifest_checksum(manifest, entry)
    result = RecordingService(tmp_path / "workspace").import_edf(
        source, dataset="eegmmidb", manifest=manifest, manifest_entry=entry)
    assert result.provenance.sha256 == before
    assert result.provenance.published_sha256 == before
    metadata = result.metadata
    assert len(metadata.channels) == 64
    assert all(c.sampling_hz == 160 and c.physical_unit == "uV" and c.sample_count == samples for c in metadata.channels)
    assert metadata.channels[0].original_label == "Fc5."
    assert metadata.channels[-1].original_label == "Iz.."
    assert metadata.duration_seconds == samples / 160
    assert Counter(a.description for a in metadata.annotations) == {"T0": 15, "T1": left, "T2": right}
    assert {a.duration_seconds for a in metadata.annotations if a.description != "T0"} == {4.1}
    assert result.dataset_identity.participant_id == filename[:4]
    assert result.dataset_identity.acquisition_run_id == filename[5:7]
    assert {f.code for f in metadata.findings} == {"unknown_channel_types", "unknown_reference_montage"}
    last = metadata.annotations[-1]
    expected_tail = 0.5 if filename.startswith("S001") else 0
    assert metadata.duration_seconds - last.onset_seconds - last.duration_seconds == pytest.approx(expected_tail)
    assert sha256_file(source) == before


@pytest.mark.real_data
@pytest.mark.parametrize("renamed", ["S001R04.edf", "S002R08.edf"])
def test_verified_real_bytes_cannot_claim_a_different_identity(tmp_path, renamed):
    source = ROOT / "S002/S002R04.edf"
    manifest = ROOT / "SHA256SUMS.txt"
    if not source.exists() or not manifest.exists():
        pytest.skip("Approved local EEGMMIDB fixture absent; no download attempted")
    expected = manifest_checksum(manifest, "S002/S002R04.edf")
    assert sha256_file(source) == expected
    copy = tmp_path / renamed
    copy.write_bytes(source.read_bytes())
    assert sha256_file(copy) == expected
    service = RecordingService(tmp_path / "workspace")
    with pytest.raises(IngestionError, match="manifest entry disagrees"):
        service.import_edf(copy, dataset="eegmmidb", manifest=manifest,
                           manifest_entry="S002/S002R04.edf")
    assert service.list_recordings() == []
    assert not (tmp_path / "workspace").exists()
    # Changing the selected entry to agree with the false filename must then fail
    # byte verification against that different recording's published checksum.
    with pytest.raises(IngestionError, match="checksum does not match"):
        service.import_edf(copy, dataset="eegmmidb", manifest=manifest,
                           manifest_entry=renamed[:4] + "/" + renamed)
    assert service.list_recordings() == []
