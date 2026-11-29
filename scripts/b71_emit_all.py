#!/usr/bin/env python3
"""串行 emit b71；每条用子进程隔离，父进程可续跑。"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "_work" / "b71" / "emit-all.log"
sys.path.insert(0, str(ROOT / "scripts"))


def log(msg: str) -> None:
    line = f"{time.strftime('%F %T')} {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def once(key: str, slug: str, title: str, url: str) -> int:
    code = f"""
import sys
sys.path.insert(0, {str(ROOT / 'scripts')!r})
from b71_auto_emit import build_spec
from b71_emit_dualtrack import emit
spec = build_spec({key!r}, {slug!r}, {title!r}, {url!r})
if not spec:
    raise SystemExit(2)
emit(spec)
print('EMIT_OK', {key!r}, {slug!r})
"""
    p = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    if p.stdout:
        print(p.stdout[-2000:], flush=True)
    if p.returncode != 0:
        print(p.stderr[-2000:], flush=True)
    return p.returncode


def main() -> None:
    from b71_auto_emit import left

    while True:
        try:
            items = left()
        except Exception as e:
            log(f"LEFT_ERR {e}")
            time.sleep(3)
            continue
        log(f"LEFT {len(items)}")
        if not items:
            log("DONE")
            break
        # process a snapshot of up to 5, then refresh — keeps progress moving even if one hangs/killed
        batch = items[:1]
        for d, key, slug, title, url in batch:
            log(f"EMIT {key} {slug} dur={d:.1f}")
            rc = once(key, slug, title, url)
            if rc == 0:
                log(f"OK {key} {slug}")
            elif rc == 2:
                log(f"SKIP_BUILD {key}")
                ent = ROOT / "_work" / "b71" / "index-entries" / f"{slug}.json"
                ent.write_text(
                    json.dumps(
                        {
                            "date": "2026-11-29",
                            "title": title or slug,
                            "summary": "自动生成失败：缺少源素材或转录",
                            "primary": "other",
                            "tags": ["生成失败"],
                            "platform": "xiaohongshu",
                            "url": url,
                            "error": True,
                            "error_message": "skip_build",
                            "slug": slug,
                            "outputs": {},
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
            else:
                log(f"ERR {key} rc={rc}")
                time.sleep(1)


if __name__ == "__main__":
    main()
