import numpy as np
from scipy.io import wavfile


def load_signal(path):
    fs, signal = wavfile.read(path)

    signal = signal.astype(np.float64)

    return fs, signal