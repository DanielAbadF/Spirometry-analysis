"""Sensitivity of manual-reference RR comparisons to synchronization offsets.

Run from repository root after validate_manual_combined.py.
Uses a fixed manual interval per recording across all seven shifts.
The same recordings and finite estimator outputs are used across shifts
within each analysis group. Original inputs remain unchanged.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from batch import ENVELOPE_FS
from src.io import load_signal
from src.preprocessing import preprocess
from src.estimation import (
    estimate_rr_peaks, estimate_rr_autocorrelation, estimate_rr_welch,
)
from src.robust_estimation import estimate_rr_robust

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "results" / "manual_validation_30"
OUT = ROOT / "results" / "manual_sync_sensitivity"
SHIFTS = (-5, -2, -1, 0, 1, 2, 5)
METHODS = ["rr_peaks", "rr_acf", "rr_welch", "rr_robust"]
LOW_VISIBILITY = "teni_day1/7_teni_recovery_after_push_up.wav"


def common_events(events, a, b, offset, duration):
    # t_video = t_audio + offset + shift.
    lo = max(a, offset + max(SHIFTS))
    hi = min(b, duration + offset + min(SHIFTS))
    return events[(events >= lo - 1e-8) & (events <= hi + 1e-8)]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    refs = pd.read_csv(BASE / "comparisons.csv")
    events = pd.read_csv(BASE / "manual_events.csv")
    pairs = pd.read_csv(ROOT / "video_pairs.csv")
    assert not refs.file_path.duplicated().any()
    assert not pairs.file_path.duplicated().any()
    mapping = pairs.set_index("file_path").video_path.to_dict()
    rows, skipped = [], []
    for r in refs.itertuples(index=False):
        try:
            if mapping.get(r.file_path) != r.video_path:
                raise ValueError("Video correspondence changed")
            fs, x = load_signal(ROOT / "data" / r.file_path)
            e = events[(events.file_path == r.file_path)
                       & (events.observer == r.observer)
                       & (events.run_id == r.selected_run_id)]
            ts = np.sort(e.time_s.to_numpy(dtype=float))
            ts = common_events(ts, r.video_start_s, r.video_end_s,
                               r.offset_s, len(x)/fs)
            if len(ts) < 3 or ts[-1] - ts[0] < 30:
                raise ValueError("Common manual event span below 30 s")
            a, b = ts[0], ts[-1]
            rr = 60 * (len(ts)-1)/(b-a)
            t, env = preprocess(x, fs, ENVELOPE_FS)
            local = []
            for shift in SHIFTS:
                offset = r.offset_s + shift
                start, end = a-offset, b-offset
                y = env[(t >= start) & (t < end)]
                peaks, _ = estimate_rr_peaks(y, ENVELOPE_FS)
                robust, _, _, _ = estimate_rr_robust(y, ENVELOPE_FS)
                vals = [peaks, estimate_rr_autocorrelation(y, ENVELOPE_FS),
                        estimate_rr_welch(y, ENVELOPE_FS), robust]
                row = dict(file_path=r.file_path, observer=r.observer,
                           sync_tier=r.sync_tier, shift_s=shift,
                           offset_s=offset, video_start_s=a, video_end_s=b,
                           audio_start_s=start, audio_end_s=end,
                           rr_reference=rr, n_cycles=len(ts)-1)
                row.update(dict(zip(METHODS, vals)))
                local.append(row)
            rows.extend(local)
            print(f"{r.file_path}: {b-a:.2f} s | manual {rr:.2f}")
        except (OSError, ValueError, KeyError) as exc:
            skipped.append(dict(file_path=r.file_path, reason=str(exc)))
    trials = pd.DataFrame(rows)
    pd.DataFrame(skipped, columns=["file_path", "reason"]).to_csv(
        OUT / "skipped.csv", index=False)
    trials.to_csv(OUT / "trials.csv", index=False)
    if trials.empty:
        print("No trials.")
        return
    trials[METHODS] = trials[METHODS].replace([np.inf, -np.inf], np.nan)
    valid = trials[METHODS].notna().all(axis=1)
    complete = trials[valid].groupby("file_path").shift_s.nunique()
    complete = complete[complete == len(SHIFTS)].index
    used = trials[trials.file_path.isin(complete)]
    used.to_csv(OUT / "common_complete_trials.csv", index=False)
    groups = {
        "all": used,
        "exclude_low_visibility": used[used.file_path != LOW_VISIBILITY],
        "consistent": used[used.sync_tier != "D_unresolved"],
        "higher_support": used[used.sync_tier.isin(
            ["A_both_consensus", "B_second_pass_supported"])],
    }
    groups["consistent_screened"] = groups["consistent"][
        groups["consistent"].file_path != LOW_VISIBILITY]
    groups["higher_support_screened"] = groups["higher_support"][
        groups["higher_support"].file_path != LOW_VISIBILITY]
    metrics = []
    for group, g in groups.items():
        for shift in SHIFTS:
            sub = g[g.shift_s == shift]
            for method in METHODS:
                err = sub[method] - sub.rr_reference
                metrics.append(dict(group=group, shift_s=shift, method=method,
                                    n=len(err), mae=err.abs().mean(),
                                    rmse=np.sqrt(err.pow(2).mean()),
                                    bias=err.mean()))
    result = pd.DataFrame(metrics)
    result.to_csv(OUT / "metrics.csv", index=False)
    print(result[result.group == "exclude_low_visibility"].pivot(
        index="shift_s", columns="method", values="mae").round(3))
    print("Recordings on common complete support:", len(complete))
    print("Saved", OUT)


if __name__ == "__main__":
    main()
