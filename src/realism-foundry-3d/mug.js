import { BufferGeometry, Float32BufferAttribute, Group, Mesh } from 'three'
import { material } from './materials.js'

const limits = {
  radius: [.03, .06], height: [.06, .16], taper: [0, .012], wall: [.002, .008], floor: [.002, .015],
  bowl: [0, 1], handle: [.014, .029], tube: [.003, .009], attachment: [.025, .12], segments: [24, 256]
}
const HALF = Math.PI / 2, OFFSET = .002
// The round body stands on a foot ring of this height, blended over this width.
const FOOT = .004, BLEND = .003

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
export function turn(profile, segments, uvOf) {
  return geometry(profile.length - 1, segments, (i, j) => {
    const a = -2 * Math.PI * (j % segments) / segments, c = Math.cos(a), s = Math.sin(a), [r, y, n, m] = profile[i]
    return [[r * c, y, r * s], [n * c, m, n * s], uvOf(r, y, j / segments, c, s)]
  }, profile.at(-1)[0] === 0)
}

export function arc(r, y, radius, from, to, steps, inside = 1) {
  return Array.from({ length: steps + 1 }, (_, i) => {
    const a = from + (to - from) * i / steps, c = Math.cos(a), s = Math.sin(a)
    return [r + radius * c, y + radius * s, inside * c, inside * s]
  })
}

// The outside as a radius and a slope at each height, tangent to the round rim.
// Without a bowl it is a straight taper. With one it moves toward a small foot
// ring under an ellipse that starts near level and ends almost upright.
function silhouette({ radius, height, taper, bowl }, lip) {
  const base = radius - taper
  let slope = 0
  for (let i = 0; i < 30; i++) slope = (radius - lip + lip * Math.hypot(1, slope) - base) / (height - lip)
  if (!bowl) return { at: y => base + slope * y, slope: () => slope, lean: Math.atan(slope), foot: 0 }

  const from = 1.44, to = .38, small = .54 * base
  let cone, wide, tall, middle, lean = Math.atan(slope)
  for (let i = 0; i < 30; i++) {
    const r = radius - lip + lip * Math.cos(lean), y = height - lip - lip * Math.sin(lean)
    cone = (r - base) / y
    wide = (r - small) / (Math.cos(to) - Math.cos(from))
    tall = (y - FOOT) / (Math.sin(from) - Math.sin(to))
    middle = y + tall * Math.sin(to)
    lean = Math.atan((1 - bowl) * cone + bowl * wide / tall * Math.tan(to))
  }
  const start = wide / tall * Math.tan(from)
  function belly(y) {
    if (y < FOOT) return [small + start * (y - FOOT), start]
    const sin = (middle - y) / tall, cos = Math.sqrt(1 - sin * sin)
    return [small + wide * (cos - Math.cos(from)), wide / tall * sin / cos]
  }
  // The larger of foot and belly, with a round blend where they meet.
  function round(y) {
    const [r, s] = belly(y), h = Math.max(0, 1 - Math.abs(r - small) / BLEND)
    return [Math.max(r, small) + h * h * BLEND / 4, r > small ? s * (1 - h / 2) : s * h / 2]
  }
  return {
    at: y => (1 - bowl) * (base + cone * y) + bowl * round(y)[0],
    slope: y => (1 - bowl) * cone + bowl * round(y)[1],
    lean, foot: bowl * (FOOT + BLEND / 2)
  }
}

// Heights between two others, spaced by distance and by how much the wall turns.
function spread(body, from, to, steps) {
  const fine = 400, sum = [0], y = i => from + (to - from) * i / fine
  for (let i = 1; i <= fine; i++) {
    const a = Math.atan(body.slope(y(i - 1))), b = Math.atan(body.slope(y(i)))
    sum.push(sum[i - 1] + Math.abs(y(i) - y(i - 1)) / Math.cos(b) / Math.abs(to - from) + Math.abs(b - a))
  }
  return Array.from({ length: steps - 1 }, (_, k) => {
    const goal = sum[fine] * (k + 1) / steps, i = sum.findIndex(x => x >= goal)
    return y(i - (sum[i] - goal) / (sum[i] - sum[i - 1]))
  })
}

// Check the options and lay out the two turned profiles.
function plan(options) {
  const { radius = .04, height = .09, taper = .0032, bowl = 0, wall = .004, floor = .004, handle = .026, tube = .007,
    attachment = .0495, segments = 96 } = options
  for (const [name, value] of Object.entries({ radius, height, taper, bowl, wall, floor, handle, tube, attachment, segments })) {
    const [low, high] = limits[name]
    if (!Number.isFinite(value) || value < low || value > high) throw RangeError(`Expected ${name} from ${low} to ${high}`)
  }
  if (!Number.isInteger(segments)) throw RangeError('Integer segments required')

  const lip = wall / 2, edge = Math.min(.0015, floor * .4), body = silhouette({ radius, height, taper, bowl }, lip)
  const outer = body.at, stretch = y => Math.hypot(1, body.slope(y))

  const top = attachment + handle, bottom = attachment - handle, centre = radius + OFFSET
  const fillet = Math.min(tube * .4, .85 * (centre - outer(top + tube))), foot = tube + fillet
  if (tube > handle * .5) throw RangeError('The handle opening is too small. Use a thinner tube or a larger handle.')
  if (top + foot > height - lip) throw RangeError('The handle passes the rim. Lower the attachment, or use a smaller handle or a taller mug.')
  // The lower arm bends on toward a round wall, as far as there is room for its blend.
  let bend = 0
  for (let step = bowl * Math.atan(body.slope(Math.max(0, bottom))), i = 0; i < 20; i++, step /= 2) {
    const next = bend + step
    if (centre - handle * Math.sin(next) - outer(attachment - handle * Math.cos(next)) >= 1.5 * fillet) bend = next
  }
  if (bottom - foot < Math.max(edge, body.foot)) throw RangeError('The handle passes the base. Raise the attachment or use a smaller handle.')

  const rim = [radius - lip, height - lip, lip], { lean } = body
  // The cavity is the outside moved inward by the wall, down to where its bottom starts.
  const inner = y => outer(y) - wall * stretch(y)
  const outside = [], inside = arc(...rim, HALF, Math.PI - lean, 10)
  if (!bowl) {
    const corner = Math.min(.008, .3 * inner(floor))
    outside.push(...arc(outer(edge) - edge * stretch(edge), edge, edge, -HALF, -lean, 6))
    inside.push(...arc(inner(floor + corner) - corner * stretch(floor), floor + corner, corner, -lean, -HALF, 10, -1))
  } else {
    const steps = Math.min(32, Math.max(12, Math.round(segments / 3)))
    const crown = height - lip - lip * Math.sin(lean), normal = y => [1 / stretch(y), -body.slope(y) / stretch(y)]
    let low = edge
    for (let i = 0; i < 30; i++) low = edge * (1 + normal(low)[1])
    outside.push(...arc(outer(low) - edge * normal(low)[0], edge, edge, -HALF, Math.asin(normal(low)[1]), 6))
    for (const y of spread(body, low, crown, steps)) outside.push([outer(y), y, ...normal(y)])
    // A quarter ellipse closes the cavity. Its flat middle shrinks to nothing as the bowl grows.
    const corner = Math.min(.008, .3 * inner(floor)), mix = (a, b) => a + (b - a) * bowl
    const flat = mix(inner(floor + corner) - corner * stretch(floor + corner), 0)
    const join = mix(floor + corner * (1 + normal(floor)[1]) + wall * normal(floor)[1], .4 * height)
    const [n, m] = normal(join), r = outer(join) - wall * n, y = join - wall * m
    const k = body.slope(join) * (y - floor) / (r - flat), cos = k / (1 - k), sin = Math.sqrt(1 - cos * cos)
    const across = (r - flat) / sin, up = (y - floor) / (1 - cos), end = Math.acos(cos)
    for (const y of spread(body, crown, join, steps)) inside.push([outer(y) - wall * normal(y)[0], y - wall * normal(y)[1], -normal(y)[0], -normal(y)[1]])
    for (let i = 0; i <= 12; i++) {
      const a = end * (1 - i / 12)
      const p = [flat + across * Math.sin(a), floor + up * (1 - Math.cos(a)), -Math.sin(a) / across, Math.cos(a) / up]
      if (p[0] > 1e-6) inside.push(p)
    }
  }
  outside.push(...arc(...rim, -lean, 0, 1), ...arc(...rim, 0, HALF, 9).slice(1))
  inside.push([0, floor, 0, 1])
  return { radius, height, wall, floor, handle, tube, attachment, segments, body, outside, inside, centre, fillet, bend }
}

// The inside radius at a height between the cavity floor and the rim, for the same
// options as the mug. It reads the turned profile, so a drink's surface meets the wall.
export function mugInside(y, options = {}) {
  const { inside, floor, height } = plan(options)
  if (!Number.isFinite(y) || y < floor || y > height) throw RangeError(`Expected a height from ${floor} to ${height}`)
  const i = Math.max(1, inside.findIndex(p => p[1] <= y + 1e-12)), [a, b] = [inside[i - 1], inside[i]]
  return a[1] === b[1] ? a[0] : b[0] + (a[0] - b[0]) * (y - b[1]) / (a[1] - b[1])
}

// Metres, base centre on the origin, +Y up and handle toward +X. The silhouette
// is a straight taper with a round rim, or a round bowl on a small foot. The handle
// is a half circle whose centre lies 2 mm outside the rim, so it reaches
// radius + 2 mm + handle + tube.
export function mug(options = {}) {
  const { glaze = 'creamware', interior = 'creamware' } = options
  const { radius, height, wall, floor, handle, tube, attachment, segments, body, outside, inside, centre, fillet, bend } = plan(options)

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
    const along = Math.min(bends, Math.max(0, i - end)) / bends
    const a = Math.PI * (along - .5) - bend * Math.max(0, 1 - 2 * along), x = Math.cos(a), y = Math.sin(a)
    const part = i < end ? rings[i] : i > end + bends ? rings[last - i] : null
    if (!part) {
      const r = handle + tube * c
      return [[centre + r * x, attachment + r * y, tube * s], [x * c, y * c, s], uv]
    }
    // Follow the arm inward to the wall. The upper arm is level, the lower one may rise.
    const tilt = i < end ? bend : 0, rise = Math.tan(tilt), side = Math.sin(tilt)
    const phi = part.turn ?? (part.depth ? HALF : 0), r = tube + fillet * (1 - Math.cos(phi)), z = r * s
    const tip = centre - (handle + r * c) * side
    let at = tip, h, slope
    for (let n = tilt ? 20 : 1; n >= 0; n--) {
      h = attachment + handle * y + r * c * y + (tip - at) * rise
      slope = body.slope(h)
      if (n) at = (Math.sqrt(body.at(h) ** 2 - z * z) + at * slope * rise) / (1 + slope * rise)
    }
    const outer = body.at(h)
    const off = part.depth ? -.4 * wall : part.neck ? ((tip - at) / Math.cos(tilt) + fillet) / 2 : fillet * (1 - Math.sin(phi))
    const k = Math.sin(phi) / Math.hypot(1, slope), q = Math.cos(phi)
    return [[at + off * Math.cos(tilt), h - off * side, z], [k * at / outer - q * c * side, q * c * y - k * slope, q * s + k * z / outer], uv]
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
