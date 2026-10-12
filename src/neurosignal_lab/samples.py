"""Explicit event-level samples; original annotations and exclusions are retained."""

from dataclasses import dataclass
import hashlib
import json
import math
from neurosignal_lab.domain import ScientificError

import numpy as np

from neurosignal_lab.domain import Annotation,DatasetIdentity
from neurosignal_lab.processing import validate_signal


@dataclass(frozen=True)
class EpochConfig:
    start_seconds: float = 1.0
    stop_seconds: float = 4.0


def construct_samples(values,sampling_hz,annotations: tuple[Annotation,...],identity: DatasetIdentity,
                       recording_id: str,checksum: str,config: EpochConfig = EpochConfig()):
    """One prediction per eligible T1/T2 event; [onset+start,onset+stop).

    Context: offline recording, known cue onset, completed epoch. Values may
    already be filtered using recording context. No overlapping sliding windows,
    baseline subtraction, silent clipping or data-dependent artifact exclusion.
    Returns arrays and manifests in matching order plus an all-event ledger.
    """
    values=validate_signal(values,sampling_hz)
    if (not math.isfinite(config.start_seconds) or not math.isfinite(config.stop_seconds)
            or not 0<=config.start_seconds<config.stop_seconds):
        raise ScientificError("Invalid epoch interval.")
    if identity.dataset!="EEGMMIDB" or identity.acquisition_run_id not in {"04","08","12"}:
        raise ScientificError("Only documented fist-imagery candidate runs can construct these targets.")
    mapping={i.annotation_index:i for i in identity.interpretations}
    if len(mapping)!=len(identity.interpretations) or set(mapping)!={a.index for a in annotations}:
        raise ScientificError("Annotation interpretations must match source event identities exactly.")
    matrices,manifest,ledger=[],[],[]
    for a in annotations:
        interpretation=mapping[a.index]
        expected={"T0":"rest","T1":"left_fist_imagery","T2":"right_fist_imagery"}.get(a.description)
        if expected is None or interpretation.original_description!=a.description or interpretation.meaning!=expected:
            raise ScientificError("Ambiguous annotation interpretation; no target will be invented.")
        event={"recording_id":recording_id,"source_sha256":checksum,"participant_id":identity.participant_id,
               "acquisition_run_id":identity.acquisition_run_id,"annotation_index":a.index,
               "original_description":a.description,"interpreted_meaning":expected,
               "annotation_onset_seconds":a.onset_seconds,"annotation_duration_seconds":a.duration_seconds}
        if expected=="rest":
            ledger.append({**event,"status":"excluded","reason":"rest_not_binary_target"})
            continue
        if a.duration_seconds is None or config.stop_seconds>a.duration_seconds+1e-9:
            ledger.append({**event,"status":"excluded","reason":"epoch_exceeds_task_duration"})
            continue
        first_float=(a.onset_seconds+config.start_seconds)*sampling_hz
        last_float=(a.onset_seconds+config.stop_seconds)*sampling_hz
        # Reject ambiguous rounding instead of silently changing sample timing.
        if any(abs(v-round(v))>1e-6 for v in (first_float,last_float)):
            ledger.append({**event,"status":"excluded","reason":"epoch_not_on_sample_grid"})
            continue
        first,last=round(first_float),round(last_float)
        if first<0 or last>values.shape[1] or first>=last:
            ledger.append({**event,"status":"excluded","reason":"outside_recording"})
            continue
        key=[checksum,a.index,first,last,sampling_hz]
        sample={**event,"sample_id":hashlib.sha256(json.dumps(key,separators=(",",":")).encode()).hexdigest(),
                "first_sample":first,"stop_sample_exclusive":last,"sampling_hz":sampling_hz,
                "label":0 if a.description=="T1" else 1}
        matrices.append(values[:,first:last].copy())
        manifest.append(sample)
        ledger.append({**sample,"status":"included","reason":None})
    return matrices,manifest,ledger
