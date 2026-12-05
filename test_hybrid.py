"""Regression tests for the hybrid background registration fallback."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import cv2
import numpy as np
from src import optical_flow as of
from annotate_batch import analyze_runs


def main():
    cv2.setNumThreads(2)
    rng = np.random.default_rng(42)
    bg = cv2.GaussianBlur(rng.integers(0, 256, (240, 320), dtype=np.uint8), (5,5), 1)
    chest = cv2.GaussianBlur(rng.integers(0, 256, (100,110), dtype=np.uint8), (5,5), 1)
    roi = (115,80,90,80)
    polygon = np.array([[115,80],[204,80],[204,159],[115,159]])
    matrix, _, state = of.background_fallback(bg, bg.copy(), polygon)
    assert state == 'fixed_stable' and np.allclose(matrix, np.eye(2,3))
    moved = cv2.warpAffine(bg, np.float32([[1,0,4],[0,1,-3]]), (320,240), borderMode=cv2.BORDER_REFLECT)
    matrix, _, state = of.background_fallback(bg, moved, polygon)
    assert state == 'translation_fallback' and np.allclose(matrix[:,2], [4,-3], atol=0.8), (state,matrix)
    unrelated = cv2.GaussianBlur(rng.integers(0, 256, (240,320), dtype=np.uint8), (5,5), 1)
    assert of.background_fallback(bg, unrelated, polygon)[0] is None
    assert of.background_fallback(np.zeros_like(bg), np.zeros_like(bg), polygon)[0] is None
    print('Stable background, known translation, unrelated scene and flat background: OK')
    fs = 10
    t = np.arange(800)/fs
    motion = np.repeat(np.sin(2*np.pi*0.4*t)[:,None],10,axis=1)
    motion[100:103] = np.nan
    motion[400:420] = np.nan
    segments, info = analyze_runs([(np.arange(len(t))*3, motion, fs, 30)])
    assert len(segments) == 2 and info['interpolated_samples'] == 3
    assert abs(info['rr_video_candidate']-24)<0.1
    for seg in segments:
        assert seg['observed'][seg['peaks']].all()
    print('Short-gap interpolation, long-gap separation and observed events: OK')
    with TemporaryDirectory() as d:
        path = Path(d)/'hybrid.avi'
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*'MJPG'), 10, (320,240), False)
        assert writer.isOpened()
        for i in range(340):
            frame = bg.copy()
            dy = 3*np.sin(2*np.pi*0.4*i/10)
            frame[70:170,105:215] = cv2.warpAffine(chest, np.float32([[1,0,0],[0,1,dy]]), (110,100), borderMode=cv2.BORDER_REFLECT)
            if i>=300:
                frame = unrelated
            writer.write(frame)
        writer.release()
        with patch.object(of,'camera_transform',return_value=(None,0)):
            frames,motion,fs,fps,details,stopped = of.extract_motion(path,roi,diagnostics=True)
        assert stopped
        part = of.longest_valid_segment(motion,fs)
        _,_,info = of.detect_cycles(motion[part],fs)
        assert abs(info['rr_video_candidate']-24)<1.1, info
        assert sum(d['tracking_state'] in of.VALID_STATES[1:] for d in details)>250
        assert not np.isfinite(motion[frames>=300]).any()
        print(f'Forced Lucas–Kanade failure: {info["rr_video_candidate"]:.2f} RPM; scene cut rejected at {frames[-1]/fps:.1f} s')

if __name__ == '__main__':
    main()
