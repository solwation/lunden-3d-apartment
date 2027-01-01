import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { LEVELS, SOFFITS, LIGHTING as L, DOOR_TRIM, STAIR, PIECE_COPIES } from './config.js';
import { lampMaterials, lampGlows } from './interior.js';
import { sfx } from './audio.js';
import { stairHeight } from './stairs.js';
import { buildLampWashes } from './lampwash.js';
import { Pendant } from './pendants.js';
import { lampshade } from './foundry-lampshade.js';
import { spotlights } from './foundry-spotlights.js';
import { ShadePools } from './shadepools.js';
import { roomEnv } from './roomprobe.js';
import { IndoorHalos, shadeEmission } from './indoorhalo.js';
import { spillColour } from './screenspill.js';

// Room lights: a switch by every room's door (E) turns the room's lamps on and off — a ceiling
// lamp per room (spots / globe / LED strips where interior.js built those) — and floor lamps
// toggle on their own and switch themselves with the dusk (#234). Light comes from a small pool of shadowless point
// lights given to the lit lamps on the visitor's level that matter most, so the shader light count never changes.

const plateMat = new THREE.MeshStandardMaterial({ color: 0xf6f6f3, roughness: 0.5 });
const rockerMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.35 });

function ceilingAt(level, x, z) {
  const s = SOFFITS.find((s) => s.level === level && x > s.x0 && x < s.x1 && z > s.z0 && z < s.z1);
  return LEVELS[level].floor + (s ? s.height : LEVELS[level].ceiling);
}

// The little painted room for glossy metal (#307) lives in roomprobe.js now (#2151: the room probe's fallback); re-exported.
export { roomEnv };

/** The mains (#604, power.js): 1 = power, 0 = a power cut; in between while the fuse box crackles (the lamps flicker).
 * Switches and small lamps keep their own on / off through a cut (`room.on`), so they come back as they were; only
 * what they show and light is scaled by it. */
let supply = 1;
const powered = () => supply > 0.5;

/** Emissive bits that show a lamp is on: on = warm glow, off = plain white plastic/glass. */
function setGlow(material, on) {
  const lit = material.userData.lit; // own colours when lit (e.g. the dark string shade, #174)
  if (lit) { material.emissive.setHex(on ? lit.emissive : 0x000000); material.emissiveIntensity = on ? lit.intensity : 0; return; }
  if (material.userData.glow) { material.opacity = on ? material.userData.glow : 0; material.visible = on; return; }
  material.emissive.setHex(on ? 0xfff2dc : 0x000000);
  material.emissiveIntensity = on ? 1.2 : 0;
  material.color.setHex(on ? 0xffffff : 0xe9e9e6);
}

/** A pleated paper lamp shade (Le Klint style, #134): `rows` rings of `n` points, every other ring turned half
 * a step and pulled in a little, so the facets between them fold into diamonds. Open at the top and bottom;
 * bottom at y 0, height h, widest radius r. Non-indexed, for flat shading. */
function pleatedShade(r, h, n = 20, rows = 7) {
  const ring = (j) => {
    const t = j / rows, rad = r * (0.7 + 0.3 * Math.sin(Math.PI * t)) * (j % 2 ? 0.94 : 1);
    return [...Array(n + 1)].map((_, i) => { const u = (i + (j % 2) * 0.5) / n, a = u * Math.PI * 2; return { p: [Math.cos(a) * rad, t * h, Math.sin(a) * rad], uv: [u, t] }; });
  };
  const pos = [], uv = [];
  const tri = (...vs) => { for (const v of vs) { pos.push(...v.p); uv.push(...v.uv); } };
  for (let j = 0; j < rows; j++) {
    const A = ring(j), B = ring(j + 1);
    for (let i = 0; i < n; i++) {
      if (j % 2 === 0) tri(A[i], B[i], A[i + 1], A[i + 1], B[i], B[i + 1]); // ring j+1 is turned +½ step
      else tri(A[i], B[i + 1], A[i + 1], A[i], B[i], B[i + 1]);             // ring j is turned +½ step
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.computeVertexNormals();
  // the folds as faint lines on the paper (they show through when it is lit): the facet edges in uv space
  const c = document.createElement('canvas');
  c.width = 512; c.height = 256;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#ffffff'; ctx.fillRect(0, 0, c.width, c.height);
  ctx.strokeStyle = 'rgba(150,140,125,0.55)'; ctx.lineWidth = 2;
  for (let k = 0; k < pos.length / 9; k++) for (let e = 0; e < 3; e++) {
    const q0 = (k * 3 + e) * 2, q1 = (k * 3 + (e + 1) % 3) * 2;
    if (Math.abs(uv[q0 + 1] - uv[q1 + 1]) < 1e-6) continue; // only the slanted folds: they make the diamonds
    ctx.beginPath(); ctx.moveTo(uv[q0] * c.width, (1 - uv[q0 + 1]) * c.height); ctx.lineTo(uv[q1] * c.width, (1 - uv[q1 + 1]) * c.height); ctx.stroke();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  g.userData.folds = tex;
  return g;
}

/** Colour map of `n` vertical black strings round a shade, a little uneven (the shade itself is see-through). */
function stringTexture(n) {
  const c = document.createElement('canvas'); c.width = 2048; c.height = 8;
  const g = c.getContext('2d');
  g.fillStyle = '#2c2a28'; g.fillRect(0, 0, c.width, c.height);
  const w = c.width / n;
  for (let i = 0; i < n; i++) { const k = 6 + ((i * 7919) % 11); g.fillStyle = `rgb(${k},${k},${k})`; g.fillRect(i * w, 0, w * 0.6, c.height); }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
  return t;
}

class Room {
  constructor(level, name) {
    Object.assign(this, { level, name, on: false, lamps: [], mats: [] });
  }

  toggle() {
    this.on = !this.on;
    for (const m of this.mats) setGlow(m, this.on && powered());
  }
}

/** Light switch on a wall: plate + rocker; looking at it + E toggles its room. */
/**
 * Distance from (x, z) along the room normal (nx, nz) to a wall face running along (ax, az) that
 * faces the room and covers ±HALF of a switch plate around the point; null when there is none
 * within 0.3 m.
 */
const HALF = 0.045; // the plate is 8.5 cm wide
function wallFace(segs, x, z, nx, nz, ax, az, inRoom) {
  let best = null;
  for (const [x0, z0, x1, z1] of segs) {
    const dx = x1 - x0, dz = z1 - z0, len = Math.hypot(dx, dz);
    if (len < 2 * HALF || Math.abs((dx * nx + dz * nz) / len) > 0.05) continue; // must run along the wall
    const off = (x0 - x) * nx + (z0 - z) * nz; // distance of the face from the door line
    if (off < -0.005 || off > 0.3) continue;
    const t0 = (x0 - x) * ax + (z0 - z) * az, t1 = (x1 - x) * ax + (z1 - z) * az; // the segment along the wall
    if (Math.min(t0, t1) > -HALF || Math.max(t0, t1) < HALF) continue; // must cover the whole plate
    // the face of the wall that looks into this room: room in front of it, wall behind it
    if (!inRoom(x + nx * (off + 0.08), z + nz * (off + 0.08)) || inRoom(x + nx * (off - 0.03), z + nz * (off - 0.03))) continue; // room-map cells are coarse
    if (best === null || off < best) best = off;
  }
  return best;
}

/**
 * Where the room switches go (#620 shares it with the visited flats, visitlights.js): by the latch side of every interior
 * swing door, on the room's side — [{ level, name, x, z, normal }] in the coordinates of `segsOf[level]` (wall outlines)
 * and the doors' `opening()`; `off` = what the doors' `hinge` lacks to be in those (a flat's origin), `manual` = rooms
 * that get their switch by hand (LIGHTING.manual: none here). `maps[level]` answers at / exact in those coordinates.
 */
export function switchSpots(doors, levelOf, maps, segsOf, [offX, offZ], manual = []) {
  const out = [];
  for (const d of doors) {
    if (d.kind !== 'swing' || d.name === 'ytterdörren') continue;
    const level = levelOf(d), map = maps[level];
    const { center: [cx, cz], normal: [nx, nz] } = d.opening();
    for (const side of [1, -1]) {
      const name = map.at(cx + nx * side * 0.35, cz + nz * side * 0.35);
      if (!name || manual.some((m) => m.level === level && m.room === name)) continue;
      // on the wall past the latch end of the closed leaf, just beyond the architrave (else beside
      // the hinge): snap onto the real wall face found in the level's wall outlines — a wall segment
      // running along the door line, facing this room, that covers the whole switch plate (#76: the
      // raster room map put one in the air beside a short wall stub in WC/dusch)
      const ax = Math.sin(d.closedAngle), az = Math.cos(d.closedAngle), tw = DOOR_TRIM.width;
      const segs = segsOf[level];
      for (const along of [0.06, 0.05, 0.08, 0.1].map((k) => d.len + tw + k).concat([-(tw + 0.06), -(tw + 0.1)])) {
        const lx = d.hinge[0] + offX + ax * along, lz = d.hinge[1] + offZ + az * along;
        const face = wallFace(segs, lx, lz, nx * side, nz * side, ax, az, (px, pz) => map.exact(px, pz) === name);
        if (face === null) continue;
        out.push({ level, name, x: lx + nx * side * face, z: lz + nz * side * face, normal: [nx * side, nz * side] });
        break;
      }
    }
  }
  return out;
}

export class Switch {
  constructor(room, x, y, z, [nx, nz]) {
    Object.assign(this, { room, kind: 'switch', name: 'lampan' });
    const g = new THREE.Group();
    g.add(new THREE.Mesh(new THREE.BoxGeometry(0.085, 0.085, 0.012), plateMat));
    this.rocker = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.05, 0.01), rockerMat);
    this.rocker.position.z = 0.009;
    g.add(this.rocker);
    g.position.set(x + nx * 0.006, y, z + nz * 0.006);
    g.rotation.y = Math.atan2(nx, nz);
    g.traverse((m) => { m.userData.door = this; });
    this.object = g;
    this.pickable = g;
    this.update();
  }

  get isOpen() { return this.room.on; }
  get verb() { return this.room.on ? 'släcka' : 'tända'; }

  toggle() {
    this.room.toggle();
    this.update();
    sfx.click(this.object.position);
  }

  update() { this.rocker.rotation.x = this.room.on ? 0.18 : -0.18; }
}

/** A small lamp (floor/work/reading lamp, BESTÅ spots, bench light, mirror LED … from world.lamps): E on it toggles it;
 * unless its spec says `auto: false` it also switches itself with the dusk (#234, Lights.updateAuto). `room.on` is
 * where it is going, `k` how far on it is (a fade when it switches itself, at once by hand). */
/** A small lamp gives light only while it is there: not hidden with the furniture (F; its own flag is ignored, pick
 * helpers are invisible) nor by the Christmas tree's season layer (#571, `seasonHidden` on it or a parent). */
const shown = (f) => { for (let p = f.spec.object; p; p = p.parent) if (p.userData.seasonHidden || (p !== f.spec.object && !p.visible)) return false; return true; };

/** #2199: a TV that is on as a lamp-wash entry (no real light): at the glass, its lobe along the screen's normal, its colour the picture's average. */
class ScreenSpill {
  constructor(tv) {
    const C = L.screenSpill;
    this.tv = tv; this.stamp = -1; this.recolored = false; this.seen = '';
    this.lamp = { pos: new THREE.Vector3(), color: new THREE.Color(0), intensity: 1, range: C.range, level: 0, shade: C.shade, axis: new THREE.Vector3(0, 0, 1) };
    this.place();
  }
  get on() { return this.tv.isOpen || this.tv.videoActive; }
  /** Seat the lamp in front of the screen (it follows a moved TV); true when it moved. */
  place() {
    const m = this.tv.mesh, p = new THREE.Vector3(), n = new THREE.Vector3(0, 0, 1);
    m.updateWorldMatrix(true, false);
    m.getWorldPosition(p); n.transformDirection(m.matrixWorld);
    p.addScaledVector(n, L.screenSpill.lift);
    const key = `${p.x.toFixed(2)},${p.y.toFixed(2)},${p.z.toFixed(2)},${n.x.toFixed(2)},${n.z.toFixed(2)}`;
    if (key === this.seen) return false;
    this.seen = key; this.lamp.pos.copy(p); this.lamp.axis.copy(n); this.lamp.level = p.y > LEVELS[0].floor + 1.6 ? 1 : 0;
    return true;
  }
  /** The picture's colour changed since the last call (≤ 10 a second): the lamp's colour × intensity again. */
  refresh() {
    const sp = this.tv.spill;
    if (!sp || sp.stamp === this.stamp) return false;
    this.stamp = sp.stamp;
    this.lamp.color.setRGB(...spillColour(sp.rgb)); // (linear)
    this.recolored = true;
    return true;
  }
}

class FloorLamp {
  constructor(spec) {
    Object.assign(this, { kind: 'lamp', name: spec.name ?? 'golvlampan', on: false, spec, auto: spec.auto !== false, k: 0 });
    this.room = { on: false, lamps: [], mats: [spec.shade] };
    const p = spec.object.getWorldPosition(new THREE.Vector3());
    // one pool-light anchor at `offset` / `height` from the object, or several (`anchors`: [{ offset, height, light }],
    // the bench light's long strip, #285): each is a candidate of its own, the pool lights the ones that matter
    for (const a of spec.anchors ?? [{ offset: spec.offset, height: spec.height, light: spec.light }]) {
      const [ox, oz] = a.offset ?? [0, 0];
      const lamp = { pos: new THREE.Vector3(p.x + ox, p.y + a.height, p.z + oz), ...L.floorLamp, ...(a.light ?? {}), level: spec.level, owner: this };
      if (lamp.axis) lamp.axis = new THREE.Vector3(...lamp.axis).normalize(); // (a shaded lamp's mouth, #2191)
      this.room.lamps.push(lamp);
    }
    spec.object.traverse((m) => { m.userData.door = this; });
    spec.mirrorReflector?.traverse((m) => { m.userData.door = this; });
    this.pickable = spec.object;
    spec.lamp = this; // (a builder's other targets reach the lamp)
    if (spec.options) this.options = () => spec.options(this); // a choice of actions (#367, the Hue Go's colours, #428)
    this.set(false);
  }

  get isOpen() { return this.room.on; }
  get verb() { return this.room.on ? 'släcka' : 'tända'; }

  /** On or off at once (E, &lights, tests). */
  set(on) {
    this.room.on = on;
    this.k = on ? 1 : 0;
    this.show();
  }

  /** Fade towards `room.on` (called every frame). */
  update(dt) {
    const goal = this.room.on ? 1 : 0;
    if (this.k === goal) return;
    this.k += Math.sign(goal - this.k) * Math.min(Math.abs(goal - this.k), dt / L.auto.fade);
    this.show();
  }

  /** How brightly it shows now: its fade × the mains (#604; the Christmas tree's bulbs follow it). */
  get glow() { return this.k * supply; }

  show() {
    const k = this.glow;
    this.spec.shade.emissiveIntensity = 0.04 + 0.86 * k;
    for (const m of this.spec.glows ?? []) { m.opacity = k * (m.userData.on ?? m.userData.glow); m.visible = k > 0.001; } // additive washes (#221)
  }

  toggle() {
    this.set(!this.room.on);
    sfx.click(this.room.lamps[0].pos);
  }

  /** Another light colour (#409, the Hue Go's scenes): the glow, the pool light and the shader wash (Lights.update). */
  recolor(hex) {
    for (const l of this.room.lamps) l.color = hex;
    this.spec.shade.emissive?.setHex(hex);
    this.color = hex; // (keep.js)
    this.colorRev = (this.colorRev ?? 0) + 1; // (#1177: a choice of the visitor's, which a disco never undoes)
    this.recolored = true;
  }

  /** A passing colour (#1177, the disco): the glow, the pool light and the wash like recolor, but not `color` (keep.js
   * never saves it) and not `colorRev`. Lights.restoreColors puts the lamp back. */
  tint(hex) {
    for (const l of this.room.lamps) l.color = hex;
    this.spec.shade.emissive?.setHex(hex);
    this.recolored = true;
  }
}

/** Does the line a → b (plan x/z) cross one of the wall outline segments? (the ends just short of b don't count) */
function blocked(segs, ax, az, bx, bz) {
  for (const [cx, cz, dx, dz] of segs) {
    const d = (bx - ax) * (dz - cz) - (bz - az) * (dx - cx);
    if (Math.abs(d) < 1e-9) continue;
    const t = ((cx - ax) * (dz - cz) - (cz - az) * (dx - cx)) / d;
    if (t <= 0 || t >= 0.97) continue;
    const u = ((cx - ax) * (bz - az) - (cz - az) * (bx - ax)) / d;
    if (u > 0 && u < 1) return true;
  }
  return false;
}

export class Lights {
  /** world: from buildWorld (roomMaps, doors, lamps); scene: where switches + fixtures go. */
  constructor(scene, world, { quality, lowMemory = false } = {}) {
    this.lowMemory = lowMemory;
    this.rooms = new Map();
    this.switches = [];
    const room = (level, name) => {
      const key = `${level}:${name}`;
      if (!this.rooms.has(key)) this.rooms.set(key, new Room(level, name));
      return this.rooms.get(key);
    };
    const fixtureMats = new Map();
    // a lamp at the centre of every labelled region; a ceiling fixture where interior.js
    // didn't build lights of its own (wet rooms have spots, Tvätt its globe)
    world.roomMaps.forEach((map, level) => {
      for (const r of map.regions()) {
        if (r.area < 0.6) continue;
        const R = room(level, r.name);
        const key = `${level}:${r.name}`;
        const own = lampMaterials.get(key);
        let underStair = false;
        // a region centre under the stair opening has no ceiling (#88): move the lamp just outside the
        // opening, to the nearest spot that still belongs to the room
        if (level === 0) {
          const h = STAIR.hole, m = 0.35;
          if (r.x > h.x0 - m && r.x < h.x1 + m && r.z > h.z0 - m && r.z < h.z1 + m) {
            const cands = [[h.x0 - m, r.z], [h.x1 + m, r.z], [r.x, h.z0 - m], [r.x, h.z1 + m]]
              .sort((a, b) => Math.hypot(a[0] - r.x, a[1] - r.z) - Math.hypot(b[0] - r.x, b[1] - r.z));
            const ok = cands.find(([x, z]) => map.exact(x, z) === r.name);
            if (ok) [r.x, r.z] = ok;
            else underStair = true; // a room under the stair (the Klk): its ceiling is the stair's underside
          }
        }
        let y = ceilingAt(level, r.x, r.z);
        if (underStair) {
          let best = null;
          for (let x = STAIR.hole.x0 + 0.1; x < STAIR.hole.x1; x += 0.1) for (let z = STAIR.hole.z0 + 0.1; z < STAIR.hole.z1; z += 0.1) {
            const sh = stairHeight(x, z);
            if (sh !== null && map.exact(x, z) === r.name && (!best || sh > best[2])) best = [x, z, sh];
          }
          if (best) { [r.x, r.z] = best; y = best[2] - 0.28; } // under the highest tread above the Klk, below its slab
        }
        const spec = L.wetRooms.includes(r.name) ? L.spots : L.ceiling;
        if (own && !R.mats.includes(own)) R.mats.push(own);
        for (const m of lampGlows.get(key) ?? []) if (!R.mats.includes(m)) R.mats.push(m);
        if (L.pendants.some((p) => p.replaces && p.level === level && p.room === r.name)) continue; // its own pendant instead (#134)
        R.lamps.push({ pos: new THREE.Vector3(r.x, y - 0.25, r.z), ...spec, level });
        if (!L.wetRooms.includes(r.name) && r.name !== 'Tvätt') {
          if (!fixtureMats.has(key)) fixtureMats.set(key, new THREE.MeshStandardMaterial({ color: 0xe9e9e6, roughness: 0.4 }));
          const m = fixtureMats.get(key);
          if (!R.mats.includes(m)) R.mats.push(m);
          // flat opal dome ceiling lamp, 30 cm
          const dome = new THREE.Mesh(new THREE.SphereGeometry(0.15, 24, 10, 0, Math.PI * 2, 0, Math.PI / 2), m);
          dome.scale.y = 0.5;
          dome.rotation.x = Math.PI;
          dome.position.set(r.x, y - 0.002, r.z);
          scene.add(dome);
        }
      }
    });
    // extra pendants (over the dining table)
    const hang = this.hang = (p) => { // one pendant: { p, R, hold, from, mats } (also a copy of one later, #3545)
      const R = room(p.level, p.room), mats = R.mats.length;
      // #1106: each pendant is built into a group of its own (the builders below add to `scene` — this one), made a
      // movable piece after the loop (pendants.js)
      const scene = new THREE.Group(); // (shadows the real scene inside this loop)
      const made = { p, R, hold: scene, from: R.lamps.length, mats };
      const y = ceilingAt(p.level, p.x, p.z);
      const shade = new THREE.MeshStandardMaterial({ color: 0xe9e9e6, roughness: 0.6, side: THREE.DoubleSide });
      R.mats.push(shade);
      if (p.style === 'copper3') { this.copperPendants(scene, R, p, y, shade); return made; }
      if (p.style === 'silvia') { this.silviaPendant(scene, R, p, y); return made; }
      if (p.style === 'drum') { R.mats.pop(); this.drumShade(scene, R, p, y); return made; }
      if (p.style === 'spots') { R.mats.pop(); this.spotBar(scene, R, p, y); return made; } // (its lenses glow, no shade)
      const cord = new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.004, p.drop, 6), new THREE.MeshStandardMaterial({ color: p.cord ?? 0x222222 }));
      cord.position.set(p.x, y - p.drop / 2, p.z);
      if (p.style === 'string') {
        // black string shade on a short ceiling cup (#174): a truncated cone of vertical strings you see through,
        // a clear filament globe inside; the strings glow faintly warm when it is lit
        const black = new THREE.MeshStandardMaterial({ color: 0x151515, roughness: 0.5 });
        const plate = new THREE.Mesh(new THREE.CylinderGeometry(p.plate / 2, p.plate / 2, 0.008, 24), new THREE.MeshStandardMaterial({ color: 0xf2f2f0, roughness: 0.6 }));
        plate.position.set(p.x, y - 0.004, p.z);
        const cup = new THREE.Mesh(new THREE.CylinderGeometry(p.cupTop / 2, p.cupBottom / 2, p.cup, 20), black);
        cup.position.set(p.x, y - 0.008 - p.cup / 2, p.z);
        cup.userData.pendant = 'hang'; // (#1106: it hangs from the plate on a cord when lowered, it does not stretch)
        const wire = new THREE.Mesh(new THREE.CylinderGeometry(0.003, 0.003, 0.002, 6), black); // none until lowered
        wire.position.set(p.x, y - 0.008 - 0.001, p.z);
        wire.userData.pendant = 'cord'; wire.userData.pendantShort = true; wire.visible = false; // (no draw call at home)
        const top = y - 0.008 - p.cup, mid = top - p.h / 2;
        Object.assign(shade, { color: new THREE.Color(0xffffff), roughness: 0.9, map: stringTexture(p.strings), transparent: true, opacity: p.opacity, depthWrite: false });
        shade.userData.lit = { emissive: 0x4a2c14, intensity: 0.5 };
        const cone = new THREE.Mesh(new THREE.CylinderGeometry(p.top / 2, p.bottom / 2, p.h, 64, 1, true), shade);
        cone.position.set(p.x, mid, p.z);
        cone.castShadow = false;
        const rims = [[p.top / 2, top], [p.bottom / 2, top - p.h]].map(([r, ry]) => {
          const m = new THREE.Mesh(new THREE.TorusGeometry(r, 0.004, 4, 48), black); m.rotation.x = Math.PI / 2; m.position.set(p.x, ry, p.z); return m;
        });
        const bulbMat = new THREE.MeshStandardMaterial({ color: 0xd8d2c4, roughness: 0.15, metalness: 0.2 });
        bulbMat.userData.lit = { emissive: 0xffb45a, intensity: 2.2 };
        R.mats.push(bulbMat);
        const bulb = new THREE.Mesh(new THREE.SphereGeometry(p.bulb / 2, 16, 12), bulbMat);
        bulb.position.set(p.x, top - p.bulbDrop, p.z);
        const holder = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.014, p.bulbDrop - p.bulb / 2, 10), black);
        holder.position.set(p.x, top - (p.bulbDrop - p.bulb / 2) / 2, p.z);
        scene.add(plate, wire, cup, cone, ...rims, bulb, holder);
        R.lamps.push({ pos: new THREE.Vector3(p.x, top - p.bulbDrop, p.z), ...L.pendant, level: p.level }); // (the string lamp: a bare filament bulb in an open weave, no shade)
        return made;
      }
      if (p.style === 'paper') {
        // folded white paper shade (#134): a barrel of staggered rings → diamond pleats, lit from inside
        shade.flatShading = true;
        const geo = pleatedShade(p.w / 2, p.h);
        shade.map = shade.emissiveMap = geo.userData.folds;
        const lamp = new THREE.Mesh(geo, shade);
        lamp.position.set(p.x, y - p.drop - p.h, p.z);
        const hook = new THREE.Mesh(new THREE.TorusGeometry(0.012, 0.0025, 6, 12), cord.material);
        hook.position.set(p.x, y - 0.014, p.z);
        scene.add(cord, lamp, hook);
        R.lamps.push({ pos: new THREE.Vector3(p.x, y - p.drop - p.h / 2, p.z), ...L.pendant, shade: L.shades.paper, level: p.level });
        return made;
      }
      const cone = new THREE.Mesh(new THREE.ConeGeometry(0.22, 0.22, 32, 1, true), shade);
      cone.position.set(p.x, y - p.drop - 0.05, p.z);
      scene.add(cord, cone);
      R.lamps.push({ pos: new THREE.Vector3(p.x, y - p.drop - 0.2, p.z), ...L.pendant, shade: L.shades.cone, level: p.level });
      return made;
    };
    const holds = L.pendants.map(hang);
    // #1106: the pendants as pieces for Möblera om (main.js adds `pendants` to the movable furniture); their light
    // anchors are the ones their builder added to the room
    this.pendants = holds.map(({ p, R, hold, from }, i) => {
      const next = holds.slice(i + 1).find((h) => h.R === R)?.from ?? R.lamps.length;
      const pendant = new Pendant(p, R, hold, R.lamps.slice(from, next), world);
      pendant.onMove = (lamps) => this.wash?.relocate(new Set(lamps));
      scene.add(pendant.object);
      return pendant.piece;
    });
    for (const R of this.rooms.values()) for (const m of R.mats) setGlow(m, false);

    // switches: by the latch side of every interior swing door (room side), plus the manual ones
    const levelOf = (d) => (d.object.position.y > LEVELS[0].floor + 1.6 ? 1 : 0);
    for (const sp of switchSpots(world.doors, levelOf, world.roomMaps, world.levels.map((l) => l.wallSegments), [0, 0], L.manual)) {
      this.addSwitch(room(sp.level, sp.name), sp.x, LEVELS[sp.level].floor + L.switchHeight, sp.z, sp.normal, scene);
    }
    for (const m of L.manual) {
      this.addSwitch(room(m.level, m.room), m.x, LEVELS[m.level].floor + L.switchHeight, m.z, m.normal, scene);
    }
    this.floorLamps = world.lamps.map((spec) => new FloorLamp(spec));
    this.screens = (world.furnitureTargets ?? []).filter((t) => t.kind === 'tv' && t.mesh && t.spill).map((t) => new ScreenSpill(t));
    // every lamp's light in the materials' own shaders, wherever the visitor is (#276); the ceiling lamps too (#295); it
    // cross-fades with the lamp's pool light, so a lit lamp lights its room the same from near and far (#294)
    this.wash = buildLampWashes(scene, world, [
      ...this.floorLamps.flatMap((f) => f.room.lamps.map((lamp) => ({ owner: f, lamp, k: f.spec.wash ?? 1 }))), // every pool anchor (the bench light has several)
      ...[...this.rooms.values()].flatMap((R) => R.lamps.map((lamp) => ({ owner: R, lamp, k: 1 }))),
      ...this.screens.map((owner) => ({ owner, lamp: owner.lamp, k: 1 })), // #2199: every TV's coloured spill
    ], { spare: PIECE_COPIES.lamps });
    this.wash.lamps = this.wash.entries.map((e) => e.owner); // (tests)
    this.scene = scene;
    this.layers();
    quality?.register('lamp halos', { cost: 'one indoor halo draw', apply: (level) => { this.haloLevel = this.halos.level = level; this.halos.commit(); } });
    for (const R of this.rooms.values()) for (const m of R.mats) shadeEmission(m);
    for (const f of this.floorLamps) shadeEmission(f.spec.shade);
    this.patchIn = 0; // frames to the next look for new materials to give the lamps' light
    // the lit parts of every lamp are never culled as small far-away detail (#294, detail.js)
    for (const m of [...[...this.rooms.values()].flatMap((R) => R.mats), ...this.floorLamps.flatMap((f) => [f.spec.shade, ...(f.spec.glows ?? [])])]) if (m) m.userData.lamp = true;
    this.extra = []; // self-switching lamps: { pos, intensity, range, color, level, k }

    // the light pool
    this.pool = [...Array(L.pool)].map(() => {
      const l = new THREE.PointLight(0xffe2b8, 0, 6, 2);
      scene.add(l);
      return l;
    });
    this.slots = this.pool.map(() => ({ lamp: null, f: 0 })); // which lamp each pool light serves, how far faded in
    this.roomMaps = world.roomMaps;
    this.levels = world.levels;
    this.doors = world.doors.map((d) => ({ door: d, level: levelOf(d) }));
  }

  /** Livia's turquoise shade (#3534): Foundry's `lampshade` on its cord. The copper inside and the bulb glow when it is lit. */
  drumShade(scene, R, p, y) {
    const drop = y - LEVELS[p.level].floor - p.bottom - p.h;
    const { root, light } = lampshade({ diameter: p.d, height: p.h, drop, colour: p.colour, lining: p.lining, cord: p.cord, glow: 0, detail: this.lowMemory ? 'low' : 'high' }); // low: the cuts are a picture
    root.position.set(p.x, y, p.z);
    root.traverse((o) => {
      if (!o.isMesh) return;
      o.castShadow = false;
      const cloth = o.material.color.getHex(), through = o.material.name === 'Cloth' && o.material.emissiveMap;
      if (through) { // low detail: the picture of the light through the cuts also gets the lit cloth, still turquoise at night
        const { data } = through.image, warm = new THREE.Color(p.glow), c = new THREE.Color(), own = new THREE.Color(cloth).multiplyScalar(0.28);
        for (let i = 0; i < data.length; i += 4) {
          const k = c.setRGB(data[i] / 255, 0, 0, THREE.SRGBColorSpace).r * 0.9;
          const rgb = c.copy(warm).multiplyScalar(k).add(own).convertLinearToSRGB().toArray();
          for (let j = 0; j < 3; j++) data[i + j] = Math.round(Math.min(1, rgb[j]) * 255);
        }
        through.needsUpdate = true;
      }
      const lit = { Cloth: through ? { emissive: 0xffffff, intensity: 1 } : { emissive: cloth, intensity: 0.28 }, // (a little comes through the cloth)
        Lining: { emissive: p.glow, intensity: 1 }, Bulb: { emissive: 0xffd2a0, intensity: 3 } }[o.material.name];
      if (!lit) return;
      o.material.userData.ownFalloff = !!o.material.emissiveMap; // Foundry's map holds how the light fades towards the rims
      if (o.material.name === 'Bulb') o.geometry.attributes.uv.array.fill(0.5);
      o.material.emissive.setHex(0);
      o.material.userData.lit = lit;
      R.mats.push(o.material);
    });
    scene.add(root);
    R.lamps.push({ pos: new THREE.Vector3(p.x, y + light.position[1], p.z), ...L.pendant, color: p.light, shade: L.shades.drum, level: p.level });
  }

  /**
   * The spotlight bar on the ceiling (#3533): Foundry's `spotlights`, each spot turned to its point in `p.aim`, one mesh per
   * material. Every spot is a lamp of its own with the beam's direction as its `axis`, so the walls get their light.
   */
  spotBar(scene, R, p, y) {
    const { root, aim, beams } = spotlights({ length: p.length, spots: p.aim.length, metal: p.metal, pose: 'down', detail: 'low' });
    root.position.set(p.x, y, p.z);
    root.rotation.y = THREE.MathUtils.degToRad(p.yaw);
    root.updateMatrixWorld(true);
    const at = new THREE.Vector3(), deg = THREE.MathUtils.radToDeg;
    p.aim.forEach(([dx, h, dz], i) => {
      const spot = root.getObjectByName(`Spot${i + 1}`);
      root.worldToLocal(at.set(p.x + dx, LEVELS[p.level].floor + h, p.z + dz)).sub(spot.position);
      aim(i, { turn: deg(Math.atan2(at.x, at.z)), tilt: deg(Math.atan2(Math.hypot(at.x, at.z), -at.y)) });
    });
    root.updateMatrixWorld(true);
    const parts = new Map();
    root.traverse((o) => {
      if (!o.isMesh) return;
      const g = (o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone()).applyMatrix4(o.matrixWorld);
      // the lens glows evenly (shadeEmission's map follows v); the other parts have no map
      if (o.material.name === 'Lens') g.attributes.uv.array.fill(0.5); else g.deleteAttribute('uv');
      parts.set(o.material, [...(parts.get(o.material) ?? []), g]);
    });
    for (const [material, list] of parts) {
      const mesh = new THREE.Mesh(mergeGeometries(list), material);
      mesh.castShadow = false;
      scene.add(mesh);
      if (material.name !== 'Lens') continue;
      material.emissive.setHex(0);
      material.userData.lit = { emissive: L.spot.color, intensity: 2.6 };
      R.mats.push(material);
    }
    for (const { position, direction } of beams()) {
      R.lamps.push({ pos: root.localToWorld(new THREE.Vector3(...position)), axis: new THREE.Vector3(...direction).transformDirection(root.matrixWorld),
        ...L.spot, shade: L.shades.spot, halo: false, beam: true, level: p.level });
    }
    const { down, ...bounce } = L.bounce;
    R.lamps.push({ pos: new THREE.Vector3(p.x, y - down, p.z), ...bounce, halo: false, bounce: down, level: p.level });
  }

  /**
   * The three copper pendants over the dining table (#307): a dome canopy with two arms along z, glossy copper drop
   * shades on black cords at different heights, a frosted diffuser disc in each mouth (it glows with the room, `shade`)
   * and the shades' insides warm. Merged per material: copper, cords, insides, discs = 4 draw calls. One pool anchor
   * between the shades (no light of its own). The copper reflects a little painted room (`roomEnv`), its strength
   * following the daylight / the room's switch (updateAuto), so it is neither flat brown nor glowing in the dark.
   */
  copperPendants(scene, R, p, y, disc) {
    const floor = LEVELS[p.level].floor, H = p.shadeH, S = p.shadeR;
    const copperGeos = [], cordGeos = [], innerGeos = [], discGeos = [];
    const cyl = (r, x0, y0, z0, x1, y1, z1, seg = 8) => { // a rod from one point to another
      const a = new THREE.Vector3(x0, y0, z0), b = new THREE.Vector3(x1, y1, z1), len = a.distanceTo(b);
      const g = new THREE.CylinderGeometry(r, r, len, seg);
      g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize()));
      g.translate((a.x + b.x) / 2, (a.y + b.y) / 2, (a.z + b.z) / 2);
      return g;
    };
    // the canopy: a shallow dome under the ceiling, a little stem in its middle
    const dome = new THREE.SphereGeometry(p.canopy / 2, 28, 8, 0, Math.PI * 2, 0, Math.PI / 2);
    dome.scale(1, 0.45, 1); dome.rotateX(Math.PI); dome.translate(p.x, y - 0.002, p.z);
    const domeH = p.canopy / 2 * 0.45;
    copperGeos.push(dome, cyl(0.009, p.x, y - domeH, p.z, p.x, y - domeH - 0.03, p.z, 12));
    // the shade's outline (radius, height from its mouth) — an onion drop, widest low down, into a thin neck
    const prof = [[0.82, 0], [0.95, 0.06], [1, 0.17], [0.97, 0.3], [0.86, 0.45], [0.64, 0.62], [0.4, 0.78], [0.22, 0.9], [0.14, 1]]
      .map(([r, h]) => new THREE.Vector2(r * S, h * H))
      .concat([new THREE.Vector2(0.011, H + 0.006), new THREE.Vector2(0.011, H + p.neck), new THREE.Vector2(0.001, H + p.neck)]);
    const drops = [-1, 0, 1];
    drops.forEach((side, i) => {
      const sz = p.z + side * p.arm, bottom = floor + p.bottoms[i], top = bottom + H + p.neck;
      let hang; // where the cord leaves the fixture
      if (side) {
        const ay = y - 0.014;
        copperGeos.push(cyl(0.0045, p.x, ay, p.z + side * p.canopy * 0.4, p.x, ay, sz)); // the arm along the ceiling
        const bead = new THREE.SphereGeometry(0.0065, 10, 6); bead.translate(p.x, ay, sz);
        copperGeos.push(bead, cyl(0.0045, p.x, ay, sz, p.x, ay - p.bend, sz)); // bent down at the tip
        hang = ay - p.bend;
      } else hang = y - domeH - 0.03;
      cordGeos.push(cyl(0.0032, p.x, hang, sz, p.x, top, sz, 6));
      const shell = new THREE.LatheGeometry(prof, 36);
      shell.translate(p.x, bottom, sz);
      copperGeos.push(shell);
      innerGeos.push(shell.clone());
      const d = new THREE.CircleGeometry(S * 0.86, 28);
      d.rotateX(Math.PI / 2); // facing down
      d.translate(p.x, bottom + 0.014, sz);
      discGeos.push(d);
    });
    const copper = new THREE.MeshStandardMaterial({ color: p.copper, metalness: 0.9, roughness: 0.22, envMap: roomEnv() });
    const inner = new THREE.MeshStandardMaterial({ color: 0xf0e6da, roughness: 0.5, side: THREE.BackSide });
    inner.userData.lit = { emissive: 0xffc68a, intensity: 0.9 };
    R.mats.push(inner);
    const cords = new THREE.MeshStandardMaterial({ color: 0x1a1a1a, roughness: 0.8 });
    for (const [geos, m] of [[copperGeos, copper], [cordGeos, cords], [innerGeos, inner], [discGeos, disc]]) {
      const mesh = new THREE.Mesh(mergeGeometries(geos), m);
      mesh.name = 'kopparlamporna';
      scene.add(mesh);
    }
    (this.copper ??= []).push({ material: copper, room: R });
    R.lamps.push({ pos: new THREE.Vector3(p.x, floor + (p.bottoms[0] + p.bottoms[1]) / 2 - 0.06, p.z), ...L.pendant, shade: L.shades.copper, level: p.level });
  }

  /**
   * Umage Silvia (#1105, docs/taklampa-silvia-umage-koppar.jpg): `p.rows` rings of pointed, cupped petals round a hidden
   * core, few long ones pointing down at the bottom, more and more horizontal ones towards the top, every ring turned
   * half a petal, so the outline is a pine cone widest just under its top (Ø p.d, p.h tall). One merged petal geometry
   * drawn twice: glossy copper on the outside (FrontSide) and white on the inside (BackSide, it glows when lit), plus the
   * bulb and the white cord / ceiling cup / top hub = 4 draw calls, 77 petals × 40 = ~3.1k triangles per side. One pool anchor
   * inside the shade (no light of its own); the copper's painted-room reflection follows updateAuto like #307's.
   */
  silviaPendant(scene, R, p, y) {
    const floor = LEVELS[p.level].floor, H = p.h, Rmax = p.d / 2;
    const bottom = floor + p.bottom, top = bottom + H;
    const petals = [];
    const K = p.rows, US = 4, VS = 5; // petal grid: across × along
    for (let k = 0; k < K; k++) {
      const t = k / (K - 1); // 0 the bottom ring … 1 the top one
      const alpha = THREE.MathUtils.degToRad(20 + 62 * t); // from straight down
      const yb = top - H * (0.673 - 0.612 * t); // where its base sits (from the shade's top)
      const rb = Rmax * (0.094 + 0.437 * Math.sqrt(t));
      const len = Rmax * (0.53 - 0.06 * t);
      const n = Math.round(6 + 10 * t);
      const ca = Math.cos(alpha), sa = Math.sin(alpha);
      const rMid = rb + len * sa * 0.5;
      const w = (Math.PI * 2 * Math.max(rMid, 0.03)) / n * 0.78; // half-width: neighbours overlap
      for (let i = 0; i < n; i++) {
        const phi = (i + (k % 2) * 0.5) / n * Math.PI * 2 + k * 0.17;
        const rx = Math.cos(phi), rz = Math.sin(phi); // radial
        const tx = -rz, tz = rx;                     // tangent
        const out = 0.0015 * (i % 2);                // alternate petals a hair apart (no z-fighting where they overlap)
        const pos = [];
        for (let b = 0; b <= VS; b++) {
          const v = b / VS;
          const wv = v < 0.5 ? 1 - 0.25 * (1 - v / 0.5) ** 2 : Math.max(0, 1 - ((v - 0.5) / 0.5) ** 2.2); // shield: full, then a point
          for (let a = 0; a <= US; a++) {
            const u = (a / US) * 2 - 1, half = w * wv;
            const bulge = 0.35 * half * (1 - u * u) + out + 0.012 * v * v; // cupped across, the tip curling out a little
            const d = len * v, nrm = bulge; // along the petal, out of its plane
            pos.push(
              p.x + rx * (rb + d * sa + nrm * ca) + tx * u * half,
              yb - d * ca + nrm * sa,
              p.z + rz * (rb + d * sa + nrm * ca) + tz * u * half);
          }
        }
        const idx = [];
        for (let b = 0; b < VS; b++) for (let a = 0; a < US; a++) {
          const q = b * (US + 1) + a;
          idx.push(q, q + 1, q + US + 1, q + 1, q + US + 2, q + US + 1);
        }
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
        g.setIndex(idx);
        g.computeVertexNormals();
        petals.push(g);
      }
    }
    const geo = mergeGeometries(petals); // wound with the outside (tangent × down the petal) as the front
    const copper = new THREE.MeshStandardMaterial({ color: p.copper, metalness: 0.85, roughness: 0.25, envMap: roomEnv() });
    const inner = new THREE.MeshStandardMaterial({ color: p.inner, roughness: 0.6, side: THREE.BackSide });
    inner.userData.lit = { emissive: 0xffc68a, intensity: 0.5 };
    const bulbMat = new THREE.MeshStandardMaterial({ color: 0xf4efe6, roughness: 0.4 });
    bulbMat.userData.lit = { emissive: 0xffd2a0, intensity: 2.0 };
    R.mats.push(inner, bulbMat);
    const white = new THREE.MeshStandardMaterial({ color: p.cord, roughness: 0.6 });
    const cup = new THREE.CylinderGeometry(p.cup / 2 * 0.8, p.cup / 2, 0.03, 20); cup.translate(p.x, y - 0.015, p.z);
    const cord = new THREE.CylinderGeometry(0.0035, 0.0035, y - 0.03 - top, 6); cord.translate(p.x, (y - 0.03 + top) / 2, p.z);
    const hub = new THREE.CylinderGeometry(0.03, 0.05, 0.03, 16); hub.translate(p.x, top - 0.012, p.z); // the clear top star, as white plastic
    const bulb = new THREE.SphereGeometry(0.045, 16, 10); bulb.translate(p.x, top - H * 0.45, p.z);
    const meshes = [new THREE.Mesh(geo, copper), new THREE.Mesh(geo, inner), new THREE.Mesh(bulb, bulbMat), new THREE.Mesh(mergeGeometries([cup, cord, hub]), white)];
    for (const m of meshes) { m.name = 'silvialampan'; scene.add(m); }
    (this.copper ??= []).push({ material: copper, room: R });
    R.lamps.push({ pos: new THREE.Vector3(p.x, top - H * 0.45, p.z), ...L.pendant, shade: L.shades.silvia, level: p.level });
  }

  addSwitch(R, x, y, z, normal, scene) {
    const s = new Switch(R, x, y, z, normal);
    scene.add(s.object);
    this.switches.push(s);
  }

  get targets() { return [...this.switches, ...this.floorLamps]; }

  /** The mains (#604): 0 … 1, see `supply`. Every lamp's glow, pool light and wash follow it; on / off are kept. */
  setSupply(s) {
    if (s === supply) return;
    const was = powered();
    supply = s;
    if (powered() !== was) for (const R of this.rooms.values()) for (const m of R.mats) setGlow(m, R.on && powered());
    for (const f of this.floorLamps) f.show();
  }
  get supply() { return supply; }

  /** All rooms (and small lamps) on or off. */
  setAll(on) {
    for (const R of this.rooms.values()) if (R.on !== on) R.toggle();
    for (const s of this.switches) s.update();
    for (const f of this.floorLamps) f.set(on);
  }

  /** What is on now (#1176, a light mode's before / after): { rooms: Map(Room → on), lamps: Map(FloorLamp → on), dark }. */
  snapshot() {
    return { rooms: new Map([...this.rooms.values()].map((R) => [R, R.on])), lamps: new Map(this.floorLamps.map((f) => [f, f.room.on])), dark: this.dark };
  }

  /** A light mode (#1176): every room's ceiling lamp to `room(R)`, every small lamp to `lamp(f)` (they fade, as at dusk).
   * While `held` the dusk leaves the small lamps alone. Returns the snapshot of what it set. */
  preset(room, lamp) {
    for (const R of this.rooms.values()) if (R.on !== !!room(R)) R.toggle();
    for (const s of this.switches) s.update();
    for (const f of this.floorLamps) f.room.on = !!lamp(f);
    return this.snapshot();
  }

  /** Back from a light mode (#1176): what still is as the mode set it (`applied`) goes back to `before`; what the visitor
   * switched meanwhile stays as they left it. A small lamp that follows the dusk takes the dusk's state if dusk or dawn
   * came in between. Colours are never touched. */
  restore(before, applied) {
    for (const [R, on] of before.rooms) if (R.on === applied.rooms.get(R) && R.on !== on) R.toggle();
    for (const s of this.switches) s.update();
    for (const [f, on] of before.lamps) {
      if (f.room.on !== applied.lamps.get(f)) continue;
      f.room.on = f.auto && !this.forced && this.dark !== undefined && this.dark !== before.dark ? this.dark : on;
    }
  }

  /** The small lamps' colours now (#1177, before a disco): Map(FloorLamp → { rev, anchors, emissive }). */
  colorSnapshot() {
    return new Map(this.floorLamps.map((f) => [f, { rev: f.colorRev ?? 0, anchors: f.room.lamps.map((l) => l.color), emissive: f.spec.shade.emissive?.getHex() }]));
  }

  /** Back to the colours of `snap` (#1177), except on a lamp whose colour the visitor chose meanwhile (Hue Go). */
  restoreColors(snap) {
    for (const [f, c] of snap) {
      if ((f.colorRev ?? 0) !== c.rev) continue;
      f.room.lamps.forEach((l, i) => { l.color = c.anchors[i]; });
      if (c.emissive !== undefined) f.spec.shade.emissive.setHex(c.emissive);
      f.recolored = true;
    }
  }

  /** Is this small lamp on a window board (#1176): a pool anchor within `reach` m of a façade's inner face? */
  onWindowBoard(f, reach) {
    return f.room.lamps.some((l) => L.wash.facade.some((z) => Math.abs(l.pos.z - z) < reach));
  }

  /** The small lamps follow the dusk (#234): on below LIGHTING.auto.on daylight, off above .off. Only a change of
   * that state switches them, so a lamp toggled by hand stays as it is until the next dusk / dawn. The first call
   * sets them at once; later changes fade. `forced` (&lights) keeps everything on. */
  updateAuto(daylight, dt) {
    this.halos.daylight = daylight;
    const A = L.auto, first = this.dark === undefined;
    const dark = first ? daylight < (A.on + A.off) / 2 : this.dark ? daylight < A.off : daylight < A.on;
    if (dark !== this.dark) {
      this.dark = dark;
      if (!this.forced && !this.held) for (const f of this.floorLamps) if (f.auto) { if (first) f.set(dark); else f.room.on = dark; } // (#1176: a light mode holds them)
    }
    for (const f of this.floorLamps) f.update(dt);
    // the copper pendants' reflections (#307): the painted room shows by day and when their room is lit
    for (const c of this.copper ?? []) c.material.envMapIntensity = 0.1 + 0.8 * Math.min(1, Math.max(0, daylight)) + (c.room.on && powered() ? 0.45 : 0);
  }

  /** Is anything lit in room `name` on `level`: its ceiling lamp or a small lamp standing in it (the blinds' glow, #273)? */
  roomLit(level, name) {
    if (!powered()) return false; // a power cut (#604)
    if (this.rooms.get(`${level}:${name}`)?.on) return true;
    return this.floorLamps.some((f) => f.room.on && shown(f) && f.room.lamps[0]?.level === level && this.lampRoom(f.room.lamps[0]) === name);
  }

  /** What is drawn for every lamp besides its light: the pools on floor and ceiling and the halos. Again when there are more or fewer lamps (#3545). */
  layers() {
    const before = this.halos;
    for (const old of [this.shadePools?.mesh, before?.mesh]) if (old) { this.scene.remove(old); old.geometry.dispose(); }
    this.shadePools = new ShadePools(this.wash.entries, (level) => LEVELS[level].floor, ceilingAt); // (#2191: the shaded lamps' floor / ceiling pools)
    this.halos = new IndoorHalos(this.wash.entries, { lowMemory: this.lowMemory });
    if (before) Object.assign(this.halos, { level: this.haloLevel ?? before.level, daylight: before.daylight, enabled: before.enabled });
    for (const { mesh } of [this.shadePools, this.halos]) if (mesh) this.scene.add(mesh);
  }
  /** #3545: a copy of a small lamp, a ceiling lamp or a TV shines like its original. */
  addLamps(entries, mats) {
    for (const m of mats) { shadeEmission(m); m.userData.lamp = true; }
    if (this.wash.add(entries)) this.layers();
  }
  addFloorLamp(spec) {
    const f = new FloorLamp(spec);
    this.floorLamps.push(f);
    this.addLamps(f.room.lamps.map((lamp) => ({ owner: f, lamp, k: spec.wash ?? 1 })), [spec.shade, ...(spec.glows ?? [])].filter(Boolean));
    return f;
  }
  addScreen(target) { const s = new ScreenSpill(target); this.screens.push(s); this.addLamps([{ owner: s, lamp: s.lamp, k: 1 }], []); }
  /** spec: as in LIGHTING.pendants, in the room it hangs in. Returns the piece for Möblera om. */
  addPendant(spec, world) {
    const { p, R, hold, from, mats } = this.hang(spec), lamps = R.lamps.slice(from), pendant = new Pendant(p, R, hold, lamps, world), own = R.mats.slice(mats);
    pendant.onMove = (moved) => this.wash.relocate(new Set(moved));
    pendant.mats = own;
    for (const m of own) setGlow(m, R.on);
    this.scene.add(pendant.object);
    this.addLamps(lamps.map((lamp) => ({ owner: R, lamp, k: 1 })), own);
    return pendant.piece;
  }
  /** The lamps in `object` are gone for good. */
  dropLamps(object) {
    const within = (o) => { for (; o; o = o.parent) if (o === object) return true; return false; }, gone = new Set(), { pendant } = object.userData;
    for (const list of [this.floorLamps, this.screens]) for (let i = list.length - 1; i >= 0; i--) {
      const x = list[i]; if (!within(x.spec?.object ?? x.tv.pickable)) continue;
      for (const l of x.room?.lamps ?? [x.lamp]) gone.add(l);
      list.splice(i, 1);
    }
    if (pendant) {
      for (const l of pendant.lamps) gone.add(l);
      pendant.room.lamps = pendant.room.lamps.filter((l) => !gone.has(l)); pendant.room.mats = pendant.room.mats.filter((m) => !pendant.mats?.includes(m));
      this.scene.remove(object);
    }
    if (!gone.size) return;
    for (const s of this.slots) if (gone.has(s.lamp)) { s.lamp = null; s.f = 0; }
    this.wash.drop(gone); this.layers();
  }
  /** The room a lamp is in (cached; lamps on a window board are just outside the room map: the room in front). */
  lampRoom(lamp) {
    if (lamp.roomName === undefined) {
      const map = this.roomMaps[lamp.level];
      lamp.roomName = [[0, 0], [0, 0.35], [0, -0.35], [0.35, 0], [-0.35, 0], [0, 0.7], [0, -0.7]]
        .map(([dx, dz]) => map?.at(lamp.pos.x + dx, lamp.pos.z + dz)).find(Boolean) ?? null;
    }
    return lamp.roomName;
  }

  /**
   * Hand the pool lights to the lit lamps on `level` that matter most to the visitor at `pos` (call every frame):
   * the nearest, but lamps in the visitor's own room and in line of sight first (#234), those in front of `dir` (the
   * horizontal look direction) before those behind (#276), and a lamp keeps its pool
   * light until another is clearly nearer. A pool light that moves fades out and the next lamp fades in
   * (LIGHTING.poolFade) instead of jumping — a lit room no longer seems to go dark when you walk out of it.
   */
  update(level, pos, dt = 1 / 60, dir = null) {
    const on = new Set(), cands = [];
    // small lamps hidden with the furniture (F) give no light
    // a shaded lamp (#2191) is lit by the wash alone: a point light would throw its light evenly round, with a seam where it took over
    for (const R of this.rooms.values()) if (R.on) for (const lamp of R.lamps) { if (lamp.away) continue; on.add(lamp); if (lamp.level === level && !lamp.shade) cands.push([lamp, 1, R.name]); }
    for (const f of this.floorLamps) {
      if (f.k <= 0.001 || !shown(f)) continue;
      for (const lamp of f.room.lamps) { on.add(lamp); if (lamp.level === level && !lamp.shade) cands.push([lamp, f.k, this.lampRoom(lamp)]); }
    }
    // extra lamps that switch themselves (the patio string lights, #81): k = how far on they are
    for (const lamp of this.extra) if (lamp.k > 0.01) { on.add(lamp); if (lamp.level === level) cands.push([lamp, lamp.k, null]); }
    const P = L.poolPick, here = this.roomMaps[level]?.at(pos.x, pos.z) ?? null;
    const segs = [...(this.levels[level]?.wallSegments ?? []), ...this.doors.filter((d) => d.level === level).map((d) => d.door.segment())]; // walls + door leaves
    const held = new Set(this.slots.map((s) => s.lamp));
    const score = new Map();
    for (const [lamp, , room] of cands) {
      let d = Math.hypot(lamp.pos.x - pos.x, lamp.pos.z - pos.z, (lamp.pos.y - pos.y) * 0.5);
      const own = here && room === here, hidden = blocked(segs, pos.x, pos.z, lamp.pos.x, lamp.pos.z);
      if (hidden && !own) continue; // a lamp in another room behind a wall: its light would only shine through the wall
      if (!own) d *= P.otherRoom;
      if (hidden) d *= P.hidden;
      // one in front of the visitor (seen, e.g. through a doorway) before one behind them (#276)
      if (dir && d > P.near && (lamp.pos.x - pos.x) * dir.x + (lamp.pos.z - pos.z) * dir.z < 0) d *= P.behind;
      if (held.has(lamp)) d /= P.stick;
      score.set(lamp, d);
    }
    this.scores = score; // (tests and debugging)
    const k = new Map(cands.map(([lamp, kk]) => [lamp, kk]));
    const ranked = cands.filter((c) => score.has(c[0])).sort((a, b) => score.get(a[0]) - score.get(b[0]));
    const want = new Set(ranked.slice(0, this.slots.length).map((c) => c[0]));
    const step = this.primed ? dt / L.poolFade : 1; // (the first frame: at once)
    this.primed = true;
    for (const s of this.slots) {
      if (!s.lamp) continue;
      if (!on.has(s.lamp)) { s.lamp = null; s.f = 0; continue; } // switched off: its glow went at once, so does its light
      s.f = want.has(s.lamp) ? Math.min(1, s.f + step) : s.f - step;
      if (s.f <= 0) { s.lamp = null; s.f = 0; }
    }
    const placed = new Set(this.slots.map((s) => s.lamp));
    for (const lamp of want) {
      if (placed.has(lamp)) continue;
      const s = this.slots.find((x) => !x.lamp);
      if (!s) break;
      Object.assign(s, { lamp, f: Math.min(1, step) });
    }
    this.slots.forEach((s, i) => {
      const l = this.pool[i], lamp = s.lamp;
      l.intensity = lamp ? lamp.intensity * (k.get(lamp) ?? 0) * s.f * (lamp.fire ? 1 : supply) : 0; // (#604: a power cut; not the grill's fire)
      if (!lamp) return;
      l.position.copy(lamp.pos);
      l.color.setHex(lamp.color);
      l.distance = lamp.range;
    });
    // the washes: how far on each lamp is (k) and how much of it its pool light shows now (the wash shows the rest)
    const moved = new Set();
    for (const sc of this.screens) { if (sc.on && sc.place()) moved.add(sc.lamp); sc.refresh(); }
    if (moved.size) this.wash.relocate(moved);
    this.wash.entries.forEach(({ owner, lamp }, i) => {
      if (owner.recolored) this.wash.recolor(i);
      let f = 0;
      for (const s of this.slots) if (s.lamp === lamp) f += s.f;
      const on = (owner instanceof FloorLamp ? (shown(owner) ? owner.k : 0) : owner.on && !lamp.away ? 1 : 0) * supply; // (away: in Förrådet)
      this.wash.set(i, on, Math.min(1, f));
      this.shadePools.set(lamp, on);
      this.halos.set(i, on);
    });
    for (const f of this.floorLamps) f.recolored = false;
    for (const sc of this.screens) sc.recolored = false;
    this.wash.commit();
    this.shadePools.commit();
    this.halos.commit();
    if (--this.patchIn <= 0) { this.patchIn = 120; this.wash.patch(this.scene); } // (things built later: cups, cat coats …)
  }
}
