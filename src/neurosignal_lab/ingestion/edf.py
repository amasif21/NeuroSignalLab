"""Bounded EDF inspection plus MNE validation, without loading signal arrays.

The small header/TAL reader preserves source facts which MNE normalizes (original
labels, per-channel rates, unspecified annotation durations and out-of-range TALs).
MNE remains the signal reader. Discontinuous EDF+D is explicitly unsupported.
"""

from importlib.metadata import version
import math
from pathlib import Path
import re
import warnings

from neurosignal_lab.domain import (
    Annotation, Channel, Finding, IngestionError, ReadLimits, RecordingMetadata,
)


def _number(text, kind=float):
    try:
        value = kind(text)
        if not math.isfinite(value):
            raise ValueError
        return value
    except (ValueError, OverflowError) as exc:
        raise IngestionError("Invalid numeric EDF metadata.") from exc


def _text(raw):
    try:
        return raw.decode("ascii").strip()
    except UnicodeDecodeError as exc:
        raise IngestionError("EDF header contains unsupported non-ASCII text.") from exc


def _tals(raw, record):
    """Yield timekeeping and event TALs in source order; never sort or clip."""
    if raw and raw[-1] != 0:
        raise IngestionError("Unterminated EDF+ annotation record.")
    for tal in raw.split(b"\x00"):
        if not tal:
            continue
        if not tal.endswith(b"\x14") or b"\x14" not in tal:
            raise IngestionError("Malformed EDF+ annotation.")
        timing, *descriptions = tal[:-1].split(b"\x14")
        timing_fields = timing.split(b"\x15")
        if len(timing_fields) > 2 or not re.fullmatch(rb"[+-]\d+(?:\.\d*)?", timing_fields[0]):
            raise IngestionError("Malformed EDF+ annotation timing.")
        onset = _number(timing_fields[0])
        duration = None
        if len(timing_fields) == 2:
            if not re.fullmatch(rb"\d+(?:\.\d*)?", timing_fields[1]):
                raise IngestionError("Malformed EDF+ annotation duration.")
            duration = _number(timing_fields[1])
        for description in descriptions:
            try:
                yield record, onset, duration, description.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise IngestionError("Invalid EDF+ annotation text encoding.") from exc


def inspect_edf(path: Path, limits: ReadLimits = ReadLimits()) -> RecordingMetadata:
    """Read a bounded, continuous EDF/EDF+ file. Never change the source file."""
    path = Path(path)
    if path.suffix.lower() != ".edf" or not path.is_file():
        raise IngestionError("A regular EDF file is required.")
    size = path.stat().st_size
    if size > limits.file_bytes:
        raise IngestionError("Recording exceeds the configured file-size budget.")
    findings = []
    with path.open("rb") as stream:
        fixed = stream.read(256)
        if len(fixed) != 256 or fixed[:8] != b"0       ":
            raise IngestionError("Unsupported or malformed EDF header.")
        header_size = _number(_text(fixed[184:192]), int)
        reserved = _text(fixed[192:236])
        if reserved.startswith("EDF+D"):
            raise IngestionError("Discontinuous EDF+D is not supported in Phase 2.")
        if reserved.startswith("EDF") and not reserved.startswith("EDF+C"):
            raise IngestionError("Unsupported EDF variant.")
        is_plus = reserved.startswith("EDF+C")
        records = _number(_text(fixed[236:244]), int)
        seconds = _number(_text(fixed[244:252]))
        count = _number(_text(fixed[252:256]), int)
        if not 1 <= count <= limits.channels + 1:
            raise IngestionError("Invalid channel count or channel budget exceeded.")
        if records <= 0 or seconds <= 0:
            raise IngestionError("Positive declared record count and duration are required.")
        if header_size != 256 * (count + 1):
            raise IngestionError("Inconsistent EDF header length.")
        block = stream.read(header_size - 256)
        if len(block) != header_size - 256:
            raise IngestionError("Truncated EDF channel header.")
        columns = []
        offset = 0
        for width in (16, 80, 8, 8, 8, 8, 8, 80, 8, 32):
            columns.append([_text(block[offset + i * width:offset + (i + 1) * width])
                            for i in range(count)])
            offset += width * count
        labels, transducers, units, pmins, pmaxs, dmins, dmaxs, filters, samples, _ = columns
        samples = [_number(value, int) for value in samples]
        if any(value <= 0 for value in samples):
            raise IngestionError("EDF channels must contain samples in every record.")
        record_bytes = 2 * sum(samples)
        if size != header_size + records * record_bytes:
            raise IngestionError("EDF byte count does not match the declared records.")
        annotation_indices = [i for i, label in enumerate(labels) if label == "EDF Annotations"]
        if len(annotation_indices) > 1 or bool(annotation_indices) != is_plus:
            raise IngestionError("Phase 2 requires exactly one annotation channel for EDF+ and none for EDF.")
        channels = []
        for i, label in enumerate(labels):
            if i in annotation_indices:
                continue
            pmin, pmax = _number(pmins[i]), _number(pmaxs[i])
            dmin, dmax = _number(dmins[i], int), _number(dmaxs[i], int)
            if pmin == pmax or not -32768 <= dmin < dmax <= 32767:
                raise IngestionError("Invalid EDF physical/digital calibration range.")
            explicit_type = label.split(" ")[0] if " " in label else None
            known_type = explicit_type.lower() if explicit_type in {"EEG", "EOG", "ECG", "EMG"} else None
            channels.append(Channel(
                i, label, units[i], {"V": 1.0, "mV": 1e-3, "uV": 1e-6}.get(units[i]),
                samples[i] / seconds, records * samples[i], pmin, pmax, dmin, dmax,
                transducers[i], filters[i], known_type, "explicit_label_prefix" if known_type else None,
            ))
        if not channels or len(channels) > limits.channels:
            raise IngestionError("No signal channels or channel budget exceeded.")
        if any(not math.isfinite(c.sampling_hz) for c in channels):
            raise IngestionError("Invalid EDF sampling frequency.")
        estimate = max(c.sample_count for c in channels) * len(channels) * 8
        if estimate > limits.decoded_bytes:
            raise IngestionError("Recording exceeds the configured decoded-array budget.")
        duration = records * seconds
        if not math.isfinite(duration):
            raise IngestionError("Invalid EDF duration.")
        source_events = []
        start_offset = 0.0
        if annotation_indices:
            index = annotation_indices[0]
            annotation_offset = 2 * sum(samples[:index])
            for record in range(records):
                stream.seek(header_size + record * record_bytes + annotation_offset)
                raw = stream.read(2 * samples[index])
                tals = iter(_tals(raw, record))
                first = next(tals, None)
                if first is None or first[3] != "" or first[2] is not None:
                    raise IngestionError("Missing EDF+ record timekeeping annotation.")
                if record == 0:
                    start_offset = first[1]
                    if not 0 <= start_offset < 1:
                        raise IngestionError("Unsupported EDF+ start offset.")
                if not math.isclose(first[1], start_offset + record * seconds, abs_tol=1e-7, rel_tol=0):
                    raise IngestionError("Discontinuous timing in a declared continuous EDF+ file.")
                for tal in tals:
                    if tal[3] != "":
                        if len(source_events) >= limits.annotations:
                            raise IngestionError("Annotation budget exceeded.")
                        source_events.append(tal)
    annotations = tuple(Annotation(i, record, onset, onset - start_offset, dur, text)
                        for i, (record, onset, dur, text) in enumerate(source_events))
    if len({c.sampling_hz for c in channels}) > 1:
        findings.append(Finding("mixed_sampling", "Source signal rates differ; MNE's logical grid uses the highest rate. No signal arrays were requested."))
    if len({c.original_label for c in channels}) != len(channels):
        findings.append(Finding("duplicate_labels", "Source labels are duplicated; use source channel indices for identity."))
    if any(c.volts_per_physical_unit is None for c in channels):
        findings.append(Finding("unknown_units", "Some physical units cannot be interpreted as volts."))
    if any(c.channel_type is None for c in channels):
        findings.append(Finding("unknown_channel_types", "Unprefixed labels do not establish physiological channel type; MNE's default EEG type is not evidence."))
    if any(a.onset_seconds < 0 or a.onset_seconds + (a.duration_seconds or 0) > duration + 1e-7 for a in annotations):
        findings.append(Finding("annotation_outside_recording", "Source annotations extend outside the recording; preserved without clipping."))
    if any(b.onset_seconds < a.onset_seconds for a, b in zip(annotations, annotations[1:])):
        findings.append(Finding("annotation_order", "Annotations are not chronological; source order was preserved."))
    findings.append(Finding("unknown_reference_montage", "Reference, montage and timestamp timezone are not established by this reader."))
    import mne

    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            with mne.io.read_raw_edf(path, preload=False, infer_types=False,
                                     stim_channel=None, verbose="WARNING") as raw:
                names = tuple(raw.ch_names)
                types = tuple(raw.get_channel_types())
                sfreq, nsamples = float(raw.info["sfreq"]), int(raw.n_times)
                if (len(names) != len(channels) or nsamples != max(c.sample_count for c in channels)
                        or not math.isclose(sfreq, max(c.sampling_hz for c in channels), rel_tol=1e-12)):
                    raise IngestionError("MNE and EDF structural metadata disagree.")
                # MNE may sort, clip, or discard source annotations. Keep the source
                # TALs authoritative and expose any normalization as a finding.
                expected = sorted((a.onset_seconds, a.duration_seconds or 0.0, a.description) for a in annotations)
                observed = sorted(zip(raw.annotations.onset, raw.annotations.duration, raw.annotations.description))
                matches = len(expected) == len(observed) and all(
                    math.isclose(a[0], b[0], abs_tol=1e-7, rel_tol=0)
                    and math.isclose(a[1], b[1], abs_tol=1e-7, rel_tol=0) and a[2] == b[2]
                    for a, b in zip(expected, observed))
                if not matches:
                    findings.append(Finding("reader_annotation_normalization", "MNE's annotation view differs from preserved source TALs."))
        for warning in caught:
            # Retain useful diagnostics without exposing the private staging path.
            message = str(warning.message).replace(str(path), "<recording>")
            message = message.replace(path.as_posix(), "<recording>").replace(path.name, "<recording>")
            findings.append(Finding("reader_warning", f"{warning.category.__name__}: {message}"))
    except IngestionError:
        raise
    except (ValueError, EOFError) as exc:
        # Known parsing failures retain their cause for local diagnostics. Do not
        # disguise TypeError, AssertionError, memory failures or other defects.
        raise IngestionError("MNE could not parse the EDF recording.") from exc
    return RecordingMetadata(
        "EDF+C" if is_plus else "EDF", duration, records, seconds,
        _text(fixed[168:176]), _text(fixed[176:184]), start_offset, None, None, None,
        tuple(channels), annotations, names, types, sfreq, nsamples, estimate,
        version("mne"), tuple(findings),
    )
