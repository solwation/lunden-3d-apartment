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
