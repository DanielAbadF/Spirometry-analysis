from pathlib import Path

from src.io import load_signal
from src.visualization import plot_signal


path = Path("data/raw/P001/daniel_slow.wav")

fs, signal = load_signal(path)

print(f"File: {path.name}")
print(f"Sampling frequency: {fs} Hz")
print(f"Number of samples: {len(signal)}")
print(f"Duration: {len(signal) / fs:.2f} s")
print(f"Shape: {signal.shape}")
print(f"Minimum amplitude: {signal.min():.2f}")
print(f"Maximum amplitude: {signal.max():.2f}")

plot_signal(signal, fs, path.stem)