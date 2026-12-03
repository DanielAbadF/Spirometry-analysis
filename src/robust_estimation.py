import numpy as np
from scipy.signal import correlate, detrend, find_peaks


def estimate_window_rr(envelope, fs, min_rr=6, max_rr=80):
    """Estimate the dominant repetition rate in one envelope window."""
    x = detrend(np.sqrt(np.maximum(envelope, 0)))
    if np.std(x) < 1e-10:
        return np.nan, np.nan

    acf = correlate(x, x, mode="full", method="fft")[len(x) - 1:]
    energy = np.r_[0.0, np.cumsum(x ** 2)]
    lags = np.arange(len(x))
    denominator = np.sqrt(energy[len(x) - lags] * (energy[-1] - energy[lags]))
    acf = np.divide(acf, denominator, out=np.zeros_like(acf), where=denominator > 0)

    min_lag = int(np.ceil(60 * fs / max_rr))
    max_lag = min(int(60 * fs / min_rr), len(x) // 3)
    peaks, _ = find_peaks(acf)
    peaks = peaks[(peaks >= min_lag) & (peaks <= max_lag)]
    if len(peaks) == 0:
        return np.nan, np.nan

    best = np.max(acf[peaks])
    if best < 0.2:
        return np.nan, best

    # Prefer the shortest period with nearly maximal repeatability.
    lag = peaks[acf[peaks] >= 0.9 * best][0]
    return 60 * fs / lag, acf[lag]


def estimate_rr_robust(envelope, fs, window_s=30, step_s=15):
    """Return the median of valid local estimates and their diagnostics."""
    window = round(window_s * fs)
    step = round(step_s * fs)
    if len(envelope) < window:
        return np.nan, np.array([]), np.array([]), np.array([])

    times, rates, scores = [], [], []
    for start in range(0, len(envelope) - window + 1, step):
        rr, score = estimate_window_rr(envelope[start:start + window], fs)
        times.append((start + window / 2) / fs)
        rates.append(rr)
        scores.append(score)

    rates = np.asarray(rates)
    valid = rates[np.isfinite(rates)]
    rr = np.median(valid) if len(valid) else np.nan
    return rr, np.asarray(times), rates, np.asarray(scores)
