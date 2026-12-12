#!/usr/bin/env python3
"""按完整转录和画面字幕重建 b72 视频双轨。图注英文必须先写入 video-caption-en.json。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from b71_editorial import clean_line, clip_summary, to_simplified  # noqa: E402
from b71_auto_emit import classify, dur_of  # noqa: E402
from b72_dualtrack_lib import extract_frames, fmt_duration  # noqa: E402
from b72_emit_dualtrack import emit  # noqa: E402

WORK = ROOT / "_work" / "b72"
EN_PATH = WORK / "video-caption-en.json"

NOISE = re.compile(
    r"(小红书|rednote|关注|点赞|收藏|评论区|下期见|robert|contentis|based on)",
    re.I,
)


def cjk(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text or ""))


def mmss(sec: float) -> str:
    sec = max(0, int(sec))
    return f"{sec // 60:02d}:{sec % 60:02d}"


def useful_zh(line: str) -> str:
    t = clean_line(line)
    if cjk(t) < 4:
        return ""
    if NOISE.search(t) and cjk(t) < 10:
        return ""
    # drop lines that are mostly Latin OCR garbage
    latin = len(re.findall(r"[A-Za-z]", t))
    if latin > cjk(t) * 2 and cjk(t) < 8:
        return ""
    return t


def subtitle_cues(key: str, slug: str) -> list[tuple[float, str]]:
    path = WORK / key / f"frames-{slug}.json"
    if not path.exists():
        return []
    rows = json.loads(path.read_text(encoding="utf-8"))
    freq: dict[str, int] = {}
    parsed = []
    for row in rows:
        kept = []
        for line in row.get("lines") or []:
            t = useful_zh(line)
            if t and t not in kept:
                kept.append(t)
                freq[t] = freq.get(t, 0) + 1
        parsed.append((float(row.get("time") or 0), kept))
    # Lines that stay on screen for most of the video are channel marks, not the point.
    sticky = {t for t, n in freq.items() if rows and n >= max(3, int(len(rows) * 0.45))}
    cues = []
    prev = ""
    for t, kept in parsed:
        content = [x for x in kept if x not in sticky]
        if not content:
            continue
        # Prefer the longest content line as the cue, keep one neighbor if short.
        content.sort(key=cjk, reverse=True)
        text = content[0]
        if cjk(text) < 10 and len(content) > 1:
            text = content[0] + "，" + content[1]
        if text == prev:
            continue
        cues.append((t, text))
        prev = text
    return cues


def transcript_cues(segments: list[dict]) -> list[tuple[float, str]]:
    cues = []
    buf_t = None
    buf = []
    for seg in segments:
        text = clean_line(seg.get("text") or "")
        if not text:
            continue
        st = float(seg.get("start") or 0)
        if buf_t is None:
            buf_t, buf = st, [text]
            continue
        if len("".join(buf)) < 28:
            buf.append(text)
        else:
            cues.append((buf_t, clean_line("".join(buf))))
            buf_t, buf = st, [text]
    if buf_t is not None and buf:
        cues.append((buf_t, clean_line("".join(buf))))
    return cues


def chapter_count(dur: float) -> int:
    if dur >= 600:
        return 8
    if dur >= 300:
        return 5
    if dur >= 90:
        return 3
    return 2


def pick_title(lines: list[str], fallback: str) -> str:
    for line in lines:
        if 6 <= cjk(line) <= 22:
            return line[:24]
    for line in lines:
        if cjk(line) >= 6:
            return line[:24]
    return fallback[:24]


def narrative(t0: float, t1: float, lines: list[str], spoken: list[str]) -> str:
    bits = []
    for line in lines:
        if line not in bits:
            bits.append(line)
        if len(bits) >= 5:
            break
    speak = []
    for line in spoken:
        if line and line not in speak and line not in "".join(bits):
            speak.append(line)
        if len(speak) >= 2:
            break
    span = f"{mmss(t0)}到{mmss(t1)}"
    sentences = []
    if bits:
        quoted = "；".join(f"「{line}」" for line in bits)
        sentences.append(f"{span}，画面上先后出现{quoted}。")
    if speak:
        quoted = "；".join(f"「{line}」" for line in speak)
        if bits:
            sentences.append(f"同一时段口播说到{quoted}。画面句子和口播分开保留，避免把听写误差写成画面原句。")
        else:
            sentences.append(f"{span}，这一段没有读到可确认的画面字幕，口播说到{quoted}。")
    if not bits and not speak:
        sentences.append(f"{span}，这一段没有读到可确认的字幕或口播句子。")
    return to_simplified("".join(sentences))


def shot_count(slug: str) -> int:
    folder = ROOT / "docs" / "assets" / slug
    return len(list(folder.glob("shot-*.jpg"))) if folder.exists() else 0


def caption_at(cues: list[tuple[float, str]], t: float, fallback: str) -> str:
    if not cues:
        return fallback[:36]
    nearest = min(cues, key=lambda x: abs(x[0] - t))
    text = nearest[1]
    # keep a short readable caption
    text = re.split(r"[。！？]", text)[0]
    text = text.strip("，, ")
    if len(text) > 36:
        cut = text[:36]
        for sep in ("，", "、", " "):
            idx = cut.rfind(sep)
            if idx >= 10:
                cut = cut[:idx]
                break
        text = cut
    return text or fallback[:36]


VISUAL_OVERRIDES = {
    "b72-a5718667": [
        (0.4, "画面标着144p"),
        (2.4, "画面标着4k"),
        (4.4, "画面标着144p"),
        (6.4, "画面标着4k"),
        (8.4, "画面标着144p"),
        (10.4, "画面标着4k"),
        (12.4, "画面标着144p"),
        (14.4, "画面标着4k"),
        (16.4, "画面标着144p"),
        (18.4, "画面标着4k"),
        (20.4, "画面标着144p"),
        (22.4, "画面标着4k"),
    ],
    "b72-9ec57d39": [
        (0.0, "同一发球，三个水平，五个能看出的差别"),
        (4.0, "抛球：3.5水平抛高半米，然后还得等"),
        (10.0, "奖杯姿势：3.5手臂是直的，职业选手手肘弯曲"),
        (16.0, "后仰：3.5站得很直，职业选手像拉弓一样后仰"),
        (22.0, "下坠：职业选手球拍几乎落到地面"),
        (29.0, "落地：3.5落到侧面，职业选手落在场内"),
    ],
}


def build_plan(item: dict) -> dict:
    key, slug = item["key"], item["slug"]
    meta = json.loads((WORK / key / f"{slug}.meta.json").read_text(encoding="utf-8"))
    data = json.loads((WORK / key / f"{slug}.json").read_text(encoding="utf-8"))
    mp4 = WORK / key / f"{slug}.source.mp4"
    dur = dur_of(mp4)
    raw_title = meta.get("title") or ""
    if not str(raw_title).strip():
        raw_title = (meta.get("desc") or item.get("source") or slug)[:40]
    title = clean_line(raw_title)
    title = re.sub(r"(?:\.{2,}|…+)", "", title).strip(" ，,")[:40] or slug
    subs = subtitle_cues(key, slug)
    spoken = transcript_cues(data.get("segments") or [])
    primary_cues = subs if sum(cjk(t) for _, t in subs) >= 40 else spoken
    override = VISUAL_OVERRIDES.get(slug)
    if override:
        primary_cues = override
        spoken = override
    n_ch = chapter_count(dur)
    chapters = []
    for i in range(n_ch):
        t0 = dur * i / n_ch
        t1 = dur * (i + 1) / n_ch
        local = [tx for t, tx in primary_cues if t0 <= t < t1 or (i == n_ch - 1 and t >= t0)]
        speak = [tx for t, tx in spoken if t0 <= t < t1 or (i == n_ch - 1 and t >= t0)]
        if not local:
            local = speak[:4]
        ttl = pick_title(local, title)
        body = narrative(t0, t1, local, speak if primary_cues is subs else [])
        if slug == "b72-a5718667":
            body += "口播是英文歌词。这条笔记要看的是同一画面在144p和4k之间来回切换。"
        chapters.append(
            {
                "id": f"ch{i+1}",
                "time": f"{mmss(t0)}–{mmss(t1)}",
                "title": ttl,
                "blurb": body,
                "body": body,
                "t0": t0,
                "t1": t1,
            }
        )
    n_shots = shot_count(slug) or (8 if dur <= 600 else 10)
    shots = []
    for i in range(1, n_shots + 1):
        t = dur * (i - 0.5) / max(n_shots, 1)
        zh = caption_at(primary_cues or spoken, t, title)
        shots.append((i, mmss(t), zh, t))
    lead = []
    for _, tx in (primary_cues or spoken)[:3]:
        if tx not in lead:
            lead.append(tx)
    summary = clip_summary("；".join(lead) if lead else title)
    takeaway = lead[0] if lead else title
    return {
        "item": item,
        "meta": meta,
        "title": title,
        "dur": dur,
        "chapters": chapters,
        "shots": shots,
        "summary": summary,
        "takeaway": takeaway[:80],
        "transcript": [
            (mmss(float(s.get("start") or 0)), to_simplified(clean_line(s.get("text") or "")))
            for s in (data.get("segments") or [])
            if clean_line(s.get("text") or "")
        ],
        "primary_cues": primary_cues,
    }


def emit_plan(plan: dict, en_map: dict[str, str]) -> None:
    item = plan["item"]
    slug = item["slug"]
    key = item["key"]
    mp4 = WORK / key / f"{slug}.source.mp4"
    n = shot_count(slug)
    if n < len(plan["shots"]):
        extract_frames(mp4, slug, len(plan["shots"]))
        n = shot_count(slug)
    # assign shots into chapters
    chapters = []
    for ch in plan["chapters"]:
        shots = []
        for i, label, zh, t in plan["shots"]:
            if ch["t0"] <= t <= ch["t1"] or (ch is plan["chapters"][-1] and t >= ch["t0"]):
                en = en_map.get(zh)
                if not en:
                    raise RuntimeError(f"missing English: {zh}")
                shots.append((i, label, zh, en))
        if not shots and plan["shots"]:
            i, label, zh, t = plan["shots"][min(len(chapters), len(plan["shots"]) - 1)]
            en = en_map.get(zh)
            if not en:
                raise RuntimeError(f"missing English: {zh}")
            shots = [(i, label, zh, en)]
        chapters.append(
            {
                "id": ch["id"],
                "time": ch["time"],
                "title": ch["title"],
                "blurb": ch["blurb"],
                "body": ch["body"],
                "shots": shots,
            }
        )
    # every shot once
    used = {s[0] for c in chapters for s in c["shots"]}
    for i, label, zh, t in plan["shots"]:
        if i not in used:
            en = en_map[zh]
            chapters[-1]["shots"].append((i, label, zh, en))
    title = plan["title"]
    primary, tags, bound, _ = classify(title, slug)
    spec = {
        "key": key,
        "slug": slug,
        "url": item["url"],
        "title": title,
        "duration_s": plan["dur"],
        "duration": fmt_duration(plan["dur"]),
        "tags": tags,
        "svg_title": title[:40],
        "summary": plan["summary"],
        "takeaway": plan["takeaway"],
        "bound": "短视频观点整理。字幕和口播不一致时，正文分开写画面字幕与口播。",
        "pitfall": "口播已转简体。听不清或识别不稳的句子没有改写成原文没有的结论。",
        "steps": [c["title"] for c in chapters[:5]],
        "chapters": chapters,
        "transcript": plan["transcript"] or [(c["time"].split("–")[0], c["body"]) for c in chapters],
        "primary": primary,
        "uploader": plan["meta"].get("uploader") or "小红书作者",
        "date": "2026-12-12",
    }
    emit(spec)


def iter_videos():
    mf = json.loads((WORK / "manifest.json").read_text(encoding="utf-8"))
    for item in mf:
        meta_p = WORK / item["key"] / f"{item['slug']}.meta.json"
        wj = WORK / item["key"] / f"{item['slug']}.json"
        if not meta_p.exists() or not wj.exists():
            continue
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        if meta.get("kind") == "video":
            yield item


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "--captions":
        caps = []
        for item in iter_videos():
            plan = build_plan(item)
            for _, _, zh, _ in plan["shots"]:
                if zh not in caps:
                    caps.append(zh)
        (WORK / "video-captions.json").write_text(
            json.dumps(caps, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print("captions", len(caps))
        return
    en_map = json.loads(EN_PATH.read_text(encoding="utf-8"))
    ok = fail = 0
    for item in iter_videos():
        try:
            emit_plan(build_plan(item), en_map)
            ok += 1
            print("OK", item["key"], item["slug"], flush=True)
        except Exception as exc:
            fail += 1
            print("FAIL", item["key"], exc, flush=True)
    print(f"DONE ok={ok} fail={fail}")


if __name__ == "__main__":
    main()
