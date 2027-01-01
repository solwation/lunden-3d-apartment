import { BufferGeometry, Float32BufferAttribute, LatheGeometry, Vector2 } from 'three'

// Shapes for turned, pressed, cut and wound metal, with the exact normal of each curve instead of an average of its flats.

const TAU = 2 * Math.PI
const unit = (x, y) => { const l = Math.hypot(x, y) || 1; return [x / l, y / l] }

/**
 * Follow [x, y, fillet = 0, from = 0] corners. A fillet rounds its corner and a corner without one stays sharp.
 * `sides` leaves out the corners that ask for more and `miss` is how far
 * a flat may fall inside its curve. A curve that stays within `tiny` of its corner is left out.
 * Returns [x, y, normal x, normal y], the normal to the right of the path. A sharp corner is given twice.
 */
export function rounded(corners, { sides = Infinity, miss = 1e-4, tiny = miss, closed = false } = {}) {
  const points = corners.filter(c => (c[3] ?? 0) <= sides), n = points.length, out = []
  const at = i => points[(i + n) % n]
  const side = i => { const [a, b] = [at(i), at(i + 1)]; return unit(b[0] - a[0], b[1] - a[1]) }
  const long = i => Math.hypot(at(i + 1)[0] - at(i)[0], at(i + 1)[1] - at(i)[1])
  // How far from the corner its curve starts. Neighbours share a side that is too short for both.
  const bend = i => { const [a, b] = [side(i - 1), side(i)]; return Math.atan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1]) }
  const inner = i => closed || i > 0 && i < n - 1
  const reach = points.map((c, i) => inner(i) ? (c[2] ?? 0) * Math.abs(Math.tan(bend(i) / 2)) : 0)
  const share = points.map((c, i) => Math.min(1, ...[i - 1, i].filter(k => closed || k >= 0 && k < n - 1).map(k => long(k) / Math.max(1e-12, reach[(k + n) % n] + reach[(k + 1) % n]))))
  function put(x, y, [dx, dy]) {
    const last = out.at(-1), next = [x, y, dy, -dx]
    if (!last || Math.hypot(x - last[0], y - last[1]) > 1e-8 || last[2] * dy - last[3] * dx < 1 - 1e-6) out.push(next)
  }
  points.forEach(([x, y, fillet = 0], i) => {
    if (!inner(i)) return put(x, y, side(i ? i - 1 : 0))
    const a = side(i - 1), b = side(i), turn = bend(i), radius = fillet * share[i], cut = reach[i] * share[i]
    if (radius < 1e-7 || Math.abs(turn) < 1e-4) {
      put(x, y, a)
      return put(x, y, b)
    }
    // Too small to follow: one point. A slight bend is shaded round and a hard one stays sharp, or it would tint the walls beside it.
    if (radius * (1 / Math.cos(turn / 2) - 1) < tiny) {
      if (Math.abs(turn) < .8) return put(x, y, unit(a[0] + b[0], a[1] + b[1]))
      put(x, y, a)
      return put(x, y, b)
    }
    const steps = Math.max(1, Math.ceil(Math.abs(turn) / Math.min(1.6, 2 * Math.acos(Math.max(0, 1 - miss / radius))) - 1e-6))
    const s = Math.sign(turn), cx = x - a[0] * cut - a[1] * s * radius, cy = y - a[1] * cut + a[0] * s * radius
    for (let k = 0; k <= steps; k++) {
      const t = turn * k / steps, c = Math.cos(t), q = Math.sin(t), d = [a[0] * c - a[1] * q, a[0] * q + a[1] * c]
      put(cx + d[1] * s * radius, cy - d[0] * s * radius, d)
    }
  })
  return out
}

/** Turn corners of [radius, height, fillet, from] about +Y. The segments also decide how finely the curves are followed. */
export function turnedMetal(corners, segments, { scale = 1 } = {}) {
  // Exact normals keep the shading round, so a flat along the profile may miss more than one round the axis.
  // Past 64 the profile is as fine as it gets and only the circle gains sides.
  const miss = Math.max(...corners.map(c => c[0])) * (1 - Math.cos(Math.PI / Math.min(64, segments))), ease = 4 - 2.5 * Math.min(1, Math.max(0, (segments - 24) / 40))
  const line = rounded(corners, { sides: segments, miss: ease * miss, tiny: 4 * miss })
  const g = new LatheGeometry(line.map(([r, y]) => new Vector2(Math.max(0, r) * scale, y * scale)), segments)
  const { normal } = g.attributes, rows = line.length
  for (let i = 0; i < normal.count; i++) {
    const [r, , out, up] = line[i % rows], a = TAU * Math.floor(i / rows) / segments
    // A closed end is level on the axis.
    if (r < 1e-9) normal.setXYZ(i, 0, Math.sign(up), 0)
    else normal.setXYZ(i, out * Math.sin(a), up, out * Math.cos(a))
  }
  return whole(g)
}

/** Leave out triangles without area, as on an axis or in a sharp corner. */
export function whole(g) {
  const { position: p } = g.attributes, all = g.index.array, kept = []
  const same = (a, b) => Math.hypot(p.getX(a) - p.getX(b), p.getY(a) - p.getY(b), p.getZ(a) - p.getZ(b)) < 1e-7
  for (let i = 0; i < all.length; i += 3) {
    const [a, b, c] = [all[i], all[i + 1], all[i + 2]]
    if (!same(a, b) && !same(b, c) && !same(c, a)) kept.push(a, b, c)
  }
  return g.setIndex(kept)
}

/** Collects vertices and triangles, counter-clockwise seen from outside. */
export function mesher() {
  const position = [], normal = [], index = []
  return {
    index,
    put(p, n) {
      const l = Math.hypot(...n)
      position.push(...p)
      normal.push(...n.map(x => x / l))
      return position.length / 3 - 1
    },
    /** Joins two rows of as many vertices. */
    strip(a, b) {
      for (let i = 0; i < a.length - 1; i++) index.push(a[i], a[i + 1], b[i], a[i + 1], b[i + 1], b[i])
    },
    /** Joins an inner and an outer ring round one centre, each a list of [vertex, angle] that ends a turn after it starts. */
    zip(inner, outer) {
      let i = 0, j = 0
      while (i < inner.length - 1 || j < outer.length - 1) {
        const next = i === inner.length - 1 || j < outer.length - 1 && outer[j + 1][1] + outer[j][1] <= inner[i + 1][1] + inner[i][1]
        if (next) index.push(inner[i][0], outer[j][0], outer[++j][0])
        else index.push(inner[i][0], outer[j][0], inner[++i][0])
      }
    },
    geometry() {
      const g = new BufferGeometry()
      g.setAttribute('position', new Float32BufferAttribute(position, 3))
      g.setAttribute('normal', new Float32BufferAttribute(normal, 3))
      g.setAttribute('uv', new Float32BufferAttribute(new Float32Array(position.length / 3 * 2), 2))
      return whole(g.setIndex(index))
    }
  }
}

/**
 * A plate cut along a closed counter-clockwise outline of [x, y, normal x, normal y], from z = `from` to `to`.
 * Every point has to be visible from `centre`. `edge` softens the rim, without adding to the size. `dome` shades the faces
 * as slightly cushioned, leaning that much along x and y per metre from the centre, so that a broad face does not mirror one spot.
 */
export function cutPlate(m, outline, from, to, { edge = 0, centre = [0, 0], dome = [0, 0] } = {}) {
  const line = [...outline, outline[0]], n = outline.length
  const rows = (z, face) => {
    const flat = line.map(([x, y, u, v], i) => {
      const lean = [dome[0] * (x - centre[0]), dome[1] * (y - centre[1]), face]
      if (!edge) return m.put([x, y, z], lean)
      // Both halves of a sharp corner move to one place.
      const j = i % n, twin = [outline[(j + 1) % n], outline[(j + n - 1) % n]].find(p => Math.hypot(p[0] - x, p[1] - y) < 1e-8)
      const [a, b] = twin ? unit(u + twin[2], v + twin[3]) : [u, v]
      return m.put([x - a * edge, y - b * edge, z], lean)
    })
    const rim = line.map(([x, y, u, v]) => m.put([x, y, z - face * edge], [u, v, 0])), middle = m.put([...centre, z], [0, 0, face])
    for (let i = 0; i < n; i++) m.index.push(middle, ...(face > 0 ? [flat[i], flat[i + 1]] : [flat[i + 1], flat[i]]))
    if (edge) m.strip(...(face > 0 ? [rim, flat] : [flat, rim]))
    return rim
  }
  const low = rows(from, -1), high = rows(to, 1)
  m.strip(low, high)
}

/** Wire along points of [position, direction, side], where side is square to the direction. The radius is a number or follows the point. It ends open. */
export function wire(m, points, radius, sides) {
  let last
  for (const [k, [p, d, a]] of points.entries()) {
    const r = typeof radius === 'number' ? radius : radius(k)
    const b = [d[1] * a[2] - d[2] * a[1], d[2] * a[0] - d[0] * a[2], d[0] * a[1] - d[1] * a[0]]
    const ring = Array.from({ length: sides + 1 }, (_, i) => {
      const t = TAU * (i % sides) / sides, n = a.map((x, i) => x * Math.cos(t) + b[i] * Math.sin(t))
      return m.put(p.map((x, i) => x + r * n[i]), n)
    })
    if (last) m.strip(last, ring)
    last = ring
  }
}

/**
 * A forged or pressed bar along +X with both ends closed. at(t) returns x, y, half its width along Z and half its
 * thickness along Y for t from 0 to 1. `rows` is a count or a list of t. `power` 2 is an oval and more is squarer. `dish` presses the top, given t and -1 to 1 across.
 */
export function bar(m, rows, around, at, { power = 3, dish = () => 0 } = {}) {
  const place = (t, a) => {
    const [x, y, w, h] = at(t), c = Math.cos(a), s = Math.sin(a), z = w * Math.sign(c) * Math.abs(c) ** (2 / power)
    return [x, y + h * Math.sign(s) * Math.abs(s) ** (2 / power) - (s > 0 ? dish(t, w ? z / w : 0) : 0), z]
  }
  // Closer together at both ends, where it closes.
  const e = 1e-4, lines = [], stops = Array.isArray(rows) ? rows : Array.from({ length: rows + 1 }, (_, i) => (1 - Math.cos(Math.PI * i / rows)) / 2)
  for (const [i, t] of stops.entries()) {
    if (i === 0 || i === stops.length - 1) {
      const [x, y] = at(t), end = m.put([x, y, 0], [i ? 1 : -1, 0, 0])
      lines.push(Array(around + 1).fill(end))
      continue
    }
    lines.push(Array.from({ length: around + 1 }, (_, j) => {
      const a = TAU * (j % around) / around, p = [place(t - e, a), place(t + e, a), place(t, a - .02), place(t, a + .02)]
      const u = p[1].map((x, k) => x - p[0][k]), v = p[3].map((x, k) => x - p[2][k])
      return m.put(place(t, a), [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]])
    }))
  }
  for (let i = 1; i < lines.length; i++) m.strip(lines[i], lines[i - 1])
}

// Teeth of one pitch in metres for a round rack and the gears beside it. The flanks lean 20 degrees and leave a little play.
export const TEETH = { pitch: .004, out: .0009, in: .0012, play: .0002, lean: Math.PI / 9 }

/** Corners of a grooved shaft for turnedMetal, from `from` to `to`, with a gap centred at the height `gap`. */
export function rackLine(radius, from, to, gap) {
  const { pitch, out, in: deep, play, lean } = TEETH, half = pitch / 4 - play / 4, line = []
  for (let y = gap + pitch * (Math.ceil((from - gap) / pitch) + .5); y < to; y += pitch) {
    const root = half + deep * Math.tan(lean), tip = half - out * Math.tan(lean)
    if (y - root < from || y + root > to) continue
    line.push([radius - deep, y - root], [radius + out, y - tip], [radius + out, y + tip], [radius - deep, y + root])
  }
  return line
}

/**
 * Outline of a gear for that rack, for cutPlate. Tooth 0 points along `angle` and the teeth run from `first` to `last`.
 * The rest is a plain hub. `flank` is how many straight pieces follow each involute.
 */
export function gearOutline({ radius, angle, first, last, hub, flank = 3, round = .2 }) {
  const { pitch, out, in: deep, play, lean } = TEETH, step = pitch / radius, root = radius - deep, tip = radius + out
  const base = radius * Math.cos(lean), involute = r => { const a = Math.acos(Math.min(1, base / r)); return Math.tan(a) - a }
  const half = r => (pitch - play) / 4 / radius + involute(radius) - involute(Math.max(base, r)), points = []
  const put = (r, a) => points.push([r * Math.cos(a), r * Math.sin(a)])
  for (let k = first; k <= last; k++) {
    const a = angle + k * step
    for (const s of [-1, 1]) for (let i = 0; i <= flank; i++) {
      const r = root + (tip - root) * (s < 0 ? i : flank - i) / flank
      put(r, a + s * half(r))
    }
  }
  const start = angle + last * step + half(root), end = angle + first * step - half(root) + TAU, many = Math.max(3, Math.round((end - start) / round))
  const blend = Math.min(.7, (end - start) / 2), ease = x => { const t = Math.min(1, Math.max(0, x)); return t * t * (3 - 2 * t) }
  for (let i = 1; i < many; i++) {
    const a = start + (end - start) * i / many
    put(hub + (root - hub) * (1 - ease(Math.min(a - start, end - a) / blend)), a)
  }
  // Sharp where the outline turns by more than a curve would.
  const n = points.length, line = [], side = i => { const [a, b] = [points[(i + n) % n], points[(i + 1) % n]]; return unit(b[1] - a[1], a[0] - b[0]) }
  for (let i = 0; i < n; i++) {
    const a = side(i - 1), b = side(i)
    if (a[0] * b[0] + a[1] * b[1] > .85) line.push([...points[i], ...unit(a[0] + b[0], a[1] + b[1])])
    else line.push([...points[i], ...a], [...points[i], ...b])
  }
  return line
}
