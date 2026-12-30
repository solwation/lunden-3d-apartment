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
  const values = Array.from({ length: size * size }, random)
  const at = (x: number, y: number) => values[((y % size + size) % size) * size + ((x % size + size) % size)]
  return (u: number, v: number) => {
    const x = u * size, y = v * size
    const x0 = Math.floor(x), y0 = Math.floor(y)
    const fx = x - x0, fy = y - y0
    const sx = fx * fx * (3 - 2 * fx), sy = fy * fy * (3 - 2 * fy)
    const top = at(x0, y0) + (at(x0 + 1, y0) - at(x0, y0)) * sx
    const bottom = at(x0, y0 + 1) + (at(x0 + 1, y0 + 1) - at(x0, y0 + 1)) * sx
    return top + (bottom - top) * sy
  }
}

function texture(size: number, pixel: Pixel, color: boolean) {
  const data = new Uint8Array(size * size * 4)
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const [r, g, b] = pixel(x, y)
      const i = (y * size + x) * 4
      data[i] = Math.max(0, Math.min(255, Math.round(r * 255)))
      data[i + 1] = Math.max(0, Math.min(255, Math.round(g * 255)))
      data[i + 2] = Math.max(0, Math.min(255, Math.round(b * 255)))
      data[i + 3] = 255
    }
  }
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

/** A colour map and a roughness map from one generator of (shade, rough). */
function pair(size: number, seed: number, sample: (u: number, v: number, random: () => number) => [shade: number | [number, number, number], rough: number]) {
  const random = noise(seed)
  const cache = new Float32Array(size * size * 4)
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const [shade, rough] = sample(x / size, y / size, random)
      const [r, g, b] = typeof shade === 'number' ? [shade, shade, shade] : shade
      cache.set([r, g, b, rough], (y * size + x) * 4)
    }
  }
  const at = (x: number, y: number) => (y * size + x) * 4
  return {
    map: texture(size, (x, y) => [cache[at(x, y)], cache[at(x, y) + 1], cache[at(x, y) + 2]], true),
    // Three reads roughness from the green channel.
    roughnessMap: texture(size, (x, y) => [0, cache[at(x, y) + 3], 0], false),
  }
}

/** Lacquered hardwood: fine grain along U, slow figure, a satin finish. */
export function lacquerDetail(size: number) {
  return pair(size, 4351, (() => {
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
  return pair(size, 4352, (() => {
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
  return pair(size, 4354, (() => {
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
