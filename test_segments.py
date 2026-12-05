"""Regression tests for independent segments and saved manual restarts."""
from unittest.mock import patch
import numpy as np
import annotate_batch as batch


def main():
    fs, fps = 10, 30
    t = np.arange(700)/fs
    motion = np.repeat(np.sin(2*np.pi*0.4*t)[:, None], 10, axis=1)
    motion[300:330] = np.nan
    segments, info = batch.analyze_runs([(np.arange(700)*3, motion, fs, fps)])
    assert len(segments) == 2
    assert abs(info['rr_video_candidate']-24) < 0.1
    assert info['status'] == 'review'
    print('Two separate segments: %.2f RPM' % info['rr_video_candidate'])

    def extract(video, roi, max_seconds, start_seconds, **kwargs):
        n = 300 if start_seconds == 0 else int((max_seconds-start_seconds)*10)-1
        frames = np.arange(n)*3 + round(start_seconds*fps)+3
        return frames, np.ones((n,10)), fs, fps, [], start_seconds == 0

    saved = []
    with patch.object(batch, 'video_duration', return_value=100), \
         patch.object(batch, 'select_roi', return_value=(20,20,40,40)), \
         patch.object(batch, 'extract_motion', side_effect=extract):
        with patch('builtins.input', return_value='35'):
            runs, _, stopped, _ = batch.recover_motion('fake', 0, None, (0,0,40,40), [], True, saved.extend, None)
        assert stopped and len(runs) == 2
        assert saved == [{'start_s':35.0, 'roi':[20,20,40,40]}]
        with patch('builtins.input', side_effect=AssertionError('unexpected prompt')):
            replay = batch.recover_motion('fake', 0, None, (0,0,40,40), saved, False, lambda _: None, None)
        assert len(replay[0]) == 2
    print('ROI restart and replay: OK')


if __name__ == '__main__':
    main()
