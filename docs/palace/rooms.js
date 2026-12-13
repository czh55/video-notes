import * as THREE from 'three';

export const HALF = 6;          // 房间内半宽（房间 12m x 12m）
export const WALL_H = 3.6;
export const WALL_T = 0.2;
export const SPACING = 18;      // 相邻房间中心距
export const DOOR_W = 2.4;
export const DOOR_H = 2.8;
export const EYE = 1.6;

const COL_OFF = [-4.9, -3.45, -2.0, 2.0, 3.45, 4.9];
const ROW_Y = [0.95, 1.65, 2.35];

// n：墙面朝向室内的法线；a：站在室内面对该墙时「从左到右」的方向
const WALLS = {
  N: { n: new THREE.Vector3(0, 0, 1), a: new THREE.Vector3(1, 0, 0), rot: 0, label: '北墙' },
  S: { n: new THREE.Vector3(0, 0, -1), a: new THREE.Vector3(-1, 0, 0), rot: Math.PI, label: '南墙' },
  E: { n: new THREE.Vector3(-1, 0, 0), a: new THREE.Vector3(0, 0, 1), rot: -Math.PI / 2, label: '东墙' },
  W: { n: new THREE.Vector3(1, 0, 0), a: new THREE.Vector3(0, 0, -1), rot: Math.PI / 2, label: '西墙' },
};
const ROW_LABEL = ['下层', '中层', '上层'];

export const THEME_COLORS = {
  hall: '#c9a227', grade: '#a855f7', darkroom: '#ef4444', cutting: '#3b82f6', cinema: '#6366f1',
  atelier: '#f59e0b', wardrobe: '#ec4899', vanity: '#f472b6', studio: '#d946ef', office: '#8b5cf6',
  voice: '#06b6d4', library: '#b7791f', cafe: '#a16207', kitchen: '#eab308', gym: '#f97316',
  garage: '#64748b', atlas: '#14b8a6', attic: '#a8a29e',
};

export function themeColor(theme) {
  return new THREE.Color(THEME_COLORS[theme] || '#94a3b8');
}

export function roomCenter(room) {
  return new THREE.Vector3(room.grid[0] * SPACING, 0, room.grid[1] * SPACING);
}

export function parseSlot(slot) {
  const [wall, row, col] = slot.split('-');
  return { wall, row: Number(row), col: Number(col) };
}

export function slotLabel(slot) {
  const s = parseSlot(slot);
  return `${WALLS[s.wall].label}${ROW_LABEL[s.row - 1]}第 ${s.col} 格`;
}

/** 位点在世界坐标中的位置、朝向与法线 */
export function slotPose(room, slot) {
  const s = parseSlot(slot);
  const w = WALLS[s.wall];
  const pos = roomCenter(room)
    .addScaledVector(w.n, -(HALF - 0.07))
    .addScaledVector(w.a, COL_OFF[s.col - 1]);
  pos.y = ROW_Y[s.row - 1];
  return { pos, rot: w.rot, normal: w.n.clone() };
}

function wallSide(dx, dz) {
  if (dx === 1) return 'E';
  if (dx === -1) return 'W';
  if (dz === 1) return 'S';
  return 'N';
}

const OPPOSITE = { N: 'S', S: 'N', E: 'W', W: 'E' };

/** 路线上相邻且网格相邻的房间之间开门、修走廊 */
export function computeConnections(rooms, route) {
  const byId = Object.fromEntries(rooms.map(r => [r.id, r]));
  const doors = Object.fromEntries(rooms.map(r => [r.id, new Set()]));
  const corridors = [];
  for (let i = 0; i + 1 < route.length; i++) {
    const a = byId[route[i]], b = byId[route[i + 1]];
    if (!a || !b) continue;
    const dx = b.grid[0] - a.grid[0], dz = b.grid[1] - a.grid[1];
    if (Math.abs(dx) + Math.abs(dz) !== 1) continue;
    const side = wallSide(dx, dz);
    doors[a.id].add(side);
    doors[b.id].add(OPPOSITE[side]);
    corridors.push({ a, b, axis: dx !== 0 ? 'x' : 'z' });
  }
  return { doors, corridors };
}

/** 可行走区域：房间内部 + 走廊，用于第一人称碰撞 */
export function buildWalkable(rooms, corridors) {
  const rects = [];
  const m = 0.35;
  rooms.forEach(r => {
    const c = roomCenter(r);
    rects.push([c.x - HALF + m, c.x + HALF - m, c.z - HALF + m, c.z + HALF - m]);
  });
  corridors.forEach(({ a, b, axis }) => {
    const ca = roomCenter(a), cb = roomCenter(b);
    const w = DOOR_W / 2 - 0.3;
    if (axis === 'x') {
      const x0 = Math.min(ca.x, cb.x) + HALF - 0.6, x1 = Math.max(ca.x, cb.x) - HALF + 0.6;
      rects.push([x0, x1, ca.z - w, ca.z + w]);
    } else {
      const z0 = Math.min(ca.z, cb.z) + HALF - 0.6, z1 = Math.max(ca.z, cb.z) - HALF + 0.6;
      rects.push([ca.x - w, ca.x + w, z0, z1]);
    }
  });
  return (x, z) => rects.some(r => x >= r[0] && x <= r[1] && z >= r[2] && z <= r[3]);
}

function box(w, h, d, mat, x, y, z) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(x, y, z);
  return m;
}

function buildWall(group, side, hasDoor, mat) {
  const w = WALLS[side];
  const len = HALF * 2 + WALL_T * 2;
  const g = new THREE.Group();
  if (!hasDoor) {
    g.add(box(len, WALL_H, WALL_T, mat, 0, WALL_H / 2, 0));
  } else {
    const seg = (len - DOOR_W) / 2;
    g.add(box(seg, WALL_H, WALL_T, mat, -(DOOR_W / 2 + seg / 2), WALL_H / 2, 0));
    g.add(box(seg, WALL_H, WALL_T, mat, DOOR_W / 2 + seg / 2, WALL_H / 2, 0));
    g.add(box(DOOR_W, WALL_H - DOOR_H, WALL_T, mat, 0, DOOR_H + (WALL_H - DOOR_H) / 2, 0));
  }
  g.rotation.y = w.rot;
  g.position.copy(w.n).multiplyScalar(-(HALF + WALL_T / 2));
  group.add(g);
}

export function buildRoom(room, doorSides) {
  const color = themeColor(room.theme);
  const base = new THREE.Color('#1e293b');
  const wallMat = new THREE.MeshLambertMaterial({ color: base.clone().lerp(color, 0.32) });
  const floorMat = new THREE.MeshLambertMaterial({ color: new THREE.Color('#0f172a').lerp(color, 0.18) });
  const group = new THREE.Group();
  group.position.copy(roomCenter(room));

  const floor = new THREE.Mesh(new THREE.PlaneGeometry(HALF * 2, HALF * 2), floorMat);
  floor.rotation.x = -Math.PI / 2;
  floor.userData.roomId = room.id;
  group.add(floor);

  const stripe = new THREE.Mesh(
    new THREE.RingGeometry(1.6, 1.75, 48),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.55 })
  );
  stripe.rotation.x = -Math.PI / 2;
  stripe.position.y = 0.01;
  group.add(stripe);

  ['N', 'E', 'S', 'W'].forEach(side => buildWall(group, side, doorSides.has(side), wallMat));

  const prop = buildProp(room.theme, color);
  group.add(prop);
  return { group, floor, prop };
}

export function buildCorridor({ a, b, axis }) {
  const ca = roomCenter(a), cb = roomCenter(b);
  const mid = ca.clone().add(cb).multiplyScalar(0.5);
  const len = SPACING - HALF * 2 - WALL_T * 2 + 0.02;
  const group = new THREE.Group();
  group.position.copy(mid);
  if (axis === 'z') group.rotation.y = Math.PI / 2;
  const floorMat = new THREE.MeshLambertMaterial({ color: '#334155' });
  const wallMat = new THREE.MeshLambertMaterial({ color: '#283548' });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(len, DOOR_W), floorMat);
  floor.rotation.x = -Math.PI / 2;
  group.add(floor);
  group.add(box(len, DOOR_H, WALL_T, wallMat, 0, DOOR_H / 2, DOOR_W / 2 + WALL_T / 2));
  group.add(box(len, DOOR_H, WALL_T, wallMat, 0, DOOR_H / 2, -(DOOR_W / 2 + WALL_T / 2)));
  const strip = new THREE.Mesh(
    new THREE.PlaneGeometry(len, 0.12),
    new THREE.MeshBasicMaterial({ color: '#60a5fa', transparent: true, opacity: 0.5 })
  );
  strip.rotation.x = -Math.PI / 2;
  strip.position.y = 0.01;
  group.add(strip);
  return group;
}

/** 每个主题一个标志物件，帮助「看一眼就知道在哪间房」 */
export function buildProp(theme, color) {
  const g = new THREE.Group();
  const mat = new THREE.MeshLambertMaterial({ color });
  const dark = new THREE.MeshLambertMaterial({ color: '#1f2937' });
  const light = new THREE.MeshLambertMaterial({ color: '#e5e7eb' });
  const glow = new THREE.MeshBasicMaterial({ color });
  const plinth = () => g.add(box(1.2, 0.5, 1.2, dark, 0, 0.25, 0));

  switch (theme) {
    case 'hall': {
      plinth();
      const gem = new THREE.Mesh(new THREE.OctahedronGeometry(0.45), glow);
      gem.position.y = 1.3;
      gem.userData.spin = 0.6;
      g.add(gem);
      break;
    }
    case 'grade': {
      g.add(box(1.8, 0.8, 0.8, dark, 0, 0.4, 0));
      [-0.55, 0, 0.55].forEach((x, i) => {
        const ball = new THREE.Mesh(new THREE.SphereGeometry(0.2, 20, 14), new THREE.MeshBasicMaterial({ color: ['#ef4444', '#22c55e', '#3b82f6'][i] }));
        ball.position.set(x, 0.95, 0.1);
        g.add(ball);
      });
      break;
    }
    case 'cutting': {
      g.add(box(1.8, 0.75, 0.8, dark, 0, 0.375, 0));
      g.add(box(1.4, 0.8, 0.06, light, 0, 1.25, -0.25));
      g.add(box(1.3, 0.7, 0.02, mat, 0, 1.25, -0.21));
      break;
    }
    case 'cinema': {
      for (let i = 0; i < 3; i++) g.add(box(1.8, 0.45, 0.45, mat, 0, 0.225 + i * 0.12, -0.6 + i * 0.6));
      const reel = new THREE.Mesh(new THREE.TorusGeometry(0.35, 0.08, 12, 32), light);
      reel.position.set(0, 1.5, -0.6);
      reel.userData.spin = 0.7;
      g.add(reel);
      break;
    }
    case 'atelier': {
      g.add(box(0.06, 1.6, 0.06, dark, -0.4, 0.8, 0.3));
      g.add(box(0.06, 1.6, 0.06, dark, 0.4, 0.8, 0.3));
      g.add(box(0.06, 1.7, 0.06, dark, 0, 0.85, -0.3));
      const canvas = box(1.0, 0.8, 0.04, light, 0, 1.2, 0.33);
      canvas.rotation.x = -0.15;
      g.add(canvas);
      g.add(box(0.7, 0.4, 0.02, mat, 0, 1.22, 0.36));
      break;
    }
    case 'wardrobe': {
      g.add(box(0.06, 1.6, 0.06, dark, -0.8, 0.8, 0));
      g.add(box(0.06, 1.6, 0.06, dark, 0.8, 0.8, 0));
      g.add(box(1.7, 0.05, 0.05, dark, 0, 1.6, 0));
      [-0.5, 0, 0.5].forEach((x, i) => g.add(box(0.4, 0.8, 0.12, new THREE.MeshLambertMaterial({ color: ['#ec4899', '#e5e7eb', '#1f2937'][i] }), x, 1.15, 0)));
      break;
    }
    case 'vanity': {
      g.add(box(1.4, 0.75, 0.6, dark, 0, 0.375, 0));
      const mirror = new THREE.Mesh(new THREE.CircleGeometry(0.5, 32), new THREE.MeshBasicMaterial({ color: '#e0f2fe' }));
      mirror.position.set(0, 1.35, -0.25);
      g.add(mirror);
      const ring = new THREE.Mesh(new THREE.TorusGeometry(0.52, 0.04, 8, 40), glow);
      ring.position.set(0, 1.35, -0.24);
      g.add(ring);
      break;
    }
    case 'voice': {
      g.add(box(0.05, 1.3, 0.05, dark, 0, 0.65, 0));
      const mic = new THREE.Mesh(new THREE.CapsuleGeometry(0.14, 0.22, 6, 16), light);
      mic.position.y = 1.5;
      g.add(mic);
      const wave = new THREE.Mesh(new THREE.TorusGeometry(0.4, 0.03, 8, 40), glow);
      wave.position.y = 1.5;
      wave.userData.spin = 0.9;
      g.add(wave);
      break;
    }
    case 'cafe': {
      g.add(box(2.0, 1.0, 0.7, dark, 0, 0.5, 0));
      g.add(box(0.6, 0.55, 0.45, light, -0.4, 1.28, 0));
      const cup = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.1, 0.2, 20), mat);
      cup.position.set(0.5, 1.1, 0);
      g.add(cup);
      break;
    }
    case 'garage': {
      g.add(box(1.8, 0.4, 0.9, mat, 0, 0.45, 0));
      g.add(box(1.0, 0.35, 0.8, mat, -0.1, 0.82, 0));
      [[-0.6, 0.45], [0.6, 0.45], [-0.6, -0.45], [0.6, -0.45]].forEach(([x, z]) => {
        const wheel = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.14, 20), dark);
        wheel.rotation.x = Math.PI / 2;
        wheel.position.set(x, 0.22, z);
        g.add(wheel);
      });
      break;
    }
    case 'market': {
      [0.5, 0.9, 1.4].forEach((h, i) => g.add(box(0.35, h, 0.35, mat, -0.5 + i * 0.5, h / 2, 0)));
      for (let i = 0; i < 5; i++) {
        const coin = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.2, 0.06, 24), new THREE.MeshLambertMaterial({ color: '#facc15' }));
        coin.position.set(0.6, 0.03 + i * 0.07, 0.6);
        g.add(coin);
      }
      break;
    }
    case 'darkroom': {
      plinth();
      g.add(box(0.8, 0.5, 0.4, dark, 0, 0.75, 0));
      const lens = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.2, 0.3, 24), light);
      lens.rotation.x = Math.PI / 2;
      lens.position.set(0, 0.75, 0.32);
      g.add(lens);
      const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.08, 12, 12), glow);
      bulb.position.set(0.3, 1.05, 0);
      g.add(bulb);
      break;
    }
    case 'atlas': {
      g.add(box(0.1, 0.9, 0.1, dark, 0, 0.45, 0));
      const globe = new THREE.Mesh(new THREE.SphereGeometry(0.5, 20, 14), new THREE.MeshBasicMaterial({ color, wireframe: true }));
      globe.position.y = 1.35;
      globe.userData.spin = 0.4;
      g.add(globe);
      break;
    }
    case 'library': {
      g.add(box(1.6, 1.4, 0.4, dark, 0, 0.7, 0));
      const colors = ['#b7791f', '#dc2626', '#2563eb', '#16a34a', '#f59e0b', '#7c3aed'];
      for (let row = 0; row < 3; row++) {
        for (let i = 0; i < 7; i++) {
          const m = new THREE.MeshLambertMaterial({ color: colors[(i + row) % colors.length] });
          g.add(box(0.16, 0.34, 0.3, m, -0.6 + i * 0.2, 0.25 + row * 0.44, 0.06));
        }
      }
      break;
    }
    case 'office': {
      const top = new THREE.Mesh(new THREE.CylinderGeometry(0.9, 0.9, 0.08, 32), mat);
      top.position.y = 0.75;
      g.add(top);
      g.add(box(0.12, 0.75, 0.12, dark, 0, 0.375, 0));
      for (let i = 0; i < 4; i++) {
        const a = (i / 4) * Math.PI * 2;
        g.add(box(0.4, 0.45, 0.4, dark, Math.cos(a) * 1.3, 0.225, Math.sin(a) * 1.3));
      }
      break;
    }
    case 'gym': {
      const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 1.6, 12), light);
      bar.rotation.z = Math.PI / 2;
      bar.position.y = 0.9;
      g.add(bar);
      [-0.65, 0.65].forEach(x => {
        const plate = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.32, 0.12, 24), mat);
        plate.rotation.z = Math.PI / 2;
        plate.position.set(x, 0.9, 0);
        g.add(plate);
      });
      g.add(box(0.1, 0.9, 0.1, dark, -0.5, 0.45, 0));
      g.add(box(0.1, 0.9, 0.1, dark, 0.5, 0.45, 0));
      break;
    }
    case 'kitchen': {
      g.add(box(2.0, 0.9, 0.7, dark, 0, 0.45, 0));
      const cup = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.12, 0.28, 20), light);
      cup.position.set(-0.4, 1.04, 0);
      g.add(cup);
      const pot = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.28, 0.3, 24), mat);
      pot.position.set(0.45, 1.05, 0);
      g.add(pot);
      break;
    }
    case 'court': {
      plinth();
      g.add(box(0.06, 1.0, 0.06, mat, 0, 1.0, 0));
      g.add(box(1.0, 0.05, 0.05, mat, 0, 1.48, 0));
      [-0.45, 0.45].forEach(x => {
        const pan = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.12, 0.05, 20), mat);
        pan.position.set(x, 1.15, 0);
        g.add(pan);
      });
      break;
    }
    case 'studio': {
      g.add(box(1.8, 0.4, 0.8, mat, 0, 0.3, 0));
      g.add(box(1.8, 0.5, 0.2, mat, 0, 0.6, -0.35));
      g.add(box(0.06, 1.5, 0.06, dark, 1.2, 0.75, 0));
      const shade = new THREE.Mesh(new THREE.ConeGeometry(0.28, 0.3, 20, 1, true), new THREE.MeshBasicMaterial({ color: '#fde68a', side: THREE.DoubleSide }));
      shade.position.set(1.2, 1.55, 0);
      g.add(shade);
      break;
    }
    default: {
      const crate = new THREE.MeshLambertMaterial({ color: '#92400e' });
      g.add(box(0.7, 0.7, 0.7, crate, -0.3, 0.35, 0));
      g.add(box(0.6, 0.6, 0.6, crate, 0.4, 0.3, 0.2));
      g.add(box(0.5, 0.5, 0.5, crate, -0.1, 0.95, 0.05));
    }
  }
  return g;
}

/** 俯视地图上的房间名牌 */
export function buildRoomLabel(room, count) {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 128;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = 'rgba(11,17,32,0.82)';
  roundRect(ctx, 4, 4, 504, 120, 24);
  ctx.fill();
  ctx.strokeStyle = THEME_COLORS[room.theme] || '#94a3b8';
  ctx.lineWidth = 6;
  ctx.stroke();
  ctx.fillStyle = '#f8fafc';
  let size = 46;
  do {
    ctx.font = `bold ${size}px -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif`;
    size -= 2;
  } while (ctx.measureText(room.name).width > 470 && size > 24);
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(room.name, 256, 52);
  ctx.fillStyle = '#94a3b8';
  ctx.font = '28px -apple-system, "PingFang SC", sans-serif';
  ctx.fillText(`${count} 个位点`, 256, 98);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false, transparent: true }));
  sprite.scale.set(12, 3, 1);
  sprite.position.copy(roomCenter(room));
  sprite.position.y = WALL_H + 2.2;
  sprite.renderOrder = 10;
  return sprite;
}

export function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}
