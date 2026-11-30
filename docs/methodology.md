# Signal Processing Methodology
Implement respiratory signal preprocessing
## 1. Signal Preprocessing

Respiratory recordings are initially inspected in both the
time and frequency domains.

For direct respiratory waveforms, the proposed preprocessing
pipeline consists of:

- Resampling to 20 Hz using polyphase filtering.
- Butterworth band-pass filtering between 0.05 and 2 Hz.
- Forward-backward filtering to avoid phase distortion.

The preprocessing strategy is informed by the respiratory
signal processing framework presented by Charlton et al. (2016).

However, the filter parameters are adapted to the characteristics
of the spirometry recordings and are subject to experimental
evaluation.

Preprocessing is performed before signal segmentation to reduce
filter boundary artifacts within individual analysis windows.

## References

Charlton et al. (2016).
https://doi.org/10.1088/0967-3334/37/4/610

See [Literature Review](literature.md) for additional references.
