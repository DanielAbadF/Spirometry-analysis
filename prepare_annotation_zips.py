r"""Build two blind manual annotation packages from the project root.

Run: py "%USERPROFILE%\Downloads\prepare_annotation_zips.py"
Requires only Python standard library. Original videos are copied unchanged.
"""
import argparse
import csv
import io
import math
from pathlib import Path
from zipfile import ZipFile, ZIP_STORED

WAVS = [
    "daniel_day1/6_daniel_plank_exercise2.wav",
    "daniel_day1/9_daniel_full_recovery_legs.wav",
    "daniel_day1/10_daniel_normal _final.wav",
    "daniel_day2/11_daniel_reference2.wav",
    "daniel_day2/12_immediately_after_plank.wav",
    "daniel_day2/14_daniel_immediately_after_legs.wav",
    "daniel_day2/15_daniel_recovery_after_legs2.wav",
    "daniel_day3/11_daniel_after_running.wav",
    "teni_day1/1_teni_normal.wav",
    "teni_day1/3_teni_slow.wav",
    "teni_day1/4_teni_after_leg_exercise.wav",
    "teni_day1/6_teni_after_pushup.wav",
    "teni_day1/7_teni_recovery_after_push_up.wav",
    "teni_day2/4_teni_full_recovery_after_legs_day2.wav",
]
ASSIGNMENTS = {
    "andras": [1, 2, 3, 4, 5, 6, 7, 9],
    "teni": [5, 8, 9, 10, 11, 12, 13, 14],
}
SHARED = {5, 9}
FIELDS = ["file_path", "video_path", "audio_start_s", "audio_end_s",
          "video_offset_s"]


def csv_text(fields, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def interval(row):
    a, b, offset = (float(row[k]) for k in FIELDS[2:])
    if not all(map(math.isfinite, (a, b, offset))) or b-a < 30:
        raise ValueError(f"Invalid synchronized interval: {row['file_path']}")
    duration = min(60., b-a)
    start = (a+b-duration)/2
    return start+offset, start+duration+offset


def instructions(observer, records):
    lines = [
        f"MANUAL RESPIRATORY ANNOTATION - {observer.upper()}",
        "",
        "Please annotate all eight assigned recordings independently.",
        "Watch ONLY the specified interval of each original MP4.",
        "Mark maximum chest/abdominal expansion once per respiratory cycle.",
        "Do not count inspiration and expiration separately.",
        "Do not consult automatic estimates, audio or another observer's marks.",
        "If a cycle cannot be identified confidently or the interval is unclear,",
        "skip the interval and report its ID and reason. Do not guess.",
        "",
        "OPTION A - included Python annotation tool (Windows)",
        "Extract the entire ZIP into its own folder. Open CMD in that folder.",
        "Install the dependency: py -m pip install opencv-python",
        f"List tasks: py blind_manual_review.py --observer {observer} --list",
        f"Run all eight: py blind_manual_review.py --observer {observer} --speed 0.75",
        "If Python is invoked as python instead of py, substitute python.",
        "SPACE play/pause | B mark and pause | A back 2 s | N next frame",
        "U remove nearest mark | R replay (keeps marks) | V save | S skip | Q quit",
        "Watch the entire interval before saving. Existing saved CSVs are skipped",
        "on rerun. Return annotations/blind_manual/" + observer + "/ as a ZIP.",
        "",
        "OPTION B - Andrew's own manual annotation tool",
        "Use the ORIGINAL MP4 files and the exact intervals in intervals.csv.",
        "Record the original video name/path, FPS and original frame indices",
        "(zero-based, or clearly state if your tool uses one-based indexing).",
        "Use the label 'breath'; the start frame of each such segment must mark",
        "maximum expansion. The end frame is not used as a second breath.",
        "Do not trim or re-encode videos; keep the original frame numbering.",
        "Return the JSON files and any notes about skipped/uncertain intervals.",
        "",
        "ASSIGNED RECORDINGS (times are seconds from original video start)",
    ]
    for n, row, start, end in records:
        lines.append(f"{n:02d}. {row['video_path']} | {start:.6f} - {end:.6f} s")
    lines += ["", "Please report any skipped recording and the reason separately.",
              "Do not exchange annotations before both observers finish."]
    return "\n".join(lines)+"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    out = args.out.resolve() if args.out else root.parent / "manual_annotation_packages"
    manifest = root / "video_pairs.csv"
    review = root / "blind_manual_review.py"
    if not manifest.is_file() or not review.is_file():
        parser.error("Run from project root containing video_pairs.csv and blind_manual_review.py.")
    with manifest.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    lookup = {}
    for row in rows:
        key = row["file_path"].replace("\\", "/")
        if key in WAVS:
            if key in lookup:
                parser.error(f"Duplicate manifest row: {key}")
            lookup[key] = row
    records = {}
    errors = []
    for n, wav in enumerate(WAVS, 1):
        try:
            row = lookup[wav].copy()
            row["file_path"] = wav
            row["video_path"] = row["video_path"].replace("\\", "/")
            rel = Path(row["video_path"])
            if rel.is_absolute() or ".." in rel.parts or rel.suffix.lower() != ".mp4":
                raise ValueError(f"Unexpected video path: {rel}")
            video = root / "data" / rel
            if not video.is_file():
                raise FileNotFoundError(video)
            start, end = interval(row)
            records[n] = (n, row, start, end)
        except (KeyError, ValueError, FileNotFoundError) as exc:
            errors.append(f"{n:02d} {wav}: {exc}")
    if errors:
        parser.error("Missing or invalid inputs; no ZIP created:\n" + "\n".join(errors))
    out.mkdir(parents=True, exist_ok=True)
    for observer, ids in ASSIGNMENTS.items():
        subset = [records[n] for n in ids]
        target = out / f"manual_annotation_{observer}.zip"
        tmp = target.with_suffix(".tmp")
        try:
            with ZipFile(tmp, "w", compression=ZIP_STORED, allowZip64=True) as z:
                z.write(review, "blind_manual_review.py")
                z.writestr("video_pairs.csv", csv_text(FIELDS, [r[1] for r in subset]))
                z.writestr("README.txt", instructions(observer, subset))
                table = [
                    {"task_id": n, "video_path": row["video_path"],
                     "start_s": f"{start:.6f}", "end_s": f"{end:.6f}"}
                    for n, row, start, end in subset
                ]
                z.writestr("intervals.csv", csv_text(list(table[0]), table))
                for n, row, start, end in subset:
                    rel = "data/" + row["video_path"]
                    print(f"{observer}: {n:02d} {rel} [{start:.2f}-{end:.2f} s]")
                    z.write(root / rel, rel)
            tmp.replace(target)
        finally:
            if tmp.exists():
                tmp.unlink()
        print(f"Created {target} ({target.stat().st_size/1024**2:.1f} MiB)")
    print("Done. 8 videos per observer, 14 unique, 2 common. Original data unchanged.")


if __name__ == "__main__":
    main()
