"""Welch density and explicit derived measures for uniformly sampled volt arrays."""

from dataclasses import dataclass
from neurosignal_lab.domain import ScientificError

import numpy as np
from scipy import signal

from neurosignal_lab.processing import validate_signal


@dataclass(frozen=True)
class WelchConfig:
    segment_samples: int = 160
    overlap_samples: int = 80
    detrend: bool = True


def welch_psd(values, sampling_hz, config: WelchConfig = WelchConfig()):
    values = validate_signal(values, sampling_hz)
    if (type(config.segment_samples) is not int or not 2 <= config.segment_samples <= values.shape[-1]
            or type(config.overlap_samples) is not int or not 0 <= config.overlap_samples < config.segment_samples
            or type(config.detrend) is not bool):
        raise ScientificError("Invalid Welch segment/overlap/detrending configuration.")
    return signal.welch(values, fs=sampling_hz, window=signal.get_window("hann",config.segment_samples,fftbins=True),
                        nperseg=config.segment_samples, noverlap=config.overlap_samples,
                        nfft=config.segment_samples, detrend="constant" if config.detrend else False,
                        scaling="density", return_onesided=True, average="mean",axis=-1)


def validate_psd(frequencies, density):
    frequencies=np.asarray(frequencies,dtype=float)
    density=np.asarray(density,dtype=float)
    if (frequencies.ndim!=1 or frequencies.size<2 or density.ndim!=2
            or density.shape[1]!=frequencies.size or not np.isfinite(frequencies).all()
            or frequencies[0]<0 or not np.all(np.diff(frequencies)>0)
            or not np.isfinite(density).all() or np.any(density<0)):
        raise ScientificError("Invalid frequency grid or PSD density.")
    return frequencies,density


def band_power(frequencies,density,low,high):
    """Trapezoidal integral in V² with linearly interpolated band endpoints."""
    frequencies,density=validate_psd(frequencies,density)
    if not frequencies[0] <= low < high <= frequencies[-1]:
        raise ScientificError("Band must lie within the available frequency grid.")
    grid=np.r_[low,frequencies[(frequencies>low)&(frequencies<high)],high]
    return np.asarray([np.trapezoid(np.interp(grid,frequencies,row),grid) for row in density])


def relative_band_power(frequencies,density,low,high,total_low,total_high):
    if not total_low <= low < high <= total_high:
        raise ScientificError("Feature band must be within its denominator range.")
    denominator=band_power(frequencies,density,total_low,total_high)
    if np.any(denominator<=0):
        raise ScientificError("Relative power is undefined for zero total power.")
    return band_power(frequencies,density,low,high)/denominator


def spectral_summary(frequencies,density,low,high):
    """Bin-peak Hz and normalized discrete-bin Shannon entropy (dimensionless).

    Entropy depends on the frequency grid and selected inclusive range. It is
    not differential entropy or a clinical measure. Zero power is undefined.
    """
    frequencies,density=validate_psd(frequencies,density)
    if not frequencies[0] <= low < high <= frequencies[-1]:
        raise ScientificError("Invalid summary frequency range.")
    if not np.allclose(np.diff(frequencies),np.diff(frequencies)[0],rtol=1e-10,atol=1e-12):
        raise ScientificError("Discrete-bin entropy requires a uniform frequency grid.")
    keep=(frequencies>=low)&(frequencies<=high)
    if keep.sum()<2:
        raise ScientificError("Summary requires at least two frequency bins.")
    bins=density[:,keep]
    if np.any(bins.sum(axis=1)<=0):
        raise ScientificError("Peak/entropy is undefined for zero power.")
    probabilities=bins/bins.sum(axis=1,keepdims=True)
    logp=np.zeros_like(probabilities)
    np.log(probabilities,out=logp,where=probabilities>0)
    return {"dominant_hz":frequencies[keep][bins.argmax(axis=1)],
            "normalized_entropy":-(probabilities*logp).sum(axis=1)/np.log(keep.sum())}
