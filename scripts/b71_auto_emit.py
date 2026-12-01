#!/usr/bin/env python3
"""对已有 whisper+meta、尚无双轨的条目：抽帧 → 按口播步骤自动 emit。"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from b71_dualtrack_lib import extract_frames, fmt_duration  # noqa: E402
from b71_emit_dualtrack import emit  # noqa: E402
from b71_editorial import summarize_video, summarize_image_note, clean_line, to_simplified  # noqa: E402

WORK = ROOT / "_work" / "b71"
LOG = WORK / "auto-emit.log"
MANIFEST = WORK / "manifest.json"


def log(msg: str) -> None:
    line = f"{time.strftime('%F %T')} {msg}"
    print(line, flush=True)
    LOG.open("a").write(line + "\n")


def manifest_rows():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for item in data:
        title = (item.get("source") or "").split("http")[0].strip()[:80]
        yield item["key"], item["slug"], title, item["url"], item.get("platform", "xiaohongshu")


def dur_of(mp4: Path) -> float:
    return float(
        subprocess.check_output(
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
        )
    )


_GLOSS = [
    ("达芬奇", "DaVinci Resolve"),
    ("小红书", "Xiaohongshu"),
    ("拜耳滤镜", "Bayer filter"),
    ("拜耳", "Bayer"),
    ("灰片", "grey card"),
    ("色度抽样", "chroma subsampling"),
    ("视频压缩", "video compression"),
    ("视频编码", "video codec"),
    ("传感器", "sensor"),
    ("时间线", "timeline"),
    ("关键帧", "keyframes"),
    ("调色", "color grade"),
    ("Log", "Log"),
    ("球桌", "billiard table"),
    ("偏差", "error"),
    ("碰撞", "collision"),
    ("右键", "right-click"),
    ("点击", "click "),
    ("选择", "select "),
    ("调整", "adjust "),
    ("打开", "open "),
    ("如何", "how to "),
    ("当中", " "),
    ("进行", " "),
]


def _zh_to_en(zh: str) -> str:
    s = zh.strip().lstrip(",，、 ")
    for a, b in _GLOSS:
        s = s.replace(a, b)
    # strip remaining CJK → keep punctuation/ascii; if still CJK, wrap as gloss
    if re.search(r"[\u4e00-\u9fff]", s):
        s = re.sub(r"[\u4e00-\u9fff]+", " ", s)
        s = re.sub(r"\s+", " ", s).strip(" ,;:-/·|")
        # leftover punctuation / single letters from Chinese text are not usable EN
        letters = re.sub(r"[^A-Za-z]", "", s)
        if len(letters) < 4:
            return ""
        return s
    return re.sub(r"\s+", " ", s).strip()


def translate_caption(zh: str) -> str:
    """产出英文 caption（禁止把中文 ASR 原样塞进 .cap-en）。"""
    if not zh:
        return "Tutorial frame"
    # image-note page markers
    m_page = re.match(r"^第?\s*(\d+)\s*/\s*(\d+)\s*页?[：:]?\s*(.*)$", zh.strip())
    if m_page:
        rest = _zh_to_en(m_page.group(3)) or "painting study frame"
        return f"Page {m_page.group(1)} of {m_page.group(2)}: {rest}"
    m_cover = re.match(r"^封面/要点[：:]\s*(.*)$", zh.strip())
    if m_cover:
        rest = _zh_to_en(m_cover.group(1)) or "cover key point"
        return f"Cover: {rest}"
    m = re.match(r"^(\d+)[\.、．]\s*(.*)$", zh.strip())
    if m:
        rest = _zh_to_en(m.group(2)) or "tutorial tip"
        return f"{m.group(1)}. {rest}"
    en = _zh_to_en(zh)
    if not en or not re.search(r"[A-Za-z]{3,}", en):
        return "Tutorial tip"
    return en


def parse_steps(segments: list[dict]) -> list[tuple[float, str]]:
    items = []
    for s in segments:
        text = (s.get("text") or "").strip().lstrip(",，、 ")
        if not text:
            continue
        items.append((float(s.get("start") or 0), text))
    return items


def _cjk_len(s: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", s or ""))


def asr_is_weak(steps: list[tuple[float, str]]) -> bool:
    """短/噪声口播或幻觉词（如单字「熊猫」）视为弱 ASR，改用 desc。"""
    if not steps:
        return True
    total = sum(_cjk_len(t) for _, t in steps)
    if len(steps) <= 2 and total < 40:
        return True
    joined = "".join(t for _, t in steps)
    if total < 12 and len(joined) < 20:
        return True
    return False


def steps_from_desc(desc: str, dur: float) -> list[tuple[float, str]]:
    raw = (desc or "").strip()
    raw = re.sub(r"【作品描述】[^\n]*\n?", "", raw)
    raw = re.sub(r"#[^\s#]+\[话题\]#", "", raw)
    raw = re.sub(r"#[^\s#]+", "", raw)
    paras = [p.strip() for p in re.split(r"[\n。]+", raw) if p.strip()]
    paras = [p for p in paras if _cjk_len(p) >= 4]
    if not paras:
        return []
    n = len(paras)
    out = []
    for i, p in enumerate(paras):
        t = dur * i / max(n, 1)
        out.append((t, p[:80]))
    return out


def chunk_chapters(steps: list[tuple[float, str]], n_shots: int, dur: float):
    # group into 2-3 chapters
    if not steps:
        steps = [(0.0, "教程演示要点")]
    n_chap = 3 if len(steps) >= 6 else 2
    size = max(1, (len(steps) + n_chap - 1) // n_chap)
    chapters = []
    shot_i = 1
    for ci in range(n_chap):
        group = steps[ci * size : (ci + 1) * size]
        if not group:
            break
        t0 = group[0][0]
        t1 = group[-1][0] + 3
        if ci == n_chap - 1:
            t1 = dur
        title = group[0][1][:24]
        body = "；".join(t for _, t in group)
        # assign shots
        shots_per = max(1, n_shots // n_chap)
        shots = []
        for j in range(shots_per):
            if shot_i > n_shots:
                break
            # pick text for caption
            idx = min(j, len(group) - 1)
            zh = group[idx][1]
            tt = group[idx][0]
            mm = int(tt // 60)
            ss = int(tt % 60)
            tlabel = f"{mm:02d}:{ss:02d}"
            shots.append((shot_i, tlabel, zh[:60], translate_caption(zh[:60])))
            shot_i += 1
        chapters.append(
            {
                "id": f"ch{ci+1}",
                "time": f"{int(t0//60):02d}:{int(t0%60):02d}–{int(t1//60):02d}:{int(t1%60):02d}",
                "title": title,
                "blurb": group[0][1][:40],
                "body": body,
                "shots": shots,
            }
        )
    # leftover shots
    if chapters and shot_i <= n_shots:
        while shot_i <= n_shots:
            zh = steps[-1][1][:60]
            tt = dur * (shot_i - 0.5) / n_shots
            tlabel = f"{int(tt//60):02d}:{int(tt%60):02d}"
            chapters[-1]["shots"].append(
                (shot_i, tlabel, zh, translate_caption(zh))
            )
            shot_i += 1
    return chapters



def classify(title: str, slug: str) -> tuple[str, list[str], str, str]:
    t = (title or "") + " " + (slug or "")
    if any(k in t for k in ("咖啡", "意式", "手冲", "摩卡", "crema", "粉碗", "磨豆", "冷面")):
        return "coffee", ["咖啡", "冲煮", "技巧"], "咖啡冲煮经验向；水温/粉量因豆与设备而异。", ""
    if any(k in t for k in ("Log", "灰片", "伽马", "LUT", "达芬奇", "色彩空间", "A6700", "FV", "佳能", "索尼", "尼康", "相机", "摄影", "vlog", "剪辑", "iPad", "调色")):
        return "photo" if any(k in t for k in ("Log","灰片","伽马","LUT","A6700","FV","佳能","索尼","尼康","相机","摄影")) else "video", ["摄影" if "摄影" in t or "相机" in t or "A6700" in t else "视频", "创作", "技巧"], "影像创作经验向；机身/软件参数以实机为准。", ""
    if any(k in t for k in ("面试", "绩效", "晋升", "领导", "职场", "大厂", "产品", "offer", "HR", "简历", "MLE", "DS ", "data scientist")):
        return "workplace", ["职场", "求职", "管理"], "职场观点分享；不同公司文化差异大。", ""
    if any(k in t for k in ("网球", "跑步", "跑姿", "乒乓球", "反手", "蹬转")):
        return "sports", ["运动", "技巧", "训练"], "运动技巧示范；请结合教练指导与自身条件。", ""
    if any(k in t for k in ("发声", "嗓子", "压喉", "说话", "声音", "主持人", "台风")):
        return "other", ["发声", "表达", "训练"], "发声训练经验向；有嗓音不适请就医。", ""
    if any(k in t for k in ("CPU", "GPU", "内存", "交换机", "SwiGLU", "AI", "智驾", "英伟达")):
        return "auto-digital", ["科技", "原理", "硬核"], "技术科普；细节以原笔记与公开资料为准。", ""
    if any(k in t for k in ("英语", "语法", "钢琴", "学")):
        return "other", ["学习", "方法", "表达"], "学习方法分享；因人而异。", ""
    if any(k in t for k in ("家装", "装修", "山姆", "苹果店")):
        return "home" if "家装" in t or "装修" in t else "other", ["生活", "观察"], "个人体验分享；地区与时间差异大。", ""
    if any(k in t for k in ("乒乓球", "篮球", "滑板", "滑雪")):
        return "sports", ["运动", "技巧"], "运动原理科普；实战请结合教练指导。", ""
    return "other", ["小红书", "笔记"], "短视频/图文速览；细节以原笔记为准。", ""



def build_spec(key: str, slug: str, title_hint: str, url: str) -> dict | None:
    """已废弃口播直出；新逻辑见 b71_rebuild_quality / b71_editorial。"""
    meta_p = WORK / key / f"{slug}.meta.json"
    if not meta_p.exists():
        return None
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    kind = meta.get("kind")
    title = meta.get("title") or title_hint
    primary, tags, bound, _ = classify(title, slug)
    uploader = meta.get("uploader") or meta.get("author") or "小红书作者"
    mp4 = WORK / key / f"{slug}.source.mp4"
    images = WORK / key / f"{slug}.images"

    if kind == "video":
        wj = WORK / key / f"{slug}.json"
        if not wj.exists() or not mp4.exists():
            return None
        data = json.loads(wj.read_text(encoding="utf-8"))
        segs = data.get("segments") or []
        steps = parse_steps(segs)
        dur = dur_of(mp4)
        used_desc = False
        if asr_is_weak(steps):
            desc_steps = steps_from_desc(meta.get("desc") or "", dur)
            if desc_steps:
                steps = desc_steps
                used_desc = True
            elif not steps:
                steps = [(0.0, title)]
        n = 8 if dur <= 600 else 10
        extract_frames(mp4, slug, n)
        chapters = chunk_chapters(steps, n, dur)
        transcript = [(f"{int(t//60):02d}:{int(t%60):02d}", tx) for t, tx in steps]
        # numbered steps for action list
        numbered = [tx for _, tx in steps if re.match(r"^\d+[\.、．]", tx)]
        summary = (
            f"「{title}」教程要点："
            + " → ".join(tx for _, tx in steps[:4])
            + ("；详见正文。" if len(steps) > 4 else "")
        )
        takeaway = steps[0][1] if steps else title
        pit = (
            "本条口播极弱/偏画面驱动，要点主要来自作品描述与画面抽帧；细节以原笔记为准。"
            if used_desc
            else "口播可能有同音错字；菜单名/参数以软件实机为准。"
        )
        return {
            "key": key,
            "slug": slug,
            "url": url,
            "title": title,
            "duration_s": dur,
            "tags": tags,
            "svg_title": title[:40],
            "summary": summary,
            "takeaway": takeaway,
            "bound": bound,
            "pitfall": pit,
            "steps": numbered[:8] or [tx for _, tx in steps[:5]],
            "chapters": chapters,
            "transcript": transcript,
            "primary": primary,
            "uploader": uploader,
        }

    if kind == "image":
        if not images.exists():
            return None
        from b71_dualtrack_lib import copy_images

        n = copy_images(images, slug)
        if n == 0:
            return None
        # one chapter per image page
        chapters = []
        shots_all = []
        desc = (meta.get("desc") or title).split("#")[0].strip()
        for i in range(1, n + 1):
            zh = f"第{i}/{n}页：{title}" if i > 1 else f"封面/要点：{desc[:40] or title}"
            en = translate_caption(zh)
            shots_all.append((i, f"{i}/{n}", zh, en))
        # split into chapters of ~4
        for ci, start in enumerate(range(0, len(shots_all), 4)):
            chunk = shots_all[start : start + 4]
            chapters.append(
                {
                    "id": f"ch{ci+1}",
                    "time": f"{chunk[0][1]}–{chunk[-1][1]}",
                    "title": chunk[0][2][:24],
                    "blurb": desc[:40],
                    "body": desc or title,
                    "shots": chunk,
                }
            )
        return {
            "key": key,
            "slug": slug,
            "url": url,
            "title": title,
            "duration_s": 0,
            "duration": "",
            "tags": tags,
            "svg_title": title[:40],
            "summary": desc or title,
            "takeaway": desc[:80] or title,
            "bound": "图文轮播笔记；无时间轴口播。",
            "pitfall": "以图内文字为准；文案话题标签已剥离。",
            "steps": [desc] if desc else [title],
            "chapters": chapters,
            "transcript": [(f"{i}/{n}", zh) for i, _, zh, _ in shots_all],
            "primary": primary,
            "uploader": uploader,
        }
    return None


def left() -> list[tuple[float, str, str, str]]:
    out = []
    for key, slug, title, url, _plat in manifest_rows():
        html = ROOT / "docs" / f"{slug}-图文实录.html"
        ent = WORK / "index-entries" / f"{slug}.json"
        if html.exists() and ent.exists():
            continue
        meta = WORK / key / f"{slug}.meta.json"
        if not meta.exists():
            continue
        kind = json.loads(meta.read_text(encoding="utf-8")).get("kind")
        if kind == "video" and not (WORK / key / f"{slug}.json").exists():
            continue
        if kind == "image" and not (WORK / key / f"{slug}.images").exists():
            continue
        d = 0.0
        mp4 = WORK / key / f"{slug}.source.mp4"
        if mp4.exists():
            try:
                d = dur_of(mp4)
            except Exception:
                d = 9999.0
        out.append((d, key, slug, title, url))
    out.sort()
    return out


def tick_once() -> bool:
    items = left()
    if not items:
        return False
    d, key, slug, title, url = items[0]
    log(f"EMIT {key} {slug} dur={d}")
    spec = build_spec(key, slug, title, url)
    if not spec:
        log(f"SKIP_BUILD {key}")
        return True
    emit(spec)
    log(f"OK {key} {slug}")
    return True


def main() -> None:
    once = "--once" in sys.argv
    while True:
        try:
            progressed = tick_once()
        except Exception as e:
            log(f"ERR {e}")
            progressed = True
            time.sleep(5)
        n_left = len(left())
        # also count not-yet-fetched
        total_missing = 0
        for key, slug, *_ in manifest_rows():
            html = ROOT / "docs" / f"{slug}-图文实录.html"
            ent = WORK / "index-entries" / f"{slug}.json"
            if not (html.exists() and ent.exists()):
                total_missing += 1
        log(f"LEFT_READY {n_left} LEFT_TOTAL {total_missing}")
        if total_missing == 0:
            log("AUTO_EMIT_DONE")
            break
        if once:
            break
        if not progressed:
            # wait for whisper/fetch
            time.sleep(25)
        else:
            time.sleep(2)


if __name__ == "__main__":
    main()
