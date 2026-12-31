import { BufferAttribute, Matrix4, Quaternion, Vector3 } from 'three'

// A panel is the loose end of a piece of fabric, in its owner's coordinates.
// Its meshes share that frame. Store the attachment and the paint in glTF
// extras and a four-byte vertex attribute, independent of UVs and skin weights.
export function clothPanel(owner, kind, edge, { joint, tip } = {}) {
  const panels = owner.userData.cloth ??= []
  if (!Object.hasOwn(fit, kind) || panels.length >= 255 || (kind === 'ribbon') !== !!tip) throw RangeError('Check cloth panel')
  const id = panels.push({ kind, edge: edge.toArray(), joint, tip: tip?.toArray() })
  return (mesh, i, weight, at) => {
    if (weight <= 0) return
    const g = mesh.geometry
    if (!g.attributes._cloth) g.setAttribute('_cloth', new BufferAttribute(new Uint8Array(g.attributes.position.count * 4), 4))
    const x = at ? at.x-edge.x : 0, z = at ? at.z-edge.z : 0
    const scale = 127 / (Math.hypot(x, z) || 1)
    g.attributes._cloth.setXYZW(i, id, Math.round(255*Math.min(weight, 1)), 128+Math.round(scale*x), 128+Math.round(scale*z))
  }
}

// A statue has no remaining bones. Bake their placement into the anchors
// alongside the rest of the pose, retaining the axes of the original cut.
export function poseCloth(root, p) {
  for (const panel of root.userData.cloth ?? []) {
    const turn = p.facing(panel.joint)
    panel.edge = new Vector3(...panel.edge).sub(p.rest.get(panel.joint)).applyQuaternion(turn).add(p.place(panel.joint)).toArray()
    panel.turn = turn.toArray()
    delete panel.joint
  }
}

// Estimated natural frequency (radians/s), damping ratio and maximum
// lateral travel (metres). The closer the cut, the less slack it has.
const fit = {
  hem: [17, .46, .016], sleeve: [22, .52, .0065], trouser: [26, .6, .005], ribbon: [10, .39, .061],
}

// Solve x'' + 2ζω x' + ω² x = 0 relative to the moving equilibrium.
// Between samples the attachment travels at constant speed. At each change
// of speed the mass keeps its world velocity, giving the lag on starts,
// stops and reversals. The closed form is stable even at low frame rates.
function spring(omega, damping) {
  const x = new Vector3(), v = new Vector3(), speed = new Vector3()
  const b = omega*damping, f = Math.sqrt(omega*omega-b*b), next = new Vector3()
  return (dt, velocity, target) => {
    if (!dt) {
      x.copy(target)
      v.setScalar(0)
    } else {
      const e = Math.exp(-b*dt), c = e*Math.cos(f*dt), s = e*Math.sin(f*dt)/f
      v.add(speed).sub(velocity)
      x.sub(target)
      next.copy(x).multiplyScalar(c + b*s).addScaledVector(v, s)
      v.multiplyScalar(c - b*s).addScaledVector(x, -omega*omega*s)
      x.copy(next).add(target)
    }
    speed.copy(velocity)
    return x
  }
}

function support(owner, panel) {
  const { kind, joint, turn } = panel
  const [omega, damping, limit] = fit[kind], fall = spring(omega, damping), twist = spring(omega, damping)
  const edge = new Vector3(...panel.edge), tip = panel.tip && new Vector3(...panel.tip).sub(edge)
  const skeleton = joint && owner.children.find(m => m.isSkinnedMesh)?.skeleton
  const bone = skeleton && skeleton.getBoneByName(joint)
  const bind = bone && skeleton.boneInverses[skeleton.bones.indexOf(bone)]
  const fixed = turn && new Quaternion(...turn)
  const matrix = new Matrix4(), point = new Vector3(), rotation = new Quaternion(), scale = new Vector3()
  const last = new Vector3(), previous = new Quaternion(), inverse = new Quaternion()
  const target = new Vector3(), velocity = new Vector3(), zero = new Vector3(), offset = new Vector3()
  const state = { offset, fixed, spin: 0, tip }
  const anchor = bone || owner
  function sample() {
    anchor.updateWorldMatrix(true, false)
    matrix.copy(bone ? bone.matrixWorld : owner.matrixWorld)
    if (bone) matrix.multiply(bind)
    matrix.decompose(point, rotation, scale)
    if (fixed) rotation.multiply(fixed)
    rotation.normalize()
    point.copy(edge).applyMatrix4(matrix)
    if (tip) point.add(velocity.copy(tip).multiplyScalar(scale.y).applyQuaternion(rotation))
  }
  state.reset = () => {
    sample()
    last.copy(point)
    previous.copy(rotation)
    fall(0, zero, zero)
    twist(0, zero, zero)
  }
  state.reset()
  state.advance = (dt, sleeping, shift) => {
    sample()
    velocity.subVectors(point, last)
    if (shift) velocity.add(shift)
    const changed = velocity.lengthSq() > 1e-14 || 1-Math.abs(rotation.dot(previous)) > 1e-12
    if (sleeping && !changed) return false
    if (velocity.lengthSq() > .25) dt = 0 // teleported
    velocity.multiplyScalar(dt ? 1/dt : 0)
    target.set(0, -9.81/(omega*omega), 0)
    if (tip) {
      // The folded ribbon keeps some of its set, even hanging at rest.
      target.set(0, -tip.length(), 0).addScaledVector(offset.copy(tip).applyQuaternion(rotation), -1).multiplyScalar(.45*scale.y)
    }
    offset.copy(fall(dt, velocity, target)).applyQuaternion(inverse.copy(rotation).invert()).divideScalar(scale.y || 1)
    if (tip) {
      offset.clampLength(0, limit).add(tip).setLength(tip.length()).sub(tip)
    } else {
      // Project the relative turn on the hanging axis, taking the short
      // arc across ±π. A soft stop limits the twist of the fitted cloth.
      inverse.multiply(previous)
      velocity.set(0, dt ? -2*inverse.y*Math.sign(inverse.w)/dt : 0, 0)
      state.spin = .35*limit*Math.tanh(twist(dt, velocity, zero).y/.07)
      offset.y = .3*limit*Math.tanh(offset.y/limit)
      const length = Math.hypot(offset.x, offset.z) || 1
      const gain = limit*Math.tanh(length/limit)/length
      offset.x *= gain
      offset.z *= gain
    }
    last.copy(point)
    previous.copy(rotation)
    return changed
  }
  return state
}

// The exporter in older Three.js, such as r170, writes one more underscore before
// a name that has one already. Give the paint its own name back, so that a file
// moves whichever version wrote it and does not gain another one if saved again.
function painted(geometry) {
  const name = geometry && Object.keys(geometry.attributes).find(name => /^_+cloth$/.test(name))
  if (name && name !== '_cloth') {
    geometry.setAttribute('_cloth', geometry.attributes[name])
    geometry.deleteAttribute(name)
  }
  return !!name
}

// A merged person has a vertex twice where a pattern starts again. Within each part
// both take the same normal, so the moving cloth gets no crease there.
function twins({ attributes: { position, normal } }, parts) {
  const first = Uint32Array.from({ length: position.count }, (_, i) => i)
  for (const [from, count] of Object.values(parts ?? {})) {
    const seen = new Map()
    for (let i = from; i < from + count; i++) {
      const key = [position, normal].flatMap(a => [a.getX(i), a.getY(i), a.getZ(i)]).join()
      if (seen.has(key)) first[i] = seen.get(key)
      else seen.set(key, i)
    }
  }
  return first
}

// Take a private geometry only when motion begins. GLTFLoader instances
// and SkeletonUtils clones can share geometry, even across two animators.
function surface(mesh, states) {
  const original = mesh.geometry, { position, _cloth: map } = original.attributes
  const shift = new Vector3(), twin = twins(original, mesh.userData.parts)
  // Only painted vertices change. Rebuild their normals from incident
  // triangles, leaving the original smoothing on the fitted pieces intact.
  const vertices = [], faces = [], index = original.index
  for (let i = 0; i < map.count; i++) if (states[map.getX(i)-1]) vertices.push(i)
  for (let i = 0; i < (index?.count ?? map.count); i += 3) {
    const a = index ? index.getX(i) : i, b = index ? index.getX(i+1) : i+1, c = index ? index.getX(i+2) : i+2
    if (map.getX(a) || map.getX(b) || map.getX(c)) faces.push(a, b, c)
  }
  const a = new Vector3(), b = new Vector3(), n = new Vector3(), sums = new Float32Array(3*map.count)
  let moving
  function normals(out, normal) {
    sums.fill(0)
    for (let i = 0; i < faces.length; i += 3) {
      a.fromBufferAttribute(out, faces[i])
      b.fromBufferAttribute(out, faces[i+1]).sub(a)
      n.fromBufferAttribute(out, faces[i+2]).sub(a)
      b.cross(n)
      for (let j = i; j < i+3; j++) {
        const k = 3*twin[faces[j]]
        sums[k] += b.x
        sums[k+1] += b.y
        sums[k+2] += b.z
      }
    }
    for (const i of vertices) {
      n.fromArray(sums, 3*twin[i]).normalize()
      normal.setXYZ(i, n.x, n.y, n.z)
    }
    normal.needsUpdate = true
  }
  return {
    apply() {
      if (!moving) {
        mesh.geometry = moving = original.clone()
        // The narrowest view may still catch the swinging tip.
        if (moving.boundingSphere) moving.boundingSphere.radius += .07
        moving.boundingBox?.expandByScalar(.07)
      }
      const out = moving.attributes.position
      for (const i of vertices) {
        const panel = states[map.getX(i)-1]
        const { offset, spin, fixed, tip } = panel, w = map.getY(i)/255
        if (tip) shift.copy(offset).multiplyScalar(w)
        else {
          // No inward motion through the body. Stitches and their parent
          // hem use exactly the same normal and falloff, even on a UV split.
          const x = (map.getZ(i)-128)/127, z = (map.getW(i)-128)/127
          const flare = .5*Math.abs(x*offset.x + z*offset.z) + .35*Math.abs(spin)
          shift.set(.5*offset.x + x*flare + z*spin, Math.min(0, offset.y), .5*offset.z + z*flare - x*spin).multiplyScalar(w*w)
          if (fixed) shift.applyQuaternion(fixed)
        }
        out.setXYZ(i, position.getX(i)+shift.x, position.getY(i)+shift.y, position.getZ(i)+shift.z)
      }
      out.needsUpdate = true
      if (moving.attributes.normal) normals(out, moving.attributes.normal)
    },
    reset() {
      if (!moving) return
      mesh.geometry = original
      moving.dispose()
      moving = null
    }
  }
}

/** Update after posing or moving a model. A zero delta pauses the simulation.
 *  Optional shift adds apparent motion this frame in world metres.
 *  Older files, rigid models and reduced motion require no controller. */
export function clothMotion(root, { reducedMotion = false } = {}) {
  if (reducedMotion) return null
  const supports = [], pieces = []
  root.traverse(owner => {
    const panels = owner.userData.cloth
    if (!Array.isArray(panels) || !panels.length || panels.length > 255) return
    if (!panels.every(p => p && Object.hasOwn(fit, p.kind) && Array.isArray(p.edge) &&
      (p.kind !== 'ribbon' || Array.isArray(p.tip)))) return
    const states = panels.map(panel => support(owner, panel))
    supports.push(...states)
    for (const child of owner.children) if (painted(child.geometry)) pieces.push(surface(child, states))
  })
  if (!pieces.length) return null
  let quiet = 0, sleeping = false
  return {
    get sleeping() { return sleeping },
    update(seconds, shift) {
      if (!Number.isFinite(seconds) || seconds < 0) throw RangeError('Check elapsed seconds')
      if (shift != null && !Number.isFinite(shift.x + shift.y + shift.z)) throw RangeError('Check cloth translation')
      if (!seconds) return false
      const gap = seconds > .2
      let moved = false
      for (const support of supports) if (support.advance(gap ? 0 : seconds, sleeping, shift)) moved = true
      if (sleeping && !moved) return false
      quiet = moved ? 0 : quiet + seconds
      sleeping = gap || quiet >= 2.5
      for (const piece of pieces) piece.apply()
      return true
    },
    reset() {
      for (const piece of pieces) piece.reset()
      for (const support of supports) support.reset()
      quiet = 0
      sleeping = false
    }
  }
}
