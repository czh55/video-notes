#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "_work" / "b72" / "links.txt"
OUT_DIR = ROOT / "_work" / "b72"
OUT_DIR.mkdir(parents=True, exist_ok=True)

URL_RE = re.compile(r"https?://xhslink\.(?:cn|com)/o/[A-Za-z0-9]+")


def slug_for(url: str) -> str:
    h = hashlib.md5(url.encode("utf-8")).hexdigest()[:8]
    return f"b72-{h}"


def main() -> None:
    text = SRC.read_text(encoding="utf-8")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    manifest: list[dict] = []
    seen: set[str] = set()
    invalid: list[dict] = []

    for i, line in enumerate(lines, start=1):
        urls = URL_RE.findall(line)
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
    print(f"valid={len(manifest)} invalid={len(invalid)} lines={len(lines)}")


if __name__ == "__main__":
    main()
