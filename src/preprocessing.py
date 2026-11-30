import numpy as np
from scipy.signal import butter, sosfiltfilt


def extract_envelope(signal, fs, window_duration=0.05):
    window_size = round(window_duration * fs)

    n_windows = len(signal) // window_size

    windows = signal[:n_windows * window_size]
    windows = windows.reshape(n_windows, window_size)

    envelope = np.sqrt(np.mean(windows ** 2, axis=1))

    envelope_fs = fs / window_size

    return envelope_fs, envelope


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
    fs, envelope = extract_envelope(signal, fs)
    filtered = bandpass_filter(envelope, fs)

    return fs, filtered