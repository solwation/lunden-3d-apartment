import { BufferAttribute, Color, DataTexture, Group, Matrix4, Mesh, MeshStandardMaterial, Quaternion, RepeatWrapping, LinearFilter, LinearMipmapLinearFilter, ShapeUtils, Vector2, Vector3 } from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { mesher, rounded, turnedMetal, whole } from './metalwork.js'

// Injection-moulded plastic: shells from an outline with soft edges, a seam where two halves meet, screw holes and
// panels. Every finish shares one material, so what moves together is one draw. Millimetres in, metres out.

const { PI, abs, cos, hypot, max, min, sin } = Math, TAU = 2*PI, MM = .001
// Roughness and metalness. The colour lies on the vertices.
const finishes = { gloss: [.36, 0], satin: [.47, 0], grained: [.66, 0], rubber: [.82, 0], soft: [.6, 0], foam: [.97, 0], web: [.9, 0], hole: [.9, 0], steel: [.3, 1], dark: [.42, .85] }
const names = Object.keys(finishes), textured = new Set(['grained', 'rubber', 'foam', 'web'])

const palettes = {}
let grain
// The full level has its grain on the first set of coordinates and its finishes on the second. The light one has only finishes.
function finishMap(full) {
  const channel = full ? 1 : 0
  if (palettes[channel]) return palettes[channel]
  const palette = palettes[channel] = new DataTexture(new Uint8Array(names.flatMap(n => [255, finishes[n][0]*255, finishes[n][1]*255, 255])), names.length, 1)
  palette.channel = channel
  palette.needsUpdate = true
  return palette
}
// The fine pimples of a grained mould, 18 mm a side, and closer on foam and webbing. A glossy part keeps to one flat point of it.
const GRAIN = 64
function grainMap() {
  if (grain) return grain
  const high = new Float32Array(GRAIN*GRAIN), data = new Uint8Array(4*GRAIN*GRAIN)
  const at = (x, y) => (x + GRAIN) % GRAIN + (y + GRAIN) % GRAIN*GRAIN
  let seed = 7
  const random = () => (seed = Math.imul(seed, 1664525) + 1013904223 >>> 0)/4294967296
  for (let i = 0; i < 620; i++) {
    const x = random()*GRAIN, y = random()*GRAIN, r = 1.1 + random()*.9, h = .5 + .5*random()
    for (let b = -2; b <= 2; b++) for (let a = -2; a <= 2; a++) { const px = Math.floor(x) + a, py = Math.floor(y) + b, d = hypot(px + .5 - x, py + .5 - y)/r; if (d < 1) high[at(px, py)] = max(high[at(px, py)], h*(1 - d*d)) }
  }
  for (let y = 0; y < GRAIN; y++) for (let x = 0; x < GRAIN; x++) {
    const flat = x < 2 && y < 2, n = flat ? [0, 0, 1] : [(high[at(x - 1, y)] - high[at(x + 1, y)])*.42, (high[at(x, y - 1)] - high[at(x, y + 1)])*.42, 1], l = hypot(...n)
    data.set([...n.map(v => 127.5 + 127.5*v/l), 255], 4*at(x, y))
  }
  grain = new DataTexture(data, GRAIN, GRAIN)
  Object.assign(grain, { wrapS: RepeatWrapping, wrapT: RepeatWrapping, magFilter: LinearFilter, minFilter: LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true })
  return grain
}

/** The one material of a moulded model. */
export const mouldedMaterial = full => new MeshStandardMaterial({ name: 'Plastic', vertexColors: true, roughness: 1, metalness: 1, roughnessMap: finishMap(full), metalnessMap: finishMap(full), ...(full ? { normalMap: grainMap() } : {}) })

export const toyColours = { orange: 0xf26a12, blue: 0x1672d8, yellow: 0xf7c212, red: 0xc8201c, green: 0x3aa635, teal: 0x0f9a96, purple: 0x6a3fb0, pink: 0xe8609a, white: 0xeceae4, grey: 0x8d9296, black: 0x24272b }
/** Options by a spec of [default, rule]. Unknown names and values are refused. */
export const choose = (spec, o) => {
  const unknown = Object.keys(o).find(k => !Object.hasOwn(spec, k))
  if (unknown) throw RangeError('Unknown option: ' + unknown)
  return Object.fromEntries(Object.entries(spec).map(([k, [fallback, rule]]) => {
    const v = o[k] ?? fallback
    const good = rule === 'colour' ? Object.hasOwn(toyColours, v) || /^#[\da-f]{6}$/i.test(v) : rule.min === undefined ? rule.includes(v) : Number.isFinite(v) && v >= rule.min && v <= rule.max && (!rule.whole || Number.isInteger(v))
    if (!good) throw RangeError(`Invalid ${k}: ${v}`)
    return [k, v]
  }))
}
export const tint = v => toyColours[v] ?? v

const basis = (a, b, c) => new Matrix4().makeBasis(new Vector3(...a), new Vector3(...b), new Vector3(...c))
/** Frames for an outline of [across, up]: seen from the side with +Z across, from the front, and from above with +Z up. */
export const frames = { side: basis([0, 0, 1], [0, 1, 0], [-1, 0, 0]), front: basis([1, 0, 0], [0, 1, 0], [0, 0, 1]), top: basis([1, 0, 0], [0, 0, 1], [0, -1, 0]) }

/**
 * Collects pieces for the parts of a model. `on(name)` chooses where the next ones go. `full` is the near level.
 * A finish is one of the names above, with a colour.
 */
export function mouldKit({ full }) {
  const parts = {}, miss = full ? .05 : .7
  let now
  function add(finish, colour, g, shade) {
    for (const k of Object.keys(g.attributes)) if (!['position', 'normal'].includes(k)) g.deleteAttribute(k)
    const { position: p, normal: q } = g.attributes, n = p.count, c = new Color(colour).toArray(), at = (names.indexOf(finish) + .5)/names.length
    if (at < 0) throw RangeError('Unknown finish: ' + finish)
    g.setAttribute('color', new BufferAttribute(Float32Array.from({ length: 3*n }, (_, i) => c[i % 3]*(shade?.[i/3 | 0] ?? 1)), 3))
    const uv = new Float32Array(2*n).fill(1/GRAIN)
    // The grain is laid from the side that each face looks to most. Files with a normal map need its tangents too.
    if (full) {
      const k = finish === 'foam' ? 1/.011 : finish === 'web' ? 1/.013 : 1/.018, tangent = new Float32Array(4*n), t = new Vector3(), up = new Vector3(), out = new Vector3()
      for (let i = 0; i < n; i++) {
        out.fromBufferAttribute(q, i)
        const [x, y, z] = [abs(out.x), abs(out.y), abs(out.z)], side = x >= y && x >= z, top = !side && y >= z
        if (textured.has(finish)) uv.set([(side ? p.getZ(i) : p.getX(i))*k, (top ? p.getZ(i) : p.getY(i))*k], 2*i)
        t.set(side ? 0 : 1, 0, side ? 1 : 0).addScaledVector(out, -(side ? out.z : out.x)).normalize()
        up.set(0, top ? 0 : 1, top ? 1 : 0)
        tangent.set([t.x, t.y, t.z, out.clone().cross(t).dot(up) < 0 ? -1 : 1], 4*i)
      }
      g.setAttribute('uv', new BufferAttribute(uv, 2))
      g.setAttribute('tangent', new BufferAttribute(tangent, 4))
    }
    g.setAttribute(full ? 'uv1' : 'uv', new BufferAttribute(Float32Array.from({ length: 2*n }, (_, i) => i % 2 ? .5 : at), 2))
    now.push(g)
    return g
  }
  // `over` is how far the edge will be rounded over the face. An outward corner needs at least that fillet, or the face inside it would cross itself.
  const line = (outline, hole, over = 0) => {
    const area = outline.reduce((s, p, i) => { const q = outline[(i + 1) % outline.length]; return s + p[0]*q[1] - q[0]*p[1] }, 0)
    const way = area > 0 === !hole ? outline : outline.toReversed(), k = way.length
    const round = over < .6 ? way : way.map(([x, y, f = 0], i) => { const [a, b] = [way[(i + k - 1) % k], way[(i + 1) % k]]; return [x, y, (x - a[0])*(b[1] - y) - (y - a[1])*(b[0] - x) > 0 ? max(f, over + .3) : f] })
    const points = rounded(round, { closed: true, miss, tiny: miss })
    // The path may close on a point that it has already.
    const [a, b] = [points[0], points.at(-1)]
    if (hypot(a[0] - b[0], a[1] - b[1]) < 1e-7 && a[2]*b[2] + a[3]*b[3] > 1 - 1e-6) points.pop()
    const n = points.length
    return points.map((p, i) => {
      const twin = [points[(i + 1) % n], points[(i + n - 1) % n]].find(q => hypot(q[0] - p[0], q[1] - p[1]) < 1e-7)
      const k = twin ? 1/max(.3, 1 + p[2]*twin[2] + p[3]*twin[3]) : 1
      return { p, out: twin ? [(p[2] + twin[2])*k, (p[3] + twin[3])*k] : [p[2], p[3]], twin: twin === points[(i + n - 1) % n] && n > 1 && !!twin }
    })
  }
  const kit = {
    parts, full, add,
    on(name) { now = parts[name] ??= []; return kit },
    /**
     * A shell from an outline of [across, up, fillet], `half` thick to either side of `at`. `edge` is how far its edge is
     * rounded [over the face, over the side]. `seam` marks where two halves meet. `holes` go through and
     * `pits` are { outline, depth, side }, seen on that side only. `tone` darkens the
     * floor of a pit, and a `fine` one is left out from the light level.
     */
    shell(finish, colour, outline, { at = 0, half, edge = [1.5, 1.5], seam = false, holes = [], pits = [], frame = frames.side, steps = full ? 4 : 1, rim = .5, tone = .3 }) {
      const m = mesher(), shade = [], flip = frame === frames.side ? -1 : 1
      const put = (a, b, c, u, v, w, s = 1) => { shade.push(s); return m.put(new Vector3(a*MM, b*MM, (c + at*flip)*MM).applyMatrix4(frame).toArray(), new Vector3(u, v, w).transformDirection(frame).toArray()) }
      const walls = (points, rows) => {
        let last
        for (const [out, c, a, w, s] of rows) {
          const row = [...points, points[0]].map(({ p, out: o }) => put(p[0] + o[0]*out, p[1] + o[1]*out, c, p[2]*a, p[3]*a, w, s))
          if (last && last.c !== undefined && !(abs(last.c - c) < 1e-9 && abs(last.out - out) < 1e-9)) m.strip(last.row, row)
          last = { row, c, out }
        }
      }
      // From the lower face to the upper one: two rounded edges with a wall between.
      const section = ([over, down], notch) => {
        const turn = (s, back) => Array.from({ length: steps + 1 }, (_, i) => {
          const t = PI/2*(back ? steps - i : i)/steps, n = over && down ? [sin(t)*down, cos(t)*over] : [1, 0], l = hypot(...n)
          return [-over*(1 - sin(t)), s*(half - down*(1 - cos(t))), n[0]/l, s*n[1]/l]
        })
        const mid = notch ? [[0, -.35, 1, 0], [0, -.35, .7, .7, .7], [-.45, 0, .7, .7, .35], [-.45, 0, .7, -.7, .35], [0, .35, .7, -.7, .7], [0, .35, 1, 0]] : []
        return [...turn(-1), ...mid, ...turn(1, true)]
      }
      const loop = (points, out) => points.filter(q => !q.twin).map(({ p, out: o }) => [p[0] + o[0]*out, p[1] + o[1]*out])
      const face = (loops, c, w, s) => {
        const [contour, ...inner] = loops.map(l => l.map(p => new Vector2(...p))), all = [contour, ...inner].flat(), ids = all.map(p => put(p.x, p.y, c, 0, 0, w, s))
        for (const t of ShapeUtils.triangulateShape(contour, inner)) {
          const [a, b, e] = t, turned = (all[b].x - all[a].x)*(all[e].y - all[a].y) - (all[b].y - all[a].y)*(all[e].x - all[a].x) > 0
          m.index.push(...(turned === w > 0 ? [a, b, e] : [a, e, b]).map(i => ids[i]))
        }
      }
      const body = line(outline, false, edge[0]), through = holes.map(h => line(h, true)), lip = full ? rim : 0
      walls(body, section(edge, seam && full))
      for (const h of through) walls(h, section([lip, lip], seam && full))
      const cut = [[], []]
      if (full) for (const { outline: o, depth, side, tone: dark = tone } of pits) {
        const points = line(o, true), s = side*flip, top = half*s, floor = top - depth*s
        cut[s > 0 ? 1 : 0].push(loop(points, -lip))
        const rows = [[-lip, top, .7, .7*s, 1], [0, top - lip*s, 1, .2*s, .8], [0, floor, 1, 0, dark]]
        walls(points, s > 0 ? rows.toReversed() : rows)
        face([loop(line(o), 0)], floor, s, dark)
      }
      // Far away a pit is a dark patch on the face, without walls.
      else for (const { outline: o, side, tone: dark = tone, fine } of pits) if (!fine) { const s = side*flip; face([loop(line(o), 0)], (half + .35)*s, s, dark) }
      for (const [i, w] of [[0, -1], [1, 1]]) face([loop(body, -edge[0]), ...through.map(h => loop(h, -lip)), ...cut[i]], half*w, w)
      return add(finish, colour, m.geometry(), shade)
    },
    /** Corners of [radius, distance along, fillet] turned about `axis` through `at`. */
    turned(finish, colour, corners, at, { axis = [0, 0, 1], sides, turn = 0 } = {}) {
      const g = turnedMetal(corners, sides ?? (full ? 40 : 12), { scale: MM })
      return add(finish, colour, g.rotateY(turn).applyQuaternion(new Quaternion().setFromUnitVectors(new Vector3(0, 1, 0), new Vector3(...axis))).translate(...at.map(v => v*MM)))
    },
    /**
     * A section of [u, v, fillet] carried along rows of { at, u, v }, where u and v are its axes there. Both ends of an
     * open one are closed, so its section has to bulge outward only.
     */
    sweep(finish, colour, rows, section, { closed = false } = {}) {
      const m = mesher(), n = rows.length, sub = (a, b) => a.map((v, i) => v - b[i]), cross = (a, b) => [a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0]]
      const way = i => sub(rows[closed ? (i + 1) % n : min(n - 1, i + 1)].at, rows[closed ? (i + n - 1) % n : max(0, i - 1)].at)
      const points = line(section).map(({ p }) => p), c = cross(rows[0].u, rows[0].v), d = way(0), ahead = c[0]*d[0] + c[1]*d[1] + c[2]*d[2] > 0
      const spot = ({ at, u, v }, [a, b]) => at.map((x, k) => (x + u[k]*a + v[k]*b)*MM)
      const rings = rows.map(row => [...points, points[0]].map(p => m.put(spot(row, p), row.u.map((x, k) => x*p[2] + row.v[k]*p[3]))))
      for (let i = 0; i < (closed ? n : n - 1); i++) { const [a, b] = [rings[i], rings[(i + 1) % n]]; ahead ? m.strip(a, b) : m.strip(b, a) }
      if (!closed) for (const i of [0, n - 1]) {
        const out = way(i).map(v => i ? v : -v), ids = points.map(p => m.put(spot(rows[i], p), out))
        for (let k = 1; k < ids.length - 1; k++) m.index.push(ids[0], ...(ahead === !!i ? [ids[k], ids[k + 1]] : [ids[k + 1], ids[k]]))
      }
      return add(finish, colour, m.geometry())
    },
    /**
     * One mesh for each part, about its pivot in millimetres, moved by `shift` so that the lowest point is on Y=0.
     * `pose` is called with the nodes. With `merged` all of them are then one mesh that keeps the pose.
     */
    build(name, { pivots = {}, shift = [0, 0, 0], merged = false, pose = () => {} } = {}) {
      const root = new Group(), nodes = {}, material = mouldedMaterial(full)
      root.name = name
      for (const [part, list] of Object.entries(parts)) {
        const mesh = nodes[part] = new Mesh(whole(mergeGeometries(list)), material), at = (pivots[part] ?? [0, 0, 0]).map(v => v*MM)
        mesh.name = part
        mesh.geometry.translate(...at.map(v => -v))
        mesh.position.set(...at)
        mesh.geometry.computeBoundingBox()
      }
      const low = min(...Object.values(nodes).map(n => n.geometry.boundingBox.min.y + n.position.y)), move = new Vector3(shift[0]*MM, -low, shift[2]*MM)
      for (const n of Object.values(nodes)) n.position.add(move)
      pose(nodes)
      if (merged) {
        for (const n of Object.values(nodes)) { n.updateMatrix(); n.geometry.applyMatrix4(n.matrix) }
        const mesh = new Mesh(mergeGeometries(Object.values(nodes).map(n => n.geometry)), material)
        mesh.name = 'Shell'
        root.add(mesh)
      } else root.add(...Object.values(nodes))
      return { root, nodes: merged ? {} : nodes, material, place: ([x, y, z]) => [x*MM + move.x, y*MM + move.y, z*MM + move.z] }
    }
  }
  return kit
}
export { TAU, MM }
