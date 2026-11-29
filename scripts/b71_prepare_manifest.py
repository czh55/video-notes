#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path


ROOT = Path("/Users/chenzhiheng/Projects/video-notes")
SRC = Path("/Users/chenzhiheng/Downloads/1129.txt")
OUT_DIR = ROOT / "_work" / "b71"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def slug_for(url: str) -> str:
    h = hashlib.md5(url.encode("utf-8")).hexdigest()[:8]
    return f"b71-{h}"


def main() -> None:
    text = SRC.read_text(encoding="utf-8")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    manifest: list[dict] = []
    seen: set[str] = set()
    invalid: list[dict] = []

    for i, line in enumerate(lines, start=1):
        urls = re.findall(r"https?://xhslink\.cn/o/[A-Za-z0-9]+", line)
        if "${shortLink}" in line:
            invalid.append(
                {
                    "line": i,
                    "reason": "placeholder_shortlink",
                    "source": line,
                }
            )
        if not urls:
            continue
        url = urls[0]
        if url in seen:
            continue
        seen.add(url)
        key = f"c{i:03d}"
        manifest.append(
            {
                "line": i,
                "key": key,
                "url": url,
                "slug": slug_for(url),
                "source": line,
                "platform": "xiaohongshu",
            }
        )

    (OUT_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (OUT_DIR / "invalid.json").write_text(
        json.dumps(invalid, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (OUT_DIR / "urls.txt").write_text(
        "\n".join(item["url"] for item in manifest) + "\n", encoding="utf-8"
    )
    print(f"valid={len(manifest)} invalid={len(invalid)}")


if __name__ == "__main__":
    main()
