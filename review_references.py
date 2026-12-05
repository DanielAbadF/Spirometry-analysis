"""Review existing video-only respiratory events without displaying WAV estimates.

Run from repository root: py review_references.py
SPACE pause/play, A rewind 5 s, N next frame, B add event,
D delete nearest event (within 0.8 s), R replay, V verify, S skip, Q quit.
Only V after playing the interval writes a manual annotation and updates the manifest.
"""
import argparse
from pathlib import Path
import math
import time

import cv2
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "video_pairs.csv"
WINDOW = "Video reference review"


def write_atomic(df, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    df.to_csv(tmp, index=False, float_format="%.9f")
    tmp.replace(path)


def review(row, speed):
    video = ROOT / "data" / row.video_path
    source = ROOT / "annotations/candidates" / Path(row.file_path).with_suffix(".csv")
    start = float(row.audio_start_s + row.video_offset_s)
    end = float(row.audio_end_s + row.video_offset_s)
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise OSError(f"Cannot open {video}")
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not math.isfinite(fps) or fps <= 0:
            raise ValueError("Invalid video fps")
        first = max(0, math.ceil(start * fps))
        last = min(int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) - 1,
                   math.floor(end * fps))
        if last <= first:
            raise ValueError("Invalid interval")
        events = pd.read_csv(source)
        frames = set(events.loc[events.time_s.between(start, end),
                                "frame"].astype(int))
        frames = {f for f in frames if first <= f <= last}

        def seek(idx):
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            return cap.read()

        idx = first
        ok, frame = seek(idx)
        if not ok:
            raise OSError("Cannot seek to interval")
        paused = False
        completed = False
        cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(WINDOW, 850, 850)
        print(f"Reviewing {video.name}: {start:.2f}--{end:.2f} s")
        print("Green flash = candidate event. Verify only if all cycles are correct.")
        while True:
            tick = time.monotonic()
            if idx >= last:
                completed = True
                paused = True
            display = frame.copy()
            h, w = display.shape[:2]
            scale = min(1., 900 / h, 1200 / w)
            if scale < 1:
                display = cv2.resize(display, None, fx=scale, fy=scale)
            near = any(abs(f-idx) <= max(1, round(0.13*fps)) for f in frames)
            color = (0, 220, 0) if near else (220, 220, 220)
            cv2.rectangle(display, (0, 0), (display.shape[1]-1,
                          display.shape[0]-1), color, 5 if near else 1)
            lines = [
                f"{idx/fps:.2f} / {end:.2f} s | {len(frames)} events",
                "EVENT" if near else ("PAUSED" if paused else "PLAYING"),
                "SPACE pause | A rewind | N next | B add | D delete",
                "R replay | V verify | S skip | Q quit",
            ]
            if completed:
                lines[1] += " | END REACHED: V to confirm or R to replay"
            # Separate overlay from video to avoid hiding the abdomen.
            canvas = cv2.copyMakeBorder(display, 105, 0, 0, 0,
                                        cv2.BORDER_CONSTANT, value=(0, 0, 0))
            font = min(0.65, max(0.32, canvas.shape[1] / 1050))
            for j, line in enumerate(lines):
                cv2.putText(canvas, line, (8, 20 + j*25),
                            cv2.FONT_HERSHEY_SIMPLEX, font, color if j == 1
                            else (255, 255, 255), 1, cv2.LINE_AA)
            cv2.imshow(WINDOW, canvas)
            delay = 40 if paused else max(
                1, round(1000*(1/(fps*speed)-(time.monotonic()-tick))))
            key = cv2.waitKey(delay) & 0xFF
            if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                return "quit", None
            if key == ord("q"):
                return "quit", None
            if key == ord("s"):
                return "skip", None
            if key == ord("v"):
                if not completed:
                    print("Play the entire interval before verifying.")
                else:
                    ordered = sorted(frames)
                    if len(ordered) < 3 or (ordered[-1]-ordered[0])/fps < 30:
                        print("Need at least 30 s between first and last events.")
                    else:
                        return "verified", pd.DataFrame({
                            "frame": ordered,
                            "time_s": np.array(ordered, dtype=float)/fps,
                        })
                continue
            if key == ord(" "):
                paused = not paused
                continue
            if key in (ord("a"), ord("r")):
                idx = first if key == ord("r") else max(first, idx-round(5*fps))
                ok, frame = seek(idx)
                if not ok:
                    raise OSError("Cannot rewind")
                paused = key == ord("a")
                continue
            if key == ord("b"):
                frames.add(idx)
                paused = True
                continue
            if key == ord("d"):
                if frames:
                    nearest = min(frames, key=lambda f: abs(f-idx))
                    if abs(nearest-idx) <= 0.8*fps:
                        frames.remove(nearest)
                    else:
                        print("No candidate event within 0.8 s.")
                paused = True
                continue
            if idx >= last:
                completed = True
                paused = True
                continue
            if key == ord("n") or not paused:
                ok, nxt = cap.read()
                if not ok:
                    raise OSError("Video ended before selected interval")
                frame = nxt
                idx += 1
    finally:
        cap.release()
        cv2.destroyAllWindows()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--speed", type=float, default=1.5)
    parser.add_argument("--only", help="Substring of WAV path")
    parser.add_argument("--priority", action="store_true",
                        help="Review automatic-consensus cases only")
    args = parser.parse_args()
    if not math.isfinite(args.speed) or args.speed <= 0:
        parser.error("--speed must be positive")
    pairs = pd.read_csv(MANIFEST)
    if pairs.file_path.duplicated().any() or pairs.video_path.duplicated().any():
        raise ValueError("Duplicate pairing paths")
    diagnostic = ROOT / "results/synchronization/sync_candidates.csv"
    sync = pd.read_csv(diagnostic)
    # The synchronization output explicitly distinguishes automatic candidates.
    if "file_path" not in sync or "status" not in sync:
        raise ValueError("Unexpected synchronization CSV columns")
    priority = set(zip(sync.loc[sync.status == "candidate_review", "file_path"],
                       sync.loc[sync.status == "candidate_review", "video_path"]))
    eligible = pairs[["audio_start_s", "audio_end_s",
                      "video_offset_s"]].notna().all(axis=1)
    pending = pairs[eligible & (pairs.verified != 1)].copy()
    if args.only:
        pending = pending[pending.file_path.str.contains(args.only, regex=False)]
    pending["priority"] = [(a, b) in priority for a, b in
                           zip(pending.file_path, pending.video_path)]
    if args.priority:
        pending = pending[pending.priority]
    pending = pending.sort_values("priority", ascending=False, kind="stable")
    print(f"{len(pending)} intervals pending. No audio estimates are shown.")
    print("V confirms visual events ONLY; it does not independently verify synchronization.")
    backup = MANIFEST.with_name("video_pairs_before_manual_review.csv")
    if not backup.exists():
        backup.write_bytes(MANIFEST.read_bytes())
    for i, row in pending.iterrows():
        dest = ROOT / "annotations" / Path(row.video_path).with_suffix(".csv")
        if dest.exists():
            print(f"SKIP existing manual file: {dest}; inspect it before replacing.")
            continue
        try:
            status, events = review(row, args.speed)
        except (OSError, ValueError, cv2.error) as exc:
            print(f"SKIP {row.file_path}: {exc}")
            continue
        if status == "quit":
            break
        if status == "verified":
            write_atomic(events, dest)
            pairs.loc[i, "verified"] = 1
            write_atomic(pairs, MANIFEST)
            print(f"Saved {dest}")
        else:
            print("Skipped; no changes made.")
    print(f"Visually verified: {(pairs.verified == 1).sum()}/{eligible.sum()} eligible intervals.")


if __name__ == "__main__":
    main()
