import { Bone, Matrix4, Object3D, Quaternion, Vector3 } from 'three'
import { drain, never } from './steps.js'

// The bones of a figure and the poses they take. At rest every bone has the axes of the
// figure: +X to its left, +Y up and +Z forward. A joint turned here turns all below it.

const v = (x = 0, y = 0, z = 0) => new Vector3(x, y, z)
const clamp = (x, a, b) => Math.min(b, Math.max(a, x))
const digits = ['Index', 'Middle', 'Ring', 'Little'], limb = ['Proximal', 'Intermediate', 'Distal']

/** What a hand can hold: the radius in metres where it is held, as [least, most, default]. */
export const gripRange = [.015, .05, .035]
/** The height of a seat, floor to sitting surface, in metres. */
export const seatRange = [.38, .8, .45]
/** What a seated figure can rest on besides the seat, in metres: a surface and its near edge, and a round ring for the feet. */
export const restRanges = { surface: [.65, 1.2, .75], surfaceEdge: [.15, .5, .26], surfaceTurn: [-60, 60, 0], ringHeight: [.05, .45, .05], ringRadius: [.1, .25, .145] }
/** Which leg lies over the other, and where they cross. */
export const crossings = { apart: null, 'left-knee': ['left', 'knee'], 'right-knee': ['right', 'knee'], 'left-ankle': ['left', 'ankle'], 'right-ankle': ['right', 'ankle'] }

/** Builds the bones from [name, parent index] and joints in metres. */
export function buildBones(list, joints) {
  const bones = new Map(), at = joints.map(j => v(...j))
  list.forEach(([name, parent], i) => {
    const bone = new Bone()
    bone.name = name
    bone.position.copy(at[i])
    if (parent !== null) { bone.position.sub(at[parent]); bones.get(list[parent][0]).add(bone) }
    bones.set(name, bone)
  })
  bones.get(list[0][0]).updateMatrixWorld(true)
  return bones
}

/** Leave a small bend so the joint still has a direction to turn. */
export const reachLimit = (a, b) => (a + b)*.9999

/** Turns joints by where they are in the figure. */
export function poser(bones) {
  const all = [...bones.values()], hips = all[0], rest = new Map(all.map(b => [b.name, b.getWorldPosition(v())]))
  // A live arm reaches several times in one frame. Reuse its working coordinates.
  const place = (name, into = v()) => bones.get(name).getWorldPosition(into)
  const facing = (name, into = new Quaternion()) => bones.get(name).getWorldQuaternion(into)
  const parent = new Quaternion(), world = new Quaternion(), delta = new Quaternion()
  const origin = v(), start = v(), finish = v(), root = v(), line = v(), side = v(), targetJoint = v(), current = v()
  const face = (name, turn) => {
    const bone = bones.get(name)
    bone.quaternion.copy(bone.parent?.isBone ? bone.parent.getWorldQuaternion(parent).invert().multiply(turn) : turn)
    bone.updateMatrixWorld(true)
  }
  const turn = (name, by) => face(name, facing(name, world).premultiply(by))
  const bend = (name, axis, angle) => turn(name, new Quaternion().setFromAxisAngle(v(...axis).normalize(), angle))
  /** Turns a bone so that the way from its joint to one point becomes the way to another. */
  const aim = (name, from, to) => {
    place(name, origin)
    turn(name, delta.setFromUnitVectors(start.subVectors(from, origin).normalize(), finish.subVectors(to, origin).normalize()))
  }
  const move = (x, y, z) => { hips.position.add(v(x, y, z)); hips.updateMatrixWorld(true) }
  /** Two bones reach a target, or as near as they are long, with the middle joint toward pole. */
  const reach = (upper, lower, end, target, pole) => {
    place(upper, root)
    const a = rest.get(upper).distanceTo(rest.get(lower)), b = rest.get(lower).distanceTo(rest.get(end))
    line.subVectors(target, root)
    const d = clamp(line.length(), Math.abs(a - b)*1.001, reachLimit(a, b)), u = line.normalize()
    side.copy(pole).addScaledVector(u, -pole.dot(u)).normalize()
    const along = (a*a - b*b + d*d)/(2*d)
    aim(upper, place(lower, current), targetJoint.copy(root).addScaledVector(u, along).addScaledVector(side, Math.sqrt(Math.max(0, a*a - along*along))))
    aim(lower, place(end, current), root.addScaledVector(u, d))
  }
  return { bones, rest, place, facing, face, turn, bend, aim, move, reach }
}

/** A poser on copies of these bones, unturned and in the figure's own frame, however the host turns or scales it. Turns are copied back from there. */
export function neutral(bones) {
  const copy = new Map()
  for (const bone of bones) {
    const joint = bone.clone(false)
    joint.quaternion.identity()
    copy.set(joint.name, joint)
    if (bone.parent.isBone) copy.get(bone.parent.name).add(joint)
  }
  return poser(copy)
}

/** The thigh, the shin and the foot, with the sole along heading and tilted by pitch. */
export function placeFoot(p, side, ankle, { heading, pitch = 0, knee }) {
  const ahead = v(Math.sin(heading), 0, Math.cos(heading))
  p.reach(side + 'UpperLeg', side + 'LowerLeg', side + 'Foot', ankle, knee ?? ahead)
  p.face(side + 'Foot', new Quaternion().setFromAxisAngle(v(ahead.z, 0, -ahead.x), -pitch))
}

/** The foot's own heading at rest. */
export const headingOf = ({ rest }, side) => { const d = rest.get(side + 'Toes').clone().sub(rest.get(side + 'Foot')); return Math.atan2(d.x, d.z) }

// The hand's own directions at rest: out along the fingers, from little to index finger, and out of the palm.
export function handFrame({ rest }, side) {
  const at = name => rest.get(side + name), s = side === 'left' ? 1 : -1
  const along = at('MiddleProximal').clone().sub(at('Hand')).normalize(), across = at('IndexProximal').clone().sub(at('LittleProximal'))
  across.addScaledVector(along, -across.dot(along)).normalize()
  // Left fingers forward (+Z), index edge up (+Y): the palm faces inward (-X).
  return { along, across, palm: along.clone().cross(across).multiplyScalar(s) }
}
const basis = (along, across) => new Matrix4().makeBasis(along, across, along.clone().cross(across))

/** Lays the hand along one direction, with its index side toward another. The forearm takes half of the twist. */
export function layHand(p, side, along, across) {
  const own = handFrame(p, side), to = across.clone().addScaledVector(along, -across.dot(along)).normalize()
  const wanted = new Quaternion().setFromRotationMatrix(basis(along.clone().normalize(), to).multiply(basis(own.along, own.across).transpose()))
  const arm = side + 'LowerArm', hand = side + 'Hand', way = p.place(hand).sub(p.place(arm)).normalize()
  const twist = wanted.clone().multiply(p.facing(arm).invert())
  if (twist.w < 0) twist.set(-twist.x, -twist.y, -twist.z, -twist.w)
  p.turn(arm, new Quaternion().setFromAxisAngle(way, Math.atan2(v(twist.x, twist.y, twist.z).dot(way), twist.w)))
  p.face(hand, wanted)
}

/**
 * Closes a hand round an upright stem, glass or mug of the given radius until the skin
 * touches it. skin() gives the points of the hand as posed, as [bone name, points].
 * Returns an empty object at the middle of the grip, with +Y along what is held.
 */
export function closeHand(p, side, radius, size, skin) { return drain(closeHandSteps(p, side, radius, size, skin)) }

export function* closeHandSteps(p, side, radius, size, skin, spent = never) {
  const own = handFrame(p, side), turned = p.facing(side + 'Hand'), [along, axis, palm] = [own.along, own.across, own.palm].map(d => d.clone().applyQuaternion(turned))
  const knuckle = p.place(side + 'MiddleProximal'), thumb = ['Metacarpal', 'Proximal', 'Distal'].map(part => side + 'Thumb' + part)
  const fingers = digits.map(digit => limb.map(part => side + digit + part)), rooms = new Map([...fingers, thumb].map(names => [names, .008*size]))
  let deep = .012*size, middle
  const flat = q => { const d = q.clone().sub(middle); return [d.dot(along), d.dot(palm), d.dot(axis)] }
  // The end of each bone lies on a circle round what is held. The fingers go round it, the thumb the other way.
  const wrap = (names, way, level) => {
    const long = names.slice(1).map((name, i) => p.rest.get(name).distanceTo(p.rest.get(names[i])))
    long.push(long.at(-1)*.95)
    for (const name of names) p.bones.get(name).quaternion.identity()
    let before = way < 0 ? 0 : null
    names.forEach((name, i) => {
      const at = p.place(name), [x, y, z] = flat(at), d = Math.hypot(x, y), rise = clamp(level(z) - z, -.6*long[i], .6*long[i]), l = Math.sqrt(long[i]**2 - rise*rise), to = radius + rooms.get(names)
      let angle = Math.atan2(-y, -x) + way*Math.acos(clamp((d*d + l*l - to*to)/(2*d*l), -1, 1))
      // No joint bends further than a finger can, or backwards.
      if (before !== null) { const by = Math.atan2(Math.sin(angle - before), Math.cos(angle - before)); angle = before - way*clamp(-way*by, -.05, way < 0 ? [1.5, 1.7, 1.1][i] : .9) }
      before = angle
      const next = at.clone().addScaledVector(along, l*Math.cos(angle)).addScaledVector(palm, l*Math.sin(angle)).addScaledVector(axis, rise)
      // The way the bone points now: to the next joint, or straight on from the last one.
      const tip = i < names.length - 1 ? p.place(names[i + 1]) : at.clone().add(p.rest.get(name).clone().sub(p.rest.get(names[i - 1])).applyQuaternion(p.facing(name)))
      p.aim(name, tip, next)
    })
  }
  // A small radius can make the thumb jump from one side of the surface
  // to the other. Bracket contact once the palm has settled.
  let lo = 0, hi = .03*size
  for (let pass = 0; pass < 13; pass++) {
    if (spent()) yield
    middle = knuckle.clone().addScaledVector(palm, radius + deep).addScaledVector(along, -Math.min(.012*size, radius*.6))
    if (pass <= 5) for (const names of fingers) wrap(names, -1, z => z)
    const index = flat(p.place(side + 'IndexProximal'))[2]
    wrap(thumb, 1, () => index*.9)
    if (pass === 12) break
    const gaps = new Map(skin().map(([name, points]) => [name, Math.min(...points.map(q => { const [x, y, z] = flat(v(...q)); return Math.abs(z) < .08*size ? Math.hypot(x, y) - radius : Infinity })) + .0005]))
    const least = names => Math.min(...names.map(name => gaps.get(name) ?? Infinity))
    // The ball of the thumb belongs to the palm, which moves what is held.
    const room = rooms.get(thumb), gap = least(thumb.slice(1))
    if (pass >= 5) {
      if (Math.abs(gap) < .00025) break
      if (gap < 0) lo = room
      else hi = room
      rooms.set(thumb, (lo + hi) / 2)
    } else {
      for (const names of fingers) rooms.set(names, clamp(rooms.get(names) - .8*least(names), .001, .03*size))
      deep = clamp(deep - .8*least([side + 'Hand', thumb[0]]), .002, .04*size)
    }
  }
  const grip = new Object3D()
  grip.name = side + 'Grip'
  grip.quaternion.setFromUnitVectors(v(0, 1, 0), axis)
  grip.position.copy(middle)
  return grip
}

/** Lifts a hand in front of the chest to hold something upright. */
export function liftHand(p, side, size, separation = 0) {
  const s = side === 'left' ? 1 : -1, shoulder = p.place(side + 'UpperArm'), lean = p.facing('upperChest')
  const wrist = shoulder.clone().add(v(-s*.035, -.235, .255).multiplyScalar(size).applyQuaternion(lean))
  // Over a table, what is held keeps above it.
  if (p.above) wrist.y = Math.max(wrist.y, p.above)
  // Leave room between the two objects as both palms face the centre.
  wrist.x += s*separation
  p.reach(side + 'UpperArm', side + 'LowerArm', side + 'Hand', wrist, v(s*.55, -1, -.6))
  const way = p.place(side + 'Hand').sub(p.place(side + 'LowerArm')).normalize()
  layHand(p, side, v(way.x - s*.12, way.y*.35, way.z).normalize(), v(0, 1, 0))
}

/** Lifts a hand and closes its fingers round a cylinder. */
export function holdUp(p, side, radius, size, skin, both = false) { return drain(holdUpSteps(p, side, radius, size, skin, both)) }

export function* holdUpSteps(p, side, radius, size, skin, both = false, spent = never) {
  liftHand(p, side, size, both ? radius : 0)
  return yield* closeHandSteps(p, side, radius, size, skin, spent)
}

// The least amount from lo to hi that is clear, or null. It may stop being clear further on. clear() is made in steps.
function* least(lo, hi, clear, steps = 5, parts = 1) {
  if (yield* clear(lo)) return lo
  let k = 1
  while (!(yield* clear(lo + (hi - lo)*k/parts))) if (++k > parts) return null
  ;[lo, hi] = [k - 1, k].map(k => lo + (hi - lo)*k/parts)
  for (let i = 0; i < steps; i++) { const mid = (lo + hi)/2; if (yield* clear(mid)) hi = mid; else lo = mid }
  yield* clear(hi)
  return hi
}

// Lays the thigh and the shin along two ways. The thigh turns about its own line until the knee bends that way.
function layLeg(p, side, thigh, shin) {
  const [upper, lower, end] = ['UpperLeg', 'LowerLeg', 'Foot'].map(part => side + part)
  for (const name of [upper, lower]) p.bones.get(name).quaternion.identity()
  p.bones.get(upper).updateMatrixWorld(true)
  p.aim(upper, p.place(lower), p.place(upper).add(thigh))
  const u = thigh.clone().normalize(), flat = d => d.addScaledVector(u, -d.dot(u)).normalize()
  const front = flat(v(0, 0, 1).applyQuaternion(p.facing(upper))), to = flat(shin.clone().negate())
  p.turn(upper, new Quaternion().setFromAxisAngle(u, Math.atan2(front.clone().cross(to).dot(u), front.dot(to))))
  p.aim(lower, p.place(end), p.place(lower).add(shin))
}

/**
 * Crosses one leg over the other, which already stands where it is planted. At the knee the upper thigh
 * comes to rest on the lower one, and the shin hangs clear of it. At the ankle the shins cross in front.
 * between.stack() is how far the thighs reach into each other at the knee, straight down, between.gap(from)
 * how far the upper leg keeps from the other from a share of the way from hip to knee and on, between.feet() the feet, and
 * between.floor() how high its foot hangs. The first two are made in steps. Returns what is wrong, if anything.
 */
function* crossLeg(p, size, side, where, between, spread) {
  const s = side === 'left' ? 1 : -1, under = s > 0 ? 'right' : 'left', length = (a, b) => p.rest.get(side + a).distanceTo(p.rest.get(side + b))
  const thigh = length('UpperLeg', 'LowerLeg'), hip = p.place(side + 'UpperLeg'), knee = p.place(under + 'LowerLeg'), foot = p.place(under + 'Foot')
  if (where === 'ankle') {
    const step = yield* least(.05*size, .4*size, function* (ahead) {
      const at = v(foot.x - s*.12*size, foot.y, foot.z + ahead)
      placeFoot(p, side, at, { heading: -s*.1, knee: v(s*(spread + (between.skirted ? .05 : .25)), 1, 1) })
      return p.place(side + 'Foot').distanceTo(at) < .002 && (yield* between.gap(1.1)) > .0015 - between.slack && (yield* between.gap(.35)) > -.012 - between.slack && between.feet() > .001
    }, 2, 7)
    return step === null ? 'The ankles do not clear each other here. Choose another height for the seat' : ''
  }
  let lift = .13*size, over = .05, tilt = .4
  const lay = () => {
    // The hollow of the knee lies on the far side of the other knee, and the shin hangs on past it.
    const x = knee.x - s*(over)*size - hip.x, y = knee.y + lift - hip.y
    layLeg(p, side, v(x, y, Math.sqrt(Math.max(.01, thigh*thigh - x*x - y*y))), v(-s*(.1 + 2*over), -Math.cos(tilt), Math.sin(tilt)))
    // A foot that carries nothing drops a little.
    p.face(side + 'Foot', new Quaternion().setFromAxisAngle(v(0, 1, 0), -s*.2).multiply(new Quaternion().setFromAxisAngle(v(1, 0, 0), .32 - .5*tilt)))
  }
  // What the flesh gives where the knees meet.
  for (let i = 0; i < 4; i++) { lay(); lift = clamp(lift + (yield* between.stack()) - (.03 + between.soft)*size, .06*size, .28*size) }
  for (tilt of [.4, .5, .6, .7, .8, .9, 1]) if ((yield* least(.05, .11, function* (by) { over = by; lay(); return (yield* between.gap(1.35)) > -between.give*size && between.floor() > .01 })) !== null) return ''
  return 'The upper leg does not hang clear of the other here. Raise the seat'
}

/**
 * Lowers a hand until the palm lies on what gap() measures, as a map from bone to metres, then each finger until its
 * skin meets it. gap() is made in steps. place(height) puts the wrist there and returns the way the hand points.
 */
function* layPalm(p, side, size, { height, gap: measure, place, thumb, flat, fresh = flat, roll = 0, inner = v(side === 'left' ? -1 : 1, 0, 0) }, spent) {
  const s = side === 'left' ? 1 : -1
  const bends = new Map(digits.flatMap(digit => limb.map((part, i) => [side + digit + part, (flat ? [.4, .36, .2] : [.12, .30, .16])[i]])))
  let lift = 0, ball = 0
  const lay = () => {
    for (const name of [...bends.keys(), ...fresh ? ['Metacarpal', 'Proximal'].map(part => side + 'Thumb' + part) : []]) p.bones.get(name).quaternion.identity()
    const along = place(height)
    // The palm down: the index finger lies on the inside.
    layHand(p, side, along, inner.clone().setY(roll))
    const across = handFrame(p, side).across.applyQuaternion(p.facing(side + 'Hand')).toArray()
    for (const [name, by] of bends) p.bend(name, across, s*by)
    // The ball of the thumb lifts out to the side.
    if (fresh) p.bend(side + 'ThumbMetacarpal', along.toArray(), -s*ball)
    if (thumb) p.bend(side + 'ThumbProximal', along.toArray(), -s*lift)
  }
  const depth = gap => -Math.min(0, ...gap.values())
  let best
  for (let pass = 0; pass < 22; pass++) {
    if (spent()) yield
    lay()
    if (pass === 21) break
    const gap = yield* measure(), deep = depth(gap)
    // Once the hand is down. On a fold or a thin thigh the last passes can go back and forth.
    if (pass > 10 && !(deep >= best?.deep)) best = { deep, height, lift, ball, bends: new Map(bends) }
    const palm = Math.min(gap.get(side + 'Hand'), fresh ? Infinity : gap.get(side + 'ThumbMetacarpal'))
    height -= .7*palm
    if (fresh) ball = clamp(ball - .25*(Math.min(gap.get(side + 'ThumbMetacarpal'), flat ? Infinity : gap.get(side + 'ThumbProximal')) - .001)/(.05*size), 0, .8)
    if (thumb) lift = clamp(lift - (fresh ? .2 : .5)*(gap.get(side + 'ThumbDistal') - .001)/(.05*size), fresh ? -.6 : 0, .9)
    // A joint lifts all that lies too deep beyond it.
    for (const digit of digits) (flat ? limb.slice(0, 1) : limb).forEach((part, i) => {
      const name = side + digit + part, ahead = Math.min(...limb.slice(i).map(part => gap.get(side + digit + part)))
      bends.set(name, clamp(bends.get(name) - .5*clamp((ahead < 0 || flat ? ahead : gap.get(name) - .001)/(.045*size), -.5, .4), fresh && !flat ? -.3 : -.15, flat ? 1.1 : .8))
    })
  }
  // A finger left this deep in the cloth takes the best of those passes instead.
  const left = depth(yield* measure())
  if (left > .004 && best.deep < left) {
    ({ height, lift, ball } = best)
    for (const [name, by] of best.bends) bends.set(name, by)
    lay()
  }
  // A hard surface carries the hand by what lies lowest. Cloth and skin give a little.
  if (fresh) for (let i = 0; i < 2; i++) {
    const lowest = Math.min(...(yield* measure(true)).values())
    height -= flat ? lowest : Math.min(0, lowest + .002)
    lay()
  }
  return height
}

const short = (ring, seat) => `The feet do not reach a ring at ${ring.y} m from a seat at ${seat} m. Raise the ring or lower the seat`

// Where the wrist goes on a surface: before the shoulder, or as much further over the edge as the hand needs.
function wristOn(p, side, size, { top, edge, turn, straight = .94 }) {
  const s = side === 'left' ? 1 : -1, shoulder = p.place(side + 'UpperArm'), length = (a, b) => p.rest.get(side + a).distanceTo(p.rest.get(side + b))
  const reach = straight*(length('UpperArm', 'LowerArm') + length('LowerArm', 'Hand')), near = edge + .035*size, x = s*.165*size, level = reach*reach - (top + .03*size - shoulder.y)**2
  if (!turn) {
    // Just inside the edge or a little ahead of the shoulder, so the rest of the table stays free, and no further than the arm goes.
    const far = shoulder.z + Math.sqrt(Math.max(0, level - (x - shoulder.x)**2))
    return { shoulder, wrist: v(x, 0, Math.max(near, Math.min(far, shoulder.z + .2*size))), fits: far >= near }
  }
  // Straight in over an edge that runs aslant. Along it the wrist stays as near the shoulder as it can.
  const ahead = v(Math.sin(turn), 0, Math.cos(turn)), wrist = v(x, 0, shoulder.z + .2*size), over = near - wrist.dot(ahead)
  if (over > 0) wrist.addScaledVector(ahead, over)
  const off = wrist.clone().sub(shoulder).setY(0), beside = off.clone().addScaledVector(ahead, -off.dot(ahead)), room = Math.sqrt(Math.max(0, level - off.dot(ahead)**2))
  if (beside.length() > .6*room) wrist.addScaledVector(beside, .6*room/beside.length() - 1)
  return { shoulder, wrist, fits: level > off.dot(ahead)**2 }
}

// For a surface further off the arm goes straighter, and the trunk leans until every hand in rest reaches it, no more
// than 30 degrees. The head stays level.
function leanTo(p, sides, size, board) {
  const across = [Math.cos(board.turn), 0, -Math.sin(board.turn)], fits = () => sides.every(side => wristOn(p, side, size, board).fits)
  if (!fits()) board.straight = .985
  for (let lean = 0; lean < .52 && !fits(); lean += .02) {
    for (const [name, by] of [['spine', .15], ['chest', .45], ['upperChest', .4], ['neck', -.25], ['head', -.45]]) p.bend(name, across, .02*by)
  }
}

/** Lays a hand flat on a level surface, with the elbow as low as the surface's edge lets the arm hang. */
function* restHand(p, side, size, board, gap, spent) {
  const { top, edge, turn, arm } = board, s = side === 'left' ? 1 : -1, { shoulder, wrist, fits } = wristOn(p, side, size, board), round = new Quaternion().setFromAxisAngle(v(0, 1, 0), turn)
  if (top > shoulder.y - .06*size) throw RangeError(`A surface at ${top} m is too high to rest a hand on from this seat. The shoulder is at ${shoulder.y.toFixed(2)} m`)
  if (!fits) throw RangeError(`The ${side} hand does not reach a surface at ${top} m with its edge ${edge} m ahead. Bring it nearer`)
  const inner = v(-s, 0, 0).applyQuaternion(round)
  let swing = .25
  const place = height => {
    p.reach(side + 'UpperArm', side + 'LowerArm', side + 'Hand', wrist.setY(height), v(s*Math.sin(swing), -Math.cos(swing), -.2).applyQuaternion(round))
    // The hand goes on from the forearm, a little straighter ahead.
    const way = p.place(side + 'Hand').sub(p.place(side + 'LowerArm')).setY(0).normalize()
    return way.lerp(v(-s*.12, 0, 1).applyQuaternion(round), .45).normalize().setY(-.06).normalize()
  }
  const height = yield* layPalm(p, side, size, { height: top + .03*size, gap, place, thumb: true, flat: true, inner }, spent)
  const free = () => arm(side) > .001
  if (free()) return
  if ((yield* least(.25, 1.75, function* (by) { if (spent()) yield; swing = by; layHand(p, side, place(height), inner); return free() })) === null)
    throw RangeError(`The ${side} arm does not clear the edge of a surface at ${top} m. Lower it, raise the seat or move the edge`)
  swing += .02
  yield* layPalm(p, side, size, { height, gap, place, thumb: true, flat: true, inner }, spent)
}

/**
 * Sits down with the soles on the floor, or hanging when the seat is too high for them.
 * under() gives the lowest point of the lap as posed, over(x, z) its height at a place, and
 * gaps(side) how far each part of the hand is from the cloth, as a map from bone to metres.
 * lap is how far from hip to knee a hand lies on its thigh, unless the knees are crossed or there is a board.
 * rested() are steps to take once the legs lie still. In a skirt knees is how far from the middle they go when the legs meet. Its cloth spans the thighs and carries the thumbs too.
 *
 * plan holds what differs from that: crossing [side, 'knee' or 'ankle'] with between to measure the legs, press() to
 * let them give where they lie on each other, ring { y, radius, tube, z, lift(side) } for the feet, and board { top, edge, turn, arm(side), free(side) }
 * with the hands in rest flat on it. A rest out of reach throws a RangeError.
 * between and press() are made in steps.
 */
export function sit(p, seat, size, { gaps, ...surfaces }) {
  drain(sitSteps(p, seat, size, { ...surfaces, * gaps(...of) { return gaps(...of) } }))
}

/** The same in steps. Here gaps(side) is made in steps too. */
export function* sitSteps(p, seat, size, { under, over, gaps, hands, knees, rested, lap = .52, plan = {} }, spent = never) {
  const sides = ['left', 'right'], ankle = p.rest.get('leftFoot').y, start = p.place('hips')
  const { crossing, between, ring, board, rest = [] } = plan, raise = { left: 0, right: 0 }
  p.bend('hips', [1, 0, 0], -.16)
  for (const [name, by] of [['spine', .05], ['chest', .06], ['upperChest', .05], ['neck', .02]]) p.bend(name, [1, 0, 0], by)
  // The leg that carries the other stands nearer the middle, with crossed ankles a little further out.
  const plant = (side, where, spread) => {
    const s = side === 'left' ? 1 : -1, hip = p.place(side + 'UpperLeg'), at = name => p.rest.get(side + name)
    const thigh = at('UpperLeg').distanceTo(at('LowerLeg')), shin = at('LowerLeg').distanceTo(at('Foot')), low = where === 'ankle'
    const rise = clamp(ankle + shin*.995 - hip.y, -.12*thigh, .6*thigh), out = Math.sqrt(thigh*thigh - rise*rise)
    // Tucked back as far as the seat lets the calf go.
    const foot = v(s*(low ? -.02 : .05)*size, Math.max(ankle, hip.y + rise - shin*.999 - (low ? .025*size : 0)), Math.max(hip.z + out + (low ? -.16 : -.05)*size, plan.front + (.055 + tuck)*size))
    placeFoot(p, side, foot, { heading: s*(low ? -.08 : .1), knee: v(s*(low ? spread : -.2), 1, 1) })
  }
  // A foot on the ring, with the tube just ahead of the heel, or under the ball of a foot that points down.
  let tip = 0, tuck = 0
  const hook = (side, spread) => {
    const s = side === 'left' ? 1 : -1, at = name => p.rest.get(side + name), hip = p.place(side + 'UpperLeg')
    const thigh = at('UpperLeg').distanceTo(at('LowerLeg')), shin = at('LowerLeg').distanceTo(at('Foot')), heading = s*.1
    const on = (.3 + (tip && .55))*Math.hypot(at('Toes').x - at('Foot').x, at('Toes').z - at('Foot').z), ahead = on*Math.cos(tip) - ankle*Math.sin(tip), x = s*.55*ring.radius, z = ring.z + ring.radius*Math.sqrt(1 - .55**2)
    const knee = v(crossing ? -s*.2 : (knees === undefined ? s*.1 : s*Math.max(knees, .06*size) - hip.x) + s*spread, 1, 1), foot = v(x - ahead*Math.sin(heading), ring.y + ring.tube + ankle*Math.cos(tip) + on*Math.sin(tip) + raise[side], z - ahead*Math.cos(heading))
    placeFoot(p, side, foot, { heading, pitch: -tip, knee })
    const rise = (p.place(side + 'LowerLeg').y - hip.y)/thigh
    if (foot.distanceTo(hip) > .999*(thigh + shin) || rise < -.65) return short(ring, seat)
    if (rise > .5) return `A ring at ${ring.y} m lifts the knees too high over a seat at ${seat} m. Lower the ring or raise the seat`
    const lift = ring.lift(side)
    raise[side] += lift
    foot.y += lift
    placeFoot(p, side, foot, { heading, pitch: -tip, knee })
  }
  const legs = function* (planned) {
    if (spent()) yield
    if (planned) {
      const planted = crossing ? sides.filter(side => side !== crossing[0]) : sides
      // Wide cloth needs the knees further apart before the ankles can cross, and full thighs before the feet stand on a ring.
      const spreads = !crossing ? [0, .15, .3, .5, .8, 1.2] : crossing[1] !== 'ankle' ? [0] : knees === undefined ? [.35, .6, .9, 1.3, 1.8] : [0, .1, .2, .35, .6, .9, 1.3, 1.8], last = spreads.at(-1)
      for (const spread of spreads) {
        if (spent()) yield
        const wrong = [...planted.map(side => ring ? hook(side, spread) : plant(side, crossing[1], spread)), crossing && (yield* crossLeg(p, size, ...crossing, between, spread))].find(Boolean)
        if (!wrong && !crossing && spread !== last && (yield* between.gap(.35)) < .001) continue
        if (!wrong || spread === last) return wrong
      }
    }
    for (const side of sides) {
      const s = side === 'left' ? 1 : -1, hip = p.place(side + 'UpperLeg'), at = name => p.rest.get(side + name)
      const thigh = at('UpperLeg').distanceTo(at('LowerLeg')), shin = at('LowerLeg').distanceTo(at('Foot'))
      const rise = clamp(ankle + shin*.995 - hip.y, -.12*thigh, .6*thigh), out = Math.sqrt(thigh*thigh - rise*rise), x = hip.x + s*.03*size
      const skirted = knees !== undefined, stance = skirted ? s*Math.max(knees, .055*size) : x + s*.01*size
      const foot = v(stance, Math.max(ankle, hip.y + rise - shin*.999), hip.z + out + .015*size)
      placeFoot(p, side, foot, { heading: s*(skirted ? .05 : .12), knee: skirted ? v(s*knees - hip.x, rise, out) : v(s*.10, 1, 1) })
    }
  }
  yield* legs()
  // Down until the lap rests on the seat, which gives a little.
  for (let i = 0; i < 3; i++) { p.move(0, seat - .012 - under(), 0); yield* legs() }
  p.move(start.x - p.place('hips').x, 0, 0)
  if (crossing || ring) {
    // From there the legs go where they are to rest, and the lap follows them.
    // Who has short legs for the ring points the toes down to it, and then sits further out on the seat.
    const at = p.place('hips')
    let wrong
    for (const [down, ahead, out = 0] of ring ? [[0, 0], [.3, 0], [.6, 0], [.6, .04], [.75, .08], [.75, .12], [.75, .14]] : [[0, 0], [0, 0, .03], [0, .04, .03], [0, .08, .03], [0, .04, .06], [0, .08, .06]]) {
      tip = down
      tuck = out
      p.move(0, at.y - p.place('hips').y, at.z + ahead - p.place('hips').z)
      raise.left = raise.right = 0
      wrong = yield* legs(true)
      for (let i = 0; i < 3; i++) { p.move(0, seat - .012 - under(true), 0); if (spent()) yield; wrong = yield* legs(true) }
      if (spent()) yield
      // Thighs that slope down over the edge would lift the body off the seat.
      if (!wrong && p.place('hips').y - at.y > (ring ? .06 : .05)*size) wrong = ring ? short(ring, seat) : `The ankles do not cross under a seat at ${seat} m without lifting the body. Choose another height`
      if (!wrong && between.pad() < -.002) wrong = ring ? `The calves meet the seat at ${seat} m with the feet on a ring at ${ring.y} m. Lower the ring or raise the seat` : `The calves meet the front of the seat at ${seat} m. Lower the seat`
      if (!wrong) break
    }
    if (wrong) throw RangeError(wrong)
    if (plan.press) yield* plan.press()
  }
  if (rested) yield* rested()
  if (board) leanTo(p, rest, size, board)
  for (const side of rest) yield* restHand(p, side, size, board, () => gaps(side, board.top), spent)
  // Over crossed knees the hand on its own thigh finds its place first.
  for (const side of crossing?.[1] === 'knee' ? [...hands].sort((a, b) => (b === crossing[0]) - (a === crossing[0])) : hands) {
    if (rest.includes(side)) continue
    const lay = function* (share, turn) {
      const s = side === 'left' ? 1 : -1, hip = p.place(side + 'UpperLeg'), knee = p.place(side + 'LowerLeg'), on = hip.clone().lerp(knee, share)
      const way = knee.clone().sub(hip).normalize(), along = v(way.x - s*(knees === undefined ? .22 : .1), 0, way.z).normalize(), wrist = on.clone()
      if (turn) along.lerp(v(-s, 0, .3), turn).normalize()
      const top = t => { const q = on.clone().addScaledVector(along, t); return over(q.x, q.z) }
      // With the knees together the hands lie further out, clear of each other.
      if (knees !== undefined) { on.x += s*.018*size; wrist.copy(on) }
      const elbow = v(s*.7, -.6, -1)
      // The first place where the arm is clear of the body, or else the best one.
      const settle = function* (lay) {
        const own = elbow.clone(), tries = [0, .5, 1].flatMap(out => [0, .2, .4, .6, .8, 1, 1.2, 1.4].map(by => [by, out])), free = []
        // A full body takes the elbow further out and ahead.
        const place = ([by, out]) => { elbow.copy(own).add(v(0, .5*out, .8*out)); lay(by) }
        for (const at of tries) { place(at); free.push(yield* between.arm(side)); if (free.at(-1) >= .004) return }
        place(tries[free.indexOf(Math.max(...free))])
      }
      // Over crossed knees one hand lies along the upper thigh and the other across it.
      const folded = crossing?.[1] === 'knee'
      if (folded) {
        const upper = crossing[0]
        if (side === upper) elbow.set(s, -.55, 0)
        const thigh = p.place(upper + 'UpperLeg'), end = p.place(upper + 'LowerLeg'), across = { along: v(-s*.8, 0, .6), at: .86 }
        yield* settle(by => {
          if (side === upper) { on.lerpVectors(thigh, end, .46 + .4*by).x += s*.06*size; along.set(.6*way.x, 0, way.z).normalize() }
          else { along.copy(across.along); on.lerpVectors(thigh, end, across.at + .14*by).addScaledVector(along, -.075*size) }
          wrist.copy(on).y = Math.max(end.y, top(.03*size)) + .03*size
          p.reach(side + 'UpperArm', side + 'LowerArm', side + 'Hand', wrist, elbow)
          layHand(p, side, along, v(-s, 0, 0))
        })
      } else if (between) {
        const own = on.clone()
        yield* settle(by => {
          on.copy(own).addScaledVector(way, .1*by*size).x += s*.03*by*size
          wrist.copy(on).y = top(.03*size) + .03*size
          p.reach(side + 'UpperArm', side + 'LowerArm', side + 'Hand', wrist, elbow)
          layHand(p, side, along, v(-s, 0, 0))
        })
      }
      if (spent()) yield
      const near = top(.03*size)
      if (spent()) yield
      const far = top(.13*size), slope = clamp((far - near)/(.1*size), -.5, .5)
      along.y = slope; along.normalize()
      // On a round thigh the hand tips to the side with it.
      const beside = by => { const q = on.clone().addScaledVector(along, .09*size); return over(q.x + s*by*along.z, q.z - s*by*along.x) }
      const roll = between ? clamp((beside(-.035*size) - beside(.035*size))/(.07*size), -.7, .7) : 0
      let height = near - .03*size*slope + .026*size
      // Cut cloth stands further off the thigh than a fitted one, so the fingers need more passes to settle.
      yield* layPalm(p, side, size, { height, gap: every => gaps(side, undefined, every), thumb: knees !== undefined || !!between, fresh: !!between, roll, place: height => {
        p.reach(side + 'UpperArm', side + 'LowerArm', side + 'Hand', wrist.setY(height), elbow)
        return along
      } }, spent)
    }
    // Under a low table the hand draws back on the thigh, and then turns in over the lap, to stay outside the edge.
    if (!board) yield* lay(lap, 0)
    else {
      let fits = false
      for (const at of [[.52, 0], [.44, 0], [.36, 0], [.28, 0], [.36, .5], [.32, .5]]) {
        yield* lay(...at)
        if (fits = board.free(side) > 0 && (yield* between.arm(side)) > -.002) break
      }
      // Without room for that, the arm hangs beside the seat as it does when standing.
      if (!fits) for (const [name, bone] of p.bones) if (name.startsWith(side) && /Arm|Hand|Thumb|Index|Middle|Ring|Little/.test(name)) bone.quaternion.identity()
      if (!fits) p.bones.get('hips').updateMatrixWorld(true)
    }
    if (between) yield* plan.laid(side)
  }
}
