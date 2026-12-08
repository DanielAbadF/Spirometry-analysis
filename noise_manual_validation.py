"""Noise sensitivity using the 28 accepted manual video references.

Run from the Spirometry-analysis repository root. No existing files are
overwritten except outputs in results/noise_manual_validation[_test].
Uses the unchanged preprocessing, estimators and noise generator.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from batch import ENVELOPE_FS
from src.io import load_signal
from src.preprocessing import preprocess
from src.robust_estimation import estimate_rr_robust
from noise_analysis import METHODS, SNRS, add_noise, estimate, summarize, plot_metrics

ROOT = Path(__file__).resolve().parent
LOW_VISIBILITY = "teni_day1/7_teni_recovery_after_push_up.wav"


def analyze(row, repeats, rng):
    fs, x = load_signal(ROOT / "data" / row.file_path)
    power = float(np.var(x))
    if not np.all(np.isfinite(x)) or not np.isfinite(power) or power <= 0:
        raise ValueError(f"Invalid signal: {row.file_path}")

    a, b = float(row.audio_start_s), float(row.audio_end_s)
    if a < -1e-8 or b > len(x) / fs + 1e-8 or b - a < 30 - 1e-8:
        raise ValueError(f"Invalid validation interval: {row.file_path}")
    t, env = preprocess(x, fs, ENVELOPE_FS)
    mask = (t >= max(a, 0)) & (t < b)
    clean = estimate(env[mask])
    old = np.array([getattr(row, method) for method in METHODS])
    new = np.array([clean[method] for method in METHODS])
    if not np.all(np.isfinite(new)) or not np.allclose(
        old, new, rtol=1e-6, atol=1e-6
    ):
        raise ValueError(
            f"Clean estimates do not reproduce the saved manual validation: "
            f"{row.file_path}\nsaved={old}\nrecomputed={new}"
        )

    _, _, local_rates, _ = estimate_rr_robust(env[mask], ENVELOPE_FS)
    diagnostic = {
        "file_path": row.file_path,
        "audio_start_s": a,
        "audio_end_s": b,
        "n_windows": len(local_rates),
        "n_valid_windows": int(np.isfinite(local_rates).sum()),
        "rr_reference": row.rr_reference,
        **clean,
    }
    records = []

    def record(snr, trial, actual, rates):
        for method in METHODS:
            rr = rates[method]
            records.append({
                "file_path": row.file_path,
                "sync_tier": row.sync_tier,
                "experiment": "reference",
                "snr": str(snr),
                "trial": trial,
                "actual_snr_db": actual,
                "method": method,
                "rr": rr,
                "target_rr": row.rr_reference,
                "clean_rr": clean[method],
                "error": rr - row.rr_reference,
            })

    record("clean", 0, np.nan, clean)
    for snr in SNRS:
        for trial in range(1, repeats + 1):
            noisy, actual = add_noise(x, snr, rng, power)
            time, noisy_env = preprocess(noisy, fs, ENVELOPE_FS)
            if not np.array_equal(time, t):
                raise ValueError(f"Envelope time grid changed: {row.file_path}")
            record(snr, trial, actual, estimate(noisy_env[mask]))
    return records, diagnostic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--only", action="append", help="Exact WAV path; repeatable")
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")

    meta = pd.read_csv(ROOT / "data/metadata.csv")
    meta = meta[meta.include == 1].sort_values("file_path")
    refs = pd.read_csv(ROOT / "results/manual_validation_30/comparisons.csv")
    pairs = pd.read_csv(ROOT / "video_pairs.csv")
    if any(df.file_path.duplicated().any() for df in (meta, refs, pairs)):
        raise ValueError("Duplicate recording paths")
    if len(meta) != 30 or len(refs) != 29 or LOW_VISIBILITY not in set(refs.file_path):
        raise ValueError("Expected 30 included recordings and 29 eligible manual references")
    refs = refs[refs.file_path != LOW_VISIBILITY]
    if len(refs) != 28 or not set(refs.file_path).issubset(set(meta.file_path)):
        raise ValueError("Expected the same 28 accepted references as the report")
    if not np.isfinite(refs[METHODS + ["rr_reference"]].to_numpy(dtype=float)).all():
        raise ValueError("Nonfinite saved reference or clean estimate")
    mapping = pairs.set_index("file_path").video_path
    if any(mapping.get(r.file_path) != r.video_path for r in refs.itertuples()):
        raise ValueError("Video correspondence changed")

    selected = set(args.only or refs.file_path)
    if not selected or not selected.issubset(set(refs.file_path)):
        parser.error("--only must identify accepted manual-reference WAVs")
    refs = refs.set_index("file_path", drop=False)
    # Preserve the original experiment's seed assignment across all 30 WAVs.
    seeds = np.random.SeedSequence(args.seed).spawn(len(meta))
    output = ROOT / "results" / (
        "noise_manual_validation_test" if args.only or args.repeats != 20
        or args.seed != 42 else "noise_manual_validation"
    )
    records, diagnostics = [], []
    for path, seed in zip(meta.file_path, seeds):
        if path not in selected:
            continue
        print(f"Processing {path}", flush=True)
        trials, diagnostic = analyze(
            refs.loc[path], args.repeats, np.random.default_rng(seed)
        )
        records.extend(trials)
        diagnostics.append(diagnostic)
    data = pd.DataFrame(records)
    expected = len(selected) * (1 + len(SNRS) * args.repeats) * len(METHODS)
    if len(data) != expected:
        raise ValueError(f"Expected {expected} rows, found {len(data)}")

    metrics = summarize(data, ["experiment", "snr", "method"])
    per_recording = summarize(data, ["experiment", "snr", "method", "file_path"])
    output.mkdir(parents=True, exist_ok=True)
    data.to_csv(output / "trials.csv", index=False)
    metrics.to_csv(output / "metrics.csv", index=False)
    per_recording.to_csv(output / "per_recording.csv", index=False)
    pd.DataFrame(diagnostics).to_csv(output / "clean_window_diagnostics.csv", index=False)
    (output / "config.json").write_text(json.dumps({
        "reference": "accepted manual video references, original validation intervals",
        "excluded_low_visibility": LOW_VISIBILITY,
        "n_recordings": len(selected),
        "recordings": sorted(selected),
        "snr_db": SNRS,
        "repeats": args.repeats,
        "seed": args.seed,
        "signal_power": "variance of original mono full WAV",
        "noise": "centered Gaussian white noise before filtering, exact realized SNR",
        "comparison": "common finite recording/trial combinations across all four methods",
        "n_noisy_estimator_trials": expected - len(selected) * len(METHODS),
        "n_clean_estimator_trials": len(selected) * len(METHODS),
    }, indent=2), encoding="utf-8")
    plot_metrics(metrics, output)
    print("\nMAE on common valid trials:")
    print(metrics.pivot(index="snr", columns="method", values="mae_common")
          .reindex(["clean"] + [str(s) for s in SNRS]).round(3))
    print("\nAvailability and common trial counts:")
    print(metrics[["snr", "method", "n_trials", "n_common", "availability"]]
          .to_string(index=False))
    print(f"\nSaved {output}")


if __name__ == "__main__":
    main()
