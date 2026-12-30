import { BufferGeometry, Float32BufferAttribute, Group, Mesh } from 'three'
import { material } from './materials.js'

const limits = {
  radius: [.03, .06], height: [.06, .16], taper: [0, .012], wall: [.002, .008], floor: [.002, .015],
  handle: [.014, .029], tube: [.003, .009], attachment: [.025, .12], segments: [24, 256]
}
const HALF = Math.PI / 2, OFFSET = .002

function geometry(rows, columns, vertex, closed = false) {
  const position = [], normal = [], uv = [], index = []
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

// Turn [radius, height, normal radius, normal height] about +Y. The seam faces the handle.
function turn(profile, segments, uvOf) {
  return geometry(profile.length - 1, segments, (i, j) => {
    const a = -2 * Math.PI * (j % segments) / segments, c = Math.cos(a), s = Math.sin(a), [r, y, n, m] = profile[i]
    return [[r * c, y, r * s], [n * c, m, n * s], uvOf(r, y, j / segments, c, s)]
  }, profile.at(-1)[0] === 0)
}

function arc(r, y, radius, from, to, steps, inside = 1) {
  return Array.from({ length: steps + 1 }, (_, i) => {
    const a = from + (to - from) * i / steps, c = Math.cos(a), s = Math.sin(a)
    return [r + radius * c, y + radius * s, inside * c, inside * s]
  })
}

// Metres, base centre on the origin, +Y up and handle toward +X. The silhouette
// is a straight taper with a round rim. The handle is a half circle whose centre
// lies 2 mm outside the rim, so it reaches radius + 2 mm + handle + tube.
export function mug(options = {}) {
  const { radius = .04, height = .09, taper = .0032, wall = .004, floor = .004, handle = .026, tube = .007,
    attachment = .0495, glaze = 'creamware', interior = 'creamware', segments = 96 } = options
  for (const [name, value] of Object.entries({ radius, height, taper, wall, floor, handle, tube, attachment, segments })) {
    const [low, high] = limits[name]
    if (!Number.isFinite(value) || value < low || value > high) throw RangeError(`Expected ${name} from ${low} to ${high}`)
  }
  if (!Number.isInteger(segments)) throw RangeError('Integer segments required')

  // The outer wall leaves the base radius at Y=0 and is tangent to the round rim.
  const base = radius - taper, lip = wall / 2, edge = Math.min(.0015, floor * .4)
  let slope = 0
  for (let i = 0; i < 30; i++) slope = (radius - lip + lip * Math.hypot(1, slope) - base) / (height - lip)
  const lean = Math.atan(slope), stretch = Math.hypot(1, slope)
  const outer = y => base + slope * y, inner = y => outer(y) - wall * stretch

  const top = attachment + handle, bottom = attachment - handle, centre = radius + OFFSET
  const fillet = Math.min(tube * .4, .85 * (centre - outer(top + tube))), foot = tube + fillet
  if (tube > handle * .5) throw RangeError('The handle opening is too small. Use a thinner tube or a larger handle.')
  if (top + foot > height - lip) throw RangeError('The handle passes the rim. Lower the attachment, or use a smaller handle or a taller mug.')
  if (bottom - foot < edge) throw RangeError('The handle passes the base. Raise the attachment or use a smaller handle.')

  const corner = Math.min(.008, .3 * inner(floor))
  const outside = [
    ...arc(outer(edge) - edge * stretch, edge, edge, -HALF, -lean, 6),
    ...arc(radius - lip, height - lip, lip, -lean, 0, 1),
    ...arc(radius - lip, height - lip, lip, 0, HALF, 9).slice(1)
  ]
  const inside = [
    ...arc(radius - lip, height - lip, lip, HALF, Math.PI - lean, 10),
    ...arc(inner(floor + corner) - corner * stretch, floor + corner, corner, -lean, -HALF, 10, -1),
    [0, floor, 0, 1]
  ]
  // A foot ring carries the mug. The middle is raised by a quarter of the floor.
  const ring = outside[0][0], rise = floor / 4, width = .002
  const underside = [[0, rise, 0, -1]]
  for (let i = 0; i <= 8; i++) {
    const a = Math.PI * i / 8
    underside.push([ring - .004 - width * (1 - i / 8), rise * (1 + Math.cos(a)) / 2, -rise * Math.PI / 2 * Math.sin(a) / width, -1])
  }
  underside.push([ring, 0, 0, -1])

  // Rings along the handle: hidden in the wall, fillet, straight neck, half circle, and back.
  const rings = [{ depth: 1 }]
  for (let i = 0; i <= 6; i++) rings.push({ turn: HALF * (1 - i / 6) })
  rings.push({ neck: .5 })
  const end = rings.length, bends = 40, around = 24, last = 2 * end + bends
  const swept = geometry(last, around, (i, j) => {
    const t = -2 * Math.PI * (j % around) / around, c = Math.cos(t), s = Math.sin(t), uv = [i / last, j / around]
    const bend = Math.min(bends, Math.max(0, i - end)), a = Math.PI * (bend / bends - .5), x = Math.cos(a), y = Math.sin(a)
    const part = i < end ? rings[i] : i > end + bends ? rings[last - i] : null
    if (!part) {
      const r = handle + tube * c
      return [[centre + r * x, attachment + r * y, tube * s], [x * c, y * c, s], uv]
    }
    const phi = part.turn ?? (part.depth ? HALF : 0), r = tube + fillet * (1 - Math.cos(phi))
    const h = attachment + handle * y + r * c * y, z = r * s, at = Math.sqrt(outer(h) ** 2 - z * z)
    const off = part.depth ? -.4 * wall : part.neck ? (centre - at + fillet) / 2 : fillet * (1 - Math.sin(phi))
    const k = Math.sin(phi) / Math.hypot(1, slope), q = Math.cos(phi)
    return [[at + off, h, z], [k * at / outer(h), q * c * y - k * slope, q * s + k * z / outer(h)], uv]
  })

  const root = new Group()
  root.name = 'Coffee mug'
  const coat = material(glaze), lining = material(interior)
  coat.name = 'Exterior ' + glaze
  lining.name = 'Interior ' + interior
  const planar = (r, y, u, c, s) => [.5 + r * c / (2 * radius), .5 + r * s / (2 * radius)]
  for (const [name, shape, finish] of [
    // One turn is U 0–1 and the full height is V 0–1, ready for a wrapped decoration.
    ['Body', turn(outside, segments, (r, y, u) => [u, y / height]), coat],
    ['Base', turn(underside, segments, planar), coat],
    ['Handle', swept, coat],
    ['Cavity', turn(inside, segments, (r, y, u) => [u, y / height]), lining]
  ]) {
    const mesh = new Mesh(shape, finish)
    mesh.name = name
    root.add(mesh)
  }
  return { root }
}
