#!/usr/bin/env python3
"""重建全部 b72：简体中文编辑文案 + 去口水话总结（仅用本地 whisper/meta/截图）。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from b72_dualtrack_lib import extract_frames, copy_images, fmt_duration  # noqa: E402
from b72_emit_dualtrack import emit  # noqa: E402
from b71_editorial import (  # noqa: E402
    clean_line,
    summarize_video,
    summarize_image_note,
    to_simplified,
)
from b71_auto_emit import translate_caption, classify, dur_of  # noqa: E402

WORK = ROOT / "_work" / "b72"
MANIFEST = WORK / "manifest.json"


def shot_captions_for_video(chapters: list[dict], n_shots: int, dur: float):
    """把章节 claims 映射到已有/将抽的截图。"""
    # flatten claims with times from group
    timed = []
    for ch in chapters:
        group = ch.get("group") or []
        claims = ch.get("claims") or [ch["title"]]
        if group:
            for i, c in enumerate(claims):
                idx = min(i * max(1, len(group) // max(1, len(claims))), len(group) - 1)
                timed.append((group[idx][0], c))
        else:
            timed.append((0.0, ch["title"]))
    if not timed:
        timed = [(0.0, "关键画面")]
    # assign n_shots across timeline
    out = []
    for i in range(1, n_shots + 1):
        t = dur * (i - 0.5) / max(n_shots, 1)
        # nearest claim
        nearest = min(timed, key=lambda x: abs(x[0] - t))
        zh = clean_line(nearest[1])[:60] or f"要点画面 {i}"
        mm, ss = int(t // 60), int(t % 60)
        tlabel = f"{mm:02d}:{ss:02d}"
        out.append((i, tlabel, zh, translate_caption(zh)))
    return out


def attach_shots_video(editorial: dict, n_shots: int, dur: float) -> list[dict]:
    shots = shot_captions_for_video(editorial["chapters"], n_shots, dur)
    # distribute shots into chapters by time ranges
    chapters = []
    for ch in editorial["chapters"]:
        # parse time
        m = re.match(r"(\d+):(\d+)–(\d+):(\d+)", ch["time"])
        if m:
            t0 = int(m.group(1)) * 60 + int(m.group(2))
            t1 = int(m.group(3)) * 60 + int(m.group(4))
        else:
            t0, t1 = 0, int(dur)
        ch_shots = []
        for i, tlabel, zh, en in shots:
            mm, ss = map(int, tlabel.split(":"))
            tt = mm * 60 + ss
            if t0 <= tt <= t1 or (ch is editorial["chapters"][-1] and tt >= t0):
                ch_shots.append((i, tlabel, zh, en))
        if not ch_shots:
            # at least one
            i, tlabel, zh, en = shots[min(len(chapters), len(shots) - 1)]
            ch_shots = [(i, tlabel, zh, en)]
        chapters.append(
            {
                "id": ch["id"],
                "time": ch["time"],
                "title": to_simplified(ch["title"]),
                "blurb": to_simplified(ch["blurb"]),
                "body": to_simplified(ch["body"]),
                "shots": ch_shots,
            }
        )
    # ensure every shot appears once
    used = {s[0] for c in chapters for s in c["shots"]}
    for sh in shots:
        if sh[0] not in used:
            chapters[-1]["shots"].append(sh)
    return chapters


def attach_shots_image(editorial: dict, n: int) -> list[dict]:
    chapters = []
    for ch in editorial["chapters"]:
        shots = []
        for i in range(ch["page_start"], ch["page_end"] + 1):
            zh = clean_line(ch["blurb"] if i == ch["page_start"] else f"第{i}/{n}页：{ch['title']}")[:60]
            shots.append((i, f"{i}/{n}", zh, translate_caption(zh)))
        chapters.append(
            {
                "id": ch["id"],
                "time": ch["time"],
                "title": to_simplified(ch["title"]),
                "blurb": to_simplified(ch["blurb"]),
                "body": to_simplified(ch["body"]),
                "shots": shots,
            }
        )
    return chapters


def build_one(item: dict) -> None:
    key, slug, url = item["key"], item["slug"], item["url"]
    meta = json.loads((WORK / key / f"{slug}.meta.json").read_text(encoding="utf-8"))
    raw_title = meta.get("title") or ""
    if not raw_title.strip():
        raw_title = (meta.get("desc") or item.get("source") or "")[:60]
    title = clean_line(raw_title)
    primary, tags, bound, _ = classify(title, slug)
    uploader = meta.get("uploader") or "小红书作者"
    kind = meta.get("kind")

    if kind == "video":
        mp4 = WORK / key / f"{slug}.source.mp4"
        wj = WORK / key / f"{slug}.json"
        if not mp4.exists() or not wj.exists():
            raise FileNotFoundError(f"missing media/transcript {key}")
        data = json.loads(wj.read_text(encoding="utf-8"))
        segs = data.get("segments") or []
        dur = dur_of(mp4)
        editorial = summarize_video(title, segs, dur, meta.get("desc") or "")
        n = 8 if dur <= 600 else 10
        extract_frames(mp4, slug, n)
        chapters = attach_shots_video(editorial, n, dur)
        transcript = [
            (f"{int(t // 60):02d}:{int(t % 60):02d}", to_simplified(tx))
            for t, tx in editorial["merged"]
        ]
        if not transcript:
            transcript = [(c["time"].split("–")[0], c["blurb"]) for c in chapters]
        pit = "口播已转简体并过滤口头禅；专有名词以原视频为准。"
        spec = {
            "key": key,
            "slug": slug,
            "url": url,
            "title": editorial["title"],
            "duration_s": dur,
            "duration": fmt_duration(dur),
            "tags": tags,
            "svg_title": editorial["title"][:40],
            "summary": editorial["summary"],
            "takeaway": editorial["takeaway"],
            "bound": bound or "短视频观点整理；细节以原笔记为准。",
            "pitfall": pit,
            "steps": editorial["steps"],
            "chapters": chapters,
            "transcript": transcript,
            "primary": primary,
            "uploader": uploader,
            "date": "2026-12-12",
        }
        emit(spec)
        return

    if kind == "image":
        images = WORK / key / f"{slug}.images"
        n = copy_images(images, slug)
        editorial = summarize_image_note(title, meta.get("desc") or "", n)
        chapters = attach_shots_image(editorial, n)
        spec = {
            "key": key,
            "slug": slug,
            "url": url,
            "title": editorial["title"],
            "duration_s": 0,
            "duration": f"{n}页图文",
            "tags": tags,
            "svg_title": editorial["title"][:40],
            "summary": editorial["summary"],
            "takeaway": editorial["takeaway"],
            "bound": "图文轮播笔记；无时间轴口播，结论来自分页图文。",
            "pitfall": "以图内文字为准；话题标签已剥离并转简体。",
            "steps": editorial["steps"],
            "chapters": chapters,
            "transcript": [(f"{s[0]}/{n}", s[2]) for c in chapters for s in c["shots"]],
            "primary": primary,
            "uploader": uploader,
            "date": "2026-12-12",
        }
        emit(spec)
        return

    raise ValueError(f"unknown kind {kind}")


def main() -> None:
    only = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    items = json.loads(MANIFEST.read_text(encoding="utf-8"))
    ok = fail = 0
    for item in items:
        if only and item["slug"] not in only and item["key"] not in only:
            continue
        try:
            print(f"=== rebuild {item['key']} {item['slug']} ===", flush=True)
            build_one(item)
            ok += 1
        except Exception as e:
            fail += 1
            print(f"FAIL {item['key']}: {e}", flush=True)
    print(f"DONE ok={ok} fail={fail}")


if __name__ == "__main__":
    main()
