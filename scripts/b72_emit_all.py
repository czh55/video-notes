#!/usr/bin/env python3
"""滚动生成 b72 双轨：有 meta+转录即可 emit；全部完成后退出。"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from b72_rebuild_quality import build_one  # noqa: E402

WORK = ROOT / "_work" / "b72"
LOG = WORK / "emit-all.log"
MANIFEST = WORK / "manifest.json"


def log(msg: str) -> None:
    line = f"{time.strftime('%F %T')} {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def ready_items():
    items = json.loads(MANIFEST.read_text(encoding="utf-8"))
    out = []
    pending = 0
    for it in items:
        key, slug = it["key"], it["slug"]
        html = ROOT / "docs" / f"{slug}-图文实录.html"
        svg = ROOT / "docs" / f"{slug}-理性分析.svg"
        ent = WORK / "index-entries" / f"{slug}.json"
        if html.exists() and svg.exists() and ent.exists():
            continue
        pending += 1
        meta_p = WORK / key / f"{slug}.meta.json"
        if not meta_p.exists():
            continue
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        kind = meta.get("kind")
        if kind == "video":
            wj = WORK / key / f"{slug}.json"
            mp4 = WORK / key / f"{slug}.source.mp4"
            if not (wj.exists() and wj.stat().st_size > 200 and mp4.exists()):
                continue
        elif kind == "image":
            if not (WORK / key / f"{slug}.images").exists():
                continue
        else:
            continue
        out.append(it)
    return out, pending


def fetch_and_whisper_done() -> bool:
    fetch_log = WORK / "fetch.log"
    whisper_done = (WORK / "WHISPER_DONE").exists()
    fetch_done = fetch_log.exists() and "全部下载流程结束" in fetch_log.read_text(encoding="utf-8", errors="replace")
    return fetch_done and whisper_done


def main() -> None:
    while True:
        items, pending = ready_items()
        log(f"READY {len(items)} PENDING {pending}")
        if pending == 0:
            log("EMIT_DONE")
            (WORK / "EMIT_DONE").write_text("ok\n", encoding="utf-8")
            break
        if not items:
            if fetch_and_whisper_done():
                # remaining pending without sources = fetch fail
                log("NO_READY_BUT_PIPELINES_DONE")
                break
            time.sleep(20)
            continue
        it = items[0]
        try:
            log(f"EMIT {it['key']} {it['slug']}")
            build_one(it)
            log(f"OK {it['key']} {it['slug']}")
        except Exception as e:
            log(f"FAIL {it['key']}: {e}")
            time.sleep(2)


if __name__ == "__main__":
    main()
