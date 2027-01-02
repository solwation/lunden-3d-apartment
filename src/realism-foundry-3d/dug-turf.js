import { BufferAttribute, BufferGeometry, Color, Group, Mesh, MeshStandardMaterial, Vector3 } from 'three'
import { noise } from './noise.js'

// What a small spade leaves on a lawn: a hole with a rim of loose soil and the sod it took up beside it.
// A lawn cannot be opened, so the hole is a dark dish within the rim and nothing goes below Y=0. Metres.

const { PI, abs, cos, hypot, max, min, sin, sqrt } = Math, TAU = 2*PI
const smooth = t => { t = min(1, max(0, t)); return t*t*(3 - 2*t) }
const levels = { full: { rings: 34, around: 84, crumbs: 260, blades: 330, rim: 150, sod: [12, 48], roots: 26 }, light: { rings: 7, around: 18, crumbs: 14, blades: 46, rim: 22, sod: [3, 12], roots: 0 } }
const grasses = { lush: [0x4f7d2c, 0x86a94a], summer: [0x5f7f34, 0xa3a957], dry: [0x8b8448, 0xc2b06c] }
const soils = { loam: 0x4d3626, dark: 0x33251c, sandy: 0x8a6a48 }

/** Returns root and places: where the middle of the hole is, for a worm to come up. */
export function dugTurf({ size = .24, soil = 'loam', grass = 'lush', beside = 'sod', seed = 1, detail = 'full', ...unknown } = {}) {
  const extra = Object.keys(unknown)[0]
  if (extra) throw RangeError('Unknown option: ' + extra)
  if (!Number.isFinite(size) || size < .15 || size > .4) throw RangeError('Invalid size: ' + size)
  for (const [name, v, list] of [['soil', soil, soils], ['grass', grass, grasses], ['detail', detail, levels]]) if (!Object.hasOwn(list, v)) throw RangeError(`Invalid ${name}: ${v}`)
  if (!['sod', 'none'].includes(beside)) throw RangeError('Invalid beside: ' + beside)
  if (!Number.isInteger(seed) || seed < 0 || seed > 65535) throw RangeError('Invalid seed: ' + seed)
  const level = levels[detail], near = detail === 'full', k = size/.24, R = size/2, position = [], normal = [], rgb = [], index = []
  let state = seed*7919 + 17
  const random = () => (state = Math.imul(state, 1664525) + 1013904223 >>> 0)/4294967296
  const earth = new Color(soils[soil]), wet = earth.clone().multiplyScalar(.42), dry = earth.clone().lerp(new Color(0xb39a78), .22), greens = grasses[grass].map(c => new Color(c)), straw = new Color(0xb9ab70), c = new Color()
  const put = (p, n, colour) => { position.push(...p); normal.push(...n); rgb.push(colour.r, colour.g, colour.b); return position.length/3 - 1 }
  const tri = (a, b, c) => index.push(a, b, c)

  /** A skin over a grid of points, with the normals of its own shape. */
  const surface = (rows, colour) => {
    const n = rows[0].length, ids = rows.map((row, i) => row.map((p, j) => put(p, [0, 1, 0], colour(p, i, j)))), from = index.length, sum = new Map(), a = new Vector3(), b = new Vector3(), o = new Vector3()
    for (let i = 1; i < rows.length; i++) for (let j = 0; j < n; j++) { const q = (j + 1) % n; tri(ids[i - 1][j], ids[i][j], ids[i][q]); tri(ids[i - 1][j], ids[i][q], ids[i - 1][q]) }
    for (let t = from; t < index.length; t += 3) {
      const f = index.slice(t, t + 3), at = (v, i) => v.fromArray(position, 3*i)
      at(o, f[0]); at(a, f[1]).sub(o); at(b, f[2]).sub(o); a.cross(b)
      for (const i of f) sum.set(i, (sum.get(i) ?? new Vector3()).add(a))
    }
    for (const [i, v] of sum) normal.splice(3*i, 3, ...(v.lengthSq() ? v.normalize().toArray() : [0, 1, 0]))
  }
  const lump = (x, y, z, f = 1) => f*noise(x*f*60, y*f*60 + seed*3.1, z*f*60)
  // The mound: a dish, a rim that is higher on the side where the soil was thrown, and a ragged edge.
  const edge = a => R*(.9 + .09*noise(cos(a)*1.9 + seed, sin(a)*1.9, 3) + .06*noise(cos(a)*6, sin(a)*6 + seed, 9))
  const height = (x, z) => {
    const a = Math.atan2(z, x), r = hypot(x, z)/edge(a), peak = .021*k*(1 + .35*cos(a - .7) + .25*noise(cos(a)*2.4, sin(a)*2.4, seed + 5))
    const ring = smooth((r - .3)/.3)*smooth((1.04 - r)/.42), crumb = .0042*noise(x*95, seed, z*95) + .0026*noise(x*210, seed + 7, z*210) + (near ? .0016*noise(x*480, seed, z*480) : 0)
    return r > .999 ? 0 : max(.0006, .004*k + peak*ring + crumb*(.55 + .6*ring)*smooth((1.05 - r)/.2) - .007*smooth((r - .93)/.07))
  }
  const tone = (x, y, z) => { const a = Math.atan2(z, x), r = hypot(x, z)/edge(a); return c.copy(wet).lerp(earth, smooth((r - .34)/.34)).lerp(dry, .7*smooth(.5*noise(x*45, 2, z*45) + 1.1*(r - .62))).multiplyScalar((r < .36 ? .5 : 1)*(.9 + .22*noise(x*170, seed, z*170))*(.72 + .28*smooth((y - .002)/.014))) }
  surface(Array.from({ length: level.rings + 1 }, (_, i) => Array.from({ length: level.around }, (_, j) => { const a = -TAU*j/level.around, r = edge(a)*max(.002, i/level.rings), x = r*cos(a), z = r*sin(a); return [x, height(x, z), z] })), p => tone(...p))

  // Crumbs of soil: squashed lumps, a few of them out on the lawn.
  const ico = [[0, 1, 0], [0, -1, 0], ...Array.from({ length: 5 }, (_, i) => [.9*cos(TAU*i/5), .42, .9*sin(TAU*i/5)]), ...Array.from({ length: 5 }, (_, i) => [.9*cos(TAU*(i + .5)/5), -.42, .9*sin(TAU*(i + .5)/5)])]
  const faces = [0, 1, 2, 3, 4].flatMap(i => { const q = (i + 1) % 5; return [[0, 2 + q, 2 + i], [2 + i, 2 + q, 7 + i], [2 + q, 7 + q, 7 + i], [1, 7 + i, 7 + q]] })
  for (let n = 0; n < level.crumbs; n++) {
    const a = TAU*random(), far = random(), r = edge(a)*(n % 4 ? .5 + .45*far : .96 + .22*far*far), s = k*(.0014 + .0058*random()**5)*(near ? 1 : 2.2)*(r > edge(a) ? .7 : 1), x = r*cos(a), z = r*sin(a), y = max(0, height(x, z)) + s*.35, turn = TAU*random()
    c.copy(earth).lerp(random() > .5 ? dry : wet, .55*random())
    const ids = ico.map(([p, q, w]) => { const m = s*(.75 + .45*random()), u = p*cos(turn) - w*sin(turn), v = p*sin(turn) + w*cos(turn), l = hypot(u, q*1.4, v); return put([x + u*m, y + q*m*.75, z + v*m].map((w, i) => i === 1 ? max(0, w) : w), [u/l, q*1.4/l, v/l], c.clone().multiplyScalar(.82 + .3*q)) })
    for (const [p, q, w] of faces) tri(ids[p], ids[q], ids[w])
  }

  /** One blade of grass, seen from both sides, leaning `way` and lit from above. */
  const blade = (root, up, way, tall, wide, dead) => {
    const side = [-way[2], 0, way[0]], l = hypot(...side) || 1, steps = near ? 3 : 1, rows = []
    c.copy(greens[0]).lerp(greens[1], random()).lerp(straw, dead).multiplyScalar(.85 + .3*random())
    const bend = .25 + .75*random()
    for (let i = 0; i <= steps; i++) {
      const t = i/steps, w = wide*(i === steps ? 0 : 1 - .45*t), lean = tall*bend*t*t, rise = tall*t*(1 - .28*bend*t), at = [0, 1, 2].map(q => root[q] + up[q]*rise + way[q]*lean), n = [up[0] + way[0]*.3, up[1] + .35, up[2] + way[2]*.3], m = hypot(...n), colour = c.clone().multiplyScalar(.5 + .55*t)
      rows.push((i === steps ? [0] : [-1, 1]).map(s => put(at.map((v, q) => v + side[q]/l*w*s), n.map(v => v/m), colour)))
    }
    for (let i = 1; i <= steps; i++) { const [[a, b], [d, e]] = [rows[i - 1], rows[i]]; for (const f of e === undefined ? [[a, b, d]] : [[a, b, d], [b, e, d]]) { tri(...f); tri(f[0], f[2], f[1]) } }
  }
  // Grass bent over the edge of the soil all the way round.
  for (let n = 0; n < level.rim; n++) {
    const a = TAU*(n + random())/level.rim, r = edge(a)*(.97 + .12*random()), turn = a + (random() - .5)*2.4, out = random() > .35 ? 1 : -1
    blade([r*cos(a), 0, r*sin(a)], [0, 1, 0], [cos(turn)*out, 0, sin(turn)*out], k*(.02 + .026*random()), k*(near ? .0011 : .0028), random() > .86 ? .7 : .1)
  }

  if (beside === 'sod') {
    // A clod with its grass on, turned half over against the rim.
    const [rows, around] = level.sod, w = .062*k, thick = .03*k, tilt = -.62, at = [R*1.02, .034*k, -R*.36], place = ([x, y, z]) => { const u = x*cos(tilt) - y*sin(tilt), v = x*sin(tilt) + y*cos(tilt), q = .5; return [at[0] + u*cos(q) + z*sin(q), at[1] + v, at[2] - u*sin(q) + z*cos(q)] }, aim = n => place(n).map((v, i) => v - at[i])
    const rim = a => w*(.88 + .16*noise(cos(a)*1.7 + 20, sin(a)*1.7, seed) + .05*noise(cos(a)*7, sin(a)*7, seed + 4))*(1 + .22*abs(sin(a)))
    const skin = [], top = rows, bottom = near ? 11 : 3
    for (let i = 0; i <= top; i++) skin.push(Array.from({ length: around }, (_, j) => { const a = -TAU*j/around, r = rim(a)*max(.01, i/top), x = r*cos(a), z = r*sin(a); return [x, .004*k*(1 - (i/top)**4) + .003*k*noise(x*60, z*60, seed), z] }))
    for (let i = 1; i <= bottom; i++) skin.push(Array.from({ length: around }, (_, j) => { const t = i/bottom, a = -TAU*j/around, r = rim(a)*(cos(t*PI/2)**.62 + .002), x = r*cos(a), z = r*sin(a), y = -thick*sin(t*PI/2)**.8; return [x*(1 + .1*lump(x, y, z)), y + .0055*k*noise(x*130, y*130 + seed, z*130) + (near ? .0025*k*noise(x*330, y*330, z*330 + seed) : 0), z*(1 + .1*lump(z, y, x))] }))
    const mat = greens[0].clone().multiplyScalar(.5).lerp(earth, .35), low = min(...skin.flat().map(p => place(p)[1]))
    at[1] -= low
    surface(skin.map(row => row.map(place)), (_, i, j) => { const [x, y, z] = skin[i][j]; return i < top ? c.copy(mat).multiplyScalar(.85 + .3*noise(x*120, z*120, 1)) : c.copy(earth).lerp(wet, smooth(-y/thick)*.55).multiplyScalar(.95 + .3*noise(x*150, y*150, z*150)) })
    const up = aim([0, 1, 0])
    for (let n = 0; n < level.blades; n++) { const a = TAU*random(), r = rim(a)*sqrt(random())*.97, turn = TAU*random(), lean = aim([cos(turn), 0, sin(turn)]), root = place([r*cos(a), .002*k, r*sin(a)]); if (root[1] > .004) blade(root, up, lean, k*(.024 + .03*random())*min(1, .35 + root[1]/.03), k*(near ? .0011 : .0034), random() > .85 ? .7 : .08) }
    // Pale roots out of the soil.
    for (let n = 0; n < level.roots; n++) {
      const a = TAU*random(), t = .15 + .7*random(), r = rim(a)*cos(t*PI/2)**.62, from = [r*cos(a), -thick*sin(t*PI/2)**.8, r*sin(a)], out = aim([cos(a)*cos(t*1.4), -sin(t*1.4), sin(a)*cos(t*1.4)]), root = place(from), long = k*(.008 + .018*random()), w = .00035
      c.copy(new Color(0xc9b894)).multiplyScalar(.7 + .3*random())
      const pts = [0, .5, 1].map(u => [root[0] + out[0]*long*u, max(.001, root[1] + out[1]*long*u - .35*long*u*u), root[2] + out[2]*long*u + .2*long*sin(u*5 + n)]), rows = pts.map(p => [[w, 0], [-w*.5, w], [-w*.5, -w]].map(([p1, p2]) => put([p[0] + p1, p[1] + p2, p[2] + p1], [0, 1, 0], c)))
      for (let i = 1; i < 3; i++) for (let j = 0; j < 3; j++) { const q = (j + 1) % 3; for (const f of [[rows[i - 1][j], rows[i - 1][q], rows[i][q]], [rows[i - 1][j], rows[i][q], rows[i][j]]]) tri(...f) }
    }
  }

  const g = new BufferGeometry(), root = new Group()
  for (const [name, list] of [['position', position], ['normal', normal], ['color', rgb]]) g.setAttribute(name, new BufferAttribute(new Float32Array(list), 3))
  g.setIndex(index)
  const mesh = new Mesh(g, new MeshStandardMaterial({ name: 'Soil and grass', vertexColors: true, roughness: .96 }))
  mesh.name = 'Turf'
  root.name = 'DugTurf'
  root.add(mesh)
  const places = { hole: [0, max(0, height(.001, 0)), 0] }
  root.userData.places = places
  return { root, mesh, places }
}
