"""Final seven-reference audit and synchronization sensitivity (read-only inputs)."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from batch import ENVELOPE_FS
from src.io import load_signal
from src.preprocessing import preprocess
from src.estimation import (
    estimate_rr_peaks, estimate_rr_autocorrelation, estimate_rr_welch,
)
from src.robust_estimation import estimate_rr_robust
from validate import compare

ROOT = Path(__file__).resolve().parent
METHODS = ["rr_peaks", "rr_acf", "rr_welch", "rr_robust"]
SHIFTS = [-5, -2, -1, 0, 1, 2, 5]
REPORTED = "teni_day1/1_teni_normal.wav"
GROUPS = {
    "screened_7": {"manual_saved", "manual_reported", "visual_consensus"},
    "manual_saved_2": {"manual_saved"},
    "manual_reviewed_3": {"manual_saved", "manual_reported"},
    "visual_consensus_4": {"visual_consensus"},
}


def estimates(time, envelope, start, end):
    x = envelope[(time >= start) & (time < end)]
    peaks, _ = estimate_rr_peaks(x, ENVELOPE_FS)
    robust, _, _, _ = estimate_rr_robust(x, ENVELOPE_FS)
    return dict(rr_peaks=peaks,
                rr_acf=estimate_rr_autocorrelation(x, ENVELOPE_FS),
                rr_welch=estimate_rr_welch(x, ENVELOPE_FS),
                rr_robust=robust)


def select(pairs, audit):
    if pairs.file_path.duplicated().any() or audit.file_path.duplicated().any():
        raise ValueError("Duplicate recording paths")
    df = pairs.merge(audit, on=["file_path", "video_path"], validate="one_to_one")
    df = df[(df.review_status.isin(["manual_verified", "visual_consensus"])) |
            (df.file_path == REPORTED)].copy()
    if len(df) != 7:
        raise ValueError(f"Expected seven screened recordings, found {len(df)}")
    df["quality"] = np.where(df.verified == 1, "manual_saved",
                             np.where(df.file_path == REPORTED,
                                      "manual_reported", "visual_consensus"))
    if (df.observed_double != 0).any():
        raise ValueError("A known rejected recording entered the selected set")
    # Match the user's screenshot: end 66.39 s, 25 candidate events.
    row = df[df.file_path == REPORTED].iloc[0]
    if abs(row.audio_end_s + row.video_offset_s - 66.39) > 0.02 or row.events != 25:
        raise ValueError("Reported manual review does not match the saved interval")
    return df


def event_path(row, manual):
    if manual:
        return ROOT / "annotations" / Path(row.video_path).with_suffix(".csv")
    return ROOT / "annotations/candidates" / Path(row.file_path).with_suffix(".csv")


def load_events(path, row):
    t = pd.read_csv(path).time_s.to_numpy(float)
    if not np.isfinite(t).all() or np.any(np.diff(t) <= 0):
        raise ValueError(f"Invalid event timestamps: {path}")
    lo = row.audio_start_s + row.video_offset_s
    hi = row.audio_end_s + row.video_offset_s
    return t[(t >= lo) & (t <= hi)]


def common_events(events, offset, duration):
    # t_video = t_audio + offset + shift.
    # Hold the SAME video events fixed for all perturbations.
    lo = offset + max(SHIFTS)
    hi = duration + offset + min(SHIFTS)
    return events[(events >= lo) & (events <= hi)]


def process(row):
    manual = row.quality == "manual_saved"
    path = event_path(row, manual)
    # Existing validator checks original interval and candidate tracking quality.
    # For manually saved events it reads the actual manual file, not candidates.
    base = compare(row, candidates=not manual)
    events = load_events(path, row)
    candidate = load_events(event_path(row, False), row)
    unchanged = (len(events) == len(candidate) and
                 np.allclose(events, candidate, atol=1e-6, rtol=0))
    base.update(quality=row.quality, annotation=str(path.relative_to(ROOT)),
                events_equal_to_candidate=unchanged,
                candidate_event_count=len(candidate), used_event_count=len(events))
    fs, samples = load_signal(ROOT / "data" / row.file_path)
    duration = len(samples) / fs
    time, envelope = preprocess(samples, fs, ENVELOPE_FS)
    fixed = common_events(events, row.video_offset_s, duration)
    if len(fixed) < 3 or fixed[-1] - fixed[0] < 30:
        return base, [], "Common support has less than 30 s between events"
    reference = 60 * (len(fixed) - 1) / (fixed[-1] - fixed[0])
    rows = []
    for shift in SHIFTS:
        offset = row.video_offset_s + shift
        start, end = fixed[[0, -1]] - offset
        result = dict(file_path=row.file_path, quality=row.quality,
                      shift_s=shift, video_offset_s=offset,
                      audio_start_s=start, audio_end_s=end,
                      video_start_s=fixed[0], video_end_s=fixed[-1],
                      n_cycles=len(fixed)-1, rr_reference=reference,
                      trimmed_events=len(events)-len(fixed))
        result.update(estimates(time, envelope, start, end))
        rows.append(result)
    return base, rows, None


def metric_rows(frame, sensitivity=False):
    output = []
    for group, qualities in GROUPS.items():
        subset = frame[frame.quality.isin(qualities)].copy()
        if sensitivity:
            # Same recordings and all four finite estimates at EVERY shift.
            valid = subset.dropna(subset=METHODS + ["rr_reference"])
            counts = valid.groupby("file_path").shift_s.nunique()
            common = set(counts[counts == len(SHIFTS)].index)
            splits = [(s, subset[subset.shift_s == s]) for s in SHIFTS]
        else:
            common = set(subset.dropna(subset=METHODS + ["rr_reference"]).file_path)
            splits = [(0, subset)]
        for shift, rows in splits:
            paired = rows[rows.file_path.isin(common)]
            for method in METHODS:
                err = paired[method] - paired.rr_reference
                output.append(dict(group=group, shift_s=shift, method=method,
                                   n_attempted=len(rows),
                                   n_available=np.isfinite(rows[method]).sum(),
                                   n_compared=len(err),
                                   mae=err.abs().mean(),
                                   rmse=np.sqrt((err**2).mean()), bias=err.mean()))
    return pd.DataFrame(output)


def main():
    pairs = pd.read_csv(ROOT / "video_pairs.csv")
    audit = pd.read_csv(ROOT / "results/video_audit/audit.csv")
    selected = select(pairs, audit)
    out = ROOT / "results/final_video_validation"
    out.mkdir(parents=True, exist_ok=True)
    baselines, trials, skipped = [], [], []
    for _, row in selected.iterrows():
        try:
            base, trial, reason = process(row)
            baselines.append(base)
            trials.extend(trial)
            if reason:
                skipped.append(dict(file_path=row.file_path,
                                    stage="sensitivity", reason=reason))
            print(row.file_path, row.quality, "OK" if not reason else reason)
        except (OSError, ValueError, KeyError) as exc:
            skipped.append(dict(file_path=row.file_path,
                                stage="baseline", reason=str(exc)))
            print("SKIP", row.file_path, str(exc))
    pd.DataFrame(skipped, columns=["file_path", "stage", "reason"]).to_csv(
        out / "skipped.csv", index=False)
    base = pd.DataFrame(baselines, columns=[
        "file_path", "video_path", "quality", "annotation",
        "events_equal_to_candidate", "candidate_event_count", "used_event_count",
        "audio_start_s", "audio_end_s", "video_offset_s", "n_cycles",
        "rr_reference", *METHODS])
    trial = pd.DataFrame(trials, columns=[
        "file_path", "quality", "shift_s", "video_offset_s",
        "audio_start_s", "audio_end_s", "video_start_s", "video_end_s",
        "n_cycles", "rr_reference", "trimmed_events", *METHODS])
    base.to_csv(out / "comparisons.csv", index=False)
    trial.to_csv(out / "sensitivity_trials.csv", index=False)
    metrics = metric_rows(base)
    sens = metric_rows(trial, sensitivity=True)
    metrics.to_csv(out / "metrics.csv", index=False)
    sens.to_csv(out / "sensitivity_metrics.csv", index=False)
    visual = selected[["file_path", "video_path", "quality", "flow_rr",
                       "intensity_rr", "intensity_concentration",
                       "quadrant_support"]].copy()
    visual["difference"] = visual.flow_rr - visual.intensity_rr
    visual["absolute_difference"] = visual.difference.abs()
    visual.to_csv(out / "visual_agreement.csv", index=False)
    d = visual.difference
    pd.DataFrame([dict(n=len(d), mae=d.abs().mean(),
                       rmse=np.sqrt((d*d).mean()), bias=d.mean())]).to_csv(
        out / "visual_agreement_metrics.csv", index=False)
    fig, ax = plt.subplots(figsize=(7, 4))
    for method in METHODS:
        m = sens[(sens.group == "screened_7") & (sens.method == method)]
        ax.plot(m.shift_s, m.mae, marker="o", label=method)
    ax.axvline(0, color="gray", linestyle="--")
    ax.set(xlabel="Offset perturbation (s)", ylabel="MAE (RPM)",
           title="Synchronization sensitivity (fixed video events)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out / "sensitivity_mae.png", dpi=150)
    plt.close(fig)
    print("\nBaseline (actual saved annotations where available):")
    print(metrics.drop(columns="shift_s").round(3).to_string(index=False))
    print("\nSensitivity, common support:")
    print(sens[sens.group == "screened_7"].round(3).to_string(index=False))
    print(f"\n{len(base)}/7 baseline; {trial.file_path.nunique()}/7 sensitivity.")
    print("Saved", out, "-- no input files modified.")


if __name__ == "__main__":
    main()
