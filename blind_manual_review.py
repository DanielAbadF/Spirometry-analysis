"""Independent visual annotation of synchronized respiratory recordings.

Run from repository root. No automatic events, RR estimates or audio are loaded.
Outputs are separate from the existing reference manifest and annotations.
"""
import argparse
import csv
import math
import re
import time
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parent
WIN = "Blind respiratory annotation"


def load_tasks():
    with (ROOT / "video_pairs.csv").open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    tasks = []
    for row in rows:
        try:
            a, b, offset = (float(row[k]) for k in
                            ("audio_start_s", "audio_end_s", "video_offset_s"))
        except (ValueError, KeyError, TypeError):
            continue
        if not all(map(math.isfinite, (a, b, offset))) or b-a < 30:
            continue
        # Deterministic central 60 s, or the whole shorter eligible interval.
        duration = min(60., b-a)
        start = (a+b-duration)/2
        tasks.append((row["file_path"], row["video_path"],
                      start+offset, start+duration+offset, offset))
    return tasks


def review(video, start, end, speed):
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        cap.release()
        raise OSError(f"Cannot open {video}")
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not math.isfinite(fps) or fps <= 0:
            raise ValueError("Invalid FPS")
        first = max(0, math.ceil(start*fps))
        last = min(int(cap.get(cv2.CAP_PROP_FRAME_COUNT))-1, math.floor(end*fps))
        if last <= first or (last-first)/fps < 30:
            raise ValueError("Insufficient video duration")

        def seek(idx):
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, frame = cap.read()
            if not ok:
                raise OSError(f"Cannot read frame {idx}")
            return frame

        idx = first
        frame = seek(idx)
        events = set()
        paused = True
        completed = False
        cv2.namedWindow(WIN, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(WIN, 900, 850)
        while True:
            tick = time.monotonic()
            if idx >= last:
                paused = completed = True
            h, w = frame.shape[:2]
            scale = min(1., 740/h, 1100/w)
            display = cv2.resize(frame, None, fx=scale, fy=scale) if scale < 1 else frame.copy()
            canvas = cv2.copyMakeBorder(display, 105, 0, 0, 0,
                                        cv2.BORDER_CONSTANT, value=(0, 0, 0))
            lines = [
                f"{(idx-first)/fps:.2f} / {(last-first)/fps:.2f} s | manual marks: {len(events)}",
                "END REACHED" if idx >= last else ("PAUSED" if paused else "PLAYING"),
                "SPACE play/pause | B mark | U remove nearest mark | A back 2s | N next frame",
                "R replay (keeps marks) | V save | S skip | Q quit",
            ]
            for j, line in enumerate(lines):
                cv2.putText(canvas, line, (8, 20+24*j), cv2.FONT_HERSHEY_SIMPLEX,
                            min(.55, canvas.shape[1]/1100), (255,255,255), 1, cv2.LINE_AA)
            cv2.imshow(WIN, canvas)
            delay = 40 if paused else max(1, round(1000*(1/(fps*speed)-(time.monotonic()-tick))))
            key = cv2.waitKey(delay) & 255
            if cv2.getWindowProperty(WIN, cv2.WND_PROP_VISIBLE) < 1 or key == ord("q"):
                return "quit", [], fps, first, last
            if key == ord("s"):
                return "skip", [], fps, first, last
            if key == ord("v"):
                ordered = sorted(events)
                if not completed:
                    print("Watch the complete interval before saving.")
                elif len(ordered) < 3 or (ordered[-1]-ordered[0])/fps < 30:
                    print("Need at least three marks spanning 30 seconds; skip if uncertain.")
                else:
                    return "saved", ordered, fps, first, last
                continue
            if key == ord(" "):
                paused = not paused
                continue
            if key == ord("b"):
                events.add(idx)
                paused = True
                continue
            if key == ord("u"):
                if events:
                    events.remove(min(events, key=lambda mark: abs(mark-idx)))
                paused = True
                continue
            if key in (ord("a"), ord("r")):
                idx = first if key == ord("r") else max(first, idx-round(2*fps))
                frame = seek(idx)
                paused = True
                continue
            if idx < last and (key == ord("n") or not paused):
                ok, frame = cap.read()
                if not ok:
                    raise OSError("Video ended unexpectedly")
                idx += 1
    finally:
        cap.release()
        cv2.destroyAllWindows()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observer", required=True, help="Observer identifier")
    parser.add_argument("--part", type=int, choices=(1,2,3))
    parser.add_argument("--only", help="Substring of WAV path")
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.observer):
        parser.error("Use letters, numbers, underscores or hyphens for observer.")
    if not math.isfinite(args.speed) or args.speed <= 0:
        parser.error("Speed must be positive.")
    tasks = load_tasks()
    dest = ROOT / "annotations" / "blind_manual" / args.observer
    for i, (wav, video, start, end, offset) in enumerate(tasks):
        if args.part and i%3+1 != args.part:
            continue
        if args.only and args.only not in wav:
            continue
        out = dest / Path(wav).with_suffix(".csv")
        print(f"[{i+1}/{len(tasks)}] {wav}: video {start:.2f}-{end:.2f} s")
        if args.list:
            continue
        if out.exists():
            print("Already saved; skipping.")
            continue
        try:
            status, frames, fps, first, last = review(ROOT/"data"/video, start, end, args.speed)
        except (OSError, ValueError, cv2.error) as exc:
            print(f"SKIP: {exc}")
            continue
        if status == "quit":
            break
        if status != "saved":
            print("Skipped; no reference saved.")
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp")
        with tmp.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["file_path","video_path","observer","frame","time_s",
                             "audio_time_s","interval_video_start_s","interval_video_end_s",
                             "video_offset_s"])
            for frame in frames:
                writer.writerow([wav, video, args.observer, frame, f"{frame/fps:.9f}",
                                 f"{frame/fps-offset:.9f}", f"{first/fps:.9f}",
                                 f"{last/fps:.9f}", f"{offset:.9f}"])
        tmp.replace(out)
        print(f"Saved {out.relative_to(ROOT)}")
    print("Finished. Existing automatic annotations and video_pairs.csv were not modified.")


if __name__ == "__main__":
    main()
