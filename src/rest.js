import * as THREE from 'three';
import { REST } from './config.js';

// Sitting down and lying down (#71/#72). Furniture builders put `userData.rest = { kind, name, verb,
// spots }` on a piece (spots in its local frame: x, y = seat/mattress height, z, optional dir = the way
// the face / the feet point, default local +z). furniture.js turns them into world-space E targets.
// While resting the visitor cannot walk; the camera moves smoothly to the spot, looking can turn
// within REST limits, and E again stands up where you were standing before. Optional local `look`
// aims a spot's initial seated view at a world point; spots without it keep the default level gaze.
// `follow` marks a moving spot whose updated eye position the camera must track after the entry glide.

/** Body root sent for a seat or bed, in web metres. */
export function restAnchor(spot, lie, tall) {
  const y = spot.pos.y - (lie ? REST.lieEye : REST.sitEye);
  // lying: the centre line sits at the spot's `bodyY` (under the duvet, #1234), else a little over the surface
  const root = lie ? (spot.bodyY ?? y + REST.avatarLieClearance * tall) - REST.avatarLieHip * tall : y - REST.avatarSeat * tall;
  // lying: the spot is the head's place; the hips lie that far towards the feet (#1275), along the way the spot faces
  const back = lie ? REST.avatarLieTorso * Math.cos(REST.avatarLieTilt) * tall : 0;
  return [spot.pos.x - Math.sin(spot.yaw) * back, root, spot.pos.z - Math.cos(spot.yaw) * back];
}

/** World-space rest target for a furniture piece (called by buildFurniture). */
export function restTarget(obj, item, levelFloor) {
  const R = obj.userData.rest, yaw = obj.rotation.y, c = Math.cos(yaw), s = Math.sin(yaw);
  const toWorld = (lx, lz) => [c * lx + s * lz, -s * lx + c * lz];
  const spots = R.spots.map((p) => {
    const [ox, oz] = toWorld(p.x, p.z), [dx, dz] = toWorld(...(p.dir ?? [0, 1]));
    return {
      ...p,
      kind: p.kind ?? R.kind, // a spot can differ from the piece (sitting up in a bed)
      pos: new THREE.Vector3(item.x + ox, levelFloor + p.y + ((p.kind ?? R.kind) === 'lie' ? REST.lieEye : REST.sitEye), item.z + oz),
      // `aim` (local x, z[, y]): where to look to pick this spot, when it is not the spot itself (sitting up in a bed, #213;
      // the front of the cushion box, #445)
      aimPos: p.aim ? new THREE.Vector3(item.x + toWorld(p.aim[0], p.aim[1])[0], levelFloor + (p.aim[2] ?? p.y), item.z + toWorld(p.aim[0], p.aim[1])[1]) : null,
      lookPos: p.look ? new THREE.Vector3(item.x + toWorld(p.look[0], p.look[1])[0], levelFloor + (p.look[2] ?? p.y), item.z + toWorld(p.look[0], p.look[1])[1]) : null,
      // `body` (local y): where a lying figure's centre line lies, under the cover (#1234); else just above the surface
      bodyY: p.body === undefined ? null : levelFloor + p.body,
      yaw: Math.atan2(-dx, -dz), // camera yaw facing that way
    };
  });
  return { kind: 'rest', rest: R.kind, name: R.name, verbText: R.verb, pickable: obj, spots, level: item.level,
    get verb() { return this.verbText; },
    get blocked() { return spots.every((sp) => sp.taken?.()); }, blockedText: R.blockedText ?? 'Upptaget' }; // every spot taken (#445: the cushion box's lid open)
}

/** The same target after its piece changed shape where it stands: new spots, still taken by whoever had them (by number). */
export function reseat(object, target, taken = target.spots.map((s) => s.taken), level = target.level) {
  object.rotation.reorder('YXZ'); // (restTarget reads rotation.y; XYZ folds a saved half-turn into X and Z)
  const { x, y, z } = object.position, placed = restTarget(object, { x, z, level }, y);
  placed.spots.forEach((s, i) => { const by = taken[i] ?? taken.at(-1); if (by) s.taken = by; });
  target.spots.splice(0, target.spots.length, ...placed.spots);
}

/** The spot a look ray points at (nearest to the ray), skipping ones the cat sits on (or someone else, `taken`, #438). */
export function chooseSpot(target, ray, catPos) {
  let best = null, bestD = Infinity;
  for (const sp of target.spots) {
    if (sp.taken?.()) continue;
    if (catPos && Math.hypot(catPos.x - sp.pos.x, catPos.z - sp.pos.z) < 0.35 && Math.abs(catPos.y - (sp.pos.y - 0.6)) < 0.6) continue;
    const d = ray.distanceSqToPoint(sp.aimPos ?? sp.pos);
    if (d < bestD) { bestD = d; best = sp; }
  }
  return best;
}

/** Resting state machine (one at a time). */
export class Rest {
  constructor(camera) {
    // scale (#1137): the standing eye height's share of the adult 1.62 m (main.js, the chosen avatar height)
    // closedFit (#2269): the seat under a low roof set for the avatar's height (remote-pose.js closedSeatFit, main.js); the eye follows its head
    Object.assign(this, { camera, spot: null, target: null, t: 0, from: null, standing: null, scale: 1, closedFit: null });
  }

  /** The camera's place on `spot` (#1137): a seated eye REST.sitEye over the seat shrinks with a smaller body; lying
   * keeps the head on the mattress. */
  eyeAt(spot) {
    const p = spot.pos.clone();
    if (spot.gymPose) return p; // the apparatus solves the scaled support/grip frame
    if (spot.kind !== 'lie') p.y -= REST.sitEye * (1 - this.scale);
    const f = spot.closed && spot.kind === 'sit' ? this.closedFit : null; // #2269: lowered and reclined under the car's roof
    if (f) { p.y -= f.eyeDown; p.x += Math.sin(spot.yaw) * f.eyeBack; p.z += Math.cos(spot.yaw) * f.eyeBack; }
    return p;
  }

  get active() { return this.spot !== null; }
  get kind() { return this.spot?.kind ?? null; }

  /** Sit / lie down at `spot` of `target`; `stand` = where to get up again (player feet pos + yaw). */
  begin(target, spot, stand) {
    const cam = this.camera;
    this.target = target;
    this.spot = spot;
    this.followYaw=spot.yaw;
    this.standing = stand;
    this.t = 0;
    this.from = { pos: cam.position.clone(), yaw: cam.rotation.y, pitch: cam.rotation.x };
    const lim = REST[spot.kind];
    const look = spot.lookPos, eye = this.eyeAt(spot), dx = look?.x - eye.x, dz = look?.z - eye.z;
    this.to = { yaw: look ? Math.atan2(-dx, -dz) : spot.yaw,
      pitch: spot.kind === 'lie' ? lim.startPitch : look ? Math.atan2(look.y - eye.y, Math.hypot(dx, dz)) : 0 };
    this.onBegin?.(target,spot);
  }

  end() {
    const s = this.standing;
    this.spot = this.target = null;
    return s;
  }

  update(dt) {
    if (!this.active) return;
    // Only explicitly moving seats follow the spot after the usual entry glide.
    if (this.t >= 1) { if(this.spot.followHeading){const d=this.spot.yaw-this.followYaw;this.camera.rotation.y+=Math.atan2(Math.sin(d),Math.cos(d));this.followYaw=this.spot.yaw;} if (this.spot.follow) this.camera.position.copy(this.eyeAt(this.spot)); return; }
    this.t = Math.min(1, this.t + dt / REST.move);
    const e = this.t * this.t * (3 - 2 * this.t), cam = this.camera;
    cam.position.lerpVectors(this.from.pos, this.eyeAt(this.spot), e);
    let dy = this.to.yaw - this.from.yaw;
    dy = Math.atan2(Math.sin(dy), Math.cos(dy)); // the short way round
    cam.rotation.y = this.from.yaw + dy * e;
    cam.rotation.x = this.from.pitch + (this.to.pitch - this.from.pitch) * e;
  }

  /** Clamp a look while resting (yaw within ± of the seat's direction, pitch within its range). */
  clampLook(cam) {
    if (!this.active || this.t < 1) return;
    const lim = REST[this.spot.kind];
    let d = cam.rotation.y - this.spot.yaw;
    d = Math.atan2(Math.sin(d), Math.cos(d));
    cam.rotation.y = this.spot.yaw + THREE.MathUtils.clamp(d, -lim.yaw, lim.yaw);
    cam.rotation.x = THREE.MathUtils.clamp(cam.rotation.x, lim.pitch[0], lim.pitch[1]);
  }
}
