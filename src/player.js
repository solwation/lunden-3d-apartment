import { RIDE_CRASH } from './config.js';
import { landing, wallSpeed } from './ridecrash.js';
import * as THREE from 'three';
import { bicycleSpeed, bicycleTakeoff } from './bikemotion.js';
import { basketFloor, basketCollide } from './balloongeo.js';
import { parkFillAt } from './riverpark.js';
import { SITE, WALK, LEVELS, PLAYER, STAIR, UNIT_TOP, ROOFS, GARAGE, JETPACK, jetThin, SPIDER, SOFFITS, BICYCLE, SWIM, BIKE_RIDE } from './config.js';
import { newBikeRide, stepBikeRide } from './bikeride.js';
import { stairHeight, stairUnderside } from './stairs.js';
import { groundY, groundBelowDeckY } from './surroundings.js';
import { deckAt, deckUnderAt, waterYAt, upstreamRiverZone, riverAt } from './riverbridge.js';
import { farWalls, slideAt, inWater, splashBank, tooSteep, buildingRescue, atEdge, surfaceY, underDeck, stileSurface, swimWater, swimBedY } from './farwalk.js'; // #1236: walking beyond the block
import { swimVelocity, exitDecision, swimEye, diveStep, isDiving, kickState, kickStart, kickStep, kickDepth } from './swim.js'; // #1943: the pure swimming rules; #1944: the dive; #1951: the stroke
import { bicycleCurbY } from './street.js';
import { stowBicycleHand, restoreBicycleHand } from './holdable.js';

const GRAVITY = 9.8;

/** #1358: `segDist(x, z, seg) < r` without a sqrt and with a bounding-box reject first (isFree tests ~1300 segments, hundreds of times per bike step). */
export function segNear(x, z, [ax, az, bx, bz], r) {
  if (ax < bx ? (x < ax - r || x > bx + r) : (x < bx - r || x > ax + r)) return false;
  if (az < bz ? (z < az - r || z > bz + r) : (z < bz - r || z > az + r)) return false;
  const vx = bx - ax, vz = bz - az, l = vx * vx + vz * vz || 1, t = Math.max(0, Math.min(1, ((x - ax) * vx + (z - az) * vz) / l)), ex = x - ax - vx * t, ez = z - az - vz * t;
  return ex * ex + ez * ez < r * r;
}
/** Distance from (x, z) to a segment. */
export function segDist(x, z, [ax, az, bx, bz]) {
  const vx = bx - ax, vz = bz - az, l = vx * vx + vz * vz || 1, t = Math.max(0, Math.min(1, ((x - ax) * vx + (z - az) * vz) / l));
  return Math.hypot(x - ax - vx * t, z - az - vz * t);
}
/** Is (x, z) inside the convex polygon `q` ([[x, z], ...], either winding)? */
export function inPoly(q, x, z) {
  let pos = 0, neg = 0;
  for (let i = 0; i < q.length; i++) {
    const [ax, az] = q[i], [bx, bz] = q[(i + 1) % q.length], c = (bx - ax) * (z - az) - (bz - az) * (x - ax);
    if (c > 0) pos++; else if (c < 0) neg++;
  }
  return !(pos && neg);
}
/** Does the segment a → b cross the segment s (strictly inside a → b)? */
export function crosses(ax, az, bx, bz, [cx, cz, dx, dz]) {
  const d = (bx - ax) * (dz - cz) - (bz - az) * (dx - cx);
  if (Math.abs(d) < 1e-9) return false;
  const t = ((cx - ax) * (dz - cz) - (cz - az) * (dx - cx)) / d, u = ((cx - ax) * (bz - az) - (cz - az) * (bx - ax)) / d;
  return t > 0 && t < 1 && u >= 0 && u <= 1;
}

function pushOut(pos, r, s) {
  if (s.length > 4 && pos.y >= s[4] - PLAYER.hurdle) return false; // a low obstacle (the hedge, a sofa / bench) under the feet holds no more (#636, #693)
  const ax = s[0], az = s[1], bx = s[2], bz = s[3], dx = bx - ax, dz = bz - az;
  const len2 = dx * dx + dz * dz || 1e-9;
  const t = THREE.MathUtils.clamp(((pos.x - ax) * dx + (pos.z - az) * dz) / len2, 0, 1);
  const cx = ax + dx * t, cz = az + dz * t;
  let nx = pos.x - cx, nz = pos.z - cz;
  const d = Math.hypot(nx, nz);
  if (d >= r) return false;
  if (d < 1e-6) { nx = -dz; nz = dx; } // exactly on the line: push sideways
  const n = Math.hypot(nx, nz);
  pos.x = cx + (nx / n) * r;
  pos.z = cz + (nz / n) * r;
  return true;
}

export class Player {
  constructor(world, camera) {
    this.world = world;
    this.camera = camera;
    this.pos = new THREE.Vector3(); // feet position
    this.vy = 0;
    this.eyeY = 0;
    this.keys = new Set();
    this.analog = { x: 0, y: 0 }; // touch joystick, −1..1
    this.sprinting = false;
    this.crouch = false;   // wanted (Ctrl held / touch toggle)
    this.crouched = false; // actually down (stays down where there is no room to stand)
    this.kneel = false;    // down to pet a cat on the floor (#242), set by main.js
    this.fall = null;      // in the air (#361): { top, gap } = the highest feet and the deepest free drop under them
    this.onLand = null;    // (drop, gap) on landing — main.js → fall.js
    this.jet = null;       // the jetpack (#359, jetpack.js): `worn`, `lift(dt, grounded)` = m/s² of thrust (− = down faster)
    this.flying = false;   // in the air with the jetpack on
    this.jv = { x: 0, z: 0 }; // flying: the horizontal velocity (inertia)
    this.suit = null;      // the Spider-Man suit (#597, spidersuit.js): `worn` lets you hold on to outdoor façades
    this.climb = null;     // on a wall: { nx, nz } = the façade's outward normal
    this.swing = null;     // on a web strand (#600): { a: anchor, nx, nz: its façade's normal (0, 0: none), len, v, t, shot }
    this.fling = null;     // after letting go of a strand (#600): { x, z } m/s kept in the air until the landing
    this.spaceDown = false; // Space held last frame (a press = a jump / letting go, #600)
    this.jumpPress = false; // the touch jump button was pressed (#600, main.js)
    this.riding = null; // #903: transient bicycle mode, never persisted
    this.onJump = null;     // (suit: boolean) the feet left the ground on a jump (#636)
    // #1943: swimming in the river (never persisted): { t (s in the water), stuck (s against an edge), depth (m the eye is under its floating
    // height; #1944: the dive), dive (#1944: crouch is held, on the way down / at the bed), moving (stroking this frame), exit ({ x, z } while being helped up a bank) }, else null.
    this.swim = null;
    this.onSwim = null;     // (in: boolean, at: { x, z }) into / out of the water (main.js: the splash)
  }

  spawn(x, z, yaw) {
    if (this.riding) { this.riding.bike.ridden = false; this.riding.bike.pick.visible = true; this.riding = null; }
    // #1356: elevated terrain is unreachable from a fictitious y=0; groundAt returns −Infinity there.
    // Preserve ordinary floors/deck choices, but seed a teleport onto the actual terrain when no floor was reachable.
    const floor = this.groundAt(x, z, 0);
    this.pos.set(x, Number.isFinite(floor) ? floor : groundY(x, z), z);
    this.vy = 0;
    this.glide = null; // (an unstick under way is for the old place, #314)
    this.fall = null; // (a teleport is no fall, #361)
    this.flying = false; this.jv.x = this.jv.z = 0;
    this.slideV = 0; this.sliding = false; this.slideDir = null; // (#1725: a teleport/revival keeps no slide speed from the old place)
    this.climb = null; this.swing = null; this.fling = null; this.swim = null;
    this.eyeY = this.pos.y + PLAYER.eye;
    this.camera.position.set(x, this.eyeY, z);
    this.camera.rotation.set(0, yaw, 0, 'YXZ');
    restoreBicycleHand(); // spawn/death/teleport exit after restoring the new camera direction
  }

  /** Is (x, z) inside the flat's footprint (plan)? */
  inFootprint(x = this.pos.x, z = this.pos.z) {
    const { x: W, z: D } = this.world.size;
    return x > 0 && x < W && z > 0 && z < D;
  }

  /** Up on a roof, the loftgång or a terrace, or in the air outdoors (#360): over our flat above its top (the
   * loftgång and the upper units sit on it), elsewhere ROOFS.aloft m over the ground. Then the roofs' walls collide. */
  get aloft() {
    const p = this.pos;
    if (this.inPlayroom) return false; // (the secret children's room, #1319)
    if (this.inCore) return false; // (Hus L's stairwell: its own walls, on every storey, #456)
    if (this.world.unitAt?.(p.x, p.z, p.y)) return false; // in a visited flat's rooms (#574, #573); over it / its terrace: up
    return this.inFootprint(p.x, p.z) ? p.y > UNIT_TOP - 0.3 : p.y > groundY(p.x, p.z) + ROOFS.aloft;
  }

  /** In a visited flat (#574, visitunit.js): that flat, else null. Its Entréplan counts as level 0 like the street (its
   * walls are among level 0's), its Övre plan has segments of its own. */
  get unit() {
    const p = this.pos;
    return this.world.unitAt?.(p.x, p.z, p.y) ?? null;
  }

  /** The visited flat's level the visitor is on (0 / 1), or -1 outside one (#574). */
  get unitLevel() { const u = this.unit; return u ? u.levelAt(this.pos.y) : -1; }

  /** The stair under (x, z): ours or a visited flat's (#574). */
  stairAt(x, z, y = this.pos.y) { const u = this.world.unitAt?.(x, z, y); return u ? u.stairHeight(x, z) : stairHeight(x, z); }
  stairUnder(x, z, y = this.pos.y) { const u = this.world.unitAt?.(x, z, y); return u ? u.stairUnderside(x, z) : stairUnderside(x, z); }

  /** Down in the garage, the förråd corridor or the lift lobby under the courtyard (#357, garage.js): its walls collide. */
  get below() {
    const p = this.pos;
    return !this.inCore && !!this.world.garage?.inside(p.x, p.z) && p.y < GARAGE.floor + GARAGE.exposure.feetAboveFloor;
  }

  /** In Hus L's stairwell, its lift or the passage from the portik (#415, core.js): its walls collide. */
  get inCore() {
    const p = this.pos;
    return !!this.world.core?.contains(p.x, p.z, p.y);
  }

  /** In the playhouse's secret children's room (#1319, playroom.js): a hidden interior far outside the map with its own floor, walls and ceiling. */
  get inPlayroom() {
    const r = this.world.playroom;
    return !!r?.inside && r.contains(this.pos.x, this.pos.z);
  }

  /** #1943: swimming in the river (`swim` holds the details). #1944: `crouch` (wanted) while this is true is the dive input (`diving`). */
  get swimming() { return !!this.swim; }
  /** #1944: under the surface (the eye SWIM.dive.under m below the water line). `swim.dive` is the wish (crouch held), `swim.depth` how deep. */
  get diving() { return !!this.swim && isDiving(this.swim.depth); }

  /** Outside the flat (street, lawn, patio, up on the roofs); used for terrain and ambience. */
  get outdoors() {
    if (this.inPlayroom) return false;
    return (!this.inFootprint() && !this.unit) || this.aloft;
  }

  /** #1832: faster sprint only outside; the shared outdoors flag also covers basement/core footprints. */
  get runSpeed() { return this.outdoors && !this.below && !this.inCore ? PLAYER.runOutdoor : PLAYER.run; }

  /** The flat's level the visitor is on (0 outdoors, up on the roofs too). */
  get level() {
    if (!this.inFootprint() || this.aloft) return 0;
    return this.pos.y > LEVELS[0].floor + PLAYER.levelSwitchHeight ? 1 : 0;
  }

  /** Highest walkable surface at (x, z) that can be reached from feet height `feet`. */
  groundAt(x, z, feet) {
    if (this.world.playroom?.inside && this.world.playroom.contains(x, z)) return this.world.playroom.floorAt(x, z); // (the DJ podium, #1620) the secret children's room (#1319)
    const { x: W, z: D } = this.world.size;
    const inside = x > 0 && x < W && z > 0 && z < D;
    const h = STAIR.hole;
    const inHole = x > h.x0 && x < h.x1 && z > h.z0 && z < h.z1;
    const core = this.world.core, inCore = !inside && !!core?.covers(x, z);
    const unit = !inside && !inCore ? this.world.unitAt?.(x, z, feet) : null; // a visited flat: its floors and stair (#574)
    const cands = unit ? unit.floors(x, z) : [inside ? LEVELS[0].floor : inCore ? -Infinity : (this.world.football?.groundAt(x,z) ?? groundY(x, z))]; // outdoors: the terrain (the ramp by Hus L's east gable, #256)
    if (inCore) cands.push(...core.heights(x, z)); // the stairwell's floors and flights, the lift's car (#415)
    if (inside && !inHole) cands.push(LEVELS[1].floor);
    if (!inside && !inCore && !unit && z > 60 && deckAt(x, z) !== null) cands.push(groundBelowDeckY(x, z)); // under a road / GC deck (#1271): the cut the river footpath runs in
    const s = unit ? null : stairHeight(x, z);
    if (s !== null) cands.push(s);
    if (!inside && !inCore && !unit && z > 200) { const st = stileSurface(x, z); if (st !== null) cands.push(st); } // the pony paddock's stile (#1295)
    if (this.world.garage?.inside(x, z)) cands.push(GARAGE.floor); // the garage under the courtyard (#357)
    const r = this.world.roofs?.under(x, z, feet, PLAYER.stepUp); // a roof, the loftgång, a terrace (#360)
    if (r) cands.push(r.y);
    const P = this.world.platforms; // a low seat (sofa, bench) the feet are already up at: its top is the floor (#693)
    if (P) for (let i = 0; i < P.length; i++) { const q = P[i]; if (feet >= q.top - PLAYER.hurdle && x > q.x0 && x < q.x1 && z > q.z0 && z < q.z1 && inPoly(q.pts, x, z)) cands.push(q.top); }
    const bl = this.world.balloon; // the hot-air balloon's basket floor (#1646)
    if (bl?.active) { const t = basketFloor(bl.pos, x, z); if (t !== null) cands.push(t); }
    let best = -Infinity;
    for (const c of cands) if (c <= feet + PLAYER.stepUp && c > best) best = c;
    return best;
  }

  /** Can the visitor stand up here? (Not under the underside of the upper flight / winders.) */
  roomToStand() {
    const { x, z, y } = this.pos;
    const u = this.stairUnder(x, z);
    return !(u !== null && u > y + PLAYER.crouchEye && u < y + PLAYER.headroom);
  }

  /** True when the stair at (x, z) is a wall for someone standing at `feet`: its tread is too high to step up on and
   * its underside (not its top, #352) is lower than the head. */
  blockedByStair(x, z, feet) {
    const s = this.stairAt(x, z, feet);
    return s !== null && s > feet + PLAYER.stepUp && this.stairUnder(x, z, feet) < feet + PLAYER.headroom;
  }

  /** #1849: the timber bridge earth fill is solid, including its exposed edge faces.
   * A higher-than-step edge must stop horizontal movement before groundAt rejects its only floor. */
  blockedByBridgeFill(x, z, feet) {
    const fill = parkFillAt(x, z);
    return fill !== null && fill > feet + PLAYER.stepUp;
  }

  segments() {
    const [a,b] = this.walkSegments();
    return [a, [...b, ...(this.world.bicycleSegments?.(this.pos.y, PLAYER.headroom, PLAYER.hurdle) ?? [])]];
  }

  walkSegments() {
    if (this.inPlayroom) return [this.world.playroom.segments, []]; // (#1319)
    if (this.aloft) { // up on the roofs (#360): the walls that stand in the way of the body, feet + step … head
      const y = this.pos.y;
      return [this.world.roofs?.walls(y + PLAYER.stepUp, y + PLAYER.headroom, this.pos.x, this.pos.z) ?? [], [...(this.world.core?.dynamic(y) ?? []), // (+ the stairwell's door onto the loftgång, #415)
        ...(this.world.units ?? []).flatMap((u) => u.doorSegmentsAt(y))]]; // a visited flat's street / terrace door (#573)
    }
    if (this.inCore) return this.world.core.segments(this.pos.y); // the stairwell (#415)
    if (this.below) return [this.world.garage.segments, this.world.garage.dynamic()]; // (#357)
    const u = this.unit; // in a visited flat (#574): upstairs (or anywhere in one up off the street, #573) its own walls and doors
    if (u && (!u.ground || u.levelAt(this.pos.y) > 0)) { const lv = u.levelAt(this.pos.y); return [u.fixed[lv], u.doorSegments(lv)]; }
    const lvl = this.world.levels[this.level];
    const up = this.level === 0 && this.pos.y > GARAGE.floor + 1.5 ? this.world.upperSegments ?? [] : []; // over the garage door (#357)
    const doorSegs = this.world.doors
      .filter((d) => (d.object.position.y < LEVELS[0].floor + 1.6 ? 0 : 1) === this.level)
      .map((d) => d.segment());
    const far = this.inFootprint() ? [] : farWalls(this.pos.x, this.pos.z, this.pos.y); // the mapped buildings, bridge rails (#1236)
    return [lvl.segments, [...doorSegs, ...up, ...far, ...(this.world.movingSegments?.(this.level) ?? [])]]; // + open furniture flaps (#118)
  }

  /** The feet height to keep for a reload (resume.js): where they stand, mid-jump the ground under them (a record in the
   * air would be refused by resumeAt and send the visitor to the start, #636). */
  restY() { return this.fall?.jump ? this.groundAt(this.pos.x, this.pos.z, this.pos.y) : this.pos.y; }

  /** The underside of a road / GC bridge deck over (x, z) for feet `y0` below it, else Infinity (#1271, #1284). */
  deckCeil(x, z, y0) { return z > 60 && underDeck(y0) ? deckUnderAt(x, z) ?? Infinity : Infinity; } // (each deck its own thickness, #1289)

  /** The lowest ceiling over (x, z) above the feet `y0` (#636): a roof / canopy outdoors (roofs.js), the room's ceiling
   * (RH, a lowered soffit, the underside of the stair) in our flat, a visited flat or the garage. */
  ceilingAt(x, z, y0) {
    if (this.inPlayroom) return this.world.playroom.ceiling; // (#1319)
    const R = this.world.roofs?.above(x, z, y0 + PLAYER.stepUp) ?? Infinity;
    if (this.aloft) return R;
    if (this.below) return Math.min(R, GARAGE.ceiling);
    const u = this.unit;
    if (u) { const L = u.levels[u.levelAt(y0)]; const s = u.stairUnderside(x, z); return Math.min(R, L.floor + L.ceiling, s !== null && s > y0 ? s : Infinity); }
    if (!this.inFootprint(x, z)) return Math.min(R, this.deckCeil(x, z, y0)); // under a road / GC deck (#1271)
    const lv = y0 > LEVELS[0].floor + 1.6 ? 1 : 0, L = LEVELS[lv];
    let c = L.floor + L.ceiling;
    for (const f of SOFFITS) if (f.level === lv && x > f.x0 && x < f.x1 && z > f.z0 && z < f.z1) c = Math.min(c, L.floor + f.height);
    const s = stairUnderside(x, z);
    return Math.min(c, s !== null && s > y0 ? s : Infinity);
  }

  /**
   * Closed obstacles on `level` (#314): the furniture's footprints (#302) and closed moving boxes (our parked car, the
   * hoop's base) as convex polygons. Collision is segments only, so a visitor put inside one (getting up, F putting the
   * furniture back, a resume record, the car parking on you) could never get out.
   */
  obstacles(level = this.level) {
    if (this.inPlayroom) return this.world.playroom.footprints; // (#1319; the room's furniture, #1327)
    if (this.aloft || this.inCore) return []; // (the flat's furniture and the car are far below, #360; the stairwell, #415)
    if (this.below) return this.world.garage.obstacles(); // the cars parked down there (#357)
    return [...(this.world.levels[level]?.footprints ?? []), ...(this.world.movingPolys?.(level) ?? [])];
  }

  /** Can the visitor stand at (x, z) on `level` (#314)? Clear of every segment by the radius + `margin`, inside no obstacle. */
  isFree(x, z, level = this.level, margin = 0.02, ignored = []) {
    if (this.inPlayroom) { const r = this.world.playroom; return r.contains(x, z) && !r.segments.some((sg) => !ignored.includes(sg) && segDist(x, z, sg) < PLAYER.radius + margin) && !r.footprints.some((q) => inPoly(q, x, z)); } // (#1319, furniture #1327)
    if ((this.world.bicycleSegments?.(this.pos.y, PLAYER.headroom, PLAYER.hurdle, x, z) ?? []).some(s => segNear(x,z,s,PLAYER.radius + margin))
      || (this.world.bicyclePolys?.(this.pos.y, PLAYER.headroom, PLAYER.hurdle, x, z) ?? []).some(p => inPoly(p,x,z))) return false;
    if (this.inCore) { const [a, b] = this.world.core.segments(this.pos.y); return this.world.core.covers(x, z) && ![...a, ...b].some((sg) => !ignored.includes(sg) && segDist(x, z, sg) < PLAYER.radius + margin); } // (#415)
    if (this.below) { // in the garage (#357): its walls, the förråd doors, the cars
      const g = this.world.garage;
      return g.inside(x, z) && ![...g.segments, ...g.dynamic()].some((sg) => !ignored.includes(sg) && segDist(x, z, sg) < PLAYER.radius + margin) && !g.obstacles().some((q) => inPoly(q, x, z));
    }
    const u = this.unit; // in a visited flat, off the street (#574, #573)
    if (u && (!u.ground || u.levelAt(this.pos.y) > 0)) { const lv = u.levelAt(this.pos.y); return u.contains(x, z, this.pos.y) && !(lv && u.inHole(x, z)) && ![...u.fixed[lv], ...u.doorSegments(lv)].some((sg) => !ignored.includes(sg) && segDist(x, z, sg) < PLAYER.radius + margin); }
    const lvl = this.world.levels[level];
    const doorSegs = this.world.doors.filter((d) => (d.object.position.y < LEVELS[0].floor + 1.6 ? 0 : 1) === level).map((d) => d.segment());
    const R = PLAYER.radius + margin, hit = (sg) => !ignored.includes(sg) && segNear(x, z, sg, R);
    if (lvl.segments.some(hit) || doorSegs.some(hit) || (this.world.movingSegments?.(level) ?? []).some(hit)) return false; // (#1358: no 1300-element copy per call)
    if (this.obstacles(level).some((q) => inPoly(q, x, z))) return false;
    if (level === 1) { const h = STAIR.hole; if (x > h.x0 && x < h.x1 && z > h.z0 && z < h.z1) return false; }
    return true;
  }

  /** The nearest free spot to (x, z) reached through no wall, window or door (a spiral search), or null (#314). */
  nearestFree(x, z, level = this.level) {
    const u = this.unit, up = u && (!u.ground || u.levelAt(this.pos.y) > 0), ul = u ? u.levelAt(this.pos.y) : 0; // (a visited flat, #574)
    const walls = this.inPlayroom ? this.world.playroom.segments : this.inCore ? this.world.core.segments(this.pos.y)[0] : this.below ? this.world.garage.walls : up ? [...u.fixed[ul], ...u.doorSegments(ul)] : [...(this.world.levels[level]?.fixedSegments ?? this.world.levels[level].segments),
      ...this.world.doors.filter((d) => (d.object.position.y < LEVELS[0].floor + 1.6 ? 0 : 1) === level).map((d) => d.segment())];
    for (let r = 0.05; r < 3.01; r += 0.05) {
      const n = Math.max(8, Math.round(2 * Math.PI * r / 0.05));
      for (let i = 0; i < n; i++) {
        const a = i / n * 2 * Math.PI, px = x + Math.sin(a) * r, pz = z + Math.cos(a) * r;
        if (this.isFree(px, pz, level) && !walls.some((sg) => crosses(x, z, px, pz, sg))) return { x: px, z: pz };
      }
    }
    return null;
  }

  /** Inside an obstacle (#314)? Then glide (or with `instant` jump) to the nearest free spot; true while it does. */
  unstick(dt, instant = false) {
    const p = this.pos;
    if (!this.glide) {
      if (!this.obstacles().some((q) => inPoly(q, p.x, p.z) && !(q.top !== undefined && p.y >= q.top - PLAYER.hurdle))) return false; // (standing on a low seat is no being stuck in it, #693)
      const to = this.nearestFree(p.x, p.z);
      if (!to) return false;
      if (this.debug) console.log(`unstick (#314): (${p.x.toFixed(2)}, ${p.z.toFixed(2)}) → (${to.x.toFixed(2)}, ${to.z.toFixed(2)})`);
      this.unstuck = (this.unstuck ?? 0) + 1;
      this.glide = to;
    }
    const dx = this.glide.x - p.x, dz = this.glide.z - p.z, d = Math.hypot(dx, dz), step = instant ? d : PLAYER.unstick * dt;
    if (d <= step) { p.x = this.glide.x; p.z = this.glide.z; this.glide = null; }
    else { p.x += dx / d * step; p.z += dz / d * step; }
    this.camera.position.x = p.x; this.camera.position.z = p.z;
    return true;
  }

  /** The suit on, outdoors, not in the garage / the stairwell, not flying the jetpack: walls may be climbed (#597). */
  get canClimb() {
    return !!this.suit?.worn && !!this.world.roofs && this.outdoors && !this.below && !this.inCore && !this.flying;
  }

  /** The top of the building whose façade is in direction (dx, dz) of (x, z) (roofs.js's surfaces), or −∞. */
  roofAhead(x, z, dx, dz) {
    const d = PLAYER.radius + SPIDER.probe;
    return this.world.roofs.topAt(x + dx * d, z + dz * d);
  }

  /** Let go of the wall (Space, the suit off): a small push off it, then an ordinary fall. Off a strand too (#600). */
  letGo() {
    this.release();
    const c = this.climb;
    if (!c) return;
    this.climb = null;
    this.pos.x += c.nx * 0.08; this.pos.z += c.nz * 0.08;
    this.vy = 0;
  }

  /** One frame on a wall (#597): up / down with W S (the stick), sideways with A D; over the edge onto a roof within
   * SPIDER.reach; down at the foot of the wall you stand again. False when it let go (the usual update goes on). */
  climbStep(dt, fwd, side, pressed) {
    if (pressed || !this.canClimb) { this.letGo(); return false; }
    const c = this.climb, p = this.pos, R = this.world.roofs;
    const up = THREE.MathUtils.clamp(fwd, -1, 1), sd = THREE.MathUtils.clamp(side, -1, 1);
    const x0 = p.x, z0 = p.z, y0 = p.y;
    p.y += up * SPIDER.climb * dt;
    // an upper loggia's floor over the head (climbing its inner wall from the loggia below, #1471): no climbing through it
    const over = R.overhead(p.x, p.z, y0 + PLAYER.stepUp), cap = over?.surface.slab ? over.y - PLAYER.headroom : Infinity;
    if (p.y > cap) p.y = Math.max(Math.min(p.y, y0), cap);
    p.x += c.nz * sd * SPIDER.side * dt; p.z += -c.nx * sd * SPIDER.side * dt; // right of facing the wall = (nz, −nx)
    // hug it: lean in, its segments push back out (that push is the wall's normal here, round a bend too)
    p.x -= c.nx * 0.04; p.z -= c.nz * 0.04;
    const bx = p.x, bz = p.z, [stat, dyn] = this.segments();
    for (let it = 0; it < 3; it++) {
      let hit = false;
      for (const s of stat) hit = pushOut(p, PLAYER.radius, s) || hit;
      for (const s of dyn) hit = pushOut(p, PLAYER.radius, s) || hit;
      if (!hit) break;
    }
    const px = p.x - bx, pz = p.z - bz, pl = Math.hypot(px, pz);
    if (pl > 1e-5 && (px * c.nx + pz * c.nz) / pl > 0.5) { c.nx = px / pl; c.nz = pz / pl; }
    else if (pl < 1e-5) { p.x += c.nx * 0.04; p.z += c.nz * 0.04; } // (no wall pushed: lean back)
    // over the edge: a roof behind the wall within reach of the hands
    const d = PLAYER.radius + SPIDER.probe + 0.25, ix = p.x - c.nx * d, iz = p.z - c.nz * d;
    const r = R.under(ix, iz, p.y, SPIDER.reach);
    if (up > 0 && r && r.y > p.y - 0.3) {
      p.set(ix, r.y, iz); this.climb = null; this.vy = 0; this.fall = null;
      this.onMantle?.();
      return true;
    }
    // past the side of the building: back
    if (this.roofAhead(p.x, p.z, -c.nx, -c.nz) <= p.y) { p.x = x0; p.z = z0; }
    if (this.roofAhead(p.x, p.z, -c.nx, -c.nz) <= p.y) { this.letGo(); return false; } // (nothing left to hold)
    // down at the foot of the wall: standing
    const g = this.groundAt(p.x, p.z, p.y);
    if (p.y <= g) { p.y = g; if (up <= 0) this.climb = null; }
    this.vy = 0; this.fall = null; this.flying = false; this.crouched = false; this.sprinting = false;
    return true;
  }

  /** On a web that stuck at `a` (a Vector3) on a face with normal `n` (#600): the strand pulls you towards it, you swing. */
  attach(a, n, shot = null) {
    if (!this.canClimb) return false;
    const h = Math.hypot(n?.x ?? 0, n?.z ?? 0), wall = h > 0.7; // (a façade, not a roof's top / the ground)
    const eye = this.pos.clone(); eye.y += PLAYER.eye;
    const v = this.swing ? this.swing.v.clone() : new THREE.Vector3(this.fling?.x ?? 0, this.vy, this.fling?.z ?? 0);
    this.climb = null; this.swim = null; // (#1943: a strand pulls a swimmer out of the water)
    this.swing = { a: a.clone(), nx: wall ? n.x / h : 0, nz: wall ? n.z / h : 0, len: eye.distanceTo(a), t: 0, shot,
      v };
    this.fling = null; this.fall = null; this.crouched = false;
    return true;
  }

  /** Off the strand: the speed it had goes on (`fling`) until the landing (#600). */
  release() {
    const s = this.swing;
    if (!s) return;
    this.swing = null;
    this.vy = s.v.y;
    this.fling = { x: s.v.x, z: s.v.z };
  }

  /** One frame on a strand (#600): pulled towards the anchor (reeled in, gravity swings you under it), the walls hold
   * you; there (or into a façade) = on the wall when it can be climbed, else let go. False when it let go. */
  swingStep(dt, pressed) {
    const s = this.swing, p = this.pos, v = s.v, S = SPIDER.swing;
    s.t += dt;
    if (pressed || !this.canClimb || s.t > S.max) { this.release(); return false; }
    const eye = new THREE.Vector3(p.x, p.y + PLAYER.eye, p.z);
    const d = s.a.clone().sub(eye), dist = d.length();
    if (dist < S.arrive) return this.arrive();
    // held back (a canopy over the head, a wall in the way) and getting no closer: let go
    if (dist < (s.best ?? Infinity) - 0.05) { s.best = dist; s.stall = 0; } else if ((s.stall = (s.stall ?? 0) + dt) > S.stall) { this.release(); return false; }
    d.divideScalar(dist);
    v.addScaledVector(d, S.pull * dt); v.y -= GRAVITY * S.gravity * dt;
    if (v.length() > S.speed) v.setLength(S.speed);
    // the strand: never longer than it was, reeled in; at its length the outward speed goes (the swing)
    s.len = Math.max(S.arrive * 0.5, Math.min(s.len, dist) - S.reel * dt);
    const next = eye.clone().addScaledVector(v, dt), r = next.clone().sub(s.a), rl = r.length();
    if (rl > s.len) {
      r.divideScalar(rl);
      const out = v.dot(r); if (out > 0) v.addScaledVector(r, -out);
    }
    // across, in small steps against the walls (as when walking / flying)
    const mx = v.x * dt, mz = v.z * dt, steps = Math.max(1, Math.ceil(Math.hypot(mx, mz) / 0.05));
    let wallN = null;
    for (let i = 0; i < steps; i++) {
      const [stat, dyn] = this.segments();
      const px0 = p.x, pz0 = p.z;
      p.x += mx / steps; p.z += mz / steps;
      const bx = p.x, bz = p.z;
      for (let it = 0; it < 3; it++) {
        let hit = false;
        for (const sg of stat) hit = pushOut(p, PLAYER.radius, sg) || hit;
        for (const sg of dyn) hit = pushOut(p, PLAYER.radius, sg) || hit;
        if (!hit) break;
      }
      const px = p.x - bx, pz = p.z - bz, pl = Math.hypot(px, pz);
      if (pl > 1e-5) wallN = { nx: px / pl, nz: pz / pl };
      const R = this.world.roofs;
      if (this.aloft && R) { // a roof's edge / a canopy in the way of the body
        const y0 = p.y + PLAYER.stepUp, y1 = p.y + PLAYER.headroom;
        if (R.blocks(p.x, p.z, y0, y1)) { if (!R.blocks(p.x, pz0, y0, y1)) p.z = pz0; else if (!R.blocks(px0, p.z, y0, y1)) p.x = px0; else { p.x = px0; p.z = pz0; } }
      }
    }
    if (wallN) {
      const into = -(v.x * wallN.nx + v.z * wallN.nz);
      if (into > 0) { // into a wall: the wall takes that speed; up the anchor's own façade on to it, onto another one to climb
        const own = s.nx * wallN.nx + s.nz * wallN.nz > 0.7;
        if (!own && this.roofAhead(p.x, p.z, -wallN.nx, -wallN.nz) > p.y + SPIDER.minWall) return this.grab(wallN);
        v.x += wallN.nx * into; v.z += wallN.nz * into;
      }
    }
    // up / down: the ground, a roof's top, a canopy over the head
    const y0 = p.y;
    p.y += v.y * dt;
    const g = this.groundAt(p.x, p.z, Math.max(y0, p.y));
    if (p.y <= g) { p.y = g; v.y = Math.max(0, v.y); }
    const top = (this.world.roofs?.above(p.x, p.z, y0 + PLAYER.stepUp) ?? Infinity) - PLAYER.headroom;
    if (p.y > top) { p.y = Math.max(Math.min(y0, top), g); v.y = Math.min(0, v.y); }
    this.vy = 0; this.fall = null; this.flying = false; this.sprinting = false;
    return true;
  }

  /** At the anchor (#600): on the façade when it is one to climb, else let go (and drop, the speed mostly gone). */
  arrive() {
    const s = this.swing, p = this.pos;
    if (s.nx || s.nz) {
      const r = PLAYER.radius + 0.01, x = s.a.x + s.nx * r, z = s.a.z + s.nz * r, y = Math.max(s.a.y - PLAYER.eye, this.groundAt(x, z, s.a.y));
      if (this.roofAhead(x, z, -s.nx, -s.nz) > y + 0.3) { p.set(x, y, z); return this.grab({ nx: s.nx, nz: s.nz }); }
    }
    s.v.multiplyScalar(0.25);
    this.release();
    return false;
  }

  /** Onto a façade (walking into it, or off a strand, #597 / #600). */
  grab(n) {
    this.swing = null; this.fling = null;
    this.climb = { nx: n.nx, nz: n.nz }; this.vy = 0; this.fall = null; this.crouched = false; this.sprinting = false;
    this.onGrab?.();
    return true;
  }

  /** Query the existing support/collision context at an arbitrary feet position, without moving the player. */
  bikeClear(p, radius = PLAYER.radius, ignored = []) {
    const old = this.pos.clone(), own = this.riding?.bike, oldQuery = own?.selfQuery; this.pos.copy(p);
    if (own) own.selfQuery = true;
    try {
      return Number.isFinite(p.y) && this.isFree(p.x, p.z, this.level, radius - PLAYER.radius + .02, ignored)
        && this.roomToStand() && !this.blockedByStair(p.x, p.z, p.y)
        && (this.world.roofs?.above(p.x, p.z, p.y + PLAYER.stepUp) ?? Infinity) >= p.y + PLAYER.headroom;
    } finally { this.pos.copy(old); if (own) own.selfQuery = oldQuery; }
  }

  /** Bicycle support only: ordinary walking ground and its step-up rules remain unchanged. */
  bikeGround(x, z, feet) {
    const g = this.groundAt(x, z, feet), curb = bicycleCurbY(x, z, groundY);
    return curb <= feet + PLAYER.stepUp && curb >= g ? curb : g;
  }

  /** Two wheel contacts determine the actual model pitch. A clipped pitch leaves one wheel unsupported
   * at a cliff rather than pulling the other wheel through its landing. */
  bikeSupport(p, yaw) {
    const C = BICYCLE, dx = Math.cos(yaw), dz = -Math.sin(yaw);
    let low=-C.maxTilt,high=C.maxTilt,best=null;
    // Bisection also handles a tread edge: the wheel can pivot around its nosing without
    // an unstable fixed-point iteration alternating between the upper and lower tread.
    for(let i=0;i<14;i++) {
      const pitch=(low+high)/2;
      const wheels=[],heights=[];
      for(const t of [C.wheelRear,C.wheelFront]) {
        let height=-Infinity,ground=-Infinity;
        // Contact the round tyre, including its approach to a nosing; point-only bottom contacts
        // would let a wheel cut through the riser or pitch its frame into the upper tread.
        const centre=t*Math.cos(pitch)-C.wheelRadius*Math.sin(pitch);
        for(let j=0;j<=C.contactSamples;j++) {
          const offset=C.wheelRadius*(2*j/C.contactSamples-1),x=p.x+dx*(centre+offset),z=p.z+dz*(centre+offset);
          const g=this.bikeGround(x,z,p.y+C.wheelRadius+Math.abs(t*Math.sin(pitch)));
          if(!Number.isFinite(g))continue;
          ground=Math.max(ground,g);
          height=Math.max(height,g+Math.sqrt(Math.max(0,C.wheelRadius*C.wheelRadius-offset*offset))-t*Math.sin(pitch)-C.wheelRadius*Math.cos(pitch));
        }
        wheels.push(ground);heights.push(height);
      }
      if(!heights.every(Number.isFinite))return null;
      let y=Math.max(...heights);
      // A nosing can support the raised frame between the wheels. Keep it above that surface
      // during the pivot as well, rather than interpolating the body through the upper tread.
      for(let j=0;j<=C.samples;j++) {
        const t=C.rear+(C.front-C.rear)*j/C.samples;
        const g=this.bikeGround(p.x+dx*t*Math.cos(pitch),p.z+dz*t*Math.cos(pitch),p.y+Math.abs(t*Math.sin(pitch))+C.frameClearance);
        if(Number.isFinite(g))y=Math.max(y,g-t*Math.sin(pitch)-C.frameClearance);
      }
      if(!best||y<best.y)best={y,pitch,wheels};
      const residual=heights[1]-heights[0];
      if(Math.abs(residual)<1e-8)break;
      if(residual>0)low=pitch;else high=pitch;
    }
    return best;
  }

  /** Full capsule follows the tilted frame; a stair nosing may fit below its actual raised frame,
   * but no wall, leaf, headroom or high riser can be waived. */
  bikeHull(p, yaw, ignored = [], support = this.bikeSupport(p,yaw)) {
    if (!support) return false;
    const C = BICYCLE, dx = Math.cos(yaw), dz = -Math.sin(yaw), pitch = support.pitch;
    for (let i = 0; i <= C.samples; i++) {
      const t = C.rear + (C.front-C.rear)*i/C.samples;
      const q = new THREE.Vector3(p.x+dx*t*Math.cos(pitch),p.y+t*Math.sin(pitch),p.z+dz*t*Math.cos(pitch));
      const g = this.bikeGround(q.x,q.z,q.y);
      if (!Number.isFinite(g) || g > q.y+C.frameClearance || !this.bikeClear(q,C.radius,ignored)) return false;
      // Pitch projects the full-height frame/handlebar ahead of the old ground capsule. Check
      // that overhang at conservative body height too; wheelbase-only yaw tests miss it.
      const overhang=-Math.sin(pitch)*C.height;
      if(Math.abs(overhang)>1e-9) {
        q.x+=dx*overhang;q.z+=dz*overhang;
        if(!this.bikeClear(q,C.radius,ignored))return false;
      }
    }
    return true;
  }

  bikeRiseAllowed(previous, next) {
    return !!previous && !!next && next.wheels.every((g,i) => g-previous.wheels[i] <= BICYCLE.maxRise+1e-6);
  }

  bikePath(a,b,yaw,ignored=[]) {
    const n=Math.max(1,Math.ceil(a.distanceTo(b)/BICYCLE.step));let previous=this.bikeSupport(a,yaw);
    for(let i=0;i<=n;i++) {
      const p=a.clone().lerp(b,i/n),support=this.bikeSupport(p,yaw);
      if(!this.bikeRiseAllowed(previous,support) || previous.y-support.y>BICYCLE.maxDrop)return false;
      p.y=support.y;if(!this.bikeHull(p,yaw,ignored,support))return false;previous=support;
    }
    return true;
  }

  mountBicycle(bike) {
    if (this.riding || this.flying || this.climb || this.swing || this.swim || this.fall || !bike || bike.taken || this.pos.distanceTo(bike.position) > BICYCLE.mountReach) return false;
    if (bike.cageDoor && (bike.cageDoor.target === 0 || (bike.cageDoor.angle ?? 0) < 0.2)) return false;
    const standing = this.pos.clone();
    if (!this.bikeClear(standing) || Math.abs(this.groundAt(standing.x, standing.z, standing.y) - standing.y) > .02) return false;
    bike.ridden = true; bike.selfQuery = true; // omit only this bicycle's own body during its mounting query
    try {
    let chosen = null, bestDist = Infinity;
    const dir = bike.extractDir ?? new THREE.Vector3(-Math.cos(bike.yaw), 0, Math.sin(bike.yaw));
    const ignored = bike.atSource ? [...bike.rackSegments, ...(bike.cageDoor?.segment ? [bike.cageDoor.segment] : [])] : []; // ONLY the initial extraction, never later riding
    for (let d = (bike.extractDir ? 0.6 : 0); d <= BICYCLE.extract; d += BICYCLE.extractStep) {
      const p = bike.position.clone().addScaledVector(dir, d);
      p.y = this.groundAt(p.x, p.z, standing.y);
      const support=this.bikeSupport(p,bike.yaw);if(!support)continue;p.y=support.y;
      if (!this.bikeClear(p) || !this.bikeHull(p, bike.yaw, [], support) || !this.bikePath(bike.position, p, bike.yaw, ignored)) continue;
      const n = Math.max(1, Math.ceil(standing.distanceTo(p) / BICYCLE.step)); let safe = true;
      for (let i = 0; i <= n; i++) { const q = standing.clone().lerp(p, i / n); q.y = this.groundAt(q.x, q.z, standing.y); if (!this.bikeClear(q, PLAYER.radius, ignored)) { safe = false; break; } }
      if (safe) {
        if (bike.extractDir) {
          const dist = standing.distanceTo(p);
          if (dist < bestDist) { bestDist = dist; chosen = p; }
        } else { chosen = p; break; }
      }
    }
    if (!chosen) { bike.ridden = false; return false; }
    this.riding = { bike, speed: 0, groundVy: 0, lastStanding: standing, yaw: bike.yaw, pitch: this.bikeSupport(chosen,bike.yaw).pitch };
    bike.atSource = false; bike.pick.visible = false;
    this.pos.copy(chosen); this.vy = 0; this.crouch = this.crouched = this.kneel = false;
    this.camera.rotation.set(bike.cameraPitch ?? BICYCLE.pitch, bike.yaw - Math.PI / 2, 0, 'YXZ'); // (#2229: an e-scooter's rider stands: its own eye / pitch)
    this.keys.clear(); this.analog.x = this.analog.y = 0;
    this.bikePose(); stowBicycleHand(); return true;
    } finally { bike.selfQuery = false; if (this.riding?.bike !== bike) bike.ridden = false; }
  }

  bikeStanding() {
    const r = this.riding; if (!r) return this.pos.clone();
    if (this.fall || r.airborne) return null;
    const C = BICYCLE, dx = Math.cos(r.yaw), dz = -Math.sin(r.yaw);
    for (const d of C.stand) for (const sign of [1, -1]) {
      const q = this.pos.clone().add(new THREE.Vector3(-dz * d * sign, 0, dx * d * sign));
      q.y = this.groundAt(q.x, q.z, this.pos.y);
      if (!Number.isFinite(q.y) || Math.abs(q.y - this.pos.y) > C.standDrop || !this.bikeClear(q)) continue;
      const n = Math.ceil(d / C.step); let safe = true;
      for (let i = 0; i <= n; i++) { const p = this.pos.clone().lerp(q, i / n); p.y = this.groundAt(p.x, p.z, this.pos.y); if (!this.bikeClear(p)) { safe = false; break; } }
      if (safe) return q;
    }
    return null;
  }

  bicycleSavePlace() {
    if (!this.riding) return this.pos.clone();
    const q = this.bikeStanding(); if (q) return q;
    const last = this.riding.lastStanding;
    return this.bikeClear(last) && Math.abs(this.groundAt(last.x, last.z, last.y) - last.y) < .02 ? last.clone() : null;
  }

  /** `force` (#3593): somebody else has it: off also where there is no free side. */
  dismountBicycle(force = false) {
    if (!this.riding || this.riding.airborne || this.fall) return false; // #1856: no lastStanding teleport during a crest flight
    const q = this.bikeStanding() ?? this.bicycleSavePlace() ?? (force ? this.riding.lastStanding.clone() : null); if (!q) return false;
    const bike = this.riding.bike; bike.ridden = false; bike.pick.visible = true; this.riding = null;
    this.pos.copy(q); this.vy = 0; this.fall = null; this.keys.clear(); this.analog.x = this.analog.y = 0;
    this.eyeY = q.y + PLAYER.eye; this.camera.position.set(q.x, this.eyeY, q.z);
    this.camera.rotation.x = 0;
    if (bike.restoreOnDismount) bike.restore();
    restoreBicycleHand(); return true;
  }

  /** #3474: blocked at `speed` m/s along `yaw`: a crash when it is a wall (a kerb, stairs, a slope or the edge of the map is not) and fast
   * enough straight into it. Puts the rider's feet beside the bicycle, which stays; onCrash gets { from, lie, yaw }. */
  bikeCrash(speed, yaw) {
    const r = this.riding, now = performance.now();
    if (!r || !this.onCrash || r.airborne || this.fall || !(speed >= RIDE_CRASH.speed) || now < (this.crashFree ?? 0) || atEdge(this.pos.x, this.pos.z, WALK.bikeEdge)) return false;
    const from = this.pos.clone(), q = from.clone(), dx = Math.cos(yaw), dz = -Math.sin(yaw), C = BICYCLE;
    const open = (x, z) => this.bikeClear(q.set(x, from.y, z), C.radius);
    if (wallSpeed(speed, from.x + dx * C.front, from.z + dz * C.front, yaw, open) < RIDE_CRASH.speed) return false;
    return this.landCrash(yaw, speed);
  }

  // #3594: the room has already applied the life cost to both participants.
  // A pedestrian falls away from the approaching rider. In a tight space stay
  // on the current support instead of skipping an accepted fall.
  landCrash(yaw, speed, impact = null) {
    const from = this.pos.clone(), q = from.clone(), bike = this.riding?.bike;
    const spot = landing(from.x, from.z, yaw, (x, z) => { const y = this.groundAt(x, z, from.y); return Number.isFinite(y) && Math.abs(y - from.y) <= RIDE_CRASH.land.level && this.bikeClear(q.set(x, y, z)) ? y : null; })
      ?? (impact ? { x: from.x, y: from.y, z: from.z, lie: yaw + Math.PI } : null);
    if (!spot) return false;
    if (bike) { bike.ridden = false; bike.pick.visible = true; this.riding = null; }
    this.pos.set(spot.x, spot.y, spot.z); this.vy = 0; this.fall = null; this.keys.clear(); this.analog.x = this.analog.y = 0;
    this.eyeY = spot.y + PLAYER.eye;
    if (bike?.restoreOnDismount) bike.restore();
    if (bike) restoreBicycleHand();
    this.onCrash({ from, lie: spot.lie, yaw, speed, impact }); return true;
  }

  bikePose() {
    const r = this.riding, b = r.bike, pitch = r.pitch ?? 0, back = b.cameraBack ?? BICYCLE.cameraBack;
    const ride = r.ride ??= newBikeRide();
    b.place(this.pos, r.yaw, pitch, ride); // #2148: the own bike's wheels, crank and fork turn too (ride.wheel / crank / steer)
    this.eyeY = this.pos.y + (b.eye ?? BICYCLE.eye); // (#2229: an e-scooter's standing rider: its own eye, camera offset and pitch)
    this.camera.position.set(this.pos.x - Math.cos(r.yaw) * back, this.eyeY, this.pos.z + Math.sin(r.yaw) * back);
    this.camera.rotation.set((b.cameraPitch ?? BICYCLE.pitch) + pitch, r.yaw - Math.PI / 2, ride.roll * BIKE_RIDE.cameraRoll, 'YXZ'); // (cameraRoll 0: off)
  }

  /** #1304: the bicycle cannot climb ground steeper than `WALK.maxSlope` (it stops; riding down such a slope is allowed, so a bank still leads
   * into the river). True when the move a -> b goes uphill onto too-steep ground. Not on decks / indoors (`tooSteep`). */
  bikeSteepUp(a, b) {
    return tooSteep(b.x, b.z, WALK.maxSlope, b.y) && surfaceY(b.x, b.z, b.y) > surfaceY(a.x, a.z, a.y) + 1e-4;
  }

  /** #1304: the bicycle in the river: the same splash as on foot (`splashCheck`: message, safe from falls), then the bike is set on the
   * bank pointing away from the water (the first free heading of a few tried), else the rider is put off beside it. True when it happened. */
  bikeSplash() {
    const r = this.riding, from = { x: this.pos.x, z: this.pos.z };
    if (!r || !this.splashCheck()) return false;
    const y0 = Math.atan2(-(this.pos.z - from.z), this.pos.x - from.x);
    for (const o of [0, 0.6, -0.6, 1.2, -1.2, Math.PI / 2, -Math.PI / 2, Math.PI]) {
      const yaw = y0 + o, s = this.bikeSupport(this.pos, yaw);
      if (s && this.bikeHull(new THREE.Vector3(this.pos.x, s.y, this.pos.z), yaw, [], s)) { this.pos.y = s.y; r.yaw = yaw; r.pitch = s.pitch; r.airborne = false; r.speed=0; r.groundVy=0; return true; }
    }
    this.dismountBicycle(); // (no room for the bike on that spot: the rider stands, the bike beside)
    return true;
  }

  /** The outer wall of the walkable area: `onEdge` at most once per 20 s when within `margin` of it (#1236; #1719: also for the bicycle, which stops
   * about a metre short of the edge, hence its wider margin). */
  edgeNotice(margin) {
    if (!atEdge(this.pos.x, this.pos.z, margin)) return;
    const now = performance.now(); if (now - (this.edgeAt ?? -1e9) > 20000) { this.edgeAt = now; this.onEdge?.(); }
  }

  bikeStep(dt) {
    dt = Math.max(0, Math.min(BICYCLE.maxDt, Number.isFinite(dt) ? dt : 0));
    const r = this.riding, C = BICYCLE, k = this.keys;
    if (dt === 0) { this.bikePose(); return; }
    const side = (k.has('KeyA') || k.has('ArrowLeft') ? 1 : 0) - (k.has('KeyD') || k.has('ArrowRight') ? 1 : 0) || -this.analog.x;
    const fwd = (k.has('KeyW') || k.has('ArrowUp') ? 1 : 0) - (k.has('KeyS') || k.has('ArrowDown') ? 1 : 0) || this.analog.y;
    const desired = this.camera.rotation.y + Math.PI / 2 + side * C.turn * dt;
    const rawAngle = Math.atan2(Math.sin(desired - r.yaw), Math.cos(desired - r.yaw)), angle = Math.abs(rawAngle) < 1e-9 ? 0 : rawAngle;
    const oldSpeed = r.speed ?? 0, P = r.bike?.motionProfile?.() ?? C; // #2229: an e-scooter's motor, cap and take-off (scootermotion.js)
    r.speed = bicycleSpeed(oldSpeed, fwd, r.pitch ?? 0, !!r.airborne, dt, P);
    const travel = (oldSpeed + r.speed) * .5 * dt;
    const n = Math.max(1, Math.ceil((Math.abs(travel) + Math.abs(angle) * (Math.max(-C.rear, C.front) + C.radius+C.height*Math.abs(Math.sin(r.pitch??0)))) / (P.step ?? C.step))); // (#2229: a tuned scooter's coarser travel step)
    let previous=this.bikeSupport(this.pos,r.yaw), travelled = 0;
    for (let i = 0; i < n; i++) {
      const h=dt/n;
      let yaw=r.yaw+angle/n, p=this.pos.clone().add(new THREE.Vector3(Math.cos(yaw)*travel/n,0,-Math.sin(yaw)*travel/n));
      let support=p.equals(this.pos)&&yaw===r.yaw?previous:this.bikeSupport(p,yaw);
      // Check each wheel's rise: averaging the two contacts would incorrectly halve a stair riser.
      const fits=(q,w,s)=>this.bikeRiseAllowed(previous,s) && !this.bikeSteepUp(this.pos,q) && this.bikeHull(new THREE.Vector3(q.x,Math.max(q.y,s?.y??q.y),q.z),w,[],s);
      if(!fits(p,yaw,support)) {
        // A blocked forward move must not swallow the steering (#1178): try the turn on the spot,
        // and keep the old heading only when the turn itself would hit something.
        if(travel>0&&this.bikeCrash(r.speed||oldSpeed,yaw))return; // #3474
        p=this.pos.clone(); r.speed=0; r.groundVy=0;
        const turned=yaw!==r.yaw&&travel!==0?this.bikeSupport(p,yaw):null;
        if(turned&&fits(p,yaw,turned))support=turned;else {yaw=r.yaw;support=previous;}
      }
      if(!support)continue;
      const groundVy = (support.y - this.pos.y) / h;
      const launch = !r.airborne && !this.fall && !p.equals(this.pos)
        ? bicycleTakeoff(r.speed, r.groundVy ?? 0, groundVy, h, this.pos.y + (r.groundVy ?? 0) * h - C.motion.gravity * h * h - support.y, P.motion) : 0;
      const falling = !!this.fall || !!r.airborne || launch > 0 || this.pos.y-support.y>C.maxDrop;
      let vy=launch || this.vy, y=support.y;
      if(falling) { vy-=C.motion.gravity*h;y=Math.max(support.y,this.pos.y+vy*h); }
      let airborne = y > support.y + 1e-6;
      const targetPitch = airborne ? Math.atan2(vy, Math.max(.1, Math.abs(r.speed))) : support.pitch;
      let nextPitch = airborne ? THREE.MathUtils.lerp(r.pitch ?? support.pitch, THREE.MathUtils.clamp(targetPitch,-C.maxTilt,C.maxTilt),Math.min(1,C.motion.airPitch*h)) : support.pitch;
      // Sweep vertical motion too: a large fall never skips a thin leaf or a low ceiling.
      const steps=Math.max(1,Math.ceil((Math.abs(y-this.pos.y)+Math.abs(nextPitch-(r.pitch??previous.pitch))*C.height)/C.step));let clear=true;
      for(let j=1;j<=steps;j++) { const q=this.pos.clone().lerp(new THREE.Vector3(p.x,y,p.z),j/steps);if(!this.bikeHull(q,r.yaw+(yaw-r.yaw)*j/steps,[],{...support,pitch:THREE.MathUtils.lerp(r.pitch??previous.pitch,nextPitch,j/steps)})){clear=false;break;} }
      if(!clear) {
        this.vy=0;r.speed=0;
        // #1948: the air pitch can put the nose or tail into rising ground just above the landing; the fall could then never finish
        // (no speed, no turn, no dismount while airborne). Within the ordinary no-fall drop, settle on the wheels' own contact pose instead.
        if(!(airborne||falling) || this.pos.y-support.y>C.maxDrop || !this.bikeHull(new THREE.Vector3(p.x,support.y,p.z),yaw,[],support))continue;
        y=support.y;vy=0;airborne=false;nextPitch=support.pitch;
      }
      if(falling && (airborne || this.fall)) {
        const f=(this.fall??={top:this.pos.y,gap:0});f.top=Math.max(f.top,this.pos.y);f.gap=Math.max(f.gap,this.pos.y-support.y);
      }
      travelled += Math.hypot(p.x - this.pos.x, p.z - this.pos.z); // #2230: accepted moves only, before any river rescue
      this.pos.set(p.x,y,p.z);previous=support;r.yaw=yaw;r.pitch=nextPitch;this.vy=airborne?vy:0;r.airborne=airborne;r.groundVy=airborne?0:groundVy;r.clear=airborne?y-support.y:0; // (#2229: clear of the ground, the scooter's jumps)
      if(this.fall&&!r.airborne) {const f=this.fall;this.fall=null;this.vy=0;if(f.gap>0 && f.top>this.pos.y)this.onLand?.(f.top-this.pos.y,f.gap);if(this.riding!==r)return;}
    }
    if (!r.bike?.isScooter) this.onCycleTravel?.(travelled, dt); // #2230: this bicycle path alone; no other riding mode (#2229: an e-scooter counts its own metres in main.js scooterFrame)
    this.bikeSplash(); // #1304: into the river
    this.edgeNotice(WALK.bikeEdge); // #1719: the bicycle stops ~1 m short of the edge, so a wider margin than on foot
    this.camera.rotation.y = r.yaw - Math.PI / 2; this.sprinting = false; this.jumpPress = false; this.crouch = this.crouched = false;
    { const ride = r.ride ??= newBikeRide(), dy = Math.atan2(Math.sin(r.yaw - (r.lastYaw ?? r.yaw)), Math.cos(r.yaw - (r.lastYaw ?? r.yaw))); r.lastYaw = r.yaw; stepBikeRide(ride, dt, r.speed, dy / dt, r.pitch ?? 0); } // #2148: wheels / crank / fork of the own bike
    this.bikePose();
  }

  update(dt) {
    if (this.riding) { this.bikeStep(dt); return; }
    if (this.unstick(dt)) return; // pushed out of a piece of furniture / the car first (#314)
    const k = this.keys;
    // ← → turn (useful when the touchpad is disabled while typing), ↑ ↓ walk
    const turn = (k.has('ArrowLeft') ? 1 : 0) - (k.has('ArrowRight') ? 1 : 0);
    if (turn) this.camera.rotation.y += turn * PLAYER.turnSpeed * dt;
    const keyFwd = (k.has('KeyW') || k.has('ArrowUp') ? 1 : 0) - (k.has('KeyS') || k.has('ArrowDown') ? 1 : 0);
    const keySide = (k.has('KeyD') ? 1 : 0) - (k.has('KeyA') ? 1 : 0);
    const fwd = keyFwd || this.analog.y;
    const side = keySide || this.analog.x;
    // analog stick: speed follows how far it's pushed; Shift or the stick pushed all the way out
    // uses the existing sprint input; #1832 increases only its outdoor pace
    const amount = keyFwd || keySide ? 1 : Math.min(1, Math.hypot(this.analog.x, this.analog.y));
    const wantsRun = k.has('ShiftLeft') || k.has('ShiftRight') || (!keyFwd && !keySide && amount > PLAYER.sprintStick);
    // Space / the touch jump button pressed this frame (#600): a jump, letting go of the wall / the strand
    const pressed = (k.has('Space') && !this.spaceDown) || this.jumpPress;
    this.spaceDown = k.has('Space'); this.jumpPress = false;
    if (this.swing && this.swingStep(dt, pressed)) { this.settleEye(dt); return; } // on a strand (#600)
    if (this.climb && this.climbStep(dt, fwd, side, pressed)) { this.settleEye(dt); return; } // on a wall (#597)
    if (this.swim && this.swimStep(dt, fwd, side, amount, pressed)) { this.settleEye(dt); return; } // in the river (#1943): no sprint or crouch; the jump input is a swim stroke (#1951)
    // crouch (#70): down at once, up only where there is head room (under the stair there may be none)
    // the jetpack (#359): its thrust first (Space / ⬆; C / Ctrl / ⬇ down faster); off the ground it flies
    // (#1783: worn indoors it is just a backpack: `lift` gives 0 there and the walking physics stay; `jetOn` still blocks the jump)
    const jetOn = this.jet?.worn ? this.jet : null, jet = jetOn && this.outdoors ? jetOn : null;
    const g0 = jetOn ? this.groundAt(this.pos.x, this.pos.z, this.pos.y) : 0;
    const lift = jetOn ? jetOn.lift(dt, this.pos.y <= g0 + 0.02) : 0;
    this.flying = !!jet && (this.pos.y > g0 + 0.02 || lift > GRAVITY);
    const thin = jet ? jetThin(this.pos.y - g0) : null; // thinner air higher up (#1282)
    this.crouched = !this.flying && (this.crouch || this.kneel || (this.crouched && !this.roomToStand()));
    this.sprinting = wantsRun && !this.crouched && (keyFwd || keySide || amount > 0);
    const speed = (this.sprinting ? this.runSpeed : PLAYER.walk * amount) * (this.crouched ? PLAYER.crouchSpeed : 1) * (this.boost ?? 1); // boost: Kaffeturbo (#217)

    const yaw = this.camera.rotation.y;
    const fx = -Math.sin(yaw), fz = -Math.cos(yaw);
    // right vector = (cos yaw, -sin yaw) in (x, z)
    let mx = fx * fwd + Math.cos(yaw) * side;
    let mz = fz * fwd - Math.sin(yaw) * side;
    const m = Math.hypot(mx, mz);
    if (m > 0) { mx = (mx / m) * speed * dt; mz = (mz / m) * speed * dt; }
    const x0 = this.pos.x, z0 = this.pos.z;
    if (this.flying) { // flying across (#359): towards JETPACK.speed in the steered direction, with some inertia
      const v = JETPACK.speed * (thin?.speed ?? 1) * Math.min(1, keyFwd || keySide ? 1 : amount), k = Math.min(1, JETPACK.accel * (thin?.speed ?? 1) * dt);
      const tx = m > 0 ? (mx / (Math.hypot(mx, mz) || 1)) * v : 0, tz = m > 0 ? (mz / (Math.hypot(mx, mz) || 1)) * v : 0;
      this.jv.x += (tx - this.jv.x) * k; this.jv.z += (tz - this.jv.z) * k;
      mx = this.jv.x * dt; mz = this.jv.z * dt;
    } else if (this.fling) { // the speed kept off a strand, in the air (#600): on top of the steering, the air slows it
      const k = Math.max(0, 1 - SPIDER.swing.fling * dt);
      this.fling.x *= k; this.fling.z *= k;
      mx += this.fling.x * dt; mz += this.fling.z * dt;
    }

    this.slideStep(dt, mx, mz); mx += this.slideD.x; mz += this.slideD.z; // #1281: ground too steep to climb: no way up, and a slide down
    // move in small sub-steps so fast movement can't tunnel through thin walls
    const steps = Math.max(1, Math.ceil(Math.hypot(mx, mz) / 0.05));
    const [stat, dyn] = this.segments();
    let wallN = null; // the way the last wall pushed back (a façade to climb, #597)
    for (let i = 0; i < steps; i++) {
      const prev = this.pos.clone();
      this.pos.x += mx / steps;
      this.pos.z += mz / steps;
      const bx = this.pos.x, bz = this.pos.z;
      for (let it = 0; it < 3; it++) {
        let hit = false;
        for (const s of stat) hit = pushOut(this.pos, PLAYER.radius, s) || hit;
        for (const s of dyn) hit = pushOut(this.pos, PLAYER.radius, s) || hit;
        if (!hit) break;
      }
      const px = this.pos.x - bx, pz = this.pos.z - bz, pl = Math.hypot(px, pz);
      if (pl > 1e-5) wallN = { nx: px / pl, nz: pz / pl };
      if (this.blockedByStair(this.pos.x, this.pos.z, this.pos.y) || this.blockedByBridgeFill(this.pos.x, this.pos.z, this.pos.y)) {
        // slide: try each axis separately
        const tryX = new THREE.Vector3(this.pos.x, prev.y, prev.z);
        const tryZ = new THREE.Vector3(prev.x, prev.y, this.pos.z);
        if (!this.blockedByStair(tryX.x, tryX.z, prev.y) && !this.blockedByBridgeFill(tryX.x, tryX.z, prev.y)) this.pos.copy(tryX);
        else if (!this.blockedByStair(tryZ.x, tryZ.z, prev.y) && !this.blockedByBridgeFill(tryZ.x, tryZ.z, prev.y)) this.pos.copy(tryZ);
        else this.pos.copy(prev);
      }
      if (this.sliding && surfaceY(this.pos.x, this.pos.z, this.pos.y) > surfaceY(prev.x, prev.z, prev.y) + 1e-4) { this.pos.x = prev.x; this.pos.z = prev.z; } // #1281: no height gained on ground too steep to climb (along the contour is fine)
      if (jet && this.aloft && this.world.roofs) { // flying into a roof's edge / a canopy: in the way of the body (#359)
        const R = this.world.roofs, y0 = prev.y + PLAYER.stepUp, y1 = prev.y + PLAYER.headroom;
        if (R.blocks(this.pos.x, this.pos.z, y0, y1)) {
          if (!R.blocks(this.pos.x, prev.z, y0, y1)) this.pos.z = prev.z;
          else if (!R.blocks(prev.x, this.pos.z, y0, y1)) this.pos.x = prev.x;
          else { this.pos.x = prev.x; this.pos.z = prev.z; }
        }
      }
      if (this.world.balloon?.active) basketCollide(this.world.balloon.pos, this.pos, prev, PLAYER.radius); // the basket's rim (#1646)
      const g = this.groundAt(this.pos.x, this.pos.z, this.pos.y);
      if (g >= this.pos.y) { this.pos.y = g; this.vy = 0; }
    }

    if (!this.flying && !this.aloft && !this.inFootprint() && !this.unit && !this.inPlayroom) { // #1236: landed inside a far building / its closed courtyard: out onto the street
      const out = buildingRescue(this.pos.x, this.pos.z);
      if (out && this.pos.y <= groundY(this.pos.x, this.pos.z) + 0.05) { this.pos.set(out.x, groundY(out.x, out.z), out.z); this.vy = 0; this.fall = null; this.fling = null; this.slideV = 0; this.sliding = false; this.slideDir = null; this.onWaterRescue?.('building'); }
      this.edgeNotice(); // the outer wall: say so once in a while
    }
    if (this.flying) { this.jv.x = (this.pos.x - x0) / dt; this.jv.z = (this.pos.z - z0) / dt; } // (a wall takes the speed)

    // the Spider-Man suit (#597): walking (or falling) into the façade of a building taller than you holds you on it
    // (or flung into it off a strand, #600)
    const flungIn = wallN && this.fling ? -(this.fling.x * wallN.nx + this.fling.z * wallN.nz) > 1 : false;
    if (wallN && ((fwd > 0.3 && -(fx * wallN.nx + fz * wallN.nz) > 0.5) || flungIn) && this.canClimb
      && this.roofAhead(this.pos.x, this.pos.z, -wallN.nx, -wallN.nz) > this.pos.y + SPIDER.minWall) {
      this.grab(wallN);
      this.settleEye(dt);
      return;
    }
    if (wallN && this.fling) { const into = -(this.fling.x * wallN.nx + this.fling.z * wallN.nz); if (into > 0) { this.fling.x += wallN.nx * into; this.fling.z += wallN.nz * into; } }

    // the jump (#600, #636): Space / the touch button, standing on something, without the jetpack, not in the stairwell / the
    // lift and with room to stand. The suit: SPIDER.jump (2.5 m); without it PLAYER.jump (~1 m, clears the entrance hedge).
    // The ceiling stops it (`ceilingAt`), so indoors the suit's jump is no higher than the room allows.
    if (pressed && !jetOn && !this.fall && !this.inCore && !this.kneel && this.roomToStand()
      && this.pos.y <= this.groundAt(this.pos.x, this.pos.z, this.pos.y) + 0.02) {
      const suit = !!this.suit?.worn;
      this.vy = suit ? SPIDER.jump : PLAYER.jump; this.crouched = false;
      this.fall = { top: this.pos.y, gap: 0, jump: true, from: this.pos.y, low: !suit }; // (a jump is no drop: see the landing)
      this.onJump?.(suit);
    }

    // gravity (and the jetpack's thrust, #359)
    const g = this.groundAt(this.pos.x, this.pos.z, this.pos.y);
    let impact = 0;
    if ((this.sliding || this.slideV > 0) && !this.flying && lift <= GRAVITY && this.vy <= 0 && this.pos.y > g && this.pos.y - g < 0.4) { this.pos.y = g; this.vy = 0; this.fall = null; } // #1281: a slide follows the ground (no little falls down the slope)
    if (this.pos.y > g || lift > GRAVITY || this.vy > 0) {
      const f = (this.fall ??= { top: this.pos.y, gap: 0 }); // falls (#361)
      f.top = Math.max(f.top, this.pos.y); f.gap = Math.max(f.gap, this.pos.y - g);
      const y0 = this.pos.y;
      this.vy += (lift * (thin?.climb ?? 1) - GRAVITY * (thin?.gravity ?? 1)) * dt;
      if (jet) {
        if (lift > 0) this.vy = Math.min(this.vy, JETPACK.climb * thin.climb);
        else if (lift < 0) this.vy = Math.max(this.vy, Math.min(-JETPACK.sink, this.vy - lift * dt)); // (no faster than `sink` by the push)
      }
      this.pos.y = Math.max(g, this.pos.y + this.vy * dt);
      if (jet || this.vy > 0) { // the ceiling, and a canopy / roof over the head on the way up (a jump too, #600)
        const top = Math.min(jet ? JETPACK.ceiling : Infinity, (jet ? Math.min(this.world.roofs?.above(this.pos.x, this.pos.z, y0 + PLAYER.stepUp) ?? Infinity, this.deckCeil(this.pos.x, this.pos.z, y0)) : this.ceilingAt(this.pos.x, this.pos.z, y0)) - PLAYER.headroom);
        if (this.pos.y > top) { this.pos.y = Math.max(Math.min(y0, top), g); this.vy = Math.min(0, this.vy); }
      }
      if (this.pos.y === g) { impact = -this.vy; this.vy = 0; }
      // #1857: only the actual upward jetpack physics displacement, after ceilings.
      // Ground steps, lift snaps, spawn/rescue and other position changes never reach this hook.
      if (jet && this.flying && this.vy > 0 && this.pos.y > y0) this.onJetRise?.(this.pos.y - y0);
    }
    if (this.swimCheck()) { this.world.core?.snap(this); this.settleEye(dt); return; } // #1281, #1943: into the river: swimming (before a landing counts as a fall)
    if (this.fall && this.pos.y <= g) { // landed: with the jetpack on, as hard as the speed it came down at (a soft landing on thrust)
      const f = this.fall; this.fall = null; this.fling = null;
      this.onLand?.(jet ? Math.max(0, impact) ** 2 / (2 * GRAVITY) : f.low ? Math.max(0, f.from - this.pos.y) : f.top - this.pos.y, f.gap); // (an ordinary jump counts from where it left the ground, #636)
    }
    if (this.fling && this.pos.y <= g && this.vy <= 0) this.fling = null; // (let go standing: no sliding on)

    this.world.core?.snap(this); // riding the lift (#415)
    this.settleEye(dt);
  }

  /** #1281: on ground steeper than `WALK.maxSlope` the walker cannot climb (the uphill part of the step is dropped) and slides down the fall
   * line, easing up to `WALK.slideSpeed`; stops once the ground eases below `maxSlope * slideOut`. Not flying, on a roof / deck / stairs, in the
   * lift or indoors. Sets `slideD` (the displacement to add this frame). */
  slideStep(dt, mx, mz) {
    const p = this.pos, d = this.slideD ??= { x: 0, z: 0 };
    d.x = d.z = 0;
    const out = (p.z > 60 || upstreamRiverZone(p.x, p.z)) && !this.swim && !this.inPlayroom && !this.flying && !this.aloft && !this.inCore && !this.unit && !this.climb && !this.swing && !this.inFootprint();
    const sl = out && p.y <= surfaceY(p.x, p.z, p.y) + 0.25 ? // (feet on the ground: a downhill step leaves them a hair above it, which is no fall)
       slideAt(p.x, p.z, p.y, this.sliding) : null;
    this.sliding = !!sl;
    if (!sl) { // off the slope: the slide runs out over a few tenths of a second (no sudden stop)
      if (this.slideV > 0 && this.slideDir && out) { this.slideV = Math.max(0, this.slideV - WALK.slideAccel * 2 * dt); d.x = this.slideDir.dx * this.slideV * dt; d.z = this.slideDir.dz * this.slideV * dt; } else this.slideV = 0;
      return;
    }
    this.slideDir = sl;
    this.slideV = Math.min(WALK.slideSpeed, (this.slideV ?? 0) + WALK.slideAccel * dt);
    const up = -(mx * sl.dx + mz * sl.dz); // the step's uphill part (the slide's direction is downhill)
    if (up > 0) { d.x += sl.dx * up; d.z += sl.dz * up; }
    d.x += sl.dx * this.slideV * dt; d.z += sl.dz * this.slideV * dt;
  }

  /** #1281: are the feet under the river's surface (walked, slid, fallen or flown in)? Flying over the water does not count. Standing dry it
   * remembers the spot (`lastDry`, the fallback bank). `swimmer` (#1943): water under a deck counts too (`swimWater`). */
  underWater(swimmer = false) {
    const p = this.pos;
    if ((p.z <= 60 && !upstreamRiverZone(p.x, p.z)) || this.inPlayroom || this.aloft || this.inCore || this.unit || this.inFootprint()) return false;
    if (!(p.y < waterYAt(p.x, p.z) - WALK.waterDepth) || !(inWater(p.x, p.z, p.y) || (swimmer && swimWater(p.x, p.z)))) {
      if (!this.sliding && p.y <= surfaceY(p.x, p.z, p.y) + 0.05) { const d = this.lastDry ??= { x: p.x, z: p.z }; d.x = p.x; d.z = p.z; } // (the fallback bank)
      return false;
    }
    return true;
  }

  /** #1281: back on the nearest bank (`splashBank`, else the last dry spot), standing still and safe from fall damage for `WALK.splashSafe` s.
   * The bicycle's rule (`bikeSplash`) and a swimmer's last resort (#1943). True when it happened. */
  waterRescue() {
    const p = this.pos, at = { x: p.x, z: p.z }, back = splashBank(p.x, p.z, p.y) ?? this.lastDry;
    if (!back) return false;
    this.pos.set(back.x, surfaceY(back.x, back.z, p.y), back.z);
    this.vy = 0; this.fall = null; this.fling = null; this.jv.x = this.jv.z = 0; this.slideV = 0; this.sliding = false; this.swim = null;
    this.safeUntil = performance.now() + WALK.splashSafe * 1000;
    this.onWaterRescue?.('water', at);
    return true;
  }

  /** #1281: the bicycle in the river: a splash, and back on the bank (`waterRescue`). On foot the visitor swims instead (#1943, `swimCheck`). */
  splashCheck() { return this.underWater() && this.waterRescue(); }

  /** #1943: on foot with the feet under the river's surface: swimming starts (no rescue, and the fall that ended in the water does not
   * count: no `onLand`, so no fall damage). True when it started. */
  swimCheck() {
    if (this.swim || !this.underWater(true)) return false;
    const p = this.pos;
    this.swim = { t: 0, stuck: 0, depth: 0, dive: false, moving: false, exit: null, kick: kickState(), kicks: 0 };
    p.y = swimBedY(p.x, p.z);
    this.vy = 0; this.fall = null; this.fling = null; this.jv.x = this.jv.z = 0; this.slideV = 0; this.sliding = false; this.slideDir = null;
    this.flying = false; this.crouched = false; this.sprinting = false;
    this.onSwim?.(true, { x: p.x, z: p.z });
    return true;
  }

  /** #1943: one frame in the river. The feet follow the bed (the body is drawn floating, avatar.js; the eye floats at the surface,
   * `settleEye`), the stroke goes where the ordinary movement input points at SWIM.speed and the current carries the swimmer downstream
   * (swim.js). The water's edge holds the swimmer in; swimming into it with a walkable bank spot within SWIM.exitReach helps them up there
   * (the banks are too steep to walk), and SWIM.rescueAfter s against an edge with no way up ends in the old rescue. The jetpack's thrust
   * lifts out of the water. No sprint here; #1944: `crouch` (wanted) held dives (`swim.dive`, `swim.depth`, swim.js `diveStep`): the
   * same strokes and current under the surface, the eye down to SWIM.dive.eyeOverBed over the bed.
   * #1951: `pressed` (the jump input, pressed this frame) is one swim stroke the way the eye looks (`swim.kick`, swim.js `kickStart` /
   * `kickStep` / `kickDepth`; `swim.kicks` counts them, `onSwimKick(under)` says so): a fading push on top of the ordinary stroke, with its
   * vertical part under the surface only. It counts as a stroke everywhere (`swim.moving`, `swimV.sx, sy, sz`: the air, the fish, the bank).
   * With the jetpack worn the jump input is its thrust instead. False when the swim ended this frame and the ordinary update should go on. */
  swimStep(dt, fwd, side, amount, pressed = false) {
    const s = this.swim, p = this.pos;
    const wasUnder = this.diving; // #2230: both ends of the interval must actually be below the surface
    this.vy = 0; this.fall = null; this.fling = null; this.flying = false; this.crouched = false; this.sprinting = false; this.sliding = false; this.slideV = 0;
    s.t += dt;
    // #1944: crouch held = dive (down to the bed at SWIM.dive.rate), released = up again; climbing out always surfaces
    s.dive = this.crouch && !s.exit;
    const jet = this.jet?.worn && this.outdoors ? this.jet : null, yaw = this.camera.rotation.y;
    s.kick ??= kickState();
    if (s.exit) s.kick.on = false; // (climbing out ends a stroke)
    else if (pressed && !jet && kickStart(s.kick, yaw, this.camera.rotation.x, this.diving)) { s.kicks = (s.kicks ?? 0) + 1; this.onSwimKick?.(this.diving); }
    const kv = kickStep(s.kick, dt, this.kickV ??= {}), kicking = Math.hypot(kv.x, kv.y, kv.z) > 0;
    s.depth = kickDepth(s.depth, s.dive, kv.y, waterYAt(p.x, p.z) - p.y, dt); // (without a stroke: `diveStep`)
    if (s.exit) { // up the bank to the dry spot
      const dx = s.exit.x - p.x, dz = s.exit.z - p.z, d = Math.hypot(dx, dz), step = SWIM.climbSpeed * dt;
      if (d <= step) { p.set(s.exit.x, surfaceY(s.exit.x, s.exit.z, p.y), s.exit.z); this.swim = null; this.safeUntil = performance.now() + WALK.splashSafe * 1000; this.onSwim?.(false, { x: p.x, z: p.z }); return true; }
      p.x += dx / d * step; p.z += dz / d * step; p.y = swimBedY(p.x, p.z);
      return true;
    }
    if (jet && jet.lift(dt, true) > GRAVITY) { // the jetpack lifts out of the water: the ordinary update flies on from the surface
      p.y = waterYAt(p.x, p.z) - WALK.waterDepth + 0.02; this.vy = 1; this.swim = null; this.onSwim?.(false, { x: p.x, z: p.z });
      return false;
    }
    if (!swimWater(p.x, p.z)) { this.swim = null; p.y = Math.max(p.y, surfaceY(p.x, p.z, p.y)); return false; } // (moved out of the water by something else)
    const ix = -Math.sin(yaw) * fwd + Math.cos(yaw) * side, iz = -Math.cos(yaw) * fwd - Math.sin(yaw) * side, input = Math.hypot(ix, iz) > 0 && amount > 0;
    const v = swimVelocity(ix, iz, input ? amount : 0, riverAt(p.x, p.z), this.swimV ??= {});
    v.sx += kv.x; v.sz += kv.z; v.x += kv.x; v.z += kv.z; v.sy = kv.y; // #1951: the stroke's push is part of the swimmer's own stroke
    const pushing = input || kicking;
    s.moving = pushing;
    const n = Math.max(1, Math.ceil(Math.hypot(v.x, v.z) * dt / 0.05)), h = dt / n;
    const [stat, dyn] = this.segments(); // (the perimeter wall, the bridge piers, fences: as when walking)
    let blocked = false, bx = 0, bz = 0, travelled = 0;
    for (let i = 0; i < n; i++) {
      const push = () => { for (let it = 0; it < 3; it++) { let hit = false; for (const w of stat) hit = pushOut(p, PLAYER.radius, w) || hit; for (const w of dyn) hit = pushOut(p, PLAYER.radius, w) || hit; if (!hit) break; } };
      // the current first: against a bank (a bend) it turns towards the centre line instead of pushing the swimmer ashore
      let x0 = p.x, z0 = p.z;
      p.x += v.cx * h; p.z += v.cz * h; push();
      if (!swimWater(p.x, p.z)) {
        const r = riverAt(x0, z0), d = Math.hypot(r.x - x0, r.z - z0) || 1, c = Math.hypot(v.cx, v.cz) * h;
        p.x = x0 + (r.x - x0) / d * c; p.z = z0 + (r.z - z0) / d * c; push();
        if (!swimWater(p.x, p.z)) { p.x = x0; p.z = z0; }
      }
      if (!pushing) continue;
      x0 = p.x; z0 = p.z;
      p.x += v.sx * h; p.z += v.sz * h; push();
      if (!swimWater(p.x, p.z)) {
        blocked = true; bx = p.x; bz = p.z; // the water's edge: along it where one axis is still water
        if (swimWater(p.x, z0)) p.z = z0; else if (swimWater(x0, p.z)) p.x = x0; else { p.x = x0; p.z = z0; }
      }
      // #2230: x0/z0 are AFTER current drift; count only the accepted own stroke, bounded by its intended length.
      travelled += Math.min(Math.hypot(p.x - x0, p.z - z0), Math.hypot(v.sx, v.sz) * h);
    }
    p.y = swimBedY(p.x, p.z);
    s.depth = diveStep(s.depth, s.dive, waterYAt(p.x, p.z) - p.y, 0); // (#1944: the bed where the stroke ended limits the depth)
    this.onSwimTravel?.(travelled, dt, wasUnder && this.diving); // #2230: before a climb or rescue can change the position
    let bank = null;
    if (blocked && pushing) { // a walkable spot on the bank just ahead, reached through no wall
      bank = splashBank(bx, bz, p.y, SWIM.exitReach);
      if (bank && farWalls(p.x, p.z, p.y).some((w) => crosses(p.x, p.z, bank.x, bank.z, w))) bank = null;
    }
    const what = exitDecision(s, { blocked, pushing, bank, dt });
    if (what === 'climb') s.exit = bank;
    else if (what === 'rescue' && this.waterRescue()) this.onSwim?.(false, { x: p.x, z: p.z }); // (`waterRescue` says so itself: onWaterRescue)
    this.edgeNotice();
    return true;
  }

  /** The camera to the feet + the eye height (smoothed over stair steps). */
  settleEye(dt) {
    const s = this.swim, target = s && !s.exit ? waterYAt(this.pos.x, this.pos.z) + swimEye(s.t, s.depth) // #1943: floating, the eyes just above the surface
      : this.pos.y + (this.crouched ? PLAYER.crouchEye : PLAYER.eye);
    this.eyeY += (target - this.eyeY) * Math.min(1, dt * 14);
    this.camera.position.set(this.pos.x, this.eyeY, this.pos.z);
  }
}
