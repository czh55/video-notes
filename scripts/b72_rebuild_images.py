#!/usr/bin/env python3
"""按页重建 b72 图文：OCR 证据 + 笔记正文，一页一节，文末汇总。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from b71_editorial import clean_line, clip_summary, to_simplified  # noqa: E402
from b71_auto_emit import classify  # noqa: E402
from b72_dualtrack_lib import copy_images  # noqa: E402
from b72_emit_dualtrack import emit  # noqa: E402

WORK = ROOT / "_work" / "b72"
TRANS_PATH = WORK / "image-caption-en.json"


def cjk_count(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text or ""))


def useful_lines(lines: list[str]) -> list[str]:
    out = []
    for raw in lines:
        t = clean_line(raw)
        if not t:
            continue
        if re.fullmatch(r"(R\s*)?redno?t?e?", t, re.I):
            continue
        if t in {"66", "000", "CG", "CC"}:
            continue
        out.append(t)
    return out


def desc_paragraphs(desc: str) -> list[str]:
    text = to_simplified(desc or "")
    text = re.sub(r"#[^\s#]+\[话题\]#", "", text)
    text = re.sub(r"#[^\s#]+", "", text)
    parts = [clean_line(p) for p in re.split(r"\n+", text)]
    return [p for p in parts if cjk_count(p) >= 8 or len(p) >= 16]


def page_title(lines: list[str], page: int, n: int) -> str:
    for line in lines:
        if cjk_count(line) >= 4:
            return line[:28]
    return f"第{page}/{n}页"


def page_body(page: int, n: int, lines: list[str], desc_bits: list[str]) -> str:
    if cjk_count("".join(lines)) >= 18:
        joined = "。".join(lines)
        joined = re.sub(r"。+", "。", joined)
        return to_simplified(
            f"第{page}/{n}页能读到的文字是：{joined}。"
            "以上句子按图上可读文字整理，读不清的字没有补写。"
        )
    shown = "、".join(lines) if lines else "无法确认"
    extra = ""
    if desc_bits:
        extra = "这一页图上没有读出完整正文。笔记文字说明里写了：" + "；".join(desc_bits[:4]) + "。"
    return to_simplified(
        f"第{page}/{n}页图上可确认的文字只有：{shown}。{extra}"
        "没有把标题或常识补成图上没有的句子。"
    )


def load_en() -> dict[str, str]:
    if TRANS_PATH.exists():
        return json.loads(TRANS_PATH.read_text(encoding="utf-8"))
    return {}


OCR_FIX = {
    "说活的顺序": "说话的顺序",
    "云雾慢熟": "云雾慢熟",
}


def caption_for(page: int, n: int, lines: list[str]) -> str:
    fixed_lines = [OCR_FIX.get(line, line) for line in lines]
    core = ""
    for line in fixed_lines:
        if 4 <= cjk_count(line) <= 24:
            core = line
            break
    if not core:
        for line in fixed_lines:
            if cjk_count(line) >= 4:
                core = line
                break
    if not core or max((cjk_count(x) for x in fixed_lines), default=0) < 8:
        core = "图上文字无法确认"
    core = core[:42]
    return f"第{page}/{n}页：{core}"


def build(item: dict, en_map: dict[str, str]) -> None:
    key, slug, url = item["key"], item["slug"], item["url"]
    meta = json.loads((WORK / key / f"{slug}.meta.json").read_text(encoding="utf-8"))
    shots_path = WORK / key / f"shots-{slug}.json"
    shots = json.loads(shots_path.read_text(encoding="utf-8"))
    n = copy_images(WORK / key / f"{slug}.images", slug)
    raw_title = meta.get("title") or ""
    desc_bits = desc_paragraphs(meta.get("desc") or "")
    if not raw_title.strip():
        raw_title = desc_bits[0] if desc_bits else (item.get("source") or slug)
    title = clean_line(raw_title)[:40]
    primary, tags, bound, _ = classify(title, slug)

    chapters = []
    transcript = []
    part = {}
    for shot in shots:
        page_s = shot["page"]
        page = int(page_s.split("/")[0])
        lines = useful_lines(shot.get("ocr_lines") or [])
        ttl = page_title(lines, page, n)
        body = page_body(page, n, lines, desc_bits if page == 1 else [])
        zh = caption_for(page, n, lines)
        en = en_map.get(zh) or ""
        if not en:
            raise RuntimeError(f"missing English caption: {zh}")
        part[zh] = en
        chapters.append(
            {
                "id": f"ch{page}",
                "time": f"{page}/{n}–{page}/{n}",
                "title": ttl,
                "blurb": body[:90],
                "body": body,
                "shots": [(page, page_s, zh, en)],
            }
        )
        transcript.append((page_s, "；".join(lines) if lines else "无法确认"))

    # closing section, no extra image
    takeaway_src = desc_bits[0] if desc_bits else (useful_lines(shots[0].get("ocr_lines") or []) or [title])[0]
    close = to_simplified(
        f"这篇图文围绕「{title}」。"
        + (f"笔记正文的核心是：{takeaway_src}。" if desc_bits else "结论以各页能读到的文字为准。")
        + "图上读不清的内容没有补写，细节以原笔记为准。"
    )
    chapters.append(
        {
            "id": "ch-end",
            "time": f"{n}/{n}–{n}/{n}",
            "title": "把各页收成结论",
            "blurb": close[:90],
            "body": close,
            "shots": [],
        }
    )

    lead_bits = desc_bits[:2] if desc_bits else [
        "；".join(useful_lines(s.get("ocr_lines") or [])[:3]) for s in shots[:2]
    ]
    summary = clip_summary("；".join(x for x in lead_bits if x) or title)
    steps = []
    for bit in desc_bits[:5] or [title]:
        steps.append(clean_line(bit)[:48])
    spec = {
        "key": key,
        "slug": slug,
        "url": url,
        "title": title,
        "duration_s": 0,
        "duration": f"{n}页图文",
        "tags": tags,
        "svg_title": title[:40],
        "summary": summary,
        "takeaway": clean_line(takeaway_src)[:80],
        "bound": "图文轮播笔记。图上文字以逐页识别为准，读不清处标为无法确认。",
        "pitfall": "不要把封面标题当成图内已经写全的步骤；笔记正文与图上文字分开看。",
        "steps": steps or [title],
        "chapters": chapters,
        "transcript": transcript,
        "primary": primary,
        "uploader": meta.get("uploader") or "小红书作者",
        "date": "2026-12-12",
    }
    emit(spec)
    # emit merges caption translations from shot tuples via spec; keep local map
    return part


def captions_only() -> None:
    mf = json.loads((WORK / "manifest.json").read_text(encoding="utf-8"))
    caps = []
    for item in mf:
        meta_p = WORK / item["key"] / f"{item['slug']}.meta.json"
        shots_p = WORK / item["key"] / f"shots-{item['slug']}.json"
        if not meta_p.exists() or not shots_p.exists():
            continue
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        if meta.get("kind") != "image":
            continue
        shots = json.loads(shots_p.read_text(encoding="utf-8"))
        n = len(shots)
        for shot in shots:
            page = int(shot["page"].split("/")[0])
            zh = caption_for(page, n, useful_lines(shot.get("ocr_lines") or []))
            caps.append(zh)
    out = WORK / "image-captions.json"
    out.write_text(json.dumps(caps, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"captions {len(caps)} -> {out}")


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "--captions":
        captions_only()
        return
    en_map = load_en()
    mf = json.loads((WORK / "manifest.json").read_text(encoding="utf-8"))
    ok = fail = 0
    for item in mf:
        meta_p = WORK / item["key"] / f"{item['slug']}.meta.json"
        if not meta_p.exists():
            continue
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        if meta.get("kind") != "image":
            continue
        try:
            build(item, en_map)
            ok += 1
            print("OK", item["key"], item["slug"], flush=True)
        except Exception as exc:
            fail += 1
            print("FAIL", item["key"], exc, flush=True)
    print(f"DONE ok={ok} fail={fail}")


if __name__ == "__main__":
    main()
