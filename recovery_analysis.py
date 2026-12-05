"""Describe post-exercise respiratory-rate trajectories (exploratory)."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from batch import ENVELOPE_FS
from src.io import load_signal
from src.preprocessing import preprocess
from src.estimation import estimate_rr_autocorrelation, estimate_rr_welch
from src.robust_estimation import estimate_rr_robust

ROOT = Path(__file__).resolve().parent
WINDOW_S = 30
STEP_S = 5
RECOVERY = ["continuous_recovery", "late_recovery"]


def load_envelope(row):
    fs, samples = load_signal(ROOT / "data" / row.file_path)
    if not np.all(np.isfinite(samples)):
        raise ValueError(f"Nonfinite samples: {row.file_path}")
    time, envelope = preprocess(samples, fs, ENVELOPE_FS)
    return time, envelope, len(samples) / fs


def baseline_for(row, metadata):
    """Match only the initial baseline of the same participant/session/date."""
    candidates = metadata[
        (metadata.participant == row.participant)
        & (metadata.session == row.session)
        & (metadata.condition == "baseline")
    ]
    if candidates.empty:
        return None, "no_session_baseline"
    if pd.isna(row.date):
        return None, "unknown_recording_date"
    candidates = candidates[candidates.date == row.date]
    if len(candidates) != 1:
        reason = "date_mismatch" if candidates.empty else "ambiguous_baseline"
        return None, reason
    return next(candidates.itertuples(index=False)), "same_date"


def baseline_rates(row):
    _, env, duration = load_envelope(row)
    rr, _, rates, scores = estimate_rr_robust(env, ENVELOPE_FS)
    return {
        "baseline_file": row.file_path,
        "baseline_rr": rr,
        "baseline_acf": estimate_rr_autocorrelation(env, ENVELOPE_FS),
        "baseline_welch": estimate_rr_welch(env, ENVELOPE_FS),
        "baseline_n_valid": int(np.isfinite(rates).sum()),
        "baseline_n_windows": len(rates),
        "baseline_local_min": np.nanmin(rates) if np.isfinite(rates).any()
        else np.nan,
        "baseline_local_max": np.nanmax(rates) if np.isfinite(rates).any()
        else np.nan,
    }


def trajectory(row, baseline):
    _, envelope, duration = load_envelope(row)
    fs = ENVELOPE_FS
    _, centers, rates, scores = estimate_rr_robust(
        envelope, fs, window_s=WINDOW_S, step_s=STEP_S
    )
    if not len(centers):
        raise ValueError(f"Recording shorter than {WINDOW_S}s: {row.file_path}")
    records = []
    n = round(WINDOW_S * fs)
    step = round(STEP_S * fs)
    for i, (center, rate, score) in enumerate(zip(centers, rates, scores)):
        segment = envelope[i * step:i * step + n]
        acf = estimate_rr_autocorrelation(segment, fs)
        welch = estimate_rr_welch(segment, fs)
        # Advisory diagnostic only; never used to delete or replace estimates.
        estimates = np.array([rate, acf, welch])
        disagreement = (
            np.isfinite(estimates).all()
            and estimates.min() > 0
            and estimates.max() / estimates.min() > 1.2
        )
        records.append({
            **row._asdict(),
            "start_s": center - WINDOW_S / 2,
            "center_s": center,
            "end_s": center + WINDOW_S / 2,
            "rr_local": rate,
            "acf_score": score,
            "rr_acf": acf,
            "rr_welch": welch,
            "method_disagreement": disagreement,
            "delta_baseline": rate - baseline,
        })
    return pd.DataFrame(records), duration


def summarize(curve, duration, baseline):
    t = curve.center_s.to_numpy()
    rr = curve.rr_local.to_numpy()
    valid = np.isfinite(rr)
    n_valid = int(valid.sum())
    complete = bool(valid.all())
    first, last = rr[0], rr[-1]
    slope = np.nan
    if n_valid >= 3:
        # Descriptive OLS slope, not an inferential test.
        slope = np.polyfit(t[valid] / 60, rr[valid], 1)[0]
    excess = np.nan
    if complete and len(t) >= 2 and np.isfinite(baseline):
        # Trapezoidal area of the sampled positive deviations, centers only.
        y = np.maximum(rr - baseline, 0)
        excess = np.sum((y[:-1] + y[1:]) / 2 * np.diff(t) / 60)
    return {
        "duration_s": duration,
        "n_windows": len(t),
        "n_valid": n_valid,
        "availability": n_valid / len(t),
        "first_center_s": t[0],
        "last_center_s": t[-1],
        "uncovered_tail_s": max(0, duration - curve.end_s.iloc[-1]),
        "rr_first": first,
        "rr_last": last,
        "rr_median": np.median(rr[valid]) if n_valid else np.nan,
        "rr_max": np.max(rr[valid]) if n_valid else np.nan,
        "change_last_minus_first": last - first,
        "slope_rpm_per_min": slope,
        "delta_first": first - baseline,
        "delta_last": last - baseline,
        "auc_above_baseline_rpm_min": excess,
        "auc_center_span_s": t[-1] - t[0] if np.isfinite(excess)
        else np.nan,
        "disagreement_fraction": curve.method_disagreement.mean(),
        "complete_trajectory": complete,
    }


def plot_group(curves, summary, output):
    for (participant, session, exercise), group in curves.groupby(
        ["participant", "session", "exercise"]
    ):
        fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
        for ax, condition in zip(axes, RECOVERY):
            sub = group[group.condition == condition]
            for path, c in sub.groupby("file_path"):
                c = c.sort_values("center_s")
                ax.plot(c.center_s, c.rr_local, marker="o", markersize=3,
                        label="Local RR")
                flagged = c[c.method_disagreement & c.rr_local.notna()]
                ax.scatter(flagged.center_s, flagged.rr_local,
                           facecolors="none", edgecolors="black", s=65,
                           label="Method disagreement")
                b = summary.loc[summary.file_path == path, "baseline_rr"].iloc[0]
                if np.isfinite(b):
                    ax.axhline(b, linestyle="--", label="Session baseline")
                else:
                    ax.text(0.03, 0.96, "No matched baseline",
                            transform=ax.transAxes, va="top")
            ax.set(title=condition.replace("_", " ").capitalize(),
                   xlabel="Time since recording start (s)")
            ax.grid(alpha=0.25)
            if not sub.empty:
                ax.legend(fontsize=8, loc="best")
        axes[0].set_ylabel("Respiratory rate (RPM)")
        fig.suptitle(f"{participant} | {session} | {exercise}")
        fig.tight_layout()
        fig.savefig(output / f"{participant}_{session}_{exercise}.png", dpi=150)
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", action="append",
                        help="Exact recovery WAV path; repeatable")
    args = parser.parse_args()
    metadata = pd.read_csv(ROOT / "data/metadata.csv")
    metadata = metadata[metadata.include == 1].copy()
    if metadata.file_path.duplicated().any():
        raise ValueError("Duplicate recording paths")
    recovery = metadata[metadata.condition.isin(RECOVERY)]
    if args.only:
        if not set(args.only).issubset(set(recovery.file_path)):
            parser.error("Unknown recovery WAV path")
        recovery = recovery[recovery.file_path.isin(args.only)]
    if recovery.empty:
        raise ValueError("No recovery recordings selected")

    cache = {}
    curves, summaries = [], []
    for row in recovery.itertuples(index=False):
        print(f"Processing {row.file_path}", flush=True)
        baseline_row, status = baseline_for(row, metadata)
        b = {
            "baseline_file": "", "baseline_rr": np.nan,
            "baseline_acf": np.nan, "baseline_welch": np.nan,
            "baseline_n_valid": 0, "baseline_n_windows": 0,
            "baseline_local_min": np.nan, "baseline_local_max": np.nan,
        }
        if baseline_row is not None:
            path = baseline_row.file_path
            if path not in cache:
                cache[path] = baseline_rates(baseline_row)
            b = cache[path].copy()
            if not np.isfinite(b["baseline_rr"]):
                status = "invalid_baseline"
        curve, duration = trajectory(row, b["baseline_rr"])
        curve["baseline_rr"] = b["baseline_rr"]
        curve["baseline_status"] = status
        curves.append(curve)
        summaries.append({
            **row._asdict(), **b, "baseline_status": status,
            **summarize(curve, duration, b["baseline_rr"]),
        })

    output = ROOT / "results" / (
        "recovery_analysis_test" if args.only else "recovery_analysis"
    )
    output.mkdir(parents=True, exist_ok=True)
    plots = output / "plots"
    plots.mkdir(exist_ok=True)
    curves = pd.concat(curves, ignore_index=True)
    summary = pd.DataFrame(summaries)
    curves.to_csv(output / "trajectories.csv", index=False)
    summary.to_csv(output / "recovery_metrics.csv", index=False)
    pd.DataFrame(list(cache.values())).to_csv(
        output / "baselines.csv", index=False
    )
    (output / "config.json").write_text(json.dumps({
        "window_s": WINDOW_S, "step_s": STEP_S,
        "baseline": "original global Robust, same participant/session/date",
        "local_rr": "unchanged Robust internal window estimator",
        "time_origin": "WAV start, unknown delay from exercise end",
        "auc": "positive deviations at window centers, complete series only",
        "slope": "descriptive OLS over valid window centers",
        "method_disagreement": "max/min > 1.2 among three finite estimates",
        "n_recordings": len(summary),
        "n_matched_baselines": int(summary.baseline_rr.notna().sum()),
    }, indent=2), encoding="utf-8")
    plot_group(curves, summary, plots)
    columns = ["file_path", "baseline_rr", "rr_first", "rr_last",
               "slope_rpm_per_min", "availability", "baseline_status"]
    print(summary[columns].round(3).to_string(index=False))
    print(f"Results saved in {output}")


if __name__ == "__main__":
    main()
