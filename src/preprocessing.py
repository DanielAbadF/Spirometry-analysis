from math import gcd

import numpy as np
from scipy.signal import butter, sosfiltfilt, resample_poly


def resample_signal(signal, fs, target_fs=20):
    if fs <= target_fs:
        return fs, signal

    factor = gcd(fs, target_fs)

    signal = resample_poly(
        signal,
        target_fs // factor,
        fs // factor
    )

    return target_fs, signal


def bandpass_filter(signal, fs, lowcut=0.05, highcut=2.0):
    sos = butter(
        2,
        [lowcut, highcut],
        btype="bandpass",
        fs=fs,
        output="sos"
    )

    return sosfiltfilt(sos, signal)


def preprocess_signal(signal, fs):
    """
    Preprocess a direct respiratory waveform.

    Methodological reference:
    Charlton et al. (2016).
    https://doi.org/10.1088/0967-3334/37/4/610
    """
    signal = np.asarray(signal, dtype=np.float64)

    if signal.ndim != 1:
        raise ValueError("Expected a single-channel signal.")

    fs, signal = resample_signal(signal, fs)
    signal = bandpass_filter(signal, fs)

    return fs, signal