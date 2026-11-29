#!/usr/bin/env bash
set -euo pipefail

ROOT="/Users/chenzhiheng/Projects/video-notes"
cd "$ROOT"

mkdir -p "_work/b71"
LOG="_work/b71/fetch.log"
MANIFEST="_work/b71/manifest.json"
SITE="/opt/homebrew/Cellar/yt-dlp/2026.7.4/libexec/lib/python3.14/site-packages"

python3 scripts/b71_prepare_manifest.py | tee "_work/b71/prepare.log"

echo "=== b71 xhs fetch start $(date) ===" | tee "$LOG"
python3 - <<'PY' | while IFS=$'\t' read -r key slug url; do
import json
from pathlib import Path
mf = json.loads(Path("/Users/chenzhiheng/Projects/video-notes/_work/b71/manifest.json").read_text(encoding="utf-8"))
for item in mf:
    print(f'{item["key"]}\t{item["slug"]}\t{item["url"]}')
PY
  out="_work/b71/${key}/${slug}"
  mkdir -p "_work/b71/${key}"
  if [[ -f "${out}.meta.json" ]]; then
    echo "=== skip existing ${key} ${slug} ===" | tee -a "$LOG"
    continue
  fi
  echo "=== fetch ${key} ${slug} ${url} ===" | tee -a "$LOG"
  if PYTHONPATH="$SITE" /opt/homebrew/bin/python3 scripts/xhs-fetch.py "$url" "$out" 2>&1 | tee -a "$LOG"; then
    echo "=== 完成 ${key} ===" | tee -a "$LOG"
  else
    echo "=== FAIL ${key} ${url} ===" | tee -a "$LOG"
  fi
done
echo "=== 全部下载流程结束 $(date) ===" | tee -a "$LOG"
