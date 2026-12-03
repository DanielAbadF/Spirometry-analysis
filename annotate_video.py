import argparse
import csv
from pathlib import Path

import cv2


ROOT = Path(__file__).resolve().parent


def annotate(video_path, output_path, speed):
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise OSError(f'Cannot open video: {video_path}')

    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 0:
        cap.release()
        raise ValueError('Invalid video frame rate')

    marks = []
    paused = True
    ok, frame = cap.read()
    name = 'Respiratory annotation'
    cv2.namedWindow(name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(name, 600, 850)

    try:
        while ok:
            index = int(cap.get(cv2.CAP_PROP_POS_FRAMES)) - 1
            time_s = index / fps
            display = frame.copy()
            label = f'{time_s:.2f} s | Marks: {len(marks)}'
            if paused:
                label += ' | Paused'
            cv2.putText(display, label, (20, 45),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9,
                        (255, 255, 255), 2)
            cv2.imshow(name, display)

            delay = 40 if paused else max(1, round(1000 / (fps * speed)))
            key = cv2.waitKey(delay) & 0xFF
            if cv2.getWindowProperty(name, cv2.WND_PROP_VISIBLE) < 1:
                break

            if key == ord('q'):
                break
            if key == ord(' '):
                paused = not paused
                continue
            if key == ord('b'):
                if index not in marks:
                    marks.append(index)
                continue
            if key == ord('u') and marks:
                marks.pop()
                continue
            if key == ord('a'):
                target = max(0, index - round(3 * fps))
                cap.set(cv2.CAP_PROP_POS_FRAMES, target)
                ok, frame = cap.read()
                paused = True
                continue
            if key == ord('n') or not paused:
                ok, frame = cap.read()
    finally:
        cap.release()
        cv2.destroyAllWindows()

    if not marks:
        print('No annotations saved.')
        return

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open('w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow(['frame', 'time_s'])
        writer.writerows((index, f'{index / fps:.6f}') for index in sorted(marks))
    print(f'Saved {len(marks)} annotations to {output_path}')


def main():
    parser = argparse.ArgumentParser(description='Manually annotate one respiratory phase per cycle, using video only.')
    parser.add_argument('video', type=Path, help='Path to an MP4 inside data/')
    parser.add_argument('--speed', type=float, default=0.5)
    args = parser.parse_args()
    if args.speed <= 0:
        parser.error('--speed must be positive')

    video = args.video.resolve()
    try:
        relative = video.relative_to(ROOT / 'data')
    except ValueError:
        parser.error('Video must be inside the project data/ directory')
    output = ROOT / 'annotations' / relative.with_suffix('.csv')
    if output.exists():
        parser.error(f'Annotation already exists: {output}. Rename it before repeating.')
    print('SPACE: play/pause | B: mark | U: undo | A: rewind 3 s | N: next frame | Q: save and quit')
    annotate(video, output, args.speed)


if __name__ == '__main__':
    main()
