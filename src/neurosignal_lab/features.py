"""Hand-engineered signal features. Metadata is never accepted as feature input."""

from dataclasses import dataclass
from neurosignal_lab.domain import ScientificError

import numpy as np

from neurosignal_lab.processing import validate_signal
from neurosignal_lab.spectral import WelchConfig,welch_psd,band_power


@dataclass(frozen=True)
class FeatureConfig:
    bands: tuple[tuple[str,float,float], ...] = (("alpha_8_12",8.0,12.0),("beta_13_30",13.0,30.0))
    welch: WelchConfig = WelchConfig()
    floor_volts_squared: float = 1e-24


def time_features(values,sampling_hz):
    """Population statistics: V, V² as named; no fitted normalization."""
    values=validate_signal(values,sampling_hz)
    return {"mean_V":values.mean(axis=1),"std_V":values.std(axis=1,ddof=0),
            "variance_V2":values.var(axis=1,ddof=0),"rms_V":np.sqrt(np.mean(values**2,axis=1)),
            "peak_to_peak_V":np.ptp(values,axis=1)}


def extract_features(values,sampling_hz,channel_labels,config: FeatureConfig = FeatureConfig()):
    """Channel-major log10 band power relative to 1 V²; deterministic names."""
    values=validate_signal(values,sampling_hz)
    if len(channel_labels)!=len(values) or len(set(channel_labels))!=len(channel_labels):
        raise ScientificError("Feature channel labels must be distinct and match the array.")
    if not config.bands or len({b[0] for b in config.bands})!=len(config.bands):
        raise ScientificError("Feature bands must have distinct names.")
    if not np.isfinite(config.floor_volts_squared) or config.floor_volts_squared<=0:
        raise ScientificError("Power floor must be positive and finite.")
    frequencies,density=welch_psd(values,sampling_hz,config.welch)
    powers=np.stack([band_power(frequencies,density,low,high) for _,low,high in config.bands],axis=1)
    names=tuple(f"{channel}:log10_power_V2:{name}" for channel in channel_labels for name,_,_ in config.bands)
    return np.log10(np.maximum(powers,config.floor_volts_squared)).reshape(-1),names
