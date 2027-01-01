import { Color, Material } from 'three'

// The finish of tights from people.js. By itself, so that a page can put it back on a person from a worker without the generator.

const shaded = new WeakSet()
/** Restore the tights finish on a GLTFLoader scene. Already shaded materials are left alone. */
export function shadeTights(root) {
  root.traverse(({ geometry, material, userData }) => {
    if (!geometry || !Number.isInteger(userData.tightsDye)) return
    // GLTFExporter adds the custom attribute prefix. Older versions added it
    // even to an already prefixed name. Restore the local name before re-export.
    if (!geometry.attributes.tights) {
      const key = geometry.attributes._tights ? '_tights' : '__tights'
      if (!geometry.attributes[key]) return
      geometry.setAttribute('tights', geometry.attributes[key])
      geometry.deleteAttribute(key)
    }
    if (shaded.has(material)) return
    const dye = new Color(userData.tightsDye), compile = material.onBeforeCompile
    const key = material.customProgramCacheKey, own = Object.hasOwn(material, 'customProgramCacheKey')
    material.onBeforeCompile = function (shader, renderer) {
      compile.call(this, shader, renderer)
      shader.uniforms.tightsDye = { value: dye }
      shader.vertexShader = 'attribute float tights; varying float vTights;\n' + shader.vertexShader
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvTights = tights;')
      shader.fragmentShader = 'uniform vec3 tightsDye; varying float vTights;\n' + shader.fragmentShader
        .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
          float facing = abs(dot(normal, isOrthographic ? vec3(0., 0., 1.) : normalize(vViewPosition)));
          diffuseColor.rgb = mix(diffuseColor.rgb, tightsDye, vTights * pow(max(0., 1. - facing), 1.5));`)
    }
    material.customProgramCacheKey = function () { return 'tights|' + (own ? key.call(this) : compile.toString()) }
    material.needsUpdate = true
    shaded.add(material)
  })
}

/** Whether tights are all that changes this material's shader. */
export const onlyTights = material => shaded.has(material) && material.customProgramCacheKey() === 'tights|' + Material.prototype.onBeforeCompile.toString()
