// #2823: verify hand-contract.json is current and that the exact Unreal Blueprint math for reach, pet, rub/wet,
// two-arm cat hug, bicycle handlebar grip and avatar look matches the live src/hand.js Hand class to < 0.02 cm.
//   node --test tools/unreal-engine/tests/hand-contract.test.mjs
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { test } from 'node:test';

const contract = JSON.parse(fs.readFileSync(new URL('../hand-contract.json', import.meta.url), 'utf8'));
const avatarLooks = JSON.parse(fs.readFileSync(new URL('../avatar-looks.json', import.meta.url), 'utf8'));
const K = contract.constants;

// Pure vector math identical to Unreal Blueprint KismetMathLibrary operations.
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const mul = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const vlen = (a) => Math.hypot(a[0], a[1], a[2]);
const norm = (a) => { const l = vlen(a); return l > 1e-12 ? mul(a, 1 / l) : [0, 0, 0]; };
const lerp = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const UP = [0, 0, 1];

// Unreal rotator (Roll, Pitch, Yaw in deg) -> forward/right/up world axes (KismetMathLibrary::GetAxes).
// Note UE FRotator convention: +Yaw rotates +X toward +Y (clockwise from above), +Pitch pitches +X toward +Z (up).
function ueRotAxes({ roll, pitch, yaw }) {
  const cy = Math.cos(yaw * Math.PI / 180), sy = Math.sin(yaw * Math.PI / 180);
  const cp = Math.cos(pitch * Math.PI / 180), sp = Math.sin(pitch * Math.PI / 180);
  const cr = Math.cos(roll * Math.PI / 180), sr = Math.sin(roll * Math.PI / 180);
  return {
    x: [cp * cy, cp * sy, sp],
    y: [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp],
    z: [-cr * sp * cy - sr * sy, -cr * sp * sy + sr * cy, cr * cp],
  };
}
function worldToCam(p, camLoc, camAxes) {
  const d = sub(p, camLoc);
  return [dot(d, camAxes.x), dot(d, camAxes.y), dot(d, camAxes.z)];
}
function dirToCam(v, camAxes) {
  return [dot(v, camAxes.x), dot(v, camAxes.y), dot(v, camAxes.z)];
}

function mirrorPart(part) {
  return {
    location: [part.location[0], -part.location[1], part.location[2]],
    axes: {
      x: [-part.axes.x[0], part.axes.x[1], -part.axes.x[2]],
      y: [part.axes.y[0], -part.axes.y[1], part.axes.y[2]],
      z: [part.axes.z[0], -part.axes.z[1], part.axes.z[2]],
    },
    scale: [-part.scale[0], part.scale[1], part.scale[2]],
  };
}

/** Exact Blueprint implementation of Hand.pose(at, mode, side) in Unreal camera space (cm). */
function uePose(atCam, mode, mirrored = false) {
  const at = mirrored ? [atCam[0], -atCam[1], atCam[2]] : atCam;
  const dir = norm(sub(at, K.shoulder));
  let yAxis = dir;
  let xAxis = norm(cross(dir, UP));
  let zAxis = cross(xAxis, yAxis);
  if (mode === 'pet') {
    const oldX = xAxis, oldZ = zAxis;
    xAxis = mul(oldZ, -1);
    zAxis = oldX;
  } else if (mode === 'palm') { // #3233: roll the palm up (Z +90 deg), then pitch it by palmPitch round the new thumb axis
    const S = K.suit, c = Math.cos(S.palmPitch), s = Math.sin(S.palmPitch), oldX = xAxis, oldY = yAxis, oldZ = zAxis;
    xAxis = sub(mul(oldZ, c), mul(oldY, s));
    yAxis = add(mul(oldZ, s), mul(oldY, c));
    zAxis = mul(oldX, -1);
  } else if (mode === 'wall') { // #3233: the palm flat on the wall, its fixed basis
    xAxis = K.suit.wallX; yAxis = K.suit.wallY; zAxis = K.suit.wallZ;
  }
  const c = mode === 'grip' ? K.contacts.grip : mode === 'reach' ? K.contacts.reach : K.contacts.palm;
  const handLoc = sub(at, add(add(mul(xAxis, c[0]), mul(yAxis, c[1])), mul(zAxis, c[2])));
  const cuffLoc = sub(handLoc, mul(yAxis, K.cuffCm));
  const armVec = sub(cuffLoc, K.shoulder);
  const armLen = vlen(armVec);
  const armY = norm(armVec);
  const armX = norm(cross(armY, UP));
  const armZ = cross(armX, armY);
  const armScaleY = Math.max(K.armMinScale, armLen / 100 - K.armShorten);

  let hand = { location: handLoc, axes: { x: xAxis, y: yAxis, z: zAxis }, scale: [1, 1, 1] };
  let cuff = { location: cuffLoc, axes: { x: xAxis, y: yAxis, z: zAxis }, scale: [1, 1, 1] };
  let arm = { location: K.shoulder, axes: { x: armX, y: armY, z: armZ }, scale: [1, armScaleY, 1] };
  if (mirrored) {
    hand = mirrorPart(hand);
    cuff = mirrorPart(cuff);
    arm = mirrorPart(arm);
  }
  return { hand, cuff, arm };
}

/** Exact Blueprint implementation of Hand.bikeArms(bike) in Unreal camera space (cm). */
function ueBikeSide(bikeLoc, bikeRot, camLoc, camRot, sign) {
  const bAxes = ueRotAxes(bikeRot);
  const cAxes = ueRotAxes(camRot);
  const [gx, gy, gz] = K.bikeGrip;
  const worldAt = add(bikeLoc, add(add(mul(bAxes.x, gx), mul(bAxes.y, sign * gy)), mul(bAxes.z, gz)));
  let at = worldToCam(worldAt, camLoc, cAxes);
  let fwd = dirToCam(bAxes.x, cAxes);
  let inward = dirToCam(mul(bAxes.y, -sign), cAxes);
  const mirrored = sign < 0;
  if (mirrored) {
    at = [at[0], -at[1], at[2]];
    fwd = [fwd[0], -fwd[1], fwd[2]];
    inward = [inward[0], -inward[1], inward[2]];
  }
  const zAxis = norm(inward);
  const yAxis = norm(sub(fwd, mul(zAxis, dot(fwd, zAxis))));
  const xAxis = norm(cross(yAxis, zAxis));
  const c = K.contacts.grip;
  const handLoc = sub(at, add(add(mul(xAxis, c[0]), mul(yAxis, c[1])), mul(zAxis, c[2])));
  const cuffLoc = sub(handLoc, mul(yAxis, K.cuffCm));
  const armVec = sub(cuffLoc, K.shoulder);
  const armLen = vlen(armVec);
  const armY = norm(armVec);
  const armX = norm(cross(armY, UP));
  const armZ = cross(armX, armY);
  const armScaleY = Math.max(K.armMinScale, armLen / 100 - K.armShorten);

  let hand = { location: handLoc, axes: { x: xAxis, y: yAxis, z: zAxis }, scale: [1, 1, 1] };
  let cuff = { location: cuffLoc, axes: { x: xAxis, y: yAxis, z: zAxis }, scale: [1, 1, 1] };
  let arm = { location: K.shoulder, axes: { x: armX, y: armY, z: armZ }, scale: [1, armScaleY, 1] };
  if (mirrored) {
    hand = mirrorPart(hand);
    cuff = mirrorPart(cuff);
    arm = mirrorPart(arm);
  }
  return { hand, cuff, arm };
}

function assertSideClose(got, want, label) {
  for (const part of ['hand', 'cuff', 'arm']) {
    assert.ok(dist(got[part].location, want[part].location) < 0.02,
      `${label}.${part} location ${got[part].location} != ${want[part].location}`);
    assert.ok(dist(got[part].scale, want[part].scale) < 0.002,
      `${label}.${part} scale ${got[part].scale} != ${want[part].scale}`);
    for (const ax of ['x', 'y', 'z']) {
      assert.ok(dist(got[part].axes[ax], want[part].axes[ax]) < 0.002,
        `${label}.${part}.axes.${ax} ${got[part].axes[ax]} != ${want[part].axes[ax]}`);
    }
  }
}

/** Exact Blueprint look-code parser for BPC_LundenHand (reads skin, top, sleeves, ring, metal, bracelet, watch). */
function ueParseLook(code) {
  if (!code) {
    return {
      skinIndex: -1, topIndex: -1,
      skinHex: contract.colours.defaults.skinHex,
      sleeveHex: contract.colours.defaults.sleeveHex,
      glowScale: 1, sleeved: true, ring: 0, metal: 0, bracelet: 0, watch: 0,
    };
  }
  // Split digits prefix and tagged extension
  const m = /^([0-9]+)([a-z].*)?$/.exec(code);
  assert.ok(m, `expected valid code ${code}`);
  const digits = m[1], ext = m[2] ?? '';
  const tags = {};
  for (const [, t, v] of ext.matchAll(/([a-z])([0-9]{1,3})/g)) tags[t] = Number(v);
  const skinDigit = Number(digits[0]);
  const topDigit = Number(digits[1]);
  const sleeves = Number(digits[6]);
  const u = tags.u;
  const uPack = avatarLooks.choiceRule.uPack;
  const skinExt = u !== undefined ? Math.floor(u / uPack) : 0;
  const uTop = u !== undefined ? u % uPack : -1;
  const skinIndex = skinExt > 0 ? avatarLooks.choiceRule.skinOld - 1 + skinExt : skinDigit;
  const topIndex = uTop >= 0 ? uTop : topDigit;
  const ring = tags.i ?? 0;
  const z = tags.z ?? 0;
  const metal = z % 4;
  const bracelet = Math.floor(z / 4) % 7;
  const watch = Math.floor(z / 28);
  const skinEntry = contract.colours.palettes.skin[skinIndex];
  const topEntry = contract.colours.palettes.top[topIndex];
  return {
    skinIndex, topIndex,
    skinHex: skinEntry.hex,
    sleeveHex: topEntry.hex,
    glowScale: skinEntry.glowScale,
    sleeved: sleeves > 0,
    ring, metal, bracelet, watch,
  };
}

test('hand-contract.json is up to date with src/hand.js and src/config.js', () => {
  execFileSync(process.execPath, [new URL('../hand-contract.mjs', import.meta.url).pathname, '--check'], { stdio: 'pipe' });
});

test('reach motion in Unreal matches src/hand.js Hand.reach + Hand.update', () => {
  for (const fx of contract.fixtures.reach) {
    let d = sub(fx.targetCamCm, K.rest);
    if (vlen(d) > K.reachCm) d = mul(norm(d), K.reachCm);
    const reachTo = add(K.rest, d);
    const reachT = Math.min(1, fx.t / K.reachTime);
    const k = Math.sin(Math.PI * reachT);
    const at = lerp(K.low, reachTo, k);
    const spread = Math.min(1, k * 1.6);
    assert.ok(Math.abs(spread - fx.spread) < 1e-3, `${fx.name} spread ${spread} != ${fx.spread}`);
    const got = uePose(at, 'reach', false);
    assertSideClose(got, fx.right, `reach:${fx.name}`);
  }
});

test('pet motion in Unreal matches src/hand.js Hand.pose(pet)', () => {
  for (const fx of contract.fixtures.pet) {
    const got = uePose(fx.targetCamCm, 'pet', false);
    assertSideClose(got, fx.right, `pet:${fx.name}`);
  }
});

test('wash/dry rub motion in Unreal matches src/hand.js Hand.rub for both arms', () => {
  const R = K.rub;
  for (const fx of contract.fixtures.rub) {
    let at = [...fx.targetCamCm];
    if (vlen(at) > R.reachCm) at = mul(norm(at), R.reachCm);
    const ahead = Math.max(R.aheadMinCm, at[0]);
    const up = Math.min(R.aboveMaxCm, Math.max(at[2], -R.belowRatio * ahead));
    const side = clamp(at[1], -R.sideRatio * ahead, R.sideRatio * ahead);
    const clamped = [ahead, side, up];
    const t = fx.elapsed;
    const rem = fx.duration - fx.elapsed;
    const ease = Math.min(1, t / R.ease, rem / R.ease);
    const wx = Math.sin(t * R.wobble[0][1]) * R.wobble[0][0];
    const wy = Math.cos(t * R.wobble[1][1]) * R.wobble[1][0];
    const wz = Math.sin(t * R.wobble[2][1]) * R.wobble[2][0];
    const wob = [-wz, wx, wy];
    const rightTarget = add(add(clamped, R.rightOffset), wob);
    const leftTarget = sub(add(clamped, R.leftOffset), wob);
    const rightAt = lerp(K.low, rightTarget, ease);
    // Note: Hand.rub lerps in the mirrored left frame: low.lerp(mirror(leftTarget), ease)
    // In unmirrored camera space that equals mirror(low).lerp(leftTarget, ease)!
    const lowLeft = [K.low[0], -K.low[1], K.low[2]];
    const leftAt = lerp(lowLeft, leftTarget, ease);
    assertSideClose(uePose(rightAt, 'pet', false), fx.right, `rub-right:${fx.name}`);
    assertSideClose(uePose(leftAt, 'reach', true), fx.left, `rub-left:${fx.name}`);
  }
});

test('two-arm indoor cat hug in Unreal matches src/hand.js Hand hug pose', () => {
  const fx = contract.fixtures.hug;
  assertSideClose(uePose(fx.rightAt, 'hug', false), fx.right, 'hug-right');
  assertSideClose(uePose(fx.leftAt, 'hug', true), fx.left, 'hug-left');
});

test('bicycle handlebar grip in Unreal matches src/hand.js Hand.bikeArms for both arms', () => {
  for (const fx of contract.fixtures.bike) {
    const right = ueBikeSide(fx.bikeLocationCm, fx.bikeRotationDeg, fx.camLocationCm, fx.camRotationDeg, +1);
    const left = ueBikeSide(fx.bikeLocationCm, fx.bikeRotationDeg, fx.camLocationCm, fx.camRotationDeg, -1);
    assertSideClose(right, fx.right, `bike-right:${fx.name}`);
    assertSideClose(left, fx.left, `bike-left:${fx.name}`);
  }
});

test('avatar look decoding for first-person hand matches src/hand.js handLook and avatar-looks.json', () => {
  for (const fx of contract.fixtures.looks) {
    const got = ueParseLook(fx.code);
    assert.deepEqual(got, {
      skinIndex: fx.skinIndex,
      topIndex: fx.topIndex,
      skinHex: fx.skinHex,
      sleeveHex: fx.sleeveHex,
      glowScale: fx.glowScale,
      sleeved: fx.sleeved,
      ring: fx.ring,
      metal: fx.metal,
      bracelet: fx.bracelet,
      watch: fx.watch,
    }, `look:${fx.name}`);
  }
});

test('ring transforms cover all 5 fingers across curl poses and spread pose', () => {
  for (const key of ['0.00', '0.15', '0.30', '0.45', '1.00']) {
    assert.equal(contract.ringTransforms.byCurl[key].length, 5, `byCurl[${key}]`);
  }
  assert.equal(contract.ringTransforms.spread.length, 5);
});

/** #3233: the Blueprint's SuitArms state machine (hand.js suitArms) over a fixture's update() steps, Unreal camera space. */
function ueSuit(fx) {
  const S = K.suit, st = { webT: fx.shot ? S.webHold : 0, mix: 0, phase: 0, amp: 0, dir: [0, 1] };
  let out = null;
  for (const dt of fx.steps) {
    const webOn = st.webT > 0, swing = !!fx.swingCm, climb = fx.climb;
    if (webOn) st.webT = Math.max(0, st.webT - dt);
    const want = webOn || swing || climb;
    st.mix = clamp(st.mix + (want ? 1 : -1) * dt / (!webOn && !swing ? S.climbFade : S.webEase), 0, 1);
    if (!want && st.mix <= 0) { out = null; continue; }
    const k = st.mix * st.mix * (3 - 2 * st.mix);
    const speed = Math.hypot(fx.upMs, fx.sideMs);
    if (climb && speed > 0.05) { st.dir = [fx.sideMs / speed, fx.upMs / speed]; st.phase += speed / S.climbStride * Math.PI * 2 * dt; }
    st.amp += ((climb ? Math.min(1, speed / 0.8) : 0) - st.amp) * Math.min(1, dt * 10);
    const hold = (ph, mirror) => { // (the left one in its mirrored frame)
      const sn = Math.sin(ph), cs = Math.cos(ph), a = st.amp * S.climbReachCm;
      return { at: [S.climbAt[0] - st.amp * S.climbPushCm * Math.max(0, cs), S.climbAt[1] + st.dir[0] * a * sn * (mirror ? -1 : 1),
        S.climbAt[2] + st.dir[1] * a * sn], mode: 'wall', grip: 1 - st.amp * (0.5 + 0.5 * cs) };
    };
    let R, L = null;
    if (webOn || swing) {
      let at, d;
      if (swing) { d = norm(fx.swingCm); at = add(S.swingAt, mul(d, S.swingFollowCm)); }
      else {
        const kick = Math.max(0, 1 - (S.webHold - st.webT) / 0.12);
        at = [S.webAt[0] - S.webKickCm * kick, S.webAt[1], S.webAt[2] + S.webKickCm * 0.5 * kick];
      }
      R = { at, mode: swing ? 'reach' : 'palm' };
      if (swing) L = { at: add(S.swingLeftAt, mul([d[0], -d[1], d[2]], S.swingLeftFollowCm)), mode: 'reach' };
      else if (climb) L = hold(st.phase + Math.PI, true);
    } else { R = hold(st.phase, false); L = hold(st.phase + Math.PI, true); }
    const lowLeft = [K.low[0], -K.low[1], K.low[2]];
    out = {
      right: uePose(lerp(K.low, R.at, k), R.mode, false),
      left: L ? uePose(lerp(lowLeft, [L.at[0], -L.at[1], L.at[2]], k), L.mode, true) : null,
      near: climb || swing, st: { ...st },
    };
  }
  return out;
}

test('#3233: the suit arms in Unreal match src/hand.js suitArms (web shot, climb, swing)', () => {
  for (const fx of contract.fixtures.suit) {
    const got = ueSuit(fx);
    assert.ok(Math.abs(got.st.webT - fx.webT) < 1e-3 && Math.abs(got.st.mix - fx.mix) < 1e-3, `${fx.name} timers ${JSON.stringify(got.st)}`);
    assert.ok(Math.abs(got.st.phase - fx.phase) < 1e-3 && Math.abs(got.st.amp - fx.amp) < 1e-3, `${fx.name} climb ${JSON.stringify(got.st)}`);
    assert.equal(got.near, !fx.depth, `${fx.name} near`);
    assertSideClose(got.right, fx.right, `suit-right:${fx.name}`);
    assert.equal(!!got.left, !!fx.left, `${fx.name} left shown`);
    if (fx.left) assertSideClose(got.left, fx.left, `suit-left:${fx.name}`);
  }
});
