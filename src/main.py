from pathlib import Path

from src.io import load_signal
from src.preprocessing import preprocess_signal
from src.visualization import (
    plot_signal,
    plot_spectrum,
    plot_comparison
)


path = Path("data/raw/P001/daniel_slow.wav")

fs, signal = load_signal(path)

print(f"File: {path.name}")
print(f"Sampling frequency: {fs} Hz")
print(f"Number of samples: {len(signal)}")
print(f"Duration: {len(signal) / fs:.2f} s")
print(f"Shape: {signal.shape}")
print(f"Minimum amplitude: {signal.min():.2f}")
print(f"Maximum amplitude: {signal.max():.2f}")

plot_signal(signal, fs, "Original respiratory signal")
plot_spectrum(signal, fs)

# Enable after confirming that the WAV contains
# a direct respiratory waveform.
apply_preprocessing = False

if apply_preprocessing:
    filtered_fs, filtered = preprocess_signal(signal, fs)

    print(f"New sampling frequency: {filtered_fs} Hz")
    print(f"Number of samples: {len(filtered)}")

    plot_comparison(signal, fs, filtered, filtered_fs)
    plot_spectrum(filtered, filtered_fs)