"""Extend validation without replacing the seven original references.

Run from repository root: py extended_video_validation.py
Inputs are read-only; results are saved in results/extended_video_validation.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from final_video_validation import (
    estimates, common_events, METHODS, SHIFTS, ENVELOPE_FS,
    load_signal, preprocess,
)

ROOT = Path(__file__).resolve().parent
ADDITIONS = {
    "daniel_day2/12_immediately_after_plank.wav": "new_candidate",
    "teni_day1/6_teni_after_pushup.wav": "new_candidate",
    "daniel_day1/10_daniel_normal _final.wav": "low_confidence",
    "teni_day1/4_teni_after_leg_exercise.wav": "low_confidence",
}
GROUPS = {
    "original_7": {"manual_saved", "manual_reported", "visual_consensus"},
    "added_candidates_2": {"new_candidate"},
    "extended_9": {"manual_saved", "manual_reported", "visual_consensus",
                   "new_candidate"},
    "exploratory_11": {"manual_saved", "manual_reported", "visual_consensus",
                       "new_candidate", "low_confidence"},
}


def read_events(base, row):
    events = pd.read_csv(base.with_name(base.name + "_events.csv"))
    segments = pd.read_csv(base.with_name(base.name + "_segments.csv"))
    if len(segments) != 1:
        raise ValueError("Expected one continuous segment")
    t = events.time_s.to_numpy(float)
    frames = events.frame.to_numpy(int)
    if (len(t) != int(row.new_events) or len(t) - 1 != int(row.valid_periods)
            or not np.isfinite(t).all() or np.any(np.diff(t) <= 0)
            or np.any(np.diff(frames) <= 0)):
        raise ValueError("Inconsistent event counts or timestamps")
    if len(t) < 6 or t[-1] - t[0] < 30:
        raise ValueError("Insufficient respiratory cycles or duration")
    if not np.isclose(60 * (len(t)-1)/(t[-1]-t[0]), row.new_rr):
        raise ValueError("Event-derived RR differs from summary")
    if (t[0] < row.start_video_s - 1e-6
            or t[-1] > row.end_video_s + 1e-6):
        raise ValueError("Events outside audited interval")
    # Verify measured periods do not cross a tracking gap or ROI restart.
    found = False
    with np.load(base.with_name(base.name + "_motion.npz"),
                 allow_pickle=False) as cache:
        for i in range(int(cache["n"])):
            f = cache[f"frames{i}"]
            idx = np.searchsorted(f, frames)
            if np.any(idx >= len(f)) or not np.array_equal(f[idx], frames):
                continue
            motion = cache[f"motion{i}"]
            fps = float(cache[f"fps{i}"])
            if not np.allclose(t, frames/fps, atol=1e-6, rtol=0):
                raise ValueError("Frame times inconsistent with video FPS")
            if not np.isfinite(motion[idx[0]:idx[-1]+1]).all():
                raise ValueError("Tracking gap inside event interval")
            if not np.all(np.diff(f[idx[0]:idx[-1]+1]) == np.diff(f)[0]):
                raise ValueError("Discontinuous frame sequence")
            found = True
            break
    if not found:
        raise ValueError("No single observed run supports all events")
    return t


def process(row, harmonic):
    quality = ADDITIONS[row.file_path]
    if abs(row.new_rr - row.intensity_rr) >= 2:
        raise ValueError("Visual frequency disagreement >= 2 RPM")
    if quality == "new_candidate" and row.status != "review_candidate":
        raise ValueError("New candidate fails original quality gate")
    if quality == "low_confidence" and row.status != "inconclusive":
        raise ValueError("Unexpected low-confidence status; inspect")
    base = harmonic / Path(row.file_path).with_suffix("")
    t = read_events(base, row)
    offset = float(row.video_offset_s)
    if not np.isfinite(offset):
        raise ValueError("Missing video offset")
    fs, samples = load_signal(ROOT / "data" / row.file_path)
    duration = len(samples) / fs
    time, envelope = preprocess(samples, fs, ENVELOPE_FS)
    t = t[(t >= offset) & (t <= duration + offset)]

    def evaluate(events, shift):
        if len(events) < 6 or events[-1] - events[0] < 30:
            raise ValueError("Less than 30 s of matched event support")
        start, end = events[[0, -1]] - offset - shift
        result = dict(file_path=row.file_path, video_path=row.video_path,
                      quality=quality, annotation=str(base.relative_to(ROOT))
                      + "_events.csv", shift_s=shift,
                      video_offset_s=offset+shift, audio_start_s=start,
                      audio_end_s=end, video_start_s=events[0],
                      video_end_s=events[-1], n_cycles=len(events)-1,
                      rr_reference=60*(len(events)-1)/(events[-1]-events[0]))
        result.update(estimates(time, envelope, start, end))
        return result

    baseline = evaluate(t, 0)
    fixed = common_events(t, offset, duration)
    sensitivity = [evaluate(fixed, shift) for shift in SHIFTS]
    return baseline, sensitivity


def summarize(frame, sensitivity=False):
    results = []
    for group, qualities in GROUPS.items():
        subset = frame[frame.quality.isin(qualities)]
        valid = subset.dropna(subset=METHODS + ["rr_reference"]).copy()
        valid = valid[np.isfinite(valid[METHODS + ["rr_reference"]]).all(axis=1)]
        if sensitivity:
            counts = valid.groupby("file_path").shift_s.nunique()
            common = counts[counts == len(SHIFTS)].index
        else:
            common = valid.file_path.unique()
        for shift in SHIFTS if sensitivity else [0]:
            rows = subset[subset.shift_s == shift]
            paired = rows[rows.file_path.isin(common)]
            for method in METHODS:
                err = paired[method] - paired.rr_reference
                results.append(dict(group=group, shift_s=shift, method=method,
                                    n_attempted=len(rows), n_compared=len(err),
                                    mae=err.abs().mean(),
                                    rmse=np.sqrt((err**2).mean()), bias=err.mean()))
    return pd.DataFrame(results)


def main():
    out = ROOT / "results/extended_video_validation"
    out.mkdir(parents=True, exist_ok=True)
    harmonic = ROOT / "results/harmonic_video_audit"
    prior = ROOT / "results/final_video_validation"
    old = pd.read_csv(prior / "comparisons.csv").assign(shift_s=0)
    old_trials = pd.read_csv(prior / "sensitivity_trials.csv")
    if len(old) != 7 or old.file_path.nunique() != 7:
        raise ValueError("Expected original seven distinct references")
    if set(old.file_path) & set(ADDITIONS):
        raise ValueError("New references overlap original set")
    summary = pd.read_csv(harmonic / "summary.csv")
    audit = pd.read_csv(ROOT / "results/video_audit/audit.csv")
    pairs = pd.read_csv(ROOT / "video_pairs.csv")
    selected = (summary.merge(audit[["file_path", "start_video_s", "end_video_s"]],
                              on="file_path", validate="one_to_one")
                .merge(pairs[["file_path", "video_path", "video_offset_s"]],
                       on="file_path", validate="one_to_one"))
    selected = selected[selected.file_path.isin(ADDITIONS)]
    if len(selected) != len(ADDITIONS):
        raise ValueError("Missing expected new reference")
    bases, trials, skipped = [], [], []
    for row in selected.itertuples(index=False):
        try:
            base, trial = process(row, harmonic)
            bases.append(base)
            trials.extend(trial)
            print(row.file_path, base["quality"], "OK")
        except (ValueError, OSError, KeyError) as exc:
            skipped.append(dict(file_path=row.file_path, reason=str(exc)))
            print("SKIP", row.file_path, str(exc))
    base = pd.concat([old, pd.DataFrame(bases)], ignore_index=True)
    trial = pd.concat([old_trials, pd.DataFrame(trials)], ignore_index=True)
    if base.file_path.duplicated().any() or trial.duplicated(
            ["file_path", "shift_s"]).any():
        raise ValueError("Duplicate comparisons")
    metrics = summarize(base)
    sensitivity = summarize(trial, sensitivity=True)
    base.to_csv(out / "comparisons.csv", index=False)
    trial.to_csv(out / "sensitivity_trials.csv", index=False)
    metrics.to_csv(out / "metrics.csv", index=False)
    sensitivity.to_csv(out / "sensitivity_metrics.csv", index=False)
    pd.DataFrame(skipped, columns=["file_path", "reason"]).to_csv(
        out / "skipped.csv", index=False)
    print(metrics.round(3).to_string(index=False))
    print("Saved", out, "-- no input files modified.")


if __name__ == "__main__":
    main()
