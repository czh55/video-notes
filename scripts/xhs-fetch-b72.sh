#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

mkdir -p "_work/b72"
LOG="_work/b72/fetch.log"
MANIFEST="_work/b72/manifest.json"

python3 scripts/b72_prepare_manifest.py | tee "_work/b72/prepare.log"

echo "=== b72 xhs fetch start $(date) ===" | tee "$LOG"
python3 - <<'PY' | while IFS=$'\t' read -r key slug url; do
import json
from pathlib import Path
mf = json.loads(Path("_work/b72/manifest.json").read_text(encoding="utf-8"))
for item in mf:
    print(f'{item["key"]}\t{item["slug"]}\t{item["url"]}')
PY
  out="_work/b72/${key}/${slug}"
  mkdir -p "_work/b72/${key}"
  if [[ -f "${out}.meta.json" ]]; then
    echo "=== skip existing ${key} ${slug} ===" | tee -a "$LOG"
    continue
  fi
  echo "=== fetch ${key} ${slug} ${url} ===" | tee -a "$LOG"
  if python3 scripts/xhs-fetch.py "$url" "$out" 2>&1 | tee -a "$LOG"; then
    echo "=== 完成 ${key} ===" | tee -a "$LOG"
  else
    echo "=== FAIL ${key} ${url} ===" | tee -a "$LOG"
  fi
done
echo "=== 全部下载流程结束 $(date) ===" | tee -a "$LOG"
