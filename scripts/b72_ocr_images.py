#!/usr/bin/env python3
"""逐页 OCR 已下载的 b72 图文原图，写入 shots-{slug}.json。"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from rapidocr_onnxruntime import RapidOCR

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "_work" / "b72"
OCR = RapidOCR()


def boost(src: Path, dst: Path) -> None:
    subprocess.check_call(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(src),
            "-vf",
            "eq=contrast=2.4:brightness=-0.08,unsharp=5:5:0.8",
            str(dst),
            "-hide_banner",
            "-loglevel",
            "error",
        ]
    )


def read_page(path: Path) -> list[str]:
    res, _ = OCR(str(path))
    lines = []
    if res:
        for item in res:
            text = (item[1] or "").strip()
            score = float(item[2] or 0)
            if text and score >= 0.5:
                lines.append(text)
    if len(lines) <= 3:
        tmp = Path("/tmp") / f"ocr-boost-{path.stem}.jpg"
        try:
            boost(path, tmp)
            res2, _ = OCR(str(tmp))
            lines2 = []
            if res2:
                for item in res2:
                    text = (item[1] or "").strip()
                    score = float(item[2] or 0)
                    if text and score >= 0.5:
                        lines2.append(text)
            if len(lines2) > len(lines):
                lines = lines2
        except Exception:
            pass
    return lines


def main() -> None:
    mf = json.loads((WORK / "manifest.json").read_text(encoding="utf-8"))
    done = 0
    for item in mf:
        key, slug = item["key"], item["slug"]
        meta_path = WORK / key / f"{slug}.meta.json"
        if not meta_path.exists():
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("kind") != "image":
            continue
        out = WORK / key / f"shots-{slug}.json"
        img_dir = WORK / key / f"{slug}.images"
        pages = sorted(img_dir.glob("*.jpg"))
        if out.exists() and out.stat().st_size > 40:
            try:
                prev = json.loads(out.read_text(encoding="utf-8"))
                if isinstance(prev, list) and len(prev) == len(pages):
                    done += 1
                    continue
            except Exception:
                pass
        n = len(pages)
        shots = []
        for i, img in enumerate(pages, 1):
            lines = read_page(img)
            visible = " ".join(lines).strip()
            if not visible:
                visible = "无法确认"
            depiction = (
                f"第{i}/{n}页原图，图上可读文字约{len(lines)}行。"
                if lines
                else f"第{i}/{n}页原图，正文无法确认。"
            )
            claim = lines[0] if lines else "无法确认"
            shots.append(
                {
                    "file": img.name,
                    "page": f"{i}/{n}",
                    "visible_text": visible,
                    "depiction": depiction,
                    "claim": claim,
                    "ocr_lines": lines,
                }
            )
            print(f"{key} {slug} {i}/{n} lines={len(lines)}", flush=True)
        out.write_text(json.dumps(shots, ensure_ascii=False, indent=2), encoding="utf-8")
        done += 1
    print(f"ocr_done_notes {done}", flush=True)


if __name__ == "__main__":
    main()
