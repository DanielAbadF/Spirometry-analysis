# Video reference workflow

This document describes the recorded experiment and how to reproduce it.
The existing manifest and annotations are analysis inputs, not disposable
generated files.

## 1. Inputs and saved state

- `data/metadata.csv`: recording labels and inclusion flags.
- `video_pairs.csv`: 30 WAV–MP4 pairings, ROI coordinates and restarts.
  Fourteen rows have candidate offsets and comparison intervals.
- `annotations/candidates/`: automatic event CSVs keyed by WAV path.
- `annotations/`: saved visual confirmations keyed by video path.
- `results/optical_flow/`: tracking and segment CSVs.
- `results/synchronization/`: candidate offsets and diagnostic windows.

Two Daniel day-1 video associations (`1_daniel_reference` and
`3_daniel_slow`) were provisionally exchanged based on recording durations
and protocol recollection. Acoustic matching was inconclusive; neither pair
is used in the screened validation. Preserve the existing associations and
document their uncertainty.

Do not run `annotate_batch.py --init` on this repository: it recreates the
manifest. Do not select new ROIs or overwrite the recorded analysis unless
intentionally performing a separate rerun.

## 2. Upstream video processing (only when needed)

```cmd
py annotate_batch.py --select-roi
py sync_audio_video.py
```

`annotate_batch.py` extracts signed motion from a torso ROI, compensating
camera movement and recording tracking gaps and fallback states. `--only`
restricts a run by path substring; `--reselect-roi` replaces the ROI and
saved restarts for the selected recording. `--preview` creates private
contact sheets; do not share these publicly.

Synchronization estimates an offset from acoustic envelope correlations.
The convention is `video_time = audio_time + video_offset_s`. The
synchronization script does not update the manifest. The saved offsets
were selected using automatic or partial acoustic consensus, followed by
selection of continuous overlapping intervals. Never choose an offset by
minimizing disagreement with an audio RR estimate.

## 3. Original candidate validation

```cmd
py validate.py --candidates
```

The historical 14-reference comparison requires a contiguous analyzed
segment without rejected tracking samples and at least 30 s between
boundary events. Candidate events are not manual ground truth. This stage
writes `results/validation_candidates/`, including descriptive
Bland–Altman plots and the comparison input used by the noise experiment.

## 4. Visual quality control

The optional `review_references.py --priority` tool displays existing
candidate events without showing WAV-derived estimates. Press `V` only
after visually confirming the complete interval, `S` to skip, `Q` to exit.
Saved manual events are keyed by video path. The historical field `verified`
in the manifest means that visual annotations were reviewed and saved,
not that the acoustic offset was independently verified. There are two
such saved confirmations. A third (Teni normal D1) was reported during
review but not saved; it remains a separate category.

```cmd
py audit_video_references.py
py final_video_validation.py
```

The intensity audit extracts an 8 × 8 grid of pixel intensities from tracked
torso regions and compares their periodicity against the original flow
events. The methods share the same video and tracking information; agreement
is corroboration, not an independent reference. The selected seven consist
of two saved manual, one reported manual, and four visual-consensus cases.
The latter script uses saved events where available and reports each
reference category separately.

## 5. Experimental harmonic mitigation and extension

```cmd
py harmonic_video_audit.py --all-audited
py extended_video_validation.py
```

The new variant combines quadrant spectra, tests for lower-frequency
harmonic candidates, derives a signed PCA projection and filters around the
selected frequency before detecting events. It writes separate events,
segment CSVs and motion NPZs without changing original annotations.

The extended validation uses the original seven plus two new candidates
that passed the diagnostic quality gate and had visual disagreement below
2 RPM. The exploratory set adds two further cases that failed the quality
gate. These are development-stage, not independently validated references.
The visibly double-counted plank D2 example was investigated separately:
the variant reduced excess events in a 25 s fragment. Do not claim that all
harmonic errors were eliminated.

Both final validation scripts evaluate shifts of −5, −2, −1, 0, +1, +2 and
+5 seconds on a common temporal support. Their shift-zero metrics may
differ from the baseline metrics because some intervals must be shortened.

## 6. Outputs and interpretation

| Directory | Contents |
| --- | --- |
| `results/validation_candidates/` | Initial 14 candidate comparisons |
| `results/video_audit/` | Original visual quality audit |
| `results/final_video_validation/` | Initial seven, reference categories and sensitivity |
| `results/harmonic_video_audit/` | Experimental video signals, events and quality |
| `results/extended_video_validation/` | Nested 7, 9 and 11 reference comparisons |

Preserve these inputs and outputs for reproducibility. Metrics are
recording-level descriptive errors, not independent cycle-level observations.
The two-participant sample and partial visual review preclude clinical
accuracy claims. The optional `validate.py` without `--candidates` uses
saved manual annotations only; its output does not establish independent
synchronization.
