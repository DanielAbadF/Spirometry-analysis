# Validation and Reproducibility

## 1. Validation strategy

The final evaluation uses independent manual respiratory phase
annotations from smartphone videos.

Earlier automatic video reference experiments are retained as
development-stage analyses and are not considered the primary
validation results.

## 2. Manual reference construction

Two observers annotated 16 recordings each, including two shared
recordings, producing 32 annotation files for 30 videos.

Respiratory phases were annotated without displaying automatic
respiratory events or WAV-based rate estimates.

The annotation categories include:

- Breathing in.
- Breathing out.
- Uncertain.
- Other non-respiratory activity.

The transition from inspiration to expiration defines a respiratory
event corresponding approximately to maximum thoracic expansion.

Uncertain and non-respiratory intervals interrupt event sequences.

For N consecutive same-phase respiratory events:

$$
RR = \frac{60(N-1)}{t_N-t_1}
$$

The longest uninterrupted event sequence within the nominal
audio-video overlap is selected.

A reference must contain:

- At least three respiratory events.
- At least 30 seconds between the first and last events.
- No intervening uncertain or non-respiratory intervals.

## 3. Reference acceptance

| Stage | Recordings |
| --- | ---: |
| Acquired paired recordings | 30 |
| Manually annotated recordings | 30 |
| Duration-eligible references | 29 |
| Accepted primary references | 28 |

Two recordings are excluded from the primary analysis:

- P1 late recovery after squats, session 2: insufficient
  uninterrupted annotation duration (25.20 seconds).
- P2 late recovery after push-ups: insufficient visibility
  of respiratory movement.

The visibility exclusion was retrospective and followed
discrepancy review.

Results including the low-visibility recording are retained
to quantify sensitivity to this decision.

## 4. Synchronization evidence

Audio-video synchronization is estimated from multiband
acoustic envelope correlations.

The offset convention is:

$$
t_{video}=t_{WAV}+\delta
$$

Synchronization evidence is classified into four categories:

| Category | Description | Recordings |
| --- | --- | ---: |
| A | Both-pass consensus | 9 |
| B | Second-pass supported | 2 |
| C | Provisional candidate | 9 |
| D | Unresolved; nominal zero offset | 10 |

These categories describe acoustic evidence, not independently
verified synchronization.

## 5. WAV-based estimator agreement

All four estimators are recomputed on the same manual-reference
interval after preprocessing the full WAV recording.

### Primary results

| Method | MAE | RMSE | Bias |
| --- | ---: | ---: | ---: |
| Peaks | 14.302 | 19.412 | 13.515 |
| ACF | 3.220 | 9.268 | 2.295 |
| Welch | 8.542 | 13.632 | 5.508 |
| Robust | 2.008 | 5.021 | 0.417 |

All metrics are expressed in breaths/min.

### Sensitivity to reference selection

| Subset | N | Peaks MAE | ACF MAE | Welch MAE | Robust MAE |
| --- | ---: | ---: | ---: | ---: | ---: |
| Accepted | 28 | 14.302 | 3.220 | 8.542 | 2.008 |
| Accepted A-C | 18 | 12.093 | 4.638 | 7.100 | 2.820 |
| Accepted A-B | 9 | 5.532 | 4.260 | 4.695 | 1.904 |
| All eligible | 29 | 14.085 | 4.146 | 8.482 | 3.170 |
| All A-C | 19 | 11.879 | 5.976 | 7.084 | 4.551 |
| All A-B | 10 | 5.781 | 6.841 | 4.905 | 5.285 |
| Accepted P1 | 14 | 3.156 | 2.567 | 1.332 | 1.062 |
| Accepted P2 | 14 | 25.447 | 3.873 | 15.753 | 2.954 |

The recording is the unit of comparison.

Repeated observations from the same participant are not
independent participant-level measurements.

## 6. Optical flow validation

The automatic video detector used for final evaluation is
`tracked_v3`.

Manual and automatic events are compared on shared uninterrupted
video support without applying an audiovisual offset.

| Reference set | N | MAE | RMSE |
| --- | ---: | ---: | ---: |
| Accepted | 25 | 1.620 | 3.999 |
| All comparable | 26 | 2.799 | 7.448 |

The experimental harmonic refinement is evaluated separately
and is not the detector underlying these metrics.

## 7. Inter-observer agreement

Two recordings were independently annotated by both observers.

The mean absolute difference between their respiratory rate
estimates was 0.342 breaths/min.

This is a limited consistency check and does not establish
annotation reliability across the entire dataset.

## 8. Synchronization sensitivity

The following additional offsets are evaluated:

    -5, -2, -1, 0, +1, +2, +5 seconds

All shifts use common temporal support and the same manual
reference events.

The primary analysis comprises:

    28 recordings × 7 shifts × 4 estimators
    = 784 estimator evaluations

Robust achieves the lowest aggregate MAE at every tested shift
on the primary set.

Its MAE ranges from 1.795 to 2.121 breaths/min.

On the nine accepted higher acoustic-support recordings,
Robust leads at two shifts, ACF at four and Welch at one.

Zero-shift results can differ from the original validation
because the comparison interval is restricted to common support.

## 9. Noise robustness

Two complementary experiments are performed.

### Estimator stability

The estimated respiratory rate after noise injection is compared
with the same estimator's original rate on the full recording.

- 30 WAV recordings.
- Five input SNR levels.
- 20 realizations per level.
- Four estimators.
- 12,000 noisy estimator evaluations.

### Reference-relative accuracy

Noisy estimates are compared with the accepted manual references.

- 28 manual references.
- Five input SNR levels.
- 20 realizations per level.
- Four estimators.
- 11,200 noisy estimator evaluations.
- 112 clean estimator evaluations.

The input SNR levels are:

    20, 10, 5, 0, -5 dB

The random seed is 42.

Noise is generated before preprocessing. Within each experiment,
the same noise realization is shared across the four estimators.

Accuracy comparisons use common finite trials, while estimator
availability is reported separately.

At -5 dB, Peaks fails in four of 560 trials. ACF, Welch and
Robust remain available in all trials.

Robust achieves an MAE of 2.489 breaths/min on the 556 common
valid trials, and 2.537 on all 560 of its available trials.

The clean estimates reproduce the saved primary validation
results before noise is injected.

## 10. Reproduction

Run all commands from the repository root.

### Required local inputs

- Original WAV and MP4 recordings.
- Acquisition metadata.
- Saved video pairings and synchronization offsets.
- ROI coordinates and tracking restarts.
- Automatic video event files.
- Manual phase annotations.
- Saved manual-reference tables.

Identifiable experimental inputs are not necessarily
distributed with the public repository.

Do not reset the existing manifest using
`annotate_batch.py --init`.

### Manual-reference validation

```bash
python validate_manual_combined.py
```

This script requires `primary_references.csv` and the saved
manifest. It produces the 29 duration-eligible comparisons.

The primary report excludes the low-visibility recording
separately, leaving 28 accepted references.

### Synchronization sensitivity

```bash
python manual_sync_sensitivity.py
```

This requires the saved manual events, comparison tables and
original WAV recordings.

### Noise robustness

```bash
python noise_manual_validation.py
python noise_analysis.py
```

The first script evaluates the 28 accepted manual references.
The second reproduces the full-recording stability analysis
and the historical automatic-reference noise experiment.

### Recovery analysis

```bash
python recovery_analysis.py
```

## 11. Historical experiments

The original automatic video reference studies remain available
as exploratory development-stage analyses.

They include:

- Initial 14 automatic-reference candidates.
- Initial screened set of seven recordings.
- Extended set of nine recordings.
- Exploratory set of eleven recordings.
- Complementary intensity-based video analysis.
- Experimental harmonic ambiguity mitigation.

Relevant scripts:

```bash
python validate.py --candidates
python audit_video_references.py
python final_video_validation.py
python harmonic_video_audit.py --all-audited
python extended_video_validation.py
```

These workflows require their original saved inputs and
intermediate outputs.

Automatic visual agreement does not constitute independent
physiological ground truth.

## 12. Output directories

| Directory | Purpose |
| --- | --- |
| `results/manual_validation_30/` | Manual-reference comparisons |
| `results/manual_sync_sensitivity/` | Temporal sensitivity |
| `results/noise_manual_validation/` | Final reference-relative noise evaluation |
| `results/noise_analysis/` | Stability and historical noise evaluation |
| `results/recovery_analysis/` | Local recovery analysis |
| `results/harmonic_video_audit/` | Experimental harmonic refinement |

Some per-recording outputs are retained locally for privacy.

## 13. Interpretation

This is an exploratory study involving two participants.

All agreement statistics and Bland-Altman limits are descriptive.
The estimators were developed using the same dataset on which
they were evaluated.

The results do not establish clinical accuracy, generalization
to an independent population or statistically significant
population-level superiority.