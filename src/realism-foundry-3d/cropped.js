import { BufferAttribute, BufferGeometry, MeshStandardMaterial, Triangle, Vector3 } from 'three'
import { bindRim, hang, openings, rims, secondYarn, upSleeve, vertices } from './clothes.js'
import { hit } from './hats.js'

// A tank top is the T-shirt and shorts are the trousers, cut off after everything else is sewn.
// Both keep the fit, folds, patterns, bones and low-detail triangles of the whole garment.
const { abs, exp, hypot, max, min, sign } = Math
const ease = (x, a, b) => { const t = min(1, max(0, (x - a)/(b - a))); return t*t*(3 - 2*t) }

/** Vertices on the edges of a mesh, each shared by the triangles on both sides. */
function corners() {
  const of = [], known = new Map()
  const corner = (a, b = a, t = 0) => {
    const key = a < b ? a + ' ' + b : b + ' ' + a
    if (!known.has(key)) { known.set(key, of.length); of.push([a, b, t]) }
    return known.get(key)
  }
  return { of, corner }
}

/** Keeps the part of a mesh where `field` is positive, or only cuts it along the line with `both`. A cut edge gets a new vertex between its ends. */
export function cut({ geometry }, field, both = false) {
  const old = geometry.index.array, index = [], { of, corner } = corners()
  for (const way of both ? [1, -1] : [1]) for (let i = 0; i < old.length; i += 3) {
    const out = []
    for (let k = 0; k < 3; k++) {
      const a = old[i + k], b = old[i + (k + 1)%3], u = way*field[a], v = way*field[b]
      if (u >= 0) out.push(corner(a))
      if (u >= 0 !== v >= 0) out.push(corner(a, b, u/(u - v)))
    }
    for (let k = 2; k < out.length; k++) index.push(out[0], out[k - 1], out[k])
  }
  rebuild(geometry, of, index)
}

/** Halves the longer edges near the line of a cut, so that the line can curve. The cloth keeps its shape. */
export function refine(piece, field, long) {
  const old = piece.geometry.index.array, points = vertices(piece), index = [], { of, corner } = corners()
  for (let i = 0; i < old.length; i += 3) {
    const v = [old[i], old[i + 1], old[i + 2]], half = v.map((a, k) => {
      const b = v[(k + 1)%3], size = points[a].distanceTo(points[b])
      return size > long && min(abs(field[a]), abs(field[b])) < size ? corner(a, b, .5) : -1
    })
    const [a, b, c] = v.map(i => corner(i)), [ab, bc, ca] = half, split = half.filter(h => h >= 0).length
    if (!split) index.push(a, b, c)
    else if (split === 3) index.push(a, ab, ca, ab, b, bc, ca, bc, c, ab, bc, ca)
    else {
      // Turn the triangle so that its first edge is halved and, of two halved ones, the last is whole.
      const r = split === 1 ? half.findIndex(h => h >= 0) : (half.findIndex(h => h < 0) + 1)%3, [p, q, s] = [0, 1, 2].map(k => [a, b, c][(r + k)%3]), m = half[r], n = half[(r + 1)%3]
      if (split === 1) index.push(p, m, s, m, q, s)
      else index.push(m, q, n, p, m, n, p, n, s)
    }
  }
  rebuild(piece.geometry, of, index)
}

/** New triangles on vertices that each lie a share of the way along an edge of the old ones. */
function rebuild(geometry, of, index) {
  const { skinIndex, skinWeight } = geometry.attributes
  for (const [name, { array, itemSize, normalized }] of Object.entries(geometry.attributes)) {
    if (name === 'skinIndex' || name === 'skinWeight') continue
    // A whole number names something, such as a cloth panel. It is taken from the nearest end.
    const whole = !(array instanceof Float32Array), data = new array.constructor(of.length*itemSize)
    for (const [n, [a, b, t]] of of.entries()) {
      for (let k = 0; k < itemSize; k++) data[n*itemSize + k] = whole ? array[(t < .5 ? a : b)*itemSize + k] : array[a*itemSize + k]*(1 - t) + array[b*itemSize + k]*t
      if (name === 'normal') { const l = hypot(...data.subarray(3*n, 3*n + 3)) || 1; for (let k = 0; k < 3; k++) data[3*n + k] /= l }
    }
    geometry.setAttribute(name, new BufferAttribute(data, itemSize, normalized))
  }
  if (skinIndex) {
    const bones = new skinIndex.array.constructor(4*of.length), weights = new skinWeight.array.constructor(4*of.length)
    for (const [n, [a, b, t]] of of.entries()) {
      const sum = new Map()
      for (const [i, share] of [[a, 1 - t], [b, t]]) for (let k = 0; k < 4; k++) {
        const w = skinWeight.array[4*i + k]*share
        if (w) sum.set(skinIndex.array[4*i + k], (sum.get(skinIndex.array[4*i + k]) ?? 0) + w)
      }
      const most = [...sum].sort((p, q) => q[1] - p[1]).slice(0, 4), all = most.reduce((s, [, w]) => s + w, 0)
      let left = 255
      for (const [k, [bone, w]] of most.entries()) {
        const weight = Math.round(255*w/all)
        // A tiny share at a cut can round away. glTF expects joint zero in an unused slot.
        bones[4*n + k] = weight ? bone : 0
        weights[4*n + k] = weight
        left -= weight
      }
      weights[4*n] += left
    }
    geometry.setAttribute('skinIndex', new BufferAttribute(bones, 4))
    geometry.setAttribute('skinWeight', new BufferAttribute(weights, 4, true))
  }
  geometry.setIndex(index)
}

/** Leaves out loose snippets. */
export function largest(geometry) {
  const index = geometry.index.array, of = Array.from({ length: geometry.attributes.position.count }, (_, i) => i), size = new Map()
  const root = i => { while (of[i] !== i) i = of[i] = of[of[i]]; return i }
  for (let i = 0; i < index.length; i += 3) for (let k = 1; k < 3; k++) of[root(index[i + k])] = root(index[i])
  for (const i of index) size.set(root(i), (size.get(root(i)) ?? 0) + 1)
  const most = [...size].reduce((a, b) => b[1] > a[1] ? b : a)[0]
  geometry.setIndex(Array.from(index).filter(i => root(i) === most))
}

/** Leaves out the skin that lies well inside the cloth. */
function under({ geometry }, inside) {
  const index = geometry.index.array, kept = []
  for (let i = 0; i < index.length; i += 3) if (![0, 1, 2].every(k => inside(index[i + k]))) kept.push(index[i], index[i + 1], index[i + 2])
  geometry.setIndex(kept)
}

/** Keeps the skin of the chest inside the cloth, and leaves out what it covers but for a band of `wide` by its openings. */
function underTop(skin, shirt, wide, mm) {
  const cloth = vertices(shirt), index = shirt.geometry.index.array, solid = Array.from(index).flatMap(i => cloth[i].toArray()), low = min(...cloth.map(p => p.y)) + 2*wide
  const edges = rims(index).flat().map(i => cloth[i]).filter(p => p.y > low), points = vertices(skin), { position, normal } = skin.geometry.attributes, way = new Vector3()
  // The outer edge is sewn to the arms and the neck, so it stays.
  const fixed = new Set(rims(skin.geometry.index.array).flat())
  for (const [i, p] of points.entries()) if (!fixed.has(i)) {
    const gap = hit(solid, p, way.fromBufferAttribute(normal, i).negate())
    if (gap < 12*mm && hit(solid, p, way.clone().negate()) > 30*mm) p.addScaledVector(way, gap + 2*mm).toArray(position.array, 3*i)
  }
  under(skin, i => edges.every(p => p.distanceTo(points[i]) > wide) && hit(solid, points[i], way.fromBufferAttribute(normal, i)) < wide)
}

/** Sews turned edges on the chosen rims and adds them to the other bindings, so they stay one mesh. */
function* edge(root, mesh, piece, chosen, { dye, detail, follow, step = .004 }, spent) {
  const points = vertices(piece), part = { position: [], colours: [], uv: [], index: [] }, ties = [], marks = []
  for (const ring of rims(piece.geometry.index.array).filter(ring => chosen(ring.map(i => points[i])))) {
    if (spent()) yield
    const paint = follow && (yield* hang(root, piece, points, ring, ...follow, spent))
    // Short steps where the cut passes close to an old vertex would twist the edge.
    const even = ring.reduce((kept, i) => kept.length && points[i].distanceTo(points[kept.at(-1)]) < step ? kept : [...kept, i], [])
    yield* bindRim(part, ties, piece, points, even, { dye, detail, width: .011 }, paint && ((a, p) => marks.push([paint, a, p])), spent)
  }
  const sewn = root.getObjectByName('Bindings'), added = yield* mesh('Edges', part, {}, i => ties[i], 1)
  for (const [paint, i, p] of marks) paint(added, i, p)
  root.remove(added)
  added.material.dispose()
  const a = sewn.geometry, b = added.geometry, n = a.attributes.position.count, more = b.attributes.position.count
  for (const name of new Set([...Object.keys(a.attributes), ...Object.keys(b.attributes)])) {
    const one = a.attributes[name], two = b.attributes[name], { itemSize, normalized, array } = one ?? two, data = new array.constructor((n + more)*itemSize)
    if (one) data.set(one.array)
    if (two) data.set(two.array, n*itemSize)
    a.setAttribute(name, new BufferAttribute(data, itemSize, normalized))
  }
  a.setIndex([...a.index.array, ...Array.from(b.index.array, i => i + n)])
}

const mean = (ring, key) => ring.reduce((sum, p) => sum + p[key], 0)/ring.length

/** How far in from the armholes of a shirt each of its vertices lies, outside them below 0. `strap` is the cloth left on a shoulder beside the neck. */
export function armholes(index, points, mm, strap) {
  const { neck, sleeves } = openings(index, points), half = max(...neck.map(p => abs(p.x))), high = max(...points.map(p => p.y)) - 30*mm, round = 34*mm, field = points.map(() => 1)
  for (const ring of sleeves) {
    const side = sign(mean(ring, 'x')), { level, seen } = upSleeve(index, points, ring, mm)
    const body = max(...points.filter((p, i) => !seen.has(i) && p.y < level && p.y > level - 30*mm).map(p => p.x*side))
    // The fold of the armpit may lie further in than the chest beside it.
    let fold
    for (let i = 0; i < index.length; i += 3) {
      const tri = [index[i], index[i + 1], index[i + 2]], out = tri.filter(i => !seen.has(i))
      if (out.length && out.length < 3) for (const i of out) if (!fold || points[i].x*side < fold.x*side) fold = points[i]
    }
    const chest = body - 12*mm, inner = max(0, chest - fold.x*side + 8*mm)
    for (const [i, p] of points.entries()) if (p.x*side > 0) {
      // Down from the shoulder, in a little over the chest, and round under the arm.
      const s = ease(p.y, level, high), a = p.x*side - (chest - inner*exp(-(((p.z - fold.z)/(36*mm))**2)))*(1 - s) - (half + strap)*s, b = p.y - level + 16*mm
      field[i] = min(seen.has(i) ? -12*mm : 1, hypot(max(0, round - a), max(0, round - b)) - round)
    }
  }
  return field
}

/** Cuts the sleeves and a scoop neck out of a T-shirt. */
export function* cropTop(root, mesh, { height, detail, pattern, dye }, spent) {
  const shirt = root.getObjectByName('Shirt'), mm = height/1750, { neck } = openings(shirt.geometry.index.array, vertices(shirt))
  const z = mean(neck, 'z'), half = max(...neck.map(p => abs(p.x))), back = mean(neck.filter(p => p.z < z), 'y'), front = mean(neck.filter(p => p.z > z), 'y'), low = min(...vertices(shirt).map(p => p.y)) + 60*mm
  const armhole = () => armholes(shirt.geometry.index.array, vertices(shirt), mm, 54*mm)
  const scoop = () => vertices(shirt).map(p => {
    const f = ease(p.z - z, -25*mm, 45*mm), deep = (14 + 36*f)*mm
    return p.y < low ? 1 : (hypot(p.x/(half + 5*mm), min(0, p.y - back - (front - back)*f)/deep) - 1)*deep
  })
  for (const field of [armhole, scoop]) {
    for (let pass = 0; pass < (detail === 'low' ? 1 : 2); pass++) { refine(shirt, field(), (detail === 'low' ? 18 : 9)*mm); if (spent()) yield }
    cut(shirt, field())
  }
  largest(shirt.geometry)
  // Without a sleeve to hold it out, a strap lies on the shoulder.
  const skin = ['Skin', 'Shoulders', 'Arms'].flatMap(name => { const piece = root.getObjectByName(name), p = vertices(piece); return Array.from(piece.geometry.index.array).flatMap(i => p[i].toArray()) })
  const { position, normal } = shirt.geometry.attributes, top = max(...neck.map(p => p.y)), way = new Vector3()
  for (const [i, p] of vertices(shirt).entries()) {
    const near = ease(p.y, top - 130*mm, top - 45*mm)*ease(abs(p.x), half*.5, half)
    if (!near) continue
    if (spent()) yield
    const gap = hit(skin, p, way.fromBufferAttribute(normal, i).negate())
    if (gap > 5*mm && gap < 50*mm) p.addScaledVector(way, near*(gap - 5*mm)).toArray(position.array, 3*i)
  }
  if (spent()) yield
  underTop(root.getObjectByName('Shoulders'), shirt, 50*mm, mm)
  yield* edge(root, mesh, shirt, ring => min(...ring.map(p => p.y)) > low, { dye: pattern === 'two-tone' ? secondYarn(dye) : dye, detail, step: detail === 'low' ? .012 : .004 }, spent)
}

/** Cuts trousers off above the knee. `knee` is the height of the joint. */
export function* cropTrousers(root, mesh, { height, detail, knee }, spent) {
  const legs = root.getObjectByName('Trousers'), mm = height/1750, hem = knee + 62*mm, seams = root.getObjectByName('Seams')
  for (const piece of [legs, seams]) if (piece) cut(piece, vertices(piece).map(p => p.y - hem))
  if (spent()) yield
  yield* edge(root, mesh, legs, ring => max(...ring.map(p => p.y)) < hem + 5*mm, { dye: legs.material.color, detail, follow: ['trouser', 'LowerLeg', 90*mm] }, spent)
  const skin = root.getObjectByName('Legs'), points = vertices(skin)
  under(skin, i => points[i].y > hem + 110*mm)
}

// Leggings flare over shoes. Replace their lower part with knit running straight
// from the cut to the open rim of the foot. Each rim keeps its own vertices,
// normals and weights, even when the low-detail cuff has fewer corners.
function ankleKnit(leggings, foot, calf) {
  // Ease the loose leggings in over the calf so the sock can narrow gradually.
  const { position } = leggings.geometry.attributes
  const cuff = min(...vertices(leggings).map(p => p.y))
  for (const side of [-1, 1]) {
    const rim = vertices(leggings).filter(p => p.x*side > 0 && p.y === cuff)
    const middle = axis => (max(...rim.map(p => p[axis])) + min(...rim.map(p => p[axis])))/2
    const x = middle('x'), z = middle('z')
    for (let i = 0; i < position.count; i++) {
      if (position.getX(i)*side < 0 || position.getY(i) > cuff + calf) continue
      const scale = .62 + .38*ease(position.getY(i) - cuff, 0, calf)
      position.setX(i, x + scale*(position.getX(i) - x))
      position.setZ(i, z + scale*(position.getZ(i) - z))
    }
  }
  leggings.geometry.computeVertexNormals()
  const sources = [], index = [], geometry = new BufferGeometry()
  const ring = (piece, side) => {
    const points = vertices(piece)
    // The highest opening on this side is the ankle, above any hidden toe
    // triangles. On leggings the other opening is the waist, spanning both legs.
    const loops = rims(piece.geometry.index.array).filter(r => r.every(i => points[i].x*side > 0))
    const top = r => max(...r.map(i => points[i].y))
    const ids = loops.sort((a, b) => top(b) - top(a))[0]
    if (piece === foot) ids.reverse()
    const front = max(...ids.map(i => points[i].z)), start = ids.findIndex(i => points[i].z === front)
    const row = [...ids.slice(start), ...ids.slice(0, start)].map(i => ({
      id: sources.push([piece.geometry.attributes, i]) - 1, p: points[i],
      normal: new Vector3().fromBufferAttribute(piece.geometry.attributes.normal, i)
    }))
    return [...row, row[0]]
  }
  for (const side of [-1, 1]) {
    const high = ring(leggings, side), low = ring(foot, side)
    // The ankle edge climbs steeply over the heel. Of the ways to join the
    // rims, take the strip whose triangles best follow their surface normals.
    const face = new Vector3(), normal = new Vector3()
    function cost(a, b, c) {
      Triangle.getNormal(a.p, b.p, c.p, face)
      return (1 - face.dot(normal.copy(a.normal).add(b.normal).add(c.normal).normalize()))**2
    }
    const best = high.map(() => [])
    for (const [i, a] of high.entries()) for (const [j, b] of low.entries()) {
      if (!i && !j) { best[i][j] = { score: 0 }; continue }
      const up = i ? best[i-1][j].score + cost(high[i-1], b, a) : Infinity
      const down = j ? best[i][j-1].score + cost(a, low[j-1], b) : Infinity
      best[i][j] = { score: min(up, down), up: up < down }
    }
    let i = high.length - 1, j = low.length - 1
    while (i || j) {
      const a = high[i].id, b = low[j].id
      index.push(b, a, best[i][j].up ? high[--i].id : low[--j].id)
    }
  }
  for (const [key, a] of Object.entries(foot.geometry.attributes)) {
    const data = new a.array.constructor(sources.length*a.itemSize)
    for (const [k, [attrs, i]] of sources.entries()) data.set(attrs[key].array.subarray(i*a.itemSize, (i+1)*a.itemSize), k*a.itemSize)
    geometry.setAttribute(key, new BufferAttribute(data, a.itemSize, a.normalized))
  }
  geometry.setIndex(index)
  return geometry
}

export function fitSocks(root, name, height, knit, calf) {
  const legs = root.getObjectByName(name), socks = legs.clone()
  socks.name = 'Socks'
  socks.material = new MeshStandardMaterial({ ...knit, side: legs.material.side })
  const field = vertices(legs).map(p => p.y - height)
  if (name === 'Legs') {
    // Cutting the same edges from both sides gives the cuff identical weights.
    socks.geometry = legs.geometry.clone()
    cut(socks, field.map(y => -y))
  }
  cut(legs, field)
  if (name === 'Trousers') socks.geometry = ankleKnit(legs, root.getObjectByName('Instep'), calf)
  root.add(socks)
}
