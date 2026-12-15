#!/usr/bin/env python3
"""发布前门禁：简体中文 + 禁止口水话/标题复读总结 + 禁止转录拼贴冒充编辑正文。

用法：
  python3 scripts/check-editorial-quality.py              # 检查全部 *-图文实录.html 与 index.json 摘要
  python3 scripts/check-editorial-quality.py b71-         # 只检查前缀
  python3 scripts/check-editorial-quality.py --report     # 打印每篇自写占比等指标（不影响退出码）
退出码：有违规为 1。scripts/editorial-baseline.txt 里登记的历史存量只告警不阻断，该名单只许减少。

转录拼贴检测以页面自带的完整转录（.transcript-row）与图注为对照：编辑区里逐字出现在转录/图注中的
分句、以及「」引号内的原话都不算作者自写。
"""
from __future__ import annotations

import html as htmllib
import json
import re
import sys
from pathlib import Path

from opencc import OpenCC

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
BASELINE = ROOT / "scripts" / "editorial-baseline.txt"
CC = OpenCC("t2s")

FILLER = re.compile(
    r"(我之前说过一个观点|我不知道大家还记不记得|教程要点：|"
    r"先把问题收成标准：|视频围绕相关技巧展开|先明确标准：)"
)
# 2026-12 b72 批次的拼装模板残留：脚本把字幕/口播原句塞进固定句式冒充章节叙述
TEMPLATE = re.compile(
    r"(画面上先后出现|同一时段口播说到|画面句子和口播分开保留|避免把听写误差写成画面原句|"
    r"短视频观点整理。字幕和口播不一致时|这一段没有读到可确认的|听不清或识别不稳的句子没有改写)"
)
MIN_OWN_RATIO = 0.4   # 编辑区自写 CJK 字数占比下限
MIN_OWN_CHARS = 150   # 编辑区自写 CJK 字数下限
COPY_CLAUSE = 6       # 逐字出现在转录中、至少这么多 CJK 字的分句算照抄


def cjk(s: str) -> str:
    return "".join(re.findall(r"[\u4e00-\u9fff]", s))


def text_of(fragment: str) -> str:
    fragment = re.sub(r"<(script|style)[\s\S]*?</\1>", "", fragment)
    return htmllib.unescape(re.sub(r"<[^>]+>", "\n", fragment))


def split_page(html: str) -> tuple[str, list[str], list[str]]:
    """返回（编辑区 HTML，转录行，图注行）。编辑区 = 正文去掉完整转录与图注。"""
    body = html.split('<section class="transcript-section"', 1)[0]
    rows = [CC.convert(text_of(r).strip()) for r in re.findall(r'class="transcript-row"[^>]*>[\s\S]*?<p>([\s\S]*?)</p>', html)]
    caps = [text_of(c).strip() for c in re.findall(r"<figcaption[^>]*>([\s\S]*?)</figcaption>", body)]
    body = re.sub(r"<figcaption[\s\S]*?</figcaption>", "", body)
    body = re.sub(r"<(header|nav)[\s\S]*?</\1>", "", body)
    body = re.sub(r'<div class="(?:meta-row|toc)"[\s\S]*?</div>', "", body)
    return body, rows, caps


def own_text_stats(text: str, corpus: str) -> tuple[int, int]:
    """返回（编辑区 CJK 总字数，自写 CJK 字数）。"""
    total = len(cjk(text))
    stripped = re.sub(r"「[^」]*」|“[^”]*”|\"[^\"]*\"", "", text)
    own = 0
    for clause in re.split(r"[。；！？\n，、：:,;!?]", stripped):
        c = cjk(clause)
        if not c:
            continue
        if len(c) >= COPY_CLAUSE and c in corpus:
            continue
        own += len(c)
    return total, own


def is_copied(line: str, corpus: str) -> bool:
    c = cjk(re.sub(r"「[^」]*」", "", line))
    if len(c) < COPY_CLAUSE:
        return False
    pieces = [cjk(p) for p in re.split(r"[。；！？，、：:,;!?\s]", line) if len(cjk(p)) >= 4]
    if not pieces:
        return c in corpus
    copied = sum(len(p) for p in pieces if p in corpus)
    return copied >= 0.7 * sum(len(p) for p in pieces)


def equal_slices(html: str) -> bool:
    spans = []
    for a, b in re.findall(r"\[?(\d{1,2}:\d{2})\s*[–-]\s*(\d{1,2}:\d{2})\]?", html.split('<section class="transcript-section"', 1)[0]):
        to_s = lambda t: int(t.split(":")[0]) * 60 + int(t.split(":")[1])
        spans.append((to_s(a), to_s(b)))
    spans = list(dict.fromkeys(spans))
    if len(spans) < 3:
        return False
    lens = [b - a for a, b in spans]
    contiguous = all(spans[i][1] == spans[i + 1][0] for i in range(len(spans) - 1))
    return contiguous and max(lens) - min(lens) <= 1 and spans[-1][1] >= 60


def check_file(path: Path, summary: str | None) -> tuple[list[str], dict]:
    html = path.read_text(encoding="utf-8")
    body, rows, caps = split_page(html)
    ed_match = re.search(r'<div class="content-points">([\s\S]*?)(?:<section class="story-section"|</article>)', html)
    ed = ed_match.group(1) if ed_match else ""
    errs = []
    if CC.convert(ed) != ed:
        diff = sum(1 for a, b in zip(ed, CC.convert(ed)) if a != b)
        if diff >= 3:
            errs.append(f"繁体/异体残留 ~{diff} 处")
    if "教程要点：" in ed:
        errs.append("摘要疑似口播串联（教程要点模板）")
    if FILLER.search(ed):
        errs.append("含口头禅/空壳句")
    if TEMPLATE.search(body):
        errs.append("含拼装模板句（画面上先后出现/口播说到…）")
    pairs = re.findall(r"<strong>([^<]+)</strong>\s*<p>([^<]*)</p>", ed)
    same = sum(1 for a, b in pairs if a.strip() == b.strip() and a.strip() != "总结")
    if same >= 2:
        errs.append(f"知识结构标题与正文复读 {same} 处")

    corpus = cjk("".join(rows) + "".join(caps))
    text = text_of(body)
    total, own = own_text_stats(text, corpus) if corpus else (len(cjk(text)), len(cjk(text)))
    ratio = own / total if total else 0
    stats = {"total": total, "own": own, "ratio": round(ratio, 2)}
    if rows and (ratio < MIN_OWN_RATIO or own < MIN_OWN_CHARS):
        errs.append(f"正文多为转录/字幕拼贴（自写 {own} 字，占 {ratio:.0%}）")

    titles = [text_of(t).strip() for t in re.findall(r"<h[23][^>]*>([\s\S]*?)</h[23]>", body)]
    titles += [t.strip() for t, _ in pairs]
    uniq = [t for t in dict.fromkeys(titles) if t and t not in ("总结", "内容要点")]
    copied_titles = [t for t in uniq if is_copied(t, corpus)]
    if len(copied_titles) >= 3 and len(copied_titles) >= 0.5 * len(uniq):
        errs.append(f"章节标题多半直接取转录/字幕原句（{len(copied_titles)}/{len(uniq)}）")

    take = re.search(r'<div class="takeaway-box"><strong>总结</strong><p>(.*?)</p>', html, re.S)
    if take:
        t = text_of(take.group(1)).strip()
        if t.count("？") >= 2:
            errs.append("总结句问号过多，缺少判断")
        if t in titles or is_copied(t, corpus):
            errs.append("总结直接照搬章节标题或转录原句")
    if equal_slices(html):
        errs.append("章节按时长机械等分，没有按内容脉络划分")

    if summary is not None:
        if re.match(r"^「[^」]+」：", summary):
            errs.append("index 摘要是「标题」：原帖文案拼接")
        elif is_copied(summary, corpus):
            errs.append("index 摘要由转录/字幕原句拼成")
    return errs, stats


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    report = "--report" in sys.argv
    prefix = args[0] if args else ""
    summaries = {}
    for item in json.loads((DOCS / "index.json").read_text(encoding="utf-8")):
        html_name = (item.get("outputs") or {}).get("html")
        if html_name and item.get("platform") != "personal":
            summaries[html_name] = item.get("summary") or ""
    baseline = set()
    if BASELINE.exists():
        baseline = {l.strip() for l in BASELINE.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")}

    files = sorted(DOCS.glob("*-图文实录.html"))
    if prefix:
        files = [p for p in files if prefix in p.name]
    bad = known = 0
    for p in files:
        errs, stats = check_file(p, summaries.get(p.name))
        slug = p.name.replace("-图文实录.html", "")
        if report:
            print(f"{slug}\town={stats['own']}\tratio={stats['ratio']}")
        if not errs:
            continue
        if slug in baseline:
            known += 1
            continue
        bad += 1
        print(f"FAIL {p.name}: " + "；".join(errs))
    print(f"checked={len(files)} fail={bad} baseline_known={known}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
