import { Matrix4, Quaternion, Vector3 } from 'three'
import { handFrame } from './skeleton.js'

// A moving grip in the wrist's frame. Fit it to the actual skinned vertices, including
// the web between fingers. Keep the samples and the last fit for the next frame.
export function liveGrip(p, mesh, side, size) {
  const { along, across, palm } = handFrame(p, side), hinge = along.clone().cross(palm)
  const wrist = p.rest.get(side + 'Hand'), middle = p.rest.get(side + 'MiddleProximal')
  const fingers = [], moves = new Map(), point = new Vector3(), part = new Vector3()
  const gripAt = new Vector3(), axis = new Vector3(), toGrip = new Quaternion(), away = new Vector3()
  const digits = ['Index', 'Middle', 'Ring', 'Little', 'Thumb']
  for (const digit of digits) {
    const thumb = digit === 'Thumb', joints = [], name = side + digit
    const names = (thumb ? ['Metacarpal', 'Proximal', 'Distal'] : ['Proximal', 'Intermediate', 'Distal']).map(key => name + key)
    for (let i = 0; i < 3; i++) {
      const at = p.rest.get(names[i]), next = p.rest.get(names[i+1])
      const line = next ? next.clone().sub(at) : at.clone().sub(p.rest.get(names[i-1]))
      const joint = { at, flat: new Quaternion().setFromUnitVectors(line.normalize(), thumb ? along.clone().addScaledVector(across, .33).normalize() : along), matrix: new Matrix4(), open: new Quaternion(), turn: new Quaternion(), bone: p.bones.get(names[i]) }
      joints.push(joint)
      moves.set(names[i], joint.matrix)
    }
    fingers.push({ thumb, joints, points: [] })
  }
  const samples = new Map(), heel = [], { position, skinIndex, skinWeight } = mesh.geometry.attributes
  const bones = mesh.skeleton.bones.map(b => b.name), matrices = bones.map(name => moves.get(name) ?? new Matrix4())
  for (let i = 0; i < position.count; i++) {
    const name = bones[skinIndex.getX(i)]
    if (name !== side + 'Hand' && !moves.has(name)) continue
    const terms = []
    for (let k = 0; k < 4; k++) {
      const weight = skinWeight.getComponent(i, k)
      if (weight) terms.push({ weight, matrix: matrices[skinIndex.getComponent(i, k)] })
    }
    const group = name === side + 'Hand' ? heel : fingers[digits.findIndex(d => name.startsWith(side + d))].points
    const sample = { at: new Vector3().fromBufferAttribute(position, i), terms, group, x: 0, y: 0, r: 0, edges: [] }
    samples.set(i, sample)
    group.push(sample)
  }
  // An edge of the coarse hand can cut straight through a thin handle even if both ends clear it.
  const indices = mesh.geometry.index.array
  for (let i = 0; i < indices.length; i += 3) for (let k = 0; k < 3; k++) {
    const a = samples.get(indices[i+k]), b = samples.get(indices[i+(k+1)%3])
    if (a && b && a.group === b.group && indices[i+k] < indices[i+(k+1)%3] && a.at.distanceTo(b.at) > .005) a.edges.push(b)
  }
  const origin = new Vector3(), previous = new Quaternion(), turned = new Quaternion()
  function bend({ thumb, joints }, curl) {
    previous.identity()
    for (let i = 0; i < 3; i++) {
      const joint = joints[i], { at, flat, turn, matrix } = joint
      if (i) origin.copy(at).applyMatrix4(joints[i-1].matrix)
      else origin.copy(at)
      const angle = thumb ? 2.45 - curl*(1 + i*.45) : -.25 + curl*(1 + i*.8)
      turned.setFromAxisAngle(hinge, angle).multiply(flat)
      turn.copy(previous).invert().multiply(turned)
      matrix.makeRotationFromQuaternion(turned).setPosition(origin.sub(part.copy(at).applyQuaternion(turned)))
      previous.copy(turned)
    }
  }

  // Fitted grips need the same opposed thumb and spread at the knuckles.
  // Leave their outer finger joints free to relax instead of straightening them.
  const spread = new Map()
  for (const finger of fingers) {
    bend(finger, 0)
    for (const joint of finger.joints) {
      joint.open.copy(joint.turn)
      if (finger.thumb || joint === finger.joints[0]) spread.set(joint.bone.name, joint.open)
    }
  }
  let radius, taper
  function gap(points) {
    let least = Infinity
    for (let i = 0; i < points.length; i++) {
      const { at, terms } = points[i]
      point.set(0, 0, 0)
      for (let k = 0; k < terms.length; k++) {
        const { matrix, weight } = terms[k]
        point.addScaledVector(part.copy(at).applyMatrix4(matrix), weight)
      }
      point.sub(wrist).sub(gripAt)
      const a = points[i]
      a.x = point.dot(along)
      a.y = point.dot(away)
      a.r = radius + taper*point.dot(axis)
      least = Math.min(least, Math.sqrt(a.x*a.x + a.y*a.y) - a.r)
    }
    for (let i = 0; i < points.length; i++) {
      const a = points[i]
      for (let k = 0; k < a.edges.length; k++) {
        const b = a.edges[k], x = b.x - a.x, y = b.y - a.y, dr = b.r - a.r
        // Minimise squared distance to the axis minus squared radius along this edge.
        const t = (a.r*dr - a.x*x - a.y*y)/(x*x + y*y - dr*dr)
        if (t > 0 && t < 1) least = Math.min(least, Math.sqrt((a.x + t*x)**2 + (a.y + t*y)**2) - a.r - t*dr)
      }
    }
    return least
  }
  function fit(r, slope) {
    if (!(Number.isFinite(r) && Number.isFinite(slope) && r >= .01 && r <= .06 && Math.abs(slope) <= .2)) throw RangeError('Expected a live grip radius of 10–60 mm and taper between −0.2 and 0.2')
    if (radius === r && taper === slope) return
    radius = r; taper = slope
    axis.copy(across).addScaledVector(palm, slope).normalize()
    away.copy(palm).addScaledVector(across, -slope).normalize()
    toGrip.setFromRotationMatrix(basis.makeBasis(part.crossVectors(axis, along), axis, along)).invert()
    gripAt.copy(middle).sub(wrist).addScaledVector(along, -.017*size).addScaledVector(away, r + .02*size)
    for (let i = 0; i < fingers.length; i++) bend(fingers[i], 0)
    for (let n = 0; n < 3; n++) {
      for (let i = 0; i < 3; i++) gripAt.addScaledVector(away, .0007 - gap(heel))
      for (let i = 0; i < fingers.length; i++) {
        const f = fingers[i]
        let lo = 0, hi = f.thumb ? 1.8 : 1.72
        for (let j = 0; j < 11; j++) {
          const mid = (lo + hi)/2
          bend(f, mid)
          if (gap(f.points) < .00065) hi = mid
          else lo = mid
        }
        bend(f, lo)
      }
    }
  }
  const basis = new Matrix4()
  function apply(open) {
    for (let i = 0; i < fingers.length; i++) {
      const chain = fingers[i].joints
      for (let j = 0; j < 3; j++) chain[j].bone.quaternion.copy(chain[j].turn).slerp(chain[j].open, open)
    }
  }
  return { fit, apply, gripAt, toGrip, spread }
}
