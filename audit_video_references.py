"""Independent visual consistency audit (no WAV access, no annotation edits).

Uses the saved camera-tracked torso boxes and intensity variation on a spatial
grid. Agreement is corroboration only, not manual verification.
"""
import argparse
from pathlib import Path
import math

import cv2
import numpy as np
import pandas as pd
from scipy.signal import butter, sosfiltfilt, welch

ROOT = Path(__file__).resolve().parent
VALID = {"ok", "fixed_stable", "translation_fallback"}
# Identified by the user's visual review (32 events, end 177.97 s).
KNOWN_DOUBLE = "daniel_day2/12_immediately_after_plank.wav"


def longest_run(rows):
    if rows.empty:
        raise ValueError("No valid tracking samples")
    t = rows.time_s.to_numpy()
    step = np.median(np.diff(t))
    if not np.isfinite(step) or step <= 0:
        raise ValueError("Invalid tracking timestamps")
    cuts = np.flatnonzero(np.diff(t) > 0.51) + 1
    groups = np.split(np.arange(len(rows)), cuts)
    idx = max(groups, key=lambda a: t[a[-1]] - t[a[0]])
    return rows.iloc[idx]


def extract(video, rows):
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise OSError(f"Cannot open {video}")
    features, times = [], []
    try:
        targets = {int(r.frame): r for r in rows.itertuples(index=False)}
        first, last = min(targets), max(targets)
        cap.set(cv2.CAP_PROP_POS_FRAMES, first)
        if abs(cap.get(cv2.CAP_PROP_POS_FRAMES) - first) > 0.5:
            raise OSError("Video seek did not reach requested frame")
        for idx in range(first, last + 1):
            if not cap.grab():
                break
            if idx not in targets:
                continue
            ok, frame = cap.retrieve()
            if not ok:
                continue
            r = targets[idx]
            h, w = frame.shape[:2]
            scale = min(1., 480. / w)
            # Tracking boxes are in the same resized coordinate system.
            x0, y0 = max(0, round(r.roi_x / scale)), max(0, round(r.roi_y / scale))
            x1 = min(w, round((r.roi_x + r.roi_w) / scale))
            y1 = min(h, round((r.roi_y + r.roi_h) / scale))
            if min(x1-x0, y1-y0) < 16:
                continue
            gray = cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
            # Interior tiles reduce contamination from moving crop edges.
            a, b = gray.shape
            gray = gray[a//10:a-a//10, b//10:b-b//10]
            tile = cv2.resize(gray.astype(np.float32), (8, 8),
                              interpolation=cv2.INTER_AREA)
            features.append(tile.ravel())
            times.append(r.time_s)
    finally:
        cap.release()
    return np.asarray(times), np.asarray(features)


def intensity_estimate(t, x):
    if len(t) < 20 or t[-1]-t[0] < 30:
        raise ValueError("Less than 30 s of visual samples")
    step = np.median(np.diff(t))
    fs = 1. / step
    if np.max(np.diff(t)) > 0.51:
        raise ValueError("Unresolved gap in extracted frames")
    if len(t) / (1 + (t[-1]-t[0])/step) < .9:
        raise ValueError("Insufficient sampling coverage")
    tt = np.arange(t[0], t[-1]+step*0.01, step)
    y = np.column_stack([np.interp(tt, t, c) for c in x.T])
    sos = butter(3, [0.1, 1.5], btype="bandpass", fs=fs, output="sos")
    y = sosfiltfilt(sos, y, axis=0)
    # Spatially independent subregion estimates, plus an aggregate spectrum.
    f, power = welch(y, fs=fs, nperseg=min(len(y), round(30*fs)),
                     axis=0, nfft=max(512, round(60*fs)))
    keep = (f >= .1) & (f <= 1.5)
    f, power = f[keep], power[keep]
    totals = power.sum(axis=0)
    valid = totals > max(1e-10, np.median(totals)*.05)
    if valid.sum() < 12:
        raise ValueError("Too few informative intensity tiles")
    norm = np.zeros_like(power)
    norm[:, valid] = power[:, valid] / totals[valid]
    # Four quadrants, each estimated independently of the flow events.
    groups = np.arange(64).reshape(8, 8)
    groups = [groups[:4,:4], groups[:4,4:], groups[4:,:4], groups[4:,4:]]
    quadrant_rr = []
    for group in groups:
        ids = group.ravel()
        ids = ids[valid[ids]]
        if len(ids) >= 3:
            spec = norm[:, ids].mean(axis=1)
            quadrant_rr.append(float(f[np.argmax(spec)]*60))
    spec = norm[:,valid].mean(axis=1)
    peak = int(np.argmax(spec))
    rr = float(f[peak]*60)
    concentration = float(spec[np.abs(f-f[peak]) <= .06].sum())
    support = sum(abs(v-rr) <= max(2., .1*rr) for v in quadrant_rr)
    return rr, concentration, support, quadrant_rr


def audit(row, base):
    path = Path(row.file_path)
    stem = path.with_suffix("")
    start = float(row.audio_start_s + row.video_offset_s)
    end = float(row.audio_end_s + row.video_offset_s)
    source = base / "annotations/candidates" / stem.with_suffix(".csv")
    # Audit original automatic events even for manually reviewed records.
    events = pd.read_csv(source)
    e = events.loc[events.time_s.between(start, end), "time_s"].to_numpy()
    if len(e) < 3 or e[-1] <= e[0]:
        raise ValueError("Too few events in interval")
    tracking = base / "results/optical_flow" / stem.parent / (stem.name+"_tracking.csv")
    tr = pd.read_csv(tracking)
    tr = tr[tr.time_s.between(start, end) & tr.tracking_state.isin(VALID)]
    tr = longest_run(tr.sort_values("time_s"))
    t, x = extract(base / "data" / row.video_path, tr)
    rr, concentration, support, quadrants = intensity_estimate(t, x)
    # Compare both methods on the exact same support, not different intervals.
    e = e[(e >= t[0]) & (e <= t[-1])]
    if len(e) < 3 or e[-1]-e[0] < 30:
        raise ValueError("Too few overlapping events")
    flow_rr = float(60*(len(e)-1)/(e[-1]-e[0]))
    ratio = flow_rr / rr
    coverage = (t[-1]-t[0]) / (end-start)
    good = concentration >= .25 and support >= 3 and coverage >= .8
    if not good:
        status = "inconclusive"
    elif abs(flow_rr-rr) <= max(2., .10*rr):
        status = "visual_consensus"
    elif 1.8 <= ratio <= 2.2:
        status = "possible_double_count"
    elif .45 <= ratio <= .55:
        status = "possible_half_rate"
    else:
        status = "visual_disagreement"
    return dict(flow_rr=flow_rr, intensity_rr=rr, ratio=ratio,
                intensity_concentration=concentration, quadrant_support=support,
                quadrant_rr=";".join(f"{r:.2f}" for r in quadrants),
                interval_coverage=coverage, start_video_s=t[0],
                end_video_s=t[-1], events=len(e), automatic_status=status)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", help="Optional substring of WAV path")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    pairs = pd.read_csv(ROOT / "video_pairs.csv")
    eligible = pairs[["audio_start_s", "audio_end_s",
                      "video_offset_s"]].notna().all(axis=1)
    pairs = pairs[eligible]
    if args.only:
        pairs = pairs[pairs.file_path.str.contains(args.only, regex=False)]
    output = []
    for row in pairs.itertuples(index=False):
        manual = bool(row.verified == 1)
        known_bad = row.file_path == KNOWN_DOUBLE
        result = dict(file_path=row.file_path, video_path=row.video_path,
                      manually_verified=int(manual), observed_double=int(known_bad))
        try:
            result.update(audit(row, ROOT))
        except (ValueError, OSError, cv2.error, KeyError) as exc:
            result.update(automatic_status="unavailable", reason=str(exc))
        # Neither automatic agreement nor a suspected harmonic verifies a reference.
        result["review_status"] = ("review_conflict" if manual and known_bad else
                                   "manual_verified" if manual else
                                   "manual_rejected_double" if known_bad else
                                   result["automatic_status"])
        output.append(result)
        print(row.file_path, result["review_status"],
              f"flow={result.get('flow_rr', float('nan')):.2f}",
              f"intensity={result.get('intensity_rr', float('nan')):.2f}",
              flush=True)
    dest = ROOT / "results/video_audit"
    dest.mkdir(parents=True, exist_ok=True)
    name = "audit_test.csv" if args.only else "audit.csv"
    pd.DataFrame(output).to_csv(dest / name, index=False)
    print(f"Saved {dest/name}. Manifest and annotations unchanged.")


if __name__ == "__main__":
    main()
