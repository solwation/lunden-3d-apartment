import { Color, DataTexture, LinearFilter, LinearMipmapLinearFilter, RepeatWrapping, SRGBColorSpace } from 'three'
export { noise } from './noise.js'

// The hair of every coat, and the painter that lays its colours. Each kind has its own coats: dog-coat.js and cat-coat.js.
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), ease = (x, a, b) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }
export const bump = (x, r) => Math.exp(-x*x/(r*r))

export function random(seed) {
  let s = seed >>> 0
  return () => { s = s + 0x6d2b79f5 >>> 0; let t = Math.imul(s ^ s >>> 15, s | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); return ((t ^ t >>> 14) >>> 0)/4294967296 }
}

const linear = hex => new Color(hex).toArray()
/** A coat is a ground colour with layers on top, each [mask, colour, amount]. A mask gives how much of it lies at a place. */
export function painter(coat, masks) {
  const base = linear(coat.base), layers = coat.layers.map(([mask, colour, amount = 1]) => [masks[mask], linear(colour), amount])
  return p => {
    const out = [...base]
    for (const [mask, colour, amount] of layers) { const k = clamp(mask(p))*amount; for (let i = 0; i < 3; i++) out[i] += (colour[i] - out[i])*k }
    const shade = 1 + .1*p.fine + .07*p.n
    return out.map(v => v*shade)
  }
}

/** One hair over those that already lie there. */
function lay(s, height, tone, n) {
  for (let j = 0; j < s.l; j++) {
    const t = j/s.l, x = s.x + s.lean*j + s.bow*t*t, w = s.w*(1 - .85*t*t)*Math.min(1, 6*t + .3), row = (Math.floor(s.y + j) % n + n) % n*n, least = s.top*(.72 + .28*t)
    for (let i = Math.floor(x - w - 1); i <= x + w + 1; i++) {
      const d = Math.abs(i - x)/w
      if (d >= 1) continue
      const k = row + (i % n + n) % n, h = least + .16*Math.sqrt(1 - d*d) - .14*t*t
      if (h > height[k]) { height[k] = h; tone[k] = .56 + .36*(s.t*.5 + .5*t) + .1*(1 - d) }
    }
  }
}

let maps, folds
/** Lying hairs, as a tile that repeats: a shade map and a relief. Hairs run along V. */
export function hairMaps() {
  if (maps) return maps
  const n = 256, next = random(2801), height = new Float32Array(n*n), tone = new Float32Array(n*n).fill(.5)
  const strands = Array.from({ length: 2600 }, (_, i) => ({ x: next()*n, y: next()*n, l: 45 + 60*next(), w: 1.2 + 1.5*next(), lean: (next() - .5)*.34, bow: (next() - .5)*9, top: .25 + .75*i/2600, t: next() }))
  for (const s of strands) lay(s, height, tone, n)
  return maps = tiles(n, height, tone, 'Hair')
}
/** Bare skin as a tile that repeats: soft folds across the body, with fine pores and down. */
export function skinMaps() {
  if (folds) return folds
  const n = 256, next = random(907), height = new Float32Array(n*n), tone = new Float32Array(n*n).fill(.62)
  // Each fold wanders and fades at both ends.
  for (let i = 0; i < 46; i++) {
    const y0 = next()*n, x0 = next()*n, half = 24 + 62*next(), wide = 2 + 3.5*next(), deep = .12 + .3*next(), sway = 4 + 7*next(), turn = next()*7
    for (let x = Math.ceil(x0 - half); x < x0 + half; x++) {
      const t = (x - x0)/half, y = y0 + sway*Math.sin(t*2.4 + turn), k = deep*(1 - t*t)
      for (let j = Math.floor(y - 3*wide); j <= y + 3*wide; j++) height[(j % n + n) % n*n + (x % n + n) % n] -= k*bump(j - y, wide)
    }
  }
  for (let i = 0; i < n*n; i++) height[i] = clamp(.95 + .5*height[i] - .05*next())
  return folds = tiles(n, height, tone, 'Skin')
}
function tiles(n, height, tone, name) {
  const colour = new Uint8Array(n*n*4), relief = new Uint8Array(n*n*4)
  for (let j = 0; j < n; j++) {
    const up = (j + n - 1) % n*n, down = (j + 1) % n*n
    for (let i = 0; i < n; i++) {
      const k = j*n + i, to = 4*k, dx = (height[j*n + (i + n - 1) % n] - height[j*n + (i + 1) % n])*1.5, dy = (height[up + i] - height[down + i])*.8, l = Math.hypot(dx, dy, 1)
      colour[to] = colour[to + 1] = colour[to + 2] = Math.round(255*(.62 + .38*clamp(1.15*height[k]*tone[k]*1.5 - .22)))
      relief[to] = Math.round(127.5 + 127.5*dx/l); relief[to + 1] = Math.round(127.5 + 127.5*dy/l); relief[to + 2] = Math.round(127.5 + 127.5/l)
      colour[to + 3] = relief[to + 3] = 255
    }
  }
  const texture = (data, name, srgb) => {
    const t = new DataTexture(data, n, n)
    t.name = name
    t.wrapS = t.wrapT = RepeatWrapping
    t.magFilter = LinearFilter
    t.minFilter = LinearMipmapLinearFilter
    t.generateMipmaps = true
    t.anisotropy = 8
    if (srgb) t.colorSpace = SRGBColorSpace
    t.needsUpdate = true
    return t
  }
  return { map: texture(colour, name + ' shade', true), normalMap: texture(relief, name + ' relief') }
}
