import {
  Bone, Box3, BufferAttribute, BufferGeometry, Color, DataTexture, Group, Matrix4, Mesh, MeshBasicMaterial, MeshPhysicalMaterial,
  MeshStandardMaterial, Object3D, Skeleton, SkinnedMesh, Sphere, Vector2, Vector3,
} from 'three'
import { onlyTights, shadeTights } from './tights.js'

// A finished person from people.js as plain data, so that a worker can build them while the page does something else.
// Three.js objects cannot be posted. packFigure lays every number in one buffer, which is handed over and not copied,
// and unpackFigure makes the same person of it in a few milliseconds, without the generator.

const objects = { Object3D, Group, Bone, Mesh, SkinnedMesh }
const materials = { MeshStandardMaterial, MeshPhysicalMaterial, MeshBasicMaterial }
const values = { Color, Vector2, Vector3, Matrix4 }
const arrays = { Float32Array, Uint32Array, Uint16Array, Uint8Array, Int32Array, Int16Array, Int8Array, Uint8ClampedArray }
// An object's own simple settings, beside where it is.
const settings = ['name', 'visible', 'castShadow', 'receiveShadow', 'frustumCulled', 'renderOrder', 'matrixAutoUpdate']
// What three keeps for itself, and what is carried by other means.
const own = new Set(['uuid', 'version', 'defines', 'userData', 'source', 'matrix', 'mipmaps', 'updateRanges', 'renderTarget', 'pmremVersion', 'onUpdate', '_listeners'])
const hooks = ['onBeforeCompile', 'customProgramCacheKey', 'onBeforeRender', 'onAfterRender', 'onBeforeShadow', 'onAfterShadow']

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b)
const refuse = what => { throw Error('A parcel cannot carry ' + what) }
const isArray = ArrayBuffer.isView

/**
 * A person, or any tree of groups, bones and meshes, as plain data. Post it with the list of what to hand over:
 * `postMessage(parcel, [parcel.buffer])`. What you packed stays whole. Anything that cannot be carried is refused.
 */
export function packFigure(root) {
  const lists = { nodes: [], geometries: [], materials: [], textures: [], images: [], skeletons: [] }, at = new Map(), stored = []
  let size = 0
  // Each thing once, however many share it.
  const once = (list, thing, make) => {
    if (!at.has(thing)) {
      at.set(thing, lists[list].length)
      lists[list].push(null)
      lists[list][at.get(thing)] = make(thing)
    }
    return at.get(thing)
  }
  const numbers = array => {
    if (!at.has(array)) {
      const type = array.constructor.name
      if (!(type in arrays)) refuse('a ' + type)
      at.set(array, { type, from: size, length: array.length })
      stored.push(array)
      size += Math.ceil(array.byteLength/8)*8
    }
    return at.get(array)
  }
  const attribute = a => {
    if (!a.isBufferAttribute || a.isInstancedBufferAttribute) refuse('an interleaved or instanced attribute')
    return { array: numbers(a.array), itemSize: a.itemSize, normalized: a.normalized, name: a.name, usage: a.usage }
  }
  const each = (record, change) => Object.fromEntries(Object.entries(record).map(([key, value]) => [key, change(value)]))
  // What differs from a new one of the same kind.
  const changes = (thing, fresh, what) => {
    if (!same(thing.defines, fresh.defines) || thing.isTexture && !thing.matrixAutoUpdate) refuse(`the own defines or matrix of ${what}`)
    const out = {}
    for (const [key, value] of Object.entries(thing)) {
      if (own.has(key) || hooks.includes(key) || value === fresh[key]) continue
      if (value?.isTexture) out[key] = { texture: once('textures', value, texture) }
      else if (Array.isArray(value) && value.every(v => typeof v === 'number')) { if (!same(value, fresh[key])) out[key] = { value } }
      else if (value && typeof value === 'object') {
        if (fresh[key]?.equals?.(value)) continue
        const kind = Object.keys(values).find(name => value['is' + name])
        if (!kind) refuse(`${key} of ${what}`)
        out[key] = { kind, value: value.toArray() }
      } else if (typeof value === 'function') refuse(`${key} of ${what}`)
      else out[key] = { value }
    }
    return out
  }
  const texture = t => {
    if (!isArray(t.image?.data) || t.mipmaps.length) refuse(`the picture ${t.name || 'without a name'}, which is not plain data`)
    const image = once('images', t.source, ({ data: { data, width, height } }) => ({ data: numbers(data), width, height }))
    return { image, changes: changes(t, new DataTexture(), 'a picture'), userData: t.userData }
  }
  const material = m => {
    if (!(m.type in materials)) refuse('a ' + m.type)
    if (hooks.some(hook => Object.hasOwn(m, hook)) && !onlyTights(m)) refuse(`the shader of ${m.name || m.type}`)
    return { type: m.type, changes: changes(m, new materials[m.type](), m.name || m.type), userData: m.userData }
  }
  const geometry = g => {
    if (!g.isBufferGeometry || g.isInstancedBufferGeometry) refuse('an instanced shape')
    return {
      name: g.name, index: g.index && attribute(g.index), attributes: each(g.attributes, attribute), groups: g.groups,
      morphs: each(g.morphAttributes, list => list.map(attribute)), relative: g.morphTargetsRelative, range: [g.drawRange.start, g.drawRange.count],
      box: g.boundingBox && [...g.boundingBox.min, ...g.boundingBox.max], sphere: g.boundingSphere && [...g.boundingSphere.center, g.boundingSphere.radius], userData: g.userData,
    }
  }
  // Every node first: a skeleton may name bones further on in the tree.
  root.traverse(node => once('nodes', node, () => null))
  const inTree = node => { if (!at.has(node)) refuse('a bone outside the figure'); return at.get(node) }
  const skeleton = ({ bones, boneInverses }) => ({ bones: bones.map(inTree), inverses: boneInverses.map(m => m.toArray()) })
  root.traverse(node => {
    const what = node.name || node.type
    if (!(node.type in objects) || node.isInstancedMesh || node.isBatchedMesh) refuse('a ' + node.type)
    if (node.animations.length || node.customDepthMaterial || node.customDistanceMaterial || hooks.some(hook => Object.hasOwn(node, hook))) refuse(`the animations or own drawing of ${what}`)
    if (Array.isArray(node.material)) refuse('several materials on ' + what)
    const packed = {
      type: node.type, children: node.children.map(child => at.get(child)), settings: Object.fromEntries(settings.map(key => [key, node[key]])),
      position: node.position.toArray(), quaternion: node.quaternion.toArray(), scale: node.scale.toArray(), order: node.rotation.order, layers: node.layers.mask, userData: node.userData,
    }
    if (!node.matrixAutoUpdate) packed.matrix = node.matrix.toArray()
    if (node.isMesh) Object.assign(packed, {
      geometry: once('geometries', node.geometry, geometry), material: once('materials', node.material, material), weights: node.morphTargetInfluences && [...node.morphTargetInfluences],
    })
    if (node.isSkinnedMesh) Object.assign(packed, { skeleton: once('skeletons', node.skeleton, skeleton), bindMode: node.bindMode, bind: node.bindMatrix.toArray() })
    lists.nodes[at.get(node)] = packed
  })
  const buffer = new ArrayBuffer(size)
  for (const array of stored) {
    const { from } = at.get(array)
    new Uint8Array(buffer, from, array.byteLength).set(new Uint8Array(array.buffer, array.byteOffset, array.byteLength))
  }
  return { buffer, ...structuredClone(lists) }
}

/** The person in a parcel from `packFigure`, as they were built. The parcel's buffer is theirs from then on: unpack it once. */
export function unpackFigure({ buffer, nodes, geometries, materials: looks, textures, images, skeletons }) {
  const numbers = new Map(), array = ({ type, from, length }) => {
    if (!numbers.has(from)) numbers.set(from, new arrays[type](buffer, from, length))
    return numbers.get(from)
  }
  const attribute = ({ array: data, itemSize, normalized, name, usage }) => Object.assign(new BufferAttribute(array(data), itemSize, normalized), { name, usage })
  const settle = (thing, changes, made) => {
    for (const [key, { kind, value, texture }] of Object.entries(changes)) thing[key] = texture !== undefined ? made[texture] : kind ? new values[kind]().fromArray(value) : value
  }
  const sources = images.map(({ data, width, height }) => new DataTexture(array(data), width, height).source)
  const pictures = textures.map(({ image, changes, userData }) => {
    const t = new DataTexture()
    t.source = sources[image]
    settle(t, changes)
    return Object.assign(t, { userData, needsUpdate: true })
  })
  const finishes = looks.map(({ type, changes, userData }) => {
    const m = new materials[type]()
    settle(m, changes, pictures)
    return Object.assign(m, { userData })
  })
  const shapes = geometries.map(({ name, index, attributes, groups, morphs, relative, range, box, sphere, userData }) => {
    const g = Object.assign(new BufferGeometry(), { name, groups, morphTargetsRelative: relative, userData })
    if (index) g.setIndex(attribute(index))
    for (const [key, packed] of Object.entries(attributes)) g.setAttribute(key, attribute(packed))
    for (const [key, list] of Object.entries(morphs)) g.morphAttributes[key] = list.map(attribute)
    g.setDrawRange(...range)
    if (box) g.boundingBox = new Box3(new Vector3(...box.slice(0, 3)), new Vector3(...box.slice(3)))
    if (sphere) g.boundingSphere = new Sphere(new Vector3(...sphere.slice(0, 3)), sphere[3])
    return g
  })
  const made = nodes.map(({ type, geometry, material }) => geometry === undefined ? new objects[type]() : new objects[type](shapes[geometry], finishes[material]))
  const bones = skeletons.map(({ bones, inverses }) => new Skeleton(bones.map(i => made[i]), inverses.map(m => new Matrix4().fromArray(m))))
  made.forEach((node, i) => {
    const { children, settings, position, quaternion, scale, order, layers, userData, matrix, weights, skeleton, bindMode, bind } = nodes[i]
    Object.assign(node, settings, { userData })
    node.rotation.order = order
    node.position.fromArray(position)
    node.quaternion.fromArray(quaternion)
    node.scale.fromArray(scale)
    node.layers.mask = layers
    if (matrix) node.matrix.fromArray(matrix)
    if (weights) node.morphTargetInfluences = weights
    if (skeleton !== undefined) {
      node.bindMode = bindMode
      node.bind(bones[skeleton], new Matrix4().fromArray(bind))
    }
    for (const child of children) node.add(made[child])
  })
  const [root] = made
  shadeTights(root)
  root.updateMatrixWorld(true)
  return root
}
