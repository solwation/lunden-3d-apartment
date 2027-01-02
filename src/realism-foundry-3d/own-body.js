import { MathUtils, Matrix4, Quaternion, Vector3 } from 'three'
import { mergeAttributes } from 'three/addons/utils/BufferGeometryUtils.js'

// Keeps the hands and forearms of a posed person out of their own hips, thighs and trunk, clothes included. The body is a few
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

// Figure already includes every layer. With separate meshes the clothes sit
// beside Skin. A GLB can give each layer its own Skeleton over the same bones.
function worn(mesh) {
  if (mesh.name === 'Figure') return mesh.geometry.attributes
  const { bones } = mesh.skeleton
  const parts = mesh.parent.children.filter(part => part.isSkinnedMesh &&
    part.skeleton.bones.length === bones.length && part.skeleton.bones.every((bone, i) => bone === bones[i]))
  if (parts.length === 1) return mesh.geometry.attributes
  // Only for the measurements at setup. Leave the rig and draw meshes alone.
  const collect = name => mergeAttributes(parts.map(part => part.geometry.attributes[name]))
  return { position: collect('position'), skinIndex: collect('skinIndex'), skinWeight: collect('skinWeight') }
}

/**
 * p: a poser on the figure's own bones, as made, without those of its skirt. hands: the sides to measure.
 * Call seated() once with the bones as they sit.
 */
export function ownBody(p, mesh, size, hands) {
  const { skeleton } = mesh, { position, skinIndex, skinWeight } = worn(mesh), v = () => new Vector3(), names = skeleton.bones.map(({ name }) => name)
  // Of each bone: part of the body, or of which hand.
  const kinds = names.map(name => limb.test(name) ? /(Shoulder|Arm|Eye)$/.test(name) ? null : hands.find(side => name.startsWith(side)) : 'body')
  const body = [], all = { left: [], right: [] }, sleeves = { left: [], right: [] }
  for (let i = 0; i < position.count; i++) {
    const kind = kinds[skinIndex.getX(i)]
    if (kind === 'body') body.push(i)
    else if (kind) all[kind].push(i)
    else {
      const name = names[skinIndex.getX(i)]
      if (name === 'leftLowerArm') sleeves.left.push(i)
      if (name === 'rightLowerArm') sleeves.right.push(i)
    }
  }
  const made = new Float32Array(3*body.length), folded = new Float32Array(3*body.length)
  body.forEach((i, n) => { made[3*n] = position.getX(i); made[3*n + 1] = position.getY(i); made[3*n + 2] = position.getZ(i) })
  const sample = (mine, count = points) => {
    const far = new Float32Array(mine.length).fill(Infinity), picked = []
    // Each as far as can be from those picked before.
    for (let next = 0; picked.length < Math.min(count, mine.length);) {
      const i = mine[next], name = names[skinIndex.getX(i)], x = position.getX(i), y = position.getY(i), z = position.getZ(i)
      picked.push({ name, at: v().set(x, y, z).sub(p.rest.get(name)), now: v() })
      next = 0
      for (let n = 0; n < mine.length; n++) {
        const k = mine[n]
        far[n] = Math.min(far[n], (position.getX(k) - x)**2 + (position.getY(k) - y)**2 + (position.getZ(k) - z)**2)
        if (far[n] > far[next]) next = n
      }
    }
    return picked
  }
  const palms = Object.fromEntries(hands.map(side => [side, sample(all[side])]))
  const arms = Object.fromEntries(hands.map(side => [side, sample(sleeves[side], 48)]))

  const at = name => p.rest.get(name), low = at('leftUpperLeg').y, waist = Math.max(at('spine').y, low + .05*size), isSoft = names.map(name => soft.test(name)), wears = body.some(i => isSoft[skinIndex.getX(i)])
  const round = (name, from, top, bottom, takes) => ({ name, rest: at(name), x: from.x, z: from.z, top, long: top - bottom, takes: names.map(name => [takes(name, -1), takes(name, 1)]), far: null, sat: null, place: v(), turn: new Quaternion(), back: new Quaternion() })
  const shapes = [
    // The cloth between the legs belongs to neither.
    ...['left', 'right'].map(side => round(side + 'UpperLeg', at(side + 'UpperLeg'), low, at(side + 'LowerLeg').y, (name, x) => name === side + 'UpperLeg' || !leg.test(name) && (side === 'left' ? x > 0 : x < 0))),
    round('hips', at('spine'), waist, low - .06*size, name => !leg.test(name)),
    round('spine', at('upperChest'), at('upperChest').y, at('spine').y, name => trunk.test(name)),
    round('upperChest', at('upperChest'), at('neck').y, at('upperChest').y - .06*size, name => trunk.test(name))
  ]
  const way = v(), place = v(), out = v(), most = v()

  /** How far out the body is round each bone, its points in `from` as made, or as its bones are now when `now`. */
  function learn(key, from, now) {
    for (const shape of shapes) {
      const far = shape[key + 'Seen'] = new Float32Array(bands*sectors), wide = shape[key] = new Float32Array(bands*sectors), { takes, back, rest } = shape
      for (let n = 0; n < body.length; n++) {
        const bone = skinIndex.getX(body[n])
        if (!takes[bone][made[3*n] > 0 ? 1 : 0] || now && isSoft[bone]) continue
        place.fromArray(from, 3*n)
        // Once seated, a shoe or the chest can be directly below or above a thigh.
        // Measure only what bends with that thigh. Skirts use the allowance below.
        if (now && leg.test(shape.name) && names[bone] !== shape.name) continue
        if (now) place.sub(shape.place).applyQuaternion(back).add(rest)
        const t = (shape.top - place.y)/shape.long
        if (t < 0 || t > 1) continue
        const x = place.x - shape.x, z = place.z - shape.z, i = Math.min(bands - 1, Math.floor(t*bands))*sectors + Math.floor((Math.atan2(x, z)/(2*Math.PI) + 1)*sectors + .5)%sectors
        far[i] = Math.max(far[i], x*x + z*z)
      }
      // A low-detail surface has few points: each counts for what is next to it too.
      for (let band = 0; band < bands; band++) for (let k = 0; k < sectors; k++) {
        let most = 0
        for (let b = Math.max(0, band - 1); b <= Math.min(bands - 1, band + 1); b++) for (const by of [sectors - 1, 0, 1]) most = Math.max(most, far[b*sectors + (k + by)%sectors])
        // A skirt bridges both thighs. Keep at least the room its cut took before it folded.
        const i = band*sectors + k
        wide[i] = wears && now && leg.test(shape.name) ? Math.max(Math.sqrt(most), shape.far[i]) + lies : Math.sqrt(most)
      }
    }
  }
  /** Where every point of the body but a skirt's is now. */
  function fold() {
    const moves = skeleton.bones.map(({ name }) => p.bones.has(name) ? p.bones.get(name).matrixWorld.clone().multiply(new Matrix4().makeTranslation(p.rest.get(name).clone().negate())) : null)
    for (let n = 0; n < body.length; n++) {
      const i = body[n]
      out.set(0, 0, 0)
      for (let k = 0; k < 4; k++) {
        const share = skinWeight.getComponent(i, k), move = share && moves[skinIndex.getComponent(i, k)]
        if (move) out.addScaledVector(place.fromArray(made, 3*n).applyMatrix4(move), share)
      }
      out.toArray(folded, 3*n)
    }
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

  learn('far', made, false)
  return {
    seated() {
      locate()
      fold()
      learn('sat', folded, true)
    },
    /** How far a folded thigh's cloth is out from its bone toward `way`, a share `along` of the way to the knee. */
    thighAt(side, along, toward) {
      locate()
      const shape = shapes[side === 'left' ? 0 : 1], { satSeen: seen, sat } = shape
      way.copy(toward).applyQuaternion(shape.back)
      const at = clamp(along*bands - .5, 0, bands - 1), band = Math.min(bands - 2, Math.floor(at)), k = Math.round((Math.atan2(way.x, way.z)/(2*Math.PI) + 1)*sectors)
      const most = band => Math.max(...[-1, 0, 1].map(by => seen[band*sectors + (k + by)%sectors]))
      // The skin may be gone under a skirt. Then the nearest there is counts.
      const from = band => {
        for (let by = 0; by < bands; by++) for (const near of [band + by, band - by]) if (near >= 0 && near < bands && most(near)) return Math.sqrt(most(near))
        return sat[band*sectors + k%sectors]
      }
      return lerp(from(band), from(band + 1), at - band) + (wears ? lies : 0)
    },
    /** How the hand or forearm on that side has to move to be out of the body, into `by`. Whether it has to at all. */
    wayOut(side, by, seated, forearm = false) {
      const tips = forearm ? arms : palms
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
