import { BufferAttribute, Vector2 } from 'three'

// Rain and snow on a person from people.js, adult or child, at either detail. Where it has fallen is laid on the
// geometry once. How wet and how snowed on they are is two numbers for the material, so drying costs nothing.

const { floor, max, min } = Math
/** Wet cloth and hair are so much darker and no rougher than this. `shoulders` (m, for a person of 1.75) is how far down from the top of the clothes they are wet through, and where it ends. */
const look = { darker: .55, roughness: .62, shoulders: [.1, .32], flake: .006 }
// What sheds the water, is sheltered or is no cloth.
const dry = new Set(['Skin', 'Eyes', 'Lashes', 'Mouth', 'Glasses', 'Lenses', 'Nails', 'Jewellery', 'Pearls', 'Watch', 'Ground', 'Seat', 'Skin picture'])
// All over, not from the shoulders up alone.
const overhead = new Set(['Hair', 'Hat'])

const ease = (a, b, x) => { const t = min(1, max(0, (x - a)/(b - a))); return t*t*(3 - 2*t) }
const random = (x, y, z) => { let n = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(z, 1274126177); n = Math.imul(n ^ n >>> 13, 1103515245); return ((n ^ n >>> 16) >>> 0)/2**32 }
/** Smooth noise from -1 to 1. */
function patches(x, y, z) {
  const [i, j, k] = [x, y, z].map(floor), [u, v, w] = [x - i, y - j, z - k].map(t => t*t*(3 - 2*t))
  let sum = 0
  for (let c = 0; c < 8; c++) sum += random(i + (c & 1), j + (c >> 1 & 1), k + (c >> 2))*(c & 1 ? u : 1 - u)*(c & 2 ? v : 1 - v)*(c & 4 ? w : 1 - w)
  return 2*sum - 1
}

const noise = `
float fallenRandom(vec3 p) { p = fract(p*vec3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y)*p.z); }
float fallenNoise(vec3 p) {
  vec3 i = floor(p), f = p - i; f = f*f*(3. - 2.*f);
  return mix(mix(mix(fallenRandom(i), fallenRandom(i + vec3(1, 0, 0)), f.x), mix(fallenRandom(i + vec3(0, 1, 0)), fallenRandom(i + vec3(1, 1, 0)), f.x), f.y),
    mix(mix(fallenRandom(i + vec3(0, 0, 1)), fallenRandom(i + vec3(1, 0, 1)), f.x), mix(fallenRandom(i + vec3(0, 1, 1)), fallenRandom(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
`

function wettable(material, weather) {
  const { onBeforeCompile: compile, customProgramCacheKey: key } = material, own = Object.hasOwn(material, 'customProgramCacheKey')
  material.onBeforeCompile = function (shader, renderer) {
    compile.call(this, shader, renderer)
    const swap = (stage, from, to) => {
      if (!shader[stage].includes(from)) throw Error('Three.js no longer has ' + from)
      shader[stage] = shader[stage].replace(from, to)
    }
    shader.uniforms.fallenNow = { value: weather }
    swap('vertexShader', '#include <begin_vertex>', '#include <begin_vertex>\nvFallen = _fallen; vFallenAt = position;')
    shader.vertexShader = 'attribute float _fallen; varying float vFallen; varying vec3 vFallenAt;\n' + shader.vertexShader
    swap('fragmentShader', '#include <metalnessmap_fragment>', `#include <metalnessmap_fragment>
      float soaked = vFallen*fallenNow.x, snowed = vFallen*fallenNow.y;
      diffuseColor.rgb *= 1. - ${look.darker.toFixed(3)}*soaked;
      roughnessFactor = mix(roughnessFactor, min(roughnessFactor, ${look.roughness.toFixed(3)}), soaked);
      if (snowed > 0.) {
        // Flakes that shrink as they melt, and an even white where a pixel spans several.
        float span = smoothstep(.4, 1.2, length(fwidth(vFallenAt))/${look.flake.toFixed(4)});
        float flake = mix(smoothstep(0., .16, fallenNoise(vFallenAt/${look.flake.toFixed(4)} + 40.) - mix(.95, .66, snowed)), .08*snowed, span)*min(1., 2.*snowed);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.86, .89, .93), flake);
        roughnessFactor = mix(roughnessFactor, .9, flake);
      }`)
    shader.fragmentShader = 'uniform vec2 fallenNow; varying float vFallen; varying vec3 vFallenAt;\n' + noise + shader.fragmentShader
  }
  material.customProgramCacheKey = function () { return 'rain|' + (own ? key.call(this) : compile.toString()) }
  material.needsUpdate = true
}

/**
 * Lets rain and snow lie on `root`, a person as people.js makes them, and returns `{ set(wet, snow) }`, both from 0 to 1.
 * The hair, a hat and what faces up of the clothes over the shoulders take it; skin and glasses do not. Call it on the
 * page: a figure parcel carries no shader. `set` may be called every frame.
 */
export function rainOn(root) {
  const weather = new Vector2(), meshes = []
  root.traverse(mesh => { if (mesh.isMesh && !dry.has(mesh.name)) meshes.push(mesh) })
  const runs = meshes.flatMap(mesh => Object.entries(mesh.userData.parts ?? { [mesh.name]: [0, mesh.geometry.attributes.position.count] }).filter(([name]) => !dry.has(name)).map(([name, [from, count]]) => ({ mesh, name, from, count })))
  if (!runs.length) throw RangeError('Rain needs a person from people.js')
  // The shoulders are what the clothes reach highest, but for a scarf and what is round the neck.
  let top = -Infinity, tall = 0
  for (const { mesh: { geometry: { attributes: { position } } }, name, from, count } of runs) for (let i = from; i < from + count; i++) {
    const y = position.getY(i)
    tall = max(tall, y)
    if (['Shirt', 'Jacket', 'Sleeves'].includes(name)) top = max(top, y)
  }
  const size = tall/1.75, [through, ends] = look.shoulders.map(m => m*size), laid = new Map(meshes.map(mesh => [mesh, new Float32Array(mesh.geometry.attributes.position.count)]))
  for (const { mesh, name, from, count } of runs) {
    const { position, normal } = mesh.geometry.attributes, fallen = laid.get(mesh)
    for (let i = from; i < from + count; i++) {
      const [x, y, z] = [position.getX(i), position.getY(i), position.getZ(i)], uneven = patches(x/.045, y/.045, z/.045), up = ease(-.15, .6, normal.getY(i) + .25*uneven)
      fallen[i] = overhead.has(name) ? .6 + .4*up : up*(1 - ease(through, ends, top - y + .05*uneven))
    }
  }
  for (const [mesh, fallen] of laid) mesh.geometry.setAttribute('_fallen', new BufferAttribute(fallen, 1))
  for (const material of new Set(meshes.flatMap(mesh => mesh.material))) wettable(material, weather)
  return {
    set(wet, snow = 0) {
      for (const [name, x] of Object.entries({ wet, snow })) if (!(x >= 0 && x <= 1)) throw RangeError(`Expected ${name} from 0 to 1`)
      weather.set(wet, snow)
    }
  }
}
