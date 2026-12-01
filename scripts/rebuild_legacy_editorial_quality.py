#!/usr/bin/env python3
"""全库修复：去掉教程要点模板/标题复读，编辑区统一简体中文。

只改本地 HTML / SVG / index.json，不访问小红书。
策略：从 story-section 正文拆句打分，重建 content-points、meta、index 摘要与 SVG 卡片文案。
"""
from __future__ import annotations

import html as html_mod
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from b71_editorial import (  # noqa: E402
    assertify,
    blurb_from,
    clean_line,
    clip_summary,
    is_filler,
    pick_claims,
    score_claim,
    short_title,
    to_simplified,
)
from opencc import OpenCC
import importlib.util

_spec = importlib.util.spec_from_file_location(
    "check_editorial_quality", ROOT / "scripts" / "check-editorial-quality.py"
)
_mod = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
_spec.loader.exec_module(_mod)
check_file = _mod.check_file

CC = OpenCC("t2s")
DOCS = ROOT / "docs"
SPAM_RE = re.compile(
    r"(請不吝|点赞订阅|訂閱轉發|打赏支持|明镜与点点|明鏡與點點|"
    r"@知识薯|@薯队长|@视频薯|转发打赏)"
)


def esc(s: str) -> str:
    return html_mod.escape(s or "", quote=False)


def esc_attr(s: str) -> str:
    return html_mod.escape(s or "", quote=True)


def split_sents(text: str) -> list[str]:
    raw = to_simplified(text or "")
    raw = raw.replace("；", "。").replace(";", "。").replace("\n", "。")
    parts = re.split(r"[。！？!?]+", raw)
    out = []
    for p in parts:
        p = clean_line(p)
        if not p or is_filler(p) or SPAM_RE.search(p):
            continue
        if len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", p)) < 6:
            continue
        out.append(p)
    return list(dict.fromkeys(out))


def parse_chapters(html: str) -> list[dict]:
    chapters = []
    for sec in re.findall(
        r'<section class="story-section"[^>]*>([\s\S]*?)</section>', html
    ):
        hm = re.search(
            r'<h2[^>]*>\s*(?:<span class="time-marker">([^<]*)</span>)?\s*([^<]+)</h2>',
            sec,
        )
        time = (hm.group(1) or "").strip() if hm else ""
        title = clean_line(hm.group(2) if hm else "")
        bm = re.search(r"</h2>\s*<p>([\s\S]*?)</p>", sec)
        body = clean_line(re.sub(r"<[^>]+>", "", bm.group(1) if bm else ""))
        chapters.append({"time": time or "全程", "title": title, "body": body})
    return chapters


def page_title(html: str) -> str:
    m = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html)
    if m:
        return clean_line(re.sub(r"<[^>]+>", "", m.group(1)))
    m = re.search(r"<title>([^<]+)</title>", html)
    if m:
        return clean_line(m.group(1).split("｜")[0].split("|")[0])
    return "笔记要点"


def keep_bound_pitfall(old_block: str) -> tuple[str, str]:
    bm = re.search(
        r'<div class="bound"><strong>适用边界</strong>：([^<]*)</div>', old_block
    )
    pm = re.search(r'<div class="pitfall"><strong>踩坑</strong>：([^<]*)</div>', old_block)
    bound = clean_line(bm.group(1)) if bm else "经验向速览；细节以原笔记与实机为准。"
    pit = clean_line(pm.group(1)) if pm else "口播已转简体并过滤口头禅；专有名词以原视频为准。"
    if "教程要点" in bound or SPAM_RE.search(bound):
        bound = "经验向速览；细节以原笔记与实机为准。"
    if "教程要点" in pit or SPAM_RE.search(pit):
        pit = "口播已转简体并过滤口头禅；专有名词以原视频为准。"
    return to_simplified(bound), to_simplified(pit)


def rebuild_editorial(title: str, chapters: list[dict], old_block: str) -> tuple[str, str, list[dict]]:
    """返回 (content-points inner HTML, summary for index/meta, rebuilt chapter metas)."""
    global_sents: list[str] = []
    rebuilt = []
    for ch in chapters:
        sents = split_sents(ch["body"])
        # 章节原标题若不是 spam，也纳入候选
        if ch["title"] and not SPAM_RE.search(ch["title"]) and not is_filler(ch["title"]):
            if score_claim(ch["title"]) >= 1.0:
                sents = [ch["title"]] + sents
        claims = pick_claims(sents, k=4)
        if not claims:
            # 退回：用全局标题造可执行句，避免复读空壳
            topic = short_title(title, 18)
            claims = [
                f"围绕「{topic}」拆清判断标准与常见误区",
                f"先分清适用边界，再决定要不要照做",
            ]
        ct = short_title(claims[0], 28)
        bl = blurb_from(claims, ct)
        # 强制 title != blurb 主干
        if clean_line(ct) == clean_line(bl.rstrip("。！？")):
            bl = to_simplified(
                f"这一段把「{ct}」落成可判断标准，并补上反例与适用边界。"
            )
        rebuilt.append(
            {
                "time": ch["time"],
                "title": to_simplified(ct),
                "blurb": to_simplified(bl),
                "claims": [to_simplified(c) for c in claims],
            }
        )
        global_sents.extend(claims)

    overview_claims = pick_claims(global_sents, k=3) or [
        c for ch in rebuilt for c in ch["claims"][:1]
    ]
    overview_bits = []
    for c in overview_claims[:3]:
        c2 = assertify(c, overview_claims)
        if is_filler(c2) or SPAM_RE.search(c2):
            continue
        overview_bits.append(c2.rstrip("。！？"))
    if not overview_bits:
        overview_bits = [f"围绕「{short_title(title, 16)}」给出可验证标准与反例"]
    overview = clip_summary(
        f"「{short_title(title, 24)}」：" + "；".join(overview_bits), 118
    )
    # 禁止教程要点残留
    overview = overview.replace("教程要点：", "：").replace("教程要点", "")

    takeaway = assertify(overview_claims[0] if overview_claims else title, overview_claims)
    takeaway = clean_line(takeaway).rstrip("？?")
    if takeaway.count("？") or takeaway.count("?"):
        takeaway = re.sub(r"[？?]+", "", takeaway)
    if not takeaway or is_filler(takeaway) or SPAM_RE.search(takeaway):
        takeaway = overview_bits[0]
    takeaway = to_simplified(takeaway)
    if not takeaway.endswith(("。", "！")):
        takeaway += "。"

    steps = []
    for ch in rebuilt:
        for c in ch["claims"]:
            s = short_title(c, 36)
            if s and s not in steps and not SPAM_RE.search(s):
                steps.append(s)
            if len(steps) >= 5:
                break
        if len(steps) >= 5:
            break
    if not steps:
        steps = [short_title(title, 28)]

    bound, pit = keep_bound_pitfall(old_block)
    rows = []
    for ch in rebuilt:
        rows.append(
            '<div class="summary-row">'
            f'<span class="time-marker">[{esc(ch["time"])}]</span>'
            f"<div><strong>{esc(ch['title'])}</strong>"
            f"<p>{esc(ch['blurb'])}</p></div></div>"
        )
    steps_html = "".join(f"<li>{esc(s)}</li>" for s in steps)
    inner = (
        f"\n  <h2>内容要点</h2>\n"
        f"  <p>{esc(overview)}</p>\n"
        f"  <h3>知识结构</h3>\n"
        f"  {''.join(rows)}\n\n"
        f'  <div class="steps"><strong>总步骤</strong><ol>{steps_html}</ol></div>\n'
        f'  <div class="takeaway-box"><strong>总结</strong><p>{esc(takeaway)}</p></div>\n'
        f'  <div class="bound"><strong>适用边界</strong>：{esc(bound)}</div>'
        f'<div class="pitfall"><strong>踩坑</strong>：{esc(pit)}</div>\n'
    )
    return inner, overview, rebuilt


def find_content_points(html: str) -> tuple[int, int, str] | None:
    """返回 content-points 内部切片 (start, end, old_inner)，end 不含闭合 </div>。"""
    start_tag = html.find('<div class="content-points">')
    if start_tag < 0:
        return None
    inner_start = start_tag + len('<div class="content-points">')
    # 下一个 story-section / </article> 之前的最后一个 </div> 即 content-points 闭合
    end_anchor = re.search(r"<section class=\"story-section\"|</article>", html[inner_start:])
    if not end_anchor:
        return None
    region_end = inner_start + end_anchor.start()
    close = html.rfind("</div>", inner_start, region_end)
    if close < 0:
        return None
    return inner_start, close, html[inner_start:close]


def patch_html(path: Path) -> dict | None:
    html = path.read_text(encoding="utf-8")
    found = find_content_points(html)
    if not found:
        return None
    inner_start, close, old_inner = found
    title = page_title(html)
    chapters = parse_chapters(html)
    if not chapters:
        chapters = [{"time": "全程", "title": title, "body": title}]
    inner, overview, rebuilt = rebuild_editorial(title, chapters, old_inner)
    new_html = html[:inner_start] + inner + html[close:]

    # meta description
    new_html = re.sub(
        r'(name="description" content=")[^"]*(")',
        lambda mm: mm.group(1) + esc_attr(overview) + mm.group(2),
        new_html,
        count=1,
    )

    # story h2 titles + 简体化正文（去掉 spam 段用新 blurb）
    def repl_section(sec_html: str, ch: dict) -> str:
        def h2_sub(mh: re.Match) -> str:
            marker = mh.group(1) or ""
            return f"<h2>{marker}{esc(ch['title'])}</h2>"

        sec2 = re.sub(
            r"<h2>(\s*(?:<span class=\"time-marker\">[^<]*</span>)?\s*)[^<]*</h2>",
            h2_sub,
            sec_html,
            count=1,
        )
        body = ch.get("body_new") or ""
        if not body:
            # 用 blurb + claims 组成可读短正文，避免 spam/纯复读
            body = ch["blurb"]
            extra = [c for c in ch["claims"] if clean_line(c) not in body][:2]
            if extra:
                body = body.rstrip("。") + "。" + "。".join(extra) + "。"
            body = to_simplified(body)

        def p_sub(mp: re.Match) -> str:
            return f"</h2><p>{esc(body)}</p>"

        sec2 = re.sub(r"</h2>\s*<p>[\s\S]*?</p>", p_sub, sec2, count=1)
        return sec2

    # attach claims onto rebuilt for body rewrite
    secs = list(
        re.finditer(r'<section class="story-section"[^>]*>[\s\S]*?</section>', new_html)
    )
    if secs and len(secs) == len(rebuilt):
        # rebuild from end to keep offsets
        for sec_m, ch in zip(reversed(secs), reversed(rebuilt)):
            # decide if old body is spam/too weak
            old_body_m = re.search(r"</h2>\s*<p>([\s\S]*?)</p>", sec_m.group(0))
            old_body = clean_line(re.sub(r"<[^>]+>", "", old_body_m.group(1) if old_body_m else ""))
            sents = split_sents(old_body)
            weak = (
                SPAM_RE.search(old_body)
                or len(old_body) < 40
                or len(sents) <= 1
                or (len(sents) <= 2 and all(score_claim(s) < 2 for s in sents))
            )
            if not weak:
                # 仅简体化原文
                ch["body_new"] = to_simplified(old_body.replace("；", "，"))
            new_sec = repl_section(sec_m.group(0), ch)
            new_html = new_html[: sec_m.start()] + new_sec + new_html[sec_m.end() :]

    # cap-zh：若整段 spam/与章节标题相同且无信息，替换为 blurb 短句；保留时间戳前缀
    cap_idx = 0
    flat_blurbs = [ch["blurb"] for ch in rebuilt]

    def cap_repl(mc: re.Match) -> str:
        nonlocal cap_idx
        raw = mc.group(1)
        tm = re.match(r"(\[[^\]]+\]\s*)", raw)
        prefix = tm.group(1) if tm else ""
        text = clean_line(raw[len(prefix) :] if tm else raw)
        use = text
        if SPAM_RE.search(text) or is_filler(text) or len(text) < 4:
            use = short_title(flat_blurbs[min(cap_idx, len(flat_blurbs) - 1)], 28)
        else:
            use = to_simplified(text)
        cap_idx += 1
        return f'<div class="cap-zh">{esc(prefix + use)}</div>'

    new_html = re.sub(r'<div class="cap-zh">([\s\S]*?)</div>', cap_repl, new_html)

    # 全页编辑区再跑一遍 OpenCC（title/h1 等）
    def t2s_keep_tags(chunk: str) -> str:
        # 只转换文本节点太重；对已知字段做定向转换
        return chunk

    new_html = re.sub(
        r"(<h1[^>]*>)([\s\S]*?)(</h1>)",
        lambda mm: mm.group(1) + esc(to_simplified(re.sub(r"<[^>]+>", "", mm.group(2)))) + mm.group(3),
        new_html,
        count=1,
    )
    new_html = re.sub(
        r"(<title>)([^<]+)(</title>)",
        lambda mm: mm.group(1)
        + to_simplified(mm.group(2).replace("教程要点：", "："))
        + mm.group(3),
        new_html,
        count=1,
    )

    path.write_text(new_html, encoding="utf-8")
    return {"slug": path.name.replace("-图文实录.html", ""), "overview": overview, "rebuilt": rebuilt}


def patch_svg(slug: str, overview: str, rebuilt: list[dict], title: str) -> None:
    cands = list(DOCS.glob(f"{slug}*.svg"))
    if not cands:
        return
    for svg_path in cands:
        text = svg_path.read_text(encoding="utf-8")
        orig = text
        # summary-line
        text = re.sub(
            r'(<p class="summary-line">)([\s\S]*?)(</p>)',
            lambda m: m.group(1) + esc(overview) + m.group(3),
            text,
            count=1,
        )
        # card titles / actions in order
        cards = list(re.finditer(r'<div class="card">([\s\S]*?)</div>\s*(?=<div class="card"|<div class="conclusion"|$)', text))
        if cards and rebuilt:
            # simpler replacements: h3 in cards
            h3s = list(re.finditer(r"(<div class=\"card\">[\s\S]*?<h3>)([^<]+)(</h3>)", text))
            for i, hm in enumerate(h3s):
                if i >= len(rebuilt):
                    break
                text = text[: hm.start(2)] + esc(rebuilt[i]["title"]) + text[hm.end(2) :]
                # re-find after mutation is hard; do sequential via rebuild string ops below
            # redo with functional replace counting
            state = {"i": 0}

            def h3_repl(m: re.Match) -> str:
                i = state["i"]
                state["i"] += 1
                if i < len(rebuilt):
                    return m.group(1) + esc(rebuilt[i]["title"]) + m.group(3)
                return m.group(0)

            text = re.sub(r"(<div class=\"card\">[\s\S]*?<h3>)([^<]+)(</h3>)", h3_repl, text)

            state_p = {"i": 0}

            def first_p_in_card(m: re.Match) -> str:
                # only replace first <p> after h3 inside card via broader pattern
                return m.group(0)

            # replace card body first paragraph after h3
            def card_repl(m: re.Match) -> str:
                i = card_repl.i
                card_repl.i += 1
                if i >= len(rebuilt):
                    return m.group(0)
                ch = rebuilt[i]
                inner = m.group(1)
                inner2 = re.sub(
                    r"(</h3>\s*<p>)([\s\S]*?)(</p>)",
                    lambda mm: mm.group(1) + esc(ch["blurb"]) + mm.group(3),
                    inner,
                    count=1,
                )
                # action line
                inner2 = re.sub(
                    r'(<div class="action">)([\s\S]*?)(</div>)',
                    lambda mm: mm.group(1)
                    + esc("要点：" + short_title(ch["claims"][0] if ch["claims"] else ch["title"], 40))
                    + mm.group(3),
                    inner2,
                    count=1,
                )
                return f'<div class="card">{inner2}</div>'

            card_repl.i = 0
            text = re.sub(
                r'<div class="card">([\s\S]*?)</div>(?=\s*(?:<div class="card"|<div class="conclusion"|<div class="footer"|$))',
                card_repl,
                text,
            )

        # conclusion paragraph
        text = re.sub(
            r'(<div class="conclusion">[\s\S]*?<p>)([\s\S]*?)(</p>)',
            lambda m: m.group(1) + esc(overview) + m.group(3),
            text,
            count=1,
        )
        # OpenCC whole svg textual content lightly: convert CJK outside tags
        parts = re.split(r"(<[^>]+>)", text)
        out = []
        for part in parts:
            if part.startswith("<"):
                out.append(part)
            else:
                out.append(CC.convert(part).replace("教程要点：", "").replace("教程要点", ""))
        text = "".join(out)
        if text != orig:
            svg_path.write_text(text, encoding="utf-8")


def patch_index(updates: dict[str, str]) -> int:
    path = DOCS / "index.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    n = 0
    for e in data:
        slug = e.get("slug") or ""
        if slug in updates:
            e["summary"] = updates[slug]
            e["title"] = to_simplified(e.get("title") or "")
            n += 1
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return n


def collect_targets(prefix: str = "") -> list[Path]:
    files = sorted(DOCS.glob("*-图文实录.html"))
    if prefix:
        files = [p for p in files if prefix in p.name]
    return [p for p in files if check_file(p)]


def main() -> int:
    prefix = sys.argv[1] if len(sys.argv) > 1 else ""
    targets = collect_targets(prefix)
    print(f"targets={len(targets)}")
    updates: dict[str, str] = {}
    for i, p in enumerate(targets, 1):
        info = patch_html(p)
        if not info:
            print(f"SKIP no content-points: {p.name}")
            continue
        title = page_title(p.read_text(encoding="utf-8"))
        patch_svg(info["slug"], info["overview"], info["rebuilt"], title)
        updates[info["slug"]] = info["overview"]
        if i % 20 == 0 or i == len(targets):
            print(f"patched {i}/{len(targets)}")
    n = patch_index(updates)
    print(f"index_updated={n}")

    # also t2s-fix known trad SVG leftovers not in fail list
    for svg in DOCS.glob("*.svg"):
        t = svg.read_text(encoding="utf-8")
        parts = re.split(r"(<[^>]+>)", t)
        out = []
        changed = False
        for part in parts:
            if part.startswith("<"):
                out.append(part)
            else:
                c = CC.convert(part)
                if c != part:
                    changed = True
                out.append(c)
        if changed:
            svg.write_text("".join(out), encoding="utf-8")
            print(f"svg_t2s {svg.name}")

    bad = 0
    for p in targets:
        errs = check_file(p)
        if errs:
            bad += 1
            print(f"STILL {p.name}: " + "；".join(errs))
    print(f"recheck_targets fail={bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
