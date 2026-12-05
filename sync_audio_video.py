"""Estimate candidate audio/video offsets from multiband acoustic features.

Run from repository root: py sync_audio_video.py
This is a diagnostic only: it never changes video_pairs.csv or verifies events.
Requires ffmpeg and ffprobe on PATH, plus numpy, scipy and pandas.
"""
import argparse
import math
from pathlib import Path
import json
import shutil
import subprocess
import warnings

import numpy as np
import pandas as pd
from scipy import signal
from scipy.io import wavfile
from scipy.ndimage import gaussian_filter1d

FS = 8000
FEATURE_FS = 100
WINDOW_S = 20
BANDS = [(100, 300), (300, 700), (700, 1500), (1500, 3000)]
MIN_CORR = 0.20
OFFSET_TOL_S = 0.10


def load_wav(path):
    fs, x = wavfile.read(path)
    if np.issubdtype(x.dtype, np.integer):
        info = np.iinfo(x.dtype)
        if info.min == 0:
            x = (x.astype(float) - (info.max + 1) / 2) / ((info.max + 1) / 2)
        else:
            x = x.astype(float) / max(abs(info.min), info.max)
    else:
        x = x.astype(float)
    if x.ndim > 1:
        x = x.mean(axis=1)
    g = math.gcd(int(fs), FS)
    return signal.resample_poly(x, FS // g, int(fs) // g)


def load_video_audio(path):
    probe = subprocess.check_output(
        ['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(path)])
    streams = json.loads(probe)['streams']
    audio = next(s for s in streams if s['codec_type'] == 'audio')
    video = next(s for s in streams if s['codec_type'] == 'video')
    # The decoded waveform starts at the audio stream's beginning.
    # Convert that relative position into the video-frame time coordinate.
    correction = float(audio['start_time']) - float(video['start_time'])
    raw = subprocess.check_output(
        ['ffmpeg', '-v', 'error', '-i', str(path), '-map', '0:a:0',
         '-vn', '-ac', '1', '-ar', str(FS), '-f', 'f32le', '-'])
    return np.frombuffer(raw, dtype='<f4').astype(float), correction


def features(x):
    """Band-specific log-RMS energy, with slowly varying energy removed."""
    frames = FS // FEATURE_FS
    out = []
    for lo, hi in BANDS:
        sos = signal.butter(4, [lo, hi], btype='bandpass', fs=FS, output='sos')
        q = signal.sosfiltfilt(sos, x)
        q = q[:len(q) // frames * frames].reshape(-1, frames)
        e = np.log(np.sqrt(np.mean(q*q, axis=1)) + 1e-5)
        out.append(gaussian_filter1d(e, 2) - gaussian_filter1d(e, 30))
    return np.array(out)


def normalized_correlation(template, search):
    t = template - template.mean()
    n = len(t)
    c = signal.fftconvolve(search, t[::-1], mode='valid')
    cs = np.r_[0., np.cumsum(search)]
    ss = np.r_[0., np.cumsum(search**2)]
    energy = np.maximum(ss[n:] - ss[:-n] - (cs[n:] - cs[:-n])**2/n, 0)
    denom = np.sqrt(energy * np.dot(t, t))
    return np.divide(c, denom, out=np.zeros_like(c), where=denom > 1e-12)


def estimate(wav, mp4):
    x = load_wav(wav)
    y, correction = load_video_audio(mp4)
    X, Y = features(x), features(y)
    n = WINDOW_S * FEATURE_FS
    votes = []
    if Y.shape[1] >= n:
        for i in range(0, X.shape[1] - n + 1, n):
            C = np.mean([normalized_correlation(a[i:i+n], b)
                         for a, b in zip(X, Y)], axis=0)
            k = int(np.argmax(C))
            offset = (k - i) / FEATURE_FS + correction
            votes.append((i / FEATURE_FS, offset, float(C[k])))
    eligible = [v for v in votes if v[2] >= MIN_CORR]
    clusters = [[v for v in eligible if abs(v[1]-center[1]) <= OFFSET_TOL_S]
                for center in eligible]
    best = max(clusters, key=lambda g: (len(g), np.mean([v[2] for v in g])),
               default=[])
    # Non-overlapping windows; thresholds are exploratory, not calibrated.
    accepted = (len(best) >= 3 and len(best) / max(len(votes), 1) >= 0.60
                and max(v[1] for v in best)-min(v[1] for v in best)
                <= OFFSET_TOL_S)
    candidate = float(np.median([v[1] for v in best])) if accepted else np.nan
    summary = dict(audio_duration_s=len(x)/FS, video_audio_duration_s=len(y)/FS,
                   stream_offset_s=correction, offset_candidate_s=candidate,
                   windows=len(votes), agreeing_windows=len(best),
                   mean_agreeing_correlation=float(np.mean([v[2] for v in best]))
                   if best else np.nan,
                   status='candidate_review' if accepted else 'manual_sync_required')
    details = [dict(audio_window_start_s=t, audio_window_end_s=t+WINDOW_S,
                    offset_s=off, correlation=c, in_consensus=(t,off,c) in best)
               for t,off,c in votes]
    return summary, details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', default='video_pairs.csv')
    parser.add_argument('--data-dir', default='data')
    parser.add_argument('--output-dir', default='results/synchronization')
    parser.add_argument('--only', default='')
    args = parser.parse_args()
    for executable in ('ffmpeg', 'ffprobe'):
        if not shutil.which(executable):
            parser.exit(1, f'{executable} is required on PATH.\n')
    pairs = pd.read_csv(args.manifest)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows, windows = [], []
    for row in pairs.itertuples(index=False):
        if args.only and args.only not in row.file_path:
            continue
        base = dict(file_path=row.file_path, video_path=row.video_path)
        try:
            s, w = estimate(Path(args.data_dir)/row.file_path,
                            Path(args.data_dir)/row.video_path)
            rows.append({**base, **s})
            windows.extend({**base, **v} for v in w)
            print(row.file_path, s['status'], s['offset_candidate_s'],
                  f"({s['agreeing_windows']}/{s['windows']} windows)", flush=True)
        except Exception as exc:
            rows.append({**base, 'status': 'error', 'error': str(exc)})
            print(row.file_path, 'ERROR', exc, flush=True)
    pd.DataFrame(rows).to_csv(out/'sync_candidates.csv', index=False)
    pd.DataFrame(windows).to_csv(out/'sync_windows.csv', index=False)
    print(f'Diagnostics saved in {out}. Manifest unchanged.')


if __name__ == '__main__':
    main()
