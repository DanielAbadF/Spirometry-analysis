from pathlib import Path
from src.robust_estimation import estimate_rr_robust

import numpy as np
import pandas as pd

from src.io import load_signal
from src.preprocessing import preprocess
from src.estimation import (
    estimate_rr_peaks,
    estimate_rr_autocorrelation,
    estimate_rr_welch,
)

DATA_DIR = Path(__file__).resolve().parent / "data"
ENVELOPE_FS = 50


def analyze_recording(path):
    fs, samples = load_signal(path)
    _, envelope = preprocess(samples, fs, ENVELOPE_FS)

    rr_peaks, _ = estimate_rr_peaks(envelope, ENVELOPE_FS)
    rr_acf = estimate_rr_autocorrelation(envelope, ENVELOPE_FS)
    rr_welch = estimate_rr_welch(envelope, ENVELOPE_FS)

    rr_robust, times, rates, scores = estimate_rr_robust(
    envelope, ENVELOPE_FS
    )

    rates = np.array([rr_peaks, rr_acf, rr_welch])
    if np.all(np.isfinite(rates)) and np.min(rates) > 0:
        ratio = np.max(rates) / np.min(rates)
        status = "agreement" if ratio <= 1.15 else "review"
        if 1.8 <= ratio <= 2.2:
            status = "possible_harmonic"
    else:
        status = "review"

    return {
    "duration_s": len(samples) / fs,
    "rr_peaks": rr_peaks,
    "rr_acf": rr_acf,
    "rr_welch": rr_welch,
    "rr_robust": rr_robust,
    "status": status,
}


def main():
    metadata = pd.read_csv(DATA_DIR / "metadata.csv")
    results = []

    for row in metadata.itertuples(index=False):
        if not row.include:
            continue
        path = DATA_DIR / row.file_path
        results.append({**row._asdict(), **analyze_recording(path)})

    results = pd.DataFrame(results)
    output_dir = DATA_DIR.parent / "results"
    output_dir.mkdir(exist_ok=True)
    results.to_csv(output_dir / "rr_estimates.csv", index=False)
    print(results[[
    "file_path",
    "rr_peaks",
    "rr_acf",
    "rr_welch",
    "rr_robust",
    "status"
    ]].round(2).to_string(index=False))
    print("\n", results["status"].value_counts().to_string())


if __name__ == "__main__":
    main()
