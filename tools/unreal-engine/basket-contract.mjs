// #2685: Tilly's basketball hoop on the car park for the Unreal port (python/build_basketball.py, basket_flight.py), from the
// real web code: src/basket.js (Hoop: its parts, collide(); Basketball: onUse's shot, idle's flight, bounce, score and the
// out-of-bounds return) and src/config.js BASKET. Everything Unreal is in cm (webToUnreal). The hoop's own frame keeps the
// web's local axes (x across the board, y up, z out into the court) as Unreal unit vectors, so the collision runs on the
// web's local pieces. The fixtures run the web's Basketball on a flat ground at y = 0 (the car park at the hoop: Hoop.ground).
//   node tools/unreal-engine/basket-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import * as THREE from 'three';
import { webToUnreal } from './coordinates.mjs';

// src/basket.js builds a canvas texture and src/stats.js listens to the page: a minimal page for Node
const ctx = new Proxy({}, { get: (t, k) => (k in t ? t[k] : () => ({ addColorStop() {} })), set: (t, k, v) => { t[k] = v; return true; } });
globalThis.window ??= globalThis;
globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
globalThis.addEventListener ??= () => {};
globalThis.removeEventListener ??= () => {};
globalThis.document ??= { createElement: () => ({ getContext: () => ctx, width: 0, height: 0, style: {} }), addEventListener() {},
  body: { appendChild() {} }, getElementById: () => null, querySelector: () => null };
const { BASKET: B, SITE } = await import('../../src/config.js');
const { Basketball, Hoop } = await import('../../src/basket.js');

const hash = (input) => createHash('sha256').update(input).digest('hex');
export const SOURCES = ['src/config.js', 'src/basket.js', 'src/audio.js', 'tools/unreal-engine/coordinates.mjs', 'tools/unreal-engine/basket-contract.mjs'];
// #3007: the body of an sfx method of src/audio.js (as export-nerf.mjs sfxBody): basket_audio.py is transcribed from it
const sfxBody = (name) => {
  const m = new RegExp(`\\n {2,4}${name}\\([^)]*\\) \\{\\n([\\s\\S]*?)\\n {2,4}\\},\\n`).exec(fs.readFileSync(new URL('../../src/audio.js', import.meta.url), 'utf8').replaceAll('\r\n', '\n'));
  if (!m) throw new Error(`audio.js sfx.${name} not found`);
  return hash(m[1]);
};
const r4 = (v) => Math.round(v * 1e4) / 1e4;
const ue = (v) => webToUnreal([v.x, v.y, v.z]).map(r4);                // a web point (m) -> Unreal cm
const dir = (v) => [v.x, v.z, v.y].map((n) => Math.round(n * 1e6) / 1e6); // a web direction -> Unreal axes
const cm = (v) => r4(v * 100);

const hoop = new Hoop();
hoop.object.updateMatrixWorld(true);
const frame = new THREE.Matrix3().setFromMatrix4(hoop.object.matrixWorld);
const axis = (i) => dir(new THREE.Vector3().setFromMatrix3Column(frame, i).normalize());

/** The hoop's visible parts as Unreal boxes and cylinders (centre, X and Z axes, size cm), from the web meshes. */
function parts() {
  const out = [], colour = (m) => m.color.getHex();
  hoop.object.traverse((o) => {
    if (!o.isMesh || o === hoop.net || o.parent !== hoop.object || !o.material.visible || o === hoop.courtMesh) return;
    const g = o.geometry, p = g.parameters, m = o.matrixWorld;
    const c = new THREE.Vector3().setFromMatrixPosition(m), basis = new THREE.Matrix3().setFromMatrix4(m);
    const col = (i) => new THREE.Vector3().setFromMatrix3Column(basis, i).normalize();
    if (g.type === 'BoxGeometry') out.push({ shape: 'box', centre: ue(c), x: dir(col(0)), z: dir(col(1)), size: [cm(p.width), cm(p.depth), cm(p.height)], colour: colour(o.material) });
    else if (g.type === 'CylinderGeometry') out.push({ shape: 'cylinder', centre: ue(c), x: dir(col(0)), z: dir(col(1)),
      size: [cm(p.radiusTop + p.radiusBottom), cm(p.radiusTop + p.radiusBottom), cm(p.height)], colour: colour(o.material) });
    else if (g.type === 'TorusGeometry') { // the rim: a ring of short tubes
      const n = 24;
      for (let k = 0; k < n; k++) {
        const a0 = (k / n) * Math.PI * 2, a1 = ((k + 1) / n) * Math.PI * 2;
        const q0 = new THREE.Vector3(Math.cos(a0) * p.radius, Math.sin(a0) * p.radius, 0).applyMatrix4(m);
        const q1 = new THREE.Vector3(Math.cos(a1) * p.radius, Math.sin(a1) * p.radius, 0).applyMatrix4(m);
        const along = q1.clone().sub(q0), mid = q0.clone().add(q1).multiplyScalar(0.5);
        const side = new THREE.Vector3(0, 1, 0).cross(along).normalize();
        out.push({ shape: 'cylinder', centre: ue(mid), x: dir(side), z: dir(along.clone().normalize()),
          size: [cm(p.tube * 2), cm(p.tube * 2), cm(along.length() * 1.04)], colour: colour(o.material) });
      }
    }
  });
  return out;
}

/** The net (a wire cylinder on the web): twelve strands and its lower ring, around its centre (the swish scales about it). */
function net() {
  const p = hoop.net.geometry.parameters, centre = new THREE.Vector3().setFromMatrixPosition(hoop.net.matrixWorld), strands = [];
  const ring = (a, y, r) => new THREE.Vector3(Math.cos(a) * r, y, Math.sin(a) * r).add(centre);
  for (let k = 0; k < 12; k++) {
    const a = (k / 12) * Math.PI * 2, top = ring(a, p.height / 2, p.radiusTop), low = ring(a + Math.PI / 12, -p.height / 2, p.radiusBottom);
    strands.push({ a: ue(top), b: ue(low) });
    const next = ring(a + Math.PI / 6 + Math.PI / 12, -p.height / 2, p.radiusBottom);
    strands.push({ a: ue(low), b: ue(next) });
  }
  return { centre: ue(centre), strandCm: 0.6, strands };
}

// --- fixtures: the web's own Basketball, its camera at the shooter's eye, a flat ground for marks.segment ---
const ground = new THREE.Mesh(new THREE.PlaneGeometry(400, 400).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial());
ground.updateMatrixWorld(true);
const raycaster = new THREE.Raycaster();
const marks = {
  meshes: () => [ground],
  segment(a, b, meshes) {
    const d = new THREE.Vector3().subVectors(b, a), far = d.length();
    if (far < 1e-4) return [];
    raycaster.set(a, d.normalize()); raycaster.far = far;
    return raycaster.intersectObjects(meshes, false).map((h) => ({ ...h, normal: h.face.normal.clone() }));
  },
};
const camera = new THREE.PerspectiveCamera();
const scene = new THREE.Scene();
const ball = new Basketball(scene, camera, { marks, hoop, world: {} });
ball.handBusy = () => true; // (no catch into the hand: the port leaves the ball where it lands; E takes it)
let scored = [];
ball.onBasket = (points, kind) => scored.push({ points, kind });

function look(eye, at) {
  camera.position.set(...eye);
  camera.up.set(0, 1, 0);
  camera.lookAt(new THREE.Vector3(...at));
  camera.updateMatrixWorld(true);
}

/** onUse from `eye` looking at `at` (Math.random at its middle: no jitter), then `frames` idle steps of 1/60 s. */
function shot(name, eye, at, frames, free = false) {
  look(eye, at);
  ball.held = true; ball.placed = false; scored = [];
  ball.isFreeThrow = free; // #3007: shootFreeThrow's shot (at the rim's centre, no jitter, one point)
  const random = Math.random;
  Math.random = () => 0.5;
  try { ball.onUse(); } finally { Math.random = random; }
  const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);
  const start = { from: ue(ball.model.position), v: dir(ball.v).map((n) => r4(n * 100)), aim: ue(ball.lastAim) };
  const path = [];
  let scoredAt = -1;
  for (let i = 0; i < frames; i++) {
    ball.idle(1 / 60);
    if (scored.length && scoredAt < 0) scoredAt = i;
    path.push({ c: ue(ball.model.position), v: dir(ball.v).map((n) => r4(n * 100)) });
  }
  return { name, eye: webToUnreal(eye).map(r4), forward: dir(fwd), ...start, frames, path, scoredAt, scored: [...scored],
    flying: ball.flying, free };
}

/** #3007: useAlt (a right click) from `eye` looking level at `at`, standing still: the bounce on the ground and the catch on its
 * way up (handBusy false here; take() is only noted). */
function dribble(name, eye, at, frames) {
  look(eye, at);
  ball.held = true; ball.placed = false; ball.cool = 0; ball.camV.set(0, 0, 0);
  let caught = -1, dribbles = 0, i = 0;
  const take = ball.take;
  ball.handBusy = () => false;
  ball.take = () => { caught = i; ball.flying = false; ball.held = true; };
  ball.onDribble = () => { dribbles += 1; };
  ball.useAlt();
  const start = { from: ue(ball.model.position), v: dir(ball.v).map((n) => r4(n * 100)), hand: ue(ball.hand()) };
  const path = [];
  for (; i < frames && caught < 0; i++) {
    ball.idle(1 / 60);
    path.push({ c: ue(ball.model.position), v: dir(ball.v).map((n) => r4(n * 100)) });
  }
  ball.take = take; ball.handBusy = () => true; ball.onDribble = null; ball.held = false;
  return { name, eye: webToUnreal(eye).map(r4), forward: dir(new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion)), ...start,
    path, caughtAt: caught, dribbles };
}

/** The out-of-bounds return (#1036): a ball lying beyond B.return.outBounds rolls back to the court's return spot. */
function returning(name, at, frames) {
  ball.held = false; ball.placed = true; ball.flying = false; ball.returning = false; ball.outOfBoundsTimer = 0;
  ball.model.position.set(...at); ball.v.set(0, 0, 0);
  scene.add(ball.model);
  const path = [];
  for (let i = 0; i < frames; i++) {
    ball.idle(1 / 60);
    path.push({ c: ue(ball.model.position), returning: ball.returning, flying: ball.flying });
  }
  return { name, start: webToUnreal(at).map(r4), frames, path };
}

/** Hoop.collide cases: a ball centre and velocity (Unreal cm, cm/s) against the rim, the board and the pole. */
function collisions() {
  const L = (x, y, z) => hoop.object.localToWorld(new THREE.Vector3(x, y, z));
  const cases = [
    ['rim front', L(0.02, B.hoop.rim + 0.1, B.hoop.rimZ + B.hoop.rimR), new THREE.Vector3(-1, -3, 0)],
    ['rim side', L(B.hoop.rimR + B.ball.r * 0.9, B.hoop.rim + 0.02, B.hoop.rimZ), L(B.hoop.rimR - 2, B.hoop.rim - 1, B.hoop.rimZ).sub(L(B.hoop.rimR, B.hoop.rim, B.hoop.rimZ))],
    ['board', L(0.1, B.hoop.rim + 0.3, 0.1), new THREE.Vector3(0.5, 0, -4)],
    ['pole', hoop.object.localToWorld(hoop.pole.a.clone().lerp(hoop.pole.b, 0.5).add(new THREE.Vector3(0, 0, hoop.pole.r + B.ball.r * 0.8))),
      hoop.object.localToWorld(new THREE.Vector3(0, 0, -3)).sub(hoop.object.localToWorld(new THREE.Vector3()))],
    ['clear', L(0, 1, 3), new THREE.Vector3(1, 1, 1)],
  ];
  return cases.map(([name, c, v]) => {
    const c0 = ue(c), v0 = dir(v).map((n) => r4(n * 100));
    const c1 = c.clone(), v1 = v.clone(), hit = hoop.collide(c1, v1, B.ball.r);
    return { name, c: c0, v: v0, hit: r4(hit * 100), c1: ue(c1), v1: dir(v1).map((n) => r4(n * 100)) };
  });
}

export function contract() {
  const H = B.hoop, C = B.court;
  const rimSpot = hoop.rimC.clone();
  const lo = (x) => cm(x);
  // #3007: the free throw line's E box (Hoop's ftTrigger: freeThrowLen across, 0.5 m high, 0.8 m deep, on the ground)
  const ftZ = C.baselineLocalZ + C.freeThrowDist;
  const ftCentre = hoop.object.localToWorld(new THREE.Vector3(0, 0.25, ftZ));
  // #3007: isWalkable's quarter blocks (SITE.blocks below 15 m), but Hus A, B and C: their stair cores and flats are walkable
  // (the web's core.contains and unitAt answer first); the other early answers are not ported (docs/development/unreal.md)
  const blocks = SITE.blocks.filter((b) => !/^Hus [ABC]$/.test(b.name))
    .map((b) => ({ name: b.name, min: webToUnreal([b.x0, -1000, b.z0]).map(r4), max: webToUnreal([b.x1, 15, b.z1]).map(r4) }));
  return {
    formatVersion: 1,
    sources: Object.fromEntries(SOURCES.map((path) => [path, hash(fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n'))])),
    constants: {
      ballR: cm(B.ball.r), gravity: cm(B.ball.gravity), entry: B.ball.entry, flat: B.ball.flat, maxSpeed: cm(B.ball.maxSpeed),
      jitter: B.ball.jitter, bounce: B.ball.bounce, slip: B.ball.slip, roll: B.ball.roll, catch: cm(B.ball.catch),
      held: [cm(B.ball.held.x * 0.5), cm(B.ball.held.y), cm(B.ball.held.z)], // (the web's hand(): camera-local x right, y up, -z ahead)
      assist: cm(H.assist), rimR: cm(H.rimR), rimTube: cm(H.rimTube), swish: 0.8, castFar: 2500, aimFar: 600,
      // the literal numbers of src/basket.js: the shot angle cap 1.4 rad, a minimum of 0.3 m flat distance, 4 cm substeps,
      // a soft touch under 0.5 m/s rolls instead of bouncing, the ground check 4 mm below the ball, a still ball under
      // 0.06 m/s, a basket within 2 cm inside the rim's radius, re-armed 0.4 m above the rim; the bounces of the rim (0.55),
      // the board (0.7), the base (0.5) and the pole (0.6)
      maxAngle: 1.4, minFlat: 30, substep: 4, soft: 50, groundGap: 0.4, still: 6, rimInside: 2, rearm: 40,
      rimBounce: 0.55, boardBounce: 0.7, baseBounce: 0.5, poleBounce: 0.6, lost: -2000,
      // #3007: useAlt's dribble (B.ball.dribble down, 0.25 m/s ahead plus the walk, the walk's speed clamped to 12 m/s, 0.3 s
      // between two), idle's catch (B.ball.catch from the hand after 0.15 s in the air; a dribble only on its way up, faster
      // than -0.5 m/s; a dribble no longer after 2.5 s), and the sounds' loudness: sfx.bounce at min(1, |vn| / 6 m/s), none
      // under 0.05; the hoop's knock over 1 m/s at 0.8 of that; 0.3 when it is taken, 0.2 at the end of the return
      dribble: cm(B.ball.dribble), dribbleAhead: 25, walkMax: 1200, dribbleCool: 0.3, catchAir: 0.15, catchRise: -50, dribbleEnd: 2.5,
      soundFull: 600, soundMin: 0.05, hoopKnock: 100, hoopLoud: 0.8, takeLoud: 0.3, returnLoud: 0.2,
    },
    hoop: {
      origin: ue(hoop.object.position), axisX: axis(0), axisY: axis(1), axisZ: axis(2), rimCentre: ue(hoop.rimC),
      // the collision pieces in the hoop's local frame (cm): the rim's centre, the board's and the base's boxes, the pole
      local: { rim: [0, cm(H.rim), cm(H.rimZ)], board: { min: hoop.localBoardBox.min.toArray().map(lo), max: hoop.localBoardBox.max.toArray().map(lo) },
        base: { min: hoop.localBaseBox.min.toArray().map(lo), max: hoop.localBaseBox.max.toArray().map(lo) },
        pole: { a: hoop.pole.a.toArray().map(lo), b: hoop.pole.b.toArray().map(lo), r: cm(hoop.pole.r) } },
      parts: parts(), net: net(),
      // Basketball.isThreePoint in the hoop's local frame (cm)
      three: { cornerX: cm(C.threeCornerX), radius: cm(C.threeRadius), rimZ: cm(H.rimZ) },
    },
    court: { returnSpot: webToUnreal([C.returnSpot.x, B.ball.r, C.returnSpot.z]).map(r4), outBounds: B.return.outBounds,
      unrealBounds: { min: webToUnreal([B.return.outBounds.x0, 0, B.return.outBounds.z0]).map(r4), max: webToUnreal([B.return.outBounds.x1, 0, B.return.outBounds.z1]).map(r4) },
      delay: B.return.delay, farDelay: 0.2, farMargin: 50, speed: cm(B.return.speed), lowest: -1500 },
    freeThrow: { centre: ue(ftCentre), x: axis(0), size: [cm(C.freeThrowLen), 80, 50], name: 'straffkastlinjen', verb: 'skjuta straffkast från' },
    blocks,
    sounds: { bounce: sfxBody('bounce'), swish: sfxBody('swish'), nerf: sfxBody('nerf') },
    texts: { two: 'Tvåpoängare · 2 poäng', three: 'Trepoängare · 3 poäng', free: 'Straffkast · 1 poäng', badgeSeconds: 2.6, use: 'Skjut' },
    fixtures: {
      shots: [
        shot('made two', [rimSpot.x - 2.6, 1.6, rimSpot.z + 0.4], [rimSpot.x, rimSpot.y, rimSpot.z], 150),
        shot('missed', [rimSpot.x - 3, 1.6, rimSpot.z - 0.2], [rimSpot.x - 0.4, 0, rimSpot.z + 1.8], 150),
        shot('made three', [rimSpot.x - 7.2, 1.6, rimSpot.z + 0.3], [rimSpot.x, rimSpot.y, rimSpot.z], 220),
        shot('free throw', [ftCentre.x, 1.6, ftCentre.z], [rimSpot.x, rimSpot.y - 1.2, rimSpot.z + 0.6], 150, true),
      ],
      dribbles: [dribble('standing', [rimSpot.x - 4, 1.6, rimSpot.z + 2], [rimSpot.x - 8, 1.6, rimSpot.z + 2], 120)],
      collisions: collisions(),
      returns: [returning('east of the court', [B.return.outBounds.x1 + 0.3, B.ball.r, -9.9], 420)],
    },
  };
}

if (import.meta.url === `file://${process.argv[1]}` || process.argv[1]?.endsWith('basket-contract.mjs')) {
  const output = new URL('./basket-contract.json', import.meta.url);
  const bytes = JSON.stringify(contract(), null, 1) + '\n';
  if (process.argv.includes('--check')) {
    if (fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n') !== bytes) { console.error('Basket contract is out of date: run node tools/unreal-engine/basket-contract.mjs'); process.exit(1); }
  } else fs.writeFileSync(output, bytes);
  const c = JSON.parse(bytes);
  console.log('basket-contract:', c.fixtures.shots.map((s) => `${s.name}: ${s.scored.map((x) => x.points).join(',') || 'no basket'} at ${s.scoredAt}`).join('; '),
    '| return ends', c.fixtures.returns[0].path.at(-1).c);
  process.exit(0);
}
