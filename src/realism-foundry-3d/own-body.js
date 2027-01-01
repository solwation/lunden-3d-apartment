import { MathUtils, Quaternion, Vector3 } from 'three'

// Keeps an empty hand of a posed person out of their own hips, thighs and trunk, clothes included. The body is a few
// shapes round its bones, learnt from the finished surface: how far out it is in `bands` along the bone and `sectors`
// round it. Cloth folds otherwise on a seat than standing, so each shape is learnt in both and mixed between.

const { lerp, clamp } = MathUtils, bands = 12, sectors = 20
// How far off the hand keeps, how far past a shape's ends that is rounded off, and how much thicker a skirt makes the
// thighs it lies on.
const off = .004, past = .05, lies = .015
// How many points of a hand are tried, and how often it is moved on.
const points = 24, tries = 6
// Nearer the bone than this, a hand goes out to its own side rather than the way it is.
const middle = .2
const limb = /^(left|right)(Shoulder|UpperArm|LowerArm|Hand|Thumb|Index|Middle|Ring|Little)|^head$|^neck$|Eye$/, soft = /^Skirt/, leg = /Leg$/, trunk = /^(hips|spine|chest|upperChest)$/

/**
 * p: a poser on the figure's own bones, as made, without those of its skirt. hands: the sides whose hand is empty.
 * Call seated() once with the bones as they sit.
 */
export function ownBody(p, mesh, size, hands) {
  const { geometry, skeleton } = mesh, { position, skinIndex, skinWeight } = geometry.attributes, v = () => new Vector3()
  const body = [], all = { left: [], right: [] }
  for (let i = 0; i < position.count; i++) {
    const { name } = skeleton.bones[skinIndex.getX(i)], at = v().fromBufferAttribute(position, i)
    if (!limb.test(name)) {
      body.push({ name, i, at })
      continue
    }
    const side = hands.find(side => name.startsWith(side))
    if (side && !/(Shoulder|Arm|Eye)$/.test(name)) all[side].push({ name, from: at, at: at.clone().sub(p.rest.get(name)), far: Infinity })
  }
  const tips = Object.fromEntries(hands.map(side => {
    const picked = []
    // Each as far as can be from those picked before.
    for (let next = all[side][0]; picked.length < Math.min(points, all[side].length);) {
      picked.push({ name: next.name, at: next.at, now: v() })
      for (const point of all[side]) point.far = Math.min(point.far, point.from.distanceToSquared(next.from))
      next = all[side].reduce((a, b) => b.far > a.far ? b : a)
    }
    return [side, picked]
  }))

  const at = name => p.rest.get(name), low = at('leftUpperLeg').y, waist = Math.max(at('spine').y, low + .05*size), wears = body.some(({ name }) => soft.test(name))
  const round = (name, from, top, bottom, takes) => ({ name, rest: at(name), x: from.x, z: from.z, top, long: top - bottom, takes, far: null, sat: null, place: v(), turn: new Quaternion(), back: new Quaternion() })
  const shapes = [
    // The cloth between the legs belongs to neither.
    ...['left', 'right'].map(side => round(side + 'UpperLeg', at(side + 'UpperLeg'), low, at(side + 'LowerLeg').y, (name, x) => name === side + 'UpperLeg' || !leg.test(name) && (side === 'left' ? x > 0 : x < 0))),
    round('hips', at('spine'), waist, low - .06*size, name => !leg.test(name)),
    round('spine', at('upperChest'), at('upperChest').y, at('spine').y, name => trunk.test(name)),
    round('upperChest', at('upperChest'), at('neck').y, at('upperChest').y - .06*size, name => trunk.test(name))
  ]
  const way = v(), place = v(), out = v(), most = v()

  /** How far out the body is round each bone, its points where `where` puts them. */
  function learn(key, where) {
    for (const shape of shapes) {
      const far = new Float32Array(bands*sectors), wide = shape[key] = new Float32Array(bands*sectors)
      for (const point of body) {
        if (!shape.takes(point.name, point.at.x) || !where(point, shape, place)) continue
        const x = place.x - shape.x, z = place.z - shape.z, t = (shape.top - place.y)/shape.long
        if (t < 0 || t > 1) continue
        const i = Math.min(bands - 1, Math.floor(t*bands))*sectors + Math.floor((Math.atan2(x, z)/(2*Math.PI) + 1)*sectors + .5)%sectors
        far[i] = Math.max(far[i], Math.hypot(x, z))
      }
      // A low-detail surface has few points: each counts for what is next to it too.
      for (let band = 0; band < bands; band++) for (let k = 0; k < sectors; k++) for (const b of [band - 1, band, band + 1]) if (b >= 0 && b < bands) for (const by of [sectors - 1, 0, 1]) {
        const i = band*sectors + k
        wide[i] = Math.max(wide[i], far[b*sectors + (k + by)%sectors])
      }
      if (wears && key === 'sat' && leg.test(shape.name)) for (let i = 0; i < wide.length; i++) wide[i] += lies
    }
  }
  /** Where a point of the body is now, in the frame that a shape's bone has as made. */
  function folded({ name, i, at }, shape, into) {
    if (soft.test(name)) return false
    into.set(0, 0, 0)
    for (let k = 0; k < 4; k++) {
      const share = skinWeight.getComponent(i, k), bone = share && p.bones.get(skeleton.bones[skinIndex.getComponent(i, k)].name)
      if (bone) into.addScaledVector(out.copy(at).sub(p.rest.get(bone.name)).applyMatrix4(bone.matrixWorld), share)
    }
    into.sub(shape.place).applyQuaternion(shape.back).add(shape.rest)
    return true
  }
  function locate() {
    for (const shape of shapes) {
      const { matrixWorld } = p.bones.get(shape.name)
      shape.place.setFromMatrixPosition(matrixWorld)
      shape.back.copy(shape.turn.setFromRotationMatrix(matrixWorld)).invert()
    }
  }
  /** How far a place has to go along `way` to be out of a shape, both in the frame that its bone has as made. */
  function inside({ x: fromX, z: fromZ, top, long, far, sat }, { x, y, z }, seated) {
    const t = (top - y)/long, over = Math.max(0, -t, t - 1)*long
    if (over >= past) return 0
    x -= fromX; z -= fromZ
    const r = Math.hypot(x, z), at = clamp(t*bands - .5, 0, bands - 1), band = Math.min(bands - 2, Math.floor(at)), k = (Math.atan2(x, z)/(2*Math.PI) + 1)*sectors, sector = Math.floor(k)
    const round = (of, band) => lerp(of[band*sectors + sector%sectors], of[band*sectors + (sector + 1)%sectors], k - sector), from = of => lerp(round(of, band), round(of, band + 1), at - band)
    const edge = (sat && seated ? lerp(from(far), from(sat), seated) : from(far))*Math.sqrt(1 - (over/past)**2) + off
    if (edge <= r) return 0
    const along = x*way.x + z*way.z
    return -along + Math.sqrt(along*along + edge*edge - r*r)
  }

  learn('far', ({ at }, shape, into) => into.copy(at))
  return {
    seated() {
      locate()
      learn('sat', folded)
    },
    /** How the empty hand on that side has to move to be out of the body, into `by`. Whether it has to at all. */
    wayOut(side, by, seated) {
      const aside = side === 'left' ? 1 : -1
      locate()
      for (const { name, at, now } of tips[side]) now.copy(at).applyMatrix4(p.bones.get(name).matrixWorld)
      by.set(0, 0, 0)
      for (let n = 0; n < tries; n++) {
        let furthest = 1e-5
        for (const shape of shapes) {
          // The whole hand goes one way: from the bone to its middle, or to its own side where that says nothing.
          way.set(0, 0, 0)
          for (const { now } of tips[side]) way.add(place.copy(now).add(by).sub(shape.place).applyQuaternion(shape.back))
          way.divideScalar(tips[side].length).add(shape.rest)
          way.set(way.x - shape.x, 0, way.z - shape.z)
          way.x += aside*Math.max(0, middle*size - way.length())
          way.normalize()
          for (const { now } of tips[side]) {
            const far = inside(shape, place.copy(now).add(by).sub(shape.place).applyQuaternion(shape.back).add(shape.rest), seated)
            if (far > furthest) { furthest = far; most.copy(way).applyQuaternion(shape.turn).multiplyScalar(far) }
          }
        }
        if (furthest === 1e-5) break
        by.add(most)
      }
      return by.lengthSq() > 0
    }
  }
}
