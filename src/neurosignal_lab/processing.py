"""Explicit offline operations on channel-by-time volt arrays. No fitted state."""

from dataclasses import asdict, dataclass
from fractions import Fraction
import math

from neurosignal_lab.domain import ScientificError

import numpy as np
from scipy import signal


def validate_signal(values, sampling_hz):
    values = np.asarray(values, dtype=np.float64)
    if (values.ndim != 2 or not values.shape[0] or values.shape[1] < 2
            or not np.isfinite(values).all()):
        raise ScientificError("Signal must be a finite channel-by-time array with at least two samples.")
    if isinstance(sampling_hz, bool) or not math.isfinite(sampling_hz) or sampling_hz <= 0:
        raise ScientificError("Sampling frequency must be positive and finite.")
    return values


def _zero_phase(sos,values):
    padlen=3*(2*len(sos)+1-min(int((sos[:,2]==0).sum()),int((sos[:,5]==0).sum())))
    if values.shape[-1]<=padlen:
        raise ScientificError("Signal is too short for the selected filter padding.")
    return signal.sosfiltfilt(sos,values,axis=-1,padtype="odd",padlen=padlen)


@dataclass(frozen=True)
class ProcessingConfig:
    low_hz: float | None = None
    high_hz: float | None = None
    order: int = 4
    notch_hz: float | None = None
    notch_q: float = 30.0
    target_hz: float | None = None
    # No reference can be inferred. 'as_recorded' preserves the input reference.
    reference: str = "as_recorded"


def process_signal(values, sampling_hz, config: ProcessingConfig):
    """Return (new volt array, output sampling Hz, explicit operation history).

    Order: optional common average, notch, band-pass, polyphase resampling.
    Zero-phase filtering uses future samples from this same recording. It is
    unsuitable for a causal online claim. No normalization is learned here.
    """
    source = validate_signal(values, sampling_hz)
    if config.reference not in {"as_recorded", "common_average"}:
        raise ScientificError("Unsupported reference policy.")
    if type(config.order) is not int or not 1 <= config.order <= 8:
        raise ScientificError("Filter order must be an integer from 1 to 8.")
    if (config.low_hz is None) != (config.high_hz is None):
        raise ScientificError("Band-pass needs both frequency limits.")
    if config.low_hz is not None and not 0 < config.low_hz < config.high_hz < sampling_hz/2:
        raise ScientificError("Band-pass limits must be ordered and below Nyquist.")
    if config.notch_hz is not None and (not 0 < config.notch_hz < sampling_hz/2
            or not math.isfinite(config.notch_q) or config.notch_q <= 0):
        raise ScientificError("Invalid notch frequency or quality factor.")
    output = source.copy()
    operations = []
    if config.reference == "common_average":
        if len(output) < 2:
            raise ScientificError("Common average needs at least two channels.")
        output -= output.mean(axis=0, keepdims=True)
        operations.append({"operation":"common_average", "scope":"supplied_channels_each_timepoint"})
    if config.notch_hz is not None:
        b, a = signal.iirnotch(config.notch_hz, config.notch_q, fs=sampling_hz)
        output = _zero_phase(signal.tf2sos(b,a),output)
        operations.append({"operation":"notch", "hz":config.notch_hz, "q":config.notch_q, "phase":"forward_backward"})
    if config.low_hz is not None:
        sos = signal.butter(config.order, [config.low_hz,config.high_hz], btype="bandpass", fs=sampling_hz, output="sos")
        output = _zero_phase(sos,output)
        operations.append({"operation":"butterworth_bandpass", "prototype_order":config.order,
                           "low_hz":config.low_hz, "high_hz":config.high_hz, "phase":"forward_backward", "padding":"odd"})
    output_hz = sampling_hz
    if config.target_hz is not None:
        if not math.isfinite(config.target_hz) or config.target_hz <= 0:
            raise ScientificError("Target sampling frequency must be positive and finite.")
        ratio = Fraction(str(config.target_hz)) / Fraction(str(sampling_hz))
        if max(ratio.numerator,ratio.denominator) > 1000 or ratio > 8:
            raise ScientificError("Resampling ratio exceeds the supported computational budget.")
        output = signal.resample_poly(output,ratio.numerator,ratio.denominator,axis=-1,
                                      window=("kaiser",5.0),padtype="constant")
        output_hz = config.target_hz
        operations.append({"operation":"resample_poly", "up":ratio.numerator,"down":ratio.denominator,
                           "window":["kaiser",5.0],"padding":"constant", "anti_alias_filter":True})
    if not np.isfinite(output).all():
        raise ScientificError("Processing produced nonfinite values.")
    return output, output_hz, {"configuration":asdict(config),"operations":operations,
                              "input_unit":"V","output_unit":"V", "learned_transform":False,
                              "input_samples":source.shape[1],"output_samples":output.shape[1],
                              "input_hz":sampling_hz,"output_hz":output_hz}
