"""Video-only respiratory event candidates; manual verification is required."""
from pathlib import Path

import cv2
import numpy as np
from scipy.signal import butter, sosfiltfilt, welch, find_peaks


TARGET_FS = 10
MAX_WIDTH = 480
MIN_RR, MAX_RR = 6, 90
FAILURE_SECONDS = 3.0
VALID_STATES = ('ok', 'fixed_stable', 'translation_fallback')


def resize_frame(frame):
    h, w = frame.shape[:2]
    scale = min(1, MAX_WIDTH / w)
    return cv2.resize(frame, (round(w * scale), round(h * scale)),
                      interpolation=cv2.INTER_AREA)


def select_roi(path, start_seconds=0):
    cap = cv2.VideoCapture(str(path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or fps <= 0:
            raise OSError(f'Cannot read {path}')
        cap.set(cv2.CAP_PROP_POS_FRAMES, round(start_seconds * fps))
        ok, frame = cap.read()
        if not ok:
            raise OSError(f'Cannot read {path} at {start_seconds}s')
        frame = resize_frame(frame)
        roi = tuple(map(int, cv2.selectROI('Select chest / shoulders', frame,
                                          showCrosshair=True, fromCenter=False)))
        if min(roi[2:]) < 16:
            raise ValueError('ROI cancelled or too small')
        return roi
    finally:
        cap.release()
        cv2.destroyAllWindows()


def camera_transform(previous, current, polygon):
    """Estimate a similarity transform from sparse background tracks only."""
    mask = np.full(previous.shape, 255, dtype=np.uint8)
    cv2.fillConvexPoly(mask, np.round(polygon).astype(np.int32), 0)
    # Exclude an extra margin around the torso, not just the ROI itself.
    mask = cv2.erode(mask, np.ones((25, 25), np.uint8))
    points = cv2.goodFeaturesToTrack(previous, maxCorners=180, qualityLevel=0.01,
                                     minDistance=9, mask=mask)
    if points is None or len(points) < 12:
        return None, 0
    params = dict(winSize=(21, 21), maxLevel=3,
                  criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 25, 0.01))
    forward, status, _ = cv2.calcOpticalFlowPyrLK(previous, current, points, None, **params)
    if forward is None or status is None:
        return None, 0
    good = status.ravel().astype(bool) & np.isfinite(forward).all(axis=(1, 2))
    points, forward = points[good], forward[good]
    if len(points) < 12:
        return None, 0
    backward, status, _ = cv2.calcOpticalFlowPyrLK(current, previous, forward, None, **params)
    if backward is None or status is None:
        return None, 0
    good = (status.ravel().astype(bool) &
            (np.linalg.norm((backward-points).reshape(-1, 2), axis=1) < 1.0))
    p, q = points[good].reshape(-1, 2), forward[good].reshape(-1, 2)
    if len(p) < 12:
        return None, 0
    matrix, inliers = cv2.estimateAffinePartial2D(p, q, method=cv2.RANSAC,
                                                ransacReprojThreshold=1.5)
    if matrix is None or inliers is None:
        return None, 0
    selected = p[inliers.ravel().astype(bool)]
    n = len(selected)
    scale = np.linalg.norm(matrix[:, 0])
    # Avoid accepting a transformation supported only by a small moving object.
    if (n < 10 or n / len(p) < 0.5 or not np.isfinite(matrix).all()
            or not 0.85 <= scale <= 1.18
            or np.ptp(selected[:, 0]) < 0.20 * previous.shape[1]
            or np.ptp(selected[:, 1]) < 0.20 * previous.shape[0]):
        return None, n
    return matrix, n


def background_fallback(previous, current, polygon):
    """Use separated textured background tiles when sparse registration fails.

    Identity requires direct photometric evidence; translation requires consensus
    among spatially separated tiles. No evidence means no measurement.
    """
    h, w = previous.shape
    mask = np.full((h, w), 255, np.uint8)
    cv2.fillConvexPoly(mask, np.round(polygon).astype(np.int32), 0)
    mask = cv2.erode(mask, np.ones((41, 41), np.uint8))
    centers, shifts, stable = [], [], []
    eligible = 0
    for y0, y1 in zip(np.linspace(0, h, 6, dtype=int)[:-1], np.linspace(0, h, 6, dtype=int)[1:]):
        for x0, x1 in zip(np.linspace(0, w, 5, dtype=int)[:-1], np.linspace(0, w, 5, dtype=int)[1:]):
            if min(y1-y0, x1-x0) < 24 or not np.all(mask[y0:y1, x0:x1]):
                continue
            a = previous[y0:y1, x0:x1].astype(np.float32)
            b = current[y0:y1, x0:x1].astype(np.float32)
            # Ignore flat tiles, but retain anisotropic textured tiles for the
            # direct stability check. Removing a brightness offset is robust
            # to small global exposure changes.
            if a.std() < 5 or b.std() < 5:
                continue
            eligible += 1
            center = ((x0+x1)/2, (y0+y1)/2)
            d = (b-a) - np.median(b-a)
            if np.mean(np.abs(d)) <= 2.5 and np.percentile(np.abs(d), 90) <= 6:
                stable.append(center)
            if min(np.mean(np.abs(np.diff(a, axis=0))), np.mean(np.abs(np.diff(a, axis=1)))) < 0.7:
                continue
            window = cv2.createHanningWindow((a.shape[1], a.shape[0]), cv2.CV_32F)
            delta, response = cv2.phaseCorrelate(a-a.mean(), b-b.mean(), window)
            if np.isfinite(delta).all() and response >= 0.25 and np.linalg.norm(delta) <= min(a.shape)*0.25:
                centers.append(center)
                shifts.append(delta)
    def distributed(points):
        return len(points) >= 3 and (np.ptp(np.asarray(points)[:,0]) >= 0.25*w or
                                    np.ptp(np.asarray(points)[:,1]) >= 0.25*h)
    if eligible and len(stable) >= 0.6*eligible and distributed(stable):
        return np.array([[1.,0.,0.],[0.,1.,0.]]), len(stable), 'fixed_stable'
    if len(shifts) >= 3:
        shifts, centers = np.asarray(shifts), np.asarray(centers)
        # Find the largest cluster of mutually compatible translations.
        dist = np.linalg.norm(shifts[:,None,:]-shifts[None,:,:], axis=2)
        support = dist <= 1.5
        good = support[np.argmax(support.sum(axis=1))]
        if good.sum() >= max(3, np.ceil(0.5*eligible)) and distributed(centers[good]):
            dx, dy = np.median(shifts[good], axis=0)
            return np.array([[1.,0.,dx],[0.,1.,dy]]), int(good.sum()), 'translation_fallback'
    return None, 0, 'tracking_lost'


def register_background(previous, current, polygon):
    matrix, inliers = camera_transform(previous, current, polygon)
    if matrix is not None:
        return matrix, inliers, 'ok'
    return background_fallback(previous, current, polygon)


def transform_points(points, matrix):
    return points @ matrix[:, :2].T + matrix[:, 2]


def frame_preview(gray, polygon, state):
    image = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    color = ((0, 200, 0) if state in ('ok', 'initial') else
             (0, 190, 255) if state in VALID_STATES else (0, 0, 255))
    cv2.polylines(image, [np.round(polygon).astype(np.int32)], True, color, 3)
    return image


def extract_motion(path, roi, max_seconds=None, start_seconds=0, diagnostics=False, preview_frames=None):
    """Track a chest ROI via background registration; measure residual dense flow.

    ROI coordinates refer to the resized frame at start_seconds. If sparse registration fails, independent background stability or translation
    evidence permits a fallback. Unconfirmed samples remain NaN. A sustained failure stops
    extraction so the user can reselect the ROI at a later time.
    """
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not cap.isOpened() or not np.isfinite(fps) or fps <= 0:
        cap.release()
        raise OSError(f'Invalid video or FPS: {path}')
    stride = max(1, round(fps / TARGET_FS))
    fs = fps / stride
    x, y, w, h = map(int, roi)
    corners = np.array([[x,y], [x+w-1,y], [x+w-1,y+h-1], [x,y+h-1]], dtype=float)
    regions = [(0, 0, w, h), (0, 0, w//2, h//2),
               (w//2, 0, w, h//2), (0, h//2, w//2, h),
               (w//2, h//2, w, h)]
    initial = round(start_seconds * fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES, initial)
    previous, previous_patch, last_good = None, None, initial
    pose = np.eye(3)
    key_gray, key_pose, key_index = None, np.eye(3), initial
    origin = np.array([[1.,0.,x], [0.,1.,y], [0.,0.,1.]])
    motion, frames, details = [], [], []
    index = initial - 1
    stopped = False
    try:
        while cap.grab():
            index += 1
            if max_seconds is not None and index / fps >= max_seconds:
                break
            if (index-initial) % stride:
                continue
            ok, frame = cap.retrieve()
            if not ok:
                raise OSError(f'Cannot decode frame {index}: {path}')
            gray = cv2.cvtColor(resize_frame(frame), cv2.COLOR_BGR2GRAY)
            if previous is None:
                if min(x,y) < 0 or min(w,h) < 16 or x+w > gray.shape[1] or y+h > gray.shape[0]:
                    raise ValueError('ROI outside resized image or too small')
                previous, previous_patch = gray, gray[y:y+h, x:x+w].copy()
                key_gray = gray
                if preview_frames is not None:
                    preview_frames.append((index/fps, frame_preview(gray, corners, 'initial')))
                continue
            polygon = transform_points(corners, pose[:2])
            key_polygon = transform_points(corners, key_pose[:2])
            matrix, inliers, method = register_background(key_gray, gray, key_polygon)
            base_pose = key_pose
            if matrix is None and key_index != last_good:
                matrix, inliers, method = register_background(previous, gray, polygon)
                base_pose = pose
            values = np.full(10, np.nan)
            shift = np.nan
            state = 'tracking_lost'
            if matrix is not None:
                new_pose = np.vstack([matrix, [0,0,1]]) @ base_pose
                new_polygon = transform_points(corners, new_pose[:2])
                shift = float(np.max(np.linalg.norm(new_polygon-polygon, axis=1)))
                if (new_polygon[:,0].min() >= 0 and new_polygon[:,1].min() >= 0
                        and new_polygon[:,0].max() < gray.shape[1]-1
                        and new_polygon[:,1].max() < gray.shape[0]-1):
                    patch = cv2.warpAffine(gray, (new_pose @ origin)[:2], (w,h),
                                           flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
                    # Even a successfully registered large jump can blur the frame.
                    if index-last_good == stride and shift <= 5.0:
                        flow = cv2.calcOpticalFlowFarneback(previous_patch, patch, None,
                                                            0.5, 3, 15, 3, 5, 1.2, 0)
                        values = np.array([np.mean(flow[b:d,a:c,axis])
                                           for a,b,c,d in regions for axis in (0,1)])
                        state = method
                    else:
                        state = 'motion_jump'
                    pose, previous, previous_patch, last_good = new_pose, gray, patch, index
                    # Register to a keyframe instead of accumulating frame-to-frame drift.
                    if (index-key_index >= 5*fps or
                            np.max(np.linalg.norm(new_polygon-key_polygon, axis=1)) > 25
                            or base_pose is not key_pose):
                        key_gray, key_pose, key_index = gray, pose.copy(), index
                else:
                    state = 'roi_outside_frame'
            polygon = transform_points(corners, pose[:2])
            motion.append(values)
            frames.append(index)
            details.append(dict(frame=index, time_s=index/fps, tracking_state=state,
                                camera_shift_px=shift, inliers=inliers,
                                roi_x=polygon[:,0].min(), roi_y=polygon[:,1].min(),
                                roi_w=np.ptp(polygon[:,0])+1, roi_h=np.ptp(polygon[:,1])+1))
            if preview_frames is not None and (len(details) % max(1, round(5*fs)) == 0
                    or index-last_good >= FAILURE_SECONDS*fps or state == 'motion_jump'):
                preview_frames.append((index/fps, frame_preview(gray, polygon, state)))
            if index-last_good >= FAILURE_SECONDS*fps:
                stopped = True
                break
    finally:
        cap.release()
    result = (np.asarray(frames), np.asarray(motion).reshape(-1,10), fs, fps)
    return (*result, details, stopped) if diagnostics else result


def bridge_short_gaps(motion, fs, max_seconds=0.5):
    """Interpolate only short, bounded gaps for filtering, retaining their mask.

    Never interpolate across manual ROI restarts (each run is passed separately).
    Interpolated samples cannot be candidate events or support measured periods.
    """
    filled = motion.copy()
    observed = np.isfinite(motion).all(axis=1)
    bounds = np.flatnonzero(np.diff(np.r_[False, ~observed, False]))
    for a, b in zip(bounds[::2], bounds[1::2]):
        if a == 0 or b == len(motion) or b-a > round(max_seconds*fs):
            continue
        fraction = np.arange(1, b-a+1)[:,None] / (b-a+1)
        filled[a:b] = (1-fraction)*filled[a-1] + fraction*filled[b]
    return filled, observed


def valid_segments(motion, fs, min_seconds=20):
    """Return every sufficiently long uninterrupted finite segment."""
    valid = np.isfinite(motion).all(axis=1)
    bounds = np.flatnonzero(np.diff(np.r_[False, valid, False]))
    return [slice(a, b) for a, b in zip(bounds[::2], bounds[1::2])
            if b-a >= min_seconds*fs]


def longest_valid_segment(motion, fs):
    """Backward-compatible helper for the original single-segment test."""
    segments = valid_segments(motion, fs)
    if not segments:
        raise ValueError('No uninterrupted tracking interval of 20 s')
    return max(segments, key=lambda s: s.stop-s.start)


def detect_cycles(motion, fs):
    """Select the most periodic signed motion channel using video only."""
    if len(motion) < 20 * fs or fs <= 2 * MAX_RR / 60:
        raise ValueError('Need at least 20 seconds and adequate sampling rate')
    sos = butter(3, [MIN_RR/60, MAX_RR/60], fs=fs,
                 btype='bandpass', output='sos')
    signals = sosfiltfilt(sos, motion, axis=0)
    candidates = []
    for i, signal in enumerate(signals.T):
        scale = np.std(signal)
        if scale < 1e-8:
            continue
        freq, power = welch(signal, fs=fs, nperseg=min(len(signal), round(30*fs)))
        band = (freq >= MIN_RR/60) & (freq <= MAX_RR/60)
        freq, power = freq[band], power[band]
        if not len(power) or power.sum() <= 0:
            continue
        dominant = freq[np.argmax(power)]
        concentration = power[np.abs(freq-dominant) <= 0.06].sum() / power.sum()
        candidates.append((concentration, i, dominant, scale))
    if not candidates:
        raise ValueError('No periodic motion channel')
    score, channel, dominant, scale = max(candidates)
    signal = signals[:, channel] / scale
    peaks, _ = find_peaks(signal, distance=max(1, round(0.55*fs/dominant)),
                          prominence=0.5)
    # Avoid filter boundary effects; all remaining candidates are retained for review.
    peaks = peaks[(peaks >= 2*fs) & (peaks < len(signal)-2*fs)]
    intervals = np.diff(peaks) / fs
    rr = 60 / np.median(intervals) if len(intervals) else np.nan
    irregularity = (np.median(np.abs(intervals-np.median(intervals))) /
                    np.median(intervals)) if len(intervals) else np.nan
    spectral_rr = 60 * dominant
    review = (len(peaks) < 5 or score < 0.45 or not np.isfinite(rr)
              or abs(rr-spectral_rr) > 0.15*spectral_rr or irregularity > 0.2
              or (len(intervals) > 0 and np.any((intervals < 0.6/dominant) |
                                               (intervals > 1.6/dominant))))
    return signal, peaks, dict(rr_video_candidate=rr, rr_video_spectral=spectral_rr,
                               concentration=score, channel=channel,
                               events=len(peaks), status='review' if review else 'periodic')
