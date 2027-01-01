import { Bone, Matrix4, Quaternion, Skeleton, Vector3 } from 'three'
import { spineOf, tailOf } from './four-legs-body.js'

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mix = (a, b, t) => a + (b - a)*t
const ease = x => { const t = clamp(x); return t*t*(3 - 2*t) }
const X = new Vector3(1, 0, 0), Y = new Vector3(0, 1, 0)
const Z = new Vector3(0, 0, 1)
const turnZ = a => new Quaternion().setFromAxisAngle(Z, a), turnX = a => new Quaternion().setFromAxisAngle(X, a), turnY = a => new Quaternion().setFromAxisAngle(Y, a)
const angle = (y, z) => Math.atan2(z, y)
/** The turn that brings direction a with side n to direction b with side m. */
function between(a, n, b, m) {
  const basis = (u, v) => { const x = u.clone().normalize(), z = new Vector3().crossVectors(x, v).normalize(); return new Matrix4().makeBasis(x, new Vector3().crossVectors(z, x), z) }
  return new Quaternion().setFromRotationMatrix(basis(b, m).multiply(basis(a, n).transpose()))
}

/** An animal that stands and looks ahead. Every movement starts from here.
 * hips and chest: 1 raised, 0 on the ground. look: 0 rests the chin on the ground. turn and tilt: the head, in radians.
 * ears: −1 to 1. wag: the tail to the side, in radians. jaw and eyes: 0 closed, 1 open. breath: how far the ribs lift, travel: how far it has walked, both in metres. */
export const resting = { hips: 1, chest: 1, look: 1, turn: 0, tilt: 0, ears: 0, wag: 0, jaw: 0, eyes: 1, breath: 0, travel: 0 }
/** More that a lithe animal does, all 0 at rest and 1 in full unless said. run: a gallop instead of a walk. strides: how many strides it has taken,
 * used instead of travel. crouch: close to the ground. tail: −1 tucked, 1 straight up. wrap: a seated tail round the paws. curl: a lying
 * body rolled into a ring. groom: a seated one lifts its right paw, and lick moves it from the mouth over the ear. climb: upright against
 * a wall at Z = 0. held: hanging in somebody's arms. earLeft and earRight: each ear turned outward, in radians. halt: brings the paws back under the body, wherever `strides` has them. nod: the head down, in radians, negative is up.
 * eat: crouched with the mouth at the ground. swat: the left front paw lifted and stretched ahead. pounce: the chest and both front paws off the ground. */
export const lithe = { run: 0, strides: 0, crouch: 0, tail: 0, wrap: 0, curl: 0, groom: 0, lick: 0, climb: 0, held: 0, earLeft: 0, earRight: 0, halt: 0, nod: 0, eat: 0, swat: 0, pounce: 0 }
/** Withers' heights in one stride, walking and running. */
export const paces = { walk: 1.14, run: 4.2 }

/** Named joints for the body `b`, and poses that keep the feet on the ground. Works in
 * centimetres of an animal of ordinary size. `scale` turns them into metres. */
export function rigOf(b, frame, scale) {
  const { fore, hind } = b, { loin, chest } = spineOf(b), tail = tailOf(b)
  const rest = {}, parent = {}, order = []
  const define = (name, up, at) => { rest[name] = new Vector3(...at); parent[name] = up; order.push(name) }
  const nape = [mix(b.neck.base[0], b.neck.joint[0], .5), mix(b.neck.base[1], b.neck.joint[1], .5)]
  define('Hips', null, [0, hind.hip[1], hind.hip[2]])
  define('Loin', 'Hips', [0, ...loin])
  define('Chest', 'Loin', [0, ...chest])
  define('Neck', 'Chest', [0, ...b.neck.base])
  define('Nape', 'Neck', [0, ...nape])
  define('Head', 'Nape', [0, ...b.neck.joint])
  define('Jaw', 'Head', frame.jaw)
  for (let i = 0; i < 6; i++) define('Tail' + (i + 1), i ? 'Tail' + i : 'Hips', tail[i])
  for (const [side, s] of [['Left', 1], ['Right', -1]]) {
    const at = p => [s*p[0], p[1], p[2]]
    define('Ear' + side, 'Head', at(frame.ear))
    define('EarTip' + side, 'Ear' + side, at(frame.earTip))
    define('UpperLid' + side, 'Head', at(frame.eyeAt))
    define('LowerLid' + side, 'Head', at(frame.eyeAt))
    define('Shoulder' + side, 'Chest', at(fore.scapula))
    define('UpperArm' + side, 'Shoulder' + side, at(fore.shoulder))
    define('Forearm' + side, 'UpperArm' + side, at(fore.elbow))
    define('Wrist' + side, 'Forearm' + side, at(fore.wrist))
    define('FrontPaw' + side, 'Wrist' + side, at(fore.paw))
    define('Thigh' + side, 'Hips', at(hind.hip))
    define('Shin' + side, 'Thigh' + side, at(hind.stifle))
    define('Hock' + side, 'Shin' + side, at(hind.hock))
    define('HindPaw' + side, 'Hock' + side, at(hind.paw))
  }
  const joints = {}, world = {}, place = {}
  for (const name of order) {
    const bone = joints[name] = new Bone()
    bone.name = name
    bone.position.copy(rest[name]).sub(parent[name] ? rest[parent[name]] : new Vector3()).multiplyScalar(scale)
    if (parent[name]) joints[parent[name]].add(bone)
  }
  joints.Hips.updateMatrixWorld(true)
  const skeleton = new Skeleton(order.map(name => joints[name]))

  // Orientation in the world. The position follows from the parent.
  function set(name, q) {
    world[name] = q
    const up = parent[name]
    place[name] = up ? rest[name].clone().sub(rest[up]).applyQuaternion(world[up]).add(place[up]) : place[name]
    joints[name].quaternion.copy(up ? world[up].clone().invert().multiply(q) : q)
  }
  const inside = (name, up, q = new Quaternion()) => set(name, world[up].clone().multiply(q))
  const S0 = new Vector3(...fore.shoulder), H0 = new Vector3(...hind.hip)

  // Two bones from joint a reach for t and bend toward the pole.
  // `slow` keeps a fast leg from snapping straight: it slows down over the last of its length.
  function reach(upper, lower, end, t, pole, slow = 0) {
    const a = place[upper], l1 = rest[lower].distanceTo(rest[upper]), l2 = rest[end].distanceTo(rest[lower]), L = l1 + l2
    const line = t.clone().sub(a), far = line.length(), d = clamp(slow && far > .9*L ? mix(far, L*(1 - .1*Math.exp(9 - 10*far/L)), slow) : far, Math.abs(l1 - l2) + .05, L - .01)
    line.normalize()
    const u = (l1*l1 - l2*l2 + d*d)/2/d, h = Math.sqrt(Math.max(0, l1*l1 - u*u)), out = pole.clone().addScaledVector(line, -pole.dot(line)).normalize()
    const knee = a.clone().addScaledVector(line, u).addScaledVector(out, h), foot = a.clone().addScaledVector(line, d)
    const was = rest[lower].clone().sub(rest[upper]), went = rest[end].clone().sub(rest[lower]), n = new Vector3().crossVectors(was, went), m = new Vector3().crossVectors(knee.clone().sub(a), foot.clone().sub(knee))
    set(upper, between(was, n, knee.clone().sub(a), m))
    set(lower, between(went, n, foot.clone().sub(knee), m))
    return foot
  }

  /** Heights found by the skin, so that the belly just touches the ground. */
  const low = { chest: 0, hips: 0, sit: 0, neck: 0, ear: 0, floor: 0, curl: 0, climb: 0, held: 0 }
  function pose(state = {}) {
    const p = { ...resting, ...lithe, ...state }, { hips, chest: front } = p
    // Trunk: raise each end to its height, then find the slope that joins them.
    const tall = b.withers, { run: fast, curl: ring, held } = p, climb = ease(p.climb), groom = ease(p.groom), eat = ease(p.eat), pounce = ease(p.pounce)
    const strideLength = tall*mix(paces.walk, paces.run, fast), step = p.strides || p.travel/strideLength, walking = Math.min(1, Math.abs(step)*2)*(1 - p.halt), dip = .03*tall*walking*(1 - fast) + tall*(.34*Math.max(p.crouch, .8*eat) + .2*climb) // bent legs reach further
    // A gallop gathers and stretches the back once a stride, and leaves the ground at both ends of it.
    const gather = fast*walking*Math.cos(2*Math.PI*(step - .93)), leap = fast*walking*.05*tall*Math.cos(4*Math.PI*(step - .4))
    const sit = front*(1 - hips)
    const shoulderY = Math.max(eat || p.crouch ? low.chest : -Infinity, mix(low.chest, S0.y, front) + p.breath - dip*front + leap - .05*tall*gather - .1*tall*eat*front + .3*tall*pounce), hipY = mix(mix(low.hips, low.sit, front), H0.y, hips) - dip*(1 - .25*p.crouch)*hips + leap + .02*tall*gather
    const upright = b.upright ?? 0, bendLoin = (.36 + .36*upright)*sit + .3*gather, bendChest = (.3 + .34*upright)*sit + .24*gather
    let from = -1.4, to = 1.4
    const height = a => {
      place.Hips = new Vector3(0, hipY, 0)
      set('Hips', turnX(-a))
      set('Loin', turnX(-a + bendLoin))
      set('Chest', turnX(-a + bendLoin + bendChest))
      return S0.clone().sub(rest.Chest).applyQuaternion(world.Chest).add(place.Chest)
    }
    for (let i = 0; i < 24; i++) { const a = (from + to)/2; if (height(a).y < shoulderY) from = a; else to = a }
    const slope = (from + to)/2, shoulder = height(slope)
    const shift = S0.z - (.36 - .1*upright)*(S0.z - H0.z - shoulder.z)*(1 - hips)*front - shoulder.z
    place.Hips.z = shift
    for (const name of ['Hips', 'Loin', 'Chest']) set(name, world[name])
    joints.Hips.position.copy(place.Hips).multiplyScalar(scale)
    const lean = -slope + bendLoin + bendChest

    // Neck and head. `look` 0 rests the chin on the ground.
    const down = 1 - p.look, yaw = p.turn*.9
    const stretch = .34*fast*walking + .5*p.crouch - .18*climb - .3*upright*sit
    const bow = a => {
      set('Neck', turnY(yaw*.25).multiply(turnX(lean*.35 + down*low.neck*.95 + stretch + .25*p.nod + a)))
      set('Nape', turnY(yaw*.55).multiply(turnX(lean*.1 + down*low.neck + stretch*.8 + .25*groom + .6*p.nod + a)))
      set('Head', turnY(yaw).multiply(turnX(down*(-frame.pitch - .02) + .42*groom - .3*climb + p.nod + .55*a)).multiply(new Quaternion().setFromAxisAngle(new Vector3(0, 0, 1), p.tilt*.4)))
    }
    bow(0)
    if (eat) {
      // The neck bends until the mouth is at the ground.
      const lips = new Vector3(...frame.on([0, frame.mouth.lower ?? -1.95*frame.size.D, frame.mouth.zz(16)])).sub(rest.Head)
      let least = 0, most = 2.2
      for (let i = 0; i < 14; i++) { const a = (least + most)/2; bow(a); if (lips.clone().applyQuaternion(world.Head).y + place.Head.y > .05*tall) least = a; else most = a }
      bow(least*eat)
    }
    inside('Jaw', 'Head', turnX(mix(frame.shut ?? frame.open, frame.open + .42, p.jaw)))
    for (const [side, s] of [['Left', 1], ['Right', -1]]) {
      inside('Ear' + side, 'Head', new Quaternion().setFromAxisAngle(new Vector3(0, 0, 1), s*((b.ear.kind === 'hanging' ? (b.ear.out ?? 0) - .2 : 0) + .4*down*low.ear + .12*p.ears + p.tilt*-.2*s)).multiply(turnX((b.ear.kind === 'hanging' ? -.25 : .25)*p.ears)).multiply(turnY(s*(s > 0 ? p.earLeft : p.earRight))))
      inside('EarTip' + side, 'Ear' + side, new Quaternion().setFromAxisAngle(new Vector3(0, 0, 1), s*(down*low.ear - .08)))
      for (const [lid, a] of [['UpperLid', 1], ['LowerLid', -1]]) {
        // The lids turn about the line between the corners of the eye.
        const line = turnY(s*frame.yaw).multiply(turnZ(s*(frame.eyes?.tilt ?? 0)))
        inside(lid + side, 'Head', line.clone().multiply(turnX(a*(1 - p.eyes)*(a > 0 ? frame.lids[0] : frame.lids[1]))).multiply(line.invert()))
      }
    }

    // Tail.
    const raise = p.tail > 0 ? b.tail.raised ?? b.tail.up.map(() => 1.3) : b.tail.up.map(() => -1.3), seated = (1 - hips)*(1 - held)
    const up = b.tail.up.map((v, i) => mix(mix(mix(v, raise[i], Math.abs(p.tail)), -.18, climb), -1.15, held))
    // A curled tail follows the seated pelvis. Bend and wag in its frame,
    // then rotate the whole arc so its tip stays behind the rising back.
    const curl = b.tail.curl && sit ? turnX(-sit*slope) : null
    // Yaw alone twists an upright tail in place. Roll the raised arc sideways
    // in the frame of the pelvis, fading out as the tail settles on the floor.
    const high = b.tail.curl ? ease(p.look) : Math.max(ease((up[5] - .5)*2), ease(p.tail))*ease((hips - .7)/.3)
    const sway = p.wag && high ? new Quaternion().setFromAxisAngle(new Vector3(0, 0, 1), high*p.wag*(b.tail.curl ? .8 : 1)) : null
    let q = world.Hips, at = 0, last = -slope
    for (let i = 0; i < 6; i++) {
      const name = 'Tail' + (i + 1), was = rest['Tail' + (i + 2)] ?? new Vector3(...tail[6]), dir = was.clone().sub(rest[name]), l = dir.length()
      set(name, q)
      const floor = .9 + b.tail.r[1], want = clamp((mix(floor, place.Hips.y, Math.max(0, .55 - i*.4)) - place[name].y)/l, -.96, .5)
      last = clamp(Math.asin(want), last - .5, last + .4)
      const flat = b.tail.curl ? mix(last, up[i]*.85, p.look) : last
      const ground = b.tail.r[0] + (b.tail.r[1] - b.tail.r[0])*((i + 1)/6)**.8 + .2
      const rise = Math.max(mix(up[i], flat, curl ? seated - sit : seated), held ? -2 : Math.asin(clamp((ground - place[name].y)/l, -1, .9)))
      at += seated*mix(.24*(i > 0), [1, .5, .42, .45, .6, .65][i], p.wrap)*(b.tail.curl ? 1 - p.look : 1)
      const swing = mix(at, -1.45 - .5*(i + .5), ring) + p.wag*(1 - high*(b.tail.curl ? 1 : .5))*(.25 + .75*(i/5))
      const next = new Vector3(-Math.sin(swing)*Math.cos(rise), Math.sin(rise), -Math.cos(swing)*Math.cos(rise))
      const orientation = between(dir, X, next, new Vector3(Math.cos(swing), 0, -Math.sin(swing)))
      set(name, curl ? orientation.premultiply(curl) : orientation)
      q = world[name]
    }

    if (sway) joints.Tail1.quaternion.premultiply(sway)

    // Legs. Opposite diagonals step together. The planted half cancels the travel.
    for (const [side, s] of [['Left', 1], ['Right', -1]]) {
      const gait = isFore => {
        const t = (step + ((s > 0) === isFore ? 0 : .5) + 1e4) % 1
        const pace = { lift: t < .5 ? 0 : .13*tall*(1 - .6*p.crouch)*Math.sin((t - .5)*2*Math.PI)**2*walking, reach: (.25 - Math.min(t, 1 - t))*strideLength*walking }
        if (!fast) return pace
        // Hind feet land one after the other, then the front feet. Each stays down for a little over a quarter of the stride.
        const share = .28, q = (step + (isFore ? .5 : 1) - (s > 0 ? .08 : 0) + 1e4) % 1, air = (q - share)/(1 - share)
        const full = q < share ? { lift: 0, reach: share/2 - q } : { lift: .3*tall*Math.sin(Math.PI*air)**1.4, reach: share*(ease(air) - .5) }
        return { lift: mix(pace.lift, full.lift*walking, fast), reach: mix(pace.reach, full.reach*strideLength*walking, fast) }
      }
      const f = gait(true), h = gait(false), flip = v => new Vector3(s*v[0], v[1], v[2])
      // Front. Lying, the elbow and the forearm rest on the ground.
      set('Shoulder' + side, turnX(lean*.55))
      set('UpperArm' + side, world['Shoulder' + side])
      const arm = place['UpperArm' + side], l1 = S0.distanceTo(new Vector3(...fore.elbow)), l2 = new Vector3(...fore.elbow).distanceTo(new Vector3(...fore.wrist))
      const pastern = flip(fore.paw).sub(flip(fore.wrist)), pl = Math.hypot(pastern.y, pastern.z), elbowY = 1.75*b.bone, wristY = 1.62*b.bone
      const back = Math.sqrt(Math.max(0, l1*l1 - (arm.y - elbowY)**2)), flat = Math.sqrt(l2*l2 - (elbowY - wristY)**2)
      const lyingWrist = arm.z - back + flat, lyingPaw = lyingWrist + Math.sqrt(pl*pl - (fore.paw[1] - wristY)**2)
      const stand = fore.paw[2] + (arm.z - S0.z)*.9 + .1*b.withers*sit*(1 - 1.3*upright) + f.reach, t = ease(front)
      const M = new Vector3(s*(fore.paw[0] + .5*(1 - t)), fore.paw[1] + f.lift + .06*b.withers*Math.sin(Math.PI*front)*(front < 1 ? 1 : 0), mix(lyingPaw, stand, t))
      const a0 = angle(pastern.y, pastern.z), a1 = angle(fore.paw[1] - wristY, lyingPaw - lyingWrist), a = mix(a1 < 0 ? a1 + 2*Math.PI : a1, a0, t) + Math.max(0, -f.reach)*2.2/b.withers + f.lift*.09
      if (upright) M.x -= s*.3*fore.paw[0]*sit*upright
      const toPaw = new Vector3(s*(fore.paw[0] - fore.wrist[0]), pl*Math.cos(a), pl*Math.sin(a)), aim = (way, to, k) => {
        if (k) { toPaw.lerp(way.normalize().multiplyScalar(pl), k).normalize().multiplyScalar(pl); M.lerp(to, k) }
      }
      if (climb) { M.x += s*.05*tall*climb; M.z += .2*tall*climb }
      if (s < 0) {
        // The paw at the mouth, and over the ear where it wipes the face.
        const at = v => new Vector3(...v).sub(rest.Head).applyQuaternion(world.Head).add(place.Head), k = ease(p.lick)
        const mouth = frame.on([0, frame.eye[1] - 2.6*frame.R, frame.eye[2] + 2.5*frame.R]), ear = frame.on([-1.5*frame.eye[0], frame.eye[1] + 1.4*frame.R, frame.eye[2] - .4*frame.R])
        aim(new Vector3(.1, .8, mix(.5, -.5, k)), at(mouth).lerp(at(ear), k), groom)
      }
      if (s > 0) aim(new Vector3(0, .12, 1), arm.clone().add(new Vector3(-.03*tall, -.2*tall, .72*tall)), ease(p.swat))
      aim(new Vector3(0, -.25, 1), arm.clone().add(new Vector3(-s*.02*tall, -.3*tall, .6*tall)), pounce)
      aim(new Vector3(0, -.8, .55), arm.clone().add(new Vector3(-s*.02*tall, -.16*tall, .36*tall)), held)
      const wrist = M.clone().sub(toPaw)
      const got = reach('UpperArm' + side, 'Forearm' + side, 'Wrist' + side, wrist, new Vector3(s*(.25*(1 - t) + .5*climb + .35*Math.max(p.crouch, eat)), -.1, -1), fast)
      place['Wrist' + side] = got
      set('Wrist' + side, between(pastern, X, M.clone().sub(got), X))
      set('FrontPaw' + side, turnX(f.lift*.12))
      // Hind. Lying or sitting, the heel and the sole rest on the ground.
      world['Thigh' + side] = world.Hips
      set('Thigh' + side, world.Hips)
      const hip = place['Thigh' + side], mt = flip(hind.paw).sub(flip(hind.hock)), ml = Math.hypot(mt.y, mt.z), heelY = 2*b.bone
      const w = ease(hips), l = Math.hypot(ml), run = Math.sqrt(l*l - (hind.paw[1] - heelY)**2), thigh = H0.distanceTo(new Vector3(...hind.stifle))
      const lowPaw = hip.z + run - thigh*mix(.3, .02, front), P = new Vector3(s*(hind.paw[0] + 2.2*b.bone*(1 - w)), hind.paw[1] + h.lift + .04*b.withers*Math.sin(Math.PI*hips)*(hips < 1 ? 1 : 0), mix(lowPaw, hind.paw[2] + h.reach, w))
      const c0 = angle(mt.y, mt.z), c1 = angle(hind.paw[1] - heelY, run), c = mix(c1, c0 < 0 ? c0 + 2*Math.PI : c0, w) + h.lift*.07
      const sole = new Vector3(mt.x, l*Math.cos(c), l*Math.sin(c))
      if (climb) { P.x += s*.07*tall*climb; P.z += .06*tall*climb }
      if (held) { P.lerp(hip.clone().add(new Vector3(s*.03*tall, -.34*tall, .3*tall)), held); sole.lerp(new Vector3(0, -.75*l, .66*l), held) }
      const hock = P.clone().sub(sole)
      const foot = reach('Thigh' + side, 'Shin' + side, 'Hock' + side, hock, new Vector3(s*mix(.42, .05, w) + s*(.4*climb + .3*Math.max(p.crouch, eat)), .35, 1), fast)
      place['Hock' + side] = foot
      set('Hock' + side, between(mt, X, P.clone().sub(foot), X))
      set('HindPaw' + side, turnY(s*.16*(1 - w)).multiply(turnX(h.lift*.1)))
    }
    if (ring) roll(ring)
    joints.Hips.position.y -= low.floor*scale
    if (climb) {
      // The ground tips up into a wall, with the hind paws where they were.
      const tip = turnX(-Math.PI/2*climb), away = new Vector3(0, 0, hind.paw[2] - .25*tall).multiplyScalar(scale)
      joints.Hips.position.sub(away).applyQuaternion(tip).add(away.multiplyScalar(1 - climb))
      joints.Hips.quaternion.premultiply(tip)
    }
    // Off the ground, the tail hangs just clear of it.
    joints.Hips.position.y += (low.climb*climb + low.held*held)*scale
    joints.Hips.updateMatrixWorld(true)
    return p
  }
  /** Rolls a lying body into a ring to its left: the back outside, the legs tucked in and the nose by the tail. */
  function roll(k) {
    const was = Object.fromEntries(order.map(name => [name, joints[name].quaternion.clone()])), turned = {}
    const ring = { Hips: [-1.3, .5, -.1], Loin: [-.1, .6, 0], Chest: [1.15, .5, .1], Neck: [2, .25, .65], Nape: [2.8, .1, .75], Head: [3.45, .25, .4] }
    for (const [name, [yaw, over, down]] of Object.entries(ring)) {
      turned[name] = turnY(yaw).multiply(turnZ(over)).multiply(turnX(down))
      const up = parent[name]
      joints[name].quaternion.copy(was[name]).slerp(up ? turned[up].clone().invert().multiply(turned[name]) : turned[name], k)
    }
    const fold = { Shoulder: .3, UpperArm: .9, Forearm: -2.35, Wrist: 1.5, FrontPaw: .5, Thigh: -1.05, Shin: .75, Hock: -1.15, HindPaw: .2 }
    for (const [name, a] of Object.entries(fold)) for (const side of ['Left', 'Right']) joints[name + side].quaternion.slerp(turnX(a), k)
    // The tail keeps its way over the ground.
    joints.Tail1.quaternion.copy(was.Hips.clone().multiply(was.Tail1)).premultiply(joints.Hips.quaternion.clone().invert())
    joints.Hips.position.y += low.curl*k*scale
  }
  return { joints, skeleton, order, low, pose, rest, S0, H0, breed: b }
}
