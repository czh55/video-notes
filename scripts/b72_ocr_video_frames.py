#!/usr/bin/env python3
"""对已转录视频按秒抽帧 OCR，补足口播很少、画面有字的笔记。"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from rapidocr_onnxruntime import RapidOCR

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "_work" / "b72"
OCR = RapidOCR()


def duration(mp4: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(mp4),
        ],
        text=True,
    ).strip()
    return float(out or 0)


def sample_times(dur: float) -> list[float]:
    if dur <= 0:
        return [0.0]
    # 短视频每秒一帧；更长视频约每 4 秒一帧，并保留开头和结尾。
    step = 1.0 if dur <= 40 else 4.0
    times = []
    t = 0.4
    while t < dur - 0.2:
        times.append(round(t, 2))
        t += step
    if not times or times[-1] < dur - 1:
        times.append(max(0.0, dur - 0.4))
    return times


def ocr_frame(mp4: Path, t: float, dest: Path) -> list[str]:
    subprocess.check_call(
        [
            "ffmpeg",
            "-y",
            "-ss",
            f"{t:.2f}",
            "-i",
            str(mp4),
            "-frames:v",
            "1",
            "-vf",
            "scale=720:-1",
            str(dest),
            "-hide_banner",
            "-loglevel",
            "error",
        ]
    )
    res, _ = OCR(str(dest))
    lines = []
    if res:
        for item in res:
            text = (item[1] or "").strip()
            if text and float(item[2] or 0) >= 0.5:
                lines.append(text)
    return lines


def main() -> None:
    mf = json.loads((WORK / "manifest.json").read_text(encoding="utf-8"))
    tmp = Path("/tmp/b72-frame-ocr")
    tmp.mkdir(exist_ok=True)
    done = 0
    for item in mf:
        key, slug = item["key"], item["slug"]
        meta_p = WORK / key / f"{slug}.meta.json"
        wj = WORK / key / f"{slug}.json"
        mp4 = WORK / key / f"{slug}.source.mp4"
        out = WORK / key / f"frames-{slug}.json"
        if not (meta_p.exists() and wj.exists() and mp4.exists()):
            continue
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        if meta.get("kind") != "video":
            continue
        if out.exists() and out.stat().st_size > 40:
            done += 1
            continue
        dur = duration(mp4)
        rows = []
        for i, t in enumerate(sample_times(dur), 1):
            dest = tmp / f"{slug}-{i:03d}.jpg"
            try:
                lines = ocr_frame(mp4, t, dest)
            except Exception as exc:
                lines = []
                print(f"OCR_FAIL {key} {t} {exc}", flush=True)
            rows.append({"time": t, "lines": lines})
            print(f"{key} {t:.1f}s lines={len(lines)}", flush=True)
        out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        done += 1
    print(f"frame_ocr_done {done}", flush=True)


if __name__ == "__main__":
    main()
