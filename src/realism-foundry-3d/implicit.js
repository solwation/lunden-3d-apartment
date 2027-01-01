// Turns soft solids into one closed skin. A solid is a list of parts, each with a
// distance function in local units. Neighbouring parts melt together, so a leg grows
// out of a body without a seam. Small parts get small triangles (dual contouring).
import { never } from './steps.js'

const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x
const lerp = (a, b, t) => a + (b - a)*t

/** A limb or muscle: thick ra at a, rb at b and `mid` thicker half way.
 * flat = [direction, factor] squeezes the section along a direction. */
export function cone(a, b, ra, rb, { mid = 0, flat } = {}) {
  const [ax, ay, az] = a, bx = b[0] - ax, by = b[1] - ay, bz = b[2] - az, l2 = bx*bx + by*by + bz*bz || 1e-9
  const [n, q] = flat ?? [[0, 0, 0], 1], extra = 1/q - 1
  return (x, y, z) => {
    const px = x - ax, py = y - ay, pz = z - az, t = clamp((px*bx + py*by + pz*bz)/l2)
    const dx = px - bx*t, dy = py - by*t, dz = pz - bz*t, r = ra + (rb - ra)*t + mid*4*t*(1 - t)
    const l = Math.sqrt(dx*dx + dy*dy + dz*dz)
    if (!flat) return l - r
    const s = (dx*n[0] + dy*n[1] + dz*n[2])*extra, ex = dx + n[0]*s, ey = dy + n[1]*s, ez = dz + n[2]*s
    const scaled = Math.sqrt(ex*ex + ey*ey + ez*ez)
    return scaled > 1e-6 ? l*(1 - r/scaled) : -r*q
  }
}
export function ball([cx, cy, cz], [rx, ry, rz]) {
  const small = Math.min(rx, ry, rz)
  return (x, y, z) => {
    const a = (x - cx)/rx, b = (y - cy)/ry, c = (z - cz)/rz, k = Math.sqrt(a*a + b*b + c*c)
    if (k < 1e-4) return -small
    return k*(k - 1)/Math.sqrt(a*a/(rx*rx) + b*b/(ry*ry) + c*c/(rz*rz))
  }
}
/** A body along z. Rows are [z, top, bottom, half width]. power squares the section,
 * egg moves the widest place up, soft rounds the two ends. */
export function loft(rows, { power = 2, egg = 0, soft = 1 } = {}) {
  const z0 = rows[0][0], z1 = rows.at(-1)[0], count = rows.length
  // Smooth through the rows, without overshoot at the ends. What only the rows decide is worked out once.
  const spans = rows.slice(1).map((b, i) => {
    const a = rows[i], w = b[0] - a[0], before = rows[i - 1] ?? a, after = rows[i + 2] ?? b
    const span = { from: a[0], to: b[0], w }
    for (const [name, k] of [['top', 1], ['bottom', 2], ['wide', 3]]) span[name] = [a[k], i ? (b[k] - before[k])/(b[0] - before[0])*w : b[k] - a[k], b[k], i < count - 2 ? (after[k] - a[k])/(after[0] - a[0])*w : b[k] - a[k]]
    return span
  })
  return (x, y, z) => {
    let i = 0
    while (i < count - 2 && z > spans[i].to) i++
    const span = spans[i], t = clamp((z - span.from)/span.w), t2 = t*t, t3 = t2*t
    const p0 = 2*t3 - 3*t2 + 1, p1 = t3 - 2*t2 + t, p2 = 3*t2 - 2*t3, p3 = t3 - t2, T = span.top, B = span.bottom, W = span.wide
    const top = p0*T[0] + p1*T[1] + p2*T[2] + p3*T[3], bottom = p0*B[0] + p1*B[1] + p2*B[2] + p3*B[3]
    const h = (top - bottom)/2, ny = (y - (top + bottom)/2)/h, w = (p0*W[0] + p1*W[1] + p2*W[2] + p3*W[3])*(1 + egg*clamp(ny, -1.2, 1.2))
    // Powers are slow, so each is taken once: (a/r)**(power - 1) is a**power/a*r/r**power.
    const a = Math.abs(x)/w, b = Math.abs(ny), pa = power === 2 ? a*a : a**power, pb = power === 2 ? b*b : b**power, sum = pa + pb, r = power === 2 ? Math.sqrt(sum) : sum**(1/power)
    let d
    if (r < 1e-4) d = -Math.min(w, h)
    else {
      const gx = a ? pa/a*r/sum/w : 0, gy = b ? pb/b*r/sum/h : 0
      d = (r - 1)/Math.sqrt(gx*gx + gy*gy)
    }
    return smax(d, Math.max(z0 - z, z - z1), soft)
  }
}
/** A smooth curve through points, with `steps` steps between each two. */
export function smooth(points, steps) {
  const out = [points[0]], get = i => points[Math.min(points.length - 1, Math.max(0, i))]
  for (let i = 0; i < points.length - 1; i++) for (let s = 1; s <= steps; s++) {
    const t = s/steps, [a, b, c, d] = [get(i - 1), get(i), get(i + 1), get(i + 2)]
    out.push(b.map((v, k) => v + t/2*(c[k] - a[k] + t*(2*a[k] - 5*v + 4*c[k] - d[k] + t*(3*(v - c[k]) + d[k] - a[k])))))
  }
  return out
}
/** A thin leaf along points, with its half width and the direction across at each.
 * cup bends the edges toward the front of the leaf. */
export function leaf(points, thick, cup = 0) {
  const curves = ['at', 'across'].map(name => smooth(points.map(p => p[name]), 4)), rows = curves[0].map((at, i) => {
    const j = Math.min(points.length - 2, Math.floor(i/4)), t = i/4 - j, mixed = name => lerp(points[j][name] ?? 1, points[j + 1][name] ?? 1, t)
    return { at, across: curves[1][i], half: mixed('half'), thick: mixed('thick'), cup: mixed('cup') }
  })
  // u runs across the leaf and n out of its front. Both turn evenly from row to row.
  const unit = v => { const l = Math.hypot(...v); return v.map(x => x/l) }
  rows.forEach((row, i) => {
    const before = rows[Math.max(0, i - 1)].at, after = rows[Math.min(rows.length - 1, i + 1)].at, v = unit(after.map((x, k) => x - before[k]))
    const slant = row.across.reduce((sum, x, k) => sum + x*v[k], 0), u = row.u = unit(row.across.map((x, k) => x - v[k]*slant))
    row.n = [v[1]*u[2] - v[2]*u[1], v[2]*u[0] - v[0]*u[2], v[0]*u[1] - v[1]*u[0]]
  })
  const parts = rows.slice(1).map((b, i) => { const a = rows[i], d = b.at.map((v, k) => v - a.at[k]), l = Math.hypot(...d); return { a, b, l, v: d.map(x => x/l) } })
  return (x, y, z) => {
    let best = Infinity
    for (const { a, b, l, v } of parts) {
      let dx = x - a.at[0], dy = y - a.at[1], dz = z - a.at[2]
      const s = dx*v[0] + dy*v[1] + dz*v[2], t = clamp(s/l), half = lerp(a.half, b.half, t), rest = s - t*l
      dx -= s*v[0]; dy -= s*v[1]; dz -= s*v[2]
      const w = dx*lerp(a.u[0], b.u[0], t) + dy*lerp(a.u[1], b.u[1], t) + dz*lerp(a.u[2], b.u[2], t)
      const h = dx*lerp(a.n[0], b.n[0], t) + dy*lerp(a.n[1], b.n[1], t) + dz*lerp(a.n[2], b.n[2], t) - cup*lerp(a.cup, b.cup, t)*(Math.min(w*w, 1.5*half*half)/half - half*.35)
      const off = Math.max(0, Math.abs(w) - half), d = Math.sqrt(off*off + h*h + rest*rest) - lerp(a.thick, b.thick, t)*thick
      if (d < best) best = d
    }
    return best
  }
}
/** A cupped shell along a nearly straight line, such as an ear: even to its very edge, where a leaf bends in steps.
 * Points are as for a leaf. `where` gives the place on it: across from -1 to 1, along in rows, and how far out of its hollow. */
export function shell(points, thick, cup) {
  const unit = v => { const l = Math.hypot(...v); return v.map(x => x/l) }, steps = 12, count = (points.length - 1)*steps
  const first = points[0].at, axis = unit(points.at(-1).at.map((x, k) => x - first[k])), rows = []
  const curves = smooth(points.map(p => [...p.at, ...p.across, p.half, p.thick, p.cup]), steps)
  for (const c of curves) {
    const u = c.slice(3, 6), slant = u.reduce((sum, x, k) => sum + x*axis[k], 0), a = unit(u.map((x, k) => x - axis[k]*slant))
    const n = [axis[1]*a[2] - axis[2]*a[1], axis[2]*a[0] - axis[0]*a[2], axis[0]*a[1] - axis[1]*a[0]]
    rows.push([c.slice(0, 3).reduce((sum, x, k) => sum + (x - first[k])*axis[k], 0), ...c.slice(0, 3), ...a, ...n, ...c.slice(6)])
  }
  const row = new Float64Array(13), end = rows[count][0], at = [0, 0, 0]
  const shape = (x, y, z) => {
    const s = (x - first[0])*axis[0] + (y - first[1])*axis[1] + (z - first[2])*axis[2]
    let low = 0, high = count
    while (high - low > 1) { const m = low + high >> 1; if (rows[m][0] > s) high = m; else low = m }
    const a = rows[low], b = rows[high], t = clamp((s - a[0])/(b[0] - a[0])), rest = s < 0 ? s : Math.max(0, s - end)
    for (let k = 1; k < 13; k++) row[k] = a[k] + (b[k] - a[k])*t
    const dx = x - row[1], dy = y - row[2], dz = z - row[3], half = row[10], w = dx*row[4] + dy*row[5] + dz*row[6]
    const h = dx*row[7] + dy*row[8] + dz*row[9] - cup*row[12]*(Math.min(w*w, 1.5*half*half)/half - half*.35)
    const slope = (b[10] - a[10])/(b[0] - a[0]), off = Math.max(0, Math.abs(w) - half)/Math.sqrt(1 + slope*slope)
    at[0] = w/half; at[1] = (low + t)/steps; at[2] = h
    return Math.sqrt(off*off + h*h + rest*rest) - row[11]*thick
  }
  shape.where = (x, y, z) => { shape(x, y, z); return [...at] }
  return shape
}
/** Author a part in a frame that is moved to `o` and pitched about X (front up). */
export function place(o, pitch, d) {
  const c = Math.cos(pitch), s = Math.sin(pitch)
  return (x, y, z) => { const v = y - o[1], w = z - o[2]; return d(x - o[0], c*v - s*w, s*v + c*w) }
}
/** The same for a turn about Y (toward +X). */
export function turned(o, yaw, d) {
  const c = Math.cos(yaw), s = Math.sin(yaw)
  return (x, y, z) => { const u = x - o[0], w = z - o[2]; return d(c*u - s*w, y - o[1], s*u + c*w) }
}
export const placed = (o, pitch, [x, y, z]) => {
  const c = Math.cos(pitch), s = Math.sin(pitch)
  return [o[0] + x, o[1] + c*y + s*z, o[2] - s*y + c*z]
}

function smax(a, b, k) { const h = Math.max(k - Math.abs(a - b), 0)/k; return Math.max(a, b) + h*h*k/4 }
function join(f, { k, cut }, d) {
  if (cut) return smax(f, -d, k)
  const h = Math.max(k - Math.abs(f - d), 0)/k
  return Math.min(f, d) - h*h*k/4
}

/** The whole solid at a point of the +X half. */
export function solid(parts) {
  return (x, y, z, list) => {
    let f = 1e3
    x = Math.abs(x)
    for (let n = 0; n < list.length; n++) {
      const part = parts[list[n]]
      f = join(f, part, part.d(x, y, z))
    }
    return f
  }
}

/** parts: [{ d, k, cell, cut }], symmetric about x = 0. Returns positions, normals,
 * triangles and, for each vertex, the parts near it. A generator: see steps.js. */
export function* skinSteps(parts, { centre, size, levels, roughest = Infinity, relax = 3 }, spent = never) {
  const f = solid(parts), all = parts.map((_, i) => i), unit = size/2**levels, half = size/2
  const o = centre.map(c => c - half), leaves = Array.from({ length: levels + 1 }, () => new Map()), side = 2**levels + 1
  const key = (i, j, k) => (i*side + j)*side + k, corners = new Map()
  const middle = 2**(levels - 1), ds = new Float64Array(parts.length)
  const corner = (i, j, k, list) => {
    if (i > middle) i = 2*middle - i
    const id = key(i, j, k)
    let v = corners.get(id)
    if (v === undefined) corners.set(id, v = f(o[0] + i*unit, o[1] + j*unit, o[2] + k*unit, list))
    return v
  }
  // A pile instead of a call for each cube: most cubes are far from the skin and end at once.
  const pile = [{ i: 0, j: 0, k: 0, level: 0, list: all }]
  const split = ({ i, j, k, level, list }) => {
    if (i >= middle) return // the other half is a mirror image
    const n = 2**(levels - level), s = n*unit, x = Math.abs(o[0] + (i + n/2)*unit), y = o[1] + (j + n/2)*unit, z = o[2] + (k + n/2)*unit, reach = s*.87
    const count = list.length
    let near = Infinity, value = 1e3, cell = Infinity
    for (let q = 0; q < count; q++) {
      const part = parts[list[q]], d = ds[q] = part.d(x, y, z)
      if (!part.cut && d < near) near = d
      value = join(value, part, d)
    }
    if (Math.abs(value) > reach*1.7 + .02) return
    const kept = []
    for (let q = 0; q < count; q++) {
      const part = parts[list[q]], d = ds[q], room = 2.4*reach + 1.2*part.k
      if (part.cut ? d < room - near : d < near + room) kept.push(list[q])
      if (Math.abs(d) < Math.max(0, near) + reach*.9 || !part.cut && d < 0 && d < near + reach*.5) cell = Math.min(cell, part.cell)
    }
    if (s > Math.min(cell, roughest)*1.42 && level < levels || level < 3) {
      const h = n/2
      for (let c = 7; c >= 0; c--) pile.push({ i: i + (c & 1)*h, j: j + (c >> 1 & 1)*h, k: k + (c >> 2)*h, level: level + 1, list: kept })
    } else {
      const one = { i, j, k, n, list: kept, sum: [0, 0, 0], count: 0, id: -1, twin: undefined }, i2 = 2*middle - n - i
      leaves[level].set(key(i, j, k), one)
      leaves[level].set(key(i2, j, k), { i: i2, j, k, n, list: kept, sum: [0, 0, 0], count: 0, id: -1, twin: one })
    }
  }
  while (pile.length) { if (spent()) yield; split(pile.pop()) }
  // The leaf that holds a point given in half units.
  const find = (x, y, z) => {
    x >>= 1; y >>= 1; z >>= 1
    for (let level = levels; level >= 3; level--) {
      const m = levels - level, leaf = leaves[level].get(key(x >> m << m, y >> m << m, z >> m << m))
      if (leaf) return leaf
    }
  }
  const quads = [], used = [], values = new Float64Array(8), base = [0, 0, 0], point = [0, 0, 0], hit = [0, 0, 0]
  const RING = [[-1, -1], [1, -1], [1, 1], [-1, 1]]
  for (const map of leaves) for (const leaf of map.values()) {
    if (spent()) yield
    const { i, j, k, n, list } = leaf
    // Corner c is n further along X, Y and Z where its bits are set.
    let below = 0
    for (let c = 0; c < 8; c++) if ((values[c] = corner(i + (c & 1)*n, j + (c >> 1 & 1)*n, k + (c >> 2)*n, list)) < 0) below++
    if (!below || below === 8) continue
    base[0] = i; base[1] = j; base[2] = k
    for (let axis = 0; axis < 3; axis++) {
      const b = (axis + 1) % 3, c = (axis + 2) % 3
      for (let e = 0; e < 4; e++) {
        const from = (e & 1) << b | (e >> 1) << c, u = values[from], v = values[from | 1 << axis]
        if (u < 0 === v < 0) continue
        // Around the edge. Only the smallest leaves own it, and the first of those.
        const around = []
        let first
        for (const [sb, sc] of RING) {
          point[axis] = 2*base[axis] + n
          point[b] = 2*(base[b] + (e & 1)*n) + sb
          point[c] = 2*(base[c] + (e >> 1)*n) + sc
          const other = find(point[0], point[1], point[2])
          if (!other || other.n < n) break
          if (!first && other.n === n) first = other
          around.push(other)
        }
        if (around.length < 4 || first !== leaf) continue
        hit[axis] = base[axis]*unit + u/(u - v)*n*unit
        hit[b] = (base[b] + (e & 1)*n)*unit
        hit[c] = (base[c] + (e >> 1)*n)*unit
        for (let q = 0; q < 4; q++) {
          const l = around[q]
          if (around.indexOf(l) < q) continue
          if (l.id < 0) l.id = used.push(l) - 1
          l.count++
          for (let a = 0; a < 3; a++) l.sum[a] += hit[a]
        }
        quads.push(u < 0 ? around : around.reverse())
      }
    }
  }
  const position = new Float64Array(used.length*3), normal = new Float32Array(used.length*3), lists = used.map(l => l.list)
  const g = [0, 0, 0], p = [0, 0, 0], start = [0, 0, 0]
  const slope = (x, y, z, h, list) => {
    g[0] = f(x + h, y, z, list) - f(x - h, y, z, list)
    g[1] = f(x, y + h, z, list) - f(x, y - h, z, list)
    g[2] = f(x, y, z + h, list) - f(x, y, z - h, list)
    return Math.hypot(g[0], g[1], g[2]) || 1
  }
  const settle = (p, start, s, list) => {
    for (let step = 0; step < 4; step++) {
      const v = f(p[0], p[1], p[2], list)
      if (Math.abs(v) < s*.002) break
      const l = slope(p[0], p[1], p[2], s*.12, list), move = clamp(v*.24*s/l, -.4*s, .4*s)
      for (let a = 0; a < 3; a++) p[a] = clamp(p[a] - g[a]/l*move, start[a] - s, start[a] + s)
    }
  }
  const mirror = data => used.forEach(({ twin }, id) => { if (twin) for (let a = 0; a < 3; a++) data[3*id + a] = (a ? 1 : -1)*data[3*twin.id + a] })
  for (const [id, leaf] of used.entries()) {
    if (leaf.twin) continue
    if (spent()) yield
    const p = leaf.sum.map((v, a) => o[a] + v/leaf.count), start = [...p]
    settle(p, start, leaf.n*unit, leaf.list)
    p.forEach((v, a) => { position[3*id + a] = v })
  }
  mirror(position)
  // Spread the corners evenly along the surface, so that thin rims are not jagged.
  const sum = new Float64Array(used.length*3), degree = new Uint16Array(used.length)
  for (let round = 0; round < relax; round++) {
    sum.fill(0); degree.fill(0)
    for (const q of quads) for (let k = 0; k < 4; k++) {
      const one = q[k].id, next = q[(k + 1) % 4].id
      for (let a = 0; a < 3; a++) { sum[3*one + a] += position[3*next + a]; sum[3*next + a] += position[3*one + a] }
      degree[one]++; degree[next]++
    }
    for (const [id, leaf] of used.entries()) {
      if (leaf.twin) continue
      if (spent()) yield
      const s = leaf.n*unit
      let off = 0
      for (let a = 0; a < 3; a++) start[a] = position[3*id + a]
      const l = slope(start[0], start[1], start[2], s*.12, leaf.list)
      for (let a = 0; a < 3; a++) off += (sum[3*id + a]/degree[id] - start[a])*(g[a]/l)
      for (let a = 0; a < 3; a++) p[a] = start[a] + .5*(sum[3*id + a]/degree[id] - start[a] - off*(g[a]/l))
      settle(p, start, s, leaf.list)
      for (let a = 0; a < 3; a++) position[3*id + a] = p[a]
    }
    mirror(position)
  }
  for (const [id, leaf] of used.entries()) {
    if (leaf.twin) continue
    if (spent()) yield
    const l = slope(position[3*id], position[3*id + 1], position[3*id + 2], leaf.n*unit*.22, leaf.list)
    g.forEach((v, a) => { normal[3*id + a] = v/l })
  }
  mirror(normal)
  const index = []
  for (const q of quads) {
    const [a, b, c, d] = q.map(l => l.id), far = (m, n) => (position[3*m] - position[3*n])**2 + (position[3*m + 1] - position[3*n + 1])**2 + (position[3*m + 2] - position[3*n + 2])**2
    const triangles = far(a, c) <= far(b, d) ? [[a, b, c], [a, c, d]] : [[b, c, d], [b, d, a]]
    for (const t of triangles) if (t[0] !== t[1] && t[1] !== t[2] && t[2] !== t[0]) index.push(...t)
  }
  return { position, normal, index, lists }
}
