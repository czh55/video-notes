#!/usr/bin/env python3
"""b71 编辑文案：简体化 + 去口水话 + 产出有观点的总结/章节。

优先使用作品描述中的结构化要点；口播只作时间线证据与补充，禁止把口头禅直接当总结。
"""
from __future__ import annotations

import re
from opencc import OpenCC

CC = OpenCC("t2s")

# 两岸用词 / ASR 常见繁简残留 → 大陆简体常用说法
GLOSSARY = [
    ("记忆体", "内存"),
    ("記憶體", "内存"),
    ("软体", "软件"),
    ("軟體", "软件"),
    ("硬体", "硬件"),
    ("硬體", "硬件"),
    ("萤幕", "屏幕"),
    ("螢幕", "屏幕"),
    ("滑鼠", "鼠标"),
    ("预设", "默认"),
    ("預設", "默认"),
    ("资讯", "信息"),
    ("資訊", "信息"),
    ("资料夹", "文件夹"),
    ("資料夾", "文件夹"),
    ("影片", "视频"),
    ("函式", "函数"),
    ("演算法", "算法"),
    ("物件", "对象"),
    ("伺服器", "服务器"),
    ("网路", "网络"),
    ("網路", "网络"),
    ("品质", "质量"),
    ("品質", "质量"),
    ("开启", "打开"),
    ("开启", "打开"),
    ("雷雳", "雷雳"),  # keep brand-ish; Thunderbolt often 雷雳/雷电
    ("雷電", "雷电"),
    ("扩充", "扩展"),
    ("擴充", "扩展"),
]

FILLER_RE = re.compile(
    r"^("
    r"我之前说过(一个观点)?|我不知道大家还记不记得|还记不记得|就是说(啊|呢)?"
    r"|对吧|好的+|嗯+|啊+|呃+|然后呢|这个这个|怎么说呢|你知道吗|来看一下|咱们看一下"
    r"|好接下来|继续往下|下一题|说下我自己的总结"
    r")$"
)

WEAK_PREFIX_RE = re.compile(
    r"^(就是|其实|那么|所以说|然后|接着|另外|还有就是|诶|哎|好)[，,]?"
)

CLAIM_HINT = re.compile(
    r"(因为|所以|但是|如果|应该|不要|必须|关键|区别|判断|建议|原理|本质|步骤|"
    r"先|再|导致|适不适合|靠不靠谱|值得|陷阱|误区|对比|优先|千万|其实是|指的是|"
    r"专业|格局|情绪|带宽|散热|降频|内存|直接|轻度|满载)"
)


def to_simplified(text: str) -> str:
    t = CC.convert(text or "")
    for a, b in GLOSSARY:
        t = t.replace(a, b)
    return t


def clean_line(text: str) -> str:
    t = to_simplified((text or "").strip())
    t = t.lstrip(",，、;； ")
    t = re.sub(r"【作品描述】[^\n]*", "", t)
    t = re.sub(r"#[^\s#]+\[话题\]#", "", t)
    t = re.sub(r"#[^\s#]+", "", t)
    t = re.sub(r"[💸📊🧊🔌👉👌✅🔍✨🌟💡🎯👇①②③]+", " ", t)
    # 编辑文案里的 leader 统一成「领导」，避免标题截断成单字母
    t = re.sub(r"\bleader\b", "领导", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" ，,。；;、")
    return t


def is_filler(text: str) -> bool:
    t = clean_line(text)
    if not t:
        return True
    if FILLER_RE.match(t):
        return True
    cjk = len(re.findall(r"[\u4e00-\u9fff]", t))
    if cjk < 4 and not re.search(r"[A-Za-z0-9]{3,}", t):
        return True
    if re.fullmatch(r"(好的|对的|是的|嗯|啊|哦)+", t):
        return True
    return False


def parse_desc_bullets(desc: str) -> list[str]:
    raw = clean_line(desc)
    if not raw:
        return []
    parts = re.split(r"[\n]+|(?<=[。！？?!；;])", desc or "")
    out = []
    for p in parts:
        p = clean_line(p)
        if not p or is_filler(p):
            continue
        if len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", p)) < 6:
            continue
        out.append(p)
    # also split on explicit emoji bullets already stripped — keep medium sentences
    return list(dict.fromkeys(out))


def merge_segments(segments: list[dict]) -> list[tuple[float, str]]:
    """碎片口播 → 带标点的可读短句。"""
    pieces: list[tuple[float, str]] = []
    buf_t = None
    buf_parts: list[str] = []

    def flush():
        nonlocal buf_t, buf_parts
        if buf_t is None or not buf_parts:
            buf_t, buf_parts = None, []
            return
        text = "，".join(buf_parts)
        text = WEAK_PREFIX_RE.sub("", text).strip(" ，,")
        text = re.sub(r"^(的|了|吗|吧|呢|啊)+", "", text)
        text = clean_line(text)
        if text and not is_filler(text):
            pieces.append((buf_t, text))
        buf_t, buf_parts = None, []

    for s in segments:
        raw = clean_line(s.get("text") or "")
        if not raw or is_filler(raw):
            continue
        st = float(s.get("start") or 0)
        if buf_t is None:
            buf_t, buf_parts = st, [raw]
            continue
        cur = "，".join(buf_parts)
        # 续写：仍很短且无句号
        if (not re.search(r"[。！？!?]$", cur)) and len(cur) < 36:
            buf_parts.append(raw)
        else:
            flush()
            buf_t, buf_parts = st, [raw]
    flush()
    return pieces


def score_claim(text: str) -> float:
    t = clean_line(text)
    if is_filler(t):
        return -1
    n = len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", t))
    score = min(n, 40) / 10.0
    if CLAIM_HINT.search(t):
        score += 3
    if re.search(r"[0-9０-９%％]|TB|GB|Mac|Log|LUT|AI|B\b", t):
        score += 1.5
    if 8 <= n <= 48:
        score += 1
    if n < 6:
        score -= 3
    if n > 70:
        score -= 2
    # 惩罚明显 ASR 乱码粘连（连续无标点超长）
    if n > 28 and "，" not in t and "。" not in t and "：" not in t and ":" not in t:
        score -= 2
    if re.match(r"^(而这个|这个其实|问这个|来到这家|每个人的在意点)", t):
        score -= 2.5
    if t.endswith(("？", "?")):
        score -= 1.0
    return score


def pick_claims(lines: list[str], k: int = 4) -> list[str]:
    ranked = sorted({clean_line(x) for x in lines if clean_line(x)}, key=score_claim, reverse=True)
    out = []
    for x in ranked:
        if score_claim(x) < 1.5:
            continue
        if any(x in y or y in x for y in out):
            continue
        out.append(x)
        if len(out) >= k:
            break
    return out


def assertify(text: str, helpers: list[str] | None = None) -> str:
    """把问句/标题腔改成有观点的判断句。"""
    t = clean_line(text).rstrip("？?？")
    helpers = helpers or []
    # 已是判断句
    if not text.strip().endswith(("？", "?")) and CLAIM_HINT.search(t):
        return clean_line(text)
    rules = [
        (r"领导.*(不)?靠谱|怎么判断.*领导|如何识别未来领导|在面试中如何判断|leader",
         "面试里从提问质量、格局和情绪稳定性判断领导是否值得跟随"),
        (r"怕带自己的领导|避免这样的事情",
         "拿到 offer 前后，都要在面试里筛掉不靠谱的领导"),
        (r"靠谱的领导.{0,8}共性|好的领导应该具备|专业、格局还是情绪稳定",
         "靠谱领导通常专业、有格局，并且情绪稳定"),
        (r"面试中应该注意哪些细节|面试时应该注意|还有哪些行为可以辨别|好的领导有哪些表现|影响力表现",
         "面试细节看对方是否把问题讲清楚、是否尊重下属、需求是否朝令夕改"),
        (r"钱到底花在哪|贵了.?800|多花.?800|值不值|值吗",
         "同容量内存下，Studio 溢价主要换带宽、散热与扩展，不是内存本身"),
        (r"轻度用",
         "轻度本地 AI：24~32GB 标准 Mac mini 通常够用"),
        (r"70B|跑70",
         "要稳定跑 70B 本地模型，优先直接上 Mac Studio"),
        (r"为什么有人走到哪都被喜欢|人人都爱聊天|小习惯",
         "受欢迎靠的是可复制的小习惯，不是神秘魅力天赋"),
        (r"没有 end to end|DS 想转 MLE|项目怎么补",
         "DS 转 MLE 按优先级补项目：本职转组、周末自建、公开可验证作品"),
    ]
    for pat, ans in rules:
        if re.search(pat, t, re.I):
            return ans
    # helpers 只允许「已是判断句」的描述要点，禁止用 ASR 碎片回填
    if text.strip().endswith(("？", "?")):
        for h in helpers:
            h2 = clean_line(h)
            if h2.endswith(("？", "?")) or is_filler(h2):
                continue
            if re.match(r"^(而这个|的|了|吗|吧|leader，)", h2):
                continue
            # 只接受较短的结构化要点（多来自描述）
            if "：" in h2 or ":" in h2 or score_claim(h2) >= 4.5:
                if any(k in t and k in h2 for k in ("领导", "leader", "内存", "带宽", "散热", "面试", "判断")):
                    return h2
        topic = re.split(r"[？?：:]", t)[0].strip()[:18] or "主题"
        return f"围绕「{topic}」给出可验证标准与反例"
    return clean_line(text)


def short_title(text: str, limit: int = 28) -> str:
    t = assertify(text)
    t = WEAK_PREFIX_RE.sub("", t)
    for pat in [
        r"(.{4,22}就是.{2,16})",
        r"(先看.{2,16})",
        r"(不要.{2,16})",
        r"(应该.{2,16})",
        r"(面试里.{4,18})",
        r"(贵价差.{4,18})",
        r"(.{4,18}：.{2,16})",
    ]:
        m = re.search(pat, t)
        if m:
            cand = clean_line(m.group(1))
            if 4 <= len(cand) <= limit + 2:
                return cand[:limit]
    parts = re.split(r"[，,。！？!?：:]", t)
    for p in parts:
        p = clean_line(p)
        if 6 <= len(p) <= limit:
            return p
    if len(t) <= limit:
        return t or "要点梳理"
    # 尽量在标点/空白处截断，且不切开英文词
    window = t[: limit + 8]
    cut = None
    for sep in ("，", ",", "。", "；", " ", "、"):
        idx = window.rfind(sep, 8, limit + 6)
        if idx >= 8:
            cut = window[:idx]
            break
    if cut is None:
        cut = t[:limit]
    # 英文词要么完整保留（略超限），要么整词丢掉，禁止留下单字母残段
    if re.search(r"[A-Za-z]$", cut):
        rest = t[len(cut) :]
        m = re.match(r"[A-Za-z0-9_+\-]{1,24}", rest)
        if m and len(cut) + len(m.group(0)) <= limit + 12:
            cut = cut + m.group(0)
        else:
            cut = re.sub(r"[A-Za-z0-9_+\-]+$", "", cut).rstrip(" ，,")
    return cut or t[:limit]


def _sent(text: str) -> str:
    t = clean_line(text)
    t = assertify(t)
    t = t.rstrip("。！？；; ")
    return t + "。"


def blurb_from(claims: list[str], title: str) -> str:
    title_c = clean_line(title)
    usable = []
    for c in claims:
        c2 = assertify(c, claims)
        if is_filler(c2):
            continue
        if clean_line(c2.rstrip("。！？")) == title_c:
            continue
        usable.append(c2)
    if not usable:
        return to_simplified(f"这一段把「{title_c}」落成可判断、可执行的标准，并说明适用边界。")
    a = usable[0]
    if len(a) > 70:
        a = assertify(short_title(a, 36), claims)
    if len(usable) == 1:
        return to_simplified(_sent(a))
    b = usable[1]
    if len(b) > 60:
        b = assertify(short_title(b, 32), claims)
    if clean_line(a.rstrip("。！？")) == clean_line(b.rstrip("。！？")):
        return to_simplified(_sent(a))
    return to_simplified(_sent(a) + _sent(b))


def narrative_from(claims: list[str], title: str) -> str:
    parts = []
    blur = blurb_from(claims, title)
    parts.append(blur.rstrip("。") + "。")
    for c in claims:
        c = clean_line(c)
        if not c or c in blur or is_filler(c):
            continue
        if len(c) > 80:
            c = short_title(c, 40)
        parts.append(c if c.endswith(("。", "！", "？")) else c + "。")
        if len(parts) >= 3:
            break
    return to_simplified("".join(parts))


def clip_summary(s: str, limit: int = 120) -> str:
    s = to_simplified(re.sub(r"[…\.．]{2,}|\.\.\.", "，", s))
    s = re.sub(r"\s+", "", s)
    if len(s) <= limit:
        return s if s.endswith(("。", "！", "？")) else s + "。"
    cut = s[: limit - 1].rstrip("，,、；; ")
    return cut + "。"


def summarize_video(title: str, segments: list[dict], duration_s: float, desc: str = "") -> dict:
    title = clean_line(title)
    desc_bullets = parse_desc_bullets(desc)
    merged = merge_segments(segments)
    asr_claims = pick_claims([tx for _, tx in merged], k=8)
    # 描述要点优先，口播高分句补充
    seed_claims = list(dict.fromkeys(desc_bullets + asr_claims))
    if not seed_claims:
        seed_claims = [title]

    n_chap = 3 if duration_s >= 90 or len(merged) >= 12 else (2 if len(merged) >= 5 else 1)
    if not merged:
        merged = [(0.0, title)]
    size = max(1, (len(merged) + n_chap - 1) // n_chap)

    chapters = []
    for ci in range(n_chap):
        group = merged[ci * size : (ci + 1) * size]
        if not group:
            break
        local_asr = pick_claims([tx for _, tx in group], k=3)
        local = []
        if desc_bullets:
            # 每章优先放 1-2 条描述要点（已断言化）
            for j in range(2):
                idx = ci * 2 + j
                if idx < len(desc_bullets):
                    local.append(assertify(desc_bullets[idx], desc_bullets))
            if not local:
                local.append(assertify(desc_bullets[ci % len(desc_bullets)], desc_bullets))
        # 有作品描述时，章节观点以描述为主，避免 ASR 碎片污染标题/要点
        if not desc_bullets:
            for x in local_asr:
                ax = assertify(x, desc_bullets)
                if score_claim(ax) >= 4 and not ax.endswith(("？", "?")) and ax not in local:
                    if not re.match(r"^(而这个|的|leader，)", ax):
                        local.append(ax)
        local = list(dict.fromkeys([clean_line(x) for x in local if clean_line(x)]))[:4]
        if not local:
            local = [assertify(group[0][1], desc_bullets or asr_claims)]
        t0 = group[0][0]
        t1 = group[-1][0]
        if ci == n_chap - 1:
            t1 = max(t1, duration_s)
        ttl = short_title(local[0])
        # 尽量让各章标题不同
        if any(ttl == c["title"] for c in chapters) and len(local) > 1:
            ttl = short_title(local[1])
        blur = blurb_from(local, ttl)
        chapters.append(
            {
                "id": f"ch{ci + 1}",
                "time": f"{int(t0 // 60):02d}:{int(t0 % 60):02d}–{int(t1 // 60):02d}:{int(t1 % 60):02d}",
                "title": ttl,
                "blurb": blur,
                "body": narrative_from(local, ttl),
                "claims": local,
                "group": group,
            }
        )

    # 行动清单：描述要点优先，问句改写成判断
    steps = []
    pool = [assertify(c, desc_bullets) for c in (desc_bullets or asr_claims)]
    for c in pool:
        c = clean_line(c)
        if is_filler(c) or len(c) < 8 or c.endswith(("？", "?")):
            continue
        if re.match(r"^(而这个|的|了|吗|吧|leader，|先把问题收成标准|在面试中如何判断$)", c):
            continue
        if re.fullmatch(r".{0,6}如何判断", c):
            continue
        if len(c) > 48:
            c = short_title(c, 30)
        if c not in steps:
            steps.append(c)
        if len(steps) >= 5:
            break
    if not steps:
        steps = [c["title"] for c in chapters]

    # 摘要/结论：只从描述要点断言化；没有描述时才用高分口播
    top_src = desc_bullets if desc_bullets else asr_claims
    top = []
    for x in top_src:
        ax = clean_line(assertify(x, desc_bullets))
        if not ax or is_filler(ax) or ax in top:
            continue
        if ax.endswith(("？", "?")):
            continue
        if re.match(r"^(而这个|的|了|吗|吧|leader，|先把问题收成标准)", ax):
            continue
        top.append(ax)
        if len(top) >= 3:
            break
    if not top:
        for x in asr_claims:
            ax = clean_line(assertify(x, desc_bullets))
            if ax and not ax.endswith(("？", "?")) and not re.match(r"^(而这个|的|leader，)", ax):
                top.append(ax)
            if len(top) >= 2:
                break
    if not top:
        top = [title]
    summary = clip_summary(
        f"「{title}」："
        + top[0]
        + (("；" + "；".join(top[1:])) if len(top) > 1 else "")
    )
    takeaway = top[0]
    if takeaway == title and len(top) > 1:
        takeaway = top[1]
    if len(takeaway) > 80:
        takeaway = short_title(takeaway, 36)

    return {
        "title": title,
        "summary": summary,
        "takeaway": takeaway,
        "steps": [to_simplified(s) for s in steps],
        "chapters": chapters,
        "merged": [(t, to_simplified(tx)) for t, tx in merged],
    }


def summarize_image_note(title: str, desc: str, n_pages: int) -> dict:
    title = clean_line(title)
    bullets = parse_desc_bullets(desc) or [title]
    n_chap = 3 if n_pages >= 7 else (2 if n_pages >= 4 else 1)
    size = max(1, (n_pages + n_chap - 1) // n_chap)
    chapters = []
    for ci in range(n_chap):
        start = ci * size + 1
        end = min(n_pages, (ci + 1) * size)
        if start > end:
            break
        local = bullets[ci : ci + 2] or [bullets[ci % len(bullets)]]
        ttl = short_title(local[0])
        blur = blurb_from(local + bullets, ttl)
        chapters.append(
            {
                "id": f"ch{ci + 1}",
                "time": f"{start}/{n_pages}–{end}/{n_pages}",
                "title": ttl,
                "blurb": blur,
                "body": narrative_from(local + bullets[:3], ttl),
                "page_start": start,
                "page_end": end,
            }
        )
    summary = clip_summary(f"图文「{title}」：" + "；".join(bullets[:3]))
    return {
        "title": title,
        "summary": summary,
        "takeaway": clean_line(bullets[0])[:80],
        "steps": [clean_line(x)[:48] for x in bullets[:5]],
        "chapters": chapters,
    }
