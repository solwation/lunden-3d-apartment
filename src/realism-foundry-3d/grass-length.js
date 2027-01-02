// How long the grass is, as one byte per cell over an area: 255 is full length and 0 is bare ground. Plain numbers, so
// that it can be saved, sent and read anywhere. Metres.

const { ceil, floor, hypot, max, min, round } = Math
const uneven = (i, j) => { const h = Math.imul(i*374761393 + j*668265263 ^ 0x5bd1e995, 1274126177); return ((h ^ h >>> 15) >>> 0)/4294967296 }

/**
 * A length map from (x0, z0) to (x1, z1). `cut` shortens, `mow` shortens along a line and `grow` lets it grow back.
 * `version` counts the changes.
 */
export function grassLength({ x0, z0, x1, z1, cell = .25, bytes } = {}) {
  if (![x0, z0, x1, z1, cell].every(Number.isFinite) || !(x1 > x0) || !(z1 > z0) || !(cell >= .02)) throw RangeError('Invalid area for the length of grass')
  const width = ceil((x1 - x0)/cell - 1e-9), height = ceil((z1 - z0)/cell - 1e-9)
  if (width*height > 16e6) throw RangeError('Too many cells: ' + width*height)
  const map = { x0, z0, cell, width, height, bytes: new Uint8Array(width*height).fill(255), version: 0 }
  let owed = 0
  map.load = data => {
    if (data.length !== width*height) throw RangeError(`Expected ${width*height} bytes, got ${data.length}`)
    map.bytes.set(data)
    map.version++
  }
  if (bytes) map.load(bytes)
  /** 0–1 at a point, smooth between the cells. */
  map.at = (x, z) => {
    const u = min(width - 1, max(0, (x - x0)/cell - .5)), v = min(height - 1, max(0, (z - z0)/cell - .5)), i = floor(u), j = floor(v), s = u - i, t = v - j
    const at = (p, q) => map.bytes[min(height - 1, q)*width + min(width - 1, p)]
    return ((at(i, j)*(1 - s) + at(i + 1, j)*s)*(1 - t) + (at(i, j + 1)*(1 - s) + at(i + 1, j + 1)*s)*t)/255
  }
  /** Nothing within `radius` of the line stays longer than `to`, 0–1. Returns how much was taken, in full square metres. */
  map.mow = (from, until, radius, to = .1, { ragged = 0, bite = false } = {}) => {
    const [ax, az] = from, [bx, bz] = until, dx = bx - ax, dz = bz - az, l2 = dx*dx + dz*dz
    if (![ax, az, bx, bz, radius, to].every(Number.isFinite) || radius <= 0) throw RangeError('Invalid cut')
    const reach = radius + cell
    let taken = 0
    for (let j = max(0, floor((min(az, bz) - reach - z0)/cell)); j < min(height, ceil((max(az, bz) + reach - z0)/cell)); j++)
      for (let i = max(0, floor((min(ax, bx) - reach - x0)/cell)); i < min(width, ceil((max(ax, bx) + reach - x0)/cell)); i++) {
        const x = x0 + (i + .5)*cell, z = z0 + (j + .5)*cell, t = l2 ? min(1, max(0, ((x - ax)*dx + (z - az)*dz)/l2)) : 0
        const out = (hypot(x - ax - t*dx, z - az - t*dz) - radius*(1 - .3*ragged*uneven(i, j)))/cell + .5
        if (out >= 1) continue
        const k = j*width + i, goal = min(1, max(0, to*(1 + ragged*(uneven(j, i) - .5)))), from = bite ? map.bytes[k]/255 : 1, v = round(255*(goal + (from - goal)*max(0, out)))
        if (v < map.bytes[k]) { taken += map.bytes[k] - v; map.bytes[k] = v }
      }
    if (taken) map.version++
    return taken/255*cell*cell
  }
  /** A bite or a spade round one point. Bites are ragged, and one that is smaller than a cell takes its share of it. */
  map.cut = (x, z, radius, to = .1, { ragged = .6 } = {}) => map.mow([x, z], [x, z], radius, to, { ragged, bite: true })
  /** Grows back by `amount`, where 1 is from bare ground to full length. Small amounts add up. */
  map.grow = amount => {
    if (!(amount >= 0)) throw RangeError('Invalid growth: ' + amount)
    owed += amount*255
    const step = min(255, floor(owed))
    if (!step) return
    owed -= step
    let changed = false
    for (let i = 0; i < map.bytes.length; i++) if (map.bytes[i] < 255) { map.bytes[i] = min(255, map.bytes[i] + step); changed = true }
    if (changed) map.version++
  }
  return map
}

/** Is a point inside an outline of [x, z] corners, and how far from its edge? Positive inside. */
export function insideOutline(outline, x, z) {
  let inside = false, near = Infinity
  for (let i = 0, j = outline.length - 1; i < outline.length; j = i++) {
    const [ax, az] = outline[j], [bx, bz] = outline[i], dx = bx - ax, dz = bz - az, t = min(1, max(0, ((x - ax)*dx + (z - az)*dz)/(dx*dx + dz*dz || 1)))
    near = min(near, hypot(x - ax - t*dx, z - az - t*dz))
    if (az > z !== bz > z && x < (bx - ax)*(z - az)/(bz - az) + ax) inside = !inside
  }
  return inside ? near : -near
}
