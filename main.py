from pathlib import Path

from src.io import load_signal
from src.preprocessing import extract_envelope, bandpass_filter
from src.visualization import plot_signal


path = Path("data/raw/P001/daniel_slow(2).wav")

fs, signal = load_signal(path)

print(f"File: {path.name}")
print(f"Sampling frequency: {fs} Hz")
print(f"Duration: {len(signal) / fs:.2f} s")

envelope_fs, envelope = extract_envelope(signal, fs)
filtered = bandpass_filter(envelope, envelope_fs)

print(f"Envelope sampling frequency: {envelope_fs} Hz")
print(f"Envelope samples: {len(envelope)}")

plot_signal(signal[:5 * fs], fs, "Original signal (first 5 s)")
plot_signal(envelope, envelope_fs, "RMS envelope")
plot_signal(filtered, envelope_fs, "Filtered envelope")