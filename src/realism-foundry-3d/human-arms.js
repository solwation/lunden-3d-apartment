import { Vector3 } from 'three'

// Upper arms that grow on a figure from people.js without building it again, as after weeks at the gym. Every point is moved by
// where it lies round its own arm and not by what it belongs to, so a sleeve moves as far as the skin under it.

const sides = ['left', 'right'], clamp = v => Math.min(1, Math.max(0, v))
const ease = (from, to, v) => { const k = clamp((v - from)/(to - from)); return k*k*(3 - 2*k) }
/** How much thicker the muscles become at 1, as shares of the arm's own radius: round the bone, on top of the shoulder, and how far the arm moves away from the trunk to have room. */
export const armGrowth = { round: .36, shoulder: .2, away: .3 }
// Where along the upper arm, 0 at the shoulder and 1 at the elbow, each muscle starts, is thickest and ends. The triceps sits higher than the biceps.
const biceps = [.1, .5, .62, 1], triceps = [0, .38, .5, 1], deltoid = [-.3, .08, .15, .5]
const belly = ([a, b, c, d], t) => ease(a, b, t)*(1 - ease(c, d, t))
// Cloth has fewer and larger triangles than the skin, so it grows this much more and keeps clear between its own points.
const room = 1.1
// The skin inside a short sleeve cannot be seen. It grows this much less, from so far inside the edge.
const hidden = { less: .5, over: .2 }
// Within this share of the radius the swelling fades out toward the bone.
const core = .5

const states = new WeakMap() // By geometry, so that two controls of one figure agree.

/** What an arm is measured by: the shoulder, the way to the elbow, ahead and away from the trunk, in the space the vertices were built in. */
function frame(skeleton, side) {
  const number = name => skeleton.bones.findIndex(bone => bone.name === side + name), upper = number('UpperArm'), lower = number('LowerArm')
  if (upper < 0 || lower < 0) return null
  const place = i => new Vector3().setFromMatrixPosition(skeleton.boneInverses[i].clone().invert())
  const from = place(upper), axis = place(lower).sub(from), length = axis.length()
  axis.divideScalar(length)
  const ahead = new Vector3(0, 0, 1).addScaledVector(axis, -axis.z).normalize()
  const away = new Vector3().crossVectors(ahead, axis)
  if (away.x*(side === 'left' ? 1 : -1) < 0) away.negate()
  return { from, axis, length, ahead, away, upper, lower }
}

/** How much of a vertex hangs on the arm. */
function share({ skinIndex, skinWeight }, i, { upper, lower }) {
  let sum = 0
  for (let k = 0; k < 4; k++) { const bone = skinIndex.getComponent(i, k); if (bone === upper || bone === lower) sum += skinWeight.getComponent(i, k) }
  return sum
}

/** The mean distance from the bone to the surface halfway down the arm. */
function radiusOf(parts, arm) {
  const p = new Vector3()
  let sum = 0, n = 0
  for (const { attributes } of parts) for (let i = 0; i < attributes.position.count; i++) {
    const t = p.fromBufferAttribute(attributes.position, i).sub(arm.from).dot(arm.axis)
    if (Math.abs(t/arm.length - .5) > .1 || share(attributes, i, arm) < .9) continue
    sum += p.addScaledVector(arm.axis, -t).length(); n++
  }
  return n ? sum/n : 0
}

/** How far a point at `t` along the arm moves from the bone and away from the trunk. fore and out say which side of the arm it is on, -1 to 1. */
function growth(t, fore, out, radius) {
  const front = .5 + .5*fore, round = armGrowth.round*(front*belly(biceps, t) + (1 - front)*belly(triceps, t))
  return [radius*(round + armGrowth.shoulder*clamp(out)*belly(deltoid, t)), radius*armGrowth.away*belly(triceps, t)]
}

// The bare parts of a figure. All else on an arm is cloth.
const bare = new Set(['Skin', 'Chest', 'Arms', 'Shoulders', 'Hands'])

/** Which room each vertex of a mesh has to grow in, by the part it belongs to, or 0 for skin. A merged figure lists its parts. */
function roomOf({ name, userData: { parts } }) {
  const by = name => bare.has(name) ? 0 : room
  if (!parts) return () => by(name)
  const runs = Object.entries(parts).map(([name, [first, count]]) => [first, first + count, by(name)])
  return i => runs.find(([from, to]) => i >= from && i < to)?.[2] ?? 0
}

/** How far down the arm the cloth round it reaches, as a share of its length, or 0 for bare arms. */
function sleeveOf(meshes, arm) {
  const p = new Vector3()
  let far = 0
  for (const mesh of meshes) {
    const { attributes } = mesh.geometry, cloth = roomOf(mesh)
    for (let i = 0; i < attributes.position.count; i++) if (cloth(i) && share(attributes, i, arm) > .9)
      far = Math.max(far, p.fromBufferAttribute(attributes.position, i).sub(arm.from).dot(arm.axis)/arm.length)
  }
  return far
}

/** The vertices that an arm moves: how far each goes at 1, and how its normal turns. */
function movedBy(mesh, arms) {
  const { attributes } = mesh.geometry, cloth = roomOf(mesh)
  const { position, normal } = attributes, ids = [], by = [], turned = [], p = new Vector3(), n = new Vector3(), q = new Vector3()
  for (const arm of arms) for (let i = 0; i < position.count; i++) {
    const held = ease(0, 1, share(attributes, i, arm))
    if (!held) continue
    const t = p.fromBufferAttribute(position, i).sub(arm.from).dot(arm.axis), r = p.addScaledVector(arm.axis, -t).length()
    if (r < 1e-6) continue
    p.divideScalar(r)
    const fore = p.dot(arm.ahead), out = p.dot(arm.away), depth = clamp(r/(core*arm.radius))*held, own = cloth(i)
    const size = t => depth*(own || (arm.sleeve ? 1 - hidden.less*ease(arm.sleeve, arm.sleeve - hidden.over, t) : 1))
    const at = s => growth(s/arm.length, fore, out, arm.radius).map(v => v*size(s/arm.length)), [far, aside] = at(t)
    if (far + aside < 1e-5) continue
    ids.push(i)
    by.push(...q.copy(p).multiplyScalar(far).addScaledVector(arm.away, aside))
    // The surface leans as the swelling rises and falls along the arm.
    const d = .002*arm.length, [f1, a1] = at(t + d), [f0, a0] = at(t - d)
    n.fromBufferAttribute(normal, i)
    const along = -(n.dot(p)*(f1 - f0) + n.dot(arm.away)*(a1 - a0))/(2*d)
    turned.push(...q.copy(arm.axis).multiplyScalar(along))
  }
  return { ids, by, turned }
}

/**
 * The live size of the upper arms of a person or a child built with `skeleton: 'humanoid'`, or null for one without bones.
 * 0 leaves every vertex as it was built and 1 is a grown-up who trains a lot. Nothing is worked out before the first value above 0.
 */
export function humanArms(root) {
  const meshes = []
  root.traverse(node => { if (node.isSkinnedMesh) meshes.push(node) })
  if (!meshes.some(({ skeleton }) => sides.every(side => frame(skeleton, side)))) return null
  const parts = [...new Set(meshes.map(({ geometry }) => geometry))], skin = parts.filter(part => meshes.some(m => m.geometry === part && (m.name === 'Skin' || m.name === 'Arms' || m.name === 'Figure')))
  const prepare = () => {
    const { skeleton } = meshes[0], arms = sides.map(side => { const arm = frame(skeleton, side); return { ...arm, radius: radiusOf(skin, arm) || radiusOf(parts, arm), sleeve: sleeveOf(meshes, arm) } })
    for (const part of parts) if (!states.has(part)) {
      const moved = movedBy(meshes.find(mesh => mesh.geometry === part), arms), { position, normal } = part.attributes, read = a => Float32Array.from(moved.ids.flatMap(i => [a.getX(i), a.getY(i), a.getZ(i)]))
      states.set(part, { ...moved, value: 0, position: read(position), normal: read(normal) })
    }
  }
  const get = () => Math.max(0, ...parts.map(part => states.get(part)?.value ?? 0))
  return {
    /** The size now, 0–1. */
    get,
    /** Sets the size, 0–1. Figures that share their geometry grow together. */
    set(value) {
      if (!Number.isFinite(value) || value < 0 || value > 1) throw RangeError('Expected a size from 0 to 1')
      if (value === get()) return
      prepare()
      const n = new Vector3()
      for (const part of parts) {
        const state = states.get(part), { position, normal } = part.attributes
        state.value = value
        if (!state.ids.length) continue
        state.ids.forEach((i, k) => {
          const v = (a, c) => state[a][3*k + c]
          position.setXYZ(i, ...[0, 1, 2].map(c => v('position', c) + value*v('by', c)))
          n.set(...[0, 1, 2].map(c => v('normal', c) + value*v('turned', c)))
          if (value) n.normalize()
          normal.setXYZ(i, n.x, n.y, n.z)
        })
        position.needsUpdate = normal.needsUpdate = true
      }
    }
  }
}
