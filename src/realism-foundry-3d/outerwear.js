import { BufferGeometry, Color, Float32BufferAttribute, Matrix4 } from 'three'
import { Form, cross, unit } from './patches.js'

// A coat and a scarf, cut in mm as they hang: X to the viewer's right, Y up from
// the hook and Z towards the viewer. The same cuts are laid flat on their backs.
const tau = 2 * Math.PI, { abs, cos, exp, hypot, max, min, sign, sin, sqrt } = Math
const mix = (a, b, t) => a + (b - a) * t
const ease = (x, from = 0, to = 1) => { const k = min(1, max(0, (x - from) / (to - from))); return k * k * (3 - 2 * k) }
const sub = (a, b) => a.map((v, i) => v - b[i])
const lerp = (a, b, t) => a.map((v, i) => mix(v, b[i], t))
/** Evenly spaced steps from 0 to 1. */
const steps = n => Array.from({ length: n + 1 }, (_, i) => i / n)
/** A smooth value through [at, value] pairs in rising order. */
function curve(stops, at) {
  let i = 1
  while (i < stops.length - 1 && at > stops[i][0]) i++
  const [a, b] = [stops[i - 1], stops[i]]
  return mix(a[1], b[1], ease(at, a[0], b[0]))
}
/** A point on a Catmull-Rom curve through the points, 0 to 1. */
function along(points, t) {
  const k = min(points.length - 2, Math.floor(t * (points.length - 1))), f = t * (points.length - 1) - k
  const [a, b, c, d] = [-1, 0, 1, 2].map(i => points[min(points.length - 1, max(0, k + i))])
  return b.map((v, i) => .5 * (2 * v + (c[i] - a[i]) * f + (2 * a[i] - 5 * v + 4 * c[i] - d[i]) * f * f + (3 * v - a[i] - 3 * c[i] + d[i]) * f ** 3))
}

/** From the cut to the frame of a grip, where X runs down the cloth and Y towards the viewer. */
export const cutFrame = new Matrix4().set(0, -1, 0, 0,  0, 0, 1, 0,  -1, 0, 0, 0,  0, 0, 0, 1)
export class Cut extends Form {
  sway = []
  /** How far the vertices added since the last call swing, by their height, and with which loose end. */
  hang(weight, end = () => 1) {
    const p = this.position
    for (let i = 3 * this.sway.length; i < p.length; i += 3) this.sway.push([end(p[i + 2]), weight(p[i + 1] * 1000, p[i + 2])])
  }
  /** A round section swept along points, `radii` across and through the cloth. */
  sweep(tint, points, radii, sides, look = () => 1, power = 2) {
    const last = points.length - 1
    const rings = points.map((p, k) => {
      const t = unit(sub(points[min(last, k + 1)], points[max(0, k - 1)])), a = unit(cross(t, [0, 0, 1]))
      return [p, a, cross(a, t), radii(k)]
    })
    this.patch(tint, sides, last, (u, v) => {
      const k = Math.round(v * last), q = Math.round(u * sides) % sides, [p, a, b, [ra, rb]] = rings[k]
      const [c, s] = [cos(tau * q / sides), sin(-tau * q / sides)].map((x, i) => sign(x) * abs(x) ** (2 / power) * (i ? rb : ra))
      return [...p.map((x, i) => x + a[i] * c + b[i] * s), look(k, q / sides)]
    })
  }
  thread(tint, points, radius, light) {
    this.sweep(tint, points, () => [radius, radius], 3, () => light)
  }
  /** A piece with cut edges: `point` lies on its face, seen with u to the left as v goes down. */
  sheet(tint, across, down, point, thick, light = () => 1) {
    const grid = down.map(v => across.map(u => point(u, v))), rows = down.length - 1, cols = across.length - 1
    const at = (j, i) => grid[min(rows, max(0, j))][min(cols, max(0, i))]
    const turned = grid.map((row, j) => row.map((p, i) => {
      const n = unit(cross(sub(at(j, i + 1), at(j, i - 1)), sub(at(j + 1, i), at(j - 1, i))))
      return p.map((x, k) => x - n[k] * thick)
    }))
    this.patch(tint, cols + 2, rows + 2, (u, v) => {
      const i = Math.round(u * (cols + 2)) - 1, j = Math.round(v * (rows + 2)) - 1
      const inside = i >= 0 && j >= 0 && i <= cols && j <= rows
      const J = min(rows, max(0, j)), I = min(cols, max(0, i))
      return [...(inside ? grid : turned)[J][I], (inside ? 1 : .6) * light(across[I], down[J])]
    })
  }
  // Cloth in motion gets its normals from the triangles. Join the patches into one
  // skin, so that a seam looks the same in motion as at rest.
  skin() {
    const position = [], color = [], index = [], sway = [], same = new Map(), at = []
    for (let i = 0; i < this.position.length; i += 3) {
      const point = this.position.slice(i, i + 3), key = point.map(v => Math.round(v * 1e7)).join()
      if (!same.has(key)) {
        same.set(key, position.length / 3)
        position.push(...point)
        color.push(...this.colours.slice(i, i + 3).map(v => min(1, v)))
        sway.push(this.sway[i / 3] ?? [0, 0])
      }
      at.push(same.get(key))
    }
    for (let i = 0; i < this.index.length; i += 3) {
      const [a, b, c] = this.index.slice(i, i + 3).map(k => at[k])
      if (a !== b && b !== c && c !== a) index.push(a, b, c)
    }
    const geometry = new BufferGeometry()
    geometry.setAttribute('position', new Float32BufferAttribute(position, 3))
    geometry.setAttribute('color', new Float32BufferAttribute(color, 3))
    geometry.setIndex(index)
    geometry.computeVertexNormals()
    return { geometry, sway }
  }
}

/** A knitted strip along a path of [y, z, normal y, normal z], as wide as `half` says and lying in folds. */
function strip(shape, tint, { path, half, aside, fold, thick, settle }, rows, cols) {
  const point = (s, t, face) => {
    const [y, z, ny, nz] = path(t), off = fold(s, t) + face * thick * sqrt(1 - abs(s) ** 6)
    return settle([aside(t) + s * half(t), y + ny * off, z + nz * off])
  }
  const last = rows.length - 1, start = shape.colours.length
  shape.patch(0xffffff, 2 * cols, last, (u, v) => {
    const k = Math.round(v * last), q = Math.round(u * 2 * cols) % (2 * cols), face = q < cols ? 1 : -1, s = 1 - abs(2 - 2 * q / cols)
    // Less light reaches the bottom of a fold. The ends are closed.
    return [...point(-s, rows[k][0], k && k < last ? face : 0), .93 + .02 * face * fold(-s, rows[k][0])]
  })
  rows.forEach(([, stripe], k) => {
    const dye = new Color(stripe ?? tint).toArray(), from = start + 3 * k * (2 * cols + 1)
    for (let i = 0; i < 3 * (2 * cols + 1); i++) shape.colours[from + i] *= dye[i % 3]
  })
  return point
}

/** Each part's geometry by finish, and the points its loose ends swing by. */
export function scarfCut({ cloth, stripe }, { hanging, simple, adult }) {
  const shape = new Cut(), cols = simple ? 7 : hanging ? 22 : 14
  const front = adult ? 870 : 318, back = adult ? 710 : 256, bend = Math.PI * 6.5
  let layout, long, turns
  if (hanging) {
    // Over the hook, the shorter end behind. Gathered there, both ends open out as they fall.
    const r = 6.5
    long = front + bend + back
    turns = [[front, front + bend]]
    const from = t => abs(t * long - front - bend / 2)
    layout = {
      thick: 3.2, settle: p => p,
      path: t => {
        const l = t * long, a = (l - front) / r
        if (l < front) return [l - front, r + 6 * ease(front - l, 0, 120), 0, 1]
        if (l > front + bend) return [front + bend - l, -r - 6 * ease(l - front - bend, 0, 120), 0, -1]
        return [r * sin(a), r * cos(a), sin(a), cos(a)]
      },
      half: t => 20 + 50 * ease(from(t), -30, 250),
      aside: t => mix(-14, 14, ease(t * long, front - 110, front + 110)),
      fold: (s, t) => {
        const d = from(t), k = t * long < front ? 0 : 1.7
        return mix(2.2, 7, ease(d, 14, 150)) * (cos(7.6 * s + k + .9 * sin(d / 130 + k)) + .35 * cos(13 * s - k)) * (1 - .3 * s * s) + 2 * sin(d / 60 + k) * s
      },
    }
  } else {
    // In four, both fringes at the far end. The upper layers settle over the lower ones.
    const r = 6.4, turn = Math.PI * r, flat = adult ? (front + bend + back - 3 * turn) / 4 : 314, near = -16, far = near - flat, step = flat + turn
    long = 4 * flat + 3 * turn
    turns = [0, 1, 2].map(i => [i * step + flat, (i + 1) * step])
    layout = {
      thick: 4.6,
      settle: ([x, y, z]) => {
        const up = (z + 50) / 48
        return [x, y, max(-49.9, z + up * (2.6 * sin(x / 25 + y / 60) * sin(y / 43 + 1) + 1.4 - 7 * abs(x / 86) ** 5 - 5 * ease(y, far + 50, far)))]
      },
      path: t => {
        const l = t * long, layer = min(3, Math.floor(l / step)), rest = l - layer * step, out = layer % 2, z = -45 + 2 * r * layer
        if (rest <= flat) return [out ? near - rest : far + rest, z, 0, out ? 1 : -1]
        const a = (rest - flat) / r, k = out ? -1 : 1
        return [(out ? far : near) + k * r * sin(a), z + r - r * cos(a), k * sin(a), -cos(a)]
      },
      half: t => 83.5 + 2 * sin(9 * t) + 1.5 * sin(31 * t),
      aside: t => 2.6 * sin(7 * t + 1),
      fold: () => 0,
    }
  }
  // Two bands near each end, their edges as sharp as a change of yarn.
  const edge = .8 / long, rows = [[0], [3 / long]]
  for (const [a, b] of [[32, 54], [67, 89]]) rows.push([a / long], [a / long + edge, stripe], [b / long, stripe], [b / long + edge])
  const [full, low] = adult ? (hanging ? [80, 15] : [50, 10]) : [hanging ? 28 : 40, 6]
  const even = simple ? low : full
  const stations = steps(even).map(t => mix(100 / long, 1 - 100 / long, t))
    .filter(t => !turns.some(([a, b]) => t * long > a - 8 && t * long < b + 8))
  for (const [a, b] of turns) stations.push(...steps(simple ? 2 : 6).map(t => mix(a, b, t) / long))
  const all = [...rows, ...stations.sort((a, b) => a - b).map(t => [t]), ...rows.map(([t, dye]) => [1 - t, dye]).reverse()]
  const point = strip(shape, cloth, layout, all, cols)
  // A fringe of separate threads.
  const inset = adult ? 2.4 / long : .004, tassels = simple ? 8 : 13, strands = simple ? 1 : 4
  for (const end of [0, 1]) for (let i = 0; i < tassels; i++) {
    const s = mix(-.95, .95, i / (tassels - 1)), [x, y, z] = point(s, end, 0), [ix, iy] = point(s, end ? 1 - inset : inset, 0)
    const reach = 27 + 3 * sin(5 * i + end)
    for (let k = 0; k < strands; k++) {
      const a = tau * k / strands + i, r = strands > 1 ? 1.1 : 0, spread = strands > 1 ? 2.3 : 0, lean = 2.4 * sin(2.3 * i + 4 * end)
      const from = [ix + r * cos(a), iy, z + r * sin(a)]
      const points = [from, [x + .8 * r * cos(a), y - 5, z + .8 * r * sin(a)], [x + lean * .4 + spread * cos(a), y - reach * .55, z + spread * sin(a)], [x + lean + 1.3 * spread * cos(a + .4), y - reach + 2 * sin(3 * k + i), z + 1.3 * spread * sin(a + .4)]]
      if (!hanging) points.forEach((p, n) => { p[2] = max(-49, p[2] - (z > -40 ? [0, 1, 12, 30][n] : 0)) })
      shape.thread(cloth, simple ? [points[0], points[2], points[3]] : points, simple ? 2.6 : 1.25, .92 + .1 * sin(3 * k + i))
    }
  }
  shape.hang((y, z) => min(1, max(0, (-25 - y) / (adult ? (z > 0 ? front : back) + 9 : 330))) ** 1.2, z => z > 0 ? 1 : 2)
  return { parts: { wool: shape }, ends: [[0, -front - 34, 0], [0, -back - 34, 0]] }
}

export function coatCut({ cloth, lining, under, button, label }, { hanging, simple, adult }) {
  const wool = new Cut(), smooth = simple ? wool : new Cut(), n = (high, low) => simple ? low : high
  // Grade the pattern in two directions. On the seat the adult skirt doubles
  // back under the bodice. Thickness, pleat pitch and trim stay in mm.
  const w = adult ? 1.7 : 1, h = adult && hanging ? 1.85 : 1
  const NECK = 36 * w, TIP = (hanging ? 120 : 116) * w, HEM = -452 * h, BREAK = -196 * h
  const top = ax => -20 * h - h * (hanging ? 44 : 30) * max(0, (ax - NECK) / (TIP - NECK)) ** 1.25
  const side = y => hanging ? curve([[HEM, 130 * w], [-320 * h, 120 * w], [-150 * h, 110 * w], [-64 * h, TIP]], y)
    : curve([[HEM, 104 * w], [HEM + 12, 122 * w], [HEM + 40, 131 * w], [-250, 128 * w], [-140 * h, 133 * w], [-50, TIP]], y)
  // Gravity draws the folds down from the shoulders. They open towards the hem.
  // On a seat the cloth only creases a little.
  const furrow = (x, y, k, at) => ease(-y / h, 60, 310) * (max(0, .5 + .5 * cos(k * x * w / side(y) + at + .5 * sin(y / 90))) ** 1.6 - .38)
  const folds = (x, y, behind) => !hanging ? 3 * sin(x / 23 + y / 47) + 2.4 * sin(y / 29 - x / 61)
    : behind ? 19 * furrow(x, y, 11, 1.1) : 20 * furrow(x, y, x > 0 ? 10.5 : 11.5, x > 0 ? .5 : 2.4) * ease(abs(x), 5, 44)
  const fill = (x, y) => {
    const deep = min(1, max(0, (top(abs(x)) - y) / (hanging ? 46 : 26))), s = min(1, abs(x) / side(y))
    return [sqrt(1 - (1 - deep) ** 2), max(0, 1 - s ** (hanging ? 2.6 : 7)) ** .5, min(1, 4 * (1 - s))]
  }
  // Laid down, the skirt is folded under. The front goes round that fold to the seat.
  const floor = (x, y) => mix(mix(-46, -26, min(1, abs(x) / side(y)) ** 5), -8, sqrt(1 - (1 - min(1, max(0, (y - HEM) / 40))) ** 2))
  const front = (x, y) => {
    const [down, round, free] = fill(x, y)
    if (!hanging) return floor(x, y) + down * (round * 46 + free * folds(x, y) * ease(y, HEM + 10, HEM + 60))
    return down * (round * curve([[HEM, 52], [-300 * h, 43], [-140 * h, 41], [-20 * h, 32]], y) + free * (folds(x, y) + 3 * sin((abs(x) + .7 * y) / 16) * ease(abs(x), 40, 80) * ease(y, -230, -130)))
  }
  const back = (x, y) => {
    const [down, round, free] = fill(x, y)
    // The neckline curves back behind the collar.
    return hanging ? -13 * (1 - down) * max(0, 1 - (x / NECK) ** 2) - down * (round * curve([[HEM, 51], [-300 * h, 38], [-60 * h, 30], [-20 * h, 24]], y) + free * folds(x, y, true)) : floor(x, y) - 1 - 3 * down * round
  }
  // Carry the overlap down to the hem, easing the free corner out past the last button.
  const inner = (s, y) => s * curve([[HEM, hanging ? -6 : -9], [-330 * h, -8], [BREAK, -9], [-62 * h, 27 * w], [-20 * h, NECK]], y)
  const lap = (s, x) => (s > 0 ? 3.5 : -2.5) * (1 - ease(s * x, 10, 55))
  const hem = x => HEM + (hanging ? 3 * sin(x / 31 + 1) : 0)

  // Shell: one skin from the left front edge round the back to the right front edge.
  const nf = adult ? n(20, 8) : n(12, 5), nn = n(6, 2), nr = adult && hanging ? n(34, 12) : n(22, 8)
  const down = [0, .006, .022, .05, .085, .13].filter((_, i) => !simple || i % 2 === 0)
    .concat(steps(nr).slice(1).map(t => mix(n(.13, .085), 1, hanging ? t : sin(t * Math.PI / 2) ** 1.2)))
  const contour = v => {
    const out = side(mix(top(TIP), HEM, v)), row = []
    const place = (x, z) => { const y = mix(top(abs(x)), hem(x), v); row.push([x, y, z(x, y)]) }
    const face = (s, f) => place(mix(inner(s, mix(-20 * h, HEM, v)), s * out, f), (x, y) => front(x, y) + lap(s, x) * ease(v, .1, .3))
    for (let i = 0; i <= nf; i++) face(-1, i / nf)
    for (let i = 1; i < nf; i++) place(-mix(out, NECK, i / nf), back)
    for (let i = 0; i <= nn; i++) place(mix(-NECK, NECK, i / nn), back)
    for (let i = 1; i < nf; i++) place(mix(NECK, out, i / nf), back)
    for (let i = nf; i >= 0; i--) face(1, i / nf)
    return row
  }
  // Hems and facings are turned in, except round the fold on a seat.
  const turned = hanging ? 1 : 0, rows = down.map(contour), cols = rows[0].length - 1
  const inward = (row, i, by, up = 0) => {
    const a = row[max(0, i - 1)], b = row[min(cols, i + 1)], l = hypot(b[0] - a[0], b[2] - a[2]) || 1
    return [row[i][0] - by * (b[2] - a[2]) / l, row[i][1] + up, row[i][2] + by * (b[0] - a[0]) / l]
  }
  // Less light reaches the folds and the sides behind the sleeves.
  const shade = ([x, y, z]) => .92 + .023 * folds(x, y, z < 0) - (hanging ? .2 * ease(abs(x), side(y) - 26, side(y)) * ease(y, -430 * h, -300 * h) : 0)
  rows.push(rows.at(-1).map((_, i) => inward(rows.at(-1), i, 3.4 * turned)), rows.at(-1).map((_, i) => inward(rows.at(-1), i, 4.6 * turned, 24 * turned)))
  wool.patch(cloth, cols + 4, rows.length - 1, (u, v) => {
    const j = Math.round(v * (rows.length - 1)), i = Math.round(u * (cols + 4)) - 2, I = min(cols, max(0, i)), row = rows[j]
    if (i === I) return [...row[i], j < down.length ? shade(row[i]) * (hanging && i === cols ? .8 : 1) : j === down.length ? .7 : .45]
    // The facing turned in behind each front edge. A few flat triangles would show it.
    if (simple && !hanging) return [...row[I], .75]
    if (i === -1 || i === cols + 1) return [...inward(row, I, hanging ? 3.4 : 1), .55]
    return [...inward(row, i < 0 ? 1 : cols - 1, hanging ? 4.6 : 1.4), .5]
  })
  // The lining, seen in the neck and between the fronts.
  smooth.sheet(lining, steps(n(12, 4)).map(u => 1 - 2 * u), steps(n(14, 5)).map(t => t ** 1.7), (u, v) => {
    const y = mix(-33 * h, hanging ? HEM + 9 : -230, v), x = u * mix(37 * w, side(min(-66 * h, y)) - 7, ease(-y, 33 * h, 80 * h))
    return [x, y, back(x, y) + mix(3, 6, ease(-y, 33, 60))]
  }, .5, (u, v) => .8 + .5 * ease(v, .35, 0))

  if (!hanging) {
    // The skirt under the rest, its hem towards the collar.
    const long = [[-64, 100, 0], [-65, 108, 7], [-70, 119, 14], ...steps(n(10, 4)).map(t => [mix(-80, HEM + 20, t), 125 + 2 * sin(9 * t), 18]), [HEM + 9, 121, 17], [HEM + 5, 108, 8], [HEM + 4, 100, 0]]
    wool.sweep(cloth, long.map(([y]) => [1, y, -32]), k => [long[k][1] * w, long[k][2]], n(20, 8), (k, q) => .74 + .12 * sin(tau * q), 4)
  }
  const share = (more = 1) => y => more * min(1, max(0, (y + 30) / (HEM + 30))) ** 1.35
  wool.hang(share())
  // Sleeves, empty and creased at the elbow. Laid down they cross over the front.
  for (const s of [-1, 1]) {
    const sleeve = hanging
      ? [[85, -55, 0, 11, 12], [108, -75, 1, 20, 23], [122, -99, 2, 24, 31], [131, -136, 4, 26, 34], [138, -210, 9, 27, 33], [144, -302, 18, 25, 29], [134, -394 + 4 * s, 26, 23, 26]]
      : [[96, -58, 8, 14, 9], [120, -82, 10, 25, 14], [133, -128, 9, 32, 15], [135, -190, 15, 34, 14], [122, -248, 32, 33, 14], [78, -290 - 9 * s, 51, 30, 12], [24, -316 - 14 * s, 54, 27, 10]]
    const path = sleeve.map(([x, y, z, a, b]) => [x * w, y * h, z, a * w, b])
    const rings = adult && hanging ? n(44, 13) : n(26, 9), sides = n(18, 8), at = steps(rings), all = at.map(t => along(path, t)), points = all.map(([x, y, z]) => [s * x, y, z])
    const crease = t => exp(-(((t - .7) / .12) ** 2)), wave = t => sin(40 * h * t + s)
    wool.sweep(cloth, points, k => {
      const r = 1 + .11 * crease(at[k]) * wave(at[k]) + .035 * sin(17 * at[k])
      return [all[k][3] * r, all[k][4] * r]
    }, sides, (k, q) => .9 + .13 * wave(at[k] - .02) * crease(at[k]) - .12 * max(0, cos(tau * q) * -s) - .16 * ease(at[k], .22, 0))
    // Turned in at the cuff, dark inside.
    const end = points.at(-1), way = unit(sub(end, points.at(-2))), [, , , a, b] = path.at(-1)
    wool.sweep(cloth, [0, 1.6, .4, -26].map(l => end.map((p, i) => p + way[i] * l)), k => [[a, b], [a - 1.2, b - 1.2], [a - 3.4, b - 3.4], [a - 6, b - 6]][k], sides, k => [.9, .85, .4, .14][k])
  }

  wool.hang(share(1.12))

  // Lapels roll over from the edge of each front.
  const roll = simple ? [[0, -2, 0], [.03, 6, -2], [.5, 5.5, 0], [1, 3.4, 0]] : [[0, -3, 0], [0, 2, -2.4], [.05, 6, -2.6], [.16, 7.4, -.8], [.34, 6.6, 0], [.56, 5.2, 0], [.8, 4, 0], [1, 3.4, 0]]
  for (const s of [-1, 1]) {
    const edge = [[88 * w, -87 * h], [76 * w, -122 * h], [46 * w, -164 * h], [s * inner(s, BREAK - 6) + 3, BREAK - 6]]
    const list = s > 0 ? [...roll].reverse() : roll
    wool.sheet(cloth, list.map((_, i) => i), steps(n(14, 5)), (i, t) => {
      const [u, lift, out] = list[i], y = mix(-58 * h, BREAK - 4, t), [ox, oy] = along(edge, t)
      const x0 = s * inner(s, y), x = mix(x0, ox, u) + out, y1 = mix(y, oy, u)
      return [s * x, y1, front(s * x, y1) + lap(s, s * x) + lift * mix(1, .55, t)]
    }, 2.4, i => .9 + .16 * list[i][0])
  }

  // Collar: up inside the neck, over, and down on the shoulders.
  {
    const on = (f, x, y, up) => [x, y, f(x * w, y * h) + up]
    const half = [[0, -13, hanging ? -17 : 2], [21, -12.5, hanging ? -13 : 4], [34, -15, hanging ? -4 : 9], [37, -22, hanging ? 8 : 16], on(front, 34, -39, 5), on(front, 28, -61.5, 5.5)]
    const foot = [[0, -40, hanging ? -12 : 0], [19, -38, hanging ? -8 : 1], [29, -36, hanging ? -2 : 4], [33, -38, hanging ? 4 : 9], on(front, 31, -52, -4), on(front, 31, -64, -3)]
    const fall = [...hanging ? [on(back, 0, -58, -5), on(back, 42, -57, -5), on(back, 68, -50, -4)] : [[0, -34, -14], [42, -36, -14], [68, -42, -12]],
      [70, top(70 * w) / h - 1, hanging ? 1 : -3], on(front, 74, -52, 5), on(front, 59, -67, 6)]
    const round = list => [...list.slice(1).reverse().map(([x, y, z]) => [-x, y, z]), ...list].map(([x, y, z]) => [x * w, y * h, z])
    const [r, b, f] = [half, foot, fall].map(round)
    // Seen from outside with the viewer's left first, so u runs from right to left.
    wool.sheet(under, steps(n(30, 12)).map(u => 1 - u), steps(n(9, 4)), (u, v) => {
      const R = along(r, u), B = along(b, u), F = along(f, u), l = hypot(F[0] - B[0], F[2] - B[2]) || 1
      const out = [(F[0] - B[0]) / l, 0, (F[2] - B[2]) / l], move = (p, k, up) => [p[0] + out[0] * k, p[1] + up, p[2] + out[2] * k]
      return along([B, move(R, -2, -3), move(R, 3, 1), move(lerp(R, F, .5), 4, 4), F], v)
    }, 2.6, (u, v) => mix(.7, 1.02, ease(v, 0, .5)))
  }
  // The loop it hangs by, sewn in under the collar.
  wool.thread(under, steps(n(12, 5)).map(t => [-13 * cos(Math.PI * t), -26 * h + 26 * h * sin(Math.PI * t) ** .7, hanging ? -10 : 7]), 1.5, 1)
  if (!simple) smooth.sheet(label, [10, 0, -10], [0, 1], (x, v) => [x, -50 * h - 10 * v, back(x, -50 * h - 10 * v) + 8], .4)

  const disc = (x, y, z, r, turn = 1) => smooth.patch(button, n(14, 7), n(4, 2), (u, v) => {
    const k = Math.round(v * n(4, 2)), [q, up] = simple ? [[1, 0], [.92, 4], [0, 4]][k] : [[1, 0], [1, 3], [.84, 4.4], [.68, 3.3], [0, 3.1]][k]
    return [x - turn * r * q * cos(tau * u), y + r * q * sin(tau * u), z + turn * up, simple ? 1 : [.7, 1, 1.5, .8, .9][k]]
  })
  for (let i = 0; i < 3; i++) {
    const y = (-204 - 60 * i) * h, x = 1 + .8 * i
    disc(x, y, front(x, y) + lap(1, x) + .4, 8.5)
  }
  if (hanging && !simple) for (const s of [-1, 1]) {
    // Pocket flaps, and the half belt behind.
    wool.sheet(cloth, steps(6), steps(3), (u, v) => {
      const x = s * 72 * w + 29 * w * (1 - 2 * u), y = -304 * h - 25 * w * v - s * .1 * (x - s * 72 * w) - (v === 1 ? 2.5 * (1 - (2 * u - 1) ** 6) : 0)
      return [x, y, front(x, y) + 3.6 + 1.5 * sin(Math.PI * v)]
    }, 3.2, (_, v) => .86 + .2 * v)
  }
  if (hanging && !simple) {
    wool.sheet(cloth, steps(10), steps(2), (u, v) => {
      const x = (96 * u - 48) * w, y = -212 * h - 21 * w * v
      return [x, y, back(x, y) - 4]
    }, 3, () => 1.04)
    const y = -212 * h - 10.5 * w
    for (const x of [-38 * w, 38 * w]) disc(x, y, back(x, y) - 4, 6.5, -1)
  }
  for (const part of [wool, smooth]) part.hang(share())
  return { parts: simple ? { wool } : { wool, trim: smooth }, ends: [[0, HEM, 0]] }
}
