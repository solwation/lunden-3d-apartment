import { Box3, BufferAttribute, BufferGeometry, CatmullRomCurve3, Color, DataTexture, DoubleSide, Group, InstancedBufferAttribute, LinearFilter, LinearMipmapLinearFilter, Matrix4, Mesh, MeshPhysicalMaterial, MeshStandardMaterial, Quaternion, RepeatWrapping, Vector3, Vector4 } from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { mesher, rounded, turnedMetal, wire } from './metalwork.js'

// What vehicles on two wheels share: tubes, wheels, tyres, spokes and cables, the nodes that
// turn, and one mesh for hosts that draw many of them. Metres, forward +X, up +Y, the rider's right +Z.

const TAU = 2*Math.PI, { abs, cos, hypot, max, min, sin } = Math
export const clamp = (x, a, b) => min(b, max(a, x))
const sub = (a, b) => a.map((v, i) => v - b[i])
export const along = (a, b, t) => a.map((v, i) => v + (b[i] - v)*t)
export const shift = (a, ...moves) => moves.reduce((p, m) => p.map((v, i) => v + m[i]), a)
const cross = (a, b) => [a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0]]
const unit = a => { const l = hypot(...a) || 1; return a.map(v => v/l) }

// Colour, roughness and metalness. They share one material, so that a part is one draw.
const finishes = {
  steel: [0xc3c7ca, .3, 1], chrome: [0xdcdfe2, .14, 1], alloy: [0xb4b7ba, .42, 1], dark: [0x2a2b2d, .45, .85], chain: [0x8d8a84, .38, 1], pins: [0x55524d, .5, 1],
  zinc: [0xa9aeb1, .55, .9], rubber: [0x1b1b1c, .88, 0], wall: [0x232324, .7, 0], stripe: [0xb9bcb9, .35, 0], plastic: [0x1d1e20, .5, 0], black: [0x131416, .28, 0], grip: [0x202021, .8, 0],
  leather: [0x1e1c1b, .52, 0], tan: [0x8a5330, .55, 0], cable: [0x161718, .45, 0], red: [0xa3120f, .2, 0], amber: [0xd9780f, .25, 0], clear: [0xe9ece9, .15, 0], tape: [0x1f2021, .95, 0], screen: [0x0d1512, .12, 0], enamel: [0xffffff, .32, .05], board: [0x1d5a3c, .5, 0]
}
const names = Object.keys(finishes)
export const cycleFinishes = names

let palette
function finishMap() {
  if (palette) return palette
  const data = new Uint8Array(names.flatMap(n => [255, finishes[n][1]*255, finishes[n][2]*255, 255]))
  palette = new DataTexture(data, names.length, 1)
  palette.needsUpdate = true
  return palette
}

let treads
// Grooves round the tyre and blocks across its shoulders, as a normal map that follows one block.
function treadMap() {
  if (treads) return treads
  const w = 64, h = 128, high = new Float32Array(w*h), data = new Uint8Array(4*w*h)
  const groove = (d, width) => 1 - clamp(1.5 - abs(d)/width, 0, 1)
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
    // The middle of v is the crown.
    const u = i/w, v = (j + .5)/h - .5, side = abs(v), bend = (u + (v > 0 ? .5 : 0) + side*1.6) % 1
    let z = min(groove(side - .025, .008), groove(side - .105, .007))
    if (side > .03 && side < .2) z = min(z, groove(min(bend, 1 - bend), .045))
    if (side >= .2) z = .55
    high[j*w + i] = z
  }
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
    const at = (a, b) => high[clamp(b, 0, h - 1)*w + (a + w)%w], n = unit([(at(i - 1, j) - at(i + 1, j))*1.8, (at(i, j - 1) - at(i, j + 1))*1.8, 1])
    data.set([...n.map(x => 127.5 + 127.5*x), 255], 4*(j*w + i))
  }
  treads = new DataTexture(data, w, h)
  Object.assign(treads, { wrapS: RepeatWrapping, wrapT: RepeatWrapping, magFilter: LinearFilter, minFilter: LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true })
  return treads
}

/** How one side of a wheel is laced: from the hub's flange to the rim, every other spoke the other way. Angles and radii. */
const lacing = (count, hub, rim, phase = 0) => Array.from({ length: count }, (_, i) => {
  const a = TAU*(i + phase)/count, way = i % 2 ? 1 : -1
  return [[hub, a + way*1.15], [rim, a]]
})

let spokes
// One side's spokes seen flat. Alpha is how much of a pixel a spoke covers, so a far wheel fades to a haze.
function spokeMap(hub, rim, reach) {
  if (spokes) return spokes
  const n = 256, data = new Uint8Array(4*n*n), px = 2*reach/n, half = .0013
  const lines = lacing(18, hub, rim).map(ends => ends.map(([r, a]) => [r*cos(a), r*sin(a)])), cover = new Float32Array(n*n)
  for (const [a, b] of lines) {
    const d = sub(b, a), l = d[0]**2 + d[1]**2
    for (let k = 0; k <= 400; k++) {
      const x = a[0] + d[0]*k/400, y = a[1] + d[1]*k/400, i = Math.floor((x + reach)/px), j = Math.floor((y + reach)/px)
      for (const [p, q] of [[i, j], [i + 1, j], [i - 1, j], [i, j + 1], [i, j - 1]]) {
        const u = (p + .5)*px - reach - a[0], v = (q + .5)*px - reach - a[1], t = clamp((u*d[0] + v*d[1])/l, 0, 1)
        cover[q*n + p] = max(cover[q*n + p], clamp((half - hypot(u - t*d[0], v - t*d[1]))/px + .5, 0, 1))
      }
    }
  }
  for (let i = 0; i < n*n; i++) data.set([255, 255, 255, 255*cover[i]], 4*i)
  spokes = new DataTexture(data, n, n)
  Object.assign(spokes, { magFilter: LinearFilter, minFilter: LinearMipmapLinearFilter, generateMipmaps: true, needsUpdate: true })
  return spokes
}

/** The materials of one vehicle. Paint is the host's to tint. `lit` is for lamps that are on. */
export function cycleMaterials(colour, { high = true, wheel, display } = {}) {
  const made = {}
  const make = {
    paint: () => high ? new MeshPhysicalMaterial({ name: 'Paint', color: colour, roughness: .38, clearcoat: .8, clearcoatRoughness: .12, side: DoubleSide }) : new MeshStandardMaterial({ name: 'Paint', color: colour, roughness: .3, metalness: .05, side: DoubleSide }),
    trim: () => new MeshStandardMaterial({ name: 'Trim', vertexColors: true, roughness: 1, metalness: 1, roughnessMap: finishMap(), metalnessMap: finishMap(), side: DoubleSide }),
    tyre: () => new MeshStandardMaterial({ name: 'Tyre', color: finishes.rubber[0], roughness: .88, normalMap: treadMap() }),
    spokes: () => new MeshStandardMaterial({ name: 'Spokes', color: finishes.steel[0], roughness: .35, metalness: .8, map: spokeMap(wheel.flange, wheel.rim, wheel.reach), transparent: true, depthWrite: false, side: DoubleSide }),
    display: () => { const map = display(); return new MeshStandardMaterial({ name: 'Display', color: 0x000000, emissive: 0xffffff, emissiveMap: map, roughness: .12 }) },
    lit: () => new MeshStandardMaterial({ name: 'LampLight', color: 0xfff3dc, emissive: 0xffe6bd, emissiveIntensity: 2.4, roughness: .3 }),
    litRed: () => new MeshStandardMaterial({ name: 'TailLight', color: 0xd01510, emissive: 0xff0a04, emissiveIntensity: 1.1, roughness: .3 })
  }
  return name => made[name] ??= make[name]()
}
const layers = ['paint', 'trim', 'tyre', 'spokes', 'display', 'lit', 'litRed']

/** Points of a smooth line through `points`. */
export const curve = (points, n, closed = false) => new CatmullRomCurve3(points.map(p => new Vector3(...p)), closed, 'centripetal').getPoints(n).map(p => p.toArray())

/**
 * Collects pieces for the parts of a vehicle. `on(part)` chooses where the next ones go. A finish is 'paint', one
 * of cycleFinishes, or the name of a layer with its own material. With `body`, a colour, the paint goes in with the
 * other finishes, which saves a draw.
 */
export function cyclePieces({ body } = {}) {
  const parts = {}
  let now
  const add = (finish, g) => {
    const own = finish === 'paint' && body !== undefined
    if (own) finish = 'enamel'
    const layer = layers.includes(finish) ? finish : 'trim', list = (now[layer] ??= [])
    for (const k of Object.keys(g.attributes)) if (!['position', 'normal', 'uv', layer === 'tyre' && 'tangent'].includes(k)) g.deleteAttribute(k)
    const n = g.attributes.position.count
    if (layer === 'trim') {
      const c = new Color(own ? body : finishes[finish][0]).toArray(), at = (names.indexOf(finish) + .5)/names.length
      g.setAttribute('color', new BufferAttribute(Float32Array.from({ length: 3*n }, (_, i) => c[i % 3]), 3))
      g.setAttribute('uv', new BufferAttribute(Float32Array.from({ length: 2*n }, (_, i) => i % 2 ? .5 : at), 2))
    } else if (!['tyre', 'spokes', 'display'].includes(layer)) g.deleteAttribute('uv')
    list.push(g)
    return g
  }
  const kit = {
    parts, add,
    on(name) { now = parts[name] ??= {}; return kit },
    // Build the leg once, in its ground-contact pose. Only the direction of
    // the folded tip matters, so the leg cannot change length as it swings.
    stand(at, tip, folded, lean, down) {
      const direction = p => new Vector3(...sub(p, at)).normalize()
      const fold = new Quaternion().setFromUnitVectors(direction(tip), direction(folded))
      kit.hinge = { at, fold: fold.toArray(), lean, start: down ? 1 : 0 }
      kit.on('Stand')
      return unit([fold.x, fold.y, fold.z])
    },
    /** A tube along points. The radius is a number, or a list with one for each point. `flat` squeezes it to that share across `up`. */
    tube(finish, points, radius, sides, { caps = false, up, flat = 1 } = {}) {
      const m = mesher(), n = points.length, rows = []
      let side
      points.forEach((p, i) => {
        const d = unit(sub(points[min(n - 1, i + 1)], points[max(0, i - 1)]))
        const ref = up ?? side ?? (abs(d[1]) < .9 ? [0, 1, 0] : [1, 0, 0]), lean = ref[0]*d[0] + ref[1]*d[1] + ref[2]*d[2]
        side = unit(ref.map((v, k) => v - lean*d[k]))
        rows.push([p, d, side])
      })
      const at = Array.isArray(radius) ? k => radius[k] : () => radius
      if (flat === 1) wire(m, rows, at, sides)
      else {
        let last
        rows.forEach(([p, d, a], k) => {
          const b = cross(d, a), r = at(k), ring = Array.from({ length: sides + 1 }, (_, i) => { const t = TAU*(i % sides)/sides; return m.put(p.map((v, j) => v + r*(a[j]*cos(t)*flat + b[j]*sin(t))), a.map((v, j) => v*cos(t) + b[j]*sin(t)*flat)) })
          if (last) m.strip(last, ring)
          last = ring
        })
      }
      if (caps) for (const k of [0, n - 1]) {
        const [p, d, a] = rows[k], b = cross(d, a), s = k ? 1 : -1, r = at(k), out = d.map(v => v*s), middle = m.put(p, out)
        const ring = Array.from({ length: sides }, (_, i) => { const t = TAU*i/sides; return m.put(p.map((v, j) => v + r*(a[j]*cos(t)*flat + b[j]*sin(t))), out) })
        for (let i = 0; i < sides; i++) m.index.push(middle, ...(k ? [ring[i], ring[(i + 1) % sides]] : [ring[(i + 1) % sides], ring[i]]))
      }
      return add(finish, m.geometry())
    },
    /** Corners of [radius, distance along, fillet] turned about `axis` through `at`. */
    spin(finish, corners, segments, at, axis = [0, 0, 1]) {
      return add(finish, turnedMetal(corners, segments).applyQuaternion(new Quaternion().setFromUnitVectors(new Vector3(0, 1, 0), new Vector3(...unit(axis)))).translate(...at))
    },
    /** A box of size [x, y, z], turned about Z and then moved. `taper` narrows its +X end. */
    box(finish, [w, h, d], at, turn = 0, taper = 1) {
      const m = mesher(), c = [[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]].map(([x, y, z]) => { const k = x > 0 ? taper : 1; return [x*w/2, y*h/2*k, z*d/2*k] })
      for (const f of [[4, 5, 6, 7], [1, 0, 3, 2], [5, 1, 2, 6], [0, 4, 7, 3], [7, 6, 2, 3], [0, 1, 5, 4]]) {
        const n = cross(sub(c[f[1]], c[f[0]]), sub(c[f[3]], c[f[0]])), [a, b, e, g] = f.map(i => m.put(c[i], n))
        m.index.push(a, b, e, a, e, g)
      }
      return add(finish, m.geometry().rotateZ(turn).translate(...at))
    },
    /** A bent sheet: a section of [out, z, fillet] carried along [x, y, out x, out y]. */
    sheet(finish, line, section) {
      const m = mesher(), edge = rounded(section, { miss: line.length > 20 ? 6e-5 : 4e-4 }), [a, b] = line, back = a[2]*(b[1] - a[1]) - a[3]*(b[0] - a[0]) > 0
      let last
      for (const [x, y, u, v] of line) {
        const row = edge.map(([out, z, nu, nz]) => m.put([x + u*out, y + v*out, z], [u*nu, v*nu, nz]))
        // A sharp corner is there twice and needs no face between.
        if (last) for (let i = 0; i < row.length - 1; i++) if (hypot(edge[i+1][0] - edge[i][0], edge[i+1][1] - edge[i][1]) > 1e-7) m.index.push(...(back ? [last[i], row[i], last[i+1], last[i+1], row[i], row[i+1]] : [last[i], last[i+1], row[i], last[i+1], row[i+1], row[i]]))
        last = row
      }
      return add(finish, m.geometry())
    },
    /** A flat plate from an outline of [x, y], `thick` from z on. */
    plate(finish, outline, z, thick) {
      if (outline.reduce((sum, p, i) => { const q = outline[(i + 1) % outline.length]; return sum + p[0]*q[1] - q[0]*p[1] }, 0) < 0) outline = outline.toReversed()
      const m = mesher(), n = outline.length, mid = outline.reduce((a, p) => [a[0] + p[0]/n, a[1] + p[1]/n], [0, 0])
      for (const s of [0, 1]) {
        const c = m.put([...mid, z + s*thick], [0, 0, s ? 1 : -1]), ring = outline.map(p => m.put([...p, z + s*thick], [0, 0, s ? 1 : -1]))
        for (let i = 0; i < n; i++) m.index.push(c, ...(s ? [ring[i], ring[(i + 1) % n]] : [ring[(i + 1) % n], ring[i]]))
      }
      outline.forEach((p, i) => {
        const q = outline[(i + 1) % n], out = [q[1] - p[1], p[0] - q[0], 0], [a, b, c, d] = [[...p, z], [...q, z], [...q, z + thick], [...p, z + thick]].map(x => m.put(x, out))
        m.index.push(a, b, c, a, c, d)
      })
      return add(finish, m.geometry())
    },
    /**
     * A block with rounded corners. `frame` puts its own axes in the vehicle. `rows` are [inset, height] of bands from one end to the
     * other, or [inset, height, 1] where the next band goes on smoothly, and may go back down inside. `n` is the steps of a corner.
     */
    block(finish, [w, h, r], rows, frame, n = 1, ends = [true, true]) {
      const m = mesher(), put = (p, q) => m.put(new Vector3(...p).applyMatrix4(frame).toArray(), new Vector3(...q).transformDirection(frame).toArray())
      const line = inset => [0, 1, 2, 3].flatMap(k => Array.from({ length: n + 1 }, (_, i) => {
        const a = TAU/4*(k + i/n), q = max(0, r - inset), sx = k === 0 || k === 3 ? 1 : -1, sy = k < 2 ? 1 : -1
        return [sx*(w/2 - inset - q) + q*cos(a), sy*(h/2 - inset - q) + q*sin(a), cos(a), sin(a)]
      }))
      const slope = i => { const a = rows[i], b = rows[i + 1]; return unit([b[1] - a[1], b[0] - a[0]]) }, count = 4*(n + 1)
      for (const [k, s] of [[0, -1], [rows.length - 1, 1]]) if (ends[s > 0 ? 1 : 0]) {
        const ring = line(rows[k][0]).map(([x, y]) => put([x, y, rows[k][1]], [0, 0, s]))
        for (let i = 1; i < count - 1; i++) m.index.push(ring[0], ...(s > 0 ? [ring[i], ring[i + 1]] : [ring[i + 1], ring[i]]))
      }
      for (let i = 0; i < rows.length - 1; i++) {
        const normal = k => unit([0, 1].map(j => slope(i)[j] + (rows[k][2] && k > 0 && k < rows.length - 1 ? slope(k === i ? i - 1 : i + 1)[j] : 0)))
        const [a, b] = [i, i + 1].map(k => { const [o, z] = normal(k); return line(rows[k][0]).map(([x, y, u, v]) => put([x, y, rows[k][1]], [u*o, v*o, z])) })
        for (let j = 0; j < count; j++) { const k = (j + 1) % count; m.index.push(a[j], a[k], b[k], a[j], b[k], b[j]) }
      }
      return add(finish, m.geometry())
    }
  }
  return kit
}

/** A tyre close up. The crown carries the tread. The walls are plain, with a reflecting stripe unless `stripe` is false. */
export function rubber(kit, at, { radius, tyre, segs, stripe = true }) {
  const half = tyre/2, middle = radius - half
  const round = (from, to, n) => Array.from({ length: n + 1 }, (_, i) => { const a = from + (to - from)*i/n; return [middle + half*cos(a), half*sin(a)] })
  const crown = mesher(), row = round(-1.25, 1.25, 10), turns = Math.round(50*TAU*radius)
  let last
  for (let k = 0; k <= segs; k++) {
    const a = TAU*(k % segs)/segs, now = row.map(([r, z]) => crown.put([r*cos(a), r*sin(a), z], [(r - middle)*cos(a), (r - middle)*sin(a), z]))
    if (last) crown.strip(now, last)
    last = now
  }
  const g = crown.geometry(), uv = g.attributes.uv
  for (let i = 0; i < uv.count; i++) uv.setXY(i, turns*Math.floor(i/row.length)/segs, (i % row.length)/(row.length - 1))
  // Files with a normal map need tangents: along u round the wheel, with the sign that makes v the other axis.
  const { position: p, normal: n } = g.attributes, next = row.length, tangent = new Float32Array(4*p.count)
  for (let i = 0; i < p.count; i++) {
    const a = TAU*Math.floor(i/next)/segs, t = [-sin(a), cos(a), 0], j = i % next === next - 1 ? i - 1 : i, v = cross([n.getX(i), n.getY(i), n.getZ(i)], t)
    tangent.set([...t, v[0]*(p.getX(j + 1) - p.getX(j)) + v[1]*(p.getY(j + 1) - p.getY(j)) + v[2]*(p.getZ(j + 1) - p.getZ(j)) < 0 ? -1 : 1], 4*i)
  }
  g.setAttribute('tangent', new BufferAttribute(tangent, 4))
  kit.add('tyre', g.translate(...at))
  for (const s of [-1, 1]) for (const [finish, a, b, n] of [['wall', 1.25, 1.62, 2], [stripe ? 'stripe' : 'wall', 1.62, 1.86, 1], ['wall', 1.86, 2.5, 3]]) {
    const wall = mesher(), line = round(s*a, s*b, n)
    let before
    for (let k = 0; k <= segs; k++) {
      const t = TAU*(k % segs)/segs, now = line.map(([r, z]) => wall.put([r*cos(t), r*sin(t), z], [(r - middle)*cos(t), (r - middle)*sin(t), z]))
      if (before) s > 0 ? wall.strip(now, before) : wall.strip(before, now)
      before = now
    }
    kit.add(finish, wall.geometry().translate(...at))
  }
}

/**
 * A wheel about `at`, for the chosen part. `radius` is the outside of the tyre, `tyre` its height and width and `rim` the
 * finish of the rim. `hub` is [flange radius, half the distance between the flanges]. Spokes are wires close up and a picture farther away.
 */
export function wheel(kit, at, { radius = .35, tyre = .04, rim = 'alloy', hub = [.022, .029], level }) {
  const high = level === 'high', segs = { high: 72, low: 24, far: 12 }[level], half = tyre/2, middle = radius - half, seat = middle - half*.72
  const sizes = { flange: .024, rim: seat - .008, reach: seat + .012 }
  const ring = (finish, corners) => kit.spin(finish, corners, segs, at)
  if (high) {
    rubber(kit, at, { radius, tyre, segs })
    ring(rim, [[seat + .006, -.0125], [seat - .004, -.0125, .002], [seat - .018, -.006, .003], [seat - .018, .006, .003], [seat - .004, .0125, .002], [seat + .006, .0125]])
    const wires = mesher()
    for (const s of [-1, 1]) for (const [[r, a], [q, b]] of lacing(18, hub[0], seat - .016, s*.25)) {
      const p = [r*cos(a), r*sin(a), s*hub[1]], e = [q*cos(b), q*sin(b), s*.002], d = unit(sub(e, p))
      wire(wires, [[p, d, unit(cross(d, [0, 0, 1]))], [e, d, unit(cross(d, [0, 0, 1]))]], .00105, 3)
    }
    kit.add('steel', wires.geometry().translate(...at))
  } else {
    const wide = half*1.02
    kit.add('rubber', lathe(level === 'low' ? [[seat, -wide*.72], [middle + half*.3, -wide], [radius, 0], [middle + half*.3, wide], [seat, wide*.72]] : [[seat, -wide*.9], [radius, 0], [seat, wide*.9]], segs).translate(...at))
    kit.add(rim, lathe(level === 'low' ? [[seat + .003, .0125], [seat - .017, 0], [seat + .003, -.0125]] : [[seat + .004, .012], [seat - .017, 0], [seat + .004, -.012]], segs).translate(...at))
    for (const s of [-1, 1]) {
      const m = mesher(), n = level === 'low' ? 8 : 4, R = sizes.reach, outer = [], inner = [], uv = []
      for (let k = 0; k <= n; k++) {
        const a = TAU*(k % n)/n + TAU*(level === 'low' ? 0 : .125), wide = level === 'low' ? .945/cos(TAU/2/n) : Math.SQRT2
        for (const [list, r, z] of [[inner, level === 'low' ? hub[0]*.8 : 0, hub[1]], [outer, R*wide, .001]]) { list.push(m.put([r*cos(a), r*sin(a), s*z], [cos(a)*.1, sin(a)*.1, s])); uv.push(.5 + r*cos(a + s*.087)/2/R, .5 + r*sin(a + s*.087)/2/R) }
      }
      s > 0 ? m.strip(outer, inner) : m.strip(inner, outer)
      const g = m.geometry()
      g.setAttribute('uv', new BufferAttribute(Float32Array.from(uv), 2))
      kit.add('spokes', g.translate(...at))
    }
  }
  return sizes
}

/** A ring from a few [radius, z] with normals averaged along the profile, for the light levels. */
export function lathe(profile, segs) {
  const m = mesher(), n = profile.length, normals = profile.map((p, i) => { const [a, b] = [profile[max(0, i - 1)], profile[min(n - 1, i + 1)]]; return unit([b[1] - a[1], a[0] - b[0]]) })
  let last
  for (let k = 0; k <= segs; k++) {
    const a = TAU*(k % segs)/segs, row = profile.map(([r, z], i) => m.put([r*cos(a), r*sin(a), z], [normals[i][0]*cos(a), normals[i][0]*sin(a), normals[i][1]]))
    if (last) m.strip(row, last)
    last = row
  }
  return m.geometry()
}

// Part numbers in the merged mesh. A steered part also turns with the handlebar.
const numbers = { WheelRack: [0, 0], Frame: [0, 0], Stand: [0, 0], Steering: [0, 1], RearWheel: [1, 0], FrontWheel: [2, 1], Crank: [3, 0], PedalLeft: [4, 0], PedalRight: [5, 0], Hatch: [0, 1] }

/**
 * Nodes with the pieces of a kit. `pivots` holds the centres [x, y] of rear, front, crank, left and right pedal at rest, and
 * steer: { at: [x, y], axis: [x, y] }, and hatch [x, y, z] where a lid on the stem has its hinge. Returns root and turn({ wheel, crank, steer }) in radians about +Z, +Z and the steering axis.
 */
export function cycleModel(name, parts, pivots, material) {
  const root = new Group(), nodes = {}, tilt = Math.atan2(-pivots.steer.axis[0], pivots.steer.axis[1])
  root.name = name
  const node = (name, parent, x, y, turn = 0, z = 0) => { const g = new Group(); g.name = name; g.position.set(x, y, z); g.rotation.z = turn; parent.add(g); return nodes[name] = g }
  node('Frame', root, 0, 0)
  if (parts.WheelRack) node('WheelRack', root, 0, 0)
  if (pivots.stand) {
    const { at: [x, y, z], fold, lean, start } = pivots.stand
    node('Stand', root, x, y, 0, z).userData = { fold, lean, start }
  }
  node('SteeringAxis', root, ...pivots.steer.at, tilt)
  node('Steering', nodes.SteeringAxis, 0, 0)
  const spot = ([x, y]) => new Vector3(x - pivots.steer.at[0], y - pivots.steer.at[1], 0).applyAxisAngle(new Vector3(0, 0, 1), -tilt), hub = spot(pivots.front), hinge = pivots.hatch && spot(pivots.hatch)
  node('FrontWheel', nodes.Steering, hub.x, hub.y)
  if (hinge) node('Hatch', nodes.Steering, hinge.x, hinge.y, 0, pivots.hatch[2])
  node('RearWheel', root, ...pivots.rear)
  if (pivots.crank) {
    node('Crank', root, ...pivots.crank)
    for (const [name, p] of [['PedalLeft', pivots.left], ['PedalRight', pivots.right]]) node(name, nodes.Crank, p[0] - pivots.crank[0], p[1] - pivots.crank[1])
  }
  root.updateMatrixWorld(true)
  for (const [name, pieces] of Object.entries(parts)) for (const layer of layers) if (pieces[layer]) {
    const g = mergeGeometries(pieces[layer].map(x => x.clone())).applyMatrix4(new Matrix4().copy(nodes[name].matrixWorld).invert())
    const mesh = new Mesh(g, material(layer))
    mesh.name = name + '-' + mesh.material.name
    mesh.castShadow = layer !== 'spokes'
    nodes[name].add(mesh)
  }
  if (nodes.Stand && !pivots.stand.start) nodes.Stand.quaternion.fromArray(pivots.stand.fold)
  return { root, nodes, turn: pose => poseCycle(root, pose) }
}

/** Settle the two tyres and, when down, the foot on one plane. Work in the
 * parent's coordinates so a host can still move or tilt the whole scene. */
export function onGround(root) {
  const leg = root.getObjectByName('Stand'), rack = root.getObjectByName('WheelRack')
  // Start from the hinge each time, never from the previous correction.
  // The frame only starts to lean in the last quarter of the swing.
  const hinge = leg?.userData
  const load = hinge?.lean ? Math.max(0, 1 - 4*Math.acos(Math.min(1, Math.abs(leg.quaternion.w)))/Math.acos(hinge.fold[3])) : 0
  root.rotation.x = load ? -hinge.lean : 0
  if (load > 0 && load < 1) {
    // Interpolate toward the actual parked angle for *this* turn. Otherwise
    // the frame can jump sideways exactly when the foot finishes lowering.
    const swung = leg.quaternion.clone()
    leg.quaternion.identity()
    settle(root, true)
    leg.quaternion.copy(swung)
    root.rotation.x *= load
  }
  settle(root, load === 1)
  if (rack) {
    // The holder is bolted to the ground, independent of the frame.
    rack.quaternion.copy(root.quaternion).invert()
    rack.position.set(0, -root.position.y, 0).applyQuaternion(rack.quaternion)
  }
}

function settle(root, down) {
  root.position.y = root.rotation.z = 0
  const local = root.parent && new Matrix4(), matrix = new Matrix4()
  const box = new Box3(), at = new Vector3(), rear = new Vector3(), front = new Vector3(), foot = new Vector3()
  for (let pass = 0; pass < 6; pass++) {
    root.updateWorldMatrix(true, true)
    if (local) local.copy(root.parent.matrixWorld).invert()
    rear.y = front.y = foot.y = Infinity
    root.traverse(mesh => {
      // The clear corners of the spoke cards do not touch the road.
      if (!mesh.isMesh || /Spokes$/.test(mesh.name)) return
      const part = mesh.parent.name
      const point = part === 'RearWheel' ? rear : part === 'FrontWheel' ? front : part === 'Stand' ? foot : null
      if (!point) return
      const { geometry } = mesh, { position } = geometry.attributes
      const world = local ? matrix.multiplyMatrices(local, mesh.matrixWorld) : mesh.matrixWorld
      if (!geometry.boundingBox) geometry.computeBoundingBox()
      if (box.copy(geometry.boundingBox).applyMatrix4(world).min.y >= point.y) return
      for (let i = 0; i < position.count; i++) {
        at.fromBufferAttribute(position, i).applyMatrix4(world)
        if (at.y < point.y) point.copy(at)
      }
    })
    // Pitch about the rear tyre, then lean about the line between tyres.
    // The next pass picks up a different patch of tread if the contact moved.
    const slope = (front.y - rear.y)/(front.x - rear.x)
    const gap = foot.y - rear.y - slope*(foot.x - rear.x)
    const supported = down || gap < 0
    if (pass === 5 || (Math.abs(front.y - rear.y) < .00001 && (!supported || Math.abs(gap) < .0004))) break
    root.rotation.z -= Math.atan(slope)
    if (supported) root.rotation.x += Math.atan(gap/(foot.z - rear.z))
  }
  const low = Math.min(rear.y, front.y, foot.y)
  if (Math.abs(low) > 1e-6) root.position.y = -low
}

/** Turns the named nodes of a built or reloaded model. The pedals stay level. Stand runs from folded (0) to down (1). */
export function poseCycle(root, { wheel, crank, steer, stand }) {
  if (stand !== undefined && !(Number.isFinite(stand) && stand >= 0 && stand <= 1)) throw RangeError('Check stand')
  const set = (names, axis, angle) => { if (angle !== undefined) for (const name of names) { const node = root.getObjectByName(name); if (node) node.rotation.set(0, axis === 'y' ? angle : 0, axis === 'z' ? angle : 0) } }
  set(['RearWheel', 'FrontWheel'], 'z', wheel)
  set(['Steering'], 'y', steer)
  set(['Crank'], 'z', crank)
  set(['PedalLeft', 'PedalRight'], 'z', crank === undefined ? undefined : -crank)
  const leg = root.getObjectByName('Stand'), vehicle = root.getObjectByName('RearWheel')?.parent
  if (stand !== undefined && leg?.userData.fold) {
    leg.quaternion.identity().slerp(new Quaternion().fromArray(leg.userData.fold), 1 - stand)
  }
  // With the wheels rolling the host supplies the road transform, as for a fleet.
  const parked = wheel === undefined ? steer !== undefined : vehicle?.rotation.x !== 0
  if (vehicle && (stand !== undefined || parked)) onGround(vehicle)
}

/** The same pieces as one geometry for each layer, for instancing. The attribute `cyclePart` says what each vertex turns with. */
export function cycleGeometries(parts, stand) {
  // Fleet instances keep their chosen pose in the existing frame draw.
  let folded
  if (stand && !stand.start) {
    const at = new Vector3(...stand.at)
    folded = new Matrix4().makeRotationFromQuaternion(new Quaternion().fromArray(stand.fold))
    folded.setPosition(at.sub(at.clone().applyMatrix4(folded)))
  }
  const out = {}
  for (const layer of layers) {
    const list = Object.entries(parts).flatMap(([name, pieces]) => (pieces[layer] ?? []).map(g => {
      const own = g.clone(), n = own.attributes.position.count
      if (name === 'Stand' && folded) own.applyMatrix4(folded)
      own.setAttribute('cyclePart', new BufferAttribute(Float32Array.from({ length: 2*n }, (_, i) => numbers[name][i % 2]), 2))
      return own
    }))
    if (list.length) out[layer] = mergeGeometries(list)
  }
  return out
}

/** Those geometries with their materials, one draw each. */
export const cycleLayers = (parts, material, stand) => Object.entries(cycleGeometries(parts, stand)).map(([name, geometry]) => ({ name, geometry, material: material(name) }))

/** Fills in the defaults. Each option has to be one of its choices, inside its limits, or for `colour` a name or #rrggbb. */
export function cycleOptions(options, { defaults, choices, limits, colours }) {
  for (const [key, value] of Object.entries(options)) {
    if (!Object.hasOwn(defaults, key)) throw RangeError('Unknown option ' + key)
    const ok = key === 'colour' ? Object.hasOwn(colours, value) || /^#[0-9a-f]{6}$/i.test(value) : limits[key] ? Number.isFinite(value) && value >= limits[key][0] && value <= limits[key][1] : choices[key].includes(value)
    if (!ok) throw RangeError('Check ' + key)
  }
  return { ...defaults, ...options }
}

/** Where a vertex at `p` goes, given its cyclePart and the three angles. The shader below does the same. */
export function cyclePoint(p, [part, steered], pivots, { wheel = 0, crank = 0, steer = 0 }) {
  const spin = ([x, y], [cx, cy], a) => [cx + (x - cx)*cos(a) - (y - cy)*sin(a), cy + (x - cx)*sin(a) + (y - cy)*cos(a)]
  let [x, y, z] = p
  if (part === 1) [x, y] = spin([x, y], pivots.rear, wheel)
  else if (part === 2) [x, y] = spin([x, y], pivots.front, wheel)
  else if (part === 3) [x, y] = spin([x, y], pivots.crank, crank)
  else if (part > 3) { const c = part === 4 ? pivots.left : pivots.right, to = spin(c, pivots.crank, crank); x += to[0] - c[0]; y += to[1] - c[1] }
  if (steered) {
    const { at, axis } = pivots.steer, d = [x - at[0], y - at[1], z], k = [...axis, 0], c = cos(steer), s = sin(steer), q = cross(k, d), l = (d[0]*k[0] + d[1]*k[1])*(1 - c)
    ;[x, y, z] = d.map((v, i) => v*c + q[i]*s + k[i]*l + (i < 2 ? at[i] : 0))
  }
  return [x, y, z]
}

/**
 * Lets a material turn the parts of cycleGeometries in the vertex shader, without another draw. Returns the uniform, whose
 * value holds wheel, crank and steer. With `instanced` each instance takes its own three from cycleTurns instead.
 */
export function turnCycle(material, pivots, { instanced = false } = {}) {
  const uniform = { value: new Vector4() }, before = material.onBeforeCompile, v2 = p => `vec2(${(p ?? [0, 0]).map(x => x.toFixed(5)).join(',')})`
  material.onBeforeCompile = (shader, renderer) => {
    before?.call(material, shader, renderer)
    if (!instanced) shader.uniforms.cycleNow = uniform
    shader.vertexShader = `attribute vec2 cyclePart;
${instanced ? 'attribute vec3 cycleTurn;' : 'uniform vec4 cycleNow;'}
vec2 cycleSpin(vec2 p, float a) { float s = sin(a), c = cos(a); return vec2(p.x*c - p.y*s, p.x*s + p.y*c); }
vec3 cyclePose(vec3 p, float w) {
  vec3 now = ${instanced ? 'cycleTurn' : 'cycleNow.xyz'};
  vec2 hub = ${v2(pivots.crank)};
  if (cyclePart.x > 3.5) { vec2 arm = (cyclePart.x < 4.5 ? ${v2(pivots.left)} : ${v2(pivots.right)}) - hub; p.xy += w*(cycleSpin(arm, now.y) - arm); }
  else if (cyclePart.x > .5) { vec2 c = w*(cyclePart.x < 1.5 ? ${v2(pivots.rear)} : cyclePart.x < 2.5 ? ${v2(pivots.front)} : hub); p.xy = c + cycleSpin(p.xy - c, cyclePart.x < 2.5 ? now.x : now.y); }
  if (cyclePart.y > .5) { vec3 k = vec3(${v2(pivots.steer.axis)}, 0.), o = w*vec3(${v2(pivots.steer.at)}, 0.), d = p - o; float c = cos(now.z); p = o + d*c + cross(k, d)*sin(now.z) + k*dot(k, d)*(1. - c); }
  return p;
}
` + shader.vertexShader.replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\n  objectNormal = cyclePose(objectNormal, 0.);\n  #ifdef USE_TANGENT\n  objectTangent = cyclePose(objectTangent, 0.);\n  #endif').replace('#include <begin_vertex>', '#include <begin_vertex>\n  transformed = cyclePose(transformed, 1.);')
  }
  const key = JSON.stringify([pivots, instanced]), old = material.customProgramCacheKey.bind(material)
  material.customProgramCacheKey = () => old() + key
  return uniform
}

/** Gives every instance of `meshes` its own wheel, crank and steer, in one shared attribute that the host writes to. */
export function cycleTurns(meshes) {
  const turns = new InstancedBufferAttribute(new Float32Array(3*meshes[0].count), 3)
  for (const mesh of meshes) mesh.geometry.setAttribute('cycleTurn', turns)
  return turns
}
