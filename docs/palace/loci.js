import * as THREE from 'three';
import { slotPose, themeColor, THEME_COLORS } from './rooms.js';

const FRAME_W = 1.3;
const FRAME_H = 0.62;
const HI = { w: 512, h: 244 };
const FONT = '-apple-system, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif';
const CACHE_LIMIT = 260;
export const PENDING = '【待补】';

export const LINK_COLORS = { 因果: '#f97316', 对立: '#f43f5e', 延伸: '#38bdf8' };

function wrapLines(ctx, text, maxWidth, maxLines) {
  const lines = [];
  let line = '';
  for (const ch of text) {
    if (ctx.measureText(line + ch).width > maxWidth && line) {
      lines.push(line);
      line = ch;
      if (lines.length === maxLines) break;
    } else {
      line += ch;
    }
  }
  if (lines.length < maxLines && line) lines.push(line);
  const consumed = lines.join('').length;
  if (consumed < [...text].length && lines.length) {
    let last = lines[lines.length - 1];
    while (last && ctx.measureText(last + '…').width > maxWidth) last = last.slice(0, -1);
    lines[lines.length - 1] = last + '…';
  }
  return lines;
}

function drawHi(ctx, l, variant) {
  const { w, h } = HI;
  const color = THEME_COLORS[l.room.theme] || '#94a3b8';
  const bg = ctx.createLinearGradient(0, 0, w, h);
  bg.addColorStop(0, '#0f172a');
  bg.addColorStop(1, new THREE.Color('#0f172a').lerp(new THREE.Color(color), 0.28).getStyle());
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, w, h);
  ctx.strokeStyle = l.kind === 'topic' ? '#facc15' : color;
  ctx.lineWidth = 8;
  ctx.strokeRect(4, 4, w - 8, h - 8);

  ctx.textBaseline = 'top';
  ctx.fillStyle = color;
  ctx.font = `bold 26px ${FONT}`;
  ctx.fillText(`#${l.seq}`, 22, 18);
  ctx.fillStyle = '#94a3b8';
  ctx.font = `20px ${FONT}`;
  ctx.textAlign = 'right';
  ctx.fillText(l.kind === 'topic' ? '专栏' : (l.pending ? '钩子待补 · ' : '') + (l.item?.date || ''), w - 22, 22);
  ctx.textAlign = 'left';

  if (variant === 'recall') {
    ctx.fillStyle = '#fde68a';
    ctx.font = `bold 32px ${FONT}`;
    wrapLines(ctx, l.hook, w - 48, 3).forEach((s, i) => ctx.fillText(s, 24, 64 + i * 44));
    ctx.fillStyle = '#64748b';
    ctx.font = `20px ${FONT}`;
    ctx.fillText('想一想：这是哪一期？', 24, h - 40);
    return;
  }
  ctx.fillStyle = '#f8fafc';
  ctx.font = `bold 28px ${FONT}`;
  const titleLines = wrapLines(ctx, l.title, w - 48, 3);
  titleLines.forEach((s, i) => ctx.fillText(s, 24, 58 + i * 38));
  if (l.pending) return;
  ctx.fillStyle = '#fde68a';
  ctx.font = `22px ${FONT}`;
  const top = 58 + titleLines.length * 38 + 10;
  wrapLines(ctx, '◆ ' + l.hook, w - 48, top > 150 ? 1 : 2).forEach((s, i) => ctx.fillText(s, 24, top + i * 30));
}

/**
 * 位点管理：每个位点一块画框。远处房间只画按主题着色的实例化画框底板（1 次 draw call），
 * 当前与相邻房间才显示带文字贴图的画面（hi / recall 两档，LRU 缓存）。
 */
export class LociLayer {
  constructor(scene, palace, itemsByKey) {
    this.scene = scene;
    this.group = new THREE.Group();
    this.linkGroup = new THREE.Group();
    this.scene.add(this.group, this.linkGroup);
    this.cache = new Map();
    this.recall = false;
    this.revealed = new Set();
    this.hoverMesh = null;
    this.selected = null;
    this.list = [];
    this.byKey = new Map();
    this.showAllLinks = false;

    let seq = 0;
    palace.rooms.forEach(room => {
      [...room.loci]
        .sort((a, b) => slotOrder(a.slot) - slotOrder(b.slot))
        .forEach(locus => {
          const item = itemsByKey.get(locus.key);
          if (!item) return;
          seq += 1;
          const pose = slotPose(room, locus.slot);
          const l = {
            ...locus, room, seq, item, pose,
            title: item.title || locus.key,
            pending: !locus.hook || locus.hook.startsWith(PENDING),
          };
          this.list.push(l);
          this.byKey.set(l.key, l);
        });
    });

    const backing = new THREE.InstancedMesh(
      new THREE.BoxGeometry(FRAME_W + 0.1, FRAME_H + 0.1, 0.05),
      new THREE.MeshLambertMaterial({ color: '#ffffff' }),
      this.list.length
    );
    const m4 = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const planeGeo = new THREE.PlaneGeometry(FRAME_W, FRAME_H);
    this.list.forEach((l, i) => {
      q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), l.pose.rot);
      m4.compose(l.pose.pos.clone().addScaledVector(l.pose.normal, -0.02), q, new THREE.Vector3(1, 1, 1));
      backing.setMatrixAt(i, m4);
      backing.setColorAt(i, new THREE.Color('#2a1d12').lerp(themeColor(l.room.theme), l.pending ? 0.35 : 0.7));
      const mesh = new THREE.Mesh(planeGeo, new THREE.MeshBasicMaterial());
      mesh.position.copy(l.pose.pos).addScaledVector(l.pose.normal, 0.01);
      mesh.rotation.y = l.pose.rot;
      mesh.visible = false;
      mesh.userData.locus = l;
      mesh.userData.variant = null;
      l.mesh = mesh;
      this.group.add(mesh);
    });
    this.group.add(backing);

    this.links = (palace.links || [])
      .map(k => ({ ...k, a: this.byKey.get(k.from), b: this.byKey.get(k.to) }))
      .filter(k => k.a && k.b);
    this.buildLinks();
  }

  texture(l, variant) {
    const key = l.key + '|' + variant;
    let tex = this.cache.get(key);
    if (tex) {
      this.cache.delete(key);
      this.cache.set(key, tex);
      return tex;
    }
    const canvas = document.createElement('canvas');
    canvas.width = HI.w;
    canvas.height = HI.h;
    drawHi(canvas.getContext('2d'), l, variant);
    tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 4;
    this.cache.set(key, tex);
    this.evict();
    return tex;
  }

  evict() {
    if (this.cache.size <= CACHE_LIMIT) return;
    const inUse = new Set(this.list.filter(l => l.mesh?.visible).map(l => l.mesh.material.map));
    for (const [key, tex] of this.cache) {
      if (this.cache.size <= CACHE_LIMIT) break;
      if (inUse.has(tex)) continue;
      tex.dispose();
      this.cache.delete(key);
      this.list.forEach(l => {
        if (l.mesh && !l.mesh.visible && l.mesh.material.map === tex) {
          l.mesh.material.map = null;
          l.mesh.userData.variant = null;
        }
      });
    }
  }

  desiredVariant(l) {
    return this.recall && !l.pending && !this.revealed.has(l.key) ? 'recall' : 'hi';
  }

  /** activeRooms：显示文字画面的房间 id 集合；其余房间只剩着色底板 */
  updateLOD(activeRooms) {
    this.list.forEach(l => {
      const active = activeRooms.has(l.room.id) || l === this.selected;
      l.mesh.visible = active;
      if (!active) return;
      const v = this.desiredVariant(l);
      if (l.mesh.userData.variant !== v) {
        l.mesh.material.map = this.texture(l, v);
        l.mesh.material.needsUpdate = true;
        l.mesh.userData.variant = v;
      }
    });
  }

  refresh(l) {
    l.mesh.userData.variant = null;
  }

  setRecall(on) {
    this.recall = on;
    this.revealed.clear();
    this.list.forEach(l => this.refresh(l));
  }

  reveal(l) {
    this.revealed.add(l.key);
    this.refresh(l);
  }

  setHover(mesh) {
    if (this.hoverMesh === mesh) return;
    if (this.hoverMesh && this.hoverMesh.userData.locus !== this.selected) this.hoverMesh.scale.setScalar(1);
    this.hoverMesh = mesh;
    if (mesh) mesh.scale.setScalar(1.08);
  }

  select(l) {
    if (this.selected && this.selected.mesh !== this.hoverMesh) this.selected.mesh.scale.setScalar(1);
    this.selected = l;
    if (l) l.mesh.scale.setScalar(1.08);
    this.updateLinkVisibility();
  }

  linksOf(l) {
    return this.links.filter(k => k.a === l || k.b === l);
  }

  buildLinks() {
    this.links.forEach(k => {
      const pa = k.a.pose.pos.clone().addScaledVector(k.a.pose.normal, 0.05);
      const pb = k.b.pose.pos.clone().addScaledVector(k.b.pose.normal, 0.05);
      const mid = pa.clone().add(pb).multiplyScalar(0.5);
      mid.y += 3 + pa.distanceTo(pb) * 0.12;
      const pts = new THREE.QuadraticBezierCurve3(pa, mid, pb).getPoints(48);
      const line = new THREE.Line(
        new THREE.BufferGeometry().setFromPoints(pts),
        new THREE.LineBasicMaterial({ color: LINK_COLORS[k.type] || '#cbd5e1', transparent: true, opacity: 0.9, depthTest: false })
      );
      line.renderOrder = 5;
      line.userData.link = k;
      k.line = line;
      this.linkGroup.add(line);
    });
    this.updateLinkVisibility();
  }

  setShowAllLinks(on) {
    this.showAllLinks = on;
    this.updateLinkVisibility();
  }

  updateLinkVisibility() {
    this.links.forEach(k => {
      const touches = !!this.selected && (k.a === this.selected || k.b === this.selected);
      k.line.visible = this.showAllLinks || touches;
      k.line.material.opacity = touches || !this.selected ? 0.95 : 0.35;
    });
  }

  meshes() {
    return this.list.filter(l => l.mesh.visible).map(l => l.mesh);
  }

  neighbor(l, step) {
    const i = this.list.indexOf(l);
    return this.list[(i + step + this.list.length) % this.list.length];
  }

  firstInRoom(roomId) {
    return this.list.find(l => l.room.id === roomId);
  }
}

const ROW_RANK = { 2: 0, 1: 1, 3: 2 };
const WALL_RANK = { N: 0, E: 1, S: 2, W: 3 };
/** 回忆顺序：中层 → 下层 → 上层，同层按北东南西、从左到右 */
export function slotOrder(slot) {
  const [w, r, c] = slot.split('-');
  return ROW_RANK[r] * 100 + WALL_RANK[w] * 10 + Number(c);
}

/** shift > 0 时画框落在画面偏左（给右侧面板让位）；drop > 0 时画框落在画面偏上（给底部面板让位） */
export function viewPoseFor(l, distance = 2.4, shift = 0, drop = 0) {
  const n = l.pose.normal;
  const along = new THREE.Vector3(n.z, 0, -n.x);
  const look = l.pose.pos.clone().addScaledVector(along, shift);
  const pos = look.clone().addScaledVector(n, distance);
  pos.y = 1.6;
  look.y -= drop;
  return { pos, look };
}