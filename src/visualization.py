import numpy as np
import matplotlib.pyplot as plt
from scipy.signal import welch


def plot_signal(signal, fs, title="Respiratory signal"):
    time = np.arange(len(signal)) / fs

    plt.figure(figsize=(12, 4))
    plt.plot(time, signal)

    plt.xlabel("Time (s)")
    plt.ylabel("Amplitude (WAV units)")
    plt.title(title)

    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.show()


def plot_spectrum(signal, fs):
    frequencies, power = welch(
        signal,
        fs=fs,
        nperseg=min(len(signal), 30 * fs)
    )

    plt.figure(figsize=(12, 4))
    plt.semilogy(frequencies, power)

    plt.xlabel("Frequency (Hz)")
    plt.ylabel("Power spectral density")
    plt.title("Respiratory signal spectrum")

    plt.xlim(0, 5)
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.show()


def plot_comparison(raw, raw_fs, filtered, filtered_fs):
    raw_time = np.arange(len(raw)) / raw_fs
    filtered_time = np.arange(len(filtered)) / filtered_fs

    fig, axes = plt.subplots(
        2, 1,
        figsize=(13, 7),
        sharex=True
    )

    axes[0].plot(raw_time, raw)
    axes[0].set_title("Original signal")
    axes[0].set_ylabel("Amplitude")

    axes[1].plot(filtered_time, filtered)
    axes[1].set_title("Preprocessed signal")
    axes[1].set_ylabel("Amplitude")
    axes[1].set_xlabel("Time (s)")

    for ax in axes:
        ax.grid(alpha=0.3)

    plt.tight_layout()
    plt.show()