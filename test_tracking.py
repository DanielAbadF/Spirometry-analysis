"""Synthetic independent camera motion and respiration test."""
import tempfile
from pathlib import Path
import cv2
import numpy as np
from src.optical_flow import extract_motion, detect_cycles, longest_valid_segment


def main():
    cv2.setNumThreads(2)
    rng = np.random.default_rng(42)
    background = rng.integers(0, 256, (240, 320), dtype=np.uint8)
    background = cv2.GaussianBlur(background, (5,5), 1)
    chest = rng.integers(0,256,(100,110), dtype=np.uint8)
    chest = cv2.GaussianBlur(chest,(5,5),1)
    fs = 10
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)/'synthetic.avi'
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*'MJPG'), fs, (320,240), False)
        assert writer.isOpened()
        for i in range(400):
            t = i/fs
            frame = background.copy()
            delta = 3*np.sin(2*np.pi*0.4*t)
            moving_chest = cv2.warpAffine(chest, np.float32([[1,0,0],[0,1,delta]]), (110,100), borderMode=cv2.BORDER_REFLECT)
            frame[70:170,105:215] = moving_chest
            # Camera has unrelated oscillatory motion and a permanent shift.
            tx = 3*np.sin(2*np.pi*0.7*t)+(10 if t>=20 else 0)
            ty = 4*np.sin(2*np.pi*0.25*t)
            frame = cv2.warpAffine(frame,np.float32([[1,0,tx],[0,1,ty]]),(320,240),borderMode=cv2.BORDER_REFLECT)
            writer.write(frame)
        writer.release()
        frames,motion,fs,fps,details,stopped = extract_motion(path,(115,80,90,80),diagnostics=True)
        assert not stopped
        # Both intervals should retain the respiratory frequency despite camera motion.
        valid = np.isfinite(motion).all(axis=1)
        bounds = np.flatnonzero(np.diff(np.r_[False,valid,False]))
        print('Valid segments:', [(int(a),int(b)) for a,b in zip(bounds[::2],bounds[1::2])])
        for lo,hi in [(1,19),(21,39)]:
            subset = motion[(frames/fps>=lo)&(frames/fps<hi)]
            # detector requires 20 s, so verify dominant spectrum here separately.
            from scipy.signal import welch
            f,p = welch(subset[:,1],fs=fs,nperseg=len(subset))
            rr = 60*f[np.argmax(p[1:])+1]
            print(f'{lo}-{hi}s: {rr:.2f} RPM')
            assert abs(rr-24)<2.1
        assert any(d['tracking_state']=='motion_jump' for d in details)
        dx = details[-1]['roi_x']-details[0]['roi_x']
        print('Tracked ROI final horizontal shift:',round(dx,2),'px')
        assert abs(dx-10)<6

if __name__=='__main__':
    main()
