import { Quaternion, Vector3 } from 'three'
import { handFrame } from './skeleton.js'

// A hand that takes something small between the tips of thumb and index finger. Worked out once for each hand that
// does, for three distances between the tips, and mixed from those in every frame.

/** How thick a thing the fingertips hold, in metres, as [least, most, default]. */
export const pinchRange = [.002, .012, .006]
// How far the joints go back from the widest pinch in a hand about to take something.
const opens = [-.35, -.2, .05, .12, 0, -.3, -.3]
// Where on the last joint the pad is, from its bone to the tip.
const pad = .72
// What the joints may turn from rest, in radians, and how soon they would rather not: the index finger's knuckle and its two
// other joints together, then the thumb's root three ways and its two joints.
const least = [-.5, -.35, -.9, -.9, -1.1, -.5, -.5], most = [.9, .9, .9, .9, 1.1, .8, .9], stiff = [.35, .35, .3, .3, .3, .5, .5]
// The other fingers curl after the index finger, each a little less.
const others = { Middle: .8, Ring: .75, Little: .7 }
const v = () => new Vector3(), { max, min } = Math

/** Least squares by Gauss and Newton with damping, for a few unknowns. */
function solve(x, residuals) {
  const n = x.length, step = 1e-4
  let r = residuals(x), cost = r.reduce((a, b) => a + b*b, 0), damp = 1e-2
  for (let pass = 0; pass < 40; pass++) {
    const J = x.map((_, i) => { const y = [...x]; y[i] += step; return residuals(y).map((b, k) => (b - r[k])/step) })
    const A = J.map((a, i) => [...J.map((b, j) => a.reduce((s, c, k) => s + c*b[k], 0)*(i === j ? 1 + damp : 1)), -a.reduce((s, c, k) => s + c*r[k], 0)])
    for (let i = 0; i < n; i++) {
      for (let k = i + 1; k < n; k++) { const f = A[k][i]/A[i][i]; for (let j = i; j <= n; j++) A[k][j] -= f*A[i][j] }
    }
    const d = Array(n)
    for (let i = n - 1; i >= 0; i--) d[i] = (A[i][n] - d.slice(i + 1).reduce((s, b, k) => s + b*A[i][i + 1 + k], 0))/A[i][i]
    const y = x.map((a, i) => min(most[i], max(least[i], a + d[i]))), next = residuals(y), cheaper = next.reduce((a, b) => a + b*b, 0)
    if (cheaper < cost) {
      const done = cost - cheaper < 1e-7
      x = y; r = next; cost = cheaper; damp *= .3
      if (done) break
    } else if ((damp *= 8) > 1e6) break
  }
  return x
}

/** `mesh` is the skin of `p`'s figure and `size` its height to that of an adult. Gives `turns`, each finger's joints by name, and `at`, where the tips meet from the wrist. */
export function pinchOf(p, side, mesh, size) {
  const { along, across, palm } = handFrame(p, side), wrist = p.rest.get(side + 'Hand'), s = side === 'left' ? 1 : -1
  const chain = (digit, names) => names.map(name => side + digit + name), index = chain('Index', ['Proximal', 'Intermediate', 'Distal']), thumb = chain('Thumb', ['Metacarpal', 'Proximal', 'Distal'])
  const at = name => p.rest.get(name), way = (a, b) => at(b).clone().sub(at(a)).normalize()
  const { position, skinIndex, skinWeight } = mesh.geometry.attributes, point = v()
  /** The pad of a finger: the last bone's way, out of the pad, and where its skin is there. */
  const padOf = ([, before, last], out) => {
    const bone = mesh.skeleton.bones.findIndex(({ name }) => name === last), from = at(last), ahead = way(before, last), own = []
    for (let i = 0; i < position.count; i++) for (let k = 0; k < 4; k++) if (skinIndex.getComponent(i, k) === bone && skinWeight.getComponent(i, k) > .5) own.push(point.fromBufferAttribute(position, i).sub(from).clone())
    const tip = own.reduce((a, b) => b.lengthSq() > a.lengthSq() ? b : a)
    ahead.copy(tip).normalize()
    out.addScaledVector(ahead, -out.dot(ahead)).normalize()
    const long = tip.length(), beside = ahead.clone().cross(out)
    // The skin there, between the points of a light hand too: the highest of the lines between its points that pass over the pad.
    let high = 0
    const flat = own.map(q => [q.dot(ahead) - pad*long, q.dot(beside), q.dot(out)]).filter(q => q[2] > 0)
    for (const a of flat) for (const b of flat) if (a[0] <= 0 && b[0] > 0 && Math.abs(a[1]) < .006*size && Math.abs(b[1]) < .006*size) high = max(high, a[2] + (b[2] - a[2])*-a[0]/(b[0] - a[0]))
    return { at: ahead.clone().multiplyScalar(pad*long).addScaledVector(out, high || .007*size).add(from), out }
  }
  // A finger bends toward the palm and the wrist. The thumb bends the way its own joints already do.
  const bend = across.clone().multiplyScalar(-s), [first, , last] = [way(thumb[0], thumb[1]), 0, way(thumb[1], thumb[2])], curl = first.clone().cross(last).normalize()
  const pads = [padOf(index, bend.clone().cross(way(index[1], index[2]))), padOf(thumb, curl.clone().cross(last))]
  // The thumb's root turns about the hand's three ways.
  const about = (axis, angle) => new Quaternion().setFromAxisAngle(axis, angle)
  const turnsOf = ([a, b, c, d, e, f, g]) => [[about(bend, a), about(bend, b), about(bend, .6*b)], [about(along, c).multiply(about(across, d)).multiply(about(palm, e)), about(curl, f), about(curl, g)]]
  /** The pad and its way out after these turns. */
  const placed = (names, turns, { at: pad, out }) => {
    const q = pad.clone(), o = out.clone()
    for (let i = 2; i >= 0; i--) { q.sub(at(names[i])).applyQuaternion(turns[i]).add(at(names[i])); o.applyQuaternion(turns[i]) }
    return [q, o]
  }
  let x = [.3, .2, 0, 0, 0, 0, 0]
  const made = [pinchRange[0], pinchRange[1], null].map(gap => {
    x = gap === null ? x.map((a, i) => a + opens[i]*(i > 1 && i < 5 ? s : 1)) : solve(x, x => {
      const [a, b] = turnsOf(x), [i, io] = placed(index, a, pads[0]), [t, to] = placed(thumb, b, pads[1]), between = t.clone().sub(i), facing = io.clone().sub(to).normalize()
      between.addScaledVector(facing, -gap).multiplyScalar(2000/size)
      const both = io.add(to)
      return [...between.toArray(), ...both.toArray(), ...x.map((a, k) => stiff[k]*a)]
    })
    const [a, b] = turnsOf(x), turns = new Map([...index.map((name, i) => [name, a[i]]), ...thumb.map((name, i) => [name, b[i]])])
    for (const [digit, share] of Object.entries(others)) chain(digit, ['Proximal', 'Intermediate', 'Distal']).forEach((name, i) => turns.set(name, about(bend, share*[x[0], x[1], .6*x[1]][i])))
    const meet = placed(index, a, pads[0])[0].add(placed(thumb, b, pads[1])[0]).multiplyScalar(.5).sub(wrist)
    return { turns, at: meet, x }
  })
  return {
    made,
    /** Turns the joints for how closed the hand is, 0 to 1, on something so thick, and puts where its tips meet into `into`. */
    pose(joints, closed, thickness, into) {
      const thick = min(1, max(0, (thickness - pinchRange[0])/(pinchRange[1] - pinchRange[0]))), [thin, wide, free] = made
      for (const [name, turn] of thin.turns) joints.get(name).quaternion.copy(turn).slerp(wide.turns.get(name), thick).slerp(free.turns.get(name), 1 - closed)
      return into.copy(thin.at).lerp(wide.at, thick).lerp(free.at, 1 - closed)
    }
  }
}
