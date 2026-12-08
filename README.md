# Robust Respiratory Rate Estimation from Digital Spirometry

![Python](https://img.shields.io/badge/Python-3.14-blue)
![OpenCV](https://img.shields.io/badge/OpenCV-Computer%20Vision-green)
![SciPy](https://img.shields.io/badge/SciPy-Signal%20Processing-blue)
![Project](https://img.shields.io/badge/Project-Biomedical%20Signal%20Processing-orange)

Biomedical Signal Processing — Pázmány Péter Catholic University, 2026.

## Overview

This project investigates respiratory rate (RR) estimation from digital
spirometry recordings using signal processing, computer vision and
independent manual video annotations.

The study compares four respiratory rate estimators, investigates
camera-compensated optical flow as an alternative measurement modality,
and evaluates sensitivity to synchronization uncertainty, additive
noise and nonstationary breathing during post-exercise recovery.

## Main contributions

- Implementation and comparison of four interpretable respiratory
  rate estimators.
- Windowed normalized autocorrelation with robust median aggregation.
- Camera motion compensation using Lucas–Kanade tracking and RANSAC.
- Respiratory motion extraction using signed Farnebäck optical flow.
- Independent manual respiratory phase annotation.
- Experimental harmonic ambiguity mitigation using spatial spectral
  pooling and PCA.
- Acoustic audio-video synchronization and temporal sensitivity analysis.
- Monte Carlo evaluation under additive Gaussian noise.
- Sliding-window analysis of post-exercise respiratory recovery.

## Dataset

The experimental dataset consists of 30 paired WAV and smartphone
video recordings from two participants.

| Condition | Recordings |
| --- | ---: |
| Resting and final baseline | 6 |
| Controlled slow breathing | 2 |
| Controlled fast breathing | 2 |
| Continuous post-exercise recovery | 10 |
| Late recovery | 10 |
| **Total** | **30** |

Exercise conditions include plank, squats, push-ups and running.
Each exercise bout lasted one minute.

All measurements were performed while seated. Videos were recorded
from a handheld frontal camera approximately one meter away.

## Processing pipeline

### WAV-based estimation

    Digital spirometry WAV
              |
              v
    Butterworth band-pass filtering
              |
              v
         RMS envelope
              |
              v
    Smoothing and normalization
              |
              v
    +---------+--------+---------+
    |         |        |         |
    Peaks    ACF     Welch    Robust
    |         |        |         |
    +---------+--------+---------+
              |
              v
       Respiratory rate

### Video-based estimation

    Smartphone video
           |
           v
    Thoracic ROI selection
           |
           v
    Lucas-Kanade background tracking
           |
           v
    RANSAC camera motion compensation
           |
           v
    Signed Farneback optical flow
           |
           v
    Respiratory motion signals
           |
           v
    Period and event estimation

Manual respiratory phase annotation provides a separate reference
without access to the automatic rate estimates.

## Experimental results

### Manual-reference validation

Thirty videos were manually annotated by two observers, producing
32 annotation files, including two shared recordings.

Twenty-nine recordings satisfy the minimum uninterrupted duration
requirement. One additional low-visibility recording was retrospectively
excluded from the primary analysis.

The final primary evaluation contains 28 accepted manual references.

All errors are expressed in breaths per minute.

| Method | MAE | RMSE | Bias | Median AE | Within 2 RPM |
| --- | ---: | ---: | ---: | ---: | ---: |
| Peaks | 14.302 | 19.412 | 13.515 | 8.590 | 7/28 |
| ACF | 3.220 | 9.268 | 2.295 | **0.467** | **23/28** |
| Welch | 8.542 | 13.632 | 5.508 | 1.541 | 17/28 |
| Robust | **2.008** | **5.021** | **0.417** | 0.713 | 22/28 |

Compared with conventional autocorrelation, Robust achieves:

- 37.6% lower mean absolute error.
- 45.8% lower root mean squared error.

ACF nevertheless achieves a smaller median absolute error and a
slightly higher proportion of estimates within 2 breaths/min.

One possible harmonic doubling error accounts for approximately
85.3% of the total squared error of Robust.

These results describe agreement on the recorded dataset and do not
establish population-level statistical superiority.

### Optical flow validation

| Metric | Result |
| --- | ---: |
| Accepted comparisons | 25 |
| MAE | 1.620 RPM |
| RMSE | 3.999 RPM |
| Within 2 RPM | 21/25 |

The optical flow estimator is evaluated against manual annotations
on shared video intervals.

Including the low-visibility recording increases MAE to 2.799 RPM
across 26 comparisons.

The WAV and optical flow results use different comparison intervals
and sample sizes and therefore should not be interpreted as a direct
ranking of measurement modalities.

### Agreement analysis

![Bland-Altman analysis](results/manual_validation_30/all_nominal/bland_altman_rr_robust.png)

The plot above includes all 29 duration-eligible manual references,
including the retrospectively excluded low-visibility recording.

### Noise robustness

The final reference-relative experiment evaluates five input SNR levels,
with 20 independent noise realizations per level and 28 manual references.

This produces 11,200 noisy estimator evaluations.

| Input SNR | Peaks | ACF | Welch | Robust |
| --- | ---: | ---: | ---: | ---: |
| Clean | 14.302 | 3.220 | 8.542 | **2.008** |
| 20 dB | 14.236 | 3.220 | 8.542 | **2.022** |
| 10 dB | 13.310 | 3.226 | 8.542 | **2.009** |
| 5 dB | 12.674 | 3.236 | 7.695 | **2.001** |
| 0 dB | 12.345 | 3.345 | 7.711 | **2.082** |
| -5 dB | 7.976 | 3.742 | 5.471 | **2.489** |

![Noise robustness](results/noise_manual_validation/reference_mae_common.png)

Robust achieves the lowest aggregate MAE and RMSE at every tested
noise level on common valid trials.

![Estimator availability](results/noise_manual_validation/reference_availability.png)

A separate experiment evaluates estimator stability relative to
unperturbed estimates across all 30 WAV recordings.

The experiments characterize sensitivity to additive white Gaussian
noise, not robustness against every possible real-world artifact.

### Synchronization sensitivity

Audio-video alignment is investigated using seven additional shifts:

    -5, -2, -1, 0, +1, +2, +5 seconds

Robust achieves the lowest aggregate MAE across all seven shifts
on the primary reference set, with MAE ranging from 1.795 to
2.121 breaths/min.

The experiment assesses sensitivity to alignment uncertainty but
does not independently verify the synchronization offsets.

### Post-exercise recovery

Respiratory recovery is analyzed using 30-second sliding windows
with a 5-second step.

| Metric | Result |
| --- | ---: |
| Recovery recordings | 20 |
| Analyzed windows | 415 |
| Valid estimates | 409 |
| Continuous recordings with negative slope | 9/10 |
| Continuous recordings with lower final RR | 8/10 |

Local harmonic errors and variable acquisition delays limit
physiological interpretation. Estimator availability does not
necessarily imply estimation accuracy.

## Technologies

- Python
- NumPy
- SciPy
- pandas
- OpenCV
- Matplotlib
- FFmpeg / FFprobe
- Audacity

## Installation

Python 3.14 was used for the recorded experiments.

Install the dependencies:

```bash
python -m pip install -r requirements.txt
```

FFmpeg and FFprobe must be available on PATH for acoustic
synchronization. OpenCV GUI support is required for interactive
video annotation and ROI selection.

## Reproducing the experiments

Full reproduction requires the original WAV and MP4 recordings,
saved annotations, reference tables and acquisition metadata.

These inputs are not necessarily included in the public repository.

Run from the repository root with the required local inputs:

```bash
python batch.py
python validate_manual_combined.py
python manual_sync_sensitivity.py
python noise_manual_validation.py
python noise_analysis.py
python recovery_analysis.py
```

See [VALIDATION.md](VALIDATION.md) for reference selection,
experimental subsets and reproduction requirements.

Synthetic regression checks:

```bash
python test_tracking.py
python test_segments.py
python test_hybrid.py
```

## Repository structure

    src/                           Core algorithms
    data/                          Local acquisition data and metadata
    annotations/                   Automatic and manual annotations
    results/                       Experimental outputs
    docs/                          Methodology and literature review

    batch.py                       Batch WAV analysis
    annotate_batch.py              Video processing
    sync_audio_video.py            Acoustic synchronization
    recover_sync.py                Synchronization refinement
    validate_manual_combined.py    Manual-reference validation
    manual_sync_sensitivity.py     Temporal sensitivity analysis
    noise_manual_validation.py     Final noise experiment
    noise_analysis.py              Stability and historical noise tests
    recovery_analysis.py           Respiratory recovery analysis

Earlier automatic-reference validation experiments are preserved
as development-stage analyses rather than primary results.

## Documentation

- [Signal processing methodology](docs/methodology.md)
- [Validation protocol](VALIDATION.md)
- [Literature review](docs/literature.md)
- [Noise experiment metrics](results/noise_manual_validation/metrics.csv)
- [Synchronization sensitivity metrics](results/manual_sync_sensitivity/metrics.csv)

## Limitations

- Two participants with repeated observations.
- No independent held-out evaluation cohort.
- No calibrated physiological reference.
- Only two recordings annotated by both observers.
- Retrospective exclusion of a low-visibility recording.
- Unresolved audiovisual synchronization for ten recordings.
- Possible respiratory harmonic ambiguity.
- Limited visibility of shallow breathing from frontal video.
- Unmeasured delays between exercise completion and recording.

This is an exploratory academic research project, not a clinically
validated respiratory monitoring system.

## Data availability and privacy

Identifiable recordings, individual annotations and associated
participant metadata are kept locally unless redistribution has
been explicitly authorized.

## Authors

- Daniel Abad Fundora
- András Bures
- Tenifayo Fagbemi

Pázmány Péter Catholic University, Budapest, Hungary.

## Acknowledgments

ChatGPT assisted with programming, debugging and documentation.
Experimental results derive from recorded measurements and
saved analysis outputs.
