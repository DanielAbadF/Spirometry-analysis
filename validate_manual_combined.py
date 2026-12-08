"""Combined preliminary independent manual-reference validation.

Run from the original project root after extracting the annotation package.
Uses the original audio estimators, with no change to their implementation.
Reference interval: longest contiguous sequence of same-phase manual events
inside the nominal audiovisual overlap; no intervals cross uncertain labels.
Offsets: consolidated candidates when available; zero is protocol-assumed.
One reference per recording. Andras is primary for the two shared recordings.
All 30 recordings have manual annotations; 29 meet the duration rule.
Reference quality and temporal sensitivity remain pending.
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
from validate import evaluate

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results" / "manual_validation_30"
METHODS = ["rr_peaks", "rr_acf", "rr_welch", "rr_robust"]


def main():
    references = pd.read_csv(OUT / "primary_references.csv")
    pairs = pd.read_csv(ROOT / "video_pairs.csv")
    if pairs.file_path.duplicated().any():
        raise ValueError("Duplicate WAV paths in manifest")
    paths = dict(zip(pairs.file_path, pairs.video_path))
    rows, skipped = [], []
    for r in references.itertuples(index=False):
        if not r.eligible:
            skipped.append({"file_path": r.file_path, "reason": "No uninterrupted manual cycle span >= 30 s"})
            continue
        try:
            if paths.get(r.file_path) != r.video_path:
                raise ValueError("Video correspondence differs from supplied manifest")
            fs, samples = load_signal(ROOT / "data" / r.file_path)
            a, b = r.video_start_s-r.offset_s, r.video_end_s-r.offset_s
            if a < -1e-8 or b > len(samples)/fs+1e-8:
                raise ValueError("Selected interval outside actual WAV")
            a = max(a, 0)
            t, env = preprocess(samples, fs, ENVELOPE_FS)
            env = env[(t >= a) & (t < b)]
            peaks, _ = estimate_rr_peaks(env, ENVELOPE_FS)
            robust, _, _, _ = estimate_rr_robust(env, ENVELOPE_FS)
            vals = [peaks, estimate_rr_autocorrelation(env, ENVELOPE_FS),
                    estimate_rr_welch(env, ENVELOPE_FS), robust]
            row = r._asdict()
            row.update(audio_start_s=a, audio_end_s=b, rr_reference=r.rr_manual)
            row.update(dict(zip(METHODS, vals)))
            rows.append(row)
            print(f"{r.file_path}: manual {r.rr_manual:.2f} | {vals}")
        except (OSError, ValueError, KeyError) as exc:
            skipped.append({"file_path": r.file_path, "reason": str(exc)})
    df = pd.DataFrame(rows)
    pd.DataFrame(skipped, columns=["file_path", "reason"]).to_csv(OUT / "skipped.csv", index=False)
    df.to_csv(OUT / "comparisons.csv", index=False)
    if df.empty:
        print("No comparisons. Inspect skipped.csv.")
        return
    df[METHODS] = df[METHODS].replace([np.inf, -np.inf], np.nan)
    groups = {
        "all_nominal": df,
        "consistent_offsets": df[df.sync_tier != "D_unresolved"],
        "higher_support": df[df.sync_tier.isin(["A_both_consensus", "B_second_pass_supported"])],
    }
    for name, group in groups.items():
        dest = OUT / name
        dest.mkdir(exist_ok=True)
        for old in dest.glob("bland_altman_*.png"):
            old.unlink()
        group.to_csv(dest / "comparisons.csv", index=False)
        if not group.empty:
            print(f"\n{name}: {len(group)} recordings")
            evaluate(group, dest)
    print(f"Compared {len(df)} / {len(references)} annotated recordings (30 acquired).")
    print("No original manifest, automatic annotations, or estimator code modified.")


if __name__ == "__main__":
    main()
