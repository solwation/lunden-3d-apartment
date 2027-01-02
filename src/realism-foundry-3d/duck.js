import { Bone, Box3, BufferAttribute, BufferGeometry, DataTexture, Group, LinearFilter, LinearMipmapLinearFilter, Matrix4, MeshStandardMaterial, Skeleton, SkinnedMesh, Sphere, SRGBColorSpace, Vector3 } from 'three'
import { birds, details, duckShapeSteps, jointNames, parentOf } from './duck-body.js'
import { duckPaintSteps } from './duck-plumage.js'
import { duckBones, moves, necks, resting } from './duck-rig.js'
import { drain, never } from './steps.js'

export { duckBones, duckPaintSteps, duckShapeSteps, moves as duckMoves, necks, resting }
/** How wide and high each picture is. */
export const pictures = { full: 1024, light: 512 }
/** Saved poses, each a moment of what the duck can do. */
export const poses = {
  standing: {}, walking: { travel: .05 }, swimming: { afloat: 1, kick: .8, paddle: .9, forward: .08 }, dabbling: moves.dabble.at(2.1), upended: moves.upend.at(2.4), preening: { preen: 1, eyes: .6 }, roosting: { sit: 1, tuck: 1, eyes: 0 },
  'taking off': { ...moves.takeOff.at(.62), lift: 0 }, flying: { ...moves.fly.at(.045), lift: 0 }, landing: { ...moves.land.at(.72), lift: 0 }
}
const flying = ['taking off', 'flying', 'landing']
const known = (name, value, table) => { if (typeof value !== 'string' || !Object.hasOwn(table, value)) throw RangeError(`Unknown ${name}: ${value}`) }

const skins = new Map(), coats = new Map()
function picture(data, size, name, srgb) {
  const t = new DataTexture(data, size, size)
  t.name = name; t.magFilter = LinearFilter; t.minFilter = LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 4
  if (srgb) t.colorSpace = SRGBColorSpace
  t.needsUpdate = true
  return t
}
/** Ducks of one kind and detail share their skin and plumage, so a flock costs one of each. */
function* skinFor(bird, detail, spent) {
  const key = bird + ' ' + detail
  if (!skins.has(key)) {
    const s = yield* duckShapeSteps({ bird, detail }, spent), g = new BufferGeometry(), weights = new Uint8Array(s.weights.length)
    for (let i = 0; i < weights.length; i += 4) { let left = 255; for (let k = 3; k > 0; k--) left -= weights[i + k] = Math.round(255*s.weights[i + k]); weights[i] = left }
    g.setAttribute('position', new BufferAttribute(s.position.map(v => v/100), 3)); g.setAttribute('normal', new BufferAttribute(s.normal, 3)); g.setAttribute('tangent', new BufferAttribute(s.tangent, 4)); g.setAttribute('uv', new BufferAttribute(s.uv, 2))
    g.setAttribute('skinIndex', new BufferAttribute(s.joints, 4)); g.setAttribute('skinWeight', new BufferAttribute(weights, 4, true))
    g.setIndex(new BufferAttribute(s.position.length/3 < 65536 ? new Uint16Array(s.index) : s.index, 1))
    skins.set(key, { geometry: g, rest: s.rest, parts: s.parts })
  }
  return skins.get(key)
}
function* coatFor(bird, size, spent) {
  const key = bird + ' ' + size
  if (!coats.has(key)) {
    const p = yield* duckPaintSteps({ bird, size }, spent), shine = picture(p.shine, size, bird + ' shine')
    const m = new MeshStandardMaterial({ map: picture(p.colour, size, bird + ' plumage', true), normalMap: picture(p.relief, size, bird + ' feathers'), roughnessMap: shine, metalnessMap: shine, roughness: 1, metalness: 1 })
    m.name = 'Plumage'
    coats.set(key, m)
  }
  return coats.get(key)
}

export function duck(options) { return drain(duckSteps(options)) }
/** The same duck in steps, see steps.js. Its result is what `duck` returns. */
export function* duckSteps(options = {}, spent = never) {
  const { bird = 'drake', pose = 'standing', size = 1, detail = 'full' } = options
  known('bird', bird, birds); known('pose', pose, poses); known('detail', detail, details)
  if (!Number.isFinite(size) || size < .7 || size > 1.3) throw RangeError('Expected size from 0.7 to 1.3')
  if (bird === 'duckling' && flying.includes(pose)) throw RangeError('A duckling cannot fly yet: ' + pose)
  const { geometry, rest } = yield* skinFor(bird, detail, spent), material = yield* coatFor(bird, pictures[detail], spent)
  const root = new Group(), joints = {}, mesh = new SkinnedMesh(geometry, material)
  root.name = 'Duck'; mesh.name = bird[0].toUpperCase() + bird.slice(1); mesh.castShadow = mesh.receiveShadow = true
  for (const name of jointNames) {
    const bone = joints[name] = new Bone(), parent = parentOf[name], at = rest[name], from = parent ? rest[parent] : [0, 0, 0]
    bone.name = name; bone.position.set(...at.map((v, i) => (v - from[i])/100)); (parent ? joints[parent] : root).add(bone)
  }
  const order = jointNames.map(name => joints[name])
  mesh.bind(new Skeleton(order, jointNames.map(name => new Matrix4().makeTranslation(...rest[name].map(v => -v/100)))), new Matrix4())
  root.add(mesh)
  const withers = birds[bird].withers/100*size, chosen = poses[pose]
  let water = 0
  const setPose = (next = {}) => {
    for (const [key, value] of Object.entries(next)) { if (!Object.hasOwn(resting, key)) throw RangeError('Unknown movement: ' + key); if (!Number.isFinite(value)) throw RangeError('Expected a number for ' + key) }
    const all = { ...chosen, ...next }, bones = duckBones(bird, { ...all, lift: all.lift ? all.lift/size : 0, travel: all.travel ? all.travel/size : 0 })
    for (const name of jointNames) { const { turn, at, size: big } = bones[name], bone = joints[name]; bone.quaternion.set(...turn); bone.position.set(at[0]/100, at[1]/100, at[2]/100); bone.scale.setScalar(big) }
    // The size and the height of the whole bird sit in its first bone, because a skinned mesh has no place of its own.
    joints.Hips.position.multiplyScalar(size).y += water; joints.Hips.scale.setScalar(size)
  }
  setPose()
  root.updateMatrixWorld(true)
  // In a saved pose the lowest point is on the ground, also when the bird swims or flies.
  mesh.computeBoundingBox()
  water = -mesh.boundingBox.min.y
  setPose()
  // Any pose stays inside this box, so a moving duck is never culled or missed by a ray.
  const reach = withers*3.4, box = new Box3(new Vector3(-reach, -reach, -reach), new Vector3(reach, reach*1.6, reach))
  mesh.boundingBox = box; mesh.boundingSphere = box.getBoundingSphere(new Sphere())
  root.userData = { bird, withers }
  root.updateMatrixWorld(true)
  return { root, joints, withers, water: chosen.afloat ? water : 0, setPose, material }
}
