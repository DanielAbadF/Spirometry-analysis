"""Evaluate unchanged respiratory-rate estimators under additive white noise."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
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
METHODS = ['rr_peaks', 'rr_acf', 'rr_welch', 'rr_robust']
SNRS = [20, 10, 5, 0, -5]


def estimate(envelope):
    return dict(zip(METHODS, [
        estimate_rr_peaks(envelope, ENVELOPE_FS)[0],
        estimate_rr_autocorrelation(envelope, ENVELOPE_FS),
        estimate_rr_welch(envelope, ENVELOPE_FS),
        estimate_rr_robust(envelope, ENVELOPE_FS)[0],
    ]))


def add_noise(samples, snr_db, rng, signal_power):
    # Center the generated noise and set its realized power exactly.
    noise = rng.standard_normal(len(samples))
    noise -= noise.mean()
    noise *= np.sqrt(signal_power / (np.mean(noise**2) * 10**(snr_db/10)))
    actual = 10 * np.log10(signal_power / np.mean(noise**2))
    return samples + noise, actual


def analyze(row, comparison, repeats, rng):
    fs, samples = load_signal(ROOT / 'data' / row.file_path)
    power = float(np.var(samples))  # AC signal power, excluding DC
    if not np.all(np.isfinite(samples)) or not np.isfinite(power) or power <= 0:
        raise ValueError(f'Invalid signal: {row.file_path}')
    time, envelope = preprocess(samples, fs, ENVELOPE_FS)
    baseline = {'stability': estimate(envelope)}
    mask = None
    if comparison is not None:
        a, b = comparison.audio_start_s, comparison.audio_end_s
        if not (0 <= a < b <= len(samples)/fs and b-a >= 30):
            raise ValueError(f'Invalid reference interval: {row.file_path}')
        mask = (time >= a) & (time < b)
        baseline['reference'] = estimate(envelope[mask])
        old = comparison[METHODS].to_numpy(dtype=float)
        new = np.array(list(baseline['reference'].values()))
        if not np.allclose(old, new, rtol=1e-6, atol=1e-6, equal_nan=True):
            raise ValueError(f'Baseline differs from validation: {row.file_path}. '
                             'Rerun validate.py --candidates before this experiment.')
    records = []

    def record(condition, trial, actual, estimates):
        for scope, rates in estimates.items():
            for method, rr in rates.items():
                target = (baseline[scope][method] if scope == 'stability'
                          else comparison.rr_reference)
                records.append({
                    'file_path': row.file_path, 'participant': row.participant,
                    'session': row.session, 'condition': row.condition,
                    'experiment': scope, 'snr': condition, 'trial': trial,
                    'actual_snr_db': actual, 'method': method,
                    'rr': rr, 'target_rr': target,
                    'clean_rr': baseline[scope][method],
                    'error': rr - target,
                })

    record('clean', 0, np.nan, baseline)
    for snr in SNRS:
        for trial in range(1, repeats + 1):
            noisy, actual = add_noise(samples, snr, rng, power)
            _, env = preprocess(noisy, fs, ENVELOPE_FS)
            estimates = {'stability': estimate(env)}
            if mask is not None:
                estimates['reference'] = estimate(env[mask])
            record(str(snr), trial, actual, estimates)
    return records


def summarize(data, keys):
    # Equal weight for each trial; all recordings have the same planned repeats.
    # Common-case errors compare the identical recording/trial combinations.
    data = data.copy()
    data['valid'] = np.isfinite(data.rr) & np.isfinite(data.target_rr)
    common_keys = ['experiment', 'snr', 'file_path', 'trial']
    data['common'] = data.groupby(common_keys)['valid'].transform('all')
    rows = []
    for key, group in data.groupby(keys, sort=False):
        valid = group[group.valid]
        common = group[group.common]
        error = common.error.to_numpy()
        rows.append(dict(zip(keys, key)) | {
            'n_recordings': group.file_path.nunique(),
            'n_trials': len(group),
            'n_estimated': int(np.isfinite(group.rr).sum()),
            'n_valid': len(valid), 'n_common': len(common),
            'availability': np.isfinite(group.rr).mean(),
            'mae_available': valid.error.abs().mean(),
            'mae_common': np.mean(np.abs(error)) if len(error) else np.nan,
            'rmse_common': np.sqrt(np.mean(error**2)) if len(error) else np.nan,
            'bias_common': np.mean(error) if len(error) else np.nan,
        })
    return pd.DataFrame(rows)


def plot_metrics(metrics, output):
    order = ['clean'] + [str(snr) for snr in SNRS]
    for experiment in metrics.experiment.unique():
        subset = metrics[metrics.experiment == experiment]
        for metric, ylabel in [('mae_common', 'MAE (RPM)'),
                               ('availability', 'Valid estimates (%)')]:
            fig, ax = plt.subplots(figsize=(7, 4))
            for method in METHODS:
                values = subset[subset.method == method].set_index('snr')
                y = values.reindex(order)[metric]
                if metric == 'availability':
                    y = 100 * y
                ax.plot(range(len(order)), y, marker='o',
                        label=method.removeprefix('rr_'))
            ax.set(xticks=range(len(order)), xticklabels=order,
                   xlabel='Added-noise SNR (dB)', ylabel=ylabel,
                   title=experiment.capitalize())
            ax.grid(alpha=0.25)
            ax.legend()
            fig.tight_layout()
            fig.savefig(output / f'{experiment}_{metric}.png', dpi=150)
            plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats', type=int, default=20)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--only', action='append', help='Exact metadata WAV path; repeatable')
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error('--repeats must be positive')
    metadata = pd.read_csv(ROOT / 'data/metadata.csv')
    metadata = metadata[metadata.include == 1].sort_values('file_path')
    reference = pd.read_csv(ROOT / 'results/validation_candidates/comparisons.csv')
    if metadata.file_path.duplicated().any() or reference.file_path.duplicated().any():
        raise ValueError('Duplicate recording paths')
    if not set(reference.file_path).issubset(set(metadata.file_path)):
        raise ValueError('Validation references must belong to included WAVs')
    reference = reference.set_index('file_path')
    # Stable independent random streams per recording, even for --only runs.
    seeds = np.random.SeedSequence(args.seed).spawn(len(metadata))
    selected = set(args.only or metadata.file_path)
    if not selected.issubset(set(metadata.file_path)):
        parser.error('Unknown --only recording path')
    if not selected:
        parser.error('No recordings selected')
    output = ROOT / 'results' / ('noise_analysis_test' if args.only or
                               args.repeats != 20 or args.seed != 42 else 'noise_analysis')
    records = []
    for row, seed in zip(metadata.itertuples(index=False), seeds):
        if row.file_path not in selected:
            continue
        print(f'Processing {row.file_path}', flush=True)
        comp = reference.loc[row.file_path] if row.file_path in reference.index else None
        records.extend(analyze(row, comp, args.repeats, np.random.default_rng(seed)))
    data = pd.DataFrame(records)
    metrics = summarize(data, ['experiment', 'snr', 'method'])
    per_recording = summarize(data, ['experiment', 'snr', 'method', 'file_path'])
    output.mkdir(parents=True, exist_ok=True)
    data.to_csv(output / 'trials.csv', index=False)
    metrics.to_csv(output / 'metrics.csv', index=False)
    per_recording.to_csv(output / 'per_recording.csv', index=False)
    (output / 'config.json').write_text(json.dumps({
        'snr_db': SNRS, 'repeats': args.repeats, 'seed': args.seed,
        'noise': 'Gaussian white noise, centered, exact realized SNR',
        'signal_power': 'variance of original mono full WAV',
        'reference': 'unverified video candidates; same validation intervals',
        'n_recordings': len(selected),
        'n_reference_recordings': len(selected.intersection(reference.index)),
    }, indent=2), encoding='utf-8')
    plot_metrics(metrics, output)
    print(metrics.round(3).to_string(index=False))
    print(f'Results saved in {output}')


if __name__ == '__main__':
    main()
