#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
LOG=_work/b71/whisper-queue.log
mkdir -p _work/b71
QUEUE=_work/b71/whisper-queue.txt

echo "=== whisper queue start $(date) ===" | tee -a "$LOG"
while IFS=$'\t' read -r dur key slug audio; do
  [[ -z "${key:-}" ]] && continue
  outdir="_work/b71/$key"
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
done < "$QUEUE"
echo "=== whisper 全部结束 $(date) ===" | tee -a "$LOG"
