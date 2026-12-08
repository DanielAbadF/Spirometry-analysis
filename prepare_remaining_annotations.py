r"""Prepare manual annotations for the 16 recordings omitted from the first round.

Run from the existing Spirometry-analysis repo root:
    py "%USERPROFILE%\Downloads\prepare_remaining_annotations.py" --list
    py "%USERPROFILE%\Downloads\prepare_remaining_annotations.py"

No existing manifest, videos, original ZIPs, or automatic results are modified.
The script creates standalone additional packages, each below 1.8 GB if the
individual source videos fit. The private audit includes the original diagnostic
sync tiers, not verified offsets. Annotation packages contain no predictions.
"""
import argparse
import csv
import io
import math
from pathlib import Path
from zipfile import ZipFile, ZIP_STORED
import cv2

MAX_BYTES = 1_800_000_000
# Snapshot of the uploaded final manifest, sync_review.csv and review plan.
AUDIT_SNAPSHOT = 'task_id,observer,file_path,video_path,sync_tier,candidate_offset_s,audio_duration_s,pairing_provisional,prior_review_status\r\n1,andras,daniel_day1/1_daniel_reference.wav,daniel_day1/3_daniel_slow.mp4,unresolved,,60.830000,1,manual_sync_required\r\n2,andras,daniel_day1/2_daniel_fast.wav,daniel_day1/2_daniel_fast.mp4,automatic_consensus,0.256896,90.960000,0,manual_review_longer_interval\r\n3,andras,daniel_day1/3_daniel_slow.wav,daniel_day1/1_daniel_reference.mp4,unresolved,,90.950000,1,manual_sync_required\r\n4,andras,daniel_day1/5_daniel_recovery.wav,daniel_day1/5_daniel_recovery.mp4,unresolved,,92.570000,0,manual_sync_required\r\n5,andras,daniel_day1/8_daniel_recovery_legs.wav,daniel_day1/8_daniel_recovery_legs.mp4,automatic_consensus,0.685396,72.760000,0,insufficient_candidate_span\r\n6,teni,daniel_day2/13_daniel_recovery_after_plank.wav,daniel_day2/13_daniel_revovery_after_plank.mp4,unresolved,,63.330000,0,manual_sync_required\r\n7,teni,daniel_day3/12_daniel_recovery_after_running.wav,daniel_day3/12_daniel_recovery_after_running.mp4,automatic_consensus,0.867000,60.790000,0,manual_review_longer_interval\r\n8,teni,teni_day1/2_teni_fast.wav,teni_day1/2_teni_fast.mp4,automatic_consensus,0.607500,91.570000,0,insufficient_candidate_span\r\n9,andras,teni_day1/5_teni_recovery_after_leg_exercise.wav,teni_day1/5_teni_recovery_after_leg_exercise.mp4,unresolved,,90.900000,0,manual_sync_required\r\n10,teni,teni_day1/8_teni_after_running.wav,teni_day1/8_teni_after_running.mp4,unresolved,,181.170000,0,manual_sync_required\r\n11,andras,teni_day1/9_teni_recovery_after_running.wav,teni_day1/9_teni_recovery_after_running.mp4,partial_consensus,1.006208,90.950000,0,insufficient_candidate_span\r\n12,teni,teni_day1/10_teni_normal_final.wav,teni_day1/10_teni_normal_final.mp4,unresolved,,94.710000,0,manual_sync_required\r\n13,teni,teni_day2/1_teni_reference_day2.wav,teni_day2/1_teni_reference_day2.mp4,unresolved,,91.170000,0,manual_sync_required\r\n14,teni,teni_day2/2_teni_full_recovery_plank_day2.wav,teni_day2/2_teni_full_recovery_plank_day2.mp4,partial_consensus,0.332500,189.990000,0,manual_review_longer_interval\r\n15,andras,teni_day2/3_teni_after_recovery_plank_day2.wav,teni_day2/3_teni_after_recovery_plank_day2.mp4,unresolved,,90.830000,0,manual_sync_required\r\n16,teni,teni_day2/5_teni_after_recovery_legs_day2.wav,teni_day2/5_teni_after_recovery_legs_day2.mp4,unresolved,,91.260000,0,manual_sync_required\r\n'

REVIEWER = '"""Blind manual annotation of original video intervals; no automatic predictions."""\nimport argparse\nimport csv\nimport math\nimport re\nimport time\nfrom pathlib import Path\nimport cv2\n\nROOT = Path(__file__).resolve().parent\nWIN = "Blind respiratory annotation"\n\ndef review(video, start, end, speed):\n    cap = cv2.VideoCapture(str(video))\n    if not cap.isOpened():\n        cap.release()\n        raise OSError(f"Cannot open {video}")\n    try:\n        fps = cap.get(cv2.CAP_PROP_FPS)\n        if not math.isfinite(fps) or fps <= 0:\n            raise ValueError("Invalid FPS")\n        first = max(0, math.ceil(start*fps - 1e-6))\n        last = min(int(cap.get(cv2.CAP_PROP_FRAME_COUNT))-1, math.floor(end*fps + 1e-6))\n        if last <= first or (last-first)/fps < 30:\n            raise ValueError("Insufficient video duration")\n\n        def seek(idx):\n            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)\n            ok, frame = cap.read()\n            if not ok:\n                raise OSError(f"Cannot read frame {idx}")\n            return frame\n\n        idx = first\n        frame = seek(idx)\n        events = set()\n        paused = True\n        completed = False\n        cv2.namedWindow(WIN, cv2.WINDOW_NORMAL)\n        cv2.resizeWindow(WIN, 900, 850)\n        while True:\n            tick = time.monotonic()\n            if idx >= last:\n                paused = completed = True\n            h, w = frame.shape[:2]\n            scale = min(1., 740/h, 1100/w)\n            display = cv2.resize(frame, None, fx=scale, fy=scale) if scale < 1 else frame.copy()\n            canvas = cv2.copyMakeBorder(display, 105, 0, 0, 0,\n                                        cv2.BORDER_CONSTANT, value=(0, 0, 0))\n            lines = [\n                f"{(idx-first)/fps:.2f} / {(last-first)/fps:.2f} s | manual marks: {len(events)}",\n                "END REACHED" if idx >= last else ("PAUSED" if paused else "PLAYING"),\n                "SPACE play/pause | B mark | U remove nearest mark | A back 2s | N next frame",\n                "R replay (keeps marks) | V save | S skip | Q quit",\n            ]\n            for j, line in enumerate(lines):\n                cv2.putText(canvas, line, (8, 20+24*j), cv2.FONT_HERSHEY_SIMPLEX,\n                            min(.55, canvas.shape[1]/1100), (255,255,255), 1, cv2.LINE_AA)\n            cv2.imshow(WIN, canvas)\n            delay = 40 if paused else max(1, round(1000*(1/(fps*speed)-(time.monotonic()-tick))))\n            key = cv2.waitKey(delay) & 255\n            if cv2.getWindowProperty(WIN, cv2.WND_PROP_VISIBLE) < 1 or key == ord("q"):\n                return "quit", [], fps, first, last\n            if key == ord("s"):\n                return "skip", [], fps, first, last\n            if key == ord("v"):\n                ordered = sorted(events)\n                if not completed:\n                    print("Watch the complete interval before saving.")\n                elif len(ordered) < 3 or (ordered[-1]-ordered[0])/fps < 30:\n                    print("Need at least three marks spanning 30 seconds; skip if uncertain.")\n                else:\n                    return "saved", ordered, fps, first, last\n                continue\n            if key == ord(" "):\n                paused = not paused\n                continue\n            if key == ord("b"):\n                events.add(idx)\n                paused = True\n                continue\n            if key == ord("u"):\n                if events:\n                    events.remove(min(events, key=lambda mark: abs(mark-idx)))\n                paused = True\n                continue\n            if key in (ord("a"), ord("r")):\n                idx = first if key == ord("r") else max(first, idx-round(2*fps))\n                frame = seek(idx)\n                paused = True\n                continue\n            if idx < last and (key == ord("n") or not paused):\n                ok, frame = cap.read()\n                if not ok:\n                    raise OSError("Video ended unexpectedly")\n                idx += 1\n    finally:\n        cap.release()\n        cv2.destroyAllWindows()\n\n\n\ndef main():\n    p = argparse.ArgumentParser(description=__doc__)\n    p.add_argument("--observer", required=True)\n    p.add_argument("--speed", type=float, default=0.75)\n    p.add_argument("--list", action="store_true")\n    p.add_argument("--only", help="Substring of original video filename")\n    a = p.parse_args()\n    if not re.fullmatch(r"[A-Za-z0-9_-]+", a.observer) or not math.isfinite(a.speed) or a.speed <= 0:\n        p.error("Invalid observer or speed")\n    with (ROOT / "intervals.csv").open(newline="", encoding="utf-8-sig") as f:\n        tasks = list(csv.DictReader(f))\n    dest = ROOT / "annotations" / "blind_manual" / a.observer\n    for row in tasks:\n        wav, video = row["file_path"], row["video_path"]\n        if a.only and a.only not in video:\n            continue\n        start, end = float(row["start_s"]), float(row["end_s"])\n        print(f"{row[\'task_id\']} {video}: {start:.3f}-{end:.3f} s", flush=True)\n        if a.list:\n            continue\n        # Preserve the original pairing identifier, but do not assume alignment.\n        out = dest / Path(wav).with_suffix(".csv")\n        if out.exists():\n            print("Already saved; skipping.")\n            continue\n        reason = "unclear respiratory movements"\n        try:\n            status, frames, fps, first, last = review(ROOT / "data" / video, start, end, a.speed)\n        except (OSError, ValueError, cv2.error) as exc:\n            status, reason = "skip", str(exc)\n        if status == "quit":\n            break\n        if status != "saved":\n            dest.mkdir(parents=True, exist_ok=True)\n            log = dest / "skipped.csv"\n            fresh = not log.exists()\n            with log.open("a", newline="", encoding="utf-8") as f:\n                writer = csv.writer(f)\n                if fresh:\n                    writer.writerow(["file_path", "video_path", "reason"])\n                writer.writerow([wav, video, reason])\n            print("Skipped; no reference saved.")\n            continue\n        out.parent.mkdir(parents=True, exist_ok=True)\n        tmp = out.with_suffix(".tmp")\n        with tmp.open("w", newline="", encoding="utf-8") as f:\n            writer = csv.writer(f)\n            writer.writerow(["file_path", "video_path", "observer", "frame", "time_s", "audio_time_s", "interval_video_start_s", "interval_video_end_s", "video_offset_s"])\n            for frame in frames:\n                writer.writerow([wav, video, a.observer, frame, f"{frame/fps:.9f}", "", f"{first/fps:.9f}", f"{last/fps:.9f}", ""])\n        tmp.replace(out)\n        print(f"Saved {out.relative_to(ROOT)}")\n    print("Finished. Video timestamps only; no audio alignment has been assumed.")\n\nif __name__ == "__main__":\n    main()\n'


def csv_text(fields, records):
    f = io.StringIO(newline="")
    w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
    w.writeheader()
    w.writerows(records)
    return f.getvalue()


def get_interval(row, video):
    cap = cv2.VideoCapture(str(video))
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if not cap.isOpened() or not math.isfinite(fps) or fps <= 0 or n < 2:
            raise ValueError(f"Cannot determine video timing: {video}")
    finally:
        cap.release()
    last_time = (n-1)/fps
    # For 6 candidate offsets, select the central interval of the putative
    # overlap. For unresolved offsets, select centrally in VIDEO TIME ONLY.
    # These choices are independent of estimated respiratory rates and events.
    off = row["candidate_offset_s"]
    lo, hi = 0.0, last_time
    if off:
        offset = float(off)
        lo = max(lo, offset)
        hi = min(hi, float(row["audio_duration_s"]) + offset)
    if hi-lo < 30:
        raise ValueError(f"Less than 30 s available: {video}")
    duration = min(60.0, hi-lo)
    start = (lo+hi-duration)/2
    first = max(0, math.ceil(start*fps - 1e-6))
    last = min(n-1, math.floor((start+duration)*fps + 1e-6))
    if (last-first)/fps < 30:
        raise ValueError(f"Less than 30 s after frame rounding: {video}")
    return {**row, "start_s": f"{first/fps:.9f}", "end_s": f"{last/fps:.9f}",
            "start_frame": first, "end_frame": last, "fps": f"{fps:.12g}",
            "video_duration_s": f"{last_time:.9f}"}


def instructions(observer, records):
    s = [f"ADDITIONAL BLIND RESPIRATORY ANNOTATION - {observer.upper()}", "",
         "These are NEW recordings, not a replacement for the first annotation round.",
         "Annotate only the intervals in intervals.csv, using ORIGINAL video frames.",
         "Mark maximum chest/abdominal expansion once per complete breath.",
         "Do not look at automatic results or use audio. If uncertain, skip and report why.",
         "Do not trim, re-encode or change the FPS of the original videos.", "",
         "OPTION A - included Python tool (Windows)",
         "Extract the ZIP into its own folder and open CMD there.",
         "Install: py -m pip install opencv-python",
         f"Run: py manual_review_extra.py --observer {observer} --speed 0.75",
         "If your Python command is python, use it instead of py.",
         "SPACE play/pause | B mark and pause | A back 2 s | N next frame",
         "U remove nearest mark | R replay (keeps marks) | V save | S skip | Q quit",
         "Watch entire interval before saving. Return annotations/blind_manual/ as ZIP.",
         "If multiple ZIPs are assigned, keep each extracted package separate.", "",
         "OPTION B - other manual annotation tool",
         "Use exact start/end frames in intervals.csv (zero-based, inclusive).",
         "Save original video path/name, FPS, and original frame indices in JSON.",
         "Label each respiratory event 'breath'; use only the start frame as event time.",
         "Tell us if your tool uses one-based frame indexing. Return JSON and skip notes.", "",
         "Assigned videos (seconds from original video start):"]
    for r in records:
        s.append(f"{r['task_id']}. {r['video_path']} | {r['start_s']} - {r['end_s']}")
    return "\n".join(s) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path.cwd())
    p.add_argument("--out", type=Path)
    p.add_argument("--list", action="store_true")
    a = p.parse_args()
    root = a.root.resolve()
    out = a.out.resolve() if a.out else root.parent / "remaining_annotation_packages"
    with (root / "video_pairs.csv").open(newline="", encoding="utf-8-sig") as f:
        manifest = list(csv.DictReader(f))
    lookup = {r["file_path"].replace("\\", "/"): r for r in manifest}
    tasks = list(csv.DictReader(io.StringIO(AUDIT_SNAPSHOT)))
    if len(lookup) != len(manifest) or len(manifest) != 30 or len(tasks) != 16:
        p.error("Unexpected manifest size or duplicate rows; inspect before continuing.")
    records, errors = [], []
    for row in tasks:
        try:
            original = lookup[row["file_path"]]
            if original["video_path"].replace("\\", "/") != row["video_path"]:
                raise ValueError("Video pairing differs from audited snapshot")
            rel = Path(row["video_path"])
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError("Unsafe video path")
            video = root / "data" / rel
            if not video.is_file():
                raise FileNotFoundError(video)
            size = video.stat().st_size
            if size > MAX_BYTES - 1_000_000:
                raise ValueError("Individual video too large; transfer it separately")
            r = get_interval(row, video)
            r["bytes"] = size
            records.append(r)
            print(f"{row['task_id']:>2} {row['observer']:6} {row['video_path']} "
                  f"{float(r['start_s']):.2f}-{float(r['end_s']):.2f}s | {row['sync_tier']} | {row['prior_review_status']}")
        except (KeyError, ValueError, OSError, cv2.error) as exc:
            errors.append(f"{row['file_path']}: {exc}")
    if errors:
        p.error("No packages created. Resolve these inputs first:\n" + "\n".join(errors))
    print("16 new videos: 8 per observer. 4 automatic consensus, 2 partial, 10 unresolved.")
    if a.list:
        print("List only. No files written.")
        return
    out.mkdir(parents=True, exist_ok=True)
    # Private audit for the analyst; never place it in blind annotation packages.
    (out / "remaining_annotation_audit.csv").write_text(csv_text(list(records[0]), records), encoding="utf-8")
    fields = ["task_id", "file_path", "video_path", "start_s", "end_s", "start_frame", "end_frame", "fps"]
    for observer in ("andras", "teni"):
        subset = [r for r in records if r["observer"] == observer]
        batches, current, total = [], [], 0
        for r in subset:
            if current and total + r["bytes"] > MAX_BYTES - 1_000_000:
                batches.append(current)
                current, total = [], 0
            current.append(r)
            total += r["bytes"]
        if current:
            batches.append(current)
        for i, batch in enumerate(batches, 1):
            target = out / f"extra_{observer}_{i:02d}.zip"
            if target.exists():
                raise FileExistsError(f"Refusing to overwrite {target}; use --out for a new folder")
            tmp = target.with_suffix(".tmp")
            try:
                with ZipFile(tmp, "w", compression=ZIP_STORED, allowZip64=True) as z:
                    z.writestr("manual_review_extra.py", REVIEWER)
                    z.writestr("intervals.csv", csv_text(fields, batch))
                    z.writestr("README.txt", instructions(observer, batch))
                    for r in batch:
                        rel = "data/" + r["video_path"]
                        z.write(root / rel, rel)
                if tmp.stat().st_size >= MAX_BYTES:
                    raise ValueError(f"Package exceeds size limit: {tmp}")
                tmp.replace(target)
                print(f"Created {target.name}: {len(batch)} videos, {target.stat().st_size / 1e6:.1f} MB")
            finally:
                if tmp.exists():
                    tmp.unlink()
    print(f"Output: {out}")
    print("Share only extra_*.zip. Keep remaining_annotation_audit.csv private until annotations are finished.")
    print("Original data and first-round annotations unchanged.")


if __name__ == "__main__":
    main()
