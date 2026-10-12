"""Bounded source waveform access, without dataset semantics or persistence."""

from dataclasses import dataclass
import math
from pathlib import Path
import warnings

import mne
import numpy as np

from neurosignal_lab.domain import IngestionError, ReadLimits
from neurosignal_lab.ingestion.edf import inspect_edf


@dataclass(frozen=True)
class WaveformLimits:
    channels: int = 16
    seconds: float = 30.0
    input_values: int = 250_000
    output_points_per_channel: int = 2000

    def __post_init__(self):
        for name in ("channels", "input_values", "output_points_per_channel"):
            value = getattr(self, name)
            if type(value) is not int or value < 2:
                raise ValueError("Waveform count budgets must be integers >= 2.")
        if not math.isfinite(self.seconds) or self.seconds <= 0:
            raise ValueError("Waveform duration budget must be positive and finite.")


def display_points(values, maximum):
    """Return original sample indices retaining each bin's min/max in time order.

    This is ONLY a display envelope. It is not a uniformly sampled new signal
    and must never be used for spectra, preprocessing, or features.
    """
    if values.size <= maximum:
        return np.arange(values.size)
    edges = np.linspace(0, values.size, maximum // 2 + 1, dtype=int)
    indices = []
    for start, stop in zip(edges[:-1], edges[1:]):
        segment = values[start:stop]
        indices.extend(sorted({start + int(np.argmin(segment)), start + int(np.argmax(segment))}))
    return np.asarray(indices, dtype=int)


def read_signal_window(path: Path, channels: list[int], start: float, stop: float,
                  limits: WaveformLimits = WaveformLimits(), read_limits: ReadLimits = ReadLimits()):
    """Select signal positions (not EDF annotation indices), interval [start,stop).

    Original samples with timestamps inside the interval are returned. All
    timestamps are relative to the first signal sample. Values are volts.
    """
    if (not channels or len(channels) > limits.channels or len(set(channels)) != len(channels)
            or any(type(c) is not int or c < 0 for c in channels)):
        raise IngestionError("Choose distinct valid signal channels within the display budget.")
    if (not math.isfinite(start) or not math.isfinite(stop) or start < 0 or stop <= start
            or stop - start > limits.seconds):
        raise IngestionError("Invalid waveform time range or duration budget exceeded.")
    metadata = inspect_edf(path, read_limits)
    if max(channels) >= len(metadata.channels) or stop > metadata.duration_seconds:
        raise IngestionError("Waveform selection is outside the recording.")
    if len({c.sampling_hz for c in metadata.channels}) != 1:
        raise IngestionError("Mixed-rate waveform access requires an explicit resampling policy; metadata remains available.")
    if any(metadata.channels[c].volts_per_physical_unit is None for c in channels):
        raise IngestionError("Cannot display unknown physical units as volts.")
    fs = metadata.reader_sampling_hz
    first, last = math.ceil(start * fs), math.ceil(stop * fs)
    last = min(last, metadata.reader_sample_count)
    if last <= first or (last - first) * len(channels) > limits.input_values:
        raise IngestionError("Empty waveform selection or decoded display budget exceeded.")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with mne.io.read_raw_edf(path, preload=False, infer_types=False,
                                  stim_channel=None, verbose="WARNING") as raw:
            values = raw.get_data(picks=channels, start=first, stop=last)
    if caught:
        # Metadata retains reader diagnostics. Do not silently serve a waveform
        # after an additional signal-reading warning with unreviewed implications.
        raise IngestionError("Signal reader emitted warnings; review the recording before waveform access.")
    if not np.isfinite(values).all():
        raise IngestionError("Waveform contains nonfinite values.")
    return metadata, first, last, values


def read_waveform(path: Path, channels: list[int], start: float, stop: float,
                  limits: WaveformLimits = WaveformLimits(), read_limits: ReadLimits = ReadLimits()) -> dict:
    metadata,first,last,values=read_signal_window(path,channels,start,stop,limits,read_limits)
    fs=metadata.reader_sampling_hz
    traces = []
    for position, row in zip(channels, values):
        indices = display_points(row, limits.output_points_per_channel)
        traces.append({"signal_position": position, "source_channel_index": metadata.channels[position].index,
                       "original_label": metadata.channels[position].original_label,
                       "sample_indices": (indices + first).tolist(),
                       "times_seconds": ((indices + first) / fs).tolist(), "values_volts": row[indices].tolist()})
    return {"representation": "source_calibrated_voltage", "unit": "V", "sampling_hz": fs,
            "first_sample": first, "stop_sample_exclusive": last,
            "source_samples_per_channel": last - first,
            "display_reduction": "minmax_envelope" if values.shape[1] > limits.output_points_per_channel else "none",
            "not_for_scientific_analysis": True, "traces": traces,
            "findings": [{"code": f.code, "message": f.message} for f in metadata.findings]}
