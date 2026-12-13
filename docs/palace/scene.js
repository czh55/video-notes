import * as THREE from 'three';
import { OrbitControls } from '../vendor/three/OrbitControls.js';
import {
  buildRoom, buildCorridor, buildRoomLabel, computeConnections, buildWalkable,
  roomCenter, HALF, EYE, SPACING,
} from './rooms.js';

const WALK_SPEED = 4.2;
const LOOK_SPEED = 0.0042;
const CLICK_SLOP = 6;

/**
 * 场景与相机：第一人称漫游（walk）与俯视地图（map）两种模式，
 * 以及相机飞行、射线拾取、按房间的 LOD 调度。
 */
export class PalaceScene {
  constructor(container, palace, events) {
    this.container = container;
    this.palace = palace;
    this.events = events; // { onHover(locus, x, y), onClickLocus(locus), onClickRoom(room), onRoomChange(room) }
    this.mode = 'walk';
    this.keys = new Set();
    this.yaw = 0;
    this.pitch = 0;
    this.fly = null;
    this.currentRoom = null;
    this.clock = new THREE.Clock();
    this.lodTimer = 0;
    this.spinners = [];

    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, matchMedia('(pointer: coarse)').matches ? 1.5 : 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    container.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color('#0b1120');
    this.fog = new THREE.Fog('#0b1120', 16, 48);
    this.scene.fog = this.fog;
    this.camera = new THREE.PerspectiveCamera(65, 1, 0.1, 400);
    this.camera.rotation.order = 'YXZ';

    this.scene.add(new THREE.HemisphereLight('#e2e8f0', '#1e293b', 1.6));
    const sun = new THREE.DirectionalLight('#ffffff', 0.9);
    sun.position.set(20, 40, 10);
    this.scene.add(sun);

    this.roomsById = Object.fromEntries(palace.rooms.map(r => [r.id, r]));
    const { doors, corridors } = computeConnections(palace.rooms, palace.route);
    this.walkable = buildWalkable(palace.rooms, corridors);
    this.floors = [];
    this.labels = [];
    palace.rooms.forEach(room => {
      const { group, floor, prop } = buildRoom(room, doors[room.id]);
      this.scene.add(group);
      this.floors.push(floor);
      prop.traverse(o => { if (o.userData.spin) this.spinners.push(o); });
      const label = buildRoomLabel(room, room.loci.length);
      label.visible = false;
      this.labels.push(label);
      this.scene.add(label);
    });
    corridors.forEach(c => this.scene.add(buildCorridor(c)));

    const xs = palace.rooms.map(r => r.grid[0]), zs = palace.rooms.map(r => r.grid[1]);
    this.mapCenter = new THREE.Vector3(
      (Math.min(...xs) + Math.max(...xs)) / 2 * SPACING, 0,
      (Math.min(...zs) + Math.max(...zs)) / 2 * SPACING
    );
    this.mapSpan = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...zs) - Math.min(...zs)) + 1;

    this.orbit = new OrbitControls(this.camera, this.renderer.domElement);
    this.orbit.enabled = false;
    this.orbit.enableDamping = true;
    this.orbit.maxPolarAngle = 1.25;
    this.orbit.minDistance = 10;
    this.orbit.maxDistance = 140;
    this.orbit.screenSpacePanning = false;

    this.raycaster = new THREE.Raycaster();
    this.pointer = new THREE.Vector2();
    this.bindInput();
    window.addEventListener('resize', () => this.resize());
    this.resize();
  }

  setLoci(loci) {
    this.loci = loci;
  }

  resize() {
    const w = this.container.clientWidth, h = this.container.clientHeight;
    this.renderer.setSize(w, h);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  /* ---------- 模式 ---------- */

  enterWalk(pos, look) {
    this.mode = 'walk';
    this.orbit.enabled = false;
    this.scene.fog = this.fog;
    this.labels.forEach(l => { l.visible = false; });
    this.flyTo(pos, look);
  }

  enterMap() {
    this.mode = 'map';
    this.scene.fog = null;
    this.labels.forEach(l => { l.visible = true; });
    const d = (this.mapSpan * SPACING * 0.62 + 14) / Math.min(1, this.camera.aspect * 1.1);
    const pos = this.mapCenter.clone().add(new THREE.Vector3(0, d * 0.85, d * 0.6));
    this.flyTo(pos, this.mapCenter, 1000, () => {
      this.orbit.target.copy(this.mapCenter);
      this.orbit.enabled = true;
      this.orbit.update();
    });
    this.events.onRoomChange?.(null);
    this.currentRoom = null;
  }

  enterRoom(room) {
    const c = roomCenter(room);
    this.enterWalk(new THREE.Vector3(c.x, EYE, c.z + HALF - 1), new THREE.Vector3(c.x, EYE, c.z - HALF));
  }

  /* ---------- 相机飞行 ---------- */

  flyTo(pos, look, duration = 900, done) {
    const fromQ = this.camera.quaternion.clone();
    const m = new THREE.Matrix4().lookAt(pos, look, new THREE.Vector3(0, 1, 0));
    const toQ = new THREE.Quaternion().setFromRotationMatrix(m);
    this.orbit.enabled = false;
    this.fly = { from: this.camera.position.clone(), to: pos.clone(), fromQ, toQ, t: 0, duration, done };
  }

  stepFly(dt) {
    const f = this.fly;
    f.t = Math.min(1, f.t + (dt * 1000) / f.duration);
    const k = f.t < 0.5 ? 2 * f.t * f.t : 1 - Math.pow(-2 * f.t + 2, 2) / 2;
    this.camera.position.lerpVectors(f.from, f.to, k);
    this.camera.quaternion.slerpQuaternions(f.fromQ, f.toQ, k);
    if (f.t >= 1) {
      this.fly = null;
      const e = new THREE.Euler().setFromQuaternion(this.camera.quaternion, 'YXZ');
      this.yaw = e.y;
      this.pitch = e.x;
      f.done?.();
    }
  }

  /* ---------- 输入 ---------- */

  bindInput() {
    const el = this.renderer.domElement;
    let down = null;
    el.addEventListener('pointerdown', e => {
      down = { x: e.clientX, y: e.clientY, lx: e.clientX, ly: e.clientY, moved: 0 };
      if (this.mode === 'walk') el.setPointerCapture(e.pointerId);
    });
    el.addEventListener('pointermove', e => {
      if (down) {
        const dx = e.clientX - down.lx, dy = e.clientY - down.ly;
        down.moved += Math.abs(dx) + Math.abs(dy);
        down.lx = e.clientX;
        down.ly = e.clientY;
        if (this.mode === 'walk' && !this.fly) {
          this.yaw += dx * LOOK_SPEED;
          this.pitch = THREE.MathUtils.clamp(this.pitch + dy * LOOK_SPEED, -1.2, 1.2);
        }
        return;
      }
      if (e.pointerType === 'mouse') this.hoverAt(e.clientX, e.clientY);
    });
    const up = e => {
      if (down && down.moved < CLICK_SLOP) this.clickAt(e.clientX, e.clientY);
      down = null;
    };
    el.addEventListener('pointerup', up);
    el.addEventListener('pointercancel', () => { down = null; });
    el.addEventListener('pointerleave', () => this.events.onHover?.(null));

    window.addEventListener('keydown', e => {
      if (e.target instanceof Element && e.target.closest('input, textarea')) return;
      this.keys.add(e.code);
    });
    window.addEventListener('keyup', e => this.keys.delete(e.code));
    window.addEventListener('blur', () => this.keys.clear());
  }

  pick(x, y, targets) {
    const rect = this.renderer.domElement.getBoundingClientRect();
    this.pointer.set(((x - rect.left) / rect.width) * 2 - 1, -((y - rect.top) / rect.height) * 2 + 1);
    this.raycaster.setFromCamera(this.pointer, this.camera);
    return this.raycaster.intersectObjects(targets, false)[0] || null;
  }

  hoverAt(x, y) {
    if (!this.loci || this.fly) return;
    const hit = this.pick(x, y, this.loci.meshes());
    const ok = hit && (this.mode === 'map' || hit.distance < 14);
    this.loci.setHover(ok ? hit.object : null);
    this.renderer.domElement.style.cursor = ok ? 'pointer' : '';
    this.events.onHover?.(ok ? hit.object.userData.locus : null, x, y);
  }

  clickAt(x, y) {
    if (!this.loci || this.fly) return;
    const hit = this.pick(x, y, [...this.loci.meshes(), ...this.floors]);
    if (!hit) return;
    if (hit.object.userData.locus) {
      if (this.mode === 'walk' && hit.distance > 14) return;
      this.events.onClickLocus?.(hit.object.userData.locus);
    } else if (hit.object.userData.roomId && this.mode === 'map') {
      this.events.onClickRoom?.(this.roomsById[hit.object.userData.roomId]);
    }
  }

  /* ---------- 每帧 ---------- */

  stepWalk(dt) {
    let fwd = 0, side = 0;
    if (this.keys.has('KeyW') || this.keys.has('ArrowUp')) fwd += 1;
    if (this.keys.has('KeyS') || this.keys.has('ArrowDown')) fwd -= 1;
    if (this.keys.has('KeyA') || this.keys.has('ArrowLeft')) side -= 1;
    if (this.keys.has('KeyD') || this.keys.has('ArrowRight')) side += 1;
    if (fwd || side) {
      const speed = WALK_SPEED * (this.keys.has('ShiftLeft') || this.keys.has('ShiftRight') ? 2 : 1) * dt;
      const sin = Math.sin(this.yaw), cos = Math.cos(this.yaw);
      const dx = (-sin * fwd + cos * side) * speed;
      const dz = (-cos * fwd - sin * side) * speed;
      const p = this.camera.position;
      if (this.walkable(p.x + dx, p.z + dz)) { p.x += dx; p.z += dz; }
      else if (this.walkable(p.x + dx, p.z)) p.x += dx;
      else if (this.walkable(p.x, p.z + dz)) p.z += dz;
      this.events.onMove?.();
    }
    this.camera.rotation.set(this.pitch, this.yaw, 0, 'YXZ');
  }

  detectRoom() {
    const p = this.camera.position;
    const room = this.palace.rooms.find(r => {
      const c = roomCenter(r);
      return Math.abs(p.x - c.x) <= HALF && Math.abs(p.z - c.z) <= HALF;
    });
    if (room && room !== this.currentRoom) {
      this.currentRoom = room;
      this.events.onRoomChange?.(room);
    }
  }

  activeRooms() {
    const set = new Set();
    if (this.mode === 'walk' && this.currentRoom) {
      set.add(this.currentRoom.id);
      const i = this.palace.route.indexOf(this.currentRoom.id);
      [i - 1, i + 1].forEach(j => { if (this.palace.route[j]) set.add(this.palace.route[j]); });
    }
    return set;
  }

  start() {
    const loop = () => {
      requestAnimationFrame(loop);
      const dt = Math.min(this.clock.getDelta(), 0.1);
      if (this.fly) this.stepFly(dt);
      else if (this.mode === 'walk') this.stepWalk(dt);
      else this.orbit.update();
      if (this.mode === 'walk') this.detectRoom();
      this.spinners.forEach(o => { o.rotation.y += o.userData.spin * dt; });
      this.lodTimer -= dt;
      if (this.lodTimer <= 0 && this.loci) {
        this.lodTimer = 0.35;
        this.loci.updateLOD(this.activeRooms());
      }
      this.renderer.render(this.scene, this.camera);
    };
    loop();
  }
}
