import * as THREE from 'three';
import { SABER, TOYS as T, LEVELS } from './config.js';
import { stepNerf, nerfFloor } from './nerf.js';
import { groundY } from './surroundings.js';
import { sfx } from './audio.js';
import { Holdable } from './holdable.js';
import { blasterModel, dartModel, gearModel, hiltModel } from './nerfmodels.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

// The kids' toys and the flashlight (#86, #87, #89), all Holdables (holdable.js): take with E, use with a
// click (touch: the action button), put back with E on their home. Built in plan space; one material per
// kind, no new lights except the flashlight's single, always-present SpotLight.

const mat = (color, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.55, ...extra });
const box = (sx, sy, sz, x, y, z, m) => { const o = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), m); o.position.set(x, y, z); o.castShadow = true; return o; };
const cyl = (r0, r1, h, m, seg = 12) => { const o = new THREE.Mesh(new THREE.CylinderGeometry(r0, r1, h, seg), m); o.castShadow = true; return o; };

const phone = () => !!globalThis.document?.body?.classList?.contains('phone');

// ---------- Nerf blasters and their darts (the models: nerfmodels.js, #3567) ----------
/** Foam darts in flight and on the floor (one small pool, simple ballistics against the floor); a dart that
 * reaches a wall or a piece of furniture leaves a paint splash in its blaster's colour (#98, marks.js). */
class Darts {
  constructor(scene) {
    const D = T.nerf.dart;
    this.list = [...Array(D.max)].map(() => {
      const g = dartModel();
      g.visible = false;
      g.userData.moving = true; // flies while the visitor stands still (detail culler, #267)
      scene.add(g);
      return { g, v: new THREE.Vector3(), flying: false };
    });
    this.next = 0;
    this.fired = 0;
    this.splashes = 0;
    this.marks = null; // set by main.js (#98)
  }

  /** The ground under a muzzle (#3241: the river park lies below Entréplan's floor). */
  groundAt(from) { return groundY(from.x, from.z); }

  /** `remote` (#667): another player's dart, only drawn — no paint, no score, not counted; { speed, blocked(a, b), life }:
   * it stops where `blocked` finds a wall and goes `life` s after it was fired. */
  fire(from, dir, color = 0x1f6fff, remote = null) {
    const d = this.list[this.next++ % this.list.length];
    Object.assign(d, { color, spent: false, from: from.clone(), remote, born: performance.now(), travelled: 0 });
    d.floor = nerfFloor(from, this.groundAt(from)); // the shooter's floor (the ground under it outdoors, #3241)
    d.g.position.copy(from);
    d.v.copy(dir).multiplyScalar(remote?.speed ?? T.nerf.dart.speed);
    d.g.lookAt(from.clone().add(dir));
    d.g.visible = true;
    d.flying = true;
    if (!remote) this.fired++;
  }

  update(dt) {
    for (const d of this.list) {
      if (d.remote && d.g.visible && performance.now() - d.born > d.remote.life * 1000) { d.g.visible = false; d.flying = false; }
      if (!d.flying) continue;
      const from = d.g.position.clone();
      d.travelled += stepNerf(d.g.position, d.v, dt, T.nerf.dart.range - d.travelled, d.floor + 0.008);
      if (d.remote) { if (d.remote.blocked?.(from, d.g.position)) { d.flying = false; continue; } } else if (!d.spent && this.marks) this.impact(d, from);
      d.g.lookAt(d.g.position.clone().add(d.v));
      if (d.g.position.y <= d.floor + 0.008) { d.g.position.y = d.floor + 0.008; d.flying = false; d.g.rotation.x = 0; }
      else if (d.flying && d.travelled >= T.nerf.dart.range - 1e-7) { d.g.visible = false; d.flying = false; }
    }
  }

  /** A dart that reached a surface (#98): a paint splash in its colour there, and it drops; the cat hisses and flees (#288). */
  impact(d, from) {
    const h = this.marks.hit(from, d.g.position, { weapon: 'dart', eye: d.from }); // a glass or cup breaks (#263)
    if (!h) return;
    d.spent = true;
    if (h.broke) { d.v.multiplyScalar(0.3); return; } // on through the pieces, slowed
    if (h.blocked) {
      d.g.position.copy(h.point).addScaledVector(h.normal, 0.03);
      d.v.copy(h.normal).multiplyScalar(0.6);
      return;
    }
    if (h.cat) this.cat?.hurt?.('dart', d.from); // it hisses and flees (#288)
    else if (h.object.userData.target) { h.object.userData.target.hit(h.point, d.from); this.marks.add('splash', h, { color: d.color, force: true, size: 0.06 }); sfx.splat(h.point); }
    else if (this.marks.add('splash', h, { color: d.color, force: true })) { this.splashes++; sfx.splat(h.point); this.onSplash?.(); }
    d.g.position.copy(h.point).addScaledVector(h.normal ?? new THREE.Vector3(), 0.03); // bounce off and fall
    d.v.copy(h.normal ?? new THREE.Vector3()).multiplyScalar(0.6);
  }

  hide() { for (const d of this.list) { d.g.visible = false; d.flying = false; } }
}

export class Blaster extends Holdable {
  constructor(scene, camera, i, darts) {
    const N = T.nerf, f = N.face, x = N.x, [a, v] = N.places[i], y = LEVELS[N.level].floor + N.y + v, z = N.z + f * a, long = N.models[i] === 'long';
    // on the wall one light mesh; in the hand the parts, which move (Foundry's near level, a phone keeps the light one)
    const model = new THREE.Group(), wall = blasterModel(i, { light: true, merged: true }), hand = blasterModel(i, { light: phone() });
    hand.visible = false; model.add(wall, hand);
    super(scene, camera, {
      name: 'blastern', backName: 'väggen', backVerb: 'hänga tillbaka blastern på', model,
      home: { pos: new THREE.Vector3(x + f * 0.072, y, z), rot: new THREE.Euler(0, Math.PI / 2 * 0 + Math.PI, 0) },
      heldPose: { pos: new THREE.Vector3(N.held.x, N.held.y, N.held.z), rot: new THREE.Euler(0.05, 0.04, 0) },
      pick: { pos: new THREE.Vector3(x + f * 0.07, y - 0.04, z + f * (long ? 0 : 0.025)), size: [0.14, 0.21, long ? 0.52 : 0.36] },
      cooldown: 0.35, useLabel: 'Skjut', grip: N.grip, // grip: the hand on its pistol grip (#195, #913)
    });
    this.darts = darts;
    this.shoots = true; // fires projectiles
    this.hitsTarget = this.clickIsUse = true; // the target on the lawn comes up (#144, #179); a click always fires (#443)
    this.i = i;
    this.kick = 0; this.shots = 0;
    Object.assign(this, { wall, hand });
  }

  near(on) { this.hand.visible = on; this.wall.visible = !on; }
  onTake() { this.near(true); sfx.click(this.where()); }
  onPut() { this.kick = 0; this.near(false); sfx.click(this.where()); }

  onUse() {
    const cam = this.camera, dir = new THREE.Vector3(0, 0, -1).applyQuaternion(cam.quaternion);
    const from = this.where().addScaledVector(dir, 0.3);
    this.darts.fire(from, dir.add(new THREE.Vector3(0, 0.03, 0)).normalize(), T.nerf.colors[this.i]);
    sfx.nerf(this.where());
    this.kick = 1; this.shots++;
  }

  tick(dt) {
    this.kick = Math.max(0, this.kick - dt * 6);
    this.model.position.z = T.nerf.held.z + 0.05 * this.kick; // recoil
    this.model.rotation.x = 0.05 + 0.2 * this.kick;
    const k = this.kick; // the trigger in and out, the slide back and forward, and the drum on to the next dart
    this.hand.userData.move({ trigger: Math.min(1, 2 * k), slide: Math.sin(Math.PI * k), turn: (this.shots - k) * T.nerf.drumStep });
  }
}

/** #3562: the board's face as a picture: a pegboard with each toy's shadow, its outline in the toy's colour, and its name. */
function boardFace() {
  const N = T.nerf, [w, h] = N.board, W = 1024, k = W / w, c = document.createElement('canvas'); c.width = W; c.height = Math.round(h * k);
  const x = c.getContext('2d'), X = (a) => (w / 2 - a) * k, Y = (v) => (h / 2 - v) * k, hex = (n) => '#' + n.toString(16).padStart(6, '0'); // a: m left of the middle, v: above it
  x.fillStyle = '#2b333b'; x.fillRect(0, 0, W, c.height);
  x.fillStyle = '#1a1f25'; for (let a = -w / 2 + 0.02; a < w / 2; a += 0.025) for (let v = -h / 2 + 0.015; v < h / 2; v += 0.025) { x.beginPath(); x.arc(X(a), Y(v), 0.003 * k, 0, 7); x.fill(); }
  x.lineJoin = 'round';
  /** What `draw` fills, grown: 16 mm out in the toy's colour, 12 mm out in the shadow's. */
  const shadow = (color, draw) => { for (const [out, ink] of [[0.016, hex(color)], [0.012, '#dfe4e8']]) { x.fillStyle = x.strokeStyle = ink; x.lineWidth = 2 * out * k; draw(); } };
  /** `model`'s own shape on the board, its origin at [a, v], with `right(x, z)` m to the right as you look at the board. */
  const cast = (color, model, [a, v], right) => {
    const tris = [], p = new THREE.Vector3(); model.updateMatrixWorld(true);
    model.traverse((m) => { if (!m.isMesh) return; const { attributes: { position: at }, index } = m.geometry; for (let n = 0; n < (index?.count ?? at.count); n++) { p.fromBufferAttribute(at, index ? index.getX(n) : n).applyMatrix4(m.matrixWorld); tris.push(X(a - right(p)), Y(v + p.y)); } });
    shadow(color, () => { for (let n = 0; n < tris.length; n += 6) { x.beginPath(); x.moveTo(tris[n], tris[n + 1]); x.lineTo(tris[n + 2], tris[n + 3]); x.lineTo(tris[n + 4], tris[n + 5]); x.closePath(); x.fill(); x.stroke(); } });
    model.traverse((m) => m.geometry?.dispose());
  };
  for (const [i, at] of N.places.entries()) cast(N.colors[i], blasterModel(i, { light: true, merged: true }), at, (p) => p.z);
  const hilt = new THREE.Group(); hilt.add(hiltModel({ light: true })); hilt.children[0].rotation.z = -Math.PI / 2; // (lying: its foot to the left)
  cast(SABER.colors[0], hilt, [SABER.z - N.z + SABER.hilt / 2, SABER.y - N.y + SABER.lift], (p) => p.x);
  for (const item of ['goggles', 'bandolier']) cast(N.gear[item].mark, gearModel(item, { light: true }), N[item], (p) => p.x);
  x.textAlign = 'center'; x.textBaseline = 'middle'; x.font = `700 ${Math.round(0.021 * k)}px Arial, sans-serif`;
  for (const [name, a, v] of N.signs) {
    const l = x.measureText(name).width + 0.022 * k; x.fillStyle = '#f4f1e8'; x.beginPath(); x.roundRect(X(a) - l / 2, Y(v) - 0.0155 * k, l, 0.031 * k, 0.004 * k); x.fill();
    x.fillStyle = '#20262c'; x.fillText(name, X(a), Y(v) + 0.001 * k);
  }
  const map = new THREE.CanvasTexture(c); map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = 4;
  return map;
}

/** The pegboard with the gear (darts, goggles) — static decoration around the blasters. */
export function nerfBoard() {
  const N = T.nerf, y0 = LEVELS[N.level].floor + N.y, [w, h] = N.board, f = N.face, g = new THREE.Group();
  g.add(box(0.02, h, w, N.x + f * 0.01, y0, N.z, mat(0x2b333b, { roughness: 0.8 }))); // floor + 0.96 … 1.74
  const face = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat(0xffffff, { roughness: 0.8, map: boardFace() }));
  face.rotation.y = f * Math.PI / 2; face.position.set(N.x + f * 0.0205, y0, N.z); g.add(face);
  const peg = mat(0x8d969e, { roughness: 0.4, metalness: 0.6 }), at = (a) => N.z + f * a;
  for (const [i, [a, v]] of N.places.entries()) for (const [u, up] of N.hooks[i]) g.add(box(0.085, 0.01, 0.01, N.x + f * 0.06, y0 + v + up, at(a + u), peg));
  for (const item of ['goggles', 'bandolier']) g.add(box(0.05, 0.01, 0.01, N.x + f * 0.045, y0 + N[item][1] + N.gear[item].peg, at(N[item][0]), peg));
  // one mesh per material
  const kinds = new Map(); for (const m of g.children) { m.updateMatrix(); (kinds.get(m.material) ?? kinds.set(m.material, []).get(m.material)).push(m.geometry.applyMatrix4(m.matrix)); }
  const made = new THREE.Group();
  for (const [material, list] of kinds) { const m = new THREE.Mesh(list.length > 1 ? mergeGeometries(list) : list[0], material); m.castShadow = m.receiveShadow = true; made.add(m); }
  for (const item of ['goggles', 'bandolier']) { // Foundry's (#3567), flat against the board
    const m = gearModel(item, { light: phone() }); m.rotation.y = f * Math.PI / 2; m.position.set(N.x + f * 0.022, y0 + N[item][1], at(N[item][0])); made.add(m);
  }
  return made;
}

// ---------- magic wands ----------
// Click / wave: sparkles from the star, and where the view points stars and butterflies appear on the
// surface (#97, marks.js `magic`) and fade away after a while.
function starShape(r0, r1) {
  const sh = new THREE.Shape();
  for (let i = 0; i < 10; i++) { const r = i % 2 ? r1 : r0, a = (i / 10) * Math.PI * 2 + Math.PI / 2; i ? sh.lineTo(Math.cos(a) * r, Math.sin(a) * r) : sh.moveTo(Math.cos(a) * r, Math.sin(a) * r); }
  return sh;
}
export function wandModel(color) {
  const g = new THREE.Group(); // along local +y, star at the top
  const stick = mat(0xffffff, { roughness: 0.3, metalness: 0.2 });
  const s = cyl(0.006, 0.008, 0.3, stick, 8); s.position.y = 0.15; g.add(s);
  const ribbon = mat(color, { roughness: 0.6 });
  for (let k = 0; k < 4; k++) { const r = box(0.002, 0.03, 0.02, 0.008, 0.06 + k * 0.05, 0, ribbon); r.rotation.y = k; g.add(r); }
  const star = new THREE.Mesh(new THREE.ExtrudeGeometry(starShape(0.05, 0.022), { depth: 0.012, bevelEnabled: false }).translate(0, 0, -0.006),
    new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.35, roughness: 0.25, metalness: 0.4 }));
  star.position.y = 0.33;
  g.add(star);
  g.userData.star = star;
  return g;
}

/** Sparkles from the wand's star (one Points cloud shared by the wands, additive, no lights). */
class Sparkles {
  constructor(scene) {
    const n = 80;
    this.geo = new THREE.BufferGeometry();
    this.geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    this.geo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    const c = document.createElement('canvas'); c.width = c.height = 32; // a soft round spark
    const g = c.getContext('2d'), rg = g.createRadialGradient(16, 16, 0, 16, 16, 16);
    rg.addColorStop(0, 'rgba(255,255,255,1)'); rg.addColorStop(0.35, 'rgba(255,255,255,0.6)'); rg.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = rg; g.fillRect(0, 0, 32, 32);
    this.pts = new THREE.Points(this.geo, new THREE.PointsMaterial({ size: 0.05, map: new THREE.CanvasTexture(c), vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false }));
    this.pts.frustumCulled = false;
    this.pts.raycast = () => {};
    scene.add(this.pts);
    this.p = [...Array(n)].map(() => ({ pos: new THREE.Vector3(), v: new THREE.Vector3(), life: 0, col: new THREE.Color() }));
    this.next = 0;
  }

  burst(at, color, k = 1) {
    for (let i = 0; i < 18 * k; i++) {
      const p = this.p[this.next++ % this.p.length];
      p.pos.copy(at);
      p.v.set((Math.random() - 0.5) * 1.2, Math.random() * 0.9, (Math.random() - 0.5) * 1.2);
      p.life = 0.6 + Math.random() * 0.6;
      p.col.setHex(color).lerp(new THREE.Color(0xffffff), Math.random() * 0.6);
    }
  }

  get live() { return this.p.filter((p) => p.life > 0).length; }

  update(dt) {
    const pos = this.geo.attributes.position, col = this.geo.attributes.color;
    this.p.forEach((p, i) => {
      if (p.life > 0) { p.life -= dt; p.v.y -= 0.6 * dt; p.pos.addScaledVector(p.v, dt); }
      const b = Math.max(0, Math.min(1, p.life * 2));
      pos.setXYZ(i, p.pos.x, p.pos.y, p.pos.z);
      col.setXYZ(i, p.col.r * b, p.col.g * b, p.col.b * b);
    });
    pos.needsUpdate = col.needsUpdate = true;
  }
}

export class Wand extends Holdable {
  constructor(scene, camera, i, sparkles) {
    const W = T.wands, y0 = LEVELS[W.level].floor + W.y, z = W.z[i];
    const hook = mat(0xf3e1ff, { roughness: 0.4 });
    const parts = [box(0.04, 0.015, 0.015, W.x - 0.02, y0 + 0.17, z, hook)];
    const model = wandModel(W.colors[i]);
    super(scene, camera, {
      name: 'trollstaven', backName: 'kroken', backVerb: 'hänga tillbaka trollstaven på', model, parts,
      home: { pos: new THREE.Vector3(W.x - 0.035, y0 - 0.17, z), rot: new THREE.Euler(0, -Math.PI / 2, 0) }, // star facing the room (west)
      heldPose: { pos: new THREE.Vector3(W.held.x, W.held.y, W.held.z), rot: new THREE.Euler(-0.9, 0, -0.2) },
      pick: { pos: new THREE.Vector3(W.x - 0.05, y0, z), size: [0.1, 0.45, 0.12] },
      swing: 5, cooldown: 0.25, useLabel: 'Trolla', grip: W.grip, // handle along lower shaft (#913)
    });
    Object.assign(this, { sparkles, color: W.colors[i], wave: 0, hitsTarget: true, clickIsUse: true }); // the lawn target comes up (#179)
  }

  onTake() { sfx.pling(this.where(), 1.4); }
  onPut() { sfx.pling(this.where(), 0.9); }

  onUse(speed) {
    const at = this.model.userData.star.getWorldPosition(new THREE.Vector3());
    this.sparkles.burst(at, this.color, speed > 0 ? 1.5 : 1);
    sfx.pling(at, 1 + Math.random() * 0.6);
    this.wave = 1;
    // where the view points (#97): stars and butterflies on the surface there; nothing hit = only sparkles
    const eye = this.camera.getWorldPosition(new THREE.Vector3()), dir = new THREE.Vector3(0, 0, -1).applyQuaternion(this.camera.quaternion);
    const h = this.marks?.hit(eye, eye.clone().addScaledVector(dir, T.wands.reach), { weapon: 'wand' }); // magic breaks glass too (#263)
    if (h?.broke || h?.blocked) return;
    if (h?.cat) this.cat?.hurt?.('wand', eye); // it hisses and flees (#288)
    else if (h) {
      this.marks.magic(h, eye); this.magics = (this.magics ?? 0) + 1;
      this.onMagic?.(); // statistics and points (#197)
      h.object.userData.target?.hit(h.point, eye); // magic on the target scores too (#179)
    }
  }

  tick(dt) {
    this.wave = Math.max(0, this.wave - dt * 3);
    const k = Math.sin(this.wave * Math.PI);
    this.model.rotation.set(-0.9 - 0.7 * k, 0, -0.2 + 0.4 * k);
  }
}

/** A unicorn headband on its own hook (decoration). */
export function headband() {
  const W = T.wands, y0 = LEVELS[W.level].floor + W.y, g = new THREE.Group();
  const band = new THREE.Mesh(new THREE.TorusGeometry(0.075, 0.008, 8, 20, Math.PI), mat(0xffb3dd));
  band.rotation.y = Math.PI / 2; band.position.set(W.x - 0.03, y0 - 0.02, W.headband.z);
  const horn = cyl(0.001, 0.016, 0.08, mat(0xffe27a, { metalness: 0.4, roughness: 0.3 }), 10);
  horn.position.set(W.x - 0.03, y0 + 0.09, W.headband.z);
  g.add(band, horn, box(0.04, 0.015, 0.015, W.x - 0.02, y0 + 0.07, W.headband.z, mat(0xf3e1ff)));
  return g;
}

// ---------- the flashlight ----------
export class Flashlight extends Holdable {
  constructor(scene, camera) {
    const F = T.flashlight, y0 = LEVELS[F.level].floor + F.y;
    const g = new THREE.Group(); // pointing along local −z
    const body = mat(0x22252a, { roughness: 0.4, metalness: 0.5 });
    const b = cyl(0.016, 0.016, 0.16, body, 14); b.rotation.x = Math.PI / 2; g.add(b);
    const head = cyl(0.026, 0.018, 0.05, body, 14); head.rotation.x = Math.PI / 2; head.position.z = -0.1; g.add(head);
    const lensMat = new THREE.MeshBasicMaterial({ color: 0x333333, toneMapped: false });
    const lens = new THREE.Mesh(new THREE.CircleGeometry(0.022, 16), lensMat); lens.position.z = -0.1251; lens.rotation.y = Math.PI; g.add(lens);
    g.add(box(0.012, 0.008, 0.02, 0, 0.018, 0.02, mat(0xff5a2a)));
    super(scene, camera, {
      name: 'ficklampan', backName: F.back[0], backVerb: F.back[1], model: g, // in the EL/C cabinet (#604)
      home: { pos: new THREE.Vector3(F.x, y0, F.z), rot: new THREE.Euler(0, F.turn, 0) },
      heldPose: { pos: new THREE.Vector3(F.held.x, F.held.y, F.held.z), rot: new THREE.Euler(0.03, 0.06, 0) },
      pick: { pos: new THREE.Vector3(F.x, y0 + 0.03, F.z), size: [0.3, 0.12, 0.3] },
      cooldown: 0.2, useLabel: 'Tänd / släck',
    });
    // the one SpotLight, always in the scene (intensity 0 when off): no shader recompiles
    this.spot = new THREE.SpotLight(F.spot.color, 0, F.spot.distance, F.spot.angle, F.spot.penumbra, 1.6);
    this.spot.castShadow = false;
    scene.add(this.spot, this.spot.target);
    Object.assign(this, { on: false, lensMat });
  }

  set lit(v) {
    this.on = v;
    this.spot.intensity = v ? T.flashlight.spot.intensity : 0;
    this.lensMat.color.setHex(v ? 0xfff3d0 : 0x333333);
  }

  onTake() { this.lit = true; sfx.click(this.where()); }
  onPut() { this.lit = false; sfx.click(this.where()); }
  onUse() { this.lit = !this.on; sfx.click(this.where()); }

  tick() {
    if (!this.on) return;
    const cam = this.camera, dir = new THREE.Vector3(0, 0, -1).applyQuaternion(cam.quaternion);
    this.spot.position.copy(cam.position).addScaledVector(dir, 0.2).add(new THREE.Vector3(0, -0.15, 0));
    this.spot.target.position.copy(cam.position).addScaledVector(dir, 6);
    this.spot.target.updateMatrixWorld();
  }
}

/** Everything: [holdables], the static decorations, and an update for the darts and sparkles. */
export function buildToys(scene, camera) {
  const darts = new Darts(scene), sparkles = new Sparkles(scene);
  const blasters = [0, 1, 2].map((i) => new Blaster(scene, camera, i, darts));
  const wands = [0, 1, 2].map((i) => new Wand(scene, camera, i, sparkles));
  const flashlight = new Flashlight(scene, camera);
  const deco = [nerfBoard(), headband()];
  deco.forEach((d) => scene.add(d));
  return {
    items: [...blasters, ...wands, flashlight], blasters, wands, flashlight, darts, sparkles, deco,
    update(dt) { darts.update(dt); sparkles.update(dt); },
  };
}
