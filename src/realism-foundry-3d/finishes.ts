import * as THREE from 'three'

type Pixel = (x: number, y: number) => [r: number, g: number, b: number]

export function noise(seed: number) {
  let s = seed >>> 0
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0
    return s / 4294967296
  }
}

/** Smooth periodic value noise on a `size`-cell lattice, 0..1. */
export function lattice(size: number, random: () => number) {
  const values = Float64Array.from({ length: size * size }, random)
  return (u: number, v: number) => {
    const x = u * size, y = v * size
    const x0 = Math.floor(x), y0 = Math.floor(y)
    const left = (x0 % size + size) % size, right = left + 1 === size ? 0 : left + 1
    const low = (y0 % size + size) % size * size, high = low + size === size * size ? 0 : low + size
    const fx = x - x0, fy = y - y0
    const sx = fx * fx * (3 - 2 * fx), sy = fy * fy * (3 - 2 * fy)
    const top = values[low + left] + (values[low + right] - values[low + left]) * sx
    const bottom = values[high + left] + (values[high + right] - values[high + left]) * sx
    return top + (bottom - top) * sy
  }
}

const byte = (v: number) => Math.max(0, Math.min(255, Math.round(v * 255)))

function mapOf(data: Uint8Array<ArrayBuffer>, size: number, color: boolean) {
  const map = new THREE.DataTexture(data, size, size, THREE.RGBAFormat)
  map.wrapS = map.wrapT = THREE.RepeatWrapping
  map.generateMipmaps = true
  map.minFilter = THREE.LinearMipmapLinearFilter
  map.magFilter = THREE.LinearFilter
  map.anisotropy = 4
  if (color) map.colorSpace = THREE.SRGBColorSpace
  map.needsUpdate = true
  return map
}

function texture(size: number, pixel: Pixel, color: boolean) {
  const data = new Uint8Array(size * size * 4)
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const [r, g, b] = pixel(x, y)
      const i = (y * size + x) * 4
      data[i] = byte(r)
      data[i + 1] = byte(g)
      data[i + 2] = byte(b)
      data[i + 3] = 255
    }
  }
  return mapOf(data, size, color)
}

// The small maps that are drawn already. A room has the same wood and brass on many things.
const drawn = new Map<string, [Uint8Array<ArrayBuffer>, Uint8Array<ArrayBuffer>]>()

/** A colour map and a roughness map from one generator of (shade, rough). `name` stands for all that decides them but the size. */
function pair(name: string, size: number, seed: number, sample: (u: number, v: number, random: () => number) => [shade: number, rough: number], metalness = 0) {
  const key = name + ' ' + size, had = drawn.get(key)
  const [shades, roughs] = had ?? [new Uint8Array(size * size * 4), new Uint8Array(size * size * 4)]
  if (!had) {
    const random = noise(seed), metal = byte(metalness)
    for (let y = 0, i = 0; y < size; y++) {
      for (let x = 0; x < size; x++, i += 4) {
        const [shade, rough] = sample(x / size, y / size, random)
        shades[i] = shades[i + 1] = shades[i + 2] = byte(Math.fround(shade))
        // Three reads roughness from the green channel.
        roughs[i + 1] = byte(Math.fround(rough))
        roughs[i + 2] = metal
        shades[i + 3] = roughs[i + 3] = 255
      }
    }
    if (size <= 256) drawn.set(key, [shades, roughs])
  }
  // A copy each, since a model may work on its own.
  return { map: mapOf(shades.slice(), size, true), roughnessMap: mapOf(roughs.slice(), size, false) }
}

/** A 25 mm tile of steam blisters. Oil catches the light in small patches. */
export function crispDetail() {
  const size = 128, random = noise(117), oil = lattice(16, random)
  const heights = new Float32Array(size * size)
  const at = (x: number, y: number) => ((y + size) % size) * size + (x + size) % size
  // Sample the height in texels. Overlapping domes meet at their higher surface.
  for (let k = 0; k < 860; k++) {
    const x = size * random(), y = size * random(), r = 1.1 + 6 * random() ** 5
    for (let i = Math.floor(x - r); i <= x + r; i++) for (let j = Math.floor(y - r); j <= y + r; j++) {
      const t = Math.max(0, 1 - ((x - i) ** 2 + (y - j) ** 2) / (r * r))
      const p = at(i, j)
      heights[p] = Math.max(heights[p], .34 * r * t * t)
    }
  }
  const normalMap = texture(size, (x, y) => {
    const u = heights[at(x - 1, y)] - heights[at(x + 1, y)]
    const v = heights[at(x, y - 1)] - heights[at(x, y + 1)]
    const d = 2 * Math.hypot(u, v, 2)
    return [.5 + u / d, .5 + v / d, .5 + 2 / d]
  }, false)
  const roughnessMap = texture(size, (x, y) => {
    const wet = Math.max(0, oil(x / size, y / size) - .55)
    return [0, Math.max(.21, .73 - 1.35 * wet - .13 * heights[at(x, y)]), 0]
  }, false)
  return { normalMap, roughnessMap, metalnessMap: roughnessMap, roughness: 1 }
}

/** The relief of a height field as a normal map. */
function relief(size: number, height: (x: number, y: number) => number, steep: number) {
  const heights = Float32Array.from({ length: size * size }, (_, i) => height(i % size, Math.floor(i / size)))
  const at = (x: number, y: number) => heights[((y + size) % size) * size + (x + size) % size]
  return texture(size, (x, y) => {
    const u = steep * (at(x - 1, y) - at(x + 1, y)), v = steep * (at(x, y - 1) - at(x, y + 1)), d = 2 * Math.hypot(u, v, 1)
    return [.5 + u / d, .5 + v / d, .5 + 1 / d]
  }, false)
}

/** A 12 mm tile of a boiled crayfish's shell: low bumps of all sizes among fine pits, under a wet film of uneven thickness. */
export function shellDetail() {
  const size = 128, random = noise(215), swell = lattice(7, random), heights = new Float32Array(size * size)
  for (let k = 0; k < 620; k++) {
    const x = size * random(), y = size * random(), r = 1.3 + 4.2 * random() ** 4, up = random() < .62 ? .3 : -.24
    for (let i = Math.floor(x - r); i <= x + r; i++) for (let j = Math.floor(y - r); j <= y + r; j++) {
      const t = Math.max(0, 1 - ((x - i) ** 2 + (y - j) ** 2) / (r * r)), p = ((j + size) % size) * size + (i + size) % size
      if (t) heights[p] = Math.abs(up) * r * t * t > Math.abs(heights[p]) ? up * r * t * t : heights[p]
    }
  }
  const film = lattice(9, random)
  const normalMap = relief(size, (x, y) => heights[y * size + x] + 1.6 * swell(x / size, y / size), .55)
  const clearcoatRoughnessMap = texture(size, (x, y) => [0, .1 + .5 * Math.max(0, film(x / size, y / size) - .45) + .25 * Math.max(0, heights[y * size + x]), 0], false)
  return { normalMap, clearcoatRoughnessMap, clearcoatRoughness: 1 }
}

/** A 30 mm tile of a lye crust: blisters, a fine grain and short hairline cracks. */
export function crustDetail() {
  const size = 128, random = noise(2151), grain = lattice(48, random), swell = lattice(9, random), cracks = lattice(13, random), bend = lattice(5, random)
  return { normalMap: relief(size, (x, y) => {
    const u = x / size, v = y / size, line = Math.abs(cracks(u + .05 * bend(u, v), v) - .5)
    return 2.2 * swell(u, v) ** 2 + .5 * grain(u, v) - .9 * Math.max(0, 1 - line / .035) * Math.max(0, bend(v, u) - .45)
  }, .34) }
}
/** What is baked, from shine to matt: U 0 is the glossy crust, U 1 torn crumb. */
export function bakedSheen() {
  const roughnessMap = texture(16, x => [0, .27 + .68 * x / 15, 0], false)
  roughnessMap.wrapS = roughnessMap.wrapT = THREE.ClampToEdgeWrapping
  return { roughnessMap, metalnessMap: roughnessMap, roughness: 1 }
}

/** Oiled beech, the grain along U: 110 mm of it, 55 mm across, with its short dark flecks. */
export function beechDetail(size = 256) {
  const random = noise(2152), figure = lattice(4, random), fine = lattice(64, random), flecks = Array.from({ length: 1500 }, () => [random(), random(), .005 + .011 * random(), .0011 + .0008 * random()])
  const marks = new Float32Array(size * size)
  for (const [u, v, long, wide] of flecks) for (let i = Math.floor((u - long) * size); i <= (u + long) * size; i++) for (let j = Math.floor((v - 2 * wide) * size); j <= (v + 2 * wide) * size; j++) {
    const k = 1 - Math.hypot((i / size - u) / long, (j / size - v) / (2 * wide)), p = ((j + size) % size) * size + (i + size) % size
    if (k > 0) marks[p] = Math.max(marks[p], Math.min(1, 1.2 * k))
  }
  const ring = (u: number, v: number) => { const w = 9 * v + 1.9 * figure(u, v), t = w - Math.floor(w); return t ** 3 * (1 - t ** 14) }
  const sample = (x: number, y: number) => { const u = x / size, v = y / size; return [ring(u, v), marks[y * size + x], fine(.12 * u, v)] }
  // glTF reads roughness and metalness from one image.
  const roughnessMap = texture(size, (x, y) => { const [r, m, f] = sample(x, y); return [0, .42 + .1 * r + .18 * m + .1 * f, 0] }, false)
  return {
    map: texture(size, (x, y) => { const [r, m, f] = sample(x, y), k = 1 - .2 * r - .12 * m - .1 * f; return [k, k * (1 - .05 * r - .05 * m), k * (1 - .12 * r - .1 * m)] }, true),
    roughnessMap, metalnessMap: roughnessMap
  }
}

/** Stainless sheet. Whole repeats of a periodic field stretch the grain along U. */
export function steelDetail(size: number, polish: 'brushed' | 'polished' = 'brushed') {
  if (polish !== 'brushed' && polish !== 'polished') throw RangeError('Check steel polish')
  const random = noise(1127), grain = lattice(4, random), smudge = lattice(6, random)
  const brushed = polish === 'brushed'
  const { map, roughnessMap } = pair('steel ' + polish, size, 1128, (u, v, jitter) => {
    const lines = grain(u, v * 23) - .5 + .45 * (grain(2 * u, v * 13) - .5)
    const touch = Math.max(0, smudge(u, v) - .56) ** 2
    const grit = jitter() - .5
    return [.985 + .016 * lines - .13 * touch + .008 * grit,
      (brushed ? .225 : .145) + (brushed ? .11 : .024) * lines + .32 * touch + .018 * grit]
  }, 1) // glTF packs metalness in blue alongside roughness in green.
  return { color: 0xcacac9, map, roughnessMap, metalnessMap: roughnessMap }
}

/** Lacquered hardwood: fine grain along U, slow figure, a satin finish. */
export function lacquerDetail(size: number) {
  return pair('lacquer', size, 4351, (() => {
    let figure: ((u: number, v: number) => number) | undefined
    let pores: ((u: number, v: number) => number) | undefined
    return (u: number, v: number, random: () => number) => {
      figure ??= lattice(6, random)
      pores ??= lattice(96, random)
      const warp = v * 14 + 2.5 * figure(u, v) + .6 * pores(u * .05, v * .5)
      const grain = .5 + .5 * Math.sin(warp * Math.PI * 2 + 1.7 * Math.sin(u * Math.PI * 4))
      const shade = .88 + .06 * grain + .06 * pores(u * .25, v)
      return [shade, .26 + .14 * grain + .1 * pores(u, v)]
    }
  })())
}

/** Brushed, slightly worn brass: streaks along U, darker tarnish blooms. */
export function brassDetail(size: number) {
  return pair('brass', size, 4352, (() => {
    let streaks: ((u: number, v: number) => number) | undefined
    let tarnish: ((u: number, v: number) => number) | undefined
    return (u: number, v: number, random: () => number) => {
      streaks ??= lattice(128, random)
      tarnish ??= lattice(5, random)
      const brush = streaks(u * .02, v)
      const wear = Math.max(0, tarnish(u, v) - .55) * 2.2
      return [.93 + .07 * brush - .14 * wear, .2 + .16 * brush + .3 * wear]
    }
  })())
}

/** Cotton velvet: a fine crush pattern that catches the sheen. */
export function velvetDetail(size: number) {
  return pair('velvet', size, 4354, (() => {
    let crush: ((u: number, v: number) => number) | undefined
    let pile: ((u: number, v: number) => number) | undefined
    return (u: number, v: number, random: () => number) => {
      crush ??= lattice(9, random)
      pile ??= lattice(128, random)
      const c = crush(u, v)
      return [.86 + .1 * c + .04 * pile(u, v), .7 + .2 * (1 - c)]
    }
  })())
}

type Weave = 'knit' | 'twill' | 'plain' | 'pile' | 'silk'

/** One tile covers 12 mm in the cut. Fibre relief and finish use linear data.
 * Keep print and emission UVs intact. Bake before posing so yarn follows the rig.
 */
export function textile(mesh: THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>, weave: Weave, scale = 1) {
  const { material, geometry } = mesh
  const m = material instanceof THREE.MeshPhysicalMaterial ? material : new THREE.MeshPhysicalMaterial()
  if (m !== material) {
    // Keep Physical's own shader defines when copying the standard channels.
    const defines = m.defines
    THREE.MeshStandardMaterial.prototype.copy.call(m, material)
    m.defines = defines
    m.sheen = weave === 'silk' ? .6 : weave === 'pile' ? .52 : .25
    m.sheenColor.set(0xffe6d7)
    if (weave === 'pile' && m.map) m.sheenColor.lerp(m.color, .8)
    m.sheenRoughness = weave === 'silk' ? .32 : weave === 'pile' ? .45 : .65
    mesh.material = m
  }
  const channel = m.map || m.emissiveMap ? 1 : 0
  const { position } = geometry.attributes
  const uv = new THREE.BufferAttribute(new Float32Array(position.count * 2), 2)
  // Bias the cut towards the forward and upper faces. Mixing depth into both
  // axes avoids collapsing the weave on the flanks without splitting vertices.
  for (let i = 0; i < position.count; i++) {
    const x = position.getX(i), y = position.getY(i), z = position.getZ(i)
    uv.setXY(i, (x + .42*z)*scale/.012, (y - .88*z)*scale/.012)
  }
  geometry.setAttribute(channel ? 'uv1' : 'uv', uv)

  textileTangents(geometry, channel)
  if (m.normalMap) return

  const size = 48, random = noise(707), height = new Float32Array(size*size)
  const at = (x: number, y: number) => height[(y+size)%size*size + (x+size)%size]
  const wave = (cycles: number) => Math.cos(2*Math.PI*cycles)
  for (let i = 0; i < height.length; i++) {
    const u = (i%size)/size, v = Math.floor(i/size)/size
    const fuzz = random() - .5
    // Diagonal ribs, looped courses, alternating warp and weft, or loose nap.
    height[i] = weave === 'pile' ? fuzz :
      weave === 'twill' ? .55*wave(9*u - 6*v) + .18*wave(16*v) + .22*fuzz :
      weave === 'knit' ? .45*wave(8*u) + .32*wave(10*v + .28*wave(8*u)) + .25*fuzz :
      .38*(wave(12*u) + wave(12*v)) + .22*wave(6*u)*wave(6*v) + .18*fuzz
  }
  const relief = weave === 'silk' ? .11 : .26
  const n = new THREE.Vector3()
  m.normalMap = texture(size, (x, y) => {
    n.set(relief*(at(x-1,y) - at(x+1,y)), relief*(at(x,y-1) - at(x,y+1)), 1).normalize()
    return [.5 + .5*n.x, .5 + .5*n.y, .5 + .5*n.z]
  }, false)
  m.normalMap.channel = channel

  if (!m.roughnessMap) {
    const rough = weave === 'silk' ? .48 : m.roughness
    m.metalnessMap = m.roughnessMap = texture(size, (x, y) => [0, rough - .14*at(x,y), 1], false)
    m.roughnessMap.channel = channel
    m.roughness = 1
  }
}

// Carry tangent space in the GLB for renderers with different conventions.
// Compute it on the cloth coordinates, also when a print occupies TEXCOORD_0.
export function textileTangents(geometry: THREE.BufferGeometry, channel: number) {
  const { uv, uv1 } = geometry.attributes
  if (channel) geometry.setAttribute('uv', uv1)
  geometry.computeTangents()
  if (channel) geometry.setAttribute('uv', uv)
  const { tangent, normal } = geometry.attributes
  const t = new THREE.Vector3()
  for (let i = 0; i < tangent.count; i++) {
    // At collapsed poles and unused vertices there may be no UV derivative.
    if (t.fromBufferAttribute(tangent, i).lengthSq() > .99) continue
    const n = new THREE.Vector3().fromBufferAttribute(normal, i).normalize()
    t.set(0, 1, 0)
    if (Math.abs(n.y) > .9) t.set(1, 0, 0)
    if (n.lengthSq()) t.cross(n).normalize()
    tangent.setXYZW(i, t.x, t.y, t.z, 1)
  }
}

/** Pebbled hide and alternating warp/weft. One repeat spans 32 mm. */
export function hideDetail(size: number) {
  const grain = lattice(22, noise(174))
  return pair('hide', size, 335, (u, v, random) => {
    const crease = Math.abs(grain(u, v) - .5)
    const raised = Math.min(1, crease * 12)
    return [.8 + .15 * raised + .05 * random(), .58 - .21 * raised + .08 * random()]
  })
}

export function linenDetail(size: number) {
  return pair('linen', size, 736, (u, v, random) => {
    const warp = Math.cos(64 * Math.PI * u), weft = Math.cos(64 * Math.PI * v)
    const thread = (warp + weft) * .5
    return [.9 + .08 * thread + .02 * random(), .83 - .07 * thread]
  })
}
