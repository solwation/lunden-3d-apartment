import { Group, Mesh, Vector3 } from 'three'
import { grid, handleGeometry } from './handle.ts'
import { material } from './materials.js'
import { glaze as applyGlaze } from './glaze.js'

const limits = {
  radius: [.03, .06], height: [.06, .16], taper: [0, .012], wall: [.002, .008], floor: [.002, .015],
  bowl: [0, 1], handle: [.014, .029], tube: [.003, .009], attachment: [.025, .12], segments: [24, 256]
}
const HALF = Math.PI / 2, OFFSET = .002
// The round body stands on a foot ring of this height, blended over this width.
const FOOT = .004, BLEND = .003

// Turn [radius, height, normal radius, normal height] about +Y. The seam faces the handle.
export function turn(profile, segments, uvOf) {
  return grid(profile.length - 1, segments, (i, j) => {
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
    // Move one row from the round base to the end of the glaze pool.
    const low = edge * (1 - Math.sin(lean)), stop = low + .004
    outside.push(...arc(outer(low) - edge / stretch(low), edge, edge, -HALF, -lean, 5))
    outside.push([outer(stop), stop, Math.cos(lean), -Math.sin(lean)])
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

// The cavity as [radius, height] from the rim down to the middle of its floor.
export function mugCavity(options = {}) {
  const { inside, floor, height, segments } = plan(options)
  return { floor, rim: height, segments, profile: inside.map(([r, y]) => [r, y]) }
}

// The inside radius at a height between the cavity floor and the rim, for the same
// options as the mug. It reads the turned profile, so a drink's surface meets the wall.
export function mugInside(y, options = {}) {
  return cavityRadius(mugCavity(options), y)
}
export function cavityRadius({ profile, floor, rim }, y) {
  if (!Number.isFinite(y) || y < floor || y > rim) throw RangeError(`Expected a height from ${floor} to ${rim}`)
  const i = Math.max(1, profile.findIndex(p => p[1] <= y + 1e-12)), [a, b] = [profile[i - 1], profile[i]]
  return a[1] === b[1] ? a[0] : b[0] + (a[0] - b[0]) * (y - b[1]) / (a[1] - b[1])
}

// A potter pulls the strap wide under the thumb. Keep the two X
// contacts and the slender grip used by mug-grip.js. The round neck
// continues into the existing wall fillet at either end.
function pulledHandle({ centre, attachment, handle, tube, body, fillet, wall, bend, segments }) {
  // The handle is a half circle. Its lower arm may bend up to a round wall.
  const neck = tube * .78, around = 24
  const geometry = handleGeometry({
    body, tube: neck, around, bends: segments <= 40 ? 32 : 40, fillet, depth: .4 * wall, tilt: [bend, 0],
    path: along => ({ x: centre, y: attachment, radius: handle, angle: Math.PI * (along - .5) - bend * Math.max(0, 1 - 2 * along) })
  })
  const { position: p, normal } = geometry.attributes
  const spread = Math.max(0, Math.min(.34, (tube - .004) / tube))
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i) - centre, y = p.getY(i) - attachment
    if (x <= 0) {
      // Spread the two pads along the wall, keeping each sample at
      // its original distance from the cavity, even on a round cup.
      const z = p.getZ(i), r = Math.hypot(p.getX(i), z)
      const gap = r - body.at(p.getY(i))
      const pad = Math.max(0, Math.min(1, 1 - gap / fillet))
      const flare = Math.max(0, Math.min(.38, .8 * r / (neck + fillet) - 1))
      const side = z * (1 + flare * pad * pad)
      p.setXYZ(i, Math.sqrt(r * r - side * side), p.getY(i), side)
      continue
    }
    const radius = Math.hypot(x, y), c = (radius - handle) / neck, s = p.getZ(i) / neck
    const t = Math.min(1, x / radius * (2 - Math.min(1, spread * 6)))
    const pull = t * t * (2 - t * t)
    const thickness = neck + (tube - neck) * pull
    const width = thickness + tube * spread * pull
    const r = handle + thickness * c * (1 + spread * pull * s * s)
    p.setXYZ(i, centre + x * r / radius, attachment + y * r / radius, width * s)
  }
  // Sample both sides of the UV seam together. Keep the wall normals
  // where the pads enter the cup.
  const row = around + 1, across = new Vector3(), along = new Vector3(), tmp = new Vector3()
  for (let i = 2 * row; i < p.count - 2 * row; i++) {
    const j = i % row, start = i - j
    across.fromBufferAttribute(p, start + (j + 1) % around)
      .sub(tmp.fromBufferAttribute(p, start + (j + around - 1) % around))
    along.fromBufferAttribute(p, i + row).sub(tmp.fromBufferAttribute(p, i - row))
    const n = across.cross(along).normalize()
    normal.setXYZ(i, n.x, n.y, n.z)
  }
  return geometry
}

// Metres, base centre on the origin, +Y up and handle toward +X. The silhouette
// is a straight taper with a round rim, or a round bowl on a small foot. The handle
// is a half circle whose centre lies 2 mm outside the rim, so it reaches
// radius + 2 mm + handle + tube.
export function mug(options = {}) {
  const { glaze = 'creamware', interior = 'creamware' } = options
  const dimensions = plan(options)
  const { radius, height, wall, floor, segments, body, outside, inside } = dimensions

  // A foot ring carries the mug. The middle is raised by a quarter of the floor.
  const ring = outside[0][0], rise = floor / 4, width = .002
  const underside = [[0, rise, 0, -1]]
  for (let i = 0; i <= 8; i++) {
    const a = Math.PI * i / 8
    underside.push([ring - .004 - width * (1 - i / 8), rise * (1 + Math.cos(a)) / 2, -rise * Math.PI / 2 * Math.sin(a) / width, -1])
  }
  underside.push([ring, 0, 0, -1])

  const root = new Group()
  root.name = 'Coffee mug'
  const coat = material(glaze), lining = material(interior)
  const planar = (r, y, u, c, s) => [.5 + r * c / (2 * radius), .5 + r * s / (2 * radius)]
  for (const [name, shape, finish] of [
    // One turn is U 0–1 and the full height is V 0–1, ready for a wrapped decoration.
    ['Body', turn(outside, segments, (r, y, u) => [u, y / height]), coat],
    ['Base', turn(underside, segments, planar), coat],
    ['Handle', pulledHandle(dimensions), coat],
    ['Cavity', turn(inside, segments, (r, y, u) => [u, y / height]), lining]
  ]) {
    applyGlaze(finish, shape, (y, r, up) => {
      if (name === 'Handle') {
        const gap = r - body.at(y)
        return [gap < 0 ? 0 : .68 * Math.min(1, gap / .0006) * Math.exp(-gap / .0018)]
      }
      if (name === 'Base') return [0, y < rise * .3 ? 1 : 0]
      if (y > height - wall / 2) return [-up * up]
      if (name === 'Cavity') return [Math.exp(-((y - floor) / .006)) * Math.min(1, r / (radius * .4))]
      return [Math.exp(-Math.abs(y - .0014) / .0018), y < .00015 ? 1 : 0]
    })
    const mesh = new Mesh(shape, finish)
    mesh.name = name
    root.add(mesh)
  }
  coat.name = 'Exterior ' + glaze
  lining.name = 'Interior ' + interior
  return { root }
}
