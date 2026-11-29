#!/usr/bin/env bash
set -u
cd /Users/chenzhiheng/Projects/video-notes
LOG=_work/b71/emit-supervisor.log
while true; do
  if [[ -f _work/b71/EMIT_DONE ]]; then
    echo "$(date) already done" | tee -a "$LOG"
    exit 0
  fi
  echo "$(date) start emit_all" | tee -a "$LOG"
  python3 scripts/b71_emit_all.py >> _work/b71/emit-all.nohup.out 2>&1
  rc=$?
  echo "$(date) emit_all exit=$rc" | tee -a "$LOG"
  if grep -q 'DONE' _work/b71/emit-all.log 2>/dev/null; then
    touch _work/b71/EMIT_DONE
    echo "$(date) marked done" | tee -a "$LOG"
    exit 0
  fi
  sleep 2
done
