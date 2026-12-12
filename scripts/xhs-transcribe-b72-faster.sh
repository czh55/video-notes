#!/usr/bin/env bash
# 用 faster-whisper medium 续跑尚未完成的 b72 视频转录。已有完整 JSON 的条目跳过。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
LOG=_work/b72/whisper-faster.log
mkdir -p _work/b72
echo "=== faster whisper start $(date) ===" | tee -a "$LOG"

python3 - <<'PY' | tee -a "$LOG"
import json
from pathlib import Path
import subprocess
import numpy as np
from faster_whisper import WhisperModel

def load_audio(path: Path) -> np.ndarray:
    raw = subprocess.check_output(
        [
            "ffmpeg", "-v", "error", "-i", str(path),
            "-f", "f32le", "-ac", "1", "-ar", "16000", "-",
        ]
    )
    return np.frombuffer(raw, dtype=np.float32)

root = Path("_work/b72")
mf = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
pending = []
for item in mf:
    key, slug = item["key"], item["slug"]
    meta = root / key / f"{slug}.meta.json"
    if not meta.exists():
        continue
    m = json.loads(meta.read_text(encoding="utf-8"))
    if m.get("kind") != "video":
        continue
    out = root / key / f"{slug}.json"
    if out.exists() and out.stat().st_size > 200:
        continue
    audio = root / key / f"{slug}.m4a"
    if not audio.exists() or audio.stat().st_size < 1000:
        print(f"SKIP_NO_AUDIO {key}", flush=True)
        continue
    pending.append((key, slug, audio, out))

print(f"pending {len(pending)}", flush=True)
model = WhisperModel("medium", device="cpu", compute_type="float32", cpu_threads=4)
for key, slug, audio, out in pending:
    print(f"=== whisper {key} {slug} ===", flush=True)
    wave = load_audio(audio)
    segments, info = model.transcribe(
        wave,
        language="zh",
        beam_size=5,
        vad_filter=False,
    )
    rows = []
    texts = []
    for seg in segments:
        text = (seg.text or "").strip()
        if not text:
            continue
        rows.append({"start": float(seg.start), "end": float(seg.end), "text": text})
        texts.append(text)
    payload = {
        "text": "".join(texts),
        "segments": rows,
        "language": info.language or "zh",
    }
    tmp = out.with_suffix(".json.part")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(out)
    print(f"=== ok {key} segs={len(rows)} dur={info.duration:.0f} ===", flush=True)

print("=== faster whisper 全部结束 ===", flush=True)
(root / "WHISPER_DONE").write_text("ok\n", encoding="utf-8")
PY
