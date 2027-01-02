import { BufferAttribute, BufferGeometry, Color, DataTexture, DoubleSide, Group, LinearFilter, LinearMipmapLinearFilter, Mesh, MeshStandardMaterial, RepeatWrapping, SRGBColorSpace } from 'three'
import { drain, never } from './steps.js'
import { levels, seasons, treeParts } from './tree-parts.js'

export { levels, seasons }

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

/**
 * Light through leaves: a side turned from the sun glows a little in the leaf's own colour, and the back of a leaf keeps
 * the crown's soft shading. For a running app. It does not travel in a GLB.
 */
export function leafLight(material, amount = .55, twigs = false) {
  const before = material.onBeforeCompile, key = material.customProgramCacheKey
  material.onBeforeCompile = function (shader, renderer) {
    before?.call(this, shader, renderer)
    // Far away a bare twig covers part of a pixel. It then shows in that share of them.
    if (twigs) shader.fragmentShader = shader.fragmentShader.replace('#include <alphatest_fragment>', 'if (diffuseColor.a < .06 + .88*fract(52.9829189*fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))))) discard;')
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\nnormal = normalize(vNormal);')
      .replace('#include <lights_physical_pars_fragment>', `#include <lights_physical_pars_fragment>
        vec3 leafTint = vec3(0.);
        void leafDirect(const in IncidentLight light, const in vec3 p, const in vec3 n, const in vec3 v, const in vec3 c, const in PhysicalMaterial m, inout ReflectedLight sum) {
          RE_Direct_Physical(light, p, n, v, c, m, sum);
          sum.directDiffuse += light.color*BRDF_Lambert(leafTint)*${amount.toFixed(3)}*saturate(.35 - dot(n, light.direction));
        }
        #undef RE_Direct
        #define RE_Direct leafDirect`)
      .replace('#include <lights_fragment_begin>', 'leafTint = diffuseColor.rgb*vec3(1.05, 1.1, .6);\n#include <lights_fragment_begin>')
  }
  material.customProgramCacheKey = function () { return key.call(this) + '|leafLight' + amount + twigs }
  return material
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

/** The same tree in steps, for a host that spreads the work over several frames: see steps.js. */
export function* treeSteps({ species = 'maple', season = 'summer', detail = 'full', ...rest } = {}, spent = never) {
  const made = yield* treeParts({ ...rest, species, season, detail }, spent), { bark, twigs, skeleton, crown } = made, level = levels[detail], dress = seasons[season], root = new Group(), colour = new Color(dress.colour(species))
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
