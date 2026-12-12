#!/usr/bin/env bash
# 滚动转录 b72：已下载视频短优先；下载未结束时循环等待新条目。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
LOG=_work/b72/whisper-queue.log
mkdir -p _work/b72
echo "=== whisper queue start $(date) ===" | tee -a "$LOG"

refresh_queue() {
  python3 - <<'PY'
import json, subprocess
from pathlib import Path
root=Path('_work/b72')
items=[]
mf=json.loads((root/'manifest.json').read_text())
for item in mf:
    key,slug=item['key'],item['slug']
    meta=root/key/f'{slug}.meta.json'
    if not meta.exists():
        continue
    m=json.loads(meta.read_text())
    if m.get('kind')!='video':
        continue
    out=root/key/f'{slug}.json'
    if out.exists() and out.stat().st_size>200:
        continue
    audio=root/key/f'{slug}.m4a'
    if not audio.exists() or audio.stat().st_size<1000:
        continue
    try:
        dur=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',str(audio)],text=True).strip())
    except Exception:
        dur=9999
    items.append((dur,key,slug,str(audio)))
items.sort()
Path('_work/b72/whisper-queue.txt').write_text('\n'.join(f'{d:.0f}\t{k}\t{s}\t{a}' for d,k,s,a in items)+('\n' if items else ''))
print(f'queue {len(items)} total_min {round(sum(x[0] for x in items)/60,1)}')
PY
}

fetch_done() {
  grep -q '全部下载流程结束' _work/b72/fetch.log 2>/dev/null
}

while true; do
  refresh_queue | tee -a "$LOG"
  n=$(grep -cve '^$' _work/b72/whisper-queue.txt 2>/dev/null || true)
  n=${n:-0}
  if [[ "$n" -eq 0 ]]; then
    if fetch_done; then
      echo "=== whisper 全部结束 $(date) ===" | tee -a "$LOG"
      touch _work/b72/WHISPER_DONE
      break
    fi
    echo "=== wait downloads $(date) ===" | tee -a "$LOG"
    sleep 20
    continue
  fi
  while IFS=$'\t' read -r dur key slug audio; do
    [[ -z "${key:-}" ]] && continue
    outdir="_work/b72/$key"
    out="$outdir/$slug.json"
    if [[ -f "$out" && $(wc -c <"$out") -gt 200 ]]; then
      echo "=== skip $key ===" | tee -a "$LOG"
      continue
    fi
    echo "=== whisper $key dur~${dur}s ===" | tee -a "$LOG"
    rm -f "$out"
    if python3 -m whisper "$audio" --model medium --language Chinese --fp16 False \
        --device cpu --output_dir "$outdir" --output_format all 2>&1 | tee -a "$LOG"; then
      if [[ -f "$out" && $(wc -c <"$out") -gt 200 ]]; then
        echo "=== ok $key ===" | tee -a "$LOG"
      else
        echo "=== FAIL_NO_JSON $key ===" | tee -a "$LOG"
      fi
    else
      echo "=== FAIL $key ===" | tee -a "$LOG"
    fi
  done < _work/b72/whisper-queue.txt
done
