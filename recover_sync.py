"""Second-pass, acoustic-only alignment diagnostics; never changes the manifest.
Run from Spirometry-analysis: py recover_sync.py [--only substring]
Uses original acoustic feature extraction, but pools complete lag curves from
nonoverlapping 6 s windows and checks a disjoint set of windows. All offsets are
candidates, not verified synchronization. No video events or RR are read.
"""
import argparse
import csv
import math
from pathlib import Path
import sys

import numpy as np
import pandas as pd


def align(X, Y, correction, rate, corr, max_offset=15.):
    # t_video = t_wav + offset. Y time zero corresponds to correction.
    lag = np.arange(math.ceil((-max_offset-correction)*rate),
                    math.floor((max_offset-correction)*rate)+1)
    width = 6*rate
    lo = max(0, -int(lag[0]))
    hi = min(X.shape[1], Y.shape[1]-int(lag[-1]))
    starts = np.arange(lo, hi-width+1, width, dtype=int)
    if len(starts) < 4:
        raise ValueError('Less than four 6-second blocks on common search support')
    curves = []
    for i in starts:
        j = i + lag[0]
        k = i + lag[-1] + width
        curves.append(np.mean([corr(a[i:i+width], b[j:k])
                               for a,b in zip(X,Y)], axis=0))
    C = np.array(curves)
    train, test = C[::2].mean(axis=0), C[1::2].mean(axis=0)
    pooled = C.mean(axis=0)
    p = int(np.argmax(train)); q = int(np.argmax(test)); g = int(np.argmax(pooled))
    t = lag/rate + correction
    distant = np.abs(t-t[p]) > .20
    train_margin = train[p]-train[distant].max()
    test_margin = test[p]-test[distant].max()
    # Predeclared heuristic: common isolated peak in disjoint block sets,
    # positive correlation and support across individual blocks. Not calibrated.
    local = np.abs(t-t[p]) <= .10
    per_block = C[:,p]
    local_best = C[:,local].max(axis=1)
    supported = (local_best >= .15) & (local_best >= C.max(axis=1)-.05)
    agreement = abs(t[p]-t[q]) <= .10 and abs(t[p]-t[g]) <= .10
    passed = (agreement and train[p] >= .15 and test[p] >= .15
              and train_margin >= .03 and test_margin >= .02
              and supported.mean() >= .5)
    summary = dict(status='candidate_review' if passed else 'unresolved',
                   proposed_offset_s=float(t[p]) if passed else np.nan,
                   train_peak_s=t[p], heldout_peak_s=t[q], pooled_peak_s=t[g],
                   train_corr=train[p], heldout_corr=test[p],
                   train_margin=train_margin, heldout_margin=test_margin,
                   blocks=len(starts), supported_blocks=int(supported.sum()),
                   search_max_offset_s=max_offset)
    detail = [dict(wav_block_start_s=i/rate, split='train' if j%2==0 else 'heldout',
                   best_offset_s=t[np.argmax(C[j])], best_corr=C[j].max(),
                   corr_at_train_offset=per_block[j], supports_candidate=bool(supported[j]))
              for j,i in enumerate(starts)]
    return summary, detail, pd.DataFrame(dict(offset_s=t,train=train,heldout=test,pooled=pooled))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=Path.cwd())
    p.add_argument('--only', default='', help='Substring of WAV path')
    p.add_argument('--max-offset', type=float, default=15.)
    p.add_argument('--out', default='results/sync_second_pass')
    a = p.parse_args()
    root = a.root.resolve()
    if not math.isfinite(a.max_offset) or a.max_offset <= .5:
        p.error('Invalid offset search radius')
    sys.path.insert(0,str(root))
    from sync_audio_video import load_wav, load_video_audio, features, normalized_correlation, FEATURE_FS, FS
    pairs = pd.read_csv(root/'video_pairs.csv')
    if pairs.file_path.duplicated().any():
        p.error('Duplicate WAV paths in manifest')
    tasks = []
    for r in pairs.itertuples(index=False):
        if a.only and a.only not in r.file_path:
            continue
        tasks.append((r.file_path,r.video_path,'manifest'))
        # Two provisional pairings: independently test the original filename pairing too.
        if r.file_path in ('daniel_day1/1_daniel_reference.wav','daniel_day1/3_daniel_slow.wav'):
            alternate = str(Path(r.file_path).with_suffix('.mp4')).replace('\\','/')
            if alternate != r.video_path:
                tasks.append((r.file_path,alternate,'alternate_pairing'))
    if not tasks:
        p.error('No recordings matched')
    out = root/a.out
    out.mkdir(parents=True,exist_ok=True)
    summaries, details, curves = [], [], []
    for wav,vid,pairing in tasks:
        base = dict(file_path=wav,video_path=vid,pairing=pairing)
        try:
            x = load_wav(root/'data'/wav)
            y,c = load_video_audio(root/'data'/vid)
            s,d,z = align(features(x),features(y),c,FEATURE_FS,normalized_correlation,a.max_offset)
            s.update(audio_duration_s=len(x)/FS, video_audio_duration_s=len(y)/FS,stream_offset_s=c)
            summaries.append({**base,**s})
            details.extend({**base,**v} for v in d)
            curves.append(z.assign(**base))
            print(f'{wav} | {pairing} | {s["status"]} | train {s["train_peak_s"]:.3f}s ({s["train_corr"]:.3f}) | heldout {s["heldout_peak_s"]:.3f}s ({s["heldout_corr"]:.3f}) | {s["supported_blocks"]}/{s["blocks"]}',flush=True)
        except Exception as e:
            summaries.append({**base,'status':'error','error':str(e)})
            print(wav,pairing,'ERROR',e,flush=True)
    pd.DataFrame(summaries).to_csv(out/'summary.csv',index=False)
    pd.DataFrame(details).to_csv(out/'blocks.csv',index=False)
    if curves:
        pd.concat(curves,ignore_index=True).to_csv(out/'lag_curves.csv',index=False)
    print(f'Saved {out}. No manifest, annotations or existing validation results modified.')


if __name__ == '__main__':
    main()
