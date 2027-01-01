import { Box3, MathUtils, Matrix4, Quaternion, Vector3, Skeleton } from 'three'
import { contacts, restPlan } from './body-contact.js'
import { expressionRanges, gazeRange, humanFace } from './human-face.js'
import { figurePart } from './merged-figure.js'
import { liveGrip } from './live-grip.js'
import { ownBody } from './own-body.js'
import { pinchOf } from './pinch.js'
import { handFrame, neutral, seatRange } from './skeleton.js'
import { skirtHanger } from './skirt.js'
import { drain, never } from './steps.js'

// Poses a person from a few targets, frame by frame: how far they have risen from their seat, how they lean and look,
// where a glass is held, where a free hand lies and where the feet are. The host decides those. Every joint is worked out
// here. All in the figure's own frame: metres and radians, +Z ahead, +X to their left, the floor at 0, the hips above the
// origin.

const sides = ['left', 'right']
const { clamp, lerp } = MathUtils
const v = (x = 0, y = 0, z = 0) => new Vector3(x, y, z), q = () => new Quaternion()
const X = v(1, 0, 0), Y = v(0, 1, 0), Z = v(0, 0, 1)
const about = (axis, angle) => q().setFromAxisAngle(axis, angle)
const smooth = x => { const k = clamp(x, 0, 1); return k*k*(3 - 2*k) }
const finger = /Thumb|Index|Middle|Ring|Little/

/** How much of the head's turn away from the trunk the neck takes, and the eyes. */
export const gazeShares = { neck: .4, eyes: .14 }
/** The hand turns round what it holds to meet the forearm: so much of the way, and so far at the most. */
export const roundGrip = { share: .85, most: .9 }
// An arm beside them: how far out, the elbow's bend, and how far each finger curls.
const hanging = { out: .03, elbow: .2, curl: .22 }
// The way of a hand from where it lies to beside them, as shares of it: when it is up, when it starts to turn, when it is
// out, when it is back, when it starts down and when the arm is as good as hanging. wide and lift carry it round what lies between.
const clear = { up: .25, turns: .1, out: .5, back: .8, down: .3, hangs: .75, wide: .06, lift: .07 }
// The upper arm turns about itself so that the elbow bends the way an elbow does: so much of the way, or the sleeve is
// torn open there, and so far at the most, or the shoulder is.
const elbowTurn = { share: .8, most: 1.2 }
// A trunk leans after what its arm does not reach: from this much of the arm's length on, and so far at the most.
const leaning = { from: .95, most: .35 }
// The collarbone's share of a reach, from this much of the arm's length on.
const shoulder = { from: .72, most: .3 }
// How far a cushion gives under short legs, so that their shoes come to the floor.
const sink = .035
// Half a shoe's width, and how far apart two of them stand side by side.
const shoeWidth = { half: .055, apart: .12 }

/** The part of `turn` that is about `axis`, a unit vector, as an angle. */
export function twistOf({ x, y, z, w }, axis) {
  const angle = 2*Math.atan2(x*axis.x + y*axis.y + z*axis.z, w)
  return Math.atan2(Math.sin(angle), Math.cos(angle))
}

/** A gaze `side` to their left and `up`, brought within what the eyes reach. */
export function withinGaze(side, up) {
  const far = Math.hypot(side/gazeRange.side, up/(up > 0 ? gazeRange.up : gazeRange.down)), k = far > .98 ? .98/far : 1
  return [side*k, up*k]
}

/** How high the ankle of a `shoe` is, turned `pitch` with the toes down and bent back flat by `flex`, its lowest point on the floor. */
export function ankleHeight({ sole, heel, ball, toe }, pitch, flex) {
  const up = Math.sin(pitch)
  return sole*Math.cos(pitch) + Math.max(-heel*up, ball*up, ball*up + (toe - ball)*Math.sin(pitch*(1 - flex)))
}

const foot = () => ({ x: 0, z: 0, yaw: 0, pitch: 0, flex: 0, lift: 0 })
const hand = () => ({ at: v(), wrist: null, turn: q(), open: 0, grasp: null, radius: .035, taper: 0, gesture: null, round: null, elbow: v(0, -1, 0), rests: 0, lap: 0, along: v(0, -1, 0), facing: v(0, 0, -1), swing: 0, pinch: -1, thickness: .006 })
/** What livePose takes. Keep one for each person and change it every frame. RECIPES.md says what each number does. */
export const newPose = () => ({
  risen: 0, bob: 0, eased: 0, afoot: 0, trunk: q(), head: q(), feet: { left: foot(), right: foot() }, hands: { left: hand(), right: hand() },
  smile: 0, speech: 0, blink: 0, browLift: 0
})

/** Ankles on what is under them: the waist of each shoe on a ring, or the shoes set aside from a table's foot. */
export function seatFeet(feet, { ring, clear, legs = 'apart' }, { sole, heel, ball, toe }, size = 1) {
  if (ring) for (const side of sides) {
    const out = Math.min(.085*size, .8*ring.radius)
    feet[side].set(side === 'left' ? out : -out, ring.y + sole, Math.sqrt(ring.radius**2 - out**2) - .35*ball)
  }
  if (!clear) return
  const near = clear.x > 0 ? 1 : -1, room = clear.radius + shoeWidth.half*size
  // How much of the foot's room each shoe is beside.
  const beside = at => { const off = Math.abs(clamp(clear.z, at.z - heel, at.z + toe) - clear.z); return off < room ? Math.sqrt(room**2 - off**2) : null }
  if (legs !== 'apart') {
    // Crossed legs go aside together.
    const over = Math.max(0, ...sides.map(side => { const needs = beside(feet[side]); return needs === null ? 0 : near*(feet[side].x - clear.x) + needs }))
    for (const side of sides) feet[side].x -= near*over
    return
  }
  let most = Infinity
  for (const side of near > 0 ? sides : ['right', 'left']) {
    const at = feet[side], needs = beside(at)
    if (needs !== null) most = Math.min(most, near*clear.x - needs)
    at.x = near*Math.min(near*at.x, most)
    most = near*at.x - shoeWidth.apart*size
  }
}

const axes = new Matrix4(), ahead = v(), faces = v(), beside = v()
/** The turn of a hand whose palm faces `palm` and that points along `along` as near as that allows, both unit vectors. */
function facingOf(along, palm, into) {
  faces.copy(palm).normalize()
  ahead.copy(along).addScaledVector(faces, -along.dot(faces)).normalize()
  return into.setFromRotationMatrix(axes.makeBasis(ahead, faces, beside.crossVectors(ahead, faces)))
}

// So much of their own curl the fingers keep in a hand laid flat, and the thumb: nobody presses them down.
const curlLeft = { finger: .2, thumb: .6 }
/** The turns of the fingers' joints of a hand laid flat, each finger and the thumb along the palm. */
function flatFingers({ rest }, side, palm) {
  const turns = new Map(), way = v(), long = [['Proximal', 'Intermediate'], ['Intermediate', 'Distal'], ['Distal', '']], thumb = [['Metacarpal', 'Proximal'], ['Proximal', 'Distal'], ['Distal', '']]
  for (const digit of ['Index', 'Middle', 'Ring', 'Little', 'Thumb']) {
    let before = q()
    const keeps = digit === 'Thumb' ? curlLeft.thumb : curlLeft.finger
    for (const [name, next] of digit === 'Thumb' ? thumb : long) {
      const from = rest.get(side + digit + name), to = rest.get(side + digit + next)
      if (!from) continue
      // The last joint has nothing beyond it to aim: it goes on as the one before.
      const turn = before.clone()
      if (to) turn.setFromUnitVectors(way.subVectors(to, from).normalize(), ahead.copy(way).addScaledVector(palm, (keeps - 1)*way.dot(palm)).normalize())
      turns.set(side + digit + name, before.clone().invert().multiply(turn))
      before = turn
    }
  }
  return turns
}

/** The figure's skinned surface that has its skin in it, and how tall it is. */
function measured(root, height) {
  const skin = figurePart(root, 'Skin'), bones = skin?.skeleton?.bones
  if (!skin?.isSkinnedMesh || bones?.[0]?.name !== 'hips') throw TypeError('livePose needs a person made with skeleton: "humanoid" and stand: "flat"')
  const figure = bones[0].parent
  if (figure.getObjectByName('Ground') || figure.getObjectByName('Seat')) throw TypeError('livePose needs a person made with stand: "flat"')
  // The box of the geometry would add the reach of a live face's targets.
  height ??= new Box3().setFromBufferAttribute(skin.geometry.attributes.position).max.y
  if (!(height > 0) || !Number.isFinite(height)) throw RangeError('Invalid figure height')
  return { skin, bones, figure, size: height/1.75, held: sides.filter(side => figure.getObjectByName(side + 'Grip')) }
}

/**
 * How a person made standing sits on a seat, thighs on it and free hands on the thighs, as plain data for livePose.
 * It takes as long as a whole person does to make, so do it in the same worker. seat: { height, legs } as `human` has them.
 */
export function seatedPose(root, seat, options) { return drain(seatedPoseSteps(root, seat, options)) }

/** The same in steps. It yields wherever `spent()` is true. */
export function* seatedPoseSteps(root, { height: seat, legs }, { height } = {}, spent = never) {
  const { bones, figure, size, held } = measured(root, height), least = figure.name === 'Child' ? .26 : seatRange[0]
  if (!(seat >= least && seat <= seatRange[1])) throw RangeError(`Expected a seat from ${least} to ${seatRange[1]}`)
  if (spent()) yield
  const p = neutral(bones)
  p.bones.get('hips').updateMatrixWorld(true)
  yield* contacts(root, new Skeleton([...p.bones.values()])).settleSteps(p, seat, size, held, legs && legs !== 'apart' ? restPlan({ seat, rest: 'none', legs, feet: 'floor' }, held) : undefined, spent)
  return { hips: p.bones.get('hips').position.toArray(), turns: Object.fromEntries([...p.bones].filter(([name]) => !/^Skirt|Eye$/.test(name)).map(([name, { quaternion }]) => [name, quaternion.toArray()])) }
}

/**
 * Poses a person, made standing with `skeleton: 'humanoid'`, from a few targets in every frame.
 *
 * sits: what seatedPose gave, for somebody who has a seat. seat: that seat, { height, legs }, with ring { y, radius } for
 * the feet, or clear { x, z, radius }, a table's foot which the shoes keep beside. round: false for a hand on a handle, which cannot turn round what it holds.
 */
export function livePose(root, { sits = null, seat = null, round = true, height } = {}) {
  if (!sits !== !seat) throw TypeError('A seat needs what seatedPose gave for it, and that needs the seat')
  const { skin, bones, size, held } = measured(root, height), mesh = root.getObjectByName('Figure') ?? skin
  // Posed on bones of their own, in the figure's frame, and then copied.
  const moved = bones.filter(({ name }) => !/^Skirt|Eye$/.test(name)), p = neutral(moved), joints = p.bones, hips = joints.get('hips'), stood = hips.position.clone()
  const started = { hips: bones[0].position.clone(), turns: moved.map(bone => bone.quaternion.clone()) }
  const digits = side => moved.filter(({ name }) => name.startsWith(side) && finger.test(name)).map(({ name }) => name)
  const curled = (side, by) => {
    const turn = about(handFrame(p, side).across, (side === 'left' ? 1 : -1)*by)
    return new Map(digits(side).map(name => [name, name.includes('Thumb') ? q() : turn]))
  }
  const arms = Object.fromEntries(sides.map(side => {
    const { along, palm } = handFrame(p, side), wrist = p.rest.get(side + 'Hand'), names = ['UpperArm', 'LowerArm', 'Hand'].map(name => side + name)
    const long = p.rest.get(names[0]).distanceTo(p.rest.get(names[1])) + p.rest.get(names[1]).distanceTo(wrist), all = { side, names, long, along, out: side === 'left' ? 1 : -1 }
    if (held.includes(side)) {
      const grip = root.getObjectByName(side + 'Grip')
      // Preserve the grip made with the person unless the host asks for a changing one.
      all.fixed = { closed: new Map(digits(side).map(name => [name, root.getObjectByName(name).quaternion.clone()])), opened: curled(side, .06), toGrip: grip.quaternion.clone().invert(), gripAt: grip.position.clone() }
    }
    all.moving = liveGrip(p, mesh, side, size)
    all.blend = [...names, side + 'Shoulder', ...digits(side)].map(name => ({ bone: joints.get(name), before: q() }))
    all.hung = names.map(q)
    all.actual = { at: v(), turn: q() }
    // The face of its palm from its wrist: at the knuckles, out as far as its skin and the fingers'.
    const flat = flatFingers(p, side, palm), face = p.rest.get(side + 'MiddleProximal').clone().sub(wrist)
    face.addScaledVector(palm, palmDepth(side, flat, wrist, palm) - face.dot(palm))
    const relaxed = curled(side, hanging.curl), point = curled(side, -.42)
    for (const [name, turn] of flat) if (name.includes('Index')) point.set(name, turn)
    return [side, { ...all, flat, face, hangs: relaxed, gestures: { relaxed, point, open: flat }, turned: facingOf(along, palm, q()).invert() }]
  }))

  const body = ownBody(p, mesh, size, sides)

  /** How far the skin of a flat hand is out of its palm from its wrist. */
  function palmDepth(side, flat, wrist, palm) {
    const { geometry, skeleton } = mesh, { position, skinIndex } = geometry.attributes, point = v(), name = side + 'Hand'
    for (const [name, turn] of flat) joints.get(name).quaternion.copy(turn)
    joints.get(name).updateWorldMatrix(true, true)
    const on = skeleton.bones.map(bone => bone.name === name || flat.has(bone.name) ? joints.get(bone.name) : null)
    let depth = 0
    for (let i = 0; i < position.count; i++) {
      const bone = on[skinIndex.getX(i)]
      if (bone) depth = Math.max(depth, bone.localToWorld(point.fromBufferAttribute(position, i).sub(p.rest.get(bone.name))).sub(wrist).dot(palm))
    }
    return depth
  }

  // Where the ankles are over the shoes, and how long those are.
  const soles = (figurePart(root, 'Soles') ?? figurePart(root, 'Shoes') ?? figurePart(root, 'Feet')).geometry.attributes.position, ankle = p.rest.get('leftFoot')
  let back = Infinity, front = -Infinity
  for (let i = 0; i < soles.count; i++) { const z = soles.getZ(i); back = Math.min(back, z); front = Math.max(front, z) }
  const shoe = { sole: ankle.y, heel: ankle.z - back, ball: p.rest.get('leftToes').z - ankle.z, toe: front - ankle.z }
  const points = Object.fromEntries(sides.map(side => { const way = p.rest.get(side + 'Toes').clone().sub(p.rest.get(side + 'Foot')); return [side, Math.atan2(way.x, way.z)] }))
  const joint = p.rest.get('leftUpperLeg')

  // The lower lip's edge, in the head's frame: where a glass meets it.
  const lips = figurePart(root, 'Mouth')?.geometry.attributes.position, mouth = v(0, Infinity, -Infinity)
  for (let i = 0; i < (lips?.count ?? 0); i++) mouth.set(0, Math.min(mouth.y, lips.getY(i)), Math.max(mouth.z, lips.getZ(i)))
  if (lips) mouth.sub(p.rest.get('head'))
  let eyes = gazeShares.eyes

  // They rise from how they sit, and come back to it.
  let sat = null
  if (sits) {
    hips.position.fromArray(sits.hips)
    for (const [name, turn] of Object.entries(sits.turns)) joints.get(name).quaternion.fromArray(turn)
    hips.updateMatrixWorld(true)
    const by = of => Object.fromEntries(sides.map(side => [side, of(side)]))
    sat = {
      turns: new Map([...joints].map(([name, bone]) => [name, bone.quaternion.clone()])), up: p.place('leftUpperLeg').y,
      feet: by(side => p.place(side + 'Foot')), soles: by(side => p.facing(side + 'Foot').clone()), knees: by(side => p.place(side + 'LowerLeg').sub(p.place(side + 'UpperLeg'))),
      // Each hand from its own thigh.
      wrists: by(side => p.place(side + 'Hand').applyMatrix4(joints.get(side + 'UpperLeg').matrixWorld.clone().invert())),
      hands: by(side => p.facing(side + 'UpperLeg').invert().multiply(joints.get(side + 'Hand').getWorldQuaternion(q())))
    }
    body.seated()
    // Short legs hang from a hard seat. Here the cushion gives and the shoes stand.
    if (!seat.ring) {
      const off = Math.min(sat.feet.left.y, sat.feet.right.y) - shoe.sole, crossed = (seat.legs ?? 'apart') !== 'apart'
      sat.up -= clamp(off, 0, sink*size)
      for (const side of sides) sat.feet[side].y = crossed ? sat.feet[side].y - off : shoe.sole
    }
    seatFeet(sat.feet, seat, shoe, size)
    for (const bone of joints.values()) bone.quaternion.identity()
    hips.position.copy(stood)
    hips.updateMatrixWorld(true)
  }

  let seated = 0
  const face = humanFace(root), skirt = skirtHanger(root, skin.skeleton)
  const legs = moved.filter(({ name }) => /(Upper|Lower)Leg$/.test(name)), hung = legs.map(() => new Quaternion(0, 0, 0, 0))
  const place = v(), way = v(), wrist = v(), pole = v(), up = v(), arm = v(), wanted = q(), turned = q(), third = q(), none = q(), rests = q(), palm = q(), turn = q()

  // The first half of a reach brings the open hand to the object. Only then close it.
  function gripOf(a, target) {
    if (target.grasp == null) return a.fixed
    if (!Number.isFinite(target.grasp) || target.grasp < 0 || target.grasp > 1) throw RangeError('Expected grasp from 0 to 1')
    if (!target.grasp) return null
    a.moving.fit(target.radius, target.taper)
    return a.moving
  }

  const start = v(), next = v(), last = v(), jointTurn = q()
  /** The wrist and the hand for something held there, `by` round its axis from where it is asked for. */
  function hold({ gripAt, toGrip }, target, by) {
    up.set(0, 1, 0).applyQuaternion(target.turn)
    palm.copy(turn.setFromAxisAngle(up, by)).multiply(target.turn).multiply(toGrip)
    wrist.copy(gripAt).applyQuaternion(palm).negate().add(target.at)
  }

  /** Hips, trunk, neck, head and eyes. A glass on its way to the lips needs them first: see mouthAt. */
  function poseTrunk(motion) {
    const { risen, bob, eased, trunk, head } = motion
    seated = sat ? 1 - smooth(risen) : 0
    for (const bone of joints.values()) bone.quaternion.identity()
    if (seated) for (const name of ['hips', 'spine', 'chest', 'upperChest', 'neck']) joints.get(name).quaternion.slerp(sat.turns.get(name), seated)
    // A little over the leg they stand on, the other hip lower.
    hips.quaternion.multiply(turned.setFromAxisAngle(Z, -.045*eased))
    joints.get('spine').quaternion.multiply(turned.setFromAxisAngle(Z, .045*eased))
    hips.position.copy(stood)
    hips.updateMatrixWorld(true)
    place.copy(p.place('leftUpperLeg', start)).lerp(p.place('rightUpperLeg', next), .5)
    hips.position.x += -.02*size*eased - place.x
    hips.position.y += lerp(joint.y, sat?.up ?? joint.y, sat ? 1 - clamp(risen, 0, 1) : 0) + bob - .008*size*Math.abs(eased) - place.y
    hips.position.z += joint.z - place.z
    hips.updateMatrixWorld(true)
    third.copy(none).slerp(trunk, 1/3)
    for (const name of ['spine', 'chest', 'upperChest']) p.turn(name, third)
    // After something further off than the arm is long.
    for (const side of sides) {
      const a = arms[side], target = motion.hands[side], grip = gripOf(a, target)
      if (!grip) continue
      hold(grip, target, 0)
      const from = p.place(a.names[0], start), short = wrist.distanceTo(from) - leaning.from*a.long
      if (short <= 0) continue
      const high = from.y - p.place('spine', next).y
      way.copy(wrist).sub(from).setY(0).normalize()
      p.turn('spine', jointTurn.setFromAxisAngle(arm.set(way.z, 0, -way.x), smooth(2*(target.grasp ?? 1))*Math.min(leaning.most, 1.2*short/high)))
    }
    p.face('neck', wanted.copy(trunk).slerp(head, gazeShares.neck))
    p.face('head', wanted.copy(trunk).slerp(head, 1 - eyes))
    // The eyes go the rest of the way.
    way.set(0, 0, 1).applyQuaternion(turned.copy(wanted).invert().multiply(head))
    face?.look(...withinGaze(Math.atan2(way.x, way.z), Math.asin(clamp(way.y, -1, 1))))
  }

  /** The hand facing `hand` with its wrist at `at`, the elbow toward `toward`. The forearm takes half of the hand's twist. */
  function layArm({ names: [upper, lower, end], long }, at, hand, toward) {
    if (!hand) {
      // A wrist dragged right up to its shoulder still leaves room for the elbow.
      const from = p.place(upper, start), least = .36 * long
      way.subVectors(at, from)
      if (way.lengthSq() < least * least) {
        if (way.lengthSq() < 1e-10) way.set(0, 0, 1)
        at.copy(from).addScaledVector(way.normalize(), least)
      }
    }
    p.reach(upper, lower, end, at, toward)
    const down = p.place(lower, next).sub(p.place(upper, start)).normalize(), bends = p.place(end, last).sub(p.place(lower, start)).normalize(), bent = smooth(4*way.copy(down).cross(bends).length())
    if (bent) {
      // At rest an elbow bends forward, about −X.
      const own = arm.set(-1, 0, 0).applyQuaternion(p.facing(upper, jointTurn)), reached = p.place(end, last)
      p.turn(upper, jointTurn.setFromAxisAngle(down, bent*clamp(elbowTurn.share*Math.atan2(place.copy(own).cross(way).dot(down), own.dot(way)), -elbowTurn.most, elbowTurn.most)))
      p.aim(lower, p.place(end, start), reached)
    }
    // No palm direction requested. Leave the wrist in its rest pose relative to the forearm.
    if (!hand) return
    way.copy(p.place(end, last)).sub(p.place(lower, next)).normalize()
    // Its own rest is along the arm hanging down, whichever way that points now.
    rests.copy(p.facing(lower, jointTurn))
    turned.copy(hand).multiply(rests.invert())
    p.turn(lower, jointTurn.setFromAxisAngle(way, .5*twistOf(turned, way)))
    p.face(end, hand)
  }

  function followWrist({ side, names: [upper], long }) {
    // The collarbone comes along in a long reach, but not for an arm that hangs, however straight.
    const from = p.place(upper, start), root = p.place(side + 'Shoulder', next)
    way.copy(wrist).sub(from)
    const off = way.length(), far = smooth((off/long - shoulder.from)/(1 - shoulder.from))*smooth(1 + way.y/(off || 1))*shoulder.most
    if (far > 0) {
      turned.setFromUnitVectors(way.copy(from).sub(root).normalize(), arm.copy(wrist).sub(root).normalize())
      p.turn(side + 'Shoulder', third.copy(none).slerp(turned, Math.min(1, far/Math.max(2*Math.acos(Math.min(1, Math.abs(turned.w))), 1e-3))))
    }
  }

  function gestureOf(gestures, gesture) {
    if (!Object.hasOwn(gestures, gesture)) throw RangeError('Expected gesture open, point or relaxed')
    return gestures[gesture]
  }

  function poseWrist(a, { wrist: target, gesture }) {
    if (!Number.isFinite(target.x) || !Number.isFinite(target.y) || !Number.isFinite(target.z)) throw RangeError('Expected a finite wrist position')
    const turns = gesture == null ? a.hangs : gestureOf(a.gestures, gesture)
    for (const [name, turn] of turns) joints.get(name).quaternion.copy(turn)
    wrist.copy(target)
    followWrist(a)
    pole.set(.7*a.out, -.6, -1)
    layArm(a, wrist, null, pole)
    clearArm(a, null)
  }

  function poseHeld(a, target, grip) {
    const { side, names: [upper, lower, end], long, along, out } = a, { open, elbow } = target
    hold(grip, target, 0)
    followWrist(a)
    // Never quite straight or folded toward nothing: a hanging arm's elbow is behind it and out.
    pole.copy(elbow).normalize().add(arm.set(.12*out, -.1, -.12))
    // A glass is round, so the hand takes it from where the forearm comes. Not a handle, and not a hand laid down.
    if (target.round ?? round) for (let pass = 0, by = 0; pass < 3; pass++) {
      p.reach(upper, lower, end, wrist, pole)
      const fore = way.copy(p.place(end, last)).sub(p.place(lower, next)), points = arm.copy(along).applyQuaternion(palm)
      fore.addScaledVector(up, -fore.dot(up))
      points.addScaledVector(up, -points.dot(up))
      // The straighter the forearm comes along the glass, the less it says about round it.
      by = clamp(by + roundGrip.share*smooth(fore.length()/long*4)*Math.atan2(place.copy(points).cross(fore).dot(up), points.dot(fore)), -roundGrip.most, roundGrip.most)
      hold(grip, target, by*(1 - smooth(1.5*open)))
    }
    layArm(a, wrist, palm, pole)
    if (grip === a.moving) grip.apply(Math.max(open, 1 - smooth(2*target.grasp - 1)))
    else for (const [name, turn] of grip.closed) joints.get(name).quaternion.copy(turn).slerp(grip.opened.get(name), open)
  }

  const pinches = {}, meet = v()
  /** A free hand: beside them, or flat on or reaching for something, or on their own thigh, or with something small between its fingertips. */
  function poseFree({ side, names, out, hangs, flat, face, turned: toHand, hung, gestures }, { rests: amount, lap, at, along, facing, swing, gesture, pinch, thickness }) {
    if (gesture != null) hangs = flat = gestureOf(gestures, gesture)
    // Plumb, however they lean.
    p.face(names[0], turned.setFromAxisAngle(X, .05 - swing).multiply(wanted.setFromAxisAngle(Z, out*hanging.out)))
    p.turn(names[1], turned.setFromAxisAngle(X, -hanging.elbow - .6*Math.max(0, swing)))
    for (const [name, turn] of hangs) joints.get(name).quaternion.copy(turn)
    if (!amount) return keepOut(side, names, 1)
    for (let i = 0; i < names.length; i++) hung[i].copy(joints.get(names[i]).quaternion)
    facingOf(along, facing, palm).multiply(toHand)
    // From flat, with the middle of the palm where it is asked to be, over open to closed, with the fingertips there.
    const small = clamp(pinch + 1, 0, 1)
    meet.copy(face)
    if (small) meet.lerp((pinches[side] ??= pinchOf(p, side, mesh, size)).pose(joints, clamp(pinch, 0, 1), thickness, place), small)
    wrist.copy(meet).applyQuaternion(palm).negate().add(at)
    const on = sat ? lap : 0
    if (on) {
      place.copy(sat.wrists[side]).applyMatrix4(joints.get(side + 'UpperLeg').matrixWorld)
      wrist.lerp(place, on)
      palm.slerp(turn.copy(p.facing(side + 'UpperLeg', jointTurn)).multiply(sat.hands[side]), on)
    }
    pole.set(.7*out, -.6, -1)
    const away = 1 - amount, beside = smooth((away - clear.hangs)/(1 - clear.hangs))
    if (away) {
      // Out past the thigh and the coat before it goes back, and back before it goes down.
      const down = p.place(names[2], last), bend = p.place(names[1], next).sub(p.place(names[0], start).lerp(down, .5)).normalize(), bulge = Math.sin(Math.PI*away)*size, rise = smooth(away/clear.up)*(1 - smooth((away - clear.up)/(1 - clear.up)))*size
      wrist.set(lerp(wrist.x, down.x, smooth(away/clear.out)) + clear.wide*out*bulge, lerp(wrist.y, down.y, smooth((away - clear.down)/(1 - clear.down))) + clear.lift*rise, lerp(wrist.z, down.z, smooth(away/clear.back)))
      palm.slerp(p.facing(names[2], jointTurn), smooth((away - clear.turns)/(clear.out - clear.turns)))
      pole.normalize().lerp(bend, away)
    }
    layArm(arms[side], wrist, palm, pole)
    if (beside) names.forEach((name, i) => joints.get(name).quaternion.slerp(hung[i], beside))
    for (const [name, turn] of hangs) {
      const bone = joints.get(name).quaternion
      bone.copy(turned.copy(flat.get(name) ?? none).slerp(bone, small))
      if (on) bone.slerp(sat.turns.get(name), on)
      bone.slerp(turn, smooth((away - clear.turns)/(1 - clear.turns)))
    }
    joints.get(names[0]).updateMatrixWorld(true)
    keepOut(side, names, 1 - on*smooth(5*amount - 4))
  }

  /** Moves an empty hand out of their own hips and thighs by `share` of what that takes, as it is turned. */
  function keepOut(side, [upper, lower, end], share) {
    if (!share || !body.wayOut(side, wrist, seated)) return
    palm.copy(p.facing(end, jointTurn))
    const at = p.place(end, last)
    pole.copy(p.place(lower, next)).sub(p.place(upper, start).lerp(at, .5))
    p.reach(upper, lower, end, at.addScaledVector(wrist, share), pole)
    p.face(end, palm)
  }

  // Turn the elbow out first, without losing the target. When the target itself is
  // inside the coat, the host can move the object to the grip we actually reached.
  const shift = v(), centre = v()
  function clearArm({ side, names: [upper, lower, end], out, actual }, grip) {
    const hand = joints.get(end)
    joints.get(side + 'Shoulder').updateMatrixWorld(true)
    hand.getWorldPosition(wrist)
    hand.getWorldQuaternion(palm)
    centre.copy(p.place(upper, start)).lerp(wrist, .5)
    pole.copy(p.place(lower, next)).sub(centre)
    for (let i = 0; i < 10; i++) {
      const blocked = body.wayOut(side, shift, seated, true)
      if (blocked) {
        pole.copy(p.place(lower, next)).sub(centre)
        pole.x += out*shift.length()*2
        if (i > 2) wrist.x += out*shift.length()
        pole.z += Math.max(0, shift.z)
      }
      const inside = body.wayOut(side, shift, seated)
      if (!blocked && !inside) break
      // Leave a little room for the fingers to turn with the forearm as the wrist moves.
      if (inside) wrist.addScaledVector(shift, grip ? 1 : 1 + .005*size / shift.length())
      if (i > 3 && inside) wrist.x += out*shift.length()*.5
      layArm(arms[side], wrist, grip ? palm : null, pole)
    }
    if (!grip) return
    hand.getWorldPosition(actual.at)
    hand.getWorldQuaternion(actual.turn)
    actual.at.add(place.copy(grip.gripAt).applyQuaternion(actual.turn))
    actual.turn.multiply(turn.copy(grip.toGrip).invert())
  }

  function poseLegs({ afoot, feet }) {
    for (const side of sides) {
      const { x, z, yaw, pitch, flex, lift } = feet[side], heads = .5*(yaw + points[side])
      place.set(x, ankleHeight(shoe, pitch, flex) + lift, z)
      pole.set(Math.sin(heads), 0, Math.cos(heads))
      if (sat && afoot < 1) {
        place.lerp(sat.feet[side], 1 - afoot)
        // Forward over the feet while the leg still bears nothing.
        pole.lerp(arm.copy(sat.knees[side]).setY(Math.max(.05*size, sat.knees[side].y)).normalize().add(up.set(0, .35, 0)), 1 - afoot)
      }
      p.reach(side + 'UpperLeg', side + 'LowerLeg', side + 'Foot', place, pole)
      const heading = lerp(side === 'left' ? .1 : -.1, yaw, sat ? afoot : 1), tip = pitch*(sat ? afoot : 1), crossed = sat && (seat.legs ?? 'apart') !== 'apart' ? 1 - afoot : 0
      for (const [name, by] of [['Foot', tip], ['Toes', tip > 0 ? tip*(1 - flex) : tip]]) {
        turned.setFromAxisAngle(Y, heading).multiply(wanted.setFromAxisAngle(X, by))
        p.face(side + name, crossed ? turned.slerp(sat.soles[side], crossed) : turned)
      }
    }
  }

  /** Legs, arms, hands and face, after poseTrunk. */
  function poseLimbs(motion) {
    poseLegs(motion)
    for (const side of sides) {
      const a = arms[side], target = motion.hands[side], grip = gripOf(a, target)
      if (!grip && target.wrist != null) {
        poseWrist(a, target)
        continue
      }
      const reach = grip ? smooth(2*(target.grasp ?? 1)) : 0
      if (reach < 1) {
        poseFree(a, target)
        if (!grip) continue
        for (const entry of a.blend) {
          entry.before.copy(entry.bone.quaternion)
          entry.bone.quaternion.identity()
        }
        joints.get(side + 'Shoulder').updateMatrixWorld(true)
      }
      poseHeld(a, target, grip)
      if (reach < 1) for (const entry of a.blend) entry.bone.quaternion.slerp(entry.before, 1 - reach)
      if (grip === a.moving) clearArm(a, grip)
    }
    face?.set({ smile: clamp(motion.smile, 0, 1), speech: clamp(motion.speech, 0, 1), blink: clamp(motion.blink, 0, 1), browLift: clamp(motion.browLift ?? 0, ...expressionRanges.browLift) })
    for (const bone of moved) bone.quaternion.copy(joints.get(bone.name).quaternion)
    bones[0].position.copy(hips.position)
    // A skirt hangs from the hips by where the legs are, and costs more than all the rest: not again while they are still.
    if (!skirt || legs.every((bone, i) => bone.quaternion.angleTo(hung[i]) < .002)) return
    legs.forEach((bone, i) => hung[i].copy(bone.quaternion))
    root.updateWorldMatrix(true, true)
    skirt.hang()
  }

  return {
    root, mesh, poser: p, held, poseTrunk, poseLimbs, grips: { left: arms.left.actual, right: arms.right.actual },
    /** Where the ankles stand as made, and the shoe under each: sole, heel, ball and toe from the ankle. */
    feet: Object.fromEntries(sides.map(side => { const { x, z } = p.rest.get(side + 'Foot'); return [side, { x, z }] })), shoe,
    /** Both at once. */
    pose(motion) { poseTrunk(motion); poseLimbs(motion) },
    /** The lower lip's edge after poseTrunk, in the figure's frame. Move the glass there, then call poseLimbs. */
    mouthAt: into => joints.get('head').localToWorld(into.copy(mouth)),
    /** For a host's own head: its lower lip from the head's joint. Its eyes are fixed in it, so the neck takes all of a gaze. */
    useMouth(at) { mouth.copy(at); eyes = 0 },
    /** As they were made. */
    reset() {
      moved.forEach((bone, i) => bone.quaternion.copy(started.turns[i]))
      bones[0].position.copy(started.hips)
      skirt?.reset()
      for (const turn of hung) turn.set(0, 0, 0, 0)
      face?.look(0, 0)
      face?.set({ smile: 0, speech: 0, blink: 0, browLift: 0 })
    }
  }
}
