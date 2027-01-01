import { BufferAttribute, BufferGeometry, ClampToEdgeWrapping, DataTexture, LinearFilter, LinearMipmapLinearFilter, MeshStandardMaterial, SkinnedMesh, SRGBColorSpace, Vector3 } from 'three'
import { figurePart } from './merged-figure.js'
import { handFrame } from './skeleton.js'

// A picture from the host on the skin of a person from people.js, such as a tattoo. It lies on
// copies of the skin's own triangles with their bones. At low detail these are up to 10 cm long,
// so whatever is laid between their corners sinks into the skin as a joint turns.

const { atan2, cos, max, min, sin } = Math
const over = .0004 // Metres from the skin.

/** What skinPicture takes: where on the forearm from elbow to wrist, how wide round it and how far turned from its back toward the thumb (radians), as [least, most, default]. */
export const skinPictureRanges = { from: [0, .9, .22], to: [.1, 1, .64], width: [.2, 2.4, 1.6], turn: [-3.1416, 3.1416, .5] }

/** The picture with clear edges, as they go on round the arm. */
function printOf({ data, width, height }) {
  const own = new Uint8Array(data)
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) if (!x || !y || x === width - 1 || y === height - 1) own[4*(y*width + x) + 3] = 0
  return Object.assign(new DataTexture(own, width, height), { name: 'skin picture', colorSpace: SRGBColorSpace, wrapS: ClampToEdgeWrapping, wrapT: ClampToEdgeWrapping,
    magFilter: LinearFilter, minFilter: LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true })
}

/**
 * Lays `picture`, { data, width, height } in RGBA, on a forearm of a figure with a skeleton and adds it
 * to `root`. The rows go from elbow to wrist and the columns toward the thumb. Its alpha is how much covers the skin.
 * `colour` (#rrggbb) tints it. Skin that a sleeve covers is not there, and neither is the picture. Null where nothing shows.
 */
export function skinPicture(root, { picture, side = 'left', colour = '#ffffff', ...options } = {}) {
  const o = Object.fromEntries(Object.entries(skinPictureRanges).map(([key, [,, value]]) => [key, value]))
  for (const [key, value] of Object.entries(options)) {
    if (!Object.hasOwn(o, key)) throw RangeError('Unknown option: ' + key)
    if (value !== undefined) o[key] = value
    const [least, most] = skinPictureRanges[key]
    if (!Number.isFinite(o[key]) || o[key] < least || o[key] > most) throw RangeError(`Expected ${key} from ${least} to ${most}`)
  }
  if (o.to - o.from < .05) throw RangeError('Expected to at least 0.05 after from')
  if (side !== 'left' && side !== 'right') throw RangeError('Unknown side: ' + side)
  if (typeof colour !== 'string' || !/^#[0-9a-f]{6}$/i.test(colour)) throw RangeError('Unknown colour: ' + colour)
  if (!(picture?.width > 2 && picture.height > 2) || picture.data?.length !== picture.width*picture.height*4) throw RangeError('Expected a picture as { data, width, height } in RGBA')
  const mesh = ['Skin', 'Figure'].map(name => root.getObjectByName(name)).find(m => m?.isSkinnedMesh), skin = figurePart(root, 'Skin')
  if (!mesh || !mesh.skeleton.bones.some(bone => bone.name === side + 'LowerArm')) throw RangeError('A picture on the skin needs a figure with a skeleton')

  const { bones, boneInverses } = mesh.skeleton, rest = new Map(bones.map((bone, i) => [bone.name, new Vector3().setFromMatrixPosition(boneInverses[i].clone().invert()).applyMatrix4(mesh.bindMatrixInverse)]))
  const elbow = rest.get(side + 'LowerArm'), way = rest.get(side + 'Hand').clone().sub(elbow), length = way.length(), { palm, across } = handFrame({ rest }, side)
  way.normalize()
  const back = palm.clone().negate().addScaledVector(way, palm.dot(way)).normalize(), thumb = across.clone().addScaledVector(way, -across.dot(way))
  thumb.addScaledVector(back, -thumb.dot(back)).normalize()

  const { position, normal, skinIndex, skinWeight } = skin.geometry.attributes, { array } = skin.geometry.index, at = new Vector3()
  const place = i => {
    at.fromBufferAttribute(position, i).sub(elbow)
    const angle = atan2(at.dot(thumb), at.dot(back)) - o.turn
    return [.5 + atan2(sin(angle), cos(angle))/o.width, (at.dot(way)/length - o.from)/(o.to - o.from)]
  }
  const points = [], faces = [], uv = [], joints = [], weights = []
  for (let t = 0; t < array.length; t += 3) {
    const corners = [array[t], array[t+1], array[t+2]]
    if (corners.some(i => at.fromBufferAttribute(position, i).distanceTo(elbow) > 1.2*length)) continue
    const on = corners.map(place), [u, v] = [0, 1].map(k => on.map(p => p[k]))
    // A triangle across the far side, where the way round starts anew, is left out.
    if (max(...u) < 0 || min(...u) > 1 || max(...v) < 0 || min(...v) > 1 || (max(...u) - min(...u))*o.width > Math.PI) continue
    corners.forEach((i, k) => {
      at.fromBufferAttribute(normal, i).multiplyScalar(over)
      points.push(position.getX(i) + at.x, position.getY(i) + at.y, position.getZ(i) + at.z)
      faces.push(normal.getX(i), normal.getY(i), normal.getZ(i))
      uv.push(...on[k])
      for (let n = 0; n < 4; n++) { joints.push(skinIndex.getComponent(i, n)); weights.push(skinWeight.getComponent(i, n)) }
    })
  }
  if (!points.length) return null
  const geometry = new BufferGeometry()
  for (const [name, data, size] of [['position', points, 3], ['normal', faces, 3], ['uv', uv, 2], ['skinWeight', weights, 4]]) geometry.setAttribute(name, new BufferAttribute(new Float32Array(data), size))
  geometry.setAttribute('skinIndex', new BufferAttribute(new Uint16Array(joints), 4))
  const laid = new SkinnedMesh(geometry, new MeshStandardMaterial({ name: 'skin picture', color: colour, map: printOf(picture), transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1, roughness: .7 }))
  laid.name = 'Skin picture'
  laid.frustumCulled = mesh.frustumCulled
  laid.applyMatrix4(mesh.matrix)
  laid.bind(mesh.skeleton, mesh.bindMatrix)
  mesh.parent.add(laid)
  return laid
}
