from pathlib import Path

import numpy as np
from scipy.io import wavfile


def load_signal(path: str | Path):
    fs, samples = wavfile.read(path)

    if np.issubdtype(samples.dtype, np.integer):
        info = np.iinfo(samples.dtype)
        scale = max(abs(info.min), info.max)
        samples = samples.astype(np.float64) / scale
    else:
        samples = samples.astype(np.float64)

    if samples.ndim > 1:
        samples = samples.mean(axis=1)

    return fs, samples