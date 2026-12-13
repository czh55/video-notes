#!/usr/bin/env python3
"""生成 / 增量更新 docs/palace.json（首页 3D 记忆宫殿的房间、路线与位点）。

用法:
  python3 scripts/build_palace.py                      # 新条目追加到对应房间的下一个空位点
  python3 scripts/build_palace.py --hooks a.json b.json  # 合并记忆钩子：{slug: "钩子"} 或 {slug: {"hook": "钩子", "room": "voice"}}
  python3 scripts/build_palace.py --check              # 只校验，不写文件

位点以 slug 为键；专题位点键为 topic:{id}。
已有位点（slot / hook / links / must_remember / grid / route）一律保持不动，保证空间记忆稳定。
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
PALACE = DOCS / "palace.json"
CATEGORY_CONTENT = DOCS / "category-summaries" / "content.json"
HOOKS_DIR = ROOT / "scripts" / "palace-hooks"

PENDING = "【待补】"

# 房间定义：顺序即首次生成时的路线顺序
ROOM_DEFS = [
    {"id": "hall", "name": "入口大厅 · 专栏", "theme": "hall"},
    {"id": "color-grade", "name": "调色后期 调色台", "theme": "grade"},
    {"id": "photo", "name": "摄影拍摄 暗房", "theme": "darkroom"},
    {"id": "video", "name": "视频制作 剪辑间", "theme": "cutting"},
    {"id": "film", "name": "影视视听 放映厅", "theme": "cinema"},
    {"id": "painting", "name": "绘画造型 画室", "theme": "atelier"},
    {"id": "fashion", "name": "穿搭造型 衣帽间", "theme": "wardrobe"},
    {"id": "makeup", "name": "美妆化妆 化妆间", "theme": "vanity"},
    {"id": "home", "name": "家装空间 样板间", "theme": "studio"},
    {"id": "workplace", "name": "职场表达 会议室", "theme": "office"},
    {"id": "voice", "name": "声音与音乐 录音棚", "theme": "voice"},
    {"id": "learn", "name": "学习研究 书房", "theme": "library"},
    {"id": "coffee", "name": "咖啡手作 吧台", "theme": "cafe"},
    {"id": "kitchen", "name": "厨房酒窖", "theme": "kitchen"},
    {"id": "sports", "name": "运动动作 训练馆", "theme": "gym"},
    {"id": "auto-digital", "name": "汽车数码 车库", "theme": "garage"},
    {"id": "city", "name": "城市生活 地图室", "theme": "atlas"},
    {"id": "misc", "name": "杂物间", "theme": "attic"},
]
ROOM_IDS = {d["id"] for d in ROOM_DEFS}

# taxonomy.json 的受控主类直接对应房间；历史上的非受控主类就近归并
PRIMARY_TO_ROOM = {
    "color-grade": "color-grade",
    "photo": "photo", "photography": "photo",
    "video": "video", "filmmaking": "video",
    "film": "film",
    "painting": "painting",
    "fashion": "fashion",
    "makeup": "makeup",
    "home": "home",
    "workplace": "workplace", "career": "workplace",
    "coffee": "coffee",
    "sports": "sports", "sport": "sports", "fitness": "sports",
    "auto-digital": "auto-digital", "tech": "auto-digital", "auto": "auto-digital",
    "food": "kitchen", "cooking": "kitchen",
    "language": "learn", "science": "learn",
    "geo": "city", "society": "city", "culture": "city", "life": "city", "lifestyle": "city",
    "business": "city", "finance": "city",
}

CONTROLLED_PRIMARIES = {
    "color-grade", "photo", "video", "workplace", "fashion", "makeup", "sports",
    "coffee", "painting", "film", "auto-digital", "home",
}

# primary 为 other / 缺失 / 非受控时，按标签 + 标题关键词选房间；顺序决定优先级
OTHER_RULES = [
    ("coffee", ["咖啡", "拉花", "奶泡", "法压壶", "萃取", "磨豆"]),
    ("color-grade", ["调色", "色轮", "色温", "白平衡", "达芬奇", "色调", "调亮度"]),
    ("painting", ["留白", "构成", "人体素材", "面中线", "主导色", "放射线构图", "参与者视角", "多人构图", "美术", "克里姆特", "绘画"]),
    ("voice", ["发声", "唱歌", "声乐", "气息", "压喉", "嗓", "高音", "吸着唱", "口播", "播音", "普通话", "吐字", "说话", "逻辑表达", "卡壳", "钢琴", "编曲", "和弦", "进拍", "慢歌", "一首歌", "乐理"]),
    ("sports", ["单板", "滑雪", "跑者", "跑量", "立定跳远", "网球", "选手", "游泳", "健身"]),
    ("photo", ["相机", "双反", "RAW", "传感器", "富士", "D-Log", "log模式", "存储卡", "微单", "锐化", "摄影"]),
    ("auto-digital", ["停车", "电车", "油车", "汽车", "行车", "刹车", "甩尾", "iPhone", "Duo", "拍照手机", "芯片", "英伟达"]),
    ("workplace", ["职场", "汇报", "求职", "35岁", "被裁", "改行", "向上", "新官", "拍马屁", "主播", "场控", "带货", "采访", "聊天", "搭话", "人际", "内耗", "情绪", "必须型思维"]),
    ("kitchen", ["菜", "牛排", "牛肉", "和牛", "西冷", "眼肉", "猪肉", "鸡", "牛奶", "青椒", "小苏打", "巧克力", "烘焙", "面包", "面团", "面筋", "贝果", "啤酒", "瓶酒", "精酿", "IPA", "酒花", "葡萄", "单宁", "发酵", "勾芡", "炖", "炸", "烹饪", "料理", "美食", "食谱", "火候", "去腥"]),
    ("learn", ["线性代数", "矩阵", "向量", "行列式", "特征值", "协方差", "秩", "统计", "回归", "悖论", "概率", "假设检验", "自由度", "交叉熵", "xᵀ", "Transformer", "数学", "英语", "听力", "口语", "外刊", "科研", "论文", "文献", "博", "导师", "选导", "PhD", "LLM", "大语言模型", "知识库", "长脑子", "姚顺雨", "李彦宏", "学习", "教育"]),
    ("city", ["香港", "港漂", "上海", "深圳", "北京", "伦敦", "巴黎", "法国", "移民", "户口", "留学", "港硕", "买房", "城市", "地理", "陕西", "关中", "西藏", "墨脱", "徒步", "阿那亚", "沙特", "阿里", "景区", "九寨沟", "12306", "建筑", "一户建", "婚育", "丁克", "生孩子", "疾病", "社会", "文化", "生活", "旅行", "未成年"]),
]

# 不在 category-summaries 里的房间，首次生成时的必记 3 条
MUST_SEED = {
    "hall": [
        "宫殿规则：空间固定、只增不挪，回忆时沿路线走一遍",
        "每个画框挂一个荒诞画面，先想画面再想标题",
        "专栏是跨房间的捷径：类目导读收拢一类的核心判断",
    ],
    "voice": [
        "发声先放松喉咙，靠气息推动而不是挤嗓子",
        "唱高音要找头腔共鸣，吸着唱比喊着唱稳",
        "说话先定顺序和目的，再找词，卡壳多是结构没想清",
    ],
    "learn": [
        "矩阵乘法是换坐标：进去几维，出来几维",
        "统计先假设是碰巧，再算碰巧有多难",
        "读文献带着问题读，方法比数量重要",
    ],
    "kitchen": [
        "火候和顺序决定口感，配方只是起点",
        "肉的部位决定做法：嫩的快煎，筋多的慢炖",
        "啤酒的风味主要来自酒花和酵母，麦芽打底",
    ],
    "city": [
        "选城市就是选生活方式：收入、房价、圈子一起算",
        "香港的身份、教育和资产配置是三条不同的账",
        "离开原地的代价，往往在日常小事里才显出来",
    ],
    "misc": [
        "杂物间收留暂时分不进主题的笔记",
        "这里的条目补完钩子后照样参与回忆",
        "新主题攒够数量时再考虑单独开房间",
    ],
}

WALLS = ["N", "E", "S", "W"]
COLS = 6  # 每面墙门洞两侧各 3 格
CAPACITY = len(WALLS) * 3 * COLS
GRID_COLS = 6  # 蛇形路线：每行 6 间房，行末折返
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]


def all_slots():
    # 先填齐视线高度的第 2 层，再填下层、上层；同层按墙面顺时针
    return [f"{w}-{r}-{c}" for r in (2, 1, 3) for w in WALLS for c in range(1, COLS + 1)]


def load_json(path, default):
    if not path.exists():
        return default
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def infer_room(item):
    if item.get("platform") == "personal":
        return "hall"
    primary = item.get("primary") or "other"
    if primary in CONTROLLED_PRIMARIES:
        return PRIMARY_TO_ROOM[primary]
    blob = " ".join([" ".join(item.get("tags") or []), item.get("title") or ""]).lower()
    for room_id, kws in OTHER_RULES:
        if any(kw.lower() in blob for kw in kws):
            return room_id
    return PRIMARY_TO_ROOM.get(primary, "misc")


def snake_grid(index):
    row, col = divmod(index, GRID_COLS)
    if row % 2 == 1:
        col = GRID_COLS - 1 - col
    return [col, row]


def placeholder_hook(title):
    title = re.sub(r"\s+", " ", title or "").strip()
    return f"{PENDING}{title[:18]}"


def hook_entry(hooks, key):
    v = hooks.get(key)
    if isinstance(v, dict):
        room = v.get("room")
        if room and room not in ROOM_IDS:
            sys.exit(f"未知房间 id: {room}（{key}）")
        return v.get("hook"), room
    return v, None


def new_room(defn, suffix_index=0):
    room = {
        "id": defn["id"] if suffix_index == 0 else f"{defn['id']}-{suffix_index + 1}",
        "name": defn["name"] if suffix_index == 0 else f"{defn['name']} {ROMAN[suffix_index] if suffix_index < len(ROMAN) else suffix_index + 1}",
        "theme": defn["theme"],
        "grid": None,
        "must_remember": [],
        "loci": [],
    }
    if suffix_index:
        room["parent"] = defn["id"]
    return room


def free_slot(room):
    used = {l["slot"] for l in room["loci"]}
    for s in all_slots():
        if s not in used:
            return s
    return None


def category_must():
    content = load_json(CATEGORY_CONTENT, {})
    out = {}
    for primary, block in content.items():
        titles = [v.get("title") for v in block.get("viewpoints") or [] if v.get("title")]
        if titles:
            out[PRIMARY_TO_ROOM.get(primary, primary)] = titles[:3]
    return out


def build(palace, index, topics, hooks):
    fresh = not palace.get("rooms")
    rooms = palace.setdefault("rooms", [])
    palace.setdefault("links", [])
    palace["version"] = 1
    by_id = {r["id"]: r for r in rooms}

    for defn in ROOM_DEFS:
        if defn["id"] not in by_id:
            room = new_room(defn)
            rooms.append(room)
            by_id[room["id"]] = room

    placed = {l["key"] for r in rooms for l in r["loci"]}
    added = []

    def place(defn_id, locus):
        candidates = [r for r in rooms if r["id"] == defn_id or r.get("parent") == defn_id]
        for room in candidates:
            slot = free_slot(room)
            if slot:
                room["loci"].append({"slot": slot, **locus})
                return
        defn = next(d for d in ROOM_DEFS if d["id"] == defn_id)
        room = new_room(defn, len(candidates))
        rooms.append(room)
        by_id[room["id"]] = room
        room["loci"].append({"slot": free_slot(room), **locus})

    for t in topics:
        key = f"topic:{t['id']}"
        if key in placed:
            continue
        place("hall", {"key": key, "kind": "topic", "hook": placeholder_hook(t["title"])})
        placed.add(key)
        added.append(key)

    # 最早的条目占据最靠前的位点
    for item in sorted(index, key=lambda x: (x.get("date") or "", x["slug"])):
        key = item["slug"]
        if key in placed or item.get("error"):
            continue
        _, room_override = hook_entry(hooks, key)
        place(room_override or infer_room(item), {"key": key, "kind": "note", "hook": placeholder_hook(item.get("title"))})
        placed.add(key)
        added.append(key)

    seeds = {**category_must(), **MUST_SEED}
    for r in rooms:
        if not r.get("parent") and not r["must_remember"] and seeds.get(r["id"]):
            r["must_remember"] = seeds[r["id"]]

    def_order = {d["id"]: i for i, d in enumerate(ROOM_DEFS)}
    route = palace.get("route") or []
    if fresh:
        # 首次生成：隔间紧跟母房间，整条路线按主题连续
        def sort_key(r):
            base = r.get("parent") or r["id"]
            suffix = int(r["id"].rsplit("-", 1)[1]) if r.get("parent") else 1
            return (def_order[base], suffix)
        route = [r["id"] for r in sorted(rooms, key=sort_key)]
    else:
        for r in rooms:
            if r["id"] not in route:
                route.append(r["id"])
    route = [rid for rid in route if rid in by_id]
    palace["route"] = route

    taken = {tuple(r["grid"]) for r in rooms if r.get("grid")}
    for i, rid in enumerate(route):
        room = by_id[rid]
        if room.get("grid"):
            continue
        j = i
        g = snake_grid(j)
        while tuple(g) in taken:
            j += 1
            g = snake_grid(j)
        room["grid"] = g
        taken.add(tuple(g))

    index_keys = {x["slug"] for x in index if not x.get("error")}
    topic_keys = {f"topic:{t['id']}" for t in topics}
    for r in rooms:
        for l in r["loci"]:
            text, _ = hook_entry(hooks, l["key"])
            if text:
                l["hook"] = text.strip()
            alive = l["key"] in (topic_keys if l["kind"] == "topic" else index_keys)
            if alive:
                l.pop("missing", None)
            else:
                l["missing"] = True

    rooms.sort(key=lambda r: route.index(r["id"]))
    return added


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hooks", nargs="*", default=None,
                    help="JSON 文件：{slug: hook} 或 {slug: {hook, room}}；缺省读取 scripts/palace-hooks/*.json")
    ap.add_argument("--check", action="store_true", help="只校验不写入")
    args = ap.parse_args()
    if args.hooks is None:
        args.hooks = sorted(str(p) for p in HOOKS_DIR.glob("*.json"))

    index = load_json(DOCS / "index.json", [])
    topics = load_json(DOCS / "topics.json", [])
    palace = load_json(PALACE, {})
    hooks = {}
    for p in args.hooks:
        hooks.update(load_json(Path(p), {}))

    unknown = [k for k in hooks if not k.startswith("topic:") and k not in {x["slug"] for x in index}]
    if unknown:
        sys.exit("钩子里有不存在的 slug: " + ", ".join(unknown[:10]))
    long_hooks = [k for k, v in hooks.items() if len((v.get("hook") if isinstance(v, dict) else v) or "") > 18]
    if long_hooks:
        sys.exit("钩子超过 18 字: " + ", ".join(long_hooks[:10]))

    added = build(palace, index, topics, hooks)

    loci = [l for r in palace["rooms"] for l in r["loci"]]
    missing = [l["key"] for l in loci if l.get("missing")]
    pending = [l["key"] for l in loci if l["hook"].startswith(PENDING)]
    print(f"rooms={len(palace['rooms'])} loci={len(loci)} added={len(added)} pending_hooks={len(pending)} missing={len(missing)}")
    if len(added) <= 40:
        for key in added:
            print("  + " + key)
    for key in missing:
        print("  ! 已不在索引中: " + key)

    if args.check:
        sys.exit(1 if added or missing else 0)
    with PALACE.open("w", encoding="utf-8") as f:
        json.dump(palace, f, ensure_ascii=False, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
