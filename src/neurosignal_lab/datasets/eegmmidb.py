"""The provisional fist-imagery audit, not an epoch or class-label generator."""

import re

from neurosignal_lab.domain import DatasetIdentity, IngestionError, Interpretation, RecordingMetadata

DOCUMENTATION = "https://physionet.org/content/eegmmidb/1.0.0/"
CANDIDATE_RUNS = {"04", "08", "12"}


def canonical_manifest_entry(filename: str) -> str:
    match = re.fullmatch(r"S(\d{3})R(\d{2})\.edf", filename)
    if not match or not 1 <= int(match[1]) <= 109 or not 1 <= int(match[2]) <= 14:
        raise IngestionError("Invalid EEGMMIDB participant/acquisition-run filename.")
    return f"S{match[1]}/{filename}"


def interpret(filename: str, metadata: RecordingMetadata) -> DatasetIdentity:
    participant = canonical_manifest_entry(filename).split("/")[0]
    run = filename[5:7]
    if len(metadata.channels) != 64 or any(
        c.sampling_hz != 160 or c.physical_unit != "uV" for c in metadata.channels
    ):
        raise IngestionError("EEGMMIDB structure contradicts the current audit expectations; review required.")
    if run not in CANDIDATE_RUNS:
        # Other runs are identifiable, but their codes are deliberately uninterpreted.
        return DatasetIdentity("EEGMMIDB", "1.0.0", participant, run, "eeg", DOCUMENTATION,
                               tuple(Interpretation(a.index, a.description, None) for a in metadata.annotations))
    mapping = {"T0": "rest", "T1": "left_fist_imagery", "T2": "right_fist_imagery"}
    if not metadata.annotations or any(a.description not in mapping for a in metadata.annotations):
        raise IngestionError("Unexpected or missing candidate-run annotations; review required.")
    previous_end = 0.0
    for annotation in metadata.annotations:
        if (annotation.duration_seconds is None or annotation.duration_seconds <= 0
                or annotation.onset_seconds < previous_end - 1e-7
                or annotation.onset_seconds + annotation.duration_seconds > metadata.duration_seconds + 1e-7):
            raise IngestionError("Ambiguous candidate-run annotation timing; review required.")
        previous_end = annotation.onset_seconds + annotation.duration_seconds
    if set(a.description for a in metadata.annotations) != set(mapping):
        raise IngestionError("Candidate acquisition run is missing an expected condition; review required.")
    return DatasetIdentity("EEGMMIDB", "1.0.0", participant, run, "eeg", DOCUMENTATION,
                           tuple(Interpretation(a.index, a.description, mapping[a.description]) for a in metadata.annotations))
