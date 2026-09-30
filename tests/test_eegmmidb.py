from dataclasses import replace

import pytest

from neurosignal_lab.datasets.eegmmidb import interpret
from neurosignal_lab.domain import IngestionError
from neurosignal_lab.ingestion.edf import inspect_edf


@pytest.fixture
def candidate(edf_factory):
    return inspect_edf(edf_factory(labels=tuple(f"C{i}" for i in range(64))))


@pytest.mark.parametrize("run", ["04", "08", "12"])
def test_candidate_identity_and_documented_interpretation(candidate, run):
    identity = interpret(f"S002R{run}.edf", candidate)
    assert identity.participant_id == "S002"
    assert identity.acquisition_run_id == run
    assert identity.source_version == "1.0.0"
    assert [a.meaning for a in identity.interpretations] == ["rest", "left_fist_imagery", "right_fist_imagery"]
    assert [a.original_description for a in identity.interpretations] == ["T0", "T1", "T2"]
    assert all(c.channel_type is None for c in candidate.channels)
    assert identity.documented_channel_type == "eeg"


@pytest.mark.parametrize("run", ["01", "03", "05", "06", "14"])
def test_other_runs_are_not_silently_mapped_as_left_right_imagery(candidate, run):
    assert all(a.meaning is None for a in interpret(f"S001R{run}.edf", candidate).interpretations)


@pytest.mark.parametrize("name", ["S000R04.edf", "S110R04.edf", "S001R00.edf", "S001R15.edf", "S1R04.edf", "copy.edf", "../S001R04.edf"])
def test_invalid_identities_rejected(candidate, name):
    with pytest.raises(IngestionError, match="filename"):
        interpret(name, candidate)


def test_structural_contradiction_is_not_silently_repaired(candidate):
    with pytest.raises(IngestionError, match="contradicts"):
        interpret("S001R04.edf", replace(candidate, channels=candidate.channels[:-1]))
    altered = replace(candidate.channels[0], sampling_hz=128)
    with pytest.raises(IngestionError, match="contradicts"):
        interpret("S001R04.edf", replace(candidate, channels=(altered, *candidate.channels[1:])))


@pytest.mark.parametrize("change", [{"description": "T9"}, {"duration_seconds": None},
                                    {"onset_seconds": -1}, {"duration_seconds": 4}])
def test_ambiguous_candidate_annotations_require_review(candidate, change):
    altered = replace(candidate.annotations[0], **change)
    with pytest.raises(IngestionError, match="review required"):
        interpret("S001R04.edf", replace(candidate, annotations=(altered, *candidate.annotations[1:])))


def test_missing_condition_requires_review(candidate):
    with pytest.raises(IngestionError, match="missing"):
        interpret("S001R04.edf", replace(candidate, annotations=candidate.annotations[:2]))
