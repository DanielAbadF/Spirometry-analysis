"""Experimental video-only harmonic audit. Never modifies the v3 artifacts.

Run from repository root: py harmonic_video_audit.py
Default: the 7 screened intervals and the known double-detection case.
--all-audited: all 14 intervals; --only TEXT: any matching audited interval.
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import cv2
from scipy.signal import butter, sosfiltfilt, welch, find_peaks

ROOT = Path(__file__).resolve().parent
MIN_HZ, MAX_HZ = 0.1, 1.5
CONTROL = "teni_day1/1_teni_normal.wav"
REJECTED = "daniel_day2/12_immediately_after_plank.wav"


def bandpass(x, fs, low, high):
    sos = butter(3, [low, high], btype="bandpass", fs=fs, output="sos")
    return sosfiltfilt(sos, x, axis=0)


def spectral_evidence(x, fs):
    """Use four spatial quadrants, with x/y power combined within each."""
    nper = min(len(x), round(40 * fs))
    df = fs / nper
    f, p = welch(x, fs=fs, axis=0, nperseg=nper,
                 nfft=4*nper, detrend="constant")
    keep = (f >= MIN_HZ) & (f <= MAX_HZ)
    f, p = f[keep], p[keep]
    q = p[:, 2:].reshape(len(f), 4, 2).sum(axis=2)
    total = np.trapz(q, f, axis=0) if not hasattr(np, "trapezoid") else np.trapezoid(q, f, axis=0)
    active = total > max(1e-14, 0.03*total.max())
    if active.sum() < 2:
        raise ValueError("Fewer than two active quadrants")
    q = q[:, active] / total[active]
    pooled = q.mean(axis=1)
    primary = float(f[np.argmax(pooled)])
    # A subharmonic must itself be a local spectral maximum.
    half = primary / 2
    tol = max(df, 0.08 * half)
    pk, _ = find_peaks(pooled)
    options = pk[np.abs(f[pk]-half) <= tol]
    support, ratio, lower = 0, np.nan, np.nan
    if half >= MIN_HZ and len(options):
        lower = float(f[options[np.argmax(pooled[options])]])
        def energy(center):
            mask = abs(f-center) <= max(df, 0.08*center)
            return q[mask].sum(axis=0)
        low, high = energy(lower), energy(primary)
        ratios = low / np.maximum(high, 1e-12)
        # Require a nearby local maximum in each supporting quadrant,
        # not just leakage from another peak.
        for j in range(q.shape[1]):
            peaks, _ = find_peaks(q[:, j])
            if ratios[j] >= 0.25 and np.any(abs(f[peaks]-lower) <= tol):
                support += 1
        ratio = float(low.sum()/max(high.sum(), 1e-12))
    half_concentration = (float(pooled[abs(f-lower) <= max(df, 0.08*lower)].sum()/pooled.sum())
                          if np.isfinite(lower) else np.nan)
    half_evidence = bool(support >= 2 and ratio >= 0.25)
    accepted = bool(half_evidence and half_concentration >= 0.20)
    chosen = lower if accepted else primary
    # Candidate concentration measured on pooled normalized spectra.
    concentration = float(pooled[abs(f-chosen) <= max(df, 0.08*chosen)].sum()/pooled.sum())
    return f, pooled, dict(primary_hz=primary, lower_hz=lower,
                            half_support=support, active_quadrants=int(active.sum()),
                            half_power_ratio=ratio, half_concentration=half_concentration,
                            half_evidence=half_evidence, harmonic_candidate=accepted,
                            chosen_hz=float(chosen), concentration=concentration)


def detect(motion, fs):
    """Find a same-phase candidate after spatial pooling and harmonic screening.

    The targeted filter is a hypothesis, not proof of a respiratory cycle.
    Return diagnostics to reveal low concentration and local frequency changes.
    """
    if len(motion) < 20*fs:
        raise ValueError("Need 20 seconds")
    broad = bandpass(motion, fs, MIN_HZ, MAX_HZ)
    f, power, info = spectral_evidence(broad, fs)
    target = info["chosen_hz"]
    low = max(0.065, 0.65*target)
    high = min(MAX_HZ, 1.4*target)
    # Fit a spatial direction only on the chosen band. Retain the sign.
    narrow = bandpass(broad, fs, low, high)
    scale = np.std(broad, axis=0)
    keep = scale > max(1e-8, 0.08*scale.max())
    if not keep.any():
        raise ValueError("No useful signed motion")
    x = narrow[:, keep]/scale[keep]
    _, _, vh = np.linalg.svd(x, full_matrices=False)
    weights = vh[0]
    projected = x @ weights
    projected_broad = (broad[:, keep]/scale[keep]) @ weights
    if np.corrcoef(projected, broad[:, keep][:, np.argmax(abs(weights))])[0, 1] < 0:
        projected *= -1
        projected_broad *= -1
    sd = projected.std()
    if sd <= 1e-8:
        raise ValueError("Degenerate projection")
    signal = projected / sd
    peaks, _ = find_peaks(signal, distance=max(1, round(0.70*fs/target)),
                          prominence=0.5)
    peaks = peaks[(peaks >= 2*fs) & (peaks < len(signal)-2*fs)]
    # Local spectra flag nonstationarity or a mixture of rates.
    local = []
    width, step = round(30*fs), round(15*fs)
    if len(broad) >= width:
        starts = sorted(set(list(range(0, len(broad)-width+1, step)) +
                            [len(broad)-width]))
        for a in starts:
            try:
                _, _, w = spectral_evidence(broad[a:a+width], fs)
                local.append(w["chosen_hz"]*60)
            except ValueError:
                pass
    local_support = (float(np.mean(np.abs(np.asarray(local)/60-target)
                                   <= max(0.05, 0.2*target))) if local else np.nan)
    projection_fraction = float(np.var(projected)/max(np.var(projected_broad), 1e-12))
    info.update(local_rates=local, local_support=local_support,
                projection_fraction=projection_fraction)
    return signal, peaks, info, f, power


def process(row, old, output):
    # Reuse the exact original camera compensation and saved ROI restarts.
    from annotate_batch import recover_motion
    from src.optical_flow import bridge_short_gaps, valid_segments
    path = str(row.file_path)
    video = ROOT / "data" / str(row.video_path)
    if not video.is_file():
        raise FileNotFoundError(video)
    roi = tuple(int(getattr(row, k)) for k in ("roi_x", "roi_y", "roi_w", "roi_h"))
    start = 0.0 if pd.isna(row.flow_start_s) else float(row.flow_start_s)
    end = None if pd.isna(row.flow_end_s) else float(row.flow_end_s)
    restarts = json.loads(row.roi_restarts if pd.notna(row.roi_restarts) else "[]")
    lo, hi = float(row.start_video_s), float(row.end_video_s)
    # Cache only numeric motion, not video frames.
    rel = Path(path).with_suffix(".csv")
    base = output / rel.parent / rel.stem
    base.parent.mkdir(parents=True, exist_ok=True)
    cache = base.with_name(base.name+"_motion.npz")
    key = json.dumps(dict(video=str(video), size=video.stat().st_size,
                          mtime=video.stat().st_mtime_ns, roi=roi, start=start,
                          end=end, restarts=restarts))
    runs = None
    if cache.exists():
        with np.load(cache, allow_pickle=False) as data:
            if data["key"].item() == key:
                runs = [(data[f"frames{i}"], data[f"motion{i}"],
                         float(data[f"fs{i}"]), float(data[f"fps{i}"]))
                        for i in range(int(data["n"]))]
    if runs is None:
        runs, _, _, _ = recover_motion(video, start, end, roi, restarts,
                                       False, lambda _: None, None)
        arrays = dict(key=key, n=len(runs))
        for i, (frames, motion, fs, fps) in enumerate(runs):
            arrays.update({f"frames{i}":frames, f"motion{i}":motion,
                           f"fs{i}":fs, f"fps{i}":fps})
        np.savez_compressed(cache, **arrays)
    events, stats, periods, old_periods = [], [], [], []
    observed_seconds = 0.0
    fig, axes = plt.subplots(2, 1, figsize=(12, 6))
    for frames, motion, fs, fps in runs:
        filled, observed = bridge_short_gaps(motion, fs)
        for part in valid_segments(filled, fs):
            indices = np.arange(part.start, part.stop)
            indices = indices[(frames[indices]/fps >= lo) &
                              (frames[indices]/fps <= hi)]
            if len(indices) < 20*fs or observed[indices].sum() < 20*fs:
                continue
            t = frames[indices]/fps
            obs = observed[indices]
            signal, peaks, info, f, power = detect(filled[indices], fs)
            margin = max(1, round(0.15*fs))
            peaks = np.asarray([p for p in peaks
                                if obs[max(0,p-margin):p+margin+1].all()], dtype=int)
            def intervals(p):
                return [float(t[b]-t[a]) for a,b in zip(p[:-1],p[1:])
                        if obs[a:b+1].all()]
            pp = intervals(peaks)
            # Original events restricted to the same segment and gap policy.
            old_frames = old.frame.to_numpy(dtype=int)
            old_idx = np.flatnonzero(np.isin(frames[indices], old_frames))
            old_idx = np.asarray([p for p in old_idx
                                  if p >= 2*fs and p < len(t)-2*fs
                                  and obs[max(0,p-margin):p+margin+1].all()], dtype=int)
            op = intervals(old_idx)
            periods.extend(pp)
            old_periods.extend(op)
            observed_seconds += obs.sum()/fs
            events.extend(dict(frame=int(frames[indices[p]]), time_s=t[p])
                          for p in peaks)
            stats.append(dict(start_s=t[0], end_s=t[-1],
                              observed_seconds=obs.sum()/fs, new_events=len(peaks),
                              old_events=len(old_idx), valid_periods=len(pp),
                              new_rr=60/np.mean(pp) if pp else np.nan,
                              old_rr=60/np.mean(op) if op else np.nan, **info))
            axes[0].plot(t, np.where(obs, signal, np.nan), lw=0.9)
            axes[0].scatter(t[peaks], signal[peaks], s=10, color="tab:green")
            axes[1].plot(f*60, power, lw=0.9)
            axes[1].axvline(info["chosen_hz"]*60, color="tab:green", alpha=.6)
    if not stats:
        plt.close(fig)
        raise ValueError("No usable interval of 20 seconds")
    # Old events shown on their own row, without assuming phase equality.
    old_times = old.time_s[(old.time_s >= lo) & (old.time_s <= hi)]
    axes[0].scatter(old_times, np.full(len(old_times), axes[0].get_ylim()[0]),
                    marker="|", color="tab:red", s=35, label="v3 events")
    axes[0].set(xlabel="Video time (s)", ylabel="Signed projection",
                title="Green: experimental events; red: original v3 events")
    axes[0].legend()
    axes[1].set(xlabel="RPM", ylabel="Normalized quadrant PSD")
    fig.tight_layout()
    fig.savefig(base.with_suffix(".png"), dpi=130)
    plt.close(fig)
    pd.DataFrame(events, columns=["frame","time_s"]).to_csv(
        base.with_name(base.name+"_events.csv"), index=False)
    pd.DataFrame(stats).to_csv(base.with_name(base.name+"_segments.csv"), index=False)
    weights = np.array([s["observed_seconds"] for s in stats])
    def avg(field):
        vals = np.array([s[field] for s in stats], dtype=float)
        ok = np.isfinite(vals)
        return float(np.average(vals[ok], weights=weights[ok])) if ok.any() else np.nan
    new_rr = 60/np.mean(periods) if periods else np.nan
    old_rr = 60/np.mean(old_periods) if old_periods else np.nan
    coverage = min(1., observed_seconds/(hi-lo))
    local = avg("local_support")
    conc = avg("concentration")
    fraction = avg("projection_fraction")
    # Diagnostic threshold only: no automatic reference approval.
    quality = ("review_candidate" if len(periods)>=5 and coverage>=.85
               and conc>=.2 and fraction>=.3 and np.isfinite(local)
               and local>=.6 and not any(s["half_evidence"] and not s["harmonic_candidate"] for s in stats) else "inconclusive")
    return dict(file_path=path, original_status=row.review_status,
                original_audit_rr=row.flow_rr, intensity_rr=row.intensity_rr,
                old_rr_same_support=old_rr, new_rr=new_rr,
                old_events_same_support=sum(s["old_events"] for s in stats),
                new_events=len(events), valid_periods=len(periods),
                coverage=coverage, spectral_rr=60*avg("chosen_hz"),
                primary_rr=60*avg("primary_hz"), half_support=avg("half_support"),
                harmonic_segments=sum(s["harmonic_candidate"] for s in stats),
                ambiguous_half_segments=sum(s["half_evidence"] and not s["harmonic_candidate"] for s in stats),
                segments=len(stats), concentration=conc, local_support=local,
                projection_fraction=fraction, status=quality)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all-audited", action="store_true")
    parser.add_argument("--only", help="Substring of file_path")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    pairs = pd.read_csv(ROOT/"video_pairs.csv")
    audit = pd.read_csv(ROOT/"results/video_audit/audit.csv")
    fields = ["file_path","review_status","flow_rr","intensity_rr",
              "start_video_s","end_video_s"]
    rows = pairs.merge(audit[fields], on="file_path", validate="one_to_one")
    if args.only:
        rows = rows[rows.file_path.str.contains(args.only, regex=False)]
    elif not args.all_audited:
        rows = rows[rows.review_status.isin(["manual_verified","visual_consensus"])
                    | rows.file_path.isin([CONTROL, REJECTED])]
    if rows.empty:
        raise ValueError("No matching audited recordings")
    output = ROOT/"results/harmonic_video_audit"
    output.mkdir(parents=True, exist_ok=True)
    summary = output/"summary.csv"
    records = (pd.read_csv(summary).to_dict("records") if summary.exists() else [])
    by_path = {r["file_path"]: r for r in records}
    for row in rows.itertuples(index=False):
        print("Processing", row.file_path, flush=True)
        try:
            old = pd.read_csv(ROOT/"annotations/candidates"/Path(row.file_path).with_suffix(".csv"))
            result = process(row, old, output)
        except (ValueError, OSError, RuntimeError, cv2.error, np.linalg.LinAlgError) as exc:
            result = dict(file_path=row.file_path, status="error", error=str(exc))
        by_path[row.file_path] = result
        pd.DataFrame(by_path.values()).to_csv(summary, index=False)
        print(result, flush=True)
    print("Saved", summary, "-- original files unchanged.")


if __name__ == "__main__":
    main()
