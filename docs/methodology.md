# Signal Processing Methodology

## Signal Inspection

The original WAV recordings contain single-channel
floating-point signals sampled at 48 kHz.

Preliminary spectral analysis indicates that most
of the signal power is concentrated between
100 and 2000 Hz.

Therefore, direct low-frequency filtering of the
original waveform is not suitable for extracting
respiratory periodicity.

## Envelope Extraction

The RMS amplitude is calculated over consecutive,
non-overlapping windows of 50 ms.

This produces an amplitude envelope sampled at
20 Hz while preserving low-frequency variations
associated with respiratory activity.

## Filtering

A Butterworth band-pass filter with cutoff
frequencies of 0.05 and 2 Hz is applied to the
extracted envelope.

Forward-backward filtering is used to avoid
phase distortion.

The selected parameters are based on preliminary
inspection of the acquired signals and will be
evaluated against video-based reference measurements.

## References

Charlton et al. (2016).
https://doi.org/10.1088/0967-3334/37/4/610

Massaroni et al. (2019).
https://doi.org/10.3390/s19040908

See [Literature Review](literature.md).

