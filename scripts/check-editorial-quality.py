#!/usr/bin/env python3
"""发布前门禁：简体中文 + 禁止口水话/标题复读总结。

用法：
  python3 scripts/check-editorial-quality.py              # 检查全部 *-图文实录.html
  python3 scripts/check-editorial-quality.py b71-         # 只检查前缀
退出码：有违规为 1。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from opencc import OpenCC

ROOT = Path(__file__).resolve().parents[1]
CC = OpenCC("t2s")

FILLER = re.compile(
    r"(我之前说过一个观点|我不知道大家还记不记得|教程要点：|"
    r"先把问题收成标准：|视频围绕相关技巧展开|先明确标准：)"
)


def editorial_block(html: str) -> str:
    m = re.search(
        r'<div class="content-points">([\s\S]*?)(?:<section class="story-section"|</article>)',
        html,
    )
    return m.group(1) if m else ""


def check_file(path: Path) -> list[str]:
    html = path.read_text(encoding="utf-8")
    ed = editorial_block(html)
    errs = []
    # 繁体：编辑区 OpenCC 后应不变
    if CC.convert(ed) != ed:
        # 允许少量专名差异：统计 CJK 变更
        diff = sum(1 for a, b in zip(ed, CC.convert(ed)) if a != b)
        if diff >= 3:
            errs.append(f"繁体/异体残留 ~{diff} 处")
    if "教程要点：" in ed:
        errs.append("摘要疑似口播串联（教程要点模板）")
    if FILLER.search(ed):
        errs.append("含口头禅/空壳句")
    rows = re.findall(r"<strong>([^<]+)</strong>\s*<p>([^<]*)</p>", ed)
    same = sum(1 for a, b in rows if a.strip() == b.strip() and a.strip() != "总结")
    if same >= 2:
        errs.append(f"知识结构标题与正文复读 {same} 处")
    # 总结区不应是问句堆砌
    take = re.search(
        r'<div class="takeaway-box"><strong>总结</strong><p>(.*?)</p>', html, re.S
    )
    if take and take.group(1).count("？") >= 2:
        errs.append("总结句问号过多，缺少判断")
    return errs


def main() -> int:
    prefix = sys.argv[1] if len(sys.argv) > 1 else ""
    files = sorted(ROOT.joinpath("docs").glob("*-图文实录.html"))
    if prefix:
        files = [p for p in files if prefix in p.name]
    bad = 0
    for p in files:
        errs = check_file(p)
        if errs:
            bad += 1
            print(f"FAIL {p.name}: " + "；".join(errs))
    print(f"checked={len(files)} fail={bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
