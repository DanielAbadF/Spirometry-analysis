import numpy as np
from scipy.signal import find_peaks, correlate, welch


def estimate_rr_peaks(envelope, fs):
    peaks, _ = find_peaks(
        envelope,
        distance=0.6 * fs,
        prominence=0.2
    )

    if len(peaks) < 2:
        return np.nan, peaks

    intervals = np.diff(peaks) / fs
    rr = 60 / np.median(intervals)

    return rr, peaks


def estimate_rr_autocorrelation(envelope, fs):
    centered = envelope - np.mean(envelope)

    acf = correlate(centered, centered, method="fft")
    acf = acf[len(centered) - 1:]

    if acf[0] <= 0:
        return np.nan

    acf /= acf[0]

    min_lag = int(np.ceil(fs * 60 / 80))
    max_lag = int(fs * 60 / 6)

    peaks, _ = find_peaks(acf)

    valid = peaks[
        (peaks >= min_lag) &
        (peaks <= max_lag) &
        (acf[peaks] > 0)
    ]

    if len(valid) == 0:
        return np.nan

    strongest = np.max(acf[valid])

    candidates = valid[
        acf[valid] >= 0.8 * strongest
    ]

    lag = candidates[0]

    return 60 * fs / lag


def estimate_rr_welch(envelope, fs):
    frequencies, psd = welch(
        envelope,
        fs=fs,
        nperseg=min(len(envelope), int(30 * fs))
    )

    valid = (
        (frequencies >= 6 / 60) &
        (frequencies <= 80 / 60)
    )

    if not np.any(valid):
        return np.nan

    dominant = frequencies[valid][np.argmax(psd[valid])]

    return dominant * 60