import { BufferAttribute, BufferGeometry, Color, DataTexture, DoubleSide, Group, LinearFilter, LinearMipmapLinearFilter, Mesh, MeshStandardMaterial, RepeatWrapping, SRGBColorSpace } from 'three'
import { leafLight } from './leaf-light.js'
import { drain, never } from './steps.js'
import { dressOf, levels, seasons, treeParts } from './tree-parts.js'

export { dressOf, leafLight, levels, seasons }

const texture = (pixels, width, height, colour, repeat) => {
  const map = new DataTexture(pixels, width, height)
  map.magFilter = LinearFilter
  map.minFilter = LinearMipmapLinearFilter
  map.generateMipmaps = map.needsUpdate = true
  map.anisotropy = 4
  if (colour) map.colorSpace = SRGBColorSpace
  if (repeat) map.wrapS = map.wrapT = RepeatWrapping
  return map
}

const geometryOf = ({ index, ...attributes }) => {
  const g = new BufferGeometry()
  for (const [name, array] of Object.entries(attributes)) g.setAttribute(name, new BufferAttribute(array, { uv: 2, tangent: 4 }[name] ?? 3))
  return g.setIndex(new BufferAttribute(index, 1))
}

/**
 * A broadleaf tree that stands at the origin, in metres. The same species and seed give the same tree at every level and
 * in every season. `skeleton` lists its limbs, for animals that climb and for wind.
 */
export function tree(options) { return drain(treeSteps(options)) }

/** A shrub: several stems from the ground, by the same rules and with the same parts as a tree. */
export function shrub(options) { return drain(shrubSteps(options)) }
export function* shrubSteps({ species = 'hazel', height = 2, ...rest } = {}, spent = never) {
  const made = yield* treeSteps({ ...rest, species, height }, spent)
  made.root.name = 'Shrub'
  return made
}

/** The same tree in steps, for a host that spreads the work over several frames: see steps.js. */
export function* treeSteps({ species = 'maple', season = 'summer', detail = 'full', ...rest } = {}, spent = never) {
  const made = yield* treeParts({ ...rest, species, season, detail }, spent), { bark, twigs, skeleton, crown } = made, level = levels[detail], dress = dressOf(species, season), root = new Group(), colour = new Color(dress.colour(species))
  if (dress.towards) colour.lerp(new Color(dress.towards), .5)
  root.name = 'Tree'
  const wood = new Mesh(geometryOf(made.wood), new MeshStandardMaterial({
    name: 'Bark', vertexColors: true, roughness: species === 'birch' ? .78 : .95, map: texture(bark.colour, bark.width, bark.height, true, true),
    ...(level.bark < 256 ? {} : { normalMap: texture(bark.normal, bark.width, bark.height, false, true) })
  }))
  const leaves = new Mesh(geometryOf(made.leaves), leafLight(new MeshStandardMaterial({
    name: 'Leaves', vertexColors: true, color: colour, roughness: .82, side: DoubleSide, alphaTest: dress.bare ? .36 : detail === 'full' ? .45 : .35, map: texture(twigs.pixels, twigs.size, twigs.size, true)
  }), .55, !!dress.bare))
  leaves.material.shadowSide = DoubleSide
  wood.name = 'Wood'
  leaves.name = dress.bare ? 'Twigs' : dress.flowers ? 'Flowers' : 'Leaves'
  root.add(wood, leaves)
  root.traverse(o => { if (o.isMesh) o.castShadow = o.receiveShadow = true })
  return { root, wood, leaves, skeleton, crown }
}
