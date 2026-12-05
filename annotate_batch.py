"""Create a pairing manifest and generate video-only candidate annotations."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import cv2
import pandas as pd

from src.optical_flow import select_roi, extract_motion, detect_cycles, valid_segments, VALID_STATES, bridge_short_gaps

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
PAIRS = ROOT / 'video_pairs.csv'
FLOW_VERSION = 'tracked_v3'
ROI_FIELDS = ['roi_x', 'roi_y', 'roi_w', 'roi_h']


def init_manifest():
    if PAIRS.exists():
        raise FileExistsError(f'{PAIRS} already exists')
    audio = pd.read_csv(ROOT / 'results/rr_estimates.csv')
    pairs = audio[['file_path']].copy()
    pairs['video_path'] = pairs.file_path.map(lambda p: Path(p).with_suffix('.mp4').as_posix())
    for name in ROI_FIELDS + ['flow_start_s', 'flow_end_s', 'video_offset_s', 'audio_start_s', 'audio_end_s']:
        pairs[name] = np.nan
    pairs['roi_restarts'] = '[]'
    pairs['verified'] = 0
    pairs.to_csv(PAIRS, index=False)
    print(f'Created {PAIRS} with {len(pairs)} rows. Verify video paths and fill synchronization fields.')


def video_duration(video):
    cap = cv2.VideoCapture(str(video))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        n = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        if not cap.isOpened() or fps <= 0 or n <= 0:
            raise OSError(f'Cannot determine duration: {video}')
        return n/fps
    finally:
        cap.release()


def recover_motion(video, start, end, roi, restarts, interactive, save_restarts, previews):
    """Keep every extraction run, restarting with a new ROI after a long failure."""
    limit = min(video_duration(video), end if end is not None else float('inf'))
    if start >= limit:
        raise ValueError('Video interval is empty')
    plan = [(start, tuple(roi))]
    for item in restarts:
        t = float(item['start_s'])
        r = tuple(map(int, item['roi']))
        if not plan[-1][0] < t < limit or len(r) != 4:
            raise ValueError('Invalid saved ROI restart; use --reselect-roi')
        plan.append((t, r))
    runs, details = [], []
    i = 0
    stopped_any = False
    while i < len(plan):
        t, r = plan[i]
        stop_at = plan[i+1][0] if i+1 < len(plan) else limit
        frames, motion, fs, fps, tracking, stopped = extract_motion(
            video, r, max_seconds=stop_at, start_seconds=t, diagnostics=True,
            preview_frames=previews)
        runs.append((frames, motion, fs, fps))
        details.extend(tracking)
        stopped_any |= stopped
        i += 1
        if i < len(plan) or not stopped or not interactive or not len(frames):
            continue
        last = frames[-1]/fps
        default = np.ceil(last+1)
        if limit-default < 20:
            continue
        print(f'  Tracking lost at {last:.1f} s. Remaining video ends at {limit:.1f} s.')
        while True:
            value = input(f'  New ROI time in seconds [Enter={default:.0f}; s=skip remainder]: ').strip()
            if value.lower() == 's':
                break
            try:
                new_t = float(value) if value else float(default)
                if not np.isfinite(new_t) or not last+1/fps <= new_t <= limit-20:
                    raise ValueError('Choose a later time with at least 20 s remaining')
                new_roi = select_roi(video, start_seconds=new_t)
            except (ValueError, OSError, cv2.error) as exc:
                print(f'  {exc}. Try another time or type s.')
                continue
            plan.append((new_t, new_roi))
            save_restarts([dict(start_s=t0, roi=list(r0)) for t0,r0 in plan[1:]])
            break
    return runs, details, stopped_any, limit


def analyze_runs(runs):
    """Filter each continuous segment independently; never pool cross-gap periods."""
    segments, periods = [], []
    for frames, motion, fs, fps in runs:
        filled, observed = bridge_short_gaps(motion, fs)
        for part in valid_segments(filled, fs):
            f, measured = frames[part], observed[part]
            if measured.sum() < 20*fs:
                continue
            try:
                signal, peaks, info = detect_cycles(filled[part], fs)
            except ValueError:
                continue
            # Interpolation stabilizes filtering only. Reject events near the
            # imputed samples and never count periods spanning a missing sample.
            margin = max(1, round(0.15*fs))
            peaks = np.array([p for p in peaks if measured[max(0,p-margin):p+margin+1].all()], dtype=int)
            if len(peaks) < 2:
                continue
            event_frames = f[peaks]
            local_periods = [float((f[b]-f[a])/fps) for a,b in zip(peaks[:-1],peaks[1:])
                             if measured[a:b+1].all()]
            if not local_periods:
                continue
            periods.extend(local_periods)
            info.update(rr_video_candidate=60/np.median(local_periods), events=len(peaks),
                        interpolated_samples=int((~measured).sum()), observed_samples=int(measured.sum()))
            if not measured.all():
                info['status'] = 'review'
            segments.append(dict(frames=f, signal=signal, peaks=peaks, fps=fps, info=info, observed=measured))
    if not segments:
        raise ValueError('No usable continuous segment of 20 s with at least two events')
    weights = np.array([s['info']['observed_samples'] for s in segments])
    summary = dict(rr_video_candidate=60/np.median(periods),
                   rr_video_spectral=np.average([s['info']['rr_video_spectral'] for s in segments], weights=weights),
                   concentration=np.average([s['info']['concentration'] for s in segments], weights=weights),
                   channel=segments[0]['info']['channel'] if len(segments)==1 else -1,
                   events=sum(len(s['peaks']) for s in segments),
                   interpolated_samples=sum(s['info']['interpolated_samples'] for s in segments),
                   status='review' if len(segments)>1 or any(s['info']['status']=='review' for s in segments) else 'periodic')
    return segments, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--init', action='store_true')
    parser.add_argument('--select-roi', action='store_true', help='Select and save missing ROIs interactively')
    parser.add_argument('--only', help='Process paths containing this text')
    parser.add_argument('--reselect-roi', action='store_true', help='Replace the selected ROI at flow_start_s; implies overwrite')
    parser.add_argument('--preview', action='store_true', help='Save private ROI contact sheet for visual inspection')
    parser.add_argument('--overwrite', action='store_true')
    args = parser.parse_args()
    if args.init:
        init_manifest()
        return
    pairs = pd.read_csv(PAIRS)
    if 'roi_restarts' not in pairs:
        pairs['roi_restarts'] = '[]'
    pairs['roi_restarts'] = pairs['roi_restarts'].fillna('[]').astype(str)
    output = ROOT / 'results/optical_flow'
    output.mkdir(parents=True, exist_ok=True)
    summary_path = ROOT / 'results/video_candidates.csv'
    records = (pd.read_csv(summary_path).to_dict('records') if summary_path.exists() else [])
    by_path = {r['file_path']: r for r in records}
    for idx, row in pairs.iterrows():
        if args.only and args.only not in row.file_path:
            continue
        video = DATA / str(row.video_path)
        relative = Path(row.file_path).with_suffix('.csv')
        annotations = ROOT / 'annotations/candidates' / relative
        plot = output / relative.with_suffix('.png')
        if (annotations.exists() and plot.exists() and plot.with_name(plot.stem+'_segments.csv').exists() and row.file_path in by_path
                and by_path[row.file_path].get('status') in ('review', 'periodic') and not (args.overwrite or args.reselect_roi)
                and by_path[row.file_path].get('flow_version') == FLOW_VERSION):
            continue
        try:
            print(f'Processing {row.file_path}', flush=True)
            if not video.is_file():
                raise FileNotFoundError(video)
            start = 0.0 if pd.isna(row.flow_start_s) else float(row.flow_start_s)
            end = None if pd.isna(row.flow_end_s) else float(row.flow_end_s)
            if not np.isfinite(start) or start < 0 or (end is not None and (not np.isfinite(end) or end <= start)):
                raise ValueError('Invalid optical-flow interval')
            if args.reselect_roi or row[ROI_FIELDS].isna().any():
                if not (args.select_roi or args.reselect_roi):
                    print(f'SKIP {video.name}: select an ROI first')
                    continue
                roi = select_roi(video, start_seconds=start)
                pairs.loc[idx, ROI_FIELDS] = roi
                pairs.at[idx, 'roi_restarts'] = '[]'
                pairs.to_csv(PAIRS, index=False)
            else:
                roi = tuple(int(row[k]) for k in ROI_FIELDS)
            previews = [] if args.preview else None
            def save_restarts(items):
                pairs.at[idx, 'roi_restarts'] = json.dumps(items)
                pairs.to_csv(PAIRS, index=False)
            restarts = json.loads(pairs.at[idx, 'roi_restarts'])
            runs, tracking, stopped, limit = recover_motion(
                video, start, end, roi, restarts, args.select_roi or args.reselect_roi,
                save_restarts, previews)
            fs, fps = runs[0][2:]
            tracking_path = plot.with_name(plot.stem + '_tracking.csv')
            tracking_path.parent.mkdir(parents=True, exist_ok=True)
            pd.DataFrame(tracking, columns=['frame','time_s','tracking_state','camera_shift_px','inliers','roi_x','roi_y','roi_w','roi_h']).to_csv(tracking_path, index=False)
            if previews:
                # Save locally only: this contains identifiable participant frames.
                step = max(1, int(np.ceil(len(previews)/24)))
                chosen = previews[::step]
                if chosen[-1] is not previews[-1]:
                    chosen.append(previews[-1])
                cols = min(4, len(chosen))
                rows = int(np.ceil(len(chosen)/cols))
                fig, axes = plt.subplots(rows, cols, figsize=(3*cols, 4*rows), squeeze=False)
                for ax in axes.flat:
                    ax.axis('off')
                for ax, (t, image) in zip(axes.flat, chosen):
                    ax.imshow(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
                    ax.set_title(f'{t:.1f} s')
                fig.tight_layout()
                fig.savefig(plot.with_name(plot.stem + '_roi_preview.jpg'), dpi=100)
                plt.close(fig)
            segments, info = analyze_runs(runs)
            valid_samples = sum(seg['info']['observed_samples'] for seg in segments)
            coverage = min(1., valid_samples / ((limit-start)*fs))
            info.update(tracking_coverage=coverage, tracking_stopped=stopped,
                        valid_start_s=segments[0]['frames'][0]/fps,
                        valid_end_s=segments[-1]['frames'][-1]/fps,
                        n_segments=len(segments), analyzed_seconds=valid_samples/fs,
                        flow_version=FLOW_VERSION)
            valid_frames = {int(f) for seg in segments for f in seg['frames'][seg['observed']]}
            fallback_samples = sum(d['frame'] in valid_frames and d['tracking_state'] in VALID_STATES[1:] for d in tracking)
            info['fallback_fraction'] = fallback_samples / valid_samples
            if coverage < 0.95 or stopped or fallback_samples:
                info['status'] = 'review'
            annotations.parent.mkdir(parents=True, exist_ok=True)
            plot.parent.mkdir(parents=True, exist_ok=True)
            events, intervals = [], []
            fig, (ax, track_ax) = plt.subplots(2, 1, figsize=(12, 6), sharex=True, gridspec_kw={'height_ratios':[3,1]})
            for i, seg in enumerate(segments, 1):
                f, signal, peaks = seg['frames'], seg['signal'], seg['peaks']
                t = f/fps
                events.extend(dict(frame=int(k), time_s=k/fps) for k in f[peaks])
                intervals.append(dict(segment=i, start_s=t[0], end_s=t[-1],
                                      first_event_s=t[peaks[0]], last_event_s=t[peaks[-1]], **seg['info']))
                ax.plot(t, np.where(seg['observed'], signal, np.nan), lw=0.9)
                ax.plot(t[peaks], signal[peaks], 'r.', label='Candidate events' if i==1 else None)
                track_ax.axvspan(t[0], t[-1], alpha=0.12, color='green', label='Analyzed interval' if i==1 else None)
            pd.DataFrame(events, columns=['frame','time_s']).to_csv(annotations, index=False, float_format='%.6f')
            pd.DataFrame(intervals).to_csv(plot.with_name(plot.stem+'_segments.csv'), index=False)
            ax.set(ylabel='Normalized signed flow', title=f'{video.stem}: {info["rr_video_candidate"]:.2f} RPM ({info["status"]})')
            ax.legend(); ax.grid(alpha=0.25)
            tracking_df = pd.DataFrame(tracking)
            for i, (run_frames, _, _, _) in enumerate(runs):
                part = tracking_df[tracking_df.frame.isin(run_frames)]
                track_ax.plot(part.time_s, part.camera_shift_px, lw=0.8, label='Camera displacement' if i==0 else None)
            invalid = ~tracking_df.tracking_state.isin(VALID_STATES)
            fallback = tracking_df.tracking_state.isin(VALID_STATES[1:])
            if fallback.any():
                track_ax.scatter(tracking_df.time_s[fallback], tracking_df.camera_shift_px[fallback], s=7, c='orange', label='Fallback samples')
            track_ax.scatter(tracking_df.time_s[invalid], np.zeros(invalid.sum()), s=6, c='red', label='Rejected samples')
            ax.set_xlim(start, limit)
            track_ax.set(xlabel='Video time (s)', ylabel='Shift (px)')
            track_ax.legend(loc='upper right', fontsize=8); track_ax.grid(alpha=0.25)
            fig.tight_layout(); fig.savefig(plot, dpi=150); plt.close(fig)
            by_path[row.file_path] = dict(file_path=row.file_path, video_path=row.video_path,
                                         fps=fps, processing_fs=fs, flow_start_s=start, flow_end_s=end, **info)
            print(video.name, info)
        except (OSError, ValueError, cv2.error) as exc:
            print(f'ERROR {video.name}: {exc}')
            by_path[row.file_path] = dict(file_path=row.file_path, video_path=row.video_path,
                                         status='error', error=str(exc), flow_version=FLOW_VERSION)
        pd.DataFrame(by_path.values()).to_csv(summary_path, index=False)




if __name__ == '__main__':
    main()
