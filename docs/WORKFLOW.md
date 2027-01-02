# 视频（B 站 / 小红书）→ HTML + SVG 双轨自动化工作流

当 Cursor Automation 通过 Webhook 收到视频链接后，严格按本文档逐步骤执行。**先自动识别平台，再下载与双轨生成；一个视频必须同时产出两种互补内容，不得只生成其中一种。**

| 产物 | 视角 | 目标 |
|------|------|------|
| HTML 图文实录 | 轻松、纪实、按时间展开 | 保留原始内容、关键画面和完整转录，让读者像重看视频一样阅读 |
| SVG 理性分析 | 客观、结构化、跨章节重组 | 提炼论点、证据、关系、对比、适用边界和行动结论 |

HTML 不是 SVG 的加长版，SVG 也不是 HTML 的缩略图。二者共享同一份视频与转录证据，但承担不同阅读任务。

## 不可妥协的发布标准

### 简体中文

- 所有面向读者的编辑内容必须使用**简体中文**：标题、导语、章节标题、内容要点、图注、`index.json` 摘要、SVG 文案、标签与错误说明均包括在内。
- 图注的中文行是主文案；英文翻译行（`.cap-en`）只是朗读辅助，**不得替代中文图注**，也不得把整段正文替换为英文。
- 不得直接把繁体中文、粤语转写、英文 Whisper 片段或机械直译作为摘要、章节叙述或结论发布。原始转录是证据，可保留原语言；若在正文引用非简体中文原话，必须紧随简体中文释义。
- 生成后用 OpenCC（繁体转简体）或等效工具检查编辑文案；同时人工抽查标题、导语、每个章节标题和每张卡片。转换后仍须通读，避免把专有名词、术语或引用误改。
- **强制机检**：发布前运行 `python3 scripts/check-editorial-quality.py`（可加 slug 前缀）。编辑区经 OpenCC `t2s` 后必须与原文一致（允许 ≤2 处专名差异）；失败即阻断。
- Whisper 原始 JSON 可保留繁体/口误；**写入 HTML/SVG/`index.json` 的编辑文案必须先 `t2s`，并做常见两岸词归一**（如「记忆体→内存」「软体→软件」）。

### 理解先行：正文必须由读懂视频的模型逐篇写成（2026-12 b71/b72 事故）

**事故**：b71（87 篇）与 b72（97 篇）发布后，用户发现大量文章「不流畅、胡说八道、没抓住核心逻辑」。例如 `b72-ef3bcfcd`（xxᵀ 投影矩阵）把「可风是会变的：，只欠东风」当章节标题和总结，正文是「画面上先后出现「…」；同一时段口播说到「…」」的固定句式，Whisper 错误（「XX转制」「十张表」「往表里一秤」）原样保留，页面却写着「专有名词已校对」；`b72-ef04fc33`（高音放松喉咙）的总结是「主演及导演歌剧十余部」（作者简介字幕）。门禁升级后复查全库，共 546 篇存在同类问题（正文转录拼贴、总结照搬原句、摘要复制原帖文案），登记在 `scripts/editorial-baseline.txt`。

**根因**：
1. **没有「理解」这一步**：`b72_rebuild_videos.py` 等脚本按时长把视频等分成 2–8 段，章节标题取该段第一句 6–22 字的字幕，正文把字幕/口播原句塞进模板，总结取前三句拼接——从头到尾没有任何模型读完整个转录、弄清「视频在回答什么问题、怎么论证、结论是什么」。（b67–b72 的这类 emit / editorial / rebuild 脚本已于 2026-12-15 删除，需要时可从 git 历史查看，禁止恢复使用。）
2. **为过门禁而改生成器**：门禁报「口水话/复读」后，`b7x_rebuild_quality.py` 换了一套避开禁用词的模板重新批量生成，而不是逐篇重写；连「画面句子和口播分开保留，避免把听写误差写成画面原句」这种看似严谨的空话都是模板。
3. **规则只写在文档里、没有机检**：Step 4 早已要求证据表、术语表、「摘要禁止取第一句转录」「低能力模型不得生成正文」，但中间产物放在 `_work/` 不受检查，旧门禁只查繁体字和几句口头禅，模板文全部 `fail=0`。
4. **以门禁通过冒充质量验收**：批次报告以 `fail=0` 作为完成依据，没有任何人/模型对照原视频读过成品；一次 97 篇、叠加小红书限流，进一步把流程推向「批量产出」。

**硬性规则（违反任一条即不得发布）**：
- **正文只能由高能力模型逐篇读懂后写成**：读完全部转录（和画面字幕/图片）后，先写「脉络卡」（见 Step 4），再写导语、章节、总结、`index.json` 摘要和 SVG。脚本只能做下载、转录、抽帧、繁简转换和**把已写好的文案渲染成 HTML/SVG**；禁止任何脚本用字幕/口播原句拼出标题、章节叙述、总结或摘要（包括「按时长等分章节」「取第一句当标题」「前三句拼摘要」「固定句式套原句」）。
- **门禁失败只能逐篇重写，禁止改生成器绕过门禁**；禁止编写 `bNN_rebuild_*` 之类批量重新生成正文的脚本。
- **一轮最多写 10 篇**，每轮必须通过 Step 8 的独立语义复核后再写下一轮；下载、转录、抽帧可以批量并行。
- **写不好就不发布**：时间、限流或素材不足导致无法读懂时，该条只保留在待处理清单里并如实告诉用户，不得用模板文先占位发布。
- **转录纠错要真做**：术语按画面字幕、上下文和领域常识校正（如 `XX转制→xxᵀ`、`十张表→这张表`、`一秤→一乘`）；`transcript-note` 必须列出实际做过的纠正，没做就写「转录未校对」，禁止套用「专有名词已校对」。

### 内容完整性与模型选择

- 不得使用低能力或“省钱”模型直接产出可发布的摘要、章节叙述或 SVG 分析。模型能力不足时，宁可保留草稿、标记待人工整理，也不得发布残缺内容、关键词拼贴、空泛套话或未完成句子。
- 编辑前必须完整读取转录 JSON 的全部非空 `segments`；不能只依据标题、前 30 秒、截图或截断的 `.txt` 文件写作。
- 优先参照已发布的优质样例 [`absurd-wuxia-cinematography-图文实录.html`](absurd-wuxia-cinematography-图文实录.html)：它以有信息量的导语、完整时间线章节、准确截图图注、可追溯引文和完整转录共同构成文章。新文章无需复制其措辞或视觉风格，但必须达到同等的叙事完整度。
- 禁止发布以下内容：`要点详解` 等泛化标题反复出现、仅罗列关键词、以 `...`/`…` 截断的摘要、无上下文的原文碎片、把“视频围绕相关技巧展开”等模板句当作内容。

### 完整版 / 增强版 HTML（内容极其丰富的视频）

当用户要求对既有文章“出非常完整的版本”“每个模特/每个演示都要有”时，适用下列增强版规则（与常规版互补，常规版规则仍全部有效）：

- **增强版不等于放宽标准**：图注仍必须中英对照（`.cap-bilingual`）+ 朗读音频（见「图注双语与朗读音频（强制）」），必须运行 `scripts/gen-caption-audio.py`（在增强前）与 `scripts/enhance-captions-html.py`（在增强后）。
- **截图数量可以突破 3–8 张常规上限**：增强版按知识点配图，可到 15–20 张甚至更多；每张仍须有准确 `alt` 和带时间戳的图注。文件名可用语义化命名（如 `pose-foot-circle.jpg`、`pose-squat-back.jpg`）而非强制 `shot-NN.jpg`，但要整篇统一。
- **“大屏幕/示例照片”时刻优先配图**：教学类视频常以“请看大屏幕”展示示例照片，这些时刻是最高价值的配图素材。用 `ffmpeg -ss` 精确定位大屏幕展示瞬间并抽取全尺寸帧；配图应选画面中照片/演示内容清晰、构图完整的帧。
- **中间帧与拼图是过程文件，不进仓库**：预览帧、密集抽帧、拼图网格（`_work/` 下所有产物）都只用于选图，不得提交；最终只提交精选后的 `docs/assets/{slug}/` 图片。
- **增强版发布后必须同步 `index.json`**：`screenshot_count` 更新为实际提交的截图数，`transcript_segments` 如有变化同步更新。
- **生成脚本保留规则**：增强版专用的构建脚本（如 `build-{slug}-html.py`）可保留在仓库根目录或 `scripts/`，但必须在文档或脚本注释中说明用途；若是一次性脚本，任务结束即清理（见 Step 11）。
- **figcaption 格式必须与全站统一**：图注一律写成 `<figcaption>[MM:SS] 中文图注</figcaption>` 的单时间戳形式，**不要**使用 `<span class="time-badge">[MM:SS]</span>[MM:SS] …` 的重复时间戳写法。否则 `extract-captions.py` / `gen-caption-audio.py` / `enhance-captions-html.py` 提取出的翻译 key 会带 `[MM:SS]` 前缀，无法命中 `translations.json` 的纯中文 key，导致图注无法增强。

### 小红书访问限流

- 对 `xiaohongshu.com`、`xhslink.cn`、`xhslink.com` 的**任何网络请求**（含短链解析、元数据读取、下载、重试）实行全局限流：两次请求的开始时间必须相隔至少 **60 秒**。
- 一个视频的元数据和下载必须合并为一次下载调用，禁止先探测、再分别请求音频和视频。不得使用 `HEAD`、额外探测或并发请求。默认使用新方式 `python3 scripts/xhs-fetch.py`（脚本内部已执行限流、短链展开、页面解析并产出 meta.json）；若新方式失效，可退回备选方式：执行 `node xhs-rate-limit.mjs` 后单次 `yt-dlp -f "best[height<=1080]/best"` 下载混合文件。
- 出现 403、412、429、网络错误或下载失败时，不得立即重试；每次重试同样等待至少 60 秒，最多 3 次。达到上限后记录失败并停止。
- 修复既有小红书文章时，优先且默认只使用仓库中已有的 HTML、截图、SVG 和本地转录；**不得**为润色、补全、转简体或重建摘要重新访问小红书。只有本地源文件确实缺失、且用户明确要求重新抓取时，才可按上述限流规则单独排队。
- **限流器锁文件死锁恢复（2026-08 b45 批次实战）**：`xhs-rate-limit.mjs` 用 `os.tmpdir()` 下的 `video-notes-xhs-last-request*` 状态/锁文件串行化请求。进程被中断（Ctrl-C、超时 kill、沙箱终止）会留下孤儿锁文件，导致后续请求被误判为“间隔不足”而无限等待。症状：脚本长时间停留在「等待 N 秒」不前进。恢复：先 `pkill -f xhs-fetch.py; pkill -f xhs-rate-limit`，再删除锁文件 `rm -f "$(node -e 'console.log(require("os").tmpdir())')"/video-notes-xhs-last-request*` 后重试。

### 执行环境网络权限（沙箱限制，2026-08 b49 批次实战）

**凡是需要访问小红书/B 站/任意非白名单域名的命令，都必须显式请求 `full_network` 权限再执行；后台化（`block_until_ms: 0`）的命令尤其容易落入受限沙箱。** 沙箱默认只放行常见包管理域名（npm/pypi/github 等），对 `xiaohongshu.com`、`xhslink.cn` 的 `curl` 请求会被拦截或返回不完整页面。

- **典型症状**：`xhs-fetch.py` 报「页面中未找到 __INITIAL_STATE__」，反复重试 3 次仍失败，但用相同命令在前台手动执行却成功——这几乎可以确定是沙箱网络限制，而不是链接失效或小红书反爬。
- **正确做法**：下载类命令（`xhs-fetch.py`、`yt-dlp`、`curl` 抓页面、B 站 API）一律用 `required_permissions: ["full_network"]` 启动；批量下载脚本建议用 `block_until_ms: 0` 后台化 + `full_network` 权限，并用输出匹配（`=== 完成 cNN` / `全部下载流程结束`）监听进度。
- **快速自检**：失败后不要盲目重试。先手动跑一次确认链路：
  ```bash
  curl -s -L -A "$UA" -H "Referer: https://www.xiaohongshu.com/" \
    "https://xhslink.cn/o/xxxxxx" -o /tmp/xhs_test.html -w "HTTP:%{http_code} SIZE:%{size_download}\n"
  grep -c '__INITIAL_STATE__' /tmp/xhs_test.html   # ≥1 说明页面正常，问题在权限；0 则可能是限流/反爬
  ```
- 若确认是沙箱导致：重启命令时带 `full_network` 权限，已被跳过/失败的条目由下载脚本的「已下载跳过」逻辑自然续跑。
- 转录（Whisper）、抽帧（ffmpeg）、生成 HTML/SVG 等纯本地命令不需要额外权限，可在普通沙箱内执行。

```
Task Progress:
- [ ] 0. 自动识别平台（B 站 / 小红书）
- [ ] 1. 获取元数据并下载。视频笔记下音频和视频；纯图文笔记下载全部原图（`scripts/xhs-fetch.py`，见 Step 1）
- [ ] 2. 安装依赖（ffmpeg + openai-whisper，仅首次）
- [ ] 3. Whisper 转录（纯图文笔记跳过；视频优先 `medium` 或更高质量模型，`--language Chinese`）
- [ ] 4. 基于同一来源进行双轨编辑（视频看来源转录；纯图文笔记看每张图的图片理解）
- [ ] 5. 视频提取关键截图；纯图文笔记改为按页序嵌入全部原图，不抽选
- [ ] 6. 生成 HTML 图文实录
- [ ] 7. 生成 SVG 理性分析
- [ ] 8. 双产物质量自检 + 独立语义复核（每轮 ≤10 篇，复核通过才写下一轮）
- [ ] 9. 更新 docs/index.json
- [ ] 9.5 记忆宫殿入住：给每条新笔记写记忆钩子，运行 `scripts/build_palace.py` 更新 `docs/palace.json`
- [ ] 10. 在开发分支提交推送，并主动合并到 `main`
- [ ] 11. 清理临时文件
```

---

## 入口

Webhook payload：

```json
{
  "url": "https://www.bilibili.com/video/BVxxx",
  "date": "2026-07-24"
}
```

也支持小红书分享短链或笔记页：

```json
{
  "url": "http://xhslink.cn/o/xxxxxx",
  "date": "2026-07-26"
}
```

| 字段 | 必填 | 说明 |
|------|------|------|
| `url` | 是 | 视频链接；支持 `bilibili.com`、`b23.tv`、`xiaohongshu.com`、`xhslink.cn` |
| `date` | 否 | 展示日期，格式 `YYYY-MM-DD`；未提供时使用当天日期 |

字段缺失、为空或域名不符合约束时，记录错误并结束。下载前检查 `docs/index.json`，相同 `url` 已存在则结束，避免重复处理。

开始处理前先同步 `main`，再切换到开发分支。若 Automation 已指定开发分支，直接使用该分支；否则从 `main` 创建：

```bash
git checkout main
git pull origin main
git checkout -B "{dev-branch}"
```

`{dev-branch}` 命名建议：`cursor/{slug}` 或 Automation 下发的分支名。后续 Step 0–9 都在开发分支上完成，不要直接在 `main` 上开发。

---

## Step 0：自动识别平台

收到 `url` 后，必须先识别平台，再进入下载：

```bash
node detect-platform.mjs "{url}"
```

| `platform` | 匹配域名 | 说明 |
|------------|----------|------|
| `bilibili` | `bilibili.com`、`b23.tv` | B 站长链或短链 |
| `xiaohongshu` | `xiaohongshu.com`、`xhslink.cn`、`xhslink.com` | 小红书笔记页或分享短链 |

规则：

- 只看 hostname，不依赖人工标注
- 无法识别或不支持的域名：写入含 `"error": true` 的索引条目并结束
- 识别结果写入后续索引字段 `platform`（`bilibili` 或 `xiaohongshu`）
- 短链允许跳转；索引 `url` 仍保留 Webhook 原始输入，便于去重

---

## Step 1：获取元数据并下载音频、视频

```bash
cd ~/Projects/video-notes
yt-dlp --print title --print duration_string --print id "{url}"
```

根据标题生成 `{slug}`：

- 提取英文或核心关键词拼音，≤30 字符
- 只允许小写字母、数字和连字符
- 若冲突则追加数字后缀

### B 站下载

下载 Whisper 音频：

```bash
yt-dlp -f "bestaudio[ext=m4a]/bestaudio/best" \
  -o "{slug}.%(ext)s" "{url}"
```

下载 1080p 以内的视频画面用于截图：

```bash
yt-dlp -f "bestvideo[height<=1080][ext=mp4]/bestvideo[height<=1080]/best[height<=1080]" \
  -o "{slug}.source.%(ext)s" "{url}"
```

若网页 412，可回退公开 API（`x/web-interface/view` + `x/player/playurl?fnval=16`），优先低码率音频与 ≤1080p 视频的 `backupUrl`，并携带浏览器 User-Agent 与 B 站 Referer。

### 小红书下载

**主路径（推荐，2026-08 起）**：`yt-dlp` 的小红书提取器曾因页面改版间歇性失效（报 403 / "No video formats found" / "Unable to extract initial state"），且需注意平台侧会动态收紧（曾一度要求 `web_session` cookie 才返回 `video_info`）。2026-08-25 用 `yt-dlp 2026.07.04` 实测短链可正常进入 `XiaoHongShu` 提取器并列出格式（无需 cookie），说明提取器**已恢复可用，但属服务端动态状态、随时可能再次收紧**。为避免提取器波动影响流水线，仍以仓库内脚本 `scripts/xhs-fetch.py` 为主路径，它不依赖 yt-dlp 提取器，负责短链展开、页面解析、提取视频直链、下载与抽音频，一次调用产出全部所需文件：

```bash
# 脚本内部已执行 xhs-rate-limit.mjs 限流；产出 {slug}.source.mp4 + {slug}.m4a + {slug}.meta.json
python3 scripts/xhs-fetch.py "{url}" "{slug}"
```

脚本工作原理与注意事项：

- 用 `curl -L` 展开短链并抓取笔记页（iPhone UA + `Referer: https://www.xiaohongshu.com/`）
- 解析页面 `window.__INITIAL_STATE__`：优先读新版路径 `noteData.data.noteData`，旧路径 `note.noteDetailMap` 作为兜底；JSON 解析失败时用 `yt_dlp.utils.js_to_json` 修复非标准 JSON
- 从 `video.media.stream.h264/h265` 中取第一个 `masterUrl` 作为视频直链，再 `curl` 下载（视频本体在 CDN，**下载视频不占限流额度**）
- `meta.json` 包含笔记 id / 标题 / 时长或图片张数 / 作者 / `kind`（`video` 或 `image`），可直接作为后续图文实录的元数据来源
- 需要 `curl`、`ffmpeg` 和能 `import yt_dlp.utils` 的 Python 环境；yt-dlp 提取器仅在应急时作为备选（见下），主路径不依赖其稳定性

#### 纯图文笔记（正文在图片里）

笔记 `type` 为 `normal`，或页面里没有视频直链但有 `imageList` 时，按纯图文处理。这类笔记的文字说明常常只有话题标签，论点在图片上。不要因为它没有 `masterUrl` 就判失败，也不要只摘封面或抽几张代表图。

`xhs-fetch.py` 会把 `imageList` 按笔记顺序全部下载，并转成 JPEG：

```text
{slug}.meta.json                 kind=image，含 image_count
{slug}.images/01.jpg … NN.jpg    与笔记页序一致，一张不漏
{slug}.images/manifest.json      每张的序号、宽高、来源 URL
```

随后跳过 Whisper 和抽帧，改走下面这条编辑路径。最终文章仍然是一篇 `{slug}-图文实录.html`，全部原图都在正文里，总结写在同一篇里，不另拆一份只有文字的稿。

1. **整图入库。** 把 `{slug}.images/` 下的 jpg 原样复制到 `docs/assets/{slug}/`，文件名保持 `01.jpg` 起的页序。`screenshot_count` 等于图片张数。
2. **逐张图片理解。** 按页序读完每一张，不要只读标题页。每张写入 `shots-{slug}.json`：`file`、`page`（如 `3/7`）、`visible_text`（图上能读到的句子）、`depiction`（画面里实际有什么）、`claim`（这一页在论证什么）。读不清的字标「无法确认」，不得凭标题补写图上没有的句子。
3. **正文按页展开。** 导语用一两段回答笔记标题里的问题。之后每一页一个小节：先放该页原图，再写这一页的理解。图片顺序与笔记一致，HTML 里的 `<img>` 数量必须等于 `image_count`。
4. **文末汇总。** 同一篇文章末尾用一节把各页收成一条论证：结论、依据来自哪几页、边界（这是笔记的看法，不是对整个画种的定论）。没有口播，不写空的转录区，也不要编造时间戳；图注用页码 `3/7`，不用 `MM:SS`。

图注示例：

```html
<figure>
  <img src="assets/{slug}/03.jpg" alt="李成《晴峦萧寺图》上标出的移动观看路径">
  <figcaption><span class="time-badge">3/7</span>这一页把一幅立轴拆成入谷、过桥、仰山、望远四次观看。</figcaption>
</figure>
<p>……根据这一页画面写出的理解……</p>
```

**备选方式（yt-dlp 提取器当前可用时应急，或新方式失效时退回）**：

```bash
# 请求前必须手动过限流器，保证与上一条小红书网络请求相隔至少 60 秒
node xhs-rate-limit.mjs
yt-dlp -f "best[height<=1080]/best" -o "{slug}.source.%(ext)s" "{url}"
ffmpeg -i "{slug}.source.{实际扩展名}" -vn -acodec aac -b:a 128k "{slug}.m4a"
```

画质提示：小红书公开格式最高通常只有 1080p（2026-01 起平台不再提供 4K/HDR 源文件，实测常见为 720p）；`-F` 先列格式再选，若出现 `No video formats found` 或 `Unable to extract initial state`，先确认该链接在浏览器中可无验证码打开，必要时加 `--cookies-from-browser chrome`。

注意：

- 主路径脚本已内置限流；若改用备选方式，上述节流器必须在每一次小红书重试前执行；不得并发处理多个小红书 URL。
- 小红书常只有整段 MP4，没有独立 bestaudio；只从已下载的本地混合文件抽出 m4a，不再发起第二个下载请求。
- 备选方式中，短链需允许跟随跳转；保留完整 `xsec_token` 等分享参数
- 作者名可能缺失，可用 uploader id 或笔记文案补全元数据，不得虚构
- 若任务是修复既有文章，严禁调用本小节；只处理仓库中的本地文件

临时网络、403、412 或 429 错误最多重试 3 次；每次尝试之间至少间隔 60 秒。后续命令使用磁盘上的真实文件名，不假定扩展名。

---

## Step 2：安装依赖

仅首次运行需要：

```bash
command -v ffmpeg >/dev/null || brew install ffmpeg
python3 -c "import whisper" 2>/dev/null || pip3 install --user openai-whisper
```

确认 `ffmpeg`、`ffprobe`、`whisper`、`node`、`curl`、`detect-platform.mjs` 和 `xhs-rate-limit.mjs` 均可执行；确认 `python3` 已安装且环境内有 `yt-dlp`（`scripts/xhs-fetch.py` 依赖其 `yt_dlp.utils.js_to_json` 解析小红书非标准 JSON）。

---

## Step 3：Whisper 转录

```bash
# 可用时优先使用 medium 或更高质量模型；不得为节省成本降级为
# 无法可靠输出中文转录的模型。
whisper "{音频文件}" --model medium --language Chinese --output_dir .
```

产物为 `{slug}.txt`、`{slug}.srt`、`{slug}.vtt`、`{slug}.tsv` 和 `{slug}.json`。

必须保留 JSON 中所有非空 `segments` 及其起止时间。听不清的内容标记为 `[听不清]`，不得凭空补写。HTML 逐段呈现完整转录；SVG 的每个主要结论必须能回溯到这些分段。

效率与特殊情况：

- **超长视频（>30 分钟）**：medium 模型转录耗时很长。转录开始后即可在后台并行执行 Step 5 的预览抽帧与拼图审阅（低分辨率抽帧不依赖转录结果），不要空等转录。如需加速，可对音频切片分段转录后再按时间戳合并，但不得遗漏任何时间段。
- **视觉型短视频（<30 秒或非空 `segments` ≤3）**：转录结果可能很短甚至为空，属正常现象。这类视频以画面事实、对比演示和图注重建为主要内容来源，不要为了凑章节而臆造口播；时长档与处理方式见「视频时长分档」表。
- **纯图文笔记（`meta.json` 的 `kind` 为 `image`）**：没有音频，跳过本步。内容来源是 `{slug}.images/` 的全部原图和逐张图片理解，见 Step 1「纯图文笔记」。

---

## Step 4：基于同一来源进行双轨编辑

### 先写脉络卡（强制，写正文之前）

读完全部转录、画面字幕（纯图文笔记为全部原图）后，先在 `_work/{batch}/outline-{slug}.md` 写出脉络卡，**写不出来就说明还没读懂，不得开始写正文**：

1. **核心问题**：视频要回答的一个问题（如「xxᵀ 乘到向量上到底在干什么？」）
2. **核心结论**：一句完整的判断（如「x 是单位向量时，xxᵀ 是投影矩阵：xxᵀy 取出 y 沿 x 的分量，I−xxᵀ 取出垂直分量；方向不变，这张表就不变」）
3. **论证脉络**：3–6 步，每步写清「这一步说明了什么 + 时间范围 + 证据原话/画面」。例子和类比要写出它在论证里的作用（如「借东风：把 y 拆成冲着曹营的分量和垂直分量 → 引出投影」），不能只罗列例子名
4. **转录纠错表**：原始识别 → 校正 → 依据（画面字幕/上下文/领域常识）
5. **适用边界与易错点**：视频明确说的前提、反例、常见误区

章节按「论证脉络」划分，不按时长等分；章节标题写这一步的判断（如「把风拆成两份：xxᵀy 与 (I−xxᵀ)y」），不得照搬字幕原句；「总结」与 `index.json` 摘要必须让没看视频的人读完就知道核心结论，是自己写的完整句子，不是原句拼接。

### 正文 JSON → 渲染（2026-12 样板 b72-ef3bcfcd / b72-ef04fc33 起）

脉络卡写完后，把全部文案逐篇手写进 `_work/rewrite/{slug}.json`，再用两个只负责排版的脚本落盘：

```bash
python3 scripts/apply-editorial.py _work/rewrite/{slug}.json   # 页面正文/目录/转录纠错/note + index 摘要与标签 + translations.json + 调用下一行
node scripts/render-analysis-svg.mjs _work/rewrite/{slug}.json  # 理性分析 SVG（apply-editorial 会自动调用并回写 svg_height）
python3 scripts/gen-caption-audio.py && python3 scripts/enhance-captions-html.py {slug}   # 英文图注音频 + 双语图注
```

JSON 字段：`description`、`index_summary`、`tags`、`topic`、`lead`（导语）、`structure`（论证脉络 `[时间, 判断式标题, 说明]`）、`steps`、`takeaway`、`bound`、`pitfall`、`chapters`（`time`/`title`/`paras`/`shots: [序号, MM:SS, 中文图注, 英文]`）、`transcript_fixes`（`[正则, 替换]`，直接改转录行）、`transcript_note`、`svg`（`perspective`/`summary`/`timeline`/`map`/`fixes`/`corrections`/`cards`/`compare`/`keypoints`/`actions`/`pitfalls`/`shifts`）。两个脚本不产生任何句子；改文案只改 JSON 再重跑。改过图注后，删除不再被引用的旧 `docs/audio/*.mp3` 和 `translations.json` 中的旧条目。

**视频没说的话必须标明**（样板复核中出现最多的问题）：
- 「怎么用」「踩坑」、SVG 的行动清单/避坑/认知转变由脚本自动加「（整理者建议/补充/归纳）」，这些区块可以写练习方法和风险提示。
- 导语、论证脉络、章节正文、图注、观点卡只能写视频里有的内容；自己的推导、归纳、解释要就地标「（补充验证）」「（整理者归纳）」「（整理者补充）」。
- 不夸大：「很多人」不能写成「最常见」，「整个都紧张」不能扩写成「脖子、肩膀」，「三点」不能写成「三者必须同时做」。
- 图注只写这一帧画面里已经出现的东西，不提前写后面几秒才讲到的内容。
- 数字逐个复算；画面数值与口播不一致时，指出不一致，不要替画面圆说法（反例：把 (−2, 0) 得到的 1.4 解释成 (−2.1, 0) 的「取整值」）。

视频笔记：完整阅读 `{slug}.txt` 和 `{slug}.json` 后，分别准备两套内容。不得先写一份摘要，再机械复制到两个格式中。编辑前先建立覆盖表：为每个主题记录对应的起止时间、证据分段、人物/操作、画面和结论；覆盖表未覆盖全部有效转录区间前，不得开始写最终稿。

纯图文笔记：没有转录。覆盖表的每一行对应一张原图，证据是该图的 `visible_text` 和 `depiction`。未逐张读完前不得写最终稿。

### 强制中间产物：让低能力模型只能做可验证工作

低能力模型可以协助转录切分、繁简转换、候选术语收集和 HTML 机械检查，但**不得直接生成可发布的正文、标题、摘要、术语结论或图注**。无论使用何种模型，生成正文前必须落盘并人工/高能力模型复核下列结构化中间产物：

1. **证据表 `evidence-{slug}.json`**：每个章节的时间范围、对应原始 segment 编号、可核验原话、可见操作/画面、不能确定的内容。所有非空转录区间必须恰好归入一个章节或被明确标为配乐、无口播或听不清。
2. **术语表 `terms-{slug}.json`**：`原始转录`、`候选校正`、`证据来源（画面/上下文/无法确认）`、`采用与否`。没有画面或上下文佐证的候选校正必须保留为“无法确认”，禁止写入正文。
3. **截图映射 `shots-{slug}.json`**：每张已提交截图的文件名、视频时间、画面事实描述、对应章节。图注只允许使用这份映射中的事实；“相关画面”“操作画面”“示意图”等泛化图注视为不合格。**`time` 字段必须为合法 `MM:SS`（秒 00–59），禁止 `00:70` 这类秒数越界值**（2026-08 b45 批次出现 23 处此类非法时间，直接污染 HTML 图注徽章）；从 Whisper/`ffmpeg` 拿到的原始秒数必须先转成 `M:SS` 并进位，再写入 JSON。纯图文笔记改为每张原图一条：`file`、`page`（如 `3/7`）、`visible_text`、`depiction`、`claim`，不写 `time`。
4. **发布摘要草案**：必须由证据表中的章节结论组合而成；禁止取第一句转录、关键词拼接或截断文本作为摘要。

生成器必须先验证这些 JSON 可解析、章节时间无空洞、截图文件存在，才可写 HTML/SVG。若任何中间产物缺失，任务只能产出草稿并标记待复核，不能写入 `index.json` 的成功条目。

### 视频时长分档（章节/字符/配图的建议基准）

不同长度视频的产出体量差异极大。下表按时长给出一档**建议基准**，用于评估章节数、编辑字符量、配图数是否与视频体量相称。**数字是建议而非硬性门禁**：最终以实际内容详实程度为准，宗旨是**尽可能详细**——内容已经充分（如长视频章节少但每章叙述充分、配图精确覆盖全部知识点）时不因数字不达标而返工；反之，即使数字达标，若正文空泛、覆盖不全，仍须补充。

| 时长档 | 判定 | HTML 章节数 | 简体中文编辑字符 | 配图数 | 特别处理 |
|--------|------|------------|-----------------|--------|----------|
| 视觉型短视频 | <30 秒，或非空 `segments` ≤3 | ≥1（画面驱动） | ≥200 | 1–3 | 内容以画面事实 + 图注重建为主；SVG 合并为 2–3 模块 |
| 普通短视频 | 30–90 秒 | ≥2 | ≥400 | 2–4 | — |
| 短中视频 | 90 秒–5 分钟 | ≥3 | ≥800 | 3–6 | — |
| 中视频 | 5–10 分钟 | ≥4 | ≥800 | 6–8 | — |
| 长视频 | 10–30 分钟 | ≥6 | ≥1500 | 8–12 | — |
| 超长视频 | >30 分钟 | ≥8 | ≥2500 | 12–20 | 走「完整版 / 增强版」流程（见上文）；转写期间后台并行抽帧 |

判定要点：

- 时长以 Step 1 的 `yt-dlp --print duration_string`（B 站）或 `meta.json` 中的 `duration`（小红书，由 `xhs-fetch.py` 产出）为准；`segments ≤3` 指 Whisper 转录后非空分段数不超过 3。
- 与表格冲突时以内容详实度优先：教程/科普类建议按「章节数」列取高值（如 10–30 分钟教程参考 ≥6 章），但章节可合并叙述、按实际内容划分，不必为凑数字拆分。
- 视觉型短视频（8–30 秒的动图、对比、卡点、纯画面无口播）转录结果可能为空，属正常现象，不作为质量缺陷；其内容来源是画面事实与图注，而非臆造口播。
- 表格中的配图数为常规区间，增强版可突破上限（见「完整版 / 增强版 HTML」）；源资产缺失时允许少于下限，但必须在正文写明「本地截图缺失」。

### 生成后反模板门禁

在提交前对每篇文章运行以下失败即阻断的检查；不要用“已生成页面”代替检查：

- 正文不得包含 `要点详解`、`核心主题：`、`教程要点：` + 箭头串联口播等批量模板残留。（页面结构里的 `.summary-row` 样式类名除外，但行内文案不得复读。）
- 章节标题不得使用“核心内容”“操作演示”“相关技巧”“进阶设置与优化”等泛化标题；标题必须包含视频中的对象、方法或判断。
- **内容要点必须是有逻辑的判断句**：每条 `strong`（小标题）与后随 `<p>`（要点）不得全文相同；禁止把「我之前说过一个观点」「我不知道大家还记不记得」等口头禅写进要点/总步骤/总结。
- **优先作品描述里的结构化要点**，口播只作时间线证据；不得把 Whisper 碎片直接粘成导语、章节标题或行动清单。
- 每个 `figure` 必须有存在的本地图片、具体 `alt` 和含时间的图注；截图数量参考「视频时长分档」表，但以是否覆盖全部知识点为准，不得因缺图注、坏图等原因遗留残图。源资产缺失时允许少于该档参考值，并必须在正文写明「本地截图缺失」。纯图文笔记改为：图注用页码，`<img>` 数量必须等于 `image_count`，缺任何一页都阻断发布。
- 检测到英文句、繁体字、`...`/`…`、占位标题 `XiaoHongShu video #`、连续乱码词或未完成句时，阻断发布并进入术语复核。
- HTML 的章节数与编辑字符量参考「视频时长分档」表（如视觉型短视频 ≥1 章/200 字、短中视频 ≥3 章/800 字、长视频 ≥6 章/1500 字、超长视频 ≥8 章/2500 字）；数字不达标时先按实际内容判断是否详实，**硬性底线**是：正文不得由转录拼接构成、必须覆盖完整视频时段、没有模板空话和未完成句。
- 所有专业性、安全性或产品参数结论必须标明来源层级：视频演示、视频作者观点、或可核验画面；无法验证的数字、法规、寿命和性能承诺必须删除或标为未核实。
- **自动化门禁（必跑）**：`python3 scripts/check-editorial-quality.py`（默认扫 `docs/*-图文实录.html` 全库与 `index.json` 摘要，可加 slug 前缀缩小范围；`--report` 打印每篇自写占比）。任何新建/重建/润色批次在合并前都必须 `fail=0`，GitHub Pages 部署前也会跑同一门禁。它以页面自带的完整转录和图注为对照，拦截：
  - 拼装模板句（「画面上先后出现」「同一时段口播说到」等）
  - 正文自写占比 <40% 或自写 <150 字（逐字出现在转录/图注里的分句、「」里的原话不算自写）
  - 章节标题过半直接取转录/字幕原句；「总结」照搬章节标题或原句
  - 60 秒以上视频的章节按时长机械等分
  - `index.json` 摘要是「『标题』：原帖文案」或由转录原句拼成
- **历史存量**：`scripts/editorial-baseline.txt` 登记 2026-12-15 门禁升级时已不达标的文章，只告警不阻断。重写一篇就删一行；**名单只许减少**（部署检查会拦截新增条目），新文章不得加入。

### A. HTML 图文实录：按视频发生顺序展开

写作语气自然、轻松、偏纪实，保留视频的推进感：

1. **内容要点（提炼总结，严禁逐段罗列）**：阅读全部转录后，用简体中文将视频内容归纳为一段开场导语 + 按主题分组的要点列表。每组必须包含：
   - 主题标签（如"原理说明""操作步骤""避坑提醒"等，而非原文关键词拼接）
   - 该主题涉及的起止时间范围
   - 用自然语言概括的核心信息（选最具代表性的 1-2 句原话或归纳表述）
   
   **硬约束：不得**把 Whisper segments 逐条罗列为内容要点。如果转录有 100 段，内容要点最多 8 个主题组，每组一段概括，不是 100 行时间标记。内容要点和"详细文字转录"的功能必须明确分离——前者是归纳，后者是原文逐段存档。
2. **开场背景**：UP 主为什么谈这个主题，当时面对什么场景；没有证据时明确写“视频未交代”，不得补写。
3. **章节实录**：按时间顺序讲清每一段发生了什么。每个章节均须包含时间范围、描述性小标题、至少一段完整叙述；有可见操作、界面、动作、产品或前后对比时，必须写明其变化与作用，而非只说“展示了画面”。
4. **人物与语气**：区分说话人；争议观点明确标注为个人立场
5. **关键画面**：把界面、产品、图表、操作或对比截图放在对应叙述旁
6. **完整转录**：页面末尾逐段呈现全部非空 Whisper segments 和时间戳

HTML 可以解释必要背景，但不应把叙事切碎成大量分析卡片。它回答的是：“视频具体说了什么、展示了什么、前后如何发展？”章节数量参考「视频时长分档」表（视觉型短视频至少 1 个画面驱动章节，普通短视频至少 2 个，90 秒及以上至少 3 个，超长视频至少 8 个），但按实际内容划分，不必为凑数字拆分章节。若素材确实只有一个连续操作，按操作阶段拆分，并在文中说明没有明显段落切换。

纯图文笔记改用页序，不用时间线：导语回答标题问题，然后一页一节（原图 + 图片理解），文末同一篇里汇总结论。章节数等于图片张数加文末汇总，不得把多页并成一张代表图。

### B. SVG 理性分析：跨时间重组观点

打散原视频顺序，按概念和论证关系重新组织：

1. **核心命题**：视频真正试图回答的问题
2. **核心脉络图**：问题、判断、证据、结论之间的关系
3. **观点卡片**：每张回答「在讲什么 → 关键理解 → 怎么用 → 原文依据」
4. **行动清单**：3-5 项可以立即执行的操作
5. **避坑总结**：陷阱、误区和不要做的事
6. **横向对比**：多产品、方法或观点并列时必须做表格
7. **方法边界**：说明结论适用条件、上限、反例和例外
8. **立场分层**：明确区分可验证事实、UP 主观点和基于原文的推断

SVG 应信息密度高、措辞克制，不把 UP 主的主观判断写成客观事实。它回答的是：“这些内容之间是什么关系，证据是否支撑结论，读者应如何决策？”

SVG 的模块数量同样参考「视频时长分档」表：视觉型短视频（<30 秒或 `segments` ≤3）允许合并为 2–3 个模块（如「核心对比 + 关键结论」），避免空泛；长视频（>10 分钟）观点卡片建议不少于 4 张；超长视频（>30 分钟）建议至少覆盖 5 个分析主题。核心命题、行动清单与避坑总结对任何长度都是必需模块，不得因短视频而省略。

### 共同证据规则

- 两个产物都标注关键时间戳
- 关键原话必须忠于转录，用 `.quote` 标注
- 有争议的结论保留原立场并说明证据强弱
- 不补充视频未表达的事实；必要的外部背景必须明确标为“补充资料”
- 同一个结论在 HTML 与 SVG 中不得互相矛盾

---

## Step 5：提取 HTML 关键截图

截图用于补充文字难以表达的界面、产品细节、图表、操作步骤和前后对比，不用于装饰。

```bash
mkdir -p "docs/assets/{slug}"
ffmpeg -ss "HH:MM:SS.mmm" -i "{视频文件}" -frames:v 1 \
  -vf "scale='min(1280,iw)':-2" -q:v 2 \
  "docs/assets/{slug}/shot-01.jpg"
```

要求：

- 配图数量参考「视频时长分档」表（视觉型短视频 1–3 张、普通短视频 2–4 张、长视频 8–12 张、超长视频 12–20 张），每张对应一个内容节点，最终以是否覆盖全部知识点为准；增强版可突破上限，见「完整版 / 增强版 HTML」
- 静态或纯音频视频至少保留 1 张代表画面，并在图注说明画面长期不变
- 文件按顺序命名为 `shot-01.jpg`、`shot-02.jpg`……
- 检查黑屏、模糊、转场和字幕遮挡，必要时前后微调 0.5-2 秒
- 使用本地相对路径，不引用平台远程图片，不嵌入 base64
- 每张图必须有准确 `alt` 和带时间戳的 `figcaption`

### 提取与选图建议

- **预览 → 抽帧 → 拼图 → 精选**：先抽低分辨率全片预览帧，再用拼图（`ffmpeg` `hstack`/`vstack`）批量审阅，确认画面内容后，再对选定时刻提取全尺寸帧。避免反复单帧读取浪费时间。
- **“大屏幕/示例照片”时刻优先**：教学类视频的“请看大屏幕”瞬间是最高价值配图素材，应精确定位并抽取全尺寸帧。
- **中间产物一律放 `_work/`**：预览帧、密集抽帧、拼图网格等过程文件统一放在仓库根目录 `_work/`（已被 `.gitignore` 忽略，不会误提交）。最终只把精选后的图片复制进 `docs/assets/{slug}/`。
- **增强版配图可突破 8 张上限**：完整版/增强版文章按知识点配图，可到 15–20 张甚至更多，文件名可用语义化命名（`pose-squat-back.jpg` 等），但仍须逐张有准确 `alt` 和带时间戳图注。

---

## Step 6：生成 HTML 图文实录

创建临时脚本 `generate-{slug}-html.mjs`，输出 `docs/{slug}-图文实录.html`。页面必须独立、响应式，不依赖远程 CSS、JavaScript 或字体。

### 转录渲染骨架

```javascript
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const DIR = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(DIR, 'docs', '{slug}-图文实录.html');
const whisper = JSON.parse(fs.readFileSync(path.join(DIR, '{slug}.json'), 'utf8'));

function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');
}

function timestamp(seconds) {
  const total = Math.max(0, Math.floor(Number(seconds) || 0));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  return hours
    ? `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')}`
    : `${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

const segments = (whisper.segments || []).filter(
  segment => String(segment.text || '').trim()
);

const transcript = segments.map((segment, index) => `
  <li class="transcript-row" id="transcript-${index + 1}">
    <time datetime="PT${Math.floor(segment.start || 0)}S">${timestamp(segment.start)}</time>
    <p>${escapeHtml(segment.text.trim())}</p>
  </li>
`).join('');

const CSS = `/* 完整页面样式 */`;
const documentaryBody = `<!-- 按时间展开的图文实录 -->`;

const html = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="{一句话纪实摘要}">
  <title>{视频标题}｜图文实录</title>
  <style>${CSS}</style>
</head>
<body>
  <main class="container">
    ${documentaryBody}
    <section class="transcript-section" id="transcript">
      <details class="transcript-collapsible">
        <summary>详细文字转录</summary>
        <div class="transcript-body">
          <p class="transcript-note">以下内容按 Whisper 原始分段完整呈现，可能包含识别误差。</p>
          <ol class="transcript-list">${transcript}</ol>
        </div>
      </details>
    </section>
  </main>
  <script>(function(){var d=document.querySelector(".transcript-collapsible");if(!d)return;function open(){d.setAttribute("open","")}document.querySelectorAll('a[href="#transcript"]').forEach(function(a){a.addEventListener("click",open)});if(location.hash==="#transcript")open()})();</script>
</body>
</html>`;

fs.writeFileSync(OUT, html, 'utf8');
console.log('Generated:', OUT, 'segments:', segments.length);
```

### HTML 页面结构

```html
<main class="container">
  <header><!-- 标题、元数据、纪实导语、原视频链接 --></header>
  <article class="documentary">
    <!-- 内容要点：提炼总结，不是逐段转录！ -->
    <h2>内容要点</h2>
    <p>{开场导语：一句话概括视频类型和核心主题}</p>
    <h3>知识结构</h3>
    <div class="summary-row">
      <span class="time-marker">[MM:SS→MM:SS]</span>
      <div>
        <strong>{主题标签，如「原理说明」「操作步骤」}</strong>
        <p>{用自然语言概括的核心信息，选 1-2 句最具代表性的话}</p>
      </div>
    </div>
    <!-- 重复最多 8 个 summary-row -->
    <div class="takeaway-box">
      <strong>总结</strong>
      <p>{核心结论或要点（一两句话）}</p>
    </div>

    <section class="story-section"><!-- 按时间推进的详细叙述 --></section>
    <figure>
      <img src="assets/{slug}/shot-01.jpg" alt="{准确描述}" loading="lazy">
      <figcaption class="cap-bilingual">
        <div class="cap-zh">[01:23] {画面内容及上下文}</div>
        <div class="cap-en">
          <button class="cap-speak" data-audio="audio/{图注md5前12位}.mp3" type="button" aria-label="Play English audio">🔊</button>
          <span>{图注英文翻译}</span>
        </div>
        <audio class="cap-audio" src="audio/{图注md5前12位}.mp3" preload="none"></audio>
      </figcaption>
    </figure>
  </article>
  <section class="transcript-section" id="transcript">
    <details class="transcript-collapsible">
      <summary>详细文字转录</summary>
      <div class="transcript-body">
        <p class="transcript-note">…</p>
        <ol class="transcript-list">…</ol>
      </div>
    </details>
  </section>
</main>
```

### HTML 基础样式

```css
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;font-family:"PingFang SC","Microsoft YaHei",sans-serif;line-height:1.8;color:#292524;background:#fafaf9}
.container{width:min(960px,100%);margin:0 auto;padding:48px 32px 80px}
.documentary{font-size:17px}
.story-section{margin:48px 0}
img{display:block;max-width:100%;height:auto}
figure{margin:28px 0;background:#fff;border-radius:16px;overflow:hidden;box-shadow:0 4px 20px rgba(41,37,36,.1)}
figcaption{padding:14px 18px;color:#57534e}
.cap-bilingual .cap-zh{font-size:14px;line-height:1.7}.cap-bilingual .cap-zh .time-badge{font-weight:700;color:#b45309;margin-right:6px}.cap-bilingual .cap-en{display:flex;align-items:flex-start;gap:10px;margin-top:8px;padding-top:8px;border-top:1px dashed #e7e5e4;color:#0f766e;font-size:14px;line-height:1.7}.cap-speak{flex:none;width:34px;height:34px;border:none;border-radius:50%;background:#0f766e;color:#fff;font-size:14px;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;transition:transform .15s,background .2s}.cap-speak:hover{background:#115e59;transform:scale(1.08)}.cap-speak.playing{background:#b45309;animation:capPulse 1s infinite}@keyframes capPulse{0%,100%{opacity:1}50%{opacity:.55}}
.transcript-list{list-style:none;padding:0}
.transcript-row{display:grid;grid-template-columns:72px 1fr;gap:16px;padding:14px 0;border-bottom:1px solid #e7e5e4}
.transcript-row time{font-variant-numeric:tabular-nums;color:#b45309;font-weight:700}
.transcript-row p{margin:0}
.transcript-collapsible{border:none;margin:0;padding:0}
.transcript-collapsible summary{display:flex;align-items:center;gap:10px;cursor:pointer;list-style:none;user-select:none;font-size:24px;font-weight:700;color:#1c1917;margin:0;padding-bottom:8px;border-bottom:2px solid #e7e5e4}
.transcript-collapsible summary::-webkit-details-marker,.transcript-collapsible summary::marker{display:none}
.transcript-collapsible summary::before{content:"▶";font-size:12px;color:#b45309;transition:transform .2s;flex-shrink:0}
.transcript-collapsible[open] summary::before{transform:rotate(90deg)}
.transcript-collapsible[open] summary{margin-bottom:16px}
.transcript-collapsible .transcript-body{margin-top:0}
.summary-row{display:flex;gap:12px;padding:16px 20px;background:#fff;border-radius:12px;margin-bottom:12px;box-shadow:0 2px 12px rgba(0,0,0,.04);align-items:flex-start}
.summary-row .time-marker{flex-shrink:0;margin-top:2px}
.summary-row strong{display:block;font-size:16px;color:#1c1917;margin-bottom:4px}
.summary-row p{color:#57534e;margin:0;font-size:15px}
.takeaway-box{background:#eff6ff;border-left:4px solid #3b82f6;border-radius:12px;padding:16px 20px;margin-top:20px}
.takeaway-box strong{display:block;font-size:16px;color:#1e40af;margin-bottom:6px}
.takeaway-box p{color:#3b82f6;margin:0;font-size:15px}
h3{font-size:20px;font-weight:700;color:#1c1917;margin:28px 0 14px}
@media(max-width:640px){
  .container{padding:28px 18px 56px}
  .transcript-row{grid-template-columns:56px 1fr;gap:10px}
}
```

运行：

```bash
node "generate-{slug}-html.mjs"
```

### 图注双语与朗读音频（强制）

每个 `figcaption` 必须是中英对照结构（见上方 HTML 页面结构），中文图注为主文案，英文行为其翻译，并配 🔊 朗读按钮播放英文。这是发布标准，不允许生成只有中文的单语图注。

翻译与音频按全站共享资产处理：

- **翻译表 `translations.json`**：`{中文图注: 英文翻译}`，按图注文本精确匹配，跨视频复用。新图注先查表：命中直接复用，未命中翻译后追加进表。
- **音频 `docs/audio/{md5(中文图注)[:12]}.mp3`**：用 `edge-tts`（`en-US-JennyNeural`）按英文翻译合成，按图注哈希命名实现全局去重；同一图注的多个视频共用一份音频。
- **增强脚本**（幂等、可全量重跑）：
  - `scripts/extract-captions.py`：从全部 HTML 提取图注，重建 `caption-extract.json` 翻译清单
  - `scripts/gen-caption-audio.py`：读取 `translations.json`，对缺音频的图注用 edge-tts 批量生成，已存在则跳过（可续跑）
  - `scripts/enhance-captions-html.py`：把 HTML 中的单语 `figcaption` 重写为中英对照，并注入 `cap-en-style` 样式与 `cap-en-script` 播放脚本

**全量扫描副作用（2026-08 b45 批次实战）**：三个脚本都按 `docs/*-图文实录.html` 全量扫描，`enhance-captions-html.py` 会把缺少增强块的旧文章（其他批次）也注入样式与脚本，产生无关 git diff（b45 批次一次误改 14 个 b42 旧文件，需逐个还原）。批处理运行后必须用 `git status` 核对并还原无关改动（`git checkout -- <无关文件>`）；只处理单篇时可临时给脚本加 slug 白名单过滤。

**执行顺序（不可颠倒）**：`gen-caption-audio.py` 用 `<figcaption>` 正则匹配单语图注，无法识别已增强的 `class="cap-bilingual"`。因此必须**先在未增强 HTML 上运行 `gen-caption-audio.py` 生成音频，再运行 `enhance-captions-html.py` 增强图注**。若顺序颠倒导致音频缺失，先重新生成 HTML（或还原未增强版本），再按正确顺序执行。

页面底部还需注入图注播放脚本（与转录展开脚本并存于 `</body>` 前）：

```html
<script id="cap-en-script">
(function(){
  function stopOthers(except){
    document.querySelectorAll('.cap-audio').forEach(function(a){if(a!==except){a.pause();a.currentTime=0;}});
    document.querySelectorAll('.cap-speak.playing').forEach(function(b){if(!except||b.dataset.audio!==except.dataset.audio){b.classList.remove('playing');}});
  }
  document.addEventListener('click',function(e){
    var btn=e.target.closest('.cap-speak');
    if(!btn)return;
    var cap=btn.closest('.cap-bilingual');
    if(!cap)return;
    var au=cap.querySelector('.cap-audio');
    if(!au)return;
    if(au.paused){stopOthers(au);btn.classList.add('playing');au.play();}
    else{au.pause();au.currentTime=0;btn.classList.remove('playing');}
  });
  ['pause','ended'].forEach(function(ev){
    document.addEventListener(ev,function(e){
      if(e.target.classList&&e.target.classList.contains('cap-audio')){
        var cap=e.target.closest('.cap-bilingual');
        if(cap){var b=cap.querySelector('.cap-speak');if(b)b.classList.remove('playing');}
      }
    },true);
  });
})();
</script>
```

发布注意：

- 默认用 `python3 scripts/enhance-captions-html.py` 对已生成 HTML 做后处理，保证图注双语结构统一，不必手写。
- `docs/audio/` 与 `translations.json` 必须随文章一起提交（`.gitignore` 已放行 `docs/audio/*.mp3`、`docs/audio/{slug}/*.mp3` 与 `translations.json`）；不提交则 GitHub Pages 上无法播放朗读。
- 转录区必须使用 `<details class="transcript-collapsible">` 且**默认不带 `open` 属性**（折叠），由导航点击或 `#transcript` 锚点展开；防止整页转录平铺。

---

## Step 6.5：可选产出「场景英译」英文学习卡（`html_en`）

当用户对简单英文翻译版不满意、或明确要求按 `language_paraphrase` 方式学习时，可额外产出 `docs/{slug}-场景英译.html` 作为 `outputs.html_en`，覆盖（或替代）旧的纯翻译英文页。参考实现：`docs/makeup-class-prep-场景英译.html` 与生成脚本 `scripts/gen-scene-en-makeup.py`。

页面为交互式场景英译学习卡，必须包含：

1. **Hero 头部**：封面图 + 中文标题 + 英文副标题 + meta chips（日期/平台/时长/场景数/单词点读提示）+ 朗读速度选择 + 停止朗读 + 中文语音讲解按钮（`data-audio` 指向 `audio/{slug}/narration.mp3`）
2. **侧边栏场景地图**：每个场景有编号徽章、中文标题、时间范围和英文标题，可点击跳转
3. **场景卡片**（4–12 个，按口播/步骤/活动切分）：
   - 顶部 S 编号 + 时间范围 + 「朗读整个场景」按钮
   - 场景截图（复用 `docs/assets/{slug}/shot-XX.jpg` 或按需抽帧）
   - 中文场景标题 + 英文场景标题
   - 情境说明 `context`（谁在哪、要完成什么 + 语域标注）
   - 逐句中英对照：中文原文（ASR 已校正）→ 地道英文 + 每句「朗读本句」按钮 + **必填表达提示**（`<p class="note">`：关键词 → 英文对照 + 语境说明）
   - `Paraphrase & Chunks` 可折叠：每组「中文意图 → 英文替换说法」+ chunk 拆解，每场景 ≥2 组
4. **今日可练**：4 个口头替换练习（中文意图 + 英文例句 + 朗读按钮）
5. **避坑**：4 组 `✕ 直译腔 → ✓ 地道说法 + 解释`
6. **认知转变**：3 组「以前 → 新」三列对照
7. **单词点读**：英文长词（≥8 字母）与硬词表自动标记为下划线可点按钮，用 Web Speech API 发音；硬词表按主题定制 ≥20 词
8. **页脚**标注「ASR 专有名词已按语境校正 · 场景/句子朗读使用 edge-tts · 单词发音使用浏览器 Web Speech API」

音频统一用 `edge-tts` 预生成到 `docs/audio/{slug}/`：

| 文件 | 语音 | 用途 |
|------|------|------|
| `narration.mp3` + `narration.txt` | `zh-CN-XiaoxiaoNeural` | 中文讲解旁白 |
| `s{N}.mp3` | `en-US-JennyNeural` | 「朗读整个场景」 |
| `s{N}-{idx:02d}.mp3` | 同上 | 逐句朗读 |
| `practice-{idx}.mp3` | 同上 | 练习句朗读 |
| `manifest.json` | — | 音频清单 |

**禁止静态 `<audio>` 元素**：统一用 `data-audio` 按钮 + JS `new Audio()` 按需加载，避免整文件预加载卡死页面。

编辑约束：

- 中文原文必须基于已校正转录，不得凭空编造；ASR 同音错字（如「鼓球→琢磨」）在页脚注明
- 英文翻译为地道口语，不是逐字直译；主目标是从视频里学「场景式英文表达」，不是视频内容总结
- 删除被替换的旧英文页（如 `*-图文实录-en.html`），并更新 `index.json` 的 `outputs.html_en`，中文图文实录页的英文链接同步指向新页
- 更新 `index.json` 时建议增加 `"html_en_type": "scene-english"` 便于前端识别

### 批量场景英译流水线（10 篇一批）

一次处理多篇时，固定按以下 5 步推进，每步都是独立脚本、幂等可续跑：

1. **提取转录**（不重新下载/转写，避免限流）：从已发布的中文图文实录页提取带时间戳文本，作为场景切分的证据源：

   ```bash
   python3 scripts/html-transcript-to-text.py {slug} > /tmp/bXX/{slug}.txt
   ```

   同时对照 `docs/index.json` 取 URL、时长、`docs/assets/{slug}/` 的截图文件数。
2. **建 JSON**：编写一次性脚本 `scripts/create-bXX-json.py`，生成 `scripts/scene-data/{slug}.json`。scene 结构与 Step 6.5 定义一致（含 `sentences` 三元组、`paraphrase`、`speak` 等）。
3. **补全**：编写一次性脚本 `scripts/fix-bXX-json.py` 为 JSON 填充 `practice`（4 组）、`pitfalls`（4 组）、`shifts`（3 组）、`difficult_words`（≥20）、`footer_notes`。
4. **生成音频 + HTML**：

   ```bash
   python3 scripts/gen-scene-en.py --slug={slug}      # 音频 + HTML
   python3 scripts/validate-scene-json.py {slug}      # JSON 语法兜底校验
   ```

5. **链接 + 索引**：`python3 scripts/link-scene-en.py {slug1} {slug2} ...`，自动给中文图文实录页注入 `English Version` 链接，并写入 `index.json` 的 `outputs.html_en` 与 `outputs.html_en_type: "scene-english"`。

批量硬约束（443 篇执行中验证的经验）：

- **场景数必须 ≤ 该视频截图数**：`scene_imgs` 与 `scenes` 等长，复用 `docs/assets/{slug}/` 的截图。截图不够时压缩场景（合并相邻内容），不得复用同一张图。
- **转录太短或纯歌词/配乐时，用图文实录页的 `figcaption`（图注）重建场景**，而不是臆造口播；页脚注明「ASR 专有名词已按语境校正」。
- `shifts` 必须为二元组 `["以前", "新"]`，`paraphrase` 必须为二元组 `["中文意图", "英文替换说法"]`，`sentences` 为 `["中文", "英文", "提示"]` 三元组——三者长度不符都会让 `gen-scene-en.py` 解包失败（2026-08 b45 批次 4 篇因 `paraphrase` 混入第三元素而中断）。
- **批量生成前先全量校验，再逐篇生成**：逐篇跑 `validate-scene-json.py` 会留下“前一篇崩了导致后续没跑”的静默缺口。批量时先对全部 `scripts/scene-data/{slug}.json` 连续校验（无报错才进入生成），再逐篇 `gen-scene-en.py --slug={slug}`，最后用「每篇三类产物齐全 + HTML 内音频/图片引用存在」的脚本兜底检查。
- 音频按 `docs/audio/{slug}/` 组织（`narration.mp3` + `s{N}.mp3` + `s{N}-{idx:02d}.mp3` + `practice-{idx}.mp3` + `manifest.json`），`gen-scene-en.py` 已存在则跳过、可续跑。

---

## Step 7：生成 SVG 理性分析

创建临时脚本 `generate-{slug}-svg.mjs`，必须调用仓库中的 `svg-auto-height.mjs`，输出 `docs/{slug}-理性分析.svg`。

### SVG 脚本骨架

```javascript
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildSvg } from './svg-auto-height.mjs';

const DIR = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(DIR, 'docs', '{slug}-理性分析.svg');
const CSS = `/* 使用下方完整 SVG CSS */`;
const body = `<!-- 使用下方分析框架 -->`;

const { svg, height } = await buildSvg({ css: CSS, body, width: 1320 });
fs.writeFileSync(OUT, svg, 'utf8');
console.log('Generated:', OUT, 'height:', height);
```

### SVG 分析框架

```html
<div class="container">
  <h1>{视频标题}</h1>
  <div class="meta"><!-- 标签、时长、分析视角 --></div>
  <div class="summary-line">{一句话核心判断}</div>
  <div class="timeline"><!-- 关键证据时间轴 --></div>

  <div class="map">
    <h2>核心脉络</h2>
    <div class="diagram"><!-- 问题 → 证据 → 判断 → 行动 --></div>
  </div>

  <div class="correction"><!-- 常见误解与认知纠偏 --></div>

  <div class="section">
    <h2 class="sec-title">{分析主题}</h2>
    <div class="card"><!-- 通用概念与证据 --></div>
    <div class="card card-purple"><!-- UP 主观点，明确立场 --></div>
    <div class="card card-orange"><!-- 风险和避坑 --></div>
  </div>

  <div class="card"><table><!-- 横向比较与选择条件 --></table></div>

  <div class="conclusion">
    <h2>总结与行动</h2>
    <h3>核心要点</h3>
    <h3>行动清单</h3>
    <h3>关键认知转变</h3>
  </div>
</div>
```

### 完整 SVG CSS

```css
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:"PingFang SC","Microsoft YaHei",sans-serif;background:linear-gradient(135deg,#f8fafc,#e2e8f0);padding:48px 60px;color:#1e293b}
.container{max-width:1200px;margin:0 auto}
h1{font-size:36px;font-weight:900;background:linear-gradient(135deg,#1e40af,#3b82f6);-webkit-background-clip:text;-webkit-text-fill-color:transparent;margin-bottom:8px}
h2{font-size:26px;font-weight:700;color:#1e40af;margin:32px 0 16px;padding-bottom:8px;border-bottom:2px solid #e2e8f0}
h3{font-size:20px;font-weight:700;color:#334155;margin-bottom:12px}
p{font-size:16px;line-height:1.8;color:#475569;margin-bottom:10px}
ul,ol{padding-left:24px;margin:8px 0}
li{font-size:15px;line-height:1.8;color:#475569;margin-bottom:6px}
.tag{display:inline-block;padding:4px 14px;border-radius:20px;font-size:13px;font-weight:600;margin-right:8px}
.tag-blue{background:#dbeafe;color:#1e40af}
.tag-green{background:#d1fae5;color:#065f46}
.tag-orange{background:#ffedd5;color:#9a3412}
.tag-purple{background:#ede9fe;color:#6b21a8}
.tag-red{background:#fee2e2;color:#991b1b}
.tag-gray{background:#f1f5f9;color:#64748b}
.meta{margin:12px 0 20px}
.summary-line{font-size:18px;line-height:1.7;color:#334155;padding:20px 24px;background:#fff;border-radius:12px;border-left:4px solid #3b82f6;margin-bottom:20px;box-shadow:0 2px 12px rgba(0,0,0,.04)}
.timeline{background:#fff;border-radius:16px;padding:24px 28px;margin-bottom:24px;box-shadow:0 2px 12px rgba(0,0,0,.04)}
.timeline h3{color:#1e40af;margin-bottom:12px}
.timeline-item{display:flex;align-items:baseline;padding:8px 0;border-bottom:1px solid #f1f5f9}
.timeline-time{font-size:14px;font-weight:700;color:#3b82f6;min-width:70px;font-variant-numeric:tabular-nums}
.timeline-text{font-size:15px;color:#475569}
.map{background:#fff;border-radius:20px;padding:36px;margin-bottom:28px;box-shadow:0 4px 24px rgba(0,0,0,.06)}
.map h2{font-size:24px;margin-top:0;border-bottom:none;padding-bottom:0}
.diagram{display:flex;align-items:center;justify-content:center;gap:20px;flex-wrap:wrap;padding:20px 0}
.node{background:linear-gradient(135deg,#eff6ff,#dbeafe);border:2px solid #93c5fd;border-radius:16px;padding:20px 28px;text-align:center;min-width:160px;font-weight:700;font-size:16px;color:#1e40af}
.node-green{background:linear-gradient(135deg,#ecfdf5,#d1fae5);border-color:#6ee7b7;color:#065f46}
.node-orange{background:linear-gradient(135deg,#fff7ed,#ffedd5);border-color:#fdba74;color:#9a3412}
.arrow{font-size:24px;color:#94a3b8}
.correction{background:linear-gradient(135deg,#fef3c7,#fef9c3);border-left:4px solid #f59e0b;padding:20px 24px;border-radius:12px;margin-bottom:24px}
.correction h3,.correction p{color:#92400e}
.section{margin-bottom:32px}
.sec-title{font-size:22px;font-weight:700;color:#1e40af;margin-bottom:16px;padding-left:16px;border-left:4px solid #3b82f6}
.card{background:#fff;border-radius:16px;padding:32px;margin-bottom:20px;box-shadow:0 4px 24px rgba(0,0,0,.06);border-left:5px solid #3b82f6}
.card.card-green{border-left-color:#10b981}
.card.card-orange{border-left-color:#f59e0b}
.card.card-purple{border-left-color:#8b5cf6}
.card.card-red{border-left-color:#ef4444}
.card h3{font-size:20px;font-weight:700;color:#1e40af;margin-bottom:12px}
.card .highlight{background:#fef3c7;padding:12px 16px;border-radius:10px;margin:12px 0;font-size:15px;color:#92400e;border-left:4px solid #f59e0b}
.card .quote{background:#f8fafc;padding:12px 16px;border-radius:10px;margin:12px 0;font-size:15px;color:#64748b;border-left:4px solid #cbd5e1;font-style:italic}
.card .relation{background:#f0fdf4;padding:10px 14px;border-radius:10px;margin:8px 0;font-size:14px;color:#166534}
.card .pitfall{background:#fef2f2;padding:12px 16px;border-radius:10px;margin:12px 0;font-size:15px;color:#991b1b;border-left:4px solid #ef4444}
.card .action,.card .insight{background:#eff6ff;padding:12px 16px;border-radius:10px;margin:12px 0;font-size:15px;color:#1e40af;border-left:4px solid #3b82f6}
.speaker{display:inline-block;font-size:13px;font-weight:600;padding:2px 10px;border-radius:12px;margin-right:8px}
.speaker-host{background:#dbeafe;color:#1e40af}
.speaker-guest{background:#ede9fe;color:#6b21a8}
table{width:100%;border-collapse:collapse;margin:16px 0;font-size:15px}
th{background:#f1f5f9;padding:12px 16px;text-align:left;font-weight:700;color:#1e40af;border-bottom:2px solid #cbd5e1}
td{padding:12px 16px;border-bottom:1px solid #e2e8f0;color:#475569;vertical-align:top}
tr:nth-child(even) td{background:#fafbfc}
.conclusion{background:linear-gradient(135deg,#1e40af,#3b82f6);color:#fff;border-radius:20px;padding:36px;margin-top:32px}
.conclusion h2{font-size:26px;font-weight:800;margin-top:0;margin-bottom:16px;padding-bottom:8px;border-bottom:1px solid rgba(255,255,255,.2);color:#fff}
.conclusion h3{font-size:18px;font-weight:700;color:rgba(255,255,255,.9);margin:20px 0 10px}
.conclusion p,.conclusion li{color:rgba(255,255,255,.9);font-size:15px}
.footer{text-align:center;color:#94a3b8;font-size:13px;padding:32px 0 16px}
.source-link{color:#3b82f6;font-size:14px;text-decoration:none;margin-bottom:24px;display:inline-block}
.key-data{display:inline-block;background:#1e40af;color:#fff;padding:2px 8px;border-radius:4px;font-size:13px;font-weight:700;margin-right:4px}
```

运行：

```bash
node "generate-{slug}-svg.mjs"
```

XML 注意事项：

- HTML 注释中禁止连续双连字符
- 文本中的裸 `<` 必须写为 `&lt;`
- `buildSvg()` 会修复裸 `&` 和 `<br/>`，但生成后仍需 XML 解析检查

---

## Step 8：双产物质量自检

### HTML 图文实录

- [ ] 包含 `<!DOCTYPE html>`、`lang="zh-CN"` 和 viewport
- [ ] 标题、导语、内容要点、章节叙述、图注和正文编辑文案均为简体中文；原始外语/繁体引文紧随简体中文释义
- [ ] 已跑通 `python3 scripts/check-editorial-quality.py`（`fail=0`）
- [ ] 所有非空 Whisper segments 均按原顺序和时间戳出现
- [ ] **「内容要点」是真正的提炼总结**，不是逐段时间标记堆砌：长视频按 ≤8 个主题分组并标注时间范围，短视频为单段概括；禁止标题与要点全文复读，禁止口头禅进要点/总步骤
- [ ] 内容要点、章节和截图共同覆盖完整视频时段；不得遗漏结尾结论、关键转折、演示结果或前后对比
- [ ] 每个章节有具体标题、时间范围和完整叙述；不存在关键词拼贴、模板空话、未完成句、`...`/`…` 截断或重复的泛化标题
- [ ] 内容主要按视频时间顺序展开，语气自然，不写成分析卡片堆叠
- [ ] 截图数量参考「视频时长分档」表并与内容相称，每张都有准确 alt 和时间戳图注；知识章节必须有对应配图，不因数字而取舍。纯图文笔记改为：正文按页序嵌入 `docs/assets/{slug}/` 的全部 jpg，张数等于 `meta.json` 的 `image_count`
- [ ] 视频图注时间徽章均为合法 `MM:SS`（秒 00–59），不存在 `00:70` 这类越界值（可对 `shots-*.json` 的 `time` 批量校验）。纯图文笔记的图注徽章是页码（如 `3/7`），不编造时间戳
- [ ] 每个图注都是中英对照（`.cap-bilingual`）：中文图注 + 英文翻译行 + 🔊 朗读按钮
- [ ] 每个朗读按钮的 `data-audio` 都对应 `docs/audio/` 下真实存在且已提交的 MP3；`translations.json` 已更新并提交
- [ ] 桌面端与 375px 宽度均无横向溢出
- [ ] 所有图片、页内锚点和原视频链接有效

### SVG 理性分析

- [ ] 每张卡片说明内容、理解、用法和原文依据
- [ ] 有核心脉络图、关键证据时间轴、行动清单与避坑总结
- [ ] 多产品或方法并列时有对比表
- [ ] 每个结论说明适用边界，并区分事实、观点和推断
- [ ] 结论区包含核心要点、行动清单和认知转变
- [ ] SVG 高度正常，可通过 XML 解析，无错配标签和内容截断

### 成对一致性

- [ ] 两个产物标题、视频来源、时长和关键事实一致
- [ ] HTML 保留过程，SVG 重组关系，二者没有大段机械重复
- [ ] 同一观点没有相互矛盾的归因、数字或结论
- [ ] 两个文件均生成成功后，才写入成功的索引条目
- [ ] `index.json` 摘要为简体中文、≤120 字、语义完整且不含 HTML 实体、转录碎片或截断省略号

### 独立语义复核（强制，门禁通过不等于合格）

`check-editorial-quality.py` 只能拦住模板和拼贴，判断不了「有没有读懂」。每轮写完后，**另开一个没有参与写作的高能力模型（子代理）**做复核。写稿仍须读完全部转录分段；复核为省 token，按下面的短流程执行。

1. **抽样**：本轮全部文章（每轮 ≤10 篇，因此即全量复核）；修旧文批次同样全量
2. **首轮方法**：复核者先只读带时间戳的转录 `.txt` 或 HTML 底部转录，以及原图/截图；独立写出核心问题、核心结论和论证步骤后，再读成品并打分。不必把完整 Whisper JSON 读进上下文。截图先核对文件名、时间戳和图注，再抽看 3–4 张，外加正文点名的图表或数字画面。
   - **结论准确**：总结与摘要是否就是视频的核心结论，有无编造或曲解
   - **脉络完整**：章节是否覆盖论证的每一步，顺序和因果是否讲清
   - **转录纠错**：仍检查术语、数字、专名是否已按画面/上下文校正。只有错词已经写入并改变了正文结论、数字或专名时，才把本项打到 4 分以下并计入退回。这里的正文包括 HTML 导语、内容要点、章节叙述、图注、总结，SVG 观点卡与结论，以及 `index.json` 摘要。页内转录区（HTML 详细转录行）的残留错词、人称或时间轴偏差，一律记为建议修改，不单独构成退回，也不因此把本项打到 4 分以下。作者侧仍须按画面校正转录，见上文「转录纠错要真做」。
   - **语言流畅**：是否通顺、像人写的文章，而不是字幕碎片堆砌
   - 另须列出「视频里没有、又没标明是补充」的句子，复算正文里的数字。图注先对已提交截图；只有正文、图注或总结写了图表标签、数字或专名，且与截图对不上时，才回源片抽该秒画面。页内转录区的错词不为此逐秒抽帧。
3. **返工轮**：退回后只核对上一轮「必须修改」的句子，以及因此改动的总结、摘要和相关图注；再扫一遍结尾有没有漏。不要整篇重读转录、全部截图和 SVG，也不要借返工新开一轮页内转录错词清查。第三轮只在结论准确或脉络完整仍低于 4 分时才开。主会话复验时，只抽退回理由里会影响结论、数字或专名的点。
4. **判定**：结论准确、脉络完整、语言流畅任一项 <4 分即退回。转录纠错仅在错词已改变正文结论、数字或专名、因而本项 <4 分时退回；页内转录区残留错词只写入建议修改。同一轮退回超过 3 篇，说明写法有系统问题，先修正写法再继续
5. **留痕**：每篇复核报告只写四项分数、一句理由、必须修改的句子、建议修改。独立理解过程、通过项对照表、逐秒抽帧流水账不写入报告。批次总表写入 `_work/{batch}/review.md`；**给用户的完成报告必须附这张复核表**，不得只报 `fail=0`

### 批次完整性（多篇一起处理时）

- [ ] 批次内每篇三类产物齐全：`{slug}-图文实录.html`、`{slug}-理性分析.svg`、`{slug}-场景英译.html`（若产出 `html_en`）；用脚本核对，不要只数文件个数
- [ ] 每篇的 HTML 图注音频引用、场景英译的音频/图片引用都在 `docs/` 下真实存在且已加入提交
- [ ] `enhance-captions-html.py` / `gen-caption-audio.py` 全量运行造成的无关批次改动已还原，`git status` 中只包含本批次产物与 `WORKFLOW.md` 等预期文件

### 修复既有文章

修复质量问题时，按以下顺序执行，且全过程不访问小红书：

1. 从仓库现有 HTML、SVG、`docs/assets/` 和本地 Whisper JSON/转录中收集证据；缺少原始转录时，只能依据已提交文件，不能臆测。
2. 先将编辑文案转为简体中文，再按完整转录重写导语、章节、图注、内容要点和 `index.json` 摘要；原始转录本身保持为证据，不可伪造。
3. 以 `absurd-wuxia-cinematography-图文实录.html` 为质量参照，逐篇检查覆盖范围、叙事连续性和截图对应关系。
4. 修复 HTML 标签与样式后，实际检查生成页面，确认 `<article>`、`<section class="transcript-section">`、图片与所有闭合标签结构正确。
5. 只有用户明确要求且本地证据无法修复时，才将该 URL 加入小红书重新抓取队列；队列必须通过 `xhs-rate-limit.mjs` 串行执行。

### 增强版替换既有文章（“出完整版”）

当用户要求替换既有 HTML 为“非常完整”的版本时，在既有文章基础上执行，注意：

1. **本地素材优先，不重新抓取**：复用本地视频文件（如 `{slug}.source.mp4`）、已有 `docs/assets/` 截图和本地转录 JSON；若本地视频缺失，才考虑按限流规则单独重新下载。
2. **新图注必须走完整双语流程**：新增截图后，把每条新图注中文追加进 `translations.json`，然后**先 `gen-caption-audio.py` 再 `enhance-captions-html.py`**（顺序不可颠倒，见「图注双语与朗读音频」）。
3. **替换后同步 `index.json`**：更新 `screenshot_count`、`transcript_segments` 等字段，保持索引与产物一致。
4. **保留/清理生成脚本**：若使用可复用的构建脚本，保留并注明用途；一次性脚本在任务完成后清理（见 Step 11）。
5. **替换后可删除被覆盖的旧图注翻译**：若旧版本图注被全部替换且不再被任何 HTML 引用，可从 `translations.json` 移除对应 key（可选，避免表膨胀）。

---

## Step 9：更新 index.json

一个视频只写一条记录，两个入口放在 `outputs` 中：

```json
{
  "date": "YYYY-MM-DD",
  "title": "视频标题",
  "summary": "一句话摘要，≤120字",
  "primary": "film",
  "skills": ["视听语言"],
  "tags": ["影视", "视听分析"],
  "platform": "bilibili",
  "url": "https://www.bilibili.com/video/BVxxx",
  "duration": "5分40秒",
  "outputs": {
    "html": "slug-图文实录.html",
    "svg": "slug-理性分析.svg",
    "html_en": "slug-场景英译.html",
    "html_en_type": "scene-english"
  },
  "screenshot_count": 5,
  "transcript_segments": 86,
  "svg_height": 9560
}
```

- `primary`：**必填**（视频总结）。取自 [`docs/taxonomy.json`](taxonomy.json) 的 `primaries[].id`（如 `color-grade` / `photo` / `workplace`）。列表页（`timeline.html`）分类栏与记忆宫殿分房都只认此字段，不再用自由 tags 模糊匹配。漏写则归入 `other`；批量补全可跑 `python3 scripts/propose-taxonomy.py --apply`
- `skills`：可选，0–4 个，优先用词表 `skills` 列表中的受控词
- `creator` / `tool` / `series`：可选；取值见词表 `creators` / `tools` / `series` 的 **value**（如 `laocha`、`davinci`），供主类下的二级筛选
- `tags`：3–6 个长尾检索词；**不要**写平台名（小红书/B站已有 `platform`）；不要依赖 tags 驱动分类栏
- `platform`：`bilibili` / `xiaohongshu`（Step 0）；另支持 `local`（本地视频）与 `personal`（个人专栏）
- `outputs.html`：轻松纪实、含截图与完整转录的 HTML；个人专栏可为讨论问答实录（无截图时 `screenshot_count` 可为 0）
- `outputs.svg`：客观结构化分析 SVG
- `outputs.html_en`：可选，场景英译学习卡页面（`{slug}-场景英译.html`）
- `outputs.html_en_type`：`"scene-english"`，供前端识别英文学习卡类型
- `screenshot_count`：实际提交的截图数
- `transcript_segments`：HTML 呈现的非空 Whisper 分段数；个人专栏可为讨论问条数
- `svg_height`：`buildSvg()` 返回的最终高度
- `slug`：可选但推荐；与产物文件名前缀一致。`--apply` 会从 `outputs.html` 回填

### 个人专栏（platform: personal）

当内容来自对话/自学笔记而非平台视频时：

1. `url` 使用稳定本地标识，如 `personal:{slug}`
2. 仍须双轨：`{slug}-图文实录.html` + `{slug}-理性分析.svg`
3. 列表页 `timeline.html` 顶栏 Tab **「个人专栏」**（`#personal`；旧链接 `index.html#personal` 会自动跳转）单独展示，banner 样式参考 drama-analysis english-hub；**不要**混入视频总结分类条
4. 标签建议含 `个人专栏`；不展示「原视频」链接；**不必**填 `primary`（视频分类栏不展示专栏）
5. 视频总结时间线与搜索排除 `platform: personal`，避免与搬运总结混排

**增强/替换既有文章后必须同步索引**：若只是增强或替换某个既有条目（如新增大量截图），必须同步更新该条目的 `screenshot_count`（以及变化了的 `transcript_segments`、`svg_height` 等字段），保持索引与实际产物一致；不要只更新 HTML 而留下过期的元数据。

列表页必须在同一卡片中展示“图文实录”和“理性分析”两个入口。失败时写入含 `"error": true` 和 `error_message` 的条目；缺少任一产物均视为失败。

---

## Step 9.5：记忆宫殿入住（新条目必须带钩子）

站点首页 `/`（`docs/index.html`）是三维**记忆宫殿**：每条笔记固定占一个墙面位点；原来的列表与全文搜索页在 `timeline.html`（旧的 `index.html#personal`、`#topics/…`、`?q=` 会自动跳过去）。数据在 `docs/palace.json`，由 `scripts/build_palace.py` 依据 `index.json` 增量生成。Step 9 写完 `index.json` 之后再执行这一步。

1. **写钩子**：在 `scripts/palace-hooks/{room}.json`（按房间分文件，如 `coffee.json`）里给每个新 slug 写一条记忆钩子：
   ```json
   { "b73-xxxxxxxx": "拉花缸里游出一只天鹅抢奶泡" }
   ```
   - 钩子 ≤18 字，必须是**具体、夸张、带动作的画面**，从文章内容提炼核心判断，不是标题缩写
   - 分房错了可写 `{"hook": "...", "room": "coffee"}`；`room` 只在**首次入住**时生效
   - 新条目**不得以「【待补】」占位钩子发布**
2. **生成**：`python3 scripts/build_palace.py`（默认读取 `scripts/palace-hooks/*.json`）。输出 `rooms= loci= added= pending_hooks= missing=`，确认 `added` 等于本批条数；`+ slug` 列表会显示新位点
3. **校验**：再跑 `python3 scripts/build_palace.py --check --base-ref origin/main`，退出码必须为 0：无未入住、无失效位点，且相对 `main` 新增的位点没有「【待补】」钩子。GitHub Pages 部署前会跑同一检查（`palace-check` 任务），不通过就不部署
4. **只增不挪**：已有位点、钩子、关系线、必记 3 条、房间坐标和路线永不重排；房间满 72 位自动开 II/III 隔间。不要删除 `docs/palace.json` 重新生成。唯一例外：杂物间里钩子仍是「【待补】」的条目尚未形成记忆，一旦有更合适的房间会自动搬走（输出 `→ 杂物间搬家`）

### 分房规则与新类别

- 分房依据 `docs/taxonomy.json`：每个受控主类都带 `"palace": {"room": "房间 id"}`。`primary: other` 的条目按 `build_palace.py` 里的标签/标题关键词（`OTHER_RULES`）就近分房，都不命中才进**杂物间**
- **杂物间是孵化区**：暂时分不进主题的条目先住这里，钩子照写、回忆照走。同一标签攒到 8 条时，脚本输出 `? 建议开新房：…`
- **新增类别**（例如 `pet`）：在 `taxonomy.json` 的 `primaries` 里加主类时必须同时配房间，否则 `build_palace.py` 直接报错退出：
  ```json
  { "id": "pet", "label": "萌宠", "description": "…", "palace": { "room": "pet", "name": "萌宠 宠物屋", "theme": "pet" } }
  ```
  - `name`/`theme` 表示新开一间房，追加在路线末尾、占地图上下一个空地块；只写 `room` 表示并入已有房间
  - 杂物间里属于新类别、且钩子还没写的条目会自动搬进新房；已写钩子的保持原位
  - 新主题没有专属颜色和摆件时，前端用灰色与默认木箱摆件；需要时在 `docs/palace/rooms.js` 的 `THEME_COLORS` 与 `buildProp` 里补
  - 新房间的必记 3 条取自 `category-summaries/content.json` 对应主类的前三个观点（跑完 `generate-category-summaries.py` 后再跑一次 `build_palace.py` 即可补上）；新类目导读会作为专栏位点进入入口大厅，同样要写钩子
5. 可选：在 `docs/palace.json` 的 `links` 里补关系线 `{"from": slugA, "to": slugB, "type": "延伸|对立|因果", "note": "≤20字"}`

---

## Step 10：在开发分支提交推送，并主动合并到 `main`

**开发在开发分支，发布在 `main`。** 收到 Webhook 后，先同步 `main` 并切换到开发分支；Step 0–9 的提交与推送都在开发分支完成。任务结束前，必须主动把开发分支合并进 `main` 并推送 `origin/main`。禁止只推送到开发分支就结束。

开始前确认当前分支：

```bash
git checkout main
git pull origin main
git checkout "{dev-branch}"
```

提交前确认以下文件已生成：

- `docs/{slug}-图文实录.html`
- `docs/{slug}-理性分析.svg`
- `docs/assets/{slug}/shot-*.jpg`
- `docs/audio/`（本视频图注对应的 MP3，哈希命名，可复用已有文件）
- `docs/audio/{slug}/`（若产出场景英译页：`narration.mp3` + `s{N}.mp3` + `s{N}-{idx}.mp3` + `practice-{idx}.mp3` + `manifest.json`）
- `translations.json`（若新增图注翻译）
- `docs/{slug}-场景英译.html`（若产出 `html_en`）
- `docs/index.json`
- `docs/palace.json` 与 `scripts/palace-hooks/*.json`（Step 9.5）

`_work/` 目录（抽帧、预览、拼图等过程文件）已被 `.gitignore` 忽略，不得 `git add -A` 全量暂存后再手动排除；只暂存上述产物文件。

先在开发分支提交并推送：

```bash
git add "docs/{slug}-图文实录.html" "docs/{slug}-理性分析.svg" \
  "docs/assets/{slug}" "docs/audio" translations.json docs/index.json \
  docs/palace.json scripts/palace-hooks
git commit -m "content: add dual-view summary for {视频标题}"
git pull --rebase origin main
git push -u origin "{dev-branch}"
```

然后主动合并到 `main` 并推送：

```bash
git checkout main
git pull origin main
git merge "{dev-branch}"
git push -u origin main
```

**最终发布目标是 `origin/main`。** 所有 webhook/trigger 完成后，变更必须已经出现在 `main` 上；GitHub Pages 从 `main` 的 `docs/` 部署。开发分支可以保留，也可以后续清理，但不得以“已推送到开发分支”代替合并。

网络失败按 4、8、16、32 秒退避重试。`git pull --rebase origin main` 或 `git merge` 出现冲突时，解决冲突、重新自检后再继续推送。若已创建 Pull Request，可在合并到 `main` 后关闭。

### Git 推送网络故障处理（高频，443 篇实战经验）

默认 `git push` 遇到 `Empty reply from server`、`HTTP 408`、`Couldn't connect to github.com port 443`、`Connection reset` 时，**普通退避重试往往无效**，按以下顺序处理：

1. **确认是否其实已推送成功**：408 后显示 `Everything up-to-date` 可能是误导（服务端已接收但响应超时）。用远端 HEAD 对比本地：

   ```bash
   git ls-remote origin main
   git rev-parse HEAD   # 两侧相同即已推送成功，无需重复操作
   ```

2. **批量测试 GitHub 可达 IP**：国内网络环境下常只有部分 IP 通，逐个探测（返回 `200` 即可达，`000` 不通）：

   ```bash
   for ip in 20.205.243.166 140.82.114.3 140.82.113.3 140.82.121.3 140.82.112.3; do
     echo -n "$ip "; curl -sk -o /dev/null -w "%{http_code}\n" --resolve github.com:443:$ip https://github.com/ 2>/dev/null
   done
   ```

3. **强制走可达 IP 推送**（IP 随网络波动需多次尝试）：

   ```bash
   git -c http.curloptResolve="github.com:443:20.205.243.166" \
       -c http.postBuffer=524288000 \
       -c http.version=HTTP/1.1 \
       push origin main
   ```

   - 命中可达 IP 后把该 IP 固化到当前仓库，减少后续失败：

     ```bash
     git config http.curloptResolve "github.com:443:20.205.243.166"
     git config http.version HTTP/1.1
     git config http.postBuffer 524288000
     ```

   - 大提交（每批含多张截图 + 音频）建议同时设 `http.lowSpeedLimit=1000`、`http.lowSpeedTime=300`，避免慢速被判超时。
4. 推送失败的重试间隔远大于网络退避（可达 1–3 分钟以上），且每次重试都换用 curl 探测到的最新可达 IP；不要对着同一失效 IP 反复重试。

---

## Step 11：清理

```bash
rm "generate-{slug}-html.mjs" "generate-{slug}-svg.mjs"
rm -f "{音频文件}" "{视频文件}"
```

转录中间文件可按调试需要保留，但不提交到仓库。

临时工作目录统一放 `_work/`（`.gitignore` 已忽略）；任务结束后建议清空 `_work/` 下的抽帧、预览、拼图产物，避免占用磁盘。可复用的构建脚本（如 `build-{slug}-html.py`）可保留在仓库根目录或 `scripts/` 并注明用途；一次性脚本必须清理。

---

## 约束

- 仅处理 `bilibili.com`、`b23.tv`、`xiaohongshu.com`、`xhslink.cn`；必须先用 `detect-platform.mjs` 识别平台
- 每个 URL 只处理一次，一个索引条目对应两个产物
- 小红书请求必须在每次网络访问前执行仓库根目录的 `xhs-rate-limit.mjs`，并保持至少 60 秒间隔；修复既有文章默认不得访问小红书
- HTML 必须包含本地关键截图、完整时间戳转录、图注英文翻译与朗读音频；转录默认折叠（`<details>` 不带 `open`），图注为中英对照（`.cap-bilingual`）
- 图注翻译写入 `translations.json`，朗读音频写入 `docs/audio/`（按图注哈希去重；场景英译音频按 `docs/audio/{slug}/` 组织）；二者为发布必需资产，必须随文章提交，`.gitignore` 已放行
- SVG 必须使用 `svg-auto-height.mjs` 和原有分析视觉框架
- 所有面向读者的编辑文案必须为简体中文，且不得包含截断内容、关键词拼贴或模板套话
- 不使用 `rsvg-convert` 或 Inkscape 渲染 SVG
- 自动化产出只写入 `docs/`；临时生成脚本除外
- 必须在开发分支完成开发与提交，并在任务结束前主动合并到 `main`；禁止只推送到开发分支就结束；Pages 从 `main` 的 `docs/` 部署
