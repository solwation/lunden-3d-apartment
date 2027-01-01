import { CatmullRomCurve3, Matrix4, Object3D, Quaternion, Vector3 } from 'three'
import { handFrame, liftHand } from './skeleton.js'
import { drain, never } from './steps.js'

// Closes a hand round the real outline of a glass. Every joint of every finger turns until the
// skin beyond it meets the wall, the foot or the handle, the knuckle first, as a hand closes.
// Lengths in metres. The way it closes comes from UntappdBolaget's bar.

const fingers = ['Index', 'Middle', 'Ring', 'Little'], joints = ['Proximal', 'Intermediate', 'Distal'], thumb = ['Metacarpal', 'Proximal', 'Distal']
// How far each joint may close, and the least a step can be (radians).
const FINGER = [1.5, 1.85, 1.3], THUMB = [.9, 1, 1.3], STEP = .06
/** The skin that a joint folds reaches this far along its bone. It already lies on the glass. */
const CREASE = .4
/** Between skin and glass while a joint closes, and how far a fold may give. */
const AIR = .0004, GIVE = .0006

/**
 * How a hand takes what it holds, for a figure 1.75 m tall. `back`: the axis lies this far behind the knuckles.
 * `off`: and this far under the palm at least. `lean`: how much the fingers rise round it. `spread`: how much of the
 * rested fingers' spread is left. `thumb`: where round the glass, from the palm, the thumb goes, `low` under the
 * index finger. `over`: or over the closed fingers, as in a fist. A `low` glass is taken with a level hand and the thumb
 * under the rim, so that neither the heel of the hand nor the forearm meets what it stands on.
 */
const WAYS = {
  wall: { back: .014, off: 0, lean: .2, spread: .4, thumb: 1.75, low: .008 },
  low: { back: .014, off: 0, lean: .06, spread: .4, thumb: 1.75, low: .026 },
  stem: { back: -.024, off: .0266, lean: .06, spread: .05, thumb: 2.4, low: .014 },
  handle: { back: .004, off: 0, lean: .1, spread: 0, over: .012 }
}
const NEAR = .005
/** A stem is thinner than this. */
const THIN = .011
/** A glass held nearer its foot than this, for a figure 1.75 m tall, leaves no room for a leaning hand. */
const LOW = .05
/** And its hand stays this far above the foot, where the index finger, so far over the middle of the grip, allows it. */
const CLEAR = .0015, INDEX = .036

/** Checks what is held and returns `depth(x, y, z)`: how far (m) a point beside its axis is inside it, negative outside. */
export function vessel({ radius, radiusAt, thumbAngle, from = 0, to, at, handle }) {
  if (typeof radius !== 'function' || !(from < to) || ![from, to, at].every(Number.isFinite) || !(from <= at && at <= to)) throw RangeError('Expected what is held as { radius(y), from, to, at }, in metres')
  if (thumbAngle !== undefined && (!Number.isFinite(thumbAngle) || thumbAngle <= 0 || thumbAngle >= Math.PI)) throw RangeError('Check thumb angle')
  const rows = Math.min(600, Math.max(2, Math.ceil((to - from)/.0008))), outline = Array.from({ length: rows + 1 }, (_, i) => { const y = from + (to - from)*i/rows; return [radius(y), y] })
  if (!outline.every(([r]) => Number.isFinite(r) && r >= 0)) throw RangeError('Expected a radius at every height of what is held')
  // The ends are flat, and as hard as the wall. Distances are exact up to NEAR, which is all that a touch needs.
  const line = [[0, from], ...outline, [0, to]], step = (to - from)/rows, span = Math.ceil(NEAR/step) + 1
  const broad = outline.map((_, i) => Math.max(...outline.slice(Math.max(0, i - span), i + span + 1).map(p => p[0])))
  const wall = (r, y) => {
    const row = Math.min(rows, Math.max(0, Math.round((y - from)/step))), clear = Math.max(r - broad[row], from - y, y - to)
    if (clear > NEAR) return -clear
    let best = Infinity
    for (let i = Math.max(1, row - span); i <= Math.min(line.length - 1, row + span + 2); i++) {
      const [a, b] = line[i-1], c = line[i][0] - a, d = line[i][1] - b, t = Math.min(1, Math.max(0, ((r - a)*c + (y - b)*d)/(c*c + d*d || 1)))
      best = Math.min(best, (r - a - t*c)**2 + (y - b - t*d)**2)
    }
    return (y > from && y < to && r < radius(y) ? 1 : -1)*Math.sqrt(best)
  }
  let bar = null
  if (handle) {
    if (!(handle.tube > 0) || !(handle.path?.length > 2)) throw RangeError('Expected a handle as { path, tube }, in metres')
    const points = new CatmullRomCurve3(handle.path.map(([x, y]) => new Vector3(x, y, 0)), false, 'centripetal').getPoints(80).map(({ x, y }) => [x, y])
    // Both ends run on to the wall.
    const ends = [points[0], points.at(-1)].map(([x, y]) => {
      const wide = radius(Math.min(to, Math.max(from, y))), run = []
      for (let d = x - .001; d > wide; d -= .001) run.push([d, y])
      return run
    })
    points.unshift(...ends[0].reverse())
    points.push(...ends[1])
    bar = { tube: handle.tube, points, out: Math.max(...points.map(p => p[0])) }
  }
  const ring = (x, y, z) => {
    let best = Infinity
    for (const [a, b] of bar.points) best = Math.min(best, (x - a)**2 + (y - b)**2)
    return bar.tube - Math.sqrt(best + z*z)
  }
  const reach = Math.max(...outline.map(p => p[0]))
  // A non-circular section changes the distance to the wall at each
  // fingertip. Measure the angle from the labelled front (+Z).
  const contact = (x, y, z) => {
    const r = Math.hypot(x, z)
    if (!radiusAt) return wall(r, y)
    const h = Math.min(to, Math.max(from, y))
    return wall(r + radius(h) - radiusAt(h, Math.atan2(x, z)), y)
  }
  return { at, from, to, bar, radius, thumbAngle, reach, wall: contact, ring, depth: bar ? (x, y, z) => Math.max(contact(x, y, z), ring(x, y, z)) : contact }
}

/**
 * Lifts a hand and closes it round what is held. Returns an empty object on the axis of the glass, at the height where
 * it is held, with +Y up and +X toward its handle.
 */
export function holdVessel(p, side, held, size, skin, separation = 0) { return drain(holdVesselSteps(p, side, held, size, skin, separation)) }

/** The same in steps. It yields wherever `spent()` is true. */
export function* holdVesselSteps(p, side, held, size, skin, separation = 0, spent = never) {
  liftHand(p, side, size, separation)
  const { bar, at, from, to } = held, way = WAYS[bar ? 'handle' : held.radius(at) < THIN ? 'stem' : at - from < LOW*size ? 'low' : 'wall']
  const name = (digit, joint) => side + digit + joint, chains = fingers.map(f => joints.map(j => name(f, j))), thumbs = thumb.map(j => name('Thumb', j))
  const own = handFrame(p, side), wrist = side + 'Hand'
  // The glass stays upright: the hand leans on it instead.
  const lean = new Quaternion().setFromAxisAngle(own.palm.clone().applyQuaternion(p.facing(wrist)), side === 'left' ? way.lean : -way.lean)
  p.turn(wrist, lean)
  const [along, across, palm] = [own.along, own.across, own.palm].map(d => d.clone().applyQuaternion(p.facing(wrist)))
  const axis = across.clone().multiplyScalar(Math.cos(way.lean)).addScaledVector(along, Math.sin(way.lean)).normalize()
  const middle = new Vector3()
  for (const [first] of chains) middle.addScaledVector(p.place(first), .25)
  const forward = palm.clone().cross(axis).multiplyScalar(palm.clone().cross(axis).dot(along) < 0 ? -1 : 1)
  // What the hand closes round: the glass itself, or the outermost part of its handle.
  const thick = bar ? bar.tube : held.radius(at)
  let lower = 0
  const base = new Vector3(), out = palm.clone(), beside = new Vector3()
  const place = depth => {
    base.copy(middle).addScaledVector(along, -way.back*size).addScaledVector(palm, depth)
    base.addScaledVector(axis, lower)
    // From the handle in to the glass's own axis.
    if (bar) base.addScaledVector(out, bar.out)
  }
  // The glass's own frame: +X toward the handle, or toward the palm.
  const local = q => { const d = beside.copy(q).sub(base); return [-d.dot(out), at + d.dot(axis), d.dot(side3)] }
  const side3 = axis.clone().cross(out)
  const solid = bar ? held.ring : held.depth, bones = [], q = new Vector3()
  /** How deep (m) the skin on some bones is in what is held, or in the closed fingers. `pick` leaves points out. */
  const deepest = (names, pick, within = solid) => {
    let most = -Infinity
    for (const [, points] of skin(names)) for (const [x, y, z] of points) {
      q.set(x, y, z)
      if (pick && !pick(q)) continue
      most = Math.max(most, within(...local(q)))
      for (const [a, b, room] of bones) {
        const d = beside.copy(b).sub(a), t = Math.min(1, Math.max(0, ((x - a.x)*d.x + (y - a.y)*d.y + (z - a.z)*d.z)/d.lengthSq()))
        most = Math.max(most, room - d.multiplyScalar(t).add(a).distanceTo(q))
      }
    }
    return most
  }
  const tip = (chain, i) => i < chain.length - 1 ? p.place(chain[i+1]) : p.place(chain[i]).add(p.rest.get(chain[i]).clone().sub(p.rest.get(chain[i-1])).multiplyScalar(.9).applyQuaternion(p.facing(chain[i])))
  // Turns one joint as far as it may, or until the skin past its crease meets something.
  function* close(chain, i, about, limit) {
    const bone = p.bones.get(chain[i]), before = bone.quaternion.clone(), beyond = chain.slice(i + 1), folds = chain.slice(Math.max(0, i - 1), i + 1), turn = new Quaternion()
    const blocked = angle => {
      bone.quaternion.copy(before); bone.updateMatrixWorld(true)
      p.turn(chain[i], turn.setFromAxisAngle(about, angle))
      if (beyond.length && deepest(beyond) > -AIR) return true
      const head = p.place(chain[i]), line = tip(chain, i).sub(head), long = line.lengthSq()
      return deepest([chain[i]], at => ((at.x - head.x)*line.x + (at.y - head.y)*line.y + (at.z - head.z)*line.z)/long > CREASE) > -AIR || deepest(folds) > GIVE
    }
    let free = 0, stop = null
    // Already inside: open the joint first.
    while (blocked(free) && free > -.7) { stop = free; free -= STEP; if (spent()) yield }
    if (stop === null) for (let angle = STEP; angle <= limit; angle += STEP) { if (spent()) yield; if (blocked(angle)) { stop = angle; break } free = angle }
    if (stop !== null) for (let n = 0; n < 9; n++) { if (spent()) yield; const half = (free + stop)/2; if (blocked(half)) stop = half; else free = half }
    blocked(free)
  }
  // The fingers side by side, then the glass as near the palm as the palm's skin lets it.
  for (const chain of chains) {
    const reach = tip(chain, 2).sub(p.place(chain[0])), flat = reach.addScaledVector(palm, -reach.dot(palm))
    const splay = Math.atan2(flat.clone().cross(along).dot(palm), flat.dot(along))
    p.turn(chain[0], new Quaternion().setFromAxisAngle(palm, splay*(1 - way.spread)))
    chain.forEach((n, i) => {
      const at = p.place(n), ahead = tip(chain, i).sub(at)
      p.aim(n, at.clone().add(ahead), at.clone().add(ahead.clone().addScaledVector(palm, -ahead.dot(palm))))
    })
  }
  const heel = [wrist], hinge = along.clone().cross(palm).normalize()
  let depth = Math.max(thick, way.off*size)
  for (const most = depth + .06; depth < most; depth += .0005) { if (spent()) yield; place(depth); if (deepest(heel) < -AIR) break }
  const rested = new Map([...chains.flat(), ...thumbs].map(n => [n, p.bones.get(n).quaternion.clone()]))
  // Closes a finger, beside the arm of a handle when it is in the way.
  const finger = function* (chain) {
    let best = null
    for (const aside of bar ? [0, -.1, .1, -.2, .2, -.3, .3] : [0]) {
      for (const n of chain) p.bones.get(n).quaternion.copy(rested.get(n))
      p.bones.get(chain[0]).updateMatrixWorld(true)
      if (aside) p.turn(chain[0], new Quaternion().setFromAxisAngle(palm, aside))
      for (const i of chain.keys()) yield* close(chain, i, hinge, FINGER[i])
      const deep = deepest(chain, null, held.depth), closed = chain.map(n => p.bones.get(n).quaternion.clone())
      if (!best || deep < best.deep - .0003) best = { deep, closed }
      if (deep < 2*GIVE) break
    }
    chain.forEach((n, i) => p.bones.get(n).quaternion.copy(best.closed[i]))
    p.bones.get(chain[0]).updateMatrixWorld(true)
    return best.deep
  }
  const fold = function* () {
    for (const [n, q] of rested) p.bones.get(n).quaternion.copy(q)
    p.bones.get(wrist).updateMatrixWorld(true)
    bones.length = 0
    for (const chain of chains) yield* finger(chain)
  }
  // Round a handle the cup stands ahead of the fingers, turned until their backs clear it.
  if (bar) {
    let best = null
    for (const turn of [.8, .65, .95, .5, 1.1]) {
      if (spent()) yield
      out.copy(palm).multiplyScalar(Math.cos(turn)).addScaledVector(forward, Math.sin(turn)).normalize()
      side3.copy(axis).cross(out)
      place(depth)
      const room = -Math.max(...skin().filter(([n]) => n === wrist || /Proximal$/.test(n) && !n.includes('Thumb')).flatMap(([, points]) => points.map(q => { const l = local(new Vector3(...q)); return held.wall(...l) })))
      if (!best || room > best.room + .0005) best = { turn, room }
      if (room > .002) break
    }
    out.copy(palm).multiplyScalar(Math.cos(best.turn)).addScaledVector(forward, Math.sin(best.turn)).normalize()
    side3.copy(axis).cross(out)
    // Lower on the handle until the index finger fits under its upper arm.
    let low = null
    for (lower = 0; lower < .03; lower += .003) {
      place(depth)
      const deep = yield* finger(chains[0])
      if (!low || deep < low.deep - .0003) low = { deep, lower }
      if (deep < 2*GIVE) break
    }
    lower = low.lower
    place(depth)
  }
  yield* fold()
  // Higher on a low glass until the little finger clears what it stands on, as long as the index finger still finds the wall.
  if (way === WAYS.low) {
    const lowest = Math.min(...skin().flatMap(([, points]) => points.map(q => local(new Vector3(...q))[1])))
    lower = -Math.max(0, Math.min(from + CLEAR - lowest, to - at - INDEX*size))
    if (lower) { place(depth); yield* fold() }
  }
  // The thumb comes round the near side, or lies over the index finger.
  const rest = new Vector3(), end = () => tip(thumbs, 2), knuckle = p.place(chains[0][0])
  if (way.over) {
    // Where the upper arm of the handle starts to bend in.
    const [x, y] = bar.points.findLast(([x]) => x > bar.out - way.over)
    rest.copy(base).addScaledVector(out, -x).addScaledVector(axis, y - at)
    p.aim(thumbs[0], end(), rest.clone().addScaledVector(axis, .03*size))
    for (const chain of chains.slice(0, 2)) chain.forEach((n, i) => bones.push([p.place(n), tip(chain, i), .0095*size]))
  } else {
    const height = knuckle.clone().sub(base).dot(axis) - way.low*size, r = held.radius(Math.max(0, at + height)) + (way.off ? .012 : .034)*size
    const angle = held.thumbAngle ?? way.thumb
    p.aim(thumbs[0], end(), base.clone().addScaledVector(axis, height).addScaledVector(palm, -r*Math.cos(angle)).addScaledVector(forward, -r*Math.sin(angle)))
  }
  for (const [i, n] of thumbs.entries()) {
    const last = end(), centre = bar ? rest : base.clone().addScaledVector(axis, last.clone().sub(base).dot(axis))
    const about = last.clone().sub(p.place(n)).cross(centre.sub(last))
    if (about.lengthSq() > 1e-12) yield* close(thumbs, i, about.normalize(), THUMB[i])
  }
  const grip = new Object3D()
  grip.name = side + 'Grip'
  grip.position.copy(base)
  grip.quaternion.setFromRotationMatrix(new Matrix4().makeBasis(out.clone().negate(), axis, side3))
  return grip
}
