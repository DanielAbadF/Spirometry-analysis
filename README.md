# Respiratory Rate Estimation and Post-Exercise Recovery

Biomedical Signal Processing — Course Project 2026

## Overview

This project compares temporal and spectral respiratory rate (RR) estimators
on WAV recordings acquired using digital spirometry. It also examines
video-derived respiratory references, sensitivity to additive noise and
post-exercise recovery. RR is reported in breaths per minute (RPM).

The dataset contains 30 included recordings from two participants (15 each),
with paired videos, resting and controlled breathing, and recovery after
plank, squats, push-ups or running. Two additional metadata entries are
excluded from analysis (`include=0`). The exercise bouts lasted one minute.
The 20 recovery recordings comprise 10 continuous and 10 late-recovery
measurements; separate recordings are not concatenated.

## Methods

- Fourth-order Butterworth band-pass filtering (100–1500 Hz), RMS envelope
  at approximately 50 Hz, Gaussian smoothing and percentile normalization.
- Four RR estimators: peak detection, autocorrelation (ACF), Welch power
  spectral density and windowed normalized ACF with median aggregation (Robust).
- Video reference extraction using signed Farnebäck flow, Lucas–Kanade
  background tracking, RANSAC camera compensation and tracking fallbacks.
- Acoustic cross-correlation for candidate synchronization; complementary
  pixel-intensity analysis and partial visual review for reference quality.
- Experimental video variant with spatial spectral pooling, PCA,
  frequency-selective filtering and harmonic screening.
- Monte Carlo additive white Gaussian noise experiments and sliding-window
  recovery analysis.

## Results

The following MAEs (RPM) are descriptive comparisons against video-derived
reference estimates, not clinical ground truth.

| Method | Initial screened set (7) | Extended set (9) | Exploratory set (11) |
| --- | ---: | ---: | ---: |
| Peaks | 6.022 | 7.381 | 9.077 |
| ACF | 0.997 | 5.612 | 4.791 |
| Welch | 3.128 | 4.442 | 3.765 |
| Robust | 1.165 | 1.050 | 1.044 |

On the extended set, Robust had RMSE 1.336 RPM and bias −0.672 RPM.
ACF performed best on the initial screened set. The ranking is influenced
by a small number of large errors; no population-level superiority is
established.

The noise experiment uses all 30 WAVs for stability and the original 14
automatic references for reference-relative error (five added-noise SNRs,
20 realizations each, seed 42). Those references are not the extended set.
The recovery analysis contains 415 local windows across 20 recordings;
9 of 10 continuous-recovery recordings have negative estimated slopes.
Local harmonic errors and uncertain baseline values limit physiological
interpretation.

## Setup

Run from the repository root. Python 3.14 was used for the recorded local
experiments. Install the dependencies with:

```cmd
py -m pip install -r requirements.txt
```

FFmpeg and FFprobe must be available on PATH for acoustic synchronization.
OpenCV GUI support is needed for interactive ROI selection and video review.
See [VALIDATION.md](VALIDATION.md) for the video workflow and input
requirements. The original WAV and MP4 files must be available locally
under `data/` to rerun processing that uses them.

## Reproducing the analyses

With the saved manifest, annotations, tracking diagnostics and video audit
outputs present, the following commands reproduce the analysis stages.
Do not reset the manifest or overwrite saved reference files simply to
rerun downstream experiments.

```cmd
py batch.py
py validate.py --candidates
py final_video_validation.py
py extended_video_validation.py
py noise_analysis.py
py recovery_analysis.py
```

The extended validation depends on both the original screened validation
and the saved harmonic audit files (including motion NPZ files). The noise
analysis depends on `results/validation_candidates/comparisons.csv`.
For upstream video processing and synchronization, see [VALIDATION.md](VALIDATION.md).

Synthetic regression checks:

```cmd
py test_tracking.py
py test_segments.py
py test_hybrid.py
```

## Repository guide

| Path | Purpose |
| --- | --- |
| `src/` | Signal loading, preprocessing, estimators, video motion and plotting |
| `data/metadata.csv` | Recording conditions, sessions and inclusion flags |
| `video_pairs.csv` | Pairing, ROI coordinates, candidate offsets and intervals |
| `annotations/` | Automatic candidate events and saved visual confirmations |
| `results/` | Derived outputs, intermediate inputs and experiment metrics |
| `docs/` | Methodology and literature review |

Detailed methods: [docs/methodology.md](docs/methodology.md). Scientific
background: [docs/literature.md](docs/literature.md).

## Limitations and data access

This is an exploratory course study with repeated measurements from only two
participants. Of the original seven screened references, two have saved manual
confirmations, one has a reported visual confirmation, and four have
automatic visual agreement. Two additional references were selected after
experimental video-method development; another two have lower confidence.
Synchronization is approximate, and visual methods share the same video.
Harmonic and local estimation errors remain possible. There is no independent
held-out participant cohort or clinical validation.

Keep participant recordings, identifying metadata and preview frames private
unless the participants have explicitly consented to their redistribution.
Only share papers where the license permits it; use DOI links otherwise.
A public release should use de-identified data and a reviewed Git history.
