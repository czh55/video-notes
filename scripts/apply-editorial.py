#!/usr/bin/env python3
"""把逐篇手写的正文（_work/rewrite/{slug}.json）填进 docs/{slug}-图文实录.html，并同步
index.json 摘要/标签、translations.json、理性分析 SVG。

只负责排版与落盘：导语、知识结构、章节、图注、总结都必须由读懂视频的人/模型写进 JSON，
本脚本不从转录或字幕生成任何句子（见 docs/WORKFLOW.md「理解先行」）。

用法：python3 scripts/apply-editorial.py _work/rewrite/b72-xxxx.json [...]
之后运行 gen-caption-audio.py 与 enhance-captions-html.py <slug> 生成英文图注音频。
"""
from __future__ import annotations

import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
REQUIRED = ("slug", "description", "index_summary", "tags", "lead", "structure", "steps",
            "takeaway", "bound", "pitfall", "chapters", "transcript_fixes", "transcript_note", "svg")

e = html.escape


def editorial(d: dict) -> str:
    slug = d["slug"]
    rows = "\n".join(
        f'<div class="summary-row"><span class="time-marker">[{e(t)}]</span><div><strong>{e(title)}</strong><p>{e(text)}</p></div></div>'
        for t, title, text in d["structure"]
    )
    steps = "".join(f"<li>{e(s)}</li>" for s in d["steps"])
    points = f"""<div class="content-points">
  <h2>内容要点</h2>
  <p>{e(d["lead"])}</p>
  <h3>论证脉络</h3>
  {rows}
  <div class="steps"><strong>怎么用（整理者建议）</strong><ol>{steps}</ol></div>
  <div class="takeaway-box"><strong>总结</strong><p>{e(d["takeaway"])}</p></div>
  <div class="bound"><strong>适用边界</strong>：{e(d["bound"])}</div><div class="pitfall"><strong>踩坑（整理者补充）</strong>：{e(d["pitfall"])}</div>
</div>
"""
    sections = []
    for i, ch in enumerate(d["chapters"], 1):
        paras = "".join(f"<p>{e(p)}</p>" for p in ch["paras"])
        figs = "".join(
            f'<figure><img src="assets/{slug}/shot-{n:02d}.jpg" alt="{e(zh)}" loading="lazy">'
            f"<figcaption>[{t}] {e(zh)}</figcaption></figure>"
            for n, t, zh, _en in ch["shots"]
        )
        sections.append(
            f'<section class="story-section" id="ch{i}"><h2><span class="time-marker">{e(ch["time"])}</span>'
            f"{e(ch['title'])}</h2>{paras}{figs}</section>"
        )
    return points + "".join(sections) + "\n"


def fix_transcript(page: str, fixes: list[list[str]]) -> str:
    by_index: dict[int, str] = {}
    regexes: list[tuple[str, str]] = []
    for pat, to in fixes:
        if pat.startswith("#") and pat[1:].isdigit():
            by_index[int(pat[1:])] = to
        else:
            regexes.append((pat, to))
    seen = {"i": -1}

    def repl(m: re.Match) -> str:
        seen["i"] += 1
        if seen["i"] in by_index:
            text = by_index[seen["i"]]
        else:
            text = html.unescape(m.group(2))
            for pat, to in regexes:
                text = re.sub(pat, to, text)
        return f"{m.group(1)}{e(text, quote=False)}</p>"

    return re.sub(r'(<div class="transcript-row"><time>[^<]*</time><p>)(.*?)</p>', repl, page)


def apply(path: Path) -> None:
    d = json.loads(path.read_text(encoding="utf-8"))
    missing = [k for k in REQUIRED if k not in d]
    if missing:
        sys.exit(f"{path}: 缺少字段 {missing}")
    empty = [k for k in ("slug", "description", "index_summary", "lead", "takeaway", "chapters", "svg")
             if not d.get(k)]
    if empty:
        sys.exit(f"{path}: 字段为空 {empty}")
    slug = d["slug"]
    page_path = DOCS / f"{slug}-图文实录.html"
    page = page_path.read_text(encoding="utf-8")

    page = re.sub(r'<meta name="description" content="[^"]*">',
                  f'<meta name="description" content="{e(d["description"])}">', page, count=1)
    if d.get("topic"):
        page = re.sub(r'(<span class="meta-tag tag-topic">)[^<]*(</span>)', rf'\g<1>{e(d["topic"])}\g<2>', page, count=1)
    toc = "\n".join(f'<a href="#ch{i}">{e(ch["title"])}</a>' for i, ch in enumerate(d["chapters"], 1))
    page = re.sub(r'(<nav class="toc"><h3>内容导航</h3>\n)[\s\S]*?(<a href="#transcript">)',
                  lambda m: f"{m.group(1)}{toc}\n{m.group(2)}", page, count=1)
    start = page.index('<div class="content-points">')
    end = page.index('<section class="transcript-section"')
    page = page[:start] + editorial(d) + page[end:]
    page = fix_transcript(page, d["transcript_fixes"])
    page = re.sub(r'<p class="transcript-note">.*?</p>',
                  f'<p class="transcript-note">{e(d["transcript_note"])}</p>', page, count=1)
    page_path.write_text(page, encoding="utf-8")

    tr_path = ROOT / "translations.json"
    tr = json.loads(tr_path.read_text(encoding="utf-8"))
    for ch in d["chapters"]:
        for _n, _t, zh, en in ch["shots"]:
            tr[zh] = en
    tr_path.write_text(json.dumps(tr, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    out = subprocess.run(["node", str(ROOT / "scripts" / "render-analysis-svg.mjs"), str(path)],
                         check=True, capture_output=True, text=True).stdout
    height = int(re.search(r"height=(\d+)", out).group(1))

    idx_path = DOCS / "index.json"
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    for item in idx:
        if item.get("slug") == slug:
            item["summary"] = d["index_summary"]
            item["tags"] = d["tags"]
            item["svg_height"] = height
    idx_path.write_text(json.dumps(idx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{slug}: html + svg(height={height}) + index + translations")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for arg in sys.argv[1:]:
        apply(Path(arg))
