import numpy as np
import pytest

from neurosignal_lab.processing import ProcessingConfig,process_signal
from neurosignal_lab.spectral import WelchConfig,welch_psd,band_power,relative_band_power,spectral_summary


def sine(hz,amplitude=1,seconds=20,fs=160):
    return amplitude*np.sin(2*np.pi*hz*np.arange(seconds*fs)/fs)


def test_filter_preserves_passband_suppresses_stopband_and_does_not_mutate():
    values=np.stack([sine(15),sine(2),sine(60)])
    original=values.copy()
    output,fs,history=process_signal(values,160,ProcessingConfig(low_hz=8,high_hz=30))
    rms=np.sqrt(np.mean(output[:,800:-800]**2,axis=1))
    assert rms[0]==pytest.approx(1/np.sqrt(2),rel=.02)
    assert rms[1]<.001 and rms[2]<.001
    assert np.array_equal(values,original)
    assert fs==160 and history["learned_transform"] is False


def test_notch_reduces_line_frequency_without_removing_other_frequency():
    output,_,_=process_signal(np.stack([sine(60),sine(15)]),160,ProcessingConfig(notch_hz=60))
    rms=np.sqrt(np.mean(output[:,800:-800]**2,axis=1))
    assert rms[0]<.001
    assert rms[1]>.70


def test_reference_is_explicit_and_as_recorded_is_independent_copy():
    values=np.stack([sine(10)+2,sine(10)+4])
    output,_,_=process_signal(values,160,ProcessingConfig())
    assert np.array_equal(output,values) and not np.shares_memory(output,values)
    referenced,_,_=process_signal(values,160,ProcessingConfig(reference="common_average"))
    assert referenced[0]==pytest.approx(-np.ones(values.shape[1]))
    assert referenced.sum(axis=0)==pytest.approx(np.zeros(values.shape[1]),abs=1e-14)


def test_polyphase_preserves_duration_and_low_frequency_and_suppresses_alias():
    output,fs,history=process_signal(np.stack([sine(10),sine(60)]),160,ProcessingConfig(target_hz=80))
    assert output.shape==(2,1600) and fs==80
    assert output[0,100:-100]==pytest.approx(sine(10,fs=80)[100:-100],abs=.002)
    assert np.sqrt(np.mean(output[1,100:-100]**2))<.003
    assert history["operations"][0]["anti_alias_filter"]


@pytest.mark.parametrize("config",[ProcessingConfig(low_hz=8),ProcessingConfig(low_hz=30,high_hz=8),
    ProcessingConfig(low_hz=8,high_hz=80),ProcessingConfig(order=True),ProcessingConfig(notch_hz=80),
    ProcessingConfig(notch_hz=60,notch_q=0),ProcessingConfig(target_hz=float("nan")),
    ProcessingConfig(target_hz=20000),ProcessingConfig(reference="inferred")])
def test_invalid_processing_rejected(config):
    with pytest.raises(ValueError):
        process_signal(sine(10)[None],160,config)


def test_known_sine_power_frequency_units_and_relative_power():
    frequencies,density=welch_psd(sine(10,amplitude=20e-6)[None],160)
    assert frequencies[1]-frequencies[0]==1
    assert band_power(frequencies,density,8,12)[0]==pytest.approx((20e-6)**2/2,rel=1e-10)
    assert relative_band_power(frequencies,density,8,12,0,80)[0]==pytest.approx(1)
    summary=spectral_summary(frequencies,density,0,80)
    assert summary["dominant_hz"][0]==10
    assert 0<summary["normalized_entropy"][0]<.4


def test_entropy_limits_and_fractional_band_integral():
    frequencies=np.arange(6,dtype=float)
    uniform=np.ones((1,6))
    assert band_power(frequencies,uniform,.5,3.75)[0]==pytest.approx(3.25)
    assert spectral_summary(frequencies,uniform,0,5)["normalized_entropy"][0]==pytest.approx(1)
    single=np.array([[0,0,7,0,0,0]])
    assert spectral_summary(frequencies,single,0,5)["normalized_entropy"][0]==0
    with pytest.raises(ValueError,match="zero power"):
        spectral_summary(frequencies,np.zeros((1,6)),0,5)
    with pytest.raises(ValueError,match="zero total"):
        relative_band_power(frequencies,np.zeros((1,6)),1,2,0,5)


@pytest.mark.parametrize("config",[WelchConfig(4000,80),WelchConfig(160,160),WelchConfig(160,-1),WelchConfig(1,0)])
def test_invalid_welch_configuration_does_not_silently_shorten_segments(config):
    with pytest.raises(ValueError):
        welch_psd(sine(10)[None],160,config)


@pytest.mark.parametrize("low,high",[(-1,10),(8,81),(12,8),(8,float("nan"))])
def test_invalid_band_ranges(low,high):
    frequencies,density=welch_psd(sine(10)[None],160)
    with pytest.raises(ValueError):
        band_power(frequencies,density,low,high)
