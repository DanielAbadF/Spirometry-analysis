import numpy as np
from scipy.signal import butter, sosfiltfilt
from scipy.ndimage import gaussian_filter1d


def bandpass_filter(samples, fs, low=100, high=1500):
    sos = butter(
        4,
        [low, high],
        btype="bandpass",
        fs=fs,
        output="sos"
    )

    return sosfiltfilt(sos, samples)


def rms_envelope(samples, fs, envelope_fs=50):
    block_size = round(fs / envelope_fs)
    n_blocks = len(samples) // block_size

    blocks = samples[:n_blocks * block_size]
    blocks = blocks.reshape(n_blocks, block_size)

    envelope = np.sqrt(np.mean(blocks ** 2, axis=1))
    time = (np.arange(n_blocks) + 0.5) * block_size / fs

    return time, envelope


def preprocess(samples, fs, envelope_fs=50):
    filtered = bandpass_filter(samples, fs)

    time, envelope = rms_envelope(
        filtered, fs, envelope_fs
    )

    envelope = gaussian_filter1d(
        envelope,
        sigma=0.1 * fs / round(fs / envelope_fs)
    )

    scale = np.percentile(envelope, 95)

    if scale > 0:
        envelope /= scale

    return time, envelope