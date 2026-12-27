#!/usr/bin/env node
/**
 * 把逐篇手写的理性分析内容（_work/rewrite/{slug}.json 的 svg 字段）渲染成 docs/{slug}-理性分析.svg。
 * 只负责排版：不从转录或字幕生成任何句子。标题、时长、链接取自 docs/index.json。
 *
 * 用法：node scripts/render-analysis-svg.mjs _work/rewrite/b72-xxxx.json
 * 标准输出最后一行：height=<像素>
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildSvg } from '../svg-auto-height.mjs';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');

const CSS = `*{margin:0;padding:0;box-sizing:border-box}
.root-wrap{font-family:"PingFang SC","Microsoft YaHei",sans-serif;background:linear-gradient(135deg,#f8fafc,#e2e8f0);padding:48px 60px;color:#1e293b}
.container{max-width:1200px;margin:0 auto}
h1{font-size:32px;font-weight:900;color:#1e40af;margin-bottom:8px}
h2{font-size:24px;font-weight:700;color:#1e40af;margin:28px 0 14px;padding-bottom:8px;border-bottom:2px solid #e2e8f0}
h3{font-size:18px;font-weight:700;color:#334155;margin-bottom:10px}
p,li{font-size:15px;line-height:1.75;color:#475569;margin-bottom:6px}
ul,ol{padding-left:22px}
.tag{display:inline-block;padding:4px 12px;border-radius:18px;font-size:12px;font-weight:600;margin-right:6px}
.tag-blue{background:#dbeafe;color:#1e40af}.tag-purple{background:#ede9fe;color:#6b21a8}.tag-gray{background:#f1f5f9;color:#64748b}
.meta{margin:10px 0 16px}
.summary-line{font-size:17px;line-height:1.7;padding:18px 22px;background:#fff;border-radius:12px;border-left:4px solid #3b82f6;margin-bottom:18px;color:#334155;box-shadow:0 2px 12px rgba(0,0,0,.04)}
.timeline{background:#fff;border-radius:14px;padding:20px 24px;margin-bottom:18px;box-shadow:0 2px 12px rgba(0,0,0,.04)}
.timeline-item{display:flex;gap:12px;padding:6px 0;border-bottom:1px solid #f1f5f9}
.timeline-time{font-size:13px;font-weight:700;color:#3b82f6;min-width:64px;font-variant-numeric:tabular-nums}
.timeline-text{font-size:14px;color:#475569}
.map{background:#fff;border-radius:18px;padding:28px;margin-bottom:20px;box-shadow:0 4px 20px rgba(0,0,0,.05)}
.map h2{margin-top:0;border:none;padding:0}
.diagram{display:flex;flex-wrap:wrap;gap:14px;justify-content:center;align-items:center;padding:16px 0}
.node{background:linear-gradient(135deg,#eff6ff,#dbeafe);border:2px solid #93c5fd;border-radius:14px;padding:14px 18px;text-align:center;min-width:140px;font-weight:700;font-size:14px;color:#1e40af}
.node-green{background:linear-gradient(135deg,#ecfdf5,#d1fae5);border:2px solid #6ee7b7;border-radius:14px;padding:14px 18px;text-align:center;min-width:140px;font-weight:700;font-size:14px;color:#065f46}
.node-orange{background:linear-gradient(135deg,#fff7ed,#ffedd5);border:2px solid #fdba74;border-radius:14px;padding:14px 18px;text-align:center;min-width:140px;font-weight:700;font-size:14px;color:#9a3412}
.node-purple{background:linear-gradient(135deg,#f5f3ff,#ede9fe);border:2px solid #c4b5fd;border-radius:14px;padding:14px 18px;text-align:center;min-width:140px;font-weight:700;font-size:14px;color:#5b21b6}
.arrow{font-size:22px;color:#94a3b8}
.correction{background:linear-gradient(135deg,#fef3c7,#fef9c3);border-left:4px solid #f59e0b;padding:16px 20px;border-radius:12px;margin-bottom:18px}
.correction h3,.correction p{color:#92400e}
.sec-title{font-size:20px;font-weight:700;color:#1e40af;margin:8px 0 14px;padding-left:12px;border-left:4px solid #3b82f6;border-bottom:none}
.card{background:#fff;border-radius:14px;padding:22px;margin-bottom:14px;border-left:5px solid #3b82f6;box-shadow:0 3px 16px rgba(0,0,0,.04)}
.card.card-green{border-left-color:#10b981}.card.card-orange{border-left-color:#f59e0b}
.card.card-purple{border-left-color:#8b5cf6}.card.card-red{border-left-color:#ef4444}
.card h3{font-size:16px;color:#1e40af;margin-bottom:8px}
.card .quote{background:#f8fafc;padding:10px 12px;border-radius:8px;margin:8px 0;font-size:13px;color:#64748b;border-left:3px solid #cbd5e1;font-style:italic}
.card .relation{background:#f0fdf4;padding:10px 12px;border-radius:8px;font-size:13px;color:#166534;margin:6px 0}
table{width:100%;border-collapse:collapse;font-size:13px;margin:8px 0}
th{background:#f1f5f9;padding:10px 12px;text-align:left;color:#1e40af}
td{padding:10px 12px;border-bottom:1px solid #e2e8f0;vertical-align:top;color:#475569}
.conclusion{background:linear-gradient(135deg,#1e40af,#3b82f6);color:#fff;border-radius:18px;padding:28px;margin-top:20px}
.conclusion h2{color:#fff;border-bottom:1px solid rgba(255,255,255,.2);margin-top:0}
.conclusion h3{color:rgba(255,255,255,.92);margin:14px 0 8px}
.conclusion p,.conclusion li{color:rgba(255,255,255,.92)}
.footer{text-align:center;color:#94a3b8;font-size:12px;padding:20px 0 8px}
.source-link{color:#3b82f6;font-size:13px;text-decoration:none;display:inline-block;margin-bottom:12px}`;

const esc = (s) => String(s ?? '')
  .replaceAll('&', '&amp;')
  .replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;');

const table = (rows) => `<table><tr>${rows[0].map((h) => `<th>${esc(h)}</th>`).join('')}</tr>${rows
  .slice(1)
  .map((r) => `<tr>${r.map((c) => `<td>${esc(c)}</td>`).join('')}</tr>`)
  .join('')}</table>`;

const src = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const entry = JSON.parse(fs.readFileSync(path.join(ROOT, 'docs', 'index.json'), 'utf8')).find((e) => e.slug === src.slug);
if (!entry) throw new Error(`index.json 中找不到 ${src.slug}`);
const d = src.svg;

const nodeCls = (i, n) => (i === 0 ? 'node' : i === n - 1 ? 'node-green' : i === 1 ? 'node-orange' : 'node-purple');
const mapHtml = d.map
  .map(([a, b], i) => `${i ? '<div class="arrow">→</div>' : ''}<div class="${nodeCls(i, d.map.length)}"><div>${esc(a)}</div><div style="font-size:12px;font-weight:600;margin-top:4px">${esc(b)}</div></div>`)
  .join('');

const body = `<div class="root-wrap"><div class="container">
  <h1>${esc(entry.title)}</h1>
  <div class="meta">
    ${src.tags.filter((t) => t !== '小红书').map((t) => `<span class="tag tag-blue">${esc(t)}</span>`).join('')}
    <span class="tag tag-gray">${esc(entry.duration)}</span>
    <span class="tag tag-purple">${esc(d.perspective)}</span>
  </div>
  <a class="source-link" href="${esc(entry.url)}">原视频链接</a>
  <div class="summary-line">${esc(d.summary)}</div>
  <div class="timeline"><h3>论证时间轴</h3>${d.timeline.map(([t, x]) => `<div class="timeline-item"><div class="timeline-time">${esc(t)}</div><div class="timeline-text">${esc(x)}</div></div>`).join('')}</div>
  <div class="map"><h2>核心脉络</h2><div class="diagram">${mapHtml}</div></div>
  <div class="correction"><h3>常见误解与纠偏</h3>${d.corrections.map((x) => `<p>${esc(x)}</p>`).join('')}</div>
  <h2 class="sec-title">观点卡片</h2>
  ${d.cards.map((c) => `<div class="card ${c.tone}"><h3>${esc(c.title)}</h3><p>${esc(c.body)}</p>${c.quote ? `<div class="quote">${esc(c.quote)}</div>` : ''}<div class="relation">${esc(c.relation)}</div></div>`).join('\n')}
  <div class="card"><h3>横向对比</h3>${table(d.compare)}</div>
  <div class="card card-orange"><h3>转录纠错</h3>${table([['原始识别', '校正', '依据'], ...d.fixes])}</div>
  <div class="conclusion">
    <h2>总结与行动</h2>
    <h3>核心要点</h3><ul>${d.keypoints.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>
    <h3>行动清单（整理者建议）</h3><ol>${d.actions.map((x) => `<li>${esc(x)}</li>`).join('')}</ol>
    <h3>避坑（整理者建议）</h3><ul>${d.pitfalls.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>
    <h3>关键认知转变（整理者归纳）</h3><ul>${d.shifts.map(([a, b]) => `<li>${esc(a)} → ${esc(b)}</li>`).join('')}</ul>
  </div>
  <div class="footer">${esc(d.footer || '理性分析 · 依据原视频口播转录与画面字幕')}</div>
</div></div>`;

const { svg, height } = await buildSvg({ css: CSS, body, width: 1320 });
fs.writeFileSync(path.join(ROOT, 'docs', `${src.slug}-理性分析.svg`), svg, 'utf8');
console.log(`height=${height}`);
