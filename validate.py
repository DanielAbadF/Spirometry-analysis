"""Compare audio estimators against verified video events on matched intervals."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from batch import ENVELOPE_FS
from src.io import load_signal
from src.optical_flow import VALID_STATES
from src.preprocessing import preprocess
from src.estimation import estimate_rr_peaks, estimate_rr_autocorrelation, estimate_rr_welch
from src.robust_estimation import estimate_rr_robust

ROOT = Path(__file__).resolve().parent
METHODS = ['rr_peaks', 'rr_acf', 'rr_welch', 'rr_robust']


def compare(row, candidates=False):
    start, end, offset = (float(row[k]) for k in ['audio_start_s', 'audio_end_s', 'video_offset_s'])
    if not np.all(np.isfinite([start, end, offset])) or start < 0 or end-start < 30:
        raise ValueError('Specify a synchronized audio interval of at least 30 s and a video offset')
    relative = Path(row.file_path).with_suffix('.csv')
    # The manual annotator follows the video path; candidates follow the audio path.
    annotation = (ROOT / 'annotations/candidates' / relative if candidates else
                  ROOT / 'annotations' / Path(row.video_path).with_suffix('.csv'))
    if candidates:
        summary = pd.read_csv(ROOT / 'results/video_candidates.csv')
        match = summary[summary.file_path == row.file_path]
        if len(match) != 1 or match.iloc[0].get('flow_version') != 'tracked_v3' or match.iloc[0].status not in ('periodic', 'review'):
            raise ValueError('No current tracked video candidates; rerun annotate_batch.py')
        segments = pd.read_csv(ROOT / 'results/optical_flow' / relative.parent / (relative.stem+'_segments.csv'))
        inside = (segments.start_s <= start+offset) & (segments.end_s >= end+offset)
        if not inside.any():
            raise ValueError('Candidate comparison interval must fit one analyzed segment')
        tracking = pd.read_csv(ROOT / 'results/optical_flow' / relative.parent / (relative.stem+'_tracking.csv'))
        within = tracking.time_s.between(start+offset, end+offset)
        if (~tracking.loc[within, 'tracking_state'].isin(VALID_STATES)).any():
            raise ValueError('Candidate interval contains rejected samples; use verified manual events')
    events = pd.read_csv(annotation)['time_s'].to_numpy(dtype=float)
    if not np.all(np.isfinite(events)) or np.any(np.diff(events) <= 0):
        raise ValueError('Annotation timestamps must be finite and strictly increasing')
    fs, samples = load_signal(ROOT / 'data' / row.file_path)
    if end > len(samples)/fs or start+offset < 0:
        raise ValueError('Interval is outside audio or starts before video')
    # Use first/last video events in the chosen overlap, so both rates cover
    # exactly the same interval and the reference contains whole cycles.
    events = events[(events >= start+offset) & (events <= end+offset)]
    if len(events) < 3 or events[-1]-events[0] < 30:
        raise ValueError('Need at least 30 s between verified events; select a longer interval')
    a, b = events[[0,-1]] - offset
    reference = 60 * (len(events)-1) / (events[-1]-events[0])
    # Compute envelope over the full WAV, then crop to reduce edge effects.
    time, envelope = preprocess(samples, fs, ENVELOPE_FS)
    envelope = envelope[(time >= a) & (time < b)]
    rr_peaks, _ = estimate_rr_peaks(envelope, ENVELOPE_FS)
    rr_robust, _, _, _ = estimate_rr_robust(envelope, ENVELOPE_FS)
    return dict(file_path=row.file_path, video_path=row.video_path,
                audio_start_s=a, audio_end_s=b, video_offset_s=offset,
                n_cycles=len(events)-1, rr_reference=reference,
                rr_peaks=rr_peaks, rr_acf=estimate_rr_autocorrelation(envelope, ENVELOPE_FS),
                rr_welch=estimate_rr_welch(envelope, ENVELOPE_FS), rr_robust=rr_robust)


def evaluate(results, output):
    # Use the same complete-case recordings for all methods, but report availability.
    complete = results.dropna(subset=['rr_reference'] + METHODS)
    metrics = []
    for method in METHODS:
        diff = complete[method] - complete.rr_reference
        ratio = complete[method] / complete.rr_reference
        harmonic = ratio.between(1.8, 2.2) | ratio.between(0.45, 0.55)
        sd = diff.std(ddof=1)
        metrics.append(dict(method=method, n_available=results[method].notna().sum(),
                            n_compared=len(diff), mae=diff.abs().mean(),
                            rmse=np.sqrt((diff**2).mean()), bias=diff.mean(),
                            loa_lower=diff.mean()-1.96*sd, loa_upper=diff.mean()+1.96*sd,
                            harmonic_fraction=harmonic.mean()))
        if len(diff) < 2:
            continue
        fig, ax = plt.subplots(figsize=(6, 4))
        ax.scatter((complete[method]+complete.rr_reference)/2, diff)
        ax.axhline(diff.mean(), label='Bias')
        ax.axhline(diff.mean()-1.96*sd, ls='--', color='gray', label='95% limits of agreement')
        ax.axhline(diff.mean()+1.96*sd, ls='--', color='gray')
        ax.set(xlabel='Mean of estimate and reference (RPM)', ylabel='Estimate - reference (RPM)', title=method)
        ax.legend(); fig.tight_layout(); fig.savefig(output / f'bland_altman_{method}.png', dpi=150); plt.close(fig)
    pd.DataFrame(metrics).to_csv(output / 'metrics.csv', index=False)
    print(pd.DataFrame(metrics).round(3).to_string(index=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidates', action='store_true', help='Exploratory comparison only; not verified ground truth')
    args = parser.parse_args()
    pairs = pd.read_csv(ROOT / 'video_pairs.csv')
    rows, skipped = [], []
    for _, row in pairs.iterrows():
        if not args.candidates and row.verified != 1:
            skipped.append(dict(file_path=row.file_path, reason='Not manually verified'))
            continue
        try:
            rows.append(compare(row, args.candidates))
        except (OSError, ValueError, KeyError) as exc:
            skipped.append(dict(file_path=row.file_path, reason=str(exc)))
    output = ROOT / 'results' / ('validation_candidates' if args.candidates else 'validation')
    output.mkdir(parents=True, exist_ok=True)
    # Prevent old plots or tables from being mistaken for the current run.
    for path in [output/'metrics.csv', *output.glob('bland_altman_*.png')]:
        path.unlink(missing_ok=True)
    pd.DataFrame(skipped, columns=['file_path','reason']).to_csv(output/'skipped.csv', index=False)
    results = pd.DataFrame(rows, columns=['file_path','video_path','audio_start_s','audio_end_s',
                                         'video_offset_s','n_cycles','rr_reference']+METHODS)
    results.to_csv(output/'comparisons.csv', index=False)
    print(f'Compared {len(rows)} recordings; skipped {len(skipped)}')
    if rows:
        evaluate(results, output)
    else:
        print('No valid comparisons. See skipped.csv.')


if __name__ == '__main__':
    main()
