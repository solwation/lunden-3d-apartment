import { Color } from 'three'
import { ease } from './hair.js'
import { lidAt, lipAt } from './face-detail.js'
import { skinLayout } from './skin-map.js'

// Make-up for people.js, painted on the skin's own map with what grows on it. The places are millimetres
// round the eyes of the base shape, so it follows every face, blink and word.

/** The colour each lipstick covers the lips with. */
export const lipstickColours = { pink: 0xc4506c, red: 0xa3152a, burgundy: 0x62183a, nude: 0xb07a6c }
export const eyeMakeups = { none: {}, mascara: { mascara: true }, liner: { liner: true }, 'mascara-liner': { mascara: true, liner: true } }
export const blushes = { none: 0, light: .5, strong: 1 }

const bump = (x, r) => Math.exp(-(x*x)/(r*r)), clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x))

/** How a lipstick lies on this skin: its colour as a share of the skin's, and how much brighter than the map can
 * tell the skin under it has to be. Nothing for bare lips. */
export function lipstickOn(name, skin) {
  if (name === 'none') return undefined
  const dye = new Color(lipstickColours[name]), ratio = ['r', 'g', 'b'].map(k => dye[k]/skin[k])
  return { ratio, lift: ratio.map(v => Math.max(1, v/1.15)) }
}

/** The same lift on the face's own vertices: which of them carry it, every corner of a triangle that touches the lips.
 * At low detail the face has an index of its own, with fewer and larger triangles. */
const corners = new Map()
export function lipVertices({ at, index, of }) {
  const key = index.length
  if (corners.has(key)) return corners.get(key)
  const red = of.map(i => (lipAt(at[i])?.red ?? 0) > 0), on = new Uint8Array(of.length)
  for (let t = 0; t < index.length; t += 3) if (red[index[t]] || red[index[t+1]] || red[index[t+2]]) on[index[t]] = on[index[t+1]] = on[index[t+2]] = 1
  corners.set(key, on)
  return on
}

const near = ([x, y]) => Math.abs(x) < 45 && y > -110 && y < -40

/** How much of the lift reaches each texel of a map of this size, between the vertices as the picture is drawn. */
const lifted = new Map()
export function liftMap(surface, size) {
  const key = `${surface.index.length} ${size}`
  if (lifted.has(key)) return lifted.get(key)
  const { uv, index, at } = surface, on = lipVertices(surface), map = new Float32Array(size*size), depth = new Float32Array(size*size)
  for (let t = 0; t < index.length; t += 3) {
    const ids = [index[t], index[t+1], index[t+2]]
    if (!ids.some(i => on[i] || near(at[i]))) continue
    const [a, b, c] = ids.map(i => [uv[2*i]*size - .5, uv[2*i+1]*size - .5]), det = (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])
    if (det < 1e-9) continue
    for (let y = Math.max(0, Math.ceil(Math.min(a[1], b[1], c[1]))); y <= Math.min(size - 1, Math.max(a[1], b[1], c[1])); y++) for (let x = Math.max(0, Math.ceil(Math.min(a[0], b[0], c[0]))); x <= Math.min(size - 1, Math.max(a[0], b[0], c[0])); x++) {
      const v = ((x-a[0])*(c[1]-a[1]) - (y-a[1])*(c[0]-a[0]))/det, w = ((b[0]-a[0])*(y-a[1]) - (b[1]-a[1])*(x-a[0]))/det
      if (v < -.001 || w < -.001 || v + w > 1.001) continue
      // The inside of the mouth lies behind the lips on the same place of the map.
      const weight = [1 - v - w, v, w], front = ids.reduce((s, i, k) => s + weight[k]*Math.hypot(at[i][0], at[i][2] - skinLayout.middle), 0)
      if (front < depth[y*size + x]) continue
      depth[y*size + x] = front
      map[y*size + x] = clamp(ids.reduce((s, i, k) => s + weight[k]*on[i], 0))
    }
  }
  lifted.set(key, map)
  return map
}

/** How much of a place is under the liner, from 0 to 1. across runs from the nose to the temple, as the lids do. */
export function linerAt(across, up, lids) {
  const { inner, outer } = lids
  if (across < inner || across > outer + 7 || Math.abs(up) > 14) return 0
  const along = clamp((across - inner)/(outer - inner)), past = across - outer
  // Over the upper lid it grows toward the temple, and ends in a short raised wing.
  const edge = lidAt(lids.upper, Math.min(across, outer - .5)) + (past > -.5 ? .62*(past + .5) : 0)
  const thick = past > 0 ? 2.1*(1 - past/6) : .9 + 1.5*along**1.6
  const upper = ease(up, edge - .9, edge - .2)*(1 - ease(up, edge + thick - .35, edge + thick + .45))*ease(along, .04, .16)*(1 - ease(past, 4, 6))
  const low = lidAt(lids.lower, across), lower = .7*bump(up - low + .5, .62)*ease(along, .35, .7)*(1 - ease(past, -1, .6))
  return Math.max(upper, lower)
}

/** What a blush leaves of each colour, high on the cheek and up toward the temple. */
export function blushAt([x, y, z], strength) {
  const side = Math.abs(x) - 47, lean = y + 31 - .55*side, glow = strength*Math.exp(-((side/22)**2 + (lean/13)**2))*ease(z, -60, -25)
  return [1 + .04*glow, 1 - .30*glow, 1 - .21*glow]
}
