// The paddock's two ponies (#2658): the web's rigged pony with each pony's coat palette, and a sampled stretch of the
// real Paddock simulation (src/paddock.js) on the paddock's own waypoints, like the mallards (export-river-ducks.js).
import * as THREE from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { AVATAR_BREATH, HOLD, PADDOCK, PLAYER, PONY_MOTION, PONY_VOICE, SITE_WIND, WIND } from '../../src/config.js';
import { Paddock } from '../../src/paddock.js';
import { centre, insideFence } from '../../src/paddockgeo.js';
import { parkGround, treeFeet } from '../../src/surroundings.js';
import { roundCm, webRotationYToUnrealYaw, webToUnrealRounded } from './coordinates.mjs';
import { wateringRandom } from './export-watering.js';
import { WINTER_DECOR, rugId } from './export-paddock.js';

const PONY_RIG = new URL('../../models/pony-rigged.glb', import.meta.url);
export const PONY_ZONE_PREFIX = 'paddock-pony-';
// The clips the sampled states play (src/paddock.js write(): walk → walk, graze/feed → graze, else idle), and #2659's
// pet, which the visitor's pat plays. The rig has no watch clip: a watching pony plays idle, as the web's fallback (#2950).
const CLIPS = ['idle', 'walk', 'graze', 'pet'];
const SAMPLE_HZ = 5;
const STEPS_PER_SAMPLE = 4; // 20 Hz simulation, the web's frame step capped at 0.1 s
const FORWARD_SECONDS = 300;
const TURN_SECONDS = 3;
const zoneOf = (name) => PONY_ZONE_PREFIX + name.toLowerCase();

/** The palette atlas `createPonyTexture` paints (five 0.2-wide UV regions: coat, mane/points, eyes/hooves, star,
 *  muzzle) multiplied into the GLB's vertex colours, so Unreal's vertex-colour master shows the same coat. */
function palette({ coat, accent, star }) {
  const muzzle = new THREE.Color(coat).lerp(new THREE.Color(0x292421), 0.65);
  return [coat, accent, 0x151413, star ? 0xf3eee5 : coat, muzzle].map((value) => new THREE.Color(value));
}

async function ponyModel(bytes, animal, formatVersion) {
  const gltf = await new GLTFLoader().parseAsync(bytes, '');
  const zone = zoneOf(animal.name);
  const rig = [];
  gltf.scene.traverse((mesh) => { if (mesh.isSkinnedMesh) rig.push(mesh); });
  if (rig.length !== 1) throw Error(`Expected one rigged pony mesh, found ${rig.length}`);
  const [mesh] = rig, geometry = mesh.geometry = mesh.geometry.clone();
  const uv = geometry.getAttribute('uv'), count = geometry.getAttribute('position').count;
  if (!uv) throw Error('The pony rig has no palette UVs');
  const old = geometry.getAttribute('color'), colours = palette(animal), rgb = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    const c = colours[Math.min(4, Math.max(0, Math.floor(uv.getX(i) * 5)))];
    rgb[i * 3] = c.r * (old ? old.getX(i) : 1); rgb[i * 3 + 1] = c.g * (old ? old.getY(i) : 1); rgb[i * 3 + 2] = c.b * (old ? old.getZ(i) : 1);
  }
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(rgb, 3));
  mesh.material = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, metalness: 0 });
  const animations = CLIPS.map((name) => {
    const clip = gltf.animations.find((item) => item.name === name);
    if (!clip?.tracks.length || clip.duration <= 0) throw Error(`The web pony rig lacks ${name}`);
    return clip;
  });
  const root = new THREE.Group();
  root.name = zone;
  root.userData = { id: zone, kind: 'zone', zone, formatVersion };
  root.add(...gltf.scene.children.slice());
  let nodes = 0;
  root.traverse((node) => {
    nodes++;
    if (node === root) return;
    node.name = `${zone}-${node.name}`;
    node.userData = { id: node.name, kind: 'part', zone };
  });
  for (const clip of animations) for (const track of clip.tracks) track.name = `${zone}-${track.name}`;
  const model = await new GLTFExporter().parseAsync(root, { binary: true, animations, trs: true });
  return {
    zone, name: animal.name, model, nodes, triangles: geometry.index.count / 3,
    clips: animations.map(({ name, duration }) => ({ name, seconds: duration })),
  };
}

const gaitOf = (state) => state === 'walk' ? 'walk' : state === 'graze' || state === 'feed' ? 'graze' : 'idle';

/** Step the web's own Paddock (its decisions, waypoints, grass mask, slow grazing steps and, #2659, the walks to the
 *  shelter's hay boxes and their portions, src/paddockfeed.js) on the drawn park ground, in summer daylight without
 *  rain, with nobody within its curiosity range. */
export function ponyPatrol() {
  {
    const camera = new THREE.PerspectiveCamera();
    camera.position.set(centre.x, parkGround(centre.x, centre.z) + 1.6, centre.z - 150); // seen from afar: no `curious` walks
    const paddock = new Paddock({ scene: new THREE.Scene(), camera, ground: parkGround, trees: treeFeet });
    const ponies = paddock.ponies.map((p) => ({ name: p.name, frames: [] }));
    const grass = grassRows(paddock); // #2951: before the day grazes it
    const dt = 1 / (SAMPLE_HZ * STEPS_PER_SAMPLE);
    const states = new Map();
    for (let frame = 0; frame <= FORWARD_SECONDS * SAMPLE_HZ; frame++) {
      if (frame) for (let k = 0; k < STEPS_PER_SAMPLE; k++) {
        paddock.time += dt;
        paddock.shelterTick(dt, 0, true);
        paddock.growGrass(dt);
        paddock.feed.update(dt, true);
        paddock.ponies.forEach((p, i) => paddock.stepPony(p, i, dt));
      }
      paddock.ponies.forEach((p, i) => {
        if (Math.hypot(camera.position.x - p.x, camera.position.z - p.z) < PADDOCK.curious) throw Error('A sampled pony came within the curiosity range');
        states.set(p.state, (states.get(p.state) ?? 0) + 1);
        ponies[i].frames.push({
          cm: webToUnrealRounded([p.x, p.y, p.z]),
          yaw: roundCm(webRotationYToUnrealYaw(p.yaw)),
          gait: gaitOf(p.state),
          state: p.state,
          feed: p.state === 'feed' ? p.feedGoal : -1,
        });
      });
    }
    return {
      sampleHz: SAMPLE_HZ, turnFrames: TURN_SECONDS * SAMPLE_HZ, forwardSeconds: FORWARD_SECONDS,
      drawDistanceCm: PADDOCK.viewDist * 100, waypoints: paddock.waypoints.length,
      states: Object.fromEntries([...states].sort()), ponies,
      feed: feedRows(paddock),
      pet: petRows(),
      weather: weatherRows(paddock),
      motion: motionRows(paddock),
      voice: voiceRows(),
      grass,
      source: 'src/paddock.js Paddock.stepPony (decide, hop, driftPony, PaddockFeed) on parkGround/treeFeet; models/pony-rigged.glb',
    };
  }
}

/** #2659: the hay boxes the sample's ponies eat from (src/paddockfeed.js: `slots` in the shelter's frame), and the
 *  rules the Unreal hay follows while a pony stands at it in its `feed` state: `rate` of a portion per second while it
 *  eats, empty at `empty`, refilled to 1 `refillSeconds` after it ran empty. */
function feedRows(paddock) {
  const F = PADDOCK.feed;
  if (paddock.feed.slots.length !== 2) throw Error(`Expected the web's two hay boxes, got ${paddock.feed.slots.length}`);
  return {
    slots: paddock.feed.slots.map(({ x, y, z, yaw }, i) => ({ id: `paddock-hay-${i}`, cm: webToUnrealRounded([x, y + F.base, z]),
      yaw: roundCm(webRotationYToUnrealYaw(yaw)) })),
    rate: F.rate, empty: F.empty, refillSeconds: F.refillSeconds, seconds: F.seconds, interval: F.interval,
    source: 'src/paddockfeed.js PaddockFeed (#1396)',
  };
}

/** #2660: rain cover and the winter stalls (src/paddockshelter.js, Paddock.shelterTick / shelterDecide, #1316/#1352).
 *  `spots`: the web's sheltered places (two under the field shelter's roof, `treeSpots` on a ring under each shade
 *  tree), each with the yaw a pony stands at in it (the shelter's own yaw in a stall, `restInShed`; null under a tree,
 *  where it keeps the way it came). `stalls[i]` is pony i's winter place (`stable(i)`). `rain` is RainWatch's
 *  hysteresis and the share of ponies that seek cover (at least one does); `seekDelay`/`releaseDelay`/`winterDelay` the
 *  web's `nudge` times per pony (pony 1 decides after pony 0, so it sees which place pony 0 took).
 *  `routes`: the web walks a straight line to a place (or to the waypoint nearest it, `hop`), and its ponies pass
 *  through the shelter's plank walls. Unreal walks round them instead (#2952): a grid of `cellCm` cells over the
 *  fence's box, and for every place and cell the cell to walk to next (the farthest cell of the shortest way whose
 *  straight line to it stays clear), or -1 when the place itself is in clear sight. Clear = inside the fence by
 *  PADDOCK.keep - 0.8 m and 1.6 m from trunks (the web's `clear`), and `wallCm` from the shelter's back and side walls
 *  and the trough. A cell that is not clear points to the nearest clear cell reachable without crossing a wall. */
export function weatherRows(paddock) {
  const R = PADDOCK.rain, S = PADDOCK.shelter, T = PADDOCK.trough, shelter = paddock.spots.shelter;
  const places = paddock.shelterPlaces, sheds = paddock.sheds;
  if (!shelter || sheds.length !== 2) throw Error(`Expected the web shelter with two stalls, got ${sheds.length}`);
  const frame = ({ x, z, yaw }) => { const c = Math.cos(yaw), s = Math.sin(yaw); return (lx, lz) => [x + lx * c + lz * s, z - lx * s + lz * c]; };
  const sh = frame(shelter), hw = S.w / 2, hd = S.d / 2;
  const walls = [[sh(-hw, -hd), sh(hw, -hd)], [sh(-hw, -hd), sh(-hw, hd)], [sh(hw, -hd), sh(hw, hd)]];
  if (paddock.spots.trough) {
    const tr = frame(paddock.spots.trough), a = tr(-T.w / 2, -T.d / 2), b = tr(T.w / 2, -T.d / 2), c = tr(T.w / 2, T.d / 2), d = tr(-T.w / 2, T.d / 2);
    walls.push([a, b], [b, c], [c, d], [d, a]);
  }
  const WALL = 0.6, CELL = 2;
  const segDist = (px, pz, [[ax, az], [bx, bz]]) => {
    const dx = bx - ax, dz = bz - az, t = Math.max(0, Math.min(1, ((px - ax) * dx + (pz - az) * dz) / (dx * dx + dz * dz)));
    return Math.hypot(px - ax - t * dx, pz - az - t * dz);
  };
  const crosses = (x0, z0, x1, z1, [[ax, az], [bx, bz]]) => {
    const o = (px, pz, qx, qz, rx, rz) => Math.sign((qx - px) * (rz - pz) - (qz - pz) * (rx - px));
    return o(x0, z0, x1, z1, ax, az) !== o(x0, z0, x1, z1, bx, bz) && o(ax, az, bx, bz, x0, z0) !== o(ax, az, bx, bz, x1, z1);
  };
  const trunk = (x, z) => paddock.trees.some((t) => Math.hypot(t.x - x, t.z - z) < 1.6);
  const free = (x, z) => insideFence(x, z, PADDOCK.keep - 0.8) && !trunk(x, z) && walls.every((w) => segDist(x, z, w) >= WALL);
  const clear = (x0, z0, x1, z1) => {
    const k = Math.max(1, Math.ceil(Math.hypot(x1 - x0, z1 - z0) / 0.4));
    for (let i = 1; i <= k; i++) if (!free(x0 + (x1 - x0) * i / k, z0 + (z1 - z0) * i / k)) return false;
    return true;
  };
  let x0 = Infinity, z0 = Infinity, x1 = -Infinity, z1 = -Infinity;
  for (const p of paddock.waypoints.concat(places.map((q) => [q.x, q.z]))) {
    const [x, z] = Array.isArray(p) ? p : [p.x, p.z];
    x0 = Math.min(x0, x); z0 = Math.min(z0, z); x1 = Math.max(x1, x); z1 = Math.max(z1, z);
  }
  x0 = Math.floor(x0 - 12); z0 = Math.floor(z0 - 12);
  const nx = Math.ceil((x1 + 12 - x0) / CELL), nz = Math.ceil((z1 + 12 - z0) / CELL), N = nx * nz;
  const cx = (c) => x0 + ((c % nx) + 0.5) * CELL, cz = (c) => z0 + (Math.floor(c / nx) + 0.5) * CELL;
  const ok = new Uint8Array(N);
  for (let c = 0; c < N; c++) ok[c] = free(cx(c), cz(c)) ? 1 : 0;
  const steps = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]];
  const neighbours = (c) => steps.map(([di, dj]) => [c % nx + di, Math.floor(c / nx) + dj]).filter(([i, j]) => i >= 0 && j >= 0 && i < nx && j < nz).map(([i, j]) => j * nx + i);
  // The nearest clear cell for a cell that is not clear (no wall crossed on the way).
  const escape = new Int32Array(N).fill(-1);
  for (let c = 0; c < N; c++) if (!ok[c]) {
    let best = -1, bd = Infinity;
    for (let e = 0; e < N; e++) if (ok[e]) {
      const d = Math.hypot(cx(e) - cx(c), cz(e) - cz(c));
      if (d < bd && d < 40 && !walls.some((w) => crosses(cx(c), cz(c), cx(e), cz(e), w))) { bd = d; best = e; }
    }
    escape[c] = best;
  }
  const routes = places.map((spot) => {
    // Dijkstra from the place over clear cells (8-neighbour edges whose straight line is clear).
    const dist = new Float64Array(N).fill(Infinity), next = new Int32Array(N).fill(-2), done = new Uint8Array(N);
    for (let c = 0; c < N; c++) if (ok[c] && Math.hypot(cx(c) - spot.x, cz(c) - spot.z) < 3 && clear(cx(c), cz(c), spot.x, spot.z)) {
      dist[c] = Math.hypot(cx(c) - spot.x, cz(c) - spot.z); next[c] = -1;
    }
    for (;;) {
      let c = -1, bd = Infinity;
      for (let k = 0; k < N; k++) if (!done[k] && dist[k] < bd) { bd = dist[k]; c = k; }
      if (c < 0) break;
      done[c] = 1;
      for (const e of neighbours(c)) {
        if (!ok[e] || done[e]) continue;
        const d = bd + Math.hypot(cx(e) - cx(c), cz(e) - cz(c));
        if (d < dist[e] && clear(cx(e), cz(e), cx(c), cz(c))) { dist[e] = d; next[e] = c; }
      }
    }
    // String pulling: from each cell, the farthest point of its way (within 30 m) in clear sight.
    const out = new Array(N);
    for (let c = 0; c < N; c++) {
      if (!ok[c]) { out[c] = escape[c] >= 0 ? escape[c] : -1; continue; }
      if (next[c] === -2) { out[c] = -1; continue; } // cut off from the place: straight there (the web's walk)
      let target = next[c] === -1 ? -1 : next[c], k = next[c];
      if (clear(cx(c), cz(c), spot.x, spot.z) && Math.hypot(spot.x - cx(c), spot.z - cz(c)) < 30) { out[c] = -1; continue; }
      while (k >= 0) {
        if (Math.hypot(cx(k) - cx(c), cz(k) - cz(c)) > 30 || !clear(cx(c), cz(c), cx(k), cz(k))) break;
        target = k; k = next[k];
      }
      out[c] = target;
    }
    return out;
  });
  // Every clear cell's way, followed cell by cell, reaches its place in clear sight within 40 legs.
  const cellAt = (x, z) => Math.min(nz - 1, Math.max(0, Math.floor((z - z0) / CELL))) * nx + Math.min(nx - 1, Math.max(0, Math.floor((x - x0) / CELL)));
  let legs = 0;
  routes.forEach((route, s) => {
    for (let c = 0; c < N; c++) if (ok[c]) {
      let x = cx(c), z = cz(c), n = 0;
      for (; n < 40; n++) {
        const t = route[cellAt(x, z)];
        if (t < 0) break;
        if (!clear(x, z, cx(t), cz(t))) throw Error(`Route ${s} from cell ${c} leaves the clear ground`);
        x = cx(t); z = cz(t);
      }
      if (n === 40 || !clear(x, z, places[s].x, places[s].z) && Math.hypot(x - places[s].x, z - places[s].z) > CELL)
        throw Error(`Route ${s} from cell ${c} does not reach its place`);
      legs = Math.max(legs, n + 1);
    }
  });
  const stalls = [0, 1].map((i) => places.indexOf(sheds[i % sheds.length]));
  return {
    rain: { on: R.on, off: R.off, dry: R.dry, chance: R.chance, choice: 25 },
    gapCm: PADDOCK.pony.gap * 100, walkCmS: PADDOCK.pony.speed * 100, chase: 1.5, catchUp: 0.25, arriveCm: 25,
    seekDelay: [0, 1].map((i) => 0.3 + i * 1.5), releaseDelay: [0, 1].map((i) => 0.5 + i * 2.5), winterDelay: [0, 1].map((i) => 0.3 + i * 3),
    spots: places.map((q) => ({ kind: q.kind, cm: webToUnrealRounded([q.x, parkGround(q.x, q.z), q.z]),
      yaw: q.kind === 'shed' ? roundCm(webRotationYToUnrealYaw(shelter.yaw)) : null })),
    stalls, rugs: [0, 1].map(rugId), decor: WINTER_DECOR,
    grid: { x0Cm: x0 * 100, y0Cm: z0 * 100, cellCm: CELL * 100, nx, ny: nz, clearCells: ok.reduce((a, b) => a + b, 0), wallCm: WALL * 100, mostLegs: legs,
      clear: Array.from(ok, (v) => (v ? '1' : '0')).join('') },
    routes,
    source: 'src/paddockshelter.js shelterSpots/RainWatch, src/paddock.js shelterTick/shelterDecide/restInShed/clear (#1316, #1352)',
  };
}

/** #2950: what the baked day leaves out and Unreal runs live. `curious`: the visitor within `rangeCm` sends a pony to the
 *  waypoint nearest the visitor (`waypoints`, src/paddock.js decide: not within `apartCm` of the other pony's goal; a walk
 *  only when it is more than `arriveCm` away), where it watches for `watchSeconds` (min, max) and turns its body to the
 *  visitor at `watchTurnDegrees` a second; its walk follows `hop` (straight when the way is clear, else the clear waypoint
 *  within `hopCm` nearest the goal) on the route grid's clear cells. `look`: the head turn (src/paddock.js animate: target
 *  `pet`/`watch` x the visitor's bearing clamped to `maxDegrees`, eased at `ease` per second, half in the neck and half in
 *  the head). `fadeSeconds`: the crossfade between clips (write(): fadeOut/fadeIn 0.2). `legs`: the slow grazing step's
 *  leg swing (ponyOffsets, animate: amp and phase from the step's speed). `pony`: PONY_MOTION (#2127, src/ponymotion.js).
 *  `wind`: src/sitewind.js siteWindOffset's sway and gust and src/windsim.js's power curve, for the tail. */
/** #2951: the paddock's long grass (#1315, #1342): every tuft of src/paddock.js initGrass's one instanced mesh (Unreal cm, yaw,
 *  scale) with the grass-length mask (0 grazed .. 1 long) its vertex shader samples at the tuft, linearly filtered as the
 *  web's DataTexture, at the start of the day (its grazed patches and the trough and shelter); and the tuft's look and
 *  the pony's bite (PADDOCK.grass). `tufts` is flat: x, y, z, yaw, scale, mask per tuft. */
function grassRows(paddock) {
  const G = PADDOCK.grass, g = paddock.gm, mesh = paddock.grass, m = new THREE.Matrix4(), p = new THREE.Vector3(), q = new THREE.Quaternion(), sc = new THREE.Vector3();
  const at = (i, j) => g.v[Math.min(g.H - 1, Math.max(0, j)) * g.W + Math.min(g.W - 1, Math.max(0, i))];
  const sample = (x, z) => { // LinearFilter, ClampToEdge: texel centres
    const tx = (x - g.x0) / G.cell - 0.5, tz = (z - g.z0) / G.cell - 0.5, i = Math.floor(tx), j = Math.floor(tz), fx = tx - i, fz = tz - j;
    return (at(i, j) * (1 - fx) + at(i + 1, j) * fx) * (1 - fz) + (at(i, j + 1) * (1 - fx) + at(i + 1, j + 1) * fx) * fz;
  };
  const tufts = [];
  for (let i = 0; i < mesh.count; i++) {
    mesh.getMatrixAt(i, m); m.decompose(p, q, sc);
    const yaw = 2 * Math.atan2(q.y, q.w);
    tufts.push(...webToUnrealRounded([p.x, p.y, p.z]), roundCm(webRotationYToUnrealYaw(yaw)), Math.round(sc.x * 1000) / 1000, Math.round(Math.round(sample(p.x, p.z) * 255) / 255 * 1000) / 1000);
  }
  return {
    count: mesh.count, tufts, w: G.w, long: G.long, short: G.short, blades: G.blades, colors: G.colors, reach: G.reach, bite: G.bite,
    rate: G.rate, cell: G.cell, drawDistanceCm: PADDOCK.viewDist * 100,
    source: 'src/paddock.js grassGeometry/grassMaterial/initGrass/eatAt (#1315, #1342), PADDOCK.grass',
  };
}

/** #2951: the ponies' voices and breath (#2188): src/ponysound.js's schedule (PONY_VOICE as it is) and the puffs of
 *  src/avatarbreath.js BreathPuffs the paddock emits them as (effort 1: the second of each pair; m, s, m/s). */
function voiceRows() {
  const B = AVATAR_BREATH;
  return {
    ...PONY_VOICE,
    puff: { speed: B.speed, rise: B.rise, drag: B.drag, buoyancy: B.buoyancy, life: B.life, size: B.size, grow: B.grow, fadeIn: B.fadeIn, color: B.color },
    source: 'src/ponysound.js stepPonyVoice/stepPonyBreath/breathCold, src/paddock.js voices/muzzle, src/avatarbreath.js BreathPuffs (#2188)',
  };
}

function motionRows(paddock) {
  const R = PADDOCK.pony, deg = (rad) => roundCm(rad * 180 / Math.PI);
  return {
    curious: { rangeCm: PADDOCK.curious * 100, apartCm: roundCm(R.gap * 2.5 * 100), arriveCm: 120, watchSeconds: [5, 11],
      watchTurnDegrees: deg(0.8), hopCm: 3000, waypoints: paddock.waypoints.map(([x, z]) => webToUnrealRounded([x, parkGround(x, z), z])) },
    look: { pet: 1, watch: 0.6, maxDegrees: deg(0.8), ease: 3, neck: 0.5 },
    fadeSeconds: 0.2,
    legs: { stride: 0.95, swing: 0.16, knee: 0.16, hoof: 0.1, minSpeed: 0.15, speed: R.speed, ease: 4 },
    pony: PONY_MOTION,
    wind: { power: WIND.power, lean: SITE_WIND.lean, side: SITE_WIND.side, harmonic: SITE_WIND.harmonic, freq: SITE_WIND.crown.freq,
      gust: SITE_WIND.gust, phase: SITE_WIND.phase, weight: 0.2, maxDisplacement: SITE_WIND.maxDisplacement },
    source: 'src/paddock.js decide/stepPony/animate/write/ponyOffsets, src/ponymotion.js, src/sitewind.js siteWindOffset (#2127, #2950)',
  };
}

/** #2659: a pat (src/paddock.js pet / petShow, PADDOCK.pony): the pony stops for `seconds`, turns its body to the
 *  visitor at `turnDegrees` a second and plays the pet clip; a fresh pat (not while it is already petted) whinnies
 *  (src/audio.js sfx.whinny at the pony's `pitch`) and sends `hearts` hearts (src/pingping.js Hearts at `heartScale`:
 *  `lifeSeconds`, one after another `staggerSeconds` apart) up from above its head. The web's pick box: `pickCm` (width,
 *  height, length) centred `pickLiftCm` up and `pickAheadCm` forward. The hearts are three.js points of `size` × scale
 *  with size attenuation: at a pixel ratio of 1 that is size × tan(fov / 2) m high in the world (`heartCm`). */
function petRows() {
  const P = PADDOCK.pony, n = P.neck, size = 0.045 * P.heartScale;
  return {
    seconds: P.pet, turnDegrees: roundCm(P.turn * 180 / Math.PI), hearts: P.hearts, heartScale: P.heartScale,
    lifeSeconds: 1.6, staggerSeconds: 0.03, heartCm: roundCm(size * Math.tan(PLAYER.fov * Math.PI / 360) * 100),
    pitch: PADDOCK.pony.animals.map((_, i) => (i ? 0.92 : 1.08)),
    headCm: { up: roundCm((n[1] + 0.25) * 100), ahead: roundCm(n[2] * 100) },
    pickCm: [75, 150, 210], pickLiftCm: 80, pickAheadCm: 15, reachCm: roundCm(HOLD.reach * 100),
    discovery: PADDOCK.pony.animals.map(({ name }) => `pony:${name}`),
    source: 'src/paddock.js pet/petShow/headPos; src/pingping.js Hearts; src/audio.js sfx.whinny; PADDOCK.pony',
  };
}

/** Built on its own seeded random (the grass mask's patches, three.js UUIDs), so the scene's sequence after the
 *  paddock stays as it was. */
export async function paddockPonyExport(formatVersion) {
  const response = await fetch(PONY_RIG);
  if (!response.ok) throw Error(`The source pony rig could not be loaded (HTTP ${response.status})`);
  const bytes = await response.arrayBuffer();
  const sceneRandom = Math.random;
  Math.random = wateringRandom(2658);
  try {
    const models = [];
    for (const animal of PADDOCK.pony.animals) models.push(await ponyModel(bytes, animal, formatVersion));
    const patrol = ponyPatrol();
    return { models, rows: { ...patrol, models: models.map(({ zone, name, clips }) => ({ zone, name, clips })) } };
  } finally {
    Math.random = sceneRandom;
  }
}
