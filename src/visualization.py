import numpy as np
import matplotlib.pyplot as plt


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