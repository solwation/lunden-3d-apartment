import { BufferGeometry, Float32BufferAttribute } from 'three'

type Point = [number, number, number]
export type Vertex = [position: Point, normal: Point, uv: [number, number]]

/** A grid of rows and columns with a position, a normal and a UV at each crossing. */
export function grid(rows: number, columns: number, vertex: (row: number, column: number) => Vertex, closed = false) {
  const position: number[] = [], normal: number[] = [], uv: number[] = [], index: number[] = []
  for (let i = 0; i <= rows; i++) for (let j = 0; j <= columns; j++) {
    const [p, n, t] = vertex(i, j)
    const length = Math.hypot(...n)
    position.push(...p)
    normal.push(...n.map(x => x / length))
    uv.push(...t)
    if (i === rows || j === columns) continue
    const a = i * (columns + 1) + j, b = a + columns + 1
    // Rows that meet on the axis need one triangle per column.
    if (!(p[0] === 0 && p[2] === 0)) index.push(a, a + 1, b)
    if (i < rows - 1 || !closed) index.push(a + 1, b + 1, b)
  }
  const result = new BufferGeometry()
  result.setAttribute('position', new Float32BufferAttribute(position, 3))
  result.setAttribute('normal', new Float32BufferAttribute(normal, 3))
  result.setAttribute('uv', new Float32BufferAttribute(uv, 2))
  result.setIndex(index)
  return result
}

/** The turned outside that a handle meets: its radius and slope at a height. */
export interface HandleBody {
  at(y: number): number
  slope(y: number): number
  /** X of the surface where its radius is r, z to the side. A circle unless given. */
  across?(r: number, z: number, y: number): number
}

/** A round section of the handle. It lies `radius` from x, y in the direction of `angle`. */
export interface HandleSection { x: number; y: number; radius: number; angle: number }

export interface HandleOptions {
  body: HandleBody
  /** Radius of the handle and how much wider it gets where it meets the body. */
  tube: number
  fillet: number
  /** How far the ends go into the wall. */
  depth: number
  /** Points along the middle from the lower joint to the upper one, or the sections from 0 to 1. */
  path: readonly (readonly [x: number, y: number])[] | ((along: number) => HandleSection)
  /** How much the lower arm falls and the upper arm climbs on the way out. Follows from the points. */
  tilt?: readonly [lower: number, upper: number]
  around?: number
  bends?: number
  steps?: number
}

const HALF = Math.PI / 2

/** A curve through the points with no sudden change of bend, and straight at both ends. */
function through(points: readonly (readonly [number, number])[]) {
  const n = points.length - 1, at = [0]
  for (let i = 1; i <= n; i++) at.push(at[i - 1] + Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]))
  // Natural cubic spline over the distance between the points.
  const bend = [0, 1].map(k => {
    const right = [0], ratio = [0], m = Array<number>(n + 1).fill(0), step = (i: number) => at[i] - at[i - 1]
    for (let i = 1; i < n; i++) {
      const p = 2 * (at[i + 1] - at[i - 1]) - step(i) * ratio[i - 1]
      ratio.push(step(i + 1) / p)
      right.push((6 * ((points[i + 1][k] - points[i][k]) / step(i + 1) - (points[i][k] - points[i - 1][k]) / step(i)) - step(i) * right[i - 1]) / p)
    }
    for (let i = n - 1; i > 0; i--) m[i] = right[i] - ratio[i] * m[i + 1]
    return m
  })
  return (along: number): HandleSection => {
    const s = along * at[n]
    let i = 1
    while (i < n && s > at[i]) i++
    const h = at[i] - at[i - 1], a = (at[i] - s) / h, b = 1 - a
    const [[x, dx], [y, dy]] = [0, 1].map(k => {
      const p = points[i - 1][k], q = points[i][k], u = bend[k][i - 1], v = bend[k][i]
      return [a * p + b * q + ((a ** 3 - a) * u + (b ** 3 - b) * v) * h * h / 6, (q - p) / h + ((1 - 3 * a * a) * u + (3 * b * b - 1) * v) * h / 6]
    })
    return { x, y, radius: 0, angle: Math.atan2(-dx, dy) }
  }
}

/**
 * A round handle toward +X whose two ends run on to a turned body and widen into it.
 * Rings along it: hidden in the wall, fillet, straight neck, the path, and back.
 */
export function handleGeometry({ body, tube, fillet, depth, path, tilt, around = 24, bends = 40, steps = 6 }: HandleOptions) {
  const curve = typeof path === 'function' ? path : through(path)
  const across = body.across ?? ((r: number, z: number) => Math.sqrt(r ** 2 - z * z))
  const tilts = tilt ?? [-HALF - curve(0).angle, curve(1).angle - HALF]
  const rings: { hidden?: boolean; turn?: number }[] = [{ hidden: true }]
  for (let i = 0; i <= steps; i++) rings.push({ turn: HALF * (1 - i / steps) })
  rings.push({})
  const end = rings.length, last = 2 * end + bends
  return grid(last, around, (i, j) => {
    const t = -2 * Math.PI * (j % around) / around, c = Math.cos(t), s = Math.sin(t), uv: [number, number] = [i / last, j / around]
    const section = curve(Math.min(bends, Math.max(0, i - end)) / bends), x = Math.cos(section.angle), y = Math.sin(section.angle)
    const part = i < end ? rings[i] : i > end + bends ? rings[last - i] : null
    if (!part) {
      const r = section.radius + tube * c
      return [[section.x + r * x, section.y + r * y, tube * s], [x * c, y * c, s], uv]
    }
    // Follow the arm inward to the wall. The lower arm may rise on the way, the upper one may fall.
    const lower = i < end, lean = tilts[lower ? 0 : 1], way = lower ? 1 : -1, rise = way * Math.tan(lean), side = Math.sin(lean)
    const phi = part.turn ?? (part.hidden ? HALF : 0), r = tube + fillet * (1 - Math.cos(phi)), z = r * s
    const tip = section.x - (section.radius + r * c) * side
    let at = tip, h = 0, slope = 0
    for (let n = lean ? 20 : 1; n >= 0; n--) {
      h = section.y + section.radius * y + r * c * y + (tip - at) * rise
      slope = body.slope(h)
      if (n) at = (across(body.at(h), z, h) + at * slope * rise) / (1 + slope * rise)
    }
    const outer = body.at(h)
    const off = part.hidden ? -depth : part.turn === undefined ? ((tip - at) / Math.cos(lean) + fillet) / 2 : fillet * (1 - Math.sin(phi))
    const k = Math.sin(phi) / Math.hypot(1, slope), q = Math.cos(phi)
    return [[at + off * Math.cos(lean), h - way * off * side, z], [k * at / outer - q * c * side, q * c * y - k * slope, q * s + k * z / outer], uv]
  })
}
