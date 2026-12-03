from pathlib import Path

import matplotlib.pyplot as plt

from src.io import load_signal
from src.preprocessing import preprocess


DATA_DIR = Path("data/daniel_day1")

recordings = {
    "Normal": "1_daniel_reference.wav",
    "Fast": "2_daniel_fast.wav",
    "Slow": "3_daniel_slow.wav"
}


def main():
    fig, axes = plt.subplots(
        3, 1, figsize=(12, 8), sharex=True
    )

    for ax, (condition, filename) in zip(
        axes, recordings.items()
    ):
        fs, samples = load_signal(DATA_DIR / filename)
        time, envelope = preprocess(samples, fs)

        ax.plot(time, envelope)
        ax.set_title(condition)
        ax.set_ylabel("Normalized RMS")
        ax.set_xlim(0, 30)
        ax.grid(alpha=0.3)

    axes[-1].set_xlabel("Time (s)")

    fig.suptitle("Respiratory signal envelopes")
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()