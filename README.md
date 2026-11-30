# Respiratory Response and Recovery after Physical Exercise

Biomedical Signal Processing — Course Project 2026

## Overview

This project investigates respiratory responses to different
types of physical exercise and subsequent recovery using
digital spirometry.

Multiple signal processing methods are explored to estimate
respiratory rate, using video-based measurements as a reference
for validation.

## Research Questions

- How does respiratory rate change following different types
  of physical exercise and during recovery?
- How accurately can respiratory rate be estimated from
  digital spirometry recordings?

## Objectives

- Characterize respiratory activity under resting conditions.
- Analyze respiratory responses to different types of exercise.
- Investigate post-exercise respiratory recovery.
- Compare different respiratory rate estimation methods.
- Validate respiratory rate estimates against video recordings.

## Experimental Conditions

- Normal breathing (baseline).
- Controlled slow breathing.
- Controlled fast breathing.
- Post-plank breathing.
- Post-squat breathing.
- Post-jogging breathing.
- Post-exercise recovery.

## Methodology

1. Signal acquisition and visualization.
2. Signal preprocessing.
3. Respiratory rate estimation:
   - Peak detection.
   - Spectral analysis.
   - Autocorrelation.
4. Video-based reference measurements.
5. Statistical validation.
6. Respiratory response and recovery analysis.

## Literature Review

The scientific background and methodological foundations
are documented in [docs/literature.md](docs/literature.md).

## Installation

pip install -r requirements.txt

## Dependencies

- NumPy
- SciPy
- Matplotlib

## Project Status

Under development.
