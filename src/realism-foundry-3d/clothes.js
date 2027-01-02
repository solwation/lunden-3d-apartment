import { BufferAttribute, Color, DataTexture, DoubleSide, LinearFilter, LinearMipmapLinearFilter, RepeatWrapping, SRGBColorSpace, Vector3 } from 'three'
import { clothPanel } from './cloth.js'
import { closeSeam, skirtSurface } from './skirt.js'
import { mapped } from './steps.js'
import { armOf, breastWelt, Cut, fastenings, frontOf, jacketMaterial, jacketShell, lapelFlower, lapelFlowerColours, lapels, pocketSquare, ribs, rollCollar, shirtCuff, sleeve, waistcoat } from './jackets.js'
import { hit } from './hats.js'
import { christmasKnit, crewCollar, drawstrings, frontPocket, hood, leatherBraces, ribbedHem } from './outfits.js'

// All cuts use the existing dressed surface, in metres before posing. The slow ones are
// steps, as in steps.js, and so is the `mesh` they are given.
const turn = Math.PI*2
const byte = value => Math.min(255, Math.round(255*value))
const mean = points => points.reduce((sum, p) => sum.add(p), new Vector3()).divideScalar(points.length)
export const vertices = mesh => {
  const p = mesh.geometry.attributes.position
  return Array.from({ length: p.count }, (_, i) => new Vector3().fromBufferAttribute(p, i))
}

// Lunden's second yarn, bands and flecks, baked so the GLB needs no shader hook.
// A tile repeats in metres. Mipmaps average the fibres at a distance.
const repeat = pattern => pattern === 'marl' ? .08 : pattern === 'stripes' ? .038 : .06
const lightness = base => .3*base.r + .55*base.g + .15*base.b
export const secondYarn = base => lightness(base) > .2 ? base.clone().multiplyScalar(.42) : base.clone().lerp(new Color(.8, .78, .7), .7)
// One 60 mm repeat. Each function returns the fraction of the second yarn.
// Integer cycles and staggered centres keep opposite edges of the tile alike.
const phase = x => x - Math.floor(x)
const spot = (u, v, flower) => {
  const x = phase(2*u + .5*Math.floor(2*v)) - .5, y = phase(2*v) - .5
  const r = Math.hypot(x, y)
  return +(flower ? r > .06 && r < .19 + .08*Math.cos(5*Math.atan2(y, x)) : r < .18)
}
export const motifs = {
  pinstripes: u => +(phase(4*u) < 1/16),
  'wide-stripes': (u, v) => +(v < .5),
  'vertical-stripes': u => +(phase(2*u) < .5),
  gingham: (u, v) => .5*(+(phase(3*u) < .5) + +(phase(3*v) < .5)),
  tartan: (u, v) => {
    const thread = t => t < .04 || Math.abs(t - .67) < .025 ? 1 : t > .12 && t < .42 ? .62 : 0
    return .65*Math.max(thread(u), thread(v)) + .35*Math.min(thread(u), thread(v))
  },
  houndstooth: (u, v) => {
    const x = phase(3*u), y = phase(3*v)
    if (x < .5 && y < .5) return 1
    if (x >= .5 && y >= .5) return 0
    return +(phase(4*(x - y)) < .5)
  },
  herringbone: (u, v) => .15 + .7*(phase(8*v + 4*Math.abs(phase(4*u) - .5)) < .5),
  'polka-dots': (u, v) => spot(u, v, false),
  flowers: (u, v) => spot(u, v, true),
  camouflage: (u, v) => {
    const wave = t => Math.sin(turn*t)
    const field = wave(u + v + .28*wave(2*v)) + wave(2*u - v + .22*wave(3*u + v)) + .4*wave(4*u + 3*v)
    return field < -.65 ? 0 : field < .55 ? .42 : 1
  }
}
export const fabricPatterns = ['plain', 'stripes', 'checks', 'marl', ...Object.keys(motifs)]
export const topPatterns = [...fabricPatterns, 'two-tone', 'colour-block']

export function fabric(mesh, sleeves, pattern, laid, accent) {
  const base = mesh.material.color, light = lightness(base), alt = accent ?? secondYarn(base)
  const marl = pattern === 'marl', size = marl ? 128 : 64, period = repeat(pattern)
  const data = new Uint8Array(4*size*size), colour = new Color(), grey = new Color(light, light, light)
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const u = (x + .5)/size, v = (y + .5)/size
    if (Object.hasOwn(motifs, pattern)) {
      colour.copy(base).lerp(alt, motifs[pattern](u, v))
    } else if (marl) {
      // Whole cycles across the tile so its opposing edges agree.
      const a = Math.sin(turn*(11*u + 8*v) + 1.3)*Math.sin(turn*9*v + .4)
      const b = Math.sin(turn*(10*u - 15*v) + 2.1)*Math.sin(turn*11*v + 1.1)
      colour.copy(base).lerp(accent ?? grey, .3).multiplyScalar(1 + .45*(.6*a + .4*b))
    } else if (pattern === 'checks') {
      const row = v < .3, column = u < .3
      colour.copy(base).lerp(alt, row || column ? .62 : 0).multiplyScalar(row && column ? .72 : 1)
    } else colour.copy(v < (pattern === 'colour-block' ? .22 : .5) ? alt : base)
    colour.convertLinearToSRGB()
    data.set([byte(colour.r), byte(colour.g), byte(colour.b), 255], 4*(y*size+x))
  }
  for (const piece of sleeves ? [mesh, sleeves] : [mesh]) {
    // Use a single rest-space projection across the sewn waist for new prints.
    // Tilt the second axis along the foot so the print covers the toe box.
    const flat = Object.hasOwn(motifs, pattern) ? undefined : laid
    const pitch = piece.name === 'Shoes' ? .85 : 0
    const uv = flat ?? vertices(piece).flatMap(p => [p.x/period, (p.y - pitch*p.z)/period])
    piece.geometry.setAttribute('uv', new BufferAttribute(new Float32Array(uv), 2))
  }
  mesh.material.color.set(0xffffff)
  mesh.material.map = Object.assign(new DataTexture(data, size, size), {
    name: pattern, colorSpace: SRGBColorSpace, wrapS: RepeatWrapping, wrapT: RepeatWrapping,
    magFilter: LinearFilter, minFilter: LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true
  })
  if (sleeves) sleeves.material.map = mesh.material.map
}

// The sleeves of a two-tone top in its second colour. One coordinate runs across the seam at the shoulder,
// so the seam stays sharp however coarse the cloth is, and every vertex keeps its place and its bones.
const acrossSeam = 130
function twoTone(shirt, sleeves, mm, accent) {
  const base = shirt.material.color.clone(), alt = accent ?? secondYarn(base), size = 128, data = new Uint8Array(4*4*size), colour = new Color()
  for (let i = 0; i < 4*size; i++) {
    const x = i%size - size/2
    colour.copy(x < 0 ? base : alt).multiplyScalar(x === 0 || x === -1 ? .5 : x === 1 || x === -2 ? .8 : 1).convertLinearToSRGB()
    data.set([byte(colour.r), byte(colour.g), byte(colour.b), 255], 4*i)
  }
  const index = shirt.geometry.index.array, points = vertices(shirt), far = points.map(() => -1)
  for (const ring of openings(index, points).sleeves) {
    const side = Math.sign(mean(ring).x), { level, seen } = upSleeve(index, points, ring, mm)
    const body = Math.max(...points.filter((p, i) => !seen.has(i) && p.y < level && p.y > level - 90*mm).map(p => p.x*side)), top = Math.max(...points.map(p => p.y))
    for (const [i, p] of points.entries()) if (p.x*side > 0) {
      // Under the arm the sleeve and the body hang side by side. Above it the seam leans in a little towards the neck.
      const out = p.x*side - body - mm*(1 - 18*smooth(p.y, level, top - 30*mm))
      far[i] = p.y > level ? out : seen.has(i) ? Math.max(out, 12*mm) : Math.min(out, -12*mm)
    }
  }
  shirt.geometry.setAttribute('uv', new BufferAttribute(Float32Array.from({ length: 2*far.length }, (_, k) => k%2 ? .5 : .5 + Math.max(-.49, Math.min(.49, far[k/2]/(acrossSeam*mm)))), 2))
  sleeves?.geometry.setAttribute('uv', new BufferAttribute(Float32Array.from({ length: 2*sleeves.geometry.attributes.position.count }, (_, k) => k%2 ? .5 : .98), 2))
  shirt.material.color.set(0xffffff)
  shirt.material.map = Object.assign(new DataTexture(data, size, 4), {
    name: 'two-tone', colorSpace: SRGBColorSpace, magFilter: LinearFilter, minFilter: LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true
  })
  if (sleeves) sleeves.material.map = shirt.material.map
}

// Round a closed edge or along an open patch. Each row runs left to right,
// then the next row goes down the garment. Keep the vertex order across builds.
function panel(part, rows, closed = true) {
  const n = rows[0].length
  for (const [j, row] of rows.entries()) {
    const first = part.position.length/3
    for (const [i, [p, colour, anchor = p]] of row.entries()) {
      part.position.push(...p.toArray())
      part.colours.push(...colour.toArray())
      part.anchors.push(anchor)
      if (j && (closed || i+1 < n)) {
        const a = first + i, b = first + (i+1)%n
        part.index.push(a-n, a, b, b, b-n, a-n)
      }
    }
  }
}

// Copy a seam vertex exactly. Between seams blend the six nearest points
// like the fitted clothes in tools/human-data.js, keeping four weights per vertex.
export function bindTo(mesh, points) {
  const { skinIndex, skinWeight } = mesh.geometry.attributes
  const tied = (a, i) => a.array.subarray(i*4, i*4+4)
  return p => {
    const near = []
    for (let i = 0; i < points.length; i++) {
      const d = p.distanceToSquared(points[i])
      if (!d) return [tied(skinIndex, i), tied(skinWeight, i)]
      if (near.length === 6 && d >= near[5][1]) continue
      near.push([i, d])
      near.sort((a, b) => a[1] - b[1])
      if (near.length > 6) near.pop()
    }
    return weightedTies(mesh, near, true)
  }
}

function weightedTies(mesh, samples, inverse = false) {
  const { skinIndex, skinWeight } = mesh.geometry.attributes
  const share = new Map()
  for (const [i, factor] of samples) for (let k = 4*i; k < 4*i+4; k++) {
    const b = skinIndex.array[k]
    share.set(b, (share.get(b) ?? 0) + (inverse ? skinWeight.array[k]/factor : skinWeight.array[k]*factor))
  }
  return strongest(share)
}

/** What carries an anchor: a point of the cloth (`ties`), its own bones, or the `mix` of anchors it lies between with its share of each. */
export const tied = ties => function tie(anchor) { return anchor.mix ? blend(anchor.mix.map(([a, share]) => [tie(a), share])) : Array.isArray(anchor) ? anchor : anchor.tie ?? ties(anchor) }

function blend(parts) {
  const share = new Map()
  for (const [[bones, weights], part] of parts) for (let k = 0; k < 4; k++) share.set(bones[k], (share.get(bones[k]) ?? 0) + weights[k]*part)
  return strongest(share)
}

function strongest(share) {
  const most = [...share].sort((a, b) => b[1]-a[1]).slice(0, 4)
  while (most.length < 4) most.push([0, 0])
  const total = most.reduce((s, [, w]) => s+w, 0)
  const weights = most.map(([, w]) => Math.round(w/total*255))
  weights[0] += 255 - weights.reduce((s, w) => s+w, 0)
  return [most.map(([b], i) => weights[i] ? b : 0), weights]
}

function* trim(mesh, name, material, bind, draw, follow) {
  const part = { position: [], index: [], colours: [], anchors: [] }
  yield* draw(part)
  const piece = yield* mesh(name, part, { name: material, side: DoubleSide, roughness: .84 }, i => bind(part.anchors[i]), 1)
  follow?.(piece, part.anchors)
  return piece
}

// Paired edges cancel. What remains is the rim of each opening.
export function rims(index) {
  const edges = new Map(), rings = []
  for (let i = 0; i < index.length; i += 3) for (let k = 0; k < 3; k++) {
    const a = index[i+k], b = index[i+(k+1)%3]
    if (!edges.delete(b + ',' + a)) edges.set(a + ',' + b, [a, b])
  }
  const next = new Map(edges.values())
  while (next.size) {
    const ring = []
    let i = next.keys().next().value
    while (next.has(i)) {
      ring.push(i)
      const j = next.get(i)
      next.delete(i)
      i = j
    }
    rings.push(ring)
  }
  return rings
}

export function openings(index, points) {
  const rings = rims(index).map(ring => ring.map(i => points[i]))
  const [neck, a, b, hem] = rings.sort((a, b) => mean(b).y - mean(a).y)
  return { neck, sleeves: mean(a).x < mean(b).x ? [a, b] : [b, a], hem }
}

/** The rim of the neck of a shirt. */
export const neckOf = (index, points) => openings(index, points).neck

// Follow the front of the chest at each stitch of the placket.
export function frontAt(index, points, width) {
  const strip = []
  for (let i = 0; i < index.length; i += 3) {
    const tri = [points[index[i]], points[index[i+1]], points[index[i+2]]]
    if (tri.some(p => p.x <= width) && tri.some(p => p.x >= -width)) strip.push(tri)
  }
  return (x, y) => {
    let z = -Infinity
    for (const [a, b, c] of strip) {
      const d = (b.x-a.x)*(c.y-a.y) - (b.y-a.y)*(c.x-a.x)
      if (!d) continue
      const u = ((x-a.x)*(c.y-a.y) - (y-a.y)*(c.x-a.x))/d
      const v = ((b.x-a.x)*(y-a.y) - (b.y-a.y)*(x-a.x))/d
      if (u >= -1e-6 && v >= -1e-6 && u+v <= 1.000001) z = Math.max(z, a.z + u*(b.z-a.z) + v*(c.z-a.z))
    }
    return z
  }
}

// A continuous stand sewn to the shirt. Measure outwards from inside the
// neck so the underside of the chin cannot be mistaken for the throat.
function* fastened(part, rim, centre, ink, mm, z, fit, spent) {
  const { skin, index, length, wing, anchors, snug, flat } = fit, wall = [], faces = []
  for (let i = 0; i < index.length; i += 3) {
    if (!(i % 768) && spent()) yield
    const a = skin[index[i]]
    if (Math.abs(a.y - centre.y) < 120*mm && Math.abs(a.x) < 160*mm) {
      faces.push(i)
      wall.push(...a.toArray(), ...skin[index[i+1]].toArray(), ...skin[index[i+2]].toArray())
    }
  }
  const stand = yield* mapped(rim, p => {
    const way = new Vector3(p.x-centre.x, 0, p.z-centre.z).normalize()
    const front = Math.max(0, way.z)
    const high = p.y + mm*(26 + front*(6 + 14*length))
    const at = (y, ease) => {
      const o = new Vector3(centre.x, y, centre.z), contact = {}, r = hit(wall, o, way, contact)
      const q = o.addScaledVector(way, Number.isFinite(r) ? r + ease*mm : Math.hypot(p.x-centre.x, p.z-centre.z))
      // Match the exact surface triangle when the head bows or turns.
      if (contact.weights) anchors.set(q, contact.weights.map((w, k) => [index[faces[contact.face]+k], w]))
      return q
    }
    const edge = at(high, 4), mid = at((p.y+high)/2, 5)
    const roll = edge.clone().addScaledVector(way, 3*mm)
    roll.y -= mm
    return { p, way, mid, edge, roll }
  }, spent)
  panel(part, [
    stand.map(({ p }) => [p, ink(.72)]),
    stand.map(({ mid }) => [mid, ink(.86)]),
    stand.map(({ edge }) => [edge, ink(1)]),
    stand.map(({ roll, edge }) => [roll, ink(.94), edge])
  ])
  // The shirt dips below the throat here. Continue the band over the
  // seam onto the placket, just as the open collar covers its sides.
  const bib = [...stand.slice(-4), ...stand.slice(0, 5)]
  panel(part, [
    bib.map(({ mid }) => [mid, ink(.87)]),
    bib.map(({ p, mid }) => {
      const q = p.clone()
      q.z = Math.max(q.z + 2*mm, mid.z)
      return [q, ink(.9), p]
    }),
    bib.map(({ p }) => {
      const q = p.clone()
      q.y -= 12*mm
      q.z = z(q.x, q.y) + 2*mm
      return [q, ink(.83), p]
    })
  ], false)
  fit.throat = stand[0].edge
  // Leave the buttoned band visible behind the knot. A wing collar turns
  // down only at its two tips. A regular collar folds all the way round.
  const leaves = wing ? [stand.slice(1, 6), stand.slice(-5)] : [stand.slice(1)]
  for (const leaf of leaves) {
    const ends = leaf.map(({ p, way, roll }, i) => {
      const along = Math.min(i, leaf.length-1-i)
      const tip = Math.max(0, 1 - along/5)
      const q = p.clone().addScaledVector(way, (snug ? 1 : 6)*mm)
      q.x += Math.sign(p.x)*tip*(snug ? 5 : 26)*mm
      q.y -= (tip*34 - 4)*mm
      if (wing) {
        const f = way.z
        q.lerp(roll, 1 - f*.65)
        q.y = roll.y - mm*(6 + 23*tip)
        q.x += Math.sign(p.x)*12*tip*mm
      }
      if (way.z > 0) q.z = Math.max(q.z, z(q.x, q.y) + (snug ? 2 : 7)*mm)
      return q
    })
    panel(part, [
      leaf.map(({ roll, edge }) => [roll, ink(1), edge]),
      leaf.map(({ p, roll, way, mid }, i) => [snug ? p : roll.clone().lerp(ends[i], .5).addScaledVector(way, (flat ? 2 : 5)*mm), ink(.94), mid]),
      ends.map((q, i) => [q, ink(.83), leaf[i].p]),
      ends.map((q, i) => [q.clone().addScaledVector(leaf[i].way, -2*mm), ink(.47), leaf[i].p])
    ], false)
  }
}

// UntappdBolaget's standing collar, turnover and cuff bands, sized on the
// openings of this particular shirt. Dimensions in mm at 1.75 m. `snug` keeps them close to the shirt, inside a zip jacket.
function* tailoring(part, index, points, { neck, sleeves, hem, sleeveDye }, dye, mm, buttoned, room, spent, tuck, snug, fit, studs, leans) {
  const ink = factor => dye.clone().multiplyScalar(factor)
  if (!buttoned) for (const sleeve of sleeves) {
    const centre = mean(sleeve)
    panel(part, [[18, -2, .5], [18, 5, .76], [3, 5, .72], [2, 5, 1], [0, 5, .68], [0, 0, .4]].filter((_, i) => !room || i === 1 || i === 5).map(([up, off, tone]) =>
      sleeve.map(p => {
        const q = p.clone().addScaledVector(p.clone().sub(centre).normalize(), mm*off)
        q.y += up*mm
        q.x -= Math.sign(centre.x)*up*mm*.2
        return [q, sleeveDye.clone().multiplyScalar(tone), p]
      })))
  }
  const centre = mean(neck), front = neck.filter(p => p.z > centre.z).reduce((a, b) => Math.abs(b.x) < Math.abs(a.x) ? b : a)
  const z = frontAt(index, points, 125*mm)
  const start = neck.indexOf(front)
  const around = [...neck.slice(start), ...neck.slice(0, start+1)]
  if (fit) yield* fastened(part, around.slice(0, -1), centre, ink, mm, z, fit, spent)
  else panel(part, yield* mapped([[0, 0, .58], [26, -5, .67], [27, -2, 1], [24, 2, .9], [0, snug ? 9 : 19, .78], [-2, snug ? 8 : 18, .46]], ([up, off, tone], row) =>
    around.map((p, i) => {
      const along = Math.min(i, neck.length-i)
      const point = Math.max(0, 1 - Math.abs(along-1)/5)
      const edge = i === 0 || i === neck.length
      const fold = row >= 4 ? point : 0
      // Behind, its leaf lies inside the collar of a blazer.
      const within = leans && row >= 4 ? 11*Math.min(1, Math.max(0, .5 - (p.z - centre.z)/(50*mm))) : 0
      const q = p.clone().addScaledVector(new Vector3(p.x-centre.x, 0, p.z-centre.z).normalize(), mm*(off - within + (snug ? 0 : fold*13)) - (leans?.(p) ?? 0)*Math.max(0, up)/27)
      if (edge) q.x += (i ? 1 : -1)*mm*(row >= 4 ? 9 : row ? 12 : 0)
      else q.x += Math.sign(p.x)*mm*fold*(snug ? 2 : 25)
      q.y += mm*(up - fold*(edge ? 5 : snug ? 24 : buttoned ? 48 : 35))
      if (row >= 4 && p.z > centre.z) q.z = Math.max(q.z, z(q.x, q.y) + (row === 4 ? 7 : 5)*mm*(snug ? .4 : 1))
      return [q, ink(tone), p]
    }), spent), false)

  const top = Math.min(...neck.map(p => p.y)) - 4*mm
  const bottom = buttoned ? tuck ? tuck.waist - 8*mm : Math.max(...hem.filter(p => p.z > centre.z && Math.abs(p.x) < 40*mm).map(p => p.y)) + 2*mm : top - 120*mm
  const rows = room ? (buttoned ? 20 : 6) : buttoned ? 100 : 24
  const ys = tuck && buttoned
    ? [...Array.from({ length: rows - 1 }, (_, i) => top + (tuck.waist + mm - top)*i/(rows - 2)), tuck.waist, bottom]
    : Array.from({ length: rows + 1 }, (_, i) => top + (bottom - top)*i/rows)
  const stitch = (x, y, lift) => {
    const at = z(x, y) + mm*lift*(snug ? .5 : 1)
    if (tuck && buttoned && y <= tuck.waist) {
      const [ix, iz] = tuck.inside(x, at)
      return new Vector3(ix, y, iz)
    }
    return new Vector3(x, y, at)
  }
  panel(part, yield* mapped(ys, y =>
    (room ? [-12, 0, 12] : [-14, -12, 0, 12, 14]).map(x => [stitch(x*mm, y, Math.abs(x) === 14 ? 1 : 3), ink(Math.abs(x) === 14 ? .4 : .84)]), spent), false)
  const drops = buttoned ? Array.from({ length: 7 }, (_, i) => 25 + i*((top-bottom)/mm - 85)/6) : [23, 60, 97]
  for (const drop of drops) {
    if (spent()) yield
    const length = room ? 6 : 16
    const row = (radius, lift, colour) => Array.from({ length }, (_, i) => {
      const a = i*turn/length
      return [stitch(mm*radius*Math.sin(a), top-mm*(drop-radius*Math.cos(a)), lift), new Color(colour)]
    })
    if (studs) panel(part, [row(5, 2, 0x393026), row(5, 6, 0xd8b676), row(4, 6, 0x1d1b19), row(.1, 7, 0x09090c)])
    else panel(part, room ? [row(6, 2, 0x645b51), row(6, 6, 0xf3ebda), row(1, 6, 0xe7d5b1)] : [row(6, 2, 0x645b51), row(6, 5, 0xcac1aa), row(5, 6, 0xf3ebda), row(1, 6, 0xe7d5b1), row(.8, 3, 0x514b44)])
  }
}

// Take the elbow and forearm radii from the skin below each sleeve. The
// upper row is the shirt's actual cut, including its slope. The last rows
// turn back over the cloth in the bar's double roll (8 mm over 29 mm).
// At room distance it has fewer rows but keeps those round the elbow, where a sharp bend tore a coarser cut open.
// `up` rolls it so many mm higher: the cloth above the roll is shorter, the roll itself the same.
// The cut ends higher over the elbow on a slim arm. The rows round the elbow follow it, or the cloth turns inside out in a sharp bend.
const toElbow = 45
function* roll(part, sleeve, skin, dye, mm, low, spent, up, elbow) {
  const centre = mean(sleeve), side = Math.sign(centre.x), lower = Math.min(14, Math.max(0, (centre.y - elbow.y)/mm - 63))
  const arm = skin.filter(p => Math.sign(p.x) === side && Math.abs(p.y-centre.y) < 230*mm)
  const angles = sleeve.map(p => Math.atan2(p.x-centre.x, p.z-centre.z))
  const rows = [sleeve.map(p => [p, dye])]
  for (const [drop, extra, tone] of [[35, 10, .94], [66, 12, 1], [92, 9, .92], [118, 11, 1], [140, 10, .8],
    [140, 18, .72], [145, 19, .98], [154, 19, .92], [155, 17, .7], [157, 19, 1], [169, 19, .9], [171, 10, .52]].filter(([drop], i) => !low || [35, 66, 92, 118, 171].includes(drop) || i === 5)) {
    if (spent()) yield
    const y = centre.y-(drop > 118 ? drop-up : drop*(118-up)/118 + lower*Math.min(1, drop/66))*mm, slab = arm.filter(p => Math.abs(p.y-y) < 28*mm)
    const range = key => {
      const values = slab.map(p => p[key]), low = Math.min(...values), high = Math.max(...values)
      return [(low+high)/2, (high-low)/2 + extra*mm]
    }
    const [x, width] = range('x'), [z, depth] = range('z')
    rows.push(angles.map(a => [new Vector3(x+width*Math.sin(a), y, z+depth*Math.cos(a)), dye.clone().multiplyScalar(tone)]))
  }
  panel(part, rows)
}

// Follow the surface from a free edge to the fitted rows. Walking over
// triangles keeps a sleeve from picking up weights on the nearby chest.
export function* hang(root, piece, points, edge, kind, bone, depth, spent, extra = 0) {
  const centre = mean(edge.map(i => points[i]))
  const joint = kind === 'hem' ? 'hips' : (centre.x < 0 ? 'right' : 'left') + bone
  const mark = clothPanel(root, kind, centre, { joint })
  const neighbours = points.map(() => []), index = piece.geometry.index.array
  for (let i = 0; i < index.length; i += 3) for (let k = 0; k < 3; k++) {
    if (!(i % 768) && spent()) yield
    const a = index[i+k], b = index[i+(k+1)%3]
    neighbours[a].push(b)
    neighbours[b].push(a)
  }
  const queue = [...edge], seen = new Set(queue)
  const paint = (mesh, i, p) => mark(mesh, i, 1 - (p.y-centre.y-extra)/depth, p)
  for (const i of queue) {
    if (spent()) yield
    const point = points[i]
    if (point.y >= centre.y+depth+extra) continue
    paint(piece, i, point)
    for (const j of neighbours[i]) if (!seen.has(j)) {
      seen.add(j)
      queue.push(j)
    }
  }
  return paint
}

// A roll of cloth with a narrower hollow along one edge. Distances in mm.
function fold(distance, width) {
  const t = distance/width
  return Math.exp(-t*t) - .65*Math.exp(-2*(t + 1.15)**2)
}

// Dress the existing surface before sewing the edges and cutting the jacket
// from it. Leave the neckline, placket and last few cm over the hips alone.
function drapeShirt(shirt, mm) {
  const { geometry } = shirt, { position, normal } = geometry.attributes
  const points = vertices(shirt), { sleeves, hem } = openings(geometry.index.array, points)
  const cuffs = sleeves.map(mean), waist = mean(hem).y, edges = new Set(sleeves.flat())
  const out = new Vector3()
  for (const [i, p] of points.entries()) {
    // The slant of the rim determines the rows available above the elbow.
    if (edges.has(p)) continue
    const cuff = cuffs[Number(p.x > 0)], side = Math.sign(p.x)
    const x = Math.abs(p.x)/mm, up = (p.y - waist)/mm, arm = (p.y - cuff.y)/mm
    // Across the shoulder and down the outside of the upper arm. Taper
    // towards the arm without pulling the inside wall into the armpit.
    const across = x - Math.abs(cuff.x)/mm + .19*arm
    const sleeve = smooth(across, -46, 22)*smooth(arm, 0, 68)*(1 - smooth(arm, 175, 260))
    const panel = smooth(x, 25, 106)*(1 - smooth(across, -62, -6))
    const pull = fold(arm - 92 - .72*(x - 154), 21) + .55*fold(arm - 58 - .47*(x - 154), 16)
    const bunch = fold(up - 132 - .37*(x - 90) - 16*side, 23) + .85*fold(up - 81 + .29*(x - 90), 18)
    const lift = panel*(6*pull + 10*bunch*smooth(up, 40, 84))
    p.addScaledVector(out.fromBufferAttribute(normal, i), lift*mm)
    p.x -= side*sleeve*7*mm
    p.z -= sleeve*.055*(p.z - cuff.z)
    position.setXYZ(i, p.x, p.y, p.z)
  }
  geometry.computeVertexNormals()
}

/** The vertices of a short sleeve from its rim to just under the armpit, and how far up that is. */
export function upSleeve(index, points, ring, mm) {
  const at = new Map(points.map((p, i) => [p, i])), next = points.map(() => []), rim = mean(ring).y, low = Math.min(...ring.map(p => p.y)) - 20*mm
  for (let i = 0; i < index.length; i += 3) for (let k = 0; k < 3; k++) next[index[i + k]].push(index[i + (k + 1)%3], index[i + (k + 2)%3])
  let reach = 133, seen
  do {
    reach -= 8
    const queue = ring.map(p => at.get(p))
    seen = new Set(queue)
    for (const i of queue) for (const j of next[i]) if (!seen.has(j) && points[j].y < rim + reach*mm) { seen.add(j); queue.push(j) }
    // Past the armpit the walk comes down the side of the body, so stop short of it.
  } while (reach > 40 && [...seen].some(i => points[i].y < low))
  return { reach, seen, level: rim + reach*mm }
}

// The short sleeve flares at its rim. Where the cloth goes on to the wrist, draw that rim in
// round the arm and ease it out to the fitted shoulder. Walk from the rim, so the chest beside it stays.
function taperSleeves(shirt, mm) {
  const { geometry } = shirt, { position } = geometry.attributes, index = geometry.index.array, points = vertices(shirt)
  for (const ring of openings(index, points).sleeves) {
    const rim = mean(ring), side = Math.sign(rim.x), { reach, seen } = upSleeve(index, points, ring, mm)
    for (const i of seen) {
      const p = points[i], up = (p.y - rim.y)/mm, draw = .24*(1 - smooth(up, -25, reach))
      // The arm leans out from the shoulder, so its middle moves in on the way up.
      const x = rim.x - side*.19*up*mm
      position.setX(i, p.x + (x - p.x)*draw)
      position.setZ(i, p.z + (rim.z - p.z)*draw)
    }
  }
  geometry.computeVertexNormals()
}

// Trousers are cut from flat cloth, so they do not follow the leg. Work on the
// fitted surface in its standing rest pose, in metres, keeping every vertex,
// triangle and bone weight. `worn` holds what the hem has to clear: shoes or feet.
//  · The crotch seam drops and the fly spans the groin from thigh to thigh.
//  · Cloth hangs from the seat, hip and thigh, and bridges the hollow of the knee.
//  · Below the calf the leg is a straight tube to an oval hem that rests on the
//    instep and reaches down over the heel: the break.
// Under a shirt and at the waistband the cloth stays where it was fitted:
// `cover` is the height of the shirt's hem.
const smooth = (x, a, b) => { const t = Math.min(1, Math.max(0, (x-a)/(b-a))); return t*t*(3 - 2*t) }
function* cutTrousers(piece, worn, size, cover, stored, spent, hemOnly, loose) {
  const g = piece.geometry, index = g.index.array, old = vertices(piece), n = old.length
  const { skinIndex, skinWeight } = g.attributes
  const feet = worn.flatMap(vertices), drops = worn.map(part => onCloth(part).cast)
  const rings = rims(index).sort((a, b) => mean(a.map(i => old[i])).y - mean(b.map(i => old[i])).y)
  if (rings.length !== 3) return
  const saddle = old.filter(p => Math.abs(p.x) < .012*size)
  if (!saddle.length) return
  const crotch = Math.min(...saddle.map(p => p.y)), mm = size/1000
  const fixed = new Set(rings[2]), ceiling = Math.min(cover, mean(rings[2].map(i => old[i])).y - 10*mm)
  const free = y => 1 - smooth(y, ceiling - 70*mm, ceiling - 20*mm)
  // 22 mm of drop under the body, fading into the inner thighs and the fly.
  const base = old.map(p => {
    const w = Math.exp(-((p.x/(50*mm))**2))*(1 - smooth(p.y, crotch + 20*mm, crotch + 120*mm))*smooth(p.y, crotch - 80*mm, crotch - 10*mm)
    return new Vector3(p.x, p.y - 22*mm*w, p.z)
  })
  const next = base.map(p => p.clone()), folds = new Float32Array(2*n)
  for (const side of [1, -1]) {
    const rim = rings.slice(0, 2).find(r => mean(r.map(i => old[i])).x*side > 0)
    const rimY = mean(rim.map(i => old[i])).y, calf = rimY + 220*mm, knee = rimY + 440*mm
    const own = [], above = [], hemmed = new Set(rim)
    const rimStored = stored && rim.reduce((sum, i) => sum + stored[i], 0)/rim.length
    for (let i = 0; i < n; i++) if (base[i].x*side > 1e-6) (base[i].y < crotch + 20*mm ? own : above).push(i)
    // The middle of the leg at each height, from the extent of its cloth.
    const step = 20*mm, levels = []
    for (let y = rimY + 70*mm; y < crotch - 25*mm; y += step) {
      if (spent()) yield
      const band = own.filter(i => Math.abs(base[i].y - y) < step)
      const span = key => { const v = band.map(i => base[i][key]); return (Math.min(...v) + Math.max(...v))/2 }
      levels.push([y, span('x'), span('z')])
    }
    const centre = y => {
      const f = Math.min(levels.length - 1, Math.max(0, (y - levels[0][0])/step)), k = Math.min(levels.length - 2, Math.floor(f)), w = f - k
      return [levels[k][1] + (levels[k+1][1] - levels[k][1])*w, levels[k][2] + (levels[k+1][2] - levels[k][2])*w]
    }
    const rel = new Map()
    for (const i of [...own, ...above]) {
      const [x, z] = centre(base[i].y), dx = base[i].x - x, dz = base[i].z - z, r = Math.hypot(dx, dz) || 1e-9
      rel.set(i, [dx, dz, r])
    }
    // How far the cloth stands out towards (ux, uz) at a height: what hangs
    // from above comes in slowly, what is held up from below more steeply.
    // The fitted cloth stood 18 mm off the calf and 13 mm off the knee, so
    // 8 mm of that can go. Then the leg runs straight from thigh to calf.
    const spare = y => loose ? 0 : 8*mm*(1 - smooth(y, knee - 60*mm, knee + 150*mm))
    // Wide legs are let out from the thigh to the knee and hang on from there in a few soft folds.
    const wave = (ux, uz) => { const a = Math.atan2(ux*side, uz); return .55*Math.sin(5*a + 1.1) + .45*Math.sin(8*a + 2.6*side) }
    const room = (y, ux, uz) => {
      if (!loose) return 0
      const up = (y - calf)/(crotch - calf)
      return (34 + 9*wave(ux, uz)*(1 - smooth(up, .35, .85)))*mm*(1 - smooth(up, .6, 1.05))
    }
    const sources = [...own, ...above].filter(i => base[i].y > rimY + 75*mm)
    const reach = (y, ux, uz) => {
      let most = -Infinity
      for (const j of sources) {
        const [dx, dz, r] = rel.get(j), along = dx*ux + dz*uz
        if (along < .3*r) continue
        const dy = base[j].y - y, fall = .045 + .17*smooth(base[j].y, crotch - 120*mm, crotch + 40*mm)
        most = Math.max(most, along - spare(base[j].y) - (dy > 0 ? fall*dy : -.3*dy))
      }
      return most
    }
    // The hem: an oval round the ankle that takes in the heel and both sides
    // of the shoe. In front the shoe goes on, so the cloth rests on the instep.
    const [ax, az] = centre(rimY + 70*mm), hemX = ax, hemZ = az + 8*mm, turns = 24
    const around = feet.filter(p => p.x*side > 0 && p.z - hemZ < 45*mm && p.y < rimY + 30*mm)
    const girth = Array.from({ length: turns }, (_, k) => {
      const a = k*turn/turns, ux = Math.sin(a), uz = Math.cos(a)
      const [beside, ahead, behind] = loose ? [112, 116, 106] : [56, 84, 78]
      let r = 1/((Math.abs(ux)/(beside*mm))**2.2 + (Math.abs(uz)/((uz > 0 ? ahead : behind)*mm))**2.2)**(1/2.2) + (loose ? 9*mm*wave(ux, uz) : 0)
      if (uz < .45) for (const p of around) r = Math.max(r, (p.x - hemX)*ux + (p.z - hemZ)*uz + 9*mm)
      return r
    })
    const even = ring => {
      for (let pass = 0; pass < 2; pass++) {
        const was = [...ring]
        for (let k = 0; k < turns; k++) ring[k] = Math.max(was[k], (was[(k+turns-1)%turns] + 2*was[k] + was[(k+1)%turns])/4)
      }
      return ring
    }
    even(girth)
    // Straight down onto the shoe, under the edge and a little to either side of it.
    const down = new Vector3(0, -1, 0)
    const rest = even(yield* mapped(girth, (r, k) => {
      const a = k*turn/turns, ux = Math.sin(a), uz = Math.cos(a)
      let high = 30*mm
      for (const off of [-8*mm, 0, 10*mm]) for (const drop of drops) {
        const hit = drop(new Vector3(hemX + (r + off)*ux, rimY + 120*mm, hemZ + (r + off)*uz), down, rimY + 120*mm)
        if (hit) high = Math.max(high, hit.at.y + 4*mm)
      }
      return high
    }, spent))
    const round = (ring, ux, uz) => {
      const f = ((Math.atan2(ux, uz)/turn % 1) + 1) % 1*turns, k = Math.floor(f)
      return ring[k%turns] + (ring[(k+1)%turns] - ring[k%turns])*(f - k)
    }
    const oval = (ux, uz) => round(girth, ux, uz), hemAt = (ux, uz) => round(rest, ux, uz)
    const support = (y, ux, uz) => {
      let most = -Infinity
      for (const j of own) if (Math.abs(old[j].y - y) < 22*mm) most = Math.max(most, old[j].x*ux + old[j].z*uz)
      return most
    }
    // Wide legs keep to their own side of the middle.
    const apart = p => { const near = p.x*side, least = 7*mm; if (near < 4*least) p.x = side*least*(1 + 3*Math.exp((near - 4*least)/(3*least))) }
    const [cx, cz] = centre(calf)
    // Which bones carry the cuff and the cloth over the calf.
    const lead = of => { const i = of.reduce((a, b) => old[b].y < old[a].y ? b : a); return skinIndex?.getX(i) }
    const foot = lead(rim), shin = lead(own.filter(i => old[i].y > calf))
    for (const i of own) {
      if (spent()) yield
      const p = base[i], [dx, dz, r] = rel.get(i), ux = dx/r, uz = dz/r
      // Pin the folds to the cut. The back of the knee compresses as
      // the leg bends, while the front stays taut over the kneecap.
      const bend = (p.y - knee)/mm, rise = (p.y - crotch)/mm, across = side*dx/mm
      const kneeFold = (1 - smooth(uz, .25, 1))*fold(bend + .45*across - 18, 30)
        + .8*fold(bend - .36*across + 52 + 8*side, 23)
      const thigh = Math.max(0, uz)*(fold(rise - .38*across + 31, 20) + .65*fold(rise + .24*across + 82, 22))
      const shoe = Math.max(0, uz)*fold((p.y - rimY)/mm - 109 + .36*across, 23)
      if (!hemmed.has(i)) {
        const depth = (6*kneeFold + 9*thigh + 8*shoe)*mm*free(p.y)
        folds[2*i] = depth*ux
        folds[2*i+1] = depth*uz
      }
      // The hem goes half the way with the foot and the rest hangs from the shin. It is shared out by
      // where the vertex lies on the stored shape, so every build ties its hems to the bones alike.
      if (stored && shin !== undefined && stored[i] - rimStored < 216) {
        const share = Math.round(128*(1 - smooth(hemmed.has(i) ? 0 : 1.2*(stored[i] - rimStored + 4), 0, 110)))
        skinIndex.setXYZW(i, shin, share ? foot : 0, 0, 0)
        skinWeight.array.set([255 - share, share, 0, 0], 4*i)
      }
      if (p.y > calf) {
        const leg = (1 - smooth(p.y, crotch - 60*mm, crotch + 20*mm))*free(p.y)
        const out = Math.max(r - spare(p.y), reach(p.y, ux, uz)) + 3*mm + room(p.y, ux, uz) - r
        next[i].x += out*ux*leg
        next[i].z += out*uz*leg
        if (loose) apart(next[i])
        continue
      }
      const t = hemmed.has(i) ? 1 : Math.min(1, (calf - p.y)/(calf - rimY + 4*mm)), hem = hemAt(ux, uz)
      const y = calf - t*(calf - hem), wide = reach(calf, ux, uz) + 3*mm + room(calf, ux, uz), r1 = oval(ux, uz)
      // The break: the cloth is a little long in front, so it rolls out over the
      // shoe and folds in above that.
      const lap = Math.max(0, uz)**2*(4*mm*Math.exp(-(((y - hem - 16*mm)/(12*mm))**2)) - 6*mm*Math.exp(-(((y - hem - 46*mm)/(16*mm))**2)))
      const out = wide + (r1 - wide)*t + lap
      let x = cx + (hemX - cx)*t + out*ux, z = cz + (hemZ - cz)*t + out*uz
      // Never inside the calf: the fitted cloth stood 18 mm off the skin there.
      if (y > rimY + 90*mm) {
        const short = support(y, ux, uz) - 9*mm - (x*ux + z*uz)
        if (short > 0) { x += short*ux; z += short*uz }
      }
      next[i].set(x, y, z)
      if (loose) apart(next[i])
      // Without the stored shape the hem is shared out by its own height.
      if (!stored && shin !== undefined) {
        const share = Math.round(128*(1 - smooth(y, hem, hem + 110*mm)))
        skinIndex.setXYZW(i, shin, share ? foot : 0, 0, 0)
        skinWeight.array.set([255 - share, share, 0, 0], 4*i)
      }
    }
  }
  // Seat and fly: across the hollows between the buttocks, under them and in the groin.
  const pelvis = []
  for (let i = 0; i < n; i++) if (base[i].y > crotch - 60*mm) pelvis.push(i)
  const middle = mean(pelvis.map(i => base[i])).z
  for (const i of pelvis) {
    if (spent()) yield
    const p = base[i], way = p.z > middle ? 1 : -1
    const w = smooth(p.y, crotch - 60*mm, crotch)*free(p.y)
    if (!w || fixed.has(i)) continue
    let most = way*p.z
    for (const j of pelvis) {
      const q = base[j]
      if ((q.z - middle)*way <= 0) continue
      const dy = q.y - p.y
      most = Math.max(most, way*q.z - (way > 0 ? .02 : .05)*Math.abs(q.x - p.x) - (dy > 0 ? (way > 0 ? .12 : .28)*dy : -.5*dy))
    }
    next[i].z += way*(most - way*p.z)*w
  }
  // Even out the steps between neighbours, leaving the waist where it meets the body.
  const near = old.map(() => new Set())
  for (let i = 0; i < index.length; i += 3) for (let k = 0; k < 3; k++) {
    near[index[i+k]].add(index[i+(k+1)%3])
    near[index[i+(k+1)%3]].add(index[i+k])
  }
  let move = next.map((p, i) => p.clone().sub(old[i]))
  for (let pass = 0; pass < 3; pass++) move = yield* mapped(move, (m, i) => {
    if (fixed.has(i)) return m
    const sum = m.clone().multiplyScalar(2)
    for (const j of near[i]) sum.add(move[j])
    return sum.divideScalar(near[i].size + 2)
  }, spent)
  // The fly lies flat: melt what is left of the groin into the cloth around it.
  let cut = old.map((p, i) => p.clone().add(move[i]))
  const flat = cut.map(p => p.z > middle ? Math.exp(-((p.x/(75*mm))**4))*smooth(p.y, crotch - 90*mm, crotch - 30*mm)*(1 - smooth(p.y, crotch + 90*mm, crotch + 150*mm))*free(p.y) : 0)
  for (let pass = 0; pass < 8; pass++) cut = yield* mapped(cut, (p, i) => {
    if (!flat[i] || fixed.has(i)) return p
    const sum = new Vector3()
    for (const j of near[i]) sum.add(cut[j])
    return p.clone().lerp(sum.divideScalar(near[i].size), .6*flat[i])
  }, spent)
  if (spent()) yield
  // Keep the ridges out of the smoothing passes above.
  // Keep the gap between the legs open. The inseam ends where the cloth
  // first reaches within 12 mm of the centre line (sewTrousers).
  for (let i = 0; i < n; i++) {
    const aside = smooth(Math.abs(cut[i].x)/mm, 18, 54)
    cut[i].x += aside*folds[2*i]
    cut[i].z += aside*folds[2*i+1]
  }
  const { position } = g.attributes
  for (let i = 0; i < n; i++) {
    // Under a skirt the leggings keep their original fit above the ankle.
    const p = hemOnly ? cut[i].lerp(old[i], smooth(old[i].y, 100*mm, 240*mm)) : cut[i]
    position.setXYZ(i, p.x, p.y, p.z)
  }
  position.needsUpdate = true
  g.computeVertexNormals()
}

// The nearest cloth along a ray, with the smooth normal there. `tie` gives a
// point found this way the bones of its own triangle, so it bends with the cloth.
function onCloth(piece) {
  const points = vertices(piece), index = piece.geometry.index.array, { normal, skinIndex, skinWeight } = piece.geometry.attributes
  const found = new Map()
  const tie = at => {
    const share = new Map()
    for (const [i, w] of found.get(at)) for (let k = 4*i; k < 4*i+4; k++) {
      share.set(skinIndex.array[k], (share.get(skinIndex.array[k]) ?? 0) + w*skinWeight.array[k])
    }
    const most = [...share].sort((a, b) => b[1]-a[1]).slice(0, 4)
    while (most.length < 4) most.push([0, 0])
    const total = most.reduce((sum, [, w]) => sum+w, 0), weights = most.map(([, w]) => Math.round(w/total*255))
    weights[0] += 255 - weights.reduce((sum, w) => sum+w, 0)
    return [most.map(([b], i) => weights[i] ? b : 0), weights]
  }
  const faces = []
  for (let i = 0; i < index.length; i += 3) {
    const a = points[index[i]], e1 = points[index[i+1]].clone().sub(a), e2 = points[index[i+2]].clone().sub(a)
    faces.push([a, e1, e2, i])
  }
  const h = new Vector3(), s = new Vector3(), q = new Vector3()
  const cast = (origin, way, far = .6) => {
    let best = far, hit
    for (const [a, e1, e2, i] of faces) {
      const det = e1.dot(h.crossVectors(way, e2))
      if (Math.abs(det) < 1e-12) continue
      const u = s.subVectors(origin, a).dot(h)/det
      if (u < 0 || u > 1) continue
      const v = way.dot(q.crossVectors(s, e1))/det
      if (v < 0 || u + v > 1) continue
      const t = e2.dot(q)/det
      if (t > 1e-6 && t < best) { best = t; hit = [i, u, v] }
    }
    if (!hit) return null
    const [i, u, v] = hit, n = new Vector3(), corners = [[index[i], 1-u-v], [index[i+1], u], [index[i+2], v]]
    for (const [k, w] of corners) n.addScaledVector(q.fromBufferAttribute(normal, k), w)
    const at = origin.clone().addScaledVector(way, best)
    found.set(at, corners)
    return { at, out: n.normalize() }
  }
  return { cast, tie }
}

// What a tailor adds to the cut: felled side seams and inseams, a fly, front and
// back pockets and, where no shirt hangs over it, a waistband with its button and
// loops. Jeans get a yoke, patch pockets and ochre thread. Dimensions in mm at 1.75 m.
// Nothing is sewn above `hem`, where a shirt hangs over the trousers.
function* sewTrousers(part, piece, cast, size, jeans, hem, spent) {
  const points = vertices(piece), mm = size/1000
  const dye = piece.material.color, ink = tone => dye.clone().multiplyScalar(tone)
  const thread = jeans ? dye.clone().lerp(new Color(0xc98a2e), .45) : ink(1.16)
  const rings = rims(piece.geometry.index.array).map(ring => ring.map(i => points[i])).sort((a, b) => mean(a).y - mean(b).y)
  const waist = rings[2], middle = mean(waist), floor = Math.min(...rings[0].map(p => p.y), ...rings[1].map(p => p.y))
  const crotch = Math.min(...points.filter(p => Math.abs(p.x) < 12*mm).map(p => p.y))
  // Along a line of stitches: each [across, lift, colour] of the profile, laid on the cloth.
  const run = (hits, profile, closed = false) => {
    const line = hits.filter(hit => hit && hit.at.y < hem - 8*mm)
    if (line.length < 2) return
    panel(part, line.map((hit, k) => {
      const along = line[Math.min(line.length-1, k+1)].at.clone().sub(line[Math.max(0, k-1)].at)
      const across = along.cross(hit.out).normalize()
      return profile.map(([off, lift, colour]) => [hit.at.clone().addScaledVector(across, off*mm).addScaledVector(hit.out, lift*mm), colour, hit.at])
    }), closed)
  }
  const felled = [[-5.5, .6, ink(.66)], [-2.6, 1.5, thread], [0, 1, ink(.8)], [2.6, 1.5, thread], [5.5, .6, ink(.66)]]
  const edge = [[-4, .6, ink(.6)], [-1.5, 1.9, ink(.94)], [1.6, 2.1, thread], [4.5, 1.2, ink(1)], [7, .6, ink(.9)]]
  const single = [[-2.4, .6, ink(.7)], [0, 1.2, thread], [2.4, .6, ink(.7)]]
  const top = y => { let best = waist[0]; for (const p of waist) if (Math.abs(p.x - y.x) + Math.abs(p.z - y.z) < Math.abs(best.x - y.x) + Math.abs(best.z - y.z)) best = p; return best.y }
  const band = 38*mm
  for (const side of [1, -1]) {
    const own = points.filter(p => p.x*side > 0)
    const inside = y => {
      const slab = own.filter(p => Math.abs(p.y - y) < 18*mm)
      if (slab.length < 4) return null
      const span = key => { const v = slab.map(p => p[key]); return (Math.min(...v) + Math.max(...v))/2 }
      return new Vector3(span('x'), y, span('z'))
    }
    const heights = []
    for (let y = floor + 6*mm; y < middle.y; y += y < floor + 110*mm ? 12*mm : 30*mm) heights.push(y)
    // Out from the middle of the leg, and from the hip above it.
    const outer = yield* mapped(heights, y => { const from = inside(y); return from && cast(from, new Vector3(side, 0, 0)) }, spent)
    run(outer.filter(hit => hit && hit.at.y < top(hit.at) - band), felled)
    run(yield* mapped(heights.filter(y => y < crotch - 14*mm), y => { const from = inside(y); return from && cast(from, new Vector3(-side, 0, 0), from.x*side - 3*mm) }, spent), felled)
    // Pockets are found from the front or the back, in the wearer's own x and y.
    const hip = Math.max(...own.filter(p => Math.abs(p.y - crotch - 150*mm) < 30*mm).map(p => p.x*side))
    const from = (x, y, way) => cast(new Vector3(side*x, y, middle.z + way), new Vector3(0, 0, -way), 1.4)
    const rise = middle.y - band
    // A slanted mouth from the waistband to the side seam, scooped on jeans.
    const mouth = yield* mapped(Array.from({ length: 11 }), (_, k) => {
      const t = k/10, x = hip - (jeans ? 96 : 52)*mm*(1 - t)**(jeans ? 1.9 : 1) - 8*mm, y = rise - 4*mm - (jeans ? 78 : 150)*mm*(jeans ? t**.75 : t)
      return from(x, y, 1)
    }, spent)
    run(side > 0 ? mouth : mouth.reverse(), edge)
    if (jeans) {
      // A patch pocket on the seat: its hemmed top, then round its five sides.
      const cx = .47*hip, y0 = rise - 84*mm, wide = 66*mm, tall = 124*mm
      const outline = [[-1, 0], [-.93, .55], [-.86, 1], [-.43, 1.07], [0, 1.14], [.43, 1.07], [.86, 1], [.93, .55], [1, 0]]
      run(yield* mapped(outline, ([u, v]) => from(cx + u*wide, y0 - v*tall, -1), spent), felled)
      run(yield* mapped([-1, -.5, 0, .5, 1], u => from(cx + u*wide, y0, -1), spent), [[-3, .6, ink(.62)], [-1, 1.7, ink(1)], [5, 1.8, ink(1)], [7.5, 1.7, thread], [10, .6, ink(.82)]])
    } else {
      // A jetted pocket: two lips and the dark between them.
      const lip = [[-5.5, .6, ink(.74)], [-2.4, 1.7, ink(1.04)], [0, .8, ink(.3)], [2.4, 1.7, ink(1.04)], [5.5, .6, ink(.74)]]
      run(yield* mapped([-1, -.5, 0, .5, 1], u => from(.5*hip + u*62*mm, rise - 66*mm, -1), spent), lip)
    }
  }
  // The fly: its folded edge down the middle and the curved row of stitches beside it.
  const front = (x, y) => cast(new Vector3(x, y, middle.z + 1), new Vector3(0, 0, -1), 1.4)
  const rise = top(new Vector3(0, 0, middle.z + 1)) - band, deep = Math.min(158*mm, rise - crotch - 30*mm)
  run(yield* mapped(Array.from({ length: 9 }), (_, k) => front(1.5*mm, rise - 2*mm - (deep + 12*mm)*k/8), spent), [[-5, .6, ink(.82)], [-1, 1.6, ink(1)], [1.5, 1.9, ink(.98)], [3, .4, ink(.5)], [5.5, .6, ink(.7)]])
  run(yield* mapped(Array.from({ length: 12 }), (_, k) => {
    const t = k/11, bend = Math.max(0, (t - .62)/.38)
    return front(36*mm*Math.sqrt(1 - bend*bend) + 2*mm*bend, rise - 3*mm - deep*(.62*Math.min(1, t/.62) + .38*Math.sin(bend*Math.PI/2)))
  }, spent), single)
  if (jeans) {
    // The yoke dips to the middle of the back.
    const back = (x, y) => cast(new Vector3(x, y, middle.z - 1), new Vector3(0, 0, 1), 1.4)
    const reach = Math.max(...points.filter(p => Math.abs(p.y - middle.y + 70*mm) < 25*mm).map(p => Math.abs(p.x))) - 6*mm
    run(yield* mapped(Array.from({ length: 17 }), (_, k) => { const u = k/8 - 1; return back(u*reach, top(new Vector3(u*reach, 0, middle.z - 1)) - band - (12 + 30*(1 - Math.abs(u)))*mm) }, spent), felled)
  }
  if (hem < Infinity) return
  // Round the waist: the band stands a little proud, with a shadow below.
  const spokes = 48, way = k => new Vector3(Math.sin(k*turn/spokes), 0, Math.cos(k*turn/spokes))
  const depth = [[1, 2.6, .8], [4, 3, 1.05], [19, 3, 1], [34, 3, 1.05], [38, 2.4, .7], [39.5, .6, .56]]
  const columns = yield* mapped(Array.from({ length: spokes }), (_, k) => {
    // Find the rim on this spoke: between two of its vertices it lies under both.
    let low = middle.y - 60*mm, high = middle.y + 40*mm
    if (!cast(new Vector3(0, low, middle.z), way(k))) return null
    for (let step = 0; step < 9; step++) {
      const y = (low + high)/2
      if (cast(new Vector3(0, y, middle.z), way(k))) low = y
      else high = y
    }
    return depth.map(([down]) => cast(new Vector3(0, low - down*mm, middle.z), way(k)))
  }, spent)
  if (columns.every(column => column && column.every(Boolean))) {
    panel(part, depth.map(([, lift, tone], row) => columns.map(column => {
      const hit = column[row]
      return [hit.at.clone().addScaledVector(hit.out, lift*mm), ink(tone), hit.at]
    })))
    // Five loops for a belt, and the button that closes the band.
    for (const k of [5, 14, 24, 34, 43]) {
      if (spent()) yield
      const loop = [1, 7, 19, 32, 43].map(down => cast(new Vector3(0, columns[k][0].at.y + (1 - down)*mm, middle.z), way(k)))
      run(loop, [[-6, 3, ink(.6)], [-4.5, 5, ink(.98)], [0, 5.4, ink(1.06)], [4.5, 5, ink(.98)], [6, 3, ink(.6)]])
    }
    const at = front(-1*mm, top(new Vector3(0, 0, middle.z + 1)) - 19*mm)
    if (at) {
      const metal = jeans ? [0x4a3c28, 0xb59a62, 0xd8c08a, 0x8f7a4c] : [.42, .7, .92, .5].map(tone => ink(tone).getHex())
      const up = new Vector3(0, 1, 0), across = up.clone().cross(at.out).normalize()
      const disc = (radius, lift, colour) => Array.from({ length: 16 }, (_, i) => {
        const a = i*turn/16
        return [at.at.clone().addScaledVector(across, mm*radius*Math.sin(a)).addScaledVector(up, mm*radius*Math.cos(a)).addScaledVector(at.out, mm*lift), new Color(colour), at.at]
      })
      panel(part, [disc(8.5, 2.8, metal[0]), disc(8.5, 4.6, metal[1]), disc(6.5, 5.4, metal[2]), disc(1, 4.8, metal[3])])
    }
  }
}

const roundNecked = top => top === 't-shirt' || top === 'long-sleeve'

/** A turned and stitched edge along the rim of a piece of cloth. */
export function* bindRim(part, ties, piece, points, ring, { dye, detail, width, offset = 0 }, each, spent) {
  const { normal, skinIndex, skinWeight } = piece.geometry.attributes
  const length = ring.length, run = [0]
  for (const [k, i] of ring.entries()) run.push(run[k] + points[i].distanceTo(points[ring[(k+1)%length]]))
  const stitches = Math.round(run[length]/.0035)
  for (let k = 0; k <= length; k++) {
    if (spent()) yield
    const i = ring[k%length], p = points[i]
    const out = new Vector3().fromBufferAttribute(normal, i)
    const along = points[ring[(k+1)%length]].clone().sub(points[ring[(k+length-1)%length]])
    const inside = new Vector3().crossVectors(out, along).normalize()
    // Fraction of binding width, height above surface in mm, dye factor.
    const profile = detail === 'low' ? [[0, 0, .76], [1, 1.8, .91]] : [[0, 0, .52], [0, 1.5, .76], [.2, 2, 1], [.85, 1.8, .91], [1, -.4, .55]]
    for (const [j, [v, lift, tone]] of profile.entries()) {
      const a = ties.length, b = a - profile.length
      part.position.push(...p.clone().addScaledVector(out, (lift + offset)/1000).addScaledVector(inside, v*width).toArray())
      part.colours.push(...dye.clone().multiplyScalar(tone).toArray())
      part.uv.push(run[k]*stitches/run[length], v)
      each?.(a, p)
      ties.push([skinIndex?.array.subarray(i*4, i*4+4), skinWeight?.array.subarray(i*4, i*4+4)])
      if (k && j) part.index.push(b-1, a-1, a, b-1, a, b)
    }
  }
}

// Fold back each raw opening onto the garment along its local tangent plane.
// Use a single draw for all turned edges. The duplicated last column closes
// the stitch repeat without changing the source cut or splitting its weights.
export function* bindEdges(root, mesh, { shirtYarn, top, sleeves, pattern, jacket, height, trousers, trouserDetail, detail, tank, shorts, loose, shoeStyle, fittedSocks }, stored, tucked, spent, tuckedTrousers = false) {
  const size = height/1.75, thread = [], cuffs = [], swing = []
  const legs = root.getObjectByName('Trousers'), shirt = root.getObjectByName('Shirt')
  const cover = shirt && !tuckedTrousers ? Math.min(...vertices(shirt).map(p => p.y)) : Infinity
  if (shirt) drapeShirt(shirt, size/1000)
  if (shirt && (jacket === 'coat' || jacket === 'none' && (top === 'button-up' ? sleeves === 'long' : top !== 't-shirt' && top !== 'polo'))) taperSleeves(shirt, size/1000)
  if (legs && !fittedSocks && (!tucked || shoeStyle === 'leather')) yield* cutTrousers(legs, ['Shoes', 'Instep', 'Feet'].flatMap(name => root.getObjectByName(name) ?? []), size, cover, stored, spent, tucked, loose)
  let front
  const part = { position: [], colours: [], uv: [], index: [] }, ties = []
  for (const name of ['Shirt', 'Trousers', 'SportsTop', 'Briefs']) {
    const piece = root.getObjectByName(name)
    if (!piece) continue
    if (spent()) yield
    const points = vertices(piece)
    const rings = rims(piece.geometry.index.array)
    // Polo and button-up collars, ribbed cuffs and rolls already enclose
    // their openings. Leave only the bottom hem on these two cuts.
    const bottom = rings.slice().sort((a, b) => mean(a.map(i => points[i])).y - mean(b.map(i => points[i])).y)[0]
    const highest = Math.max(...rings.map(r => mean(r.map(i => points[i])).y))
    for (const ring of rings) {
      // Tucked into a skirt or trousers, or the bodice of a dress, it has no hem.
      if ((tucked || tuckedTrousers) && name === 'Shirt' && ring === bottom) continue
      const centre = mean(ring.map(i => points[i]))
      // A short sleeve under a jacket is not drawn.
      if (jacket !== 'none' && name === 'Shirt' && ring !== bottom && centre.y < highest) continue
      // What is cut off later gets its edges then.
      if (name === 'Shirt' && tank && ring !== bottom || name === 'Trousers' && (shorts || fittedSocks) && centre.y < highest) continue
      let paint
      if (name === 'Shirt' && ring === bottom) {
        front = paint = yield* hang(root, piece, points, ring, 'hem', null, .18*size, spent)
      } else if (centre.y < highest && name === 'Shirt' && (top === 't-shirt' || top === 'polo')) {
        paint = yield* hang(root, piece, points, ring, 'sleeve', 'UpperArm', .083*size, spent)
        cuffs[Number(centre.x > 0)] = paint
      } else if (centre.y < highest && name === 'Trousers') {
        paint = yield* hang(root, piece, points, ring, 'trouser', 'Foot', .14*size, spent)
        swing[Number(centre.x > 0)] = paint
      }
      if (name === 'Shirt' && ring !== bottom && !(top === 't-shirt' || top === 'long-sleeve' && centre.y === highest)) continue
      // At room distance the trousers end just above the shirt's hem.
      if (name === 'Trousers' && shirt && !tuckedTrousers && detail === 'low' && centre.y === highest) continue
      const dye = name === 'Shirt' && pattern === 'two-tone' && ring !== bottom && centre.y < highest ? shirtYarn ?? secondYarn(piece.material.color) : piece.material.color
      // The short leggings curve sharply over a low shoe. Scale their binding
      // to the leg and offset the thread so it clears the bend.
      const ankle = name === 'Trousers' && centre.y < highest && tucked && shoeStyle === 'leather'
      const width = name === 'SportsTop' || name === 'Briefs' ? .006 : ankle ? .011*size : .011
      yield* bindRim(part, ties, piece, points, ring, { dye, detail, width, offset: ankle ? 1 : 0 }, paint && ((a, p) => thread.push([paint, a, p])), spent)
    }
  }
  // Twin-needle topstitch, with a dark entry point and the glint of thread.
  const pixels = new Uint8Array(8*32*4)
  for (let y = 0; y < 32; y++) for (let x = 0; x < 8; x++) {
    const shade = y === 10 || y === 22 ? x < 2 ? 110 : 255 : y === 9 || y === 21 ? 175 : 232
    pixels.set([shade, shade, shade, 255], 4*(8*y+x))
  }
  const map = Object.assign(new DataTexture(pixels, 8, 32), {
    wrapS: RepeatWrapping, magFilter: LinearFilter, minFilter: LinearMipmapLinearFilter, generateMipmaps: true, needsUpdate: true
  })
  if (spent()) yield
  const binding = yield* mesh('Bindings', part, { name: 'topstitch', side: DoubleSide, roughness: .85, map }, i => ties[i], 1)
  if (spent()) yield
  for (const [paint, i, point] of thread) paint(binding, i, point)
  if (legs && !tucked && trouserDetail !== 'low') {
    const { cast, tie } = onCloth(legs)
    const seams = yield* trim(mesh, 'Seams', 'twill', tie, part => sewTrousers(part, legs, cast, size, trousers === 'denim', cover, spent),
      (piece, anchors) => anchors.forEach((point, i) => swing[Number(point.x > 0)]?.(piece, i, point)))
    seams.material.roughness = legs.material.roughness
  }
  return (piece, anchors) => anchors.forEach((point, i) => {
    // The polo's ribbing shares its sleeve anchors. Centre buttons and
    // placket follow the front panel all the way to its lower edge.
    const paint = Math.abs(point.x) > .04*size ? cuffs[Number(point.x > 0)] : front
    paint?.(piece, i, point)
  })
}

// A flat fan can cut across the neck or through a bent thigh. Follow the
// fabric 1 mm inside, carrying its exact skin weights, and sew the rims.
export function lineHems(mesh) {
  const g = mesh.geometry, index = [...g.index.array], n = g.attributes.position.count
  const normals = g.attributes.normal.array
  for (const [name, { array, itemSize, normalized }] of Object.entries(g.attributes)) {
    const data = new array.constructor(2*array.length)
    data.set(array)
    data.set(array, array.length)
    for (let i = 0; i < array.length; i++) {
      if (name === 'position') data[array.length + i] -= .001*normals[i]
      if (name === 'normal') data[array.length + i] *= -1
    }
    g.setAttribute(name, new BufferAttribute(data, itemSize, normalized))
  }
  for (let i = index.length - 1; i >= 0; i--) index.push(n + index[i])
  for (const ring of rims(g.index.array)) for (const [i, a] of ring.entries()) {
    const b = ring[(i+1)%ring.length]
    index.push(b, a, n+a, b, n+a, n+b)
  }
  g.setIndex(index)
}

// Under a shirt the coarse trousers end just above its hem. Slope that hidden
// rim inwards, so no straight edge of the coarse shirt cuts through them.
export function tuckWaist({ geometry }, depth) {
  const { position, normal } = geometry.attributes, height = ring => ring.reduce((sum, i) => sum + position.getY(i), 0)/ring.length
  const waist = rims(geometry.index.array).reduce((a, b) => height(b) > height(a) ? b : a)
  for (const i of waist) position.setXYZ(i, position.getX(i) - depth*normal.getX(i), position.getY(i), position.getZ(i) - depth*normal.getZ(i))
}

/** Hangs the cut skirt on the figure, in one piece with its hem. Returns what skirtHanger needs to know of the cut. */
export function* sewSkirt(mesh, skirt, { name, dye, pattern, accent, low, follow, seat, coat }, spent) {
  const part = yield* skirtSurface(skirt, { low, follow, seat, coat, period: repeat(pattern) }, spent)
  const piece = yield* mesh(coat ? 'Coattails' : 'Skirt', { position: part.position, index: part.index, colours: part.tones.flatMap(t => [t, t, t]) },
    { name, color: dye, roughness: coat ? .88 : .84, side: DoubleSide }, part.tie, 1)
  if (!coat) closeSeam(piece.geometry.attributes.normal.array, part.sides)
  else {
    // Match the light across the two meshes at the hip seam.
    const normal = piece.geometry.attributes.normal
    skirt.edge.forEach(([, , n], i) => normal.setXYZ(part.seam + i, n.x, n.y, n.z))
  }
  if (pattern !== 'plain') fabric(piece, null, pattern, coat ? undefined : part.uv, accent)
  return part.keep
}

// Leave out the cloth of the shirt inside a skirt.
export function tuckShirt({ geometry }, { waist, size, inside }, pattern) {
  const { position, uv } = geometry.attributes, index = geometry.index.array, keep = [], edge = waist - .008*size
  for (let i = 0; i < index.length; i += 3) if ([0, 1, 2].some(k => position.getY(index[i+k]) > edge)) keep.push(...index.subarray(i, i+3))
  geometry.setIndex(keep)
  // Tuck the last row in behind the band of the skirt. The pattern is that of the new place, so stripes stay level.
  for (const i of new Set(keep)) if (position.getY(i) < edge) {
    const [x, z] = inside(position.getX(i), position.getZ(i))
    if (pattern !== 'plain') uv.setXY(i, uv.getX(i) + (x - position.getX(i))/repeat(pattern), uv.getY(i) + (edge - position.getY(i))/repeat(pattern))
    position.setXYZ(i, x, edge, z)
  }
}

// Mark what a layer covers. Every step before the last still sees the whole cloth and arm.
const mark = ({ geometry }, covered) => geometry.setAttribute('hidden', new BufferAttribute(Uint8Array.from(covered, Number), 1))
/** Leaves out the marked cloth or skin, in the end. Cloth from one side (1) to the other (2) crosses the opening and stays. A 5 takes every triangle it is in. */
export function dropHidden({ geometry }, compact = false) {
  const { hidden } = geometry.attributes, index = geometry.index.array, keep = []
  if (!hidden) return
  for (let i = 0; i < index.length; i += 3) {
    const sides = [0, 1, 2].map(k => hidden.getX(index[i+k]))
    if (!sides.includes(5) && (sides.includes(0) || sides.includes(1) && sides.includes(2))) keep.push(...index.subarray(i, i+3))
  }
  geometry.setIndex(keep)
  geometry.deleteAttribute('hidden')
  if (!compact) return
  const used = [...new Set(keep)].sort((a, b) => a - b), at = new Map(used.map((i, k) => [i, k]))
  for (const [name, { array, itemSize, normalized }] of Object.entries(geometry.attributes)) {
    const data = new array.constructor(used.length*itemSize)
    for (const [k, i] of used.entries()) for (let n = 0; n < itemSize; n++) data[k*itemSize + n] = array[i*itemSize + n]
    geometry.setAttribute(name, new BufferAttribute(data, itemSize, normalized))
  }
  geometry.setIndex(keep.map(i => at.get(i)))
}

/** How far inside the rim of a shirt, seen from its middle, the neck is 27 mm above a point of that rim. */
function* necking(skin, index, rim, mm, spent) {
  const centre = mean(rim), wall = []
  for (let i = 0; i < index.length; i += 3) {
    if (!(i % 768) && spent()) yield
    const face = [0, 1, 2].map(k => skin[index[i+k]])
    if (face.every(p => Math.abs(p.y - centre.y) < 120*mm && Math.abs(p.x) < 160*mm)) wall.push(...face.flatMap(p => p.toArray()))
  }
  return p => {
    const way = new Vector3(p.x - centre.x, 0, p.z - centre.z), rim = way.length(), neck = hit(wall, new Vector3(centre.x, p.y + 27*mm, centre.z), way.normalize())
    return neck < Infinity ? Math.min(34*mm, Math.max(0, rim - neck - 3*mm)) : 0
  }
}

/** The jacket over the shirt, in the shirt's own surface. `coarse` is the shirt's triangles for room distance. */
function* wearJacket(root, { jacket, bottom: lower, tails, jacketYarn, jacketPattern, pocketSquare: square, lapelFlower: flower, top, detail }, mesh, { shirt, points, cut, arms, ties, coarse, leans, dye, pocketSquareDye, facing, vest, mm }, spent) {
  const low = detail === 'low', front = frontOf(jacket, cut, mm), blazer = jacket !== 'zip', part = new Cut(), { normal } = shirt.geometry.attributes
  const normals = points.map((_, i) => new Vector3().fromBufferAttribute(normal, i)), at = new Map(points.map((p, i) => [p, i]))
  if (tails) front.seam = tails.waist
  const overSkirt = jacket === 'blazer' && (lower === 'skirt' || lower === 'dress')
  const { shell, arms: rims, bottom } = yield* jacketShell(part, { overSkirt, index: coarse ?? shirt.geometry.index.array, points, normals, front, sleeves: cut.sleeves.map(ring => ring.map(p => at.get(p))), out: tails ? 16 : blazer ? 9 : 10, low, mm }, spent)
  const facings = blazer && facing ? new Cut() : part
  if (blazer) yield* lapels(part, { shell, front, neck: cut.neck, leans, low, mm, facing: facings }, spent)
  // A hood comes out over the jacket's neck and hides a collar there.
  else if (top !== 'hoodie') yield* ribs(part, { front, neck: cut.neck, collared: !roundNecked(top), low, mm }, spent)
  for (const [i, arm] of arms.entries()) yield* sleeve(part, rims[i], arm, blazer ? { room: tails ? 13 : 8, extra: 9, tapered: !!tails, short: 12, cuff: { deep: 3, proud: .4, tone: 1 }, tone: 1, low, mm }
    : { room: 15, extra: 10, short: 6, cuff: { deep: 48, proud: -7, tone: .9 }, tone: 1, low, mm }, spent)
  if (blazer && square !== 'none') breastWelt(part, { shell, points: part.points.slice(), front, low, mm })
  const tie = tied(ties)
  const piece = yield* mesh('Jacket', part, { name: blazer ? 'suiting' : 'cotton', color: dye, ...jacketMaterial }, i => tie(part.anchors[i]), 1)
  if (jacketPattern !== 'plain') fabric(piece, null, jacketPattern, undefined, jacketYarn)
  if (tails) tails.edge = front.edge.map(i => [part.points[i], tails.first !== undefined && tie(part.anchors[i]), new Vector3().fromBufferAttribute(piece.geometry.attributes.normal, i)])
  const paint = !tails && (yield* hang(root, piece, part.points, bottom, 'hem', null, 180*mm, spent))
  const metal = new Cut()
  yield* fastenings(metal, { kind: jacket, shell, points: part.points, front, low, mm }, spent)
  const closed = yield* mesh('Fastenings', metal, { name: blazer ? 'horn' : 'zip', side: DoubleSide, roughness: .5 }, i => tie(metal.anchors[i]), 1)
  for (const [i, p] of metal.points.entries()) if (paint && p.y < front.low + 180*mm) paint(closed, i, p)
  if (blazer && facing) {
    yield* mesh('Lapels', facings, { name: 'satin', color: facing, side: DoubleSide, roughness: .42 }, i => tie(facings.anchors[i]), 1)
  }
  if (blazer && vest) {
    const panels = new Cut()
    yield* waistcoat(panels, { index: shirt.geometry.index.array, points, front, dye: vest, low, mm }, spent)
    yield* mesh('Waistcoat', panels, { name: 'suiting', ...jacketMaterial }, i => tie(panels.anchors[i]), 1)
  }
  if (blazer && square !== 'none') {
    const sq = new Cut()
    yield* pocketSquare(sq, { style: square, shell, points: part.points, front, dye: pocketSquareDye, low, mm }, spent)
    if (sq.points.length) yield* mesh('PocketSquare', sq, { name: 'silk', side: DoubleSide, roughness: .5 }, i => tie(sq.anchors[i]), 1)
  }
  if (blazer && flower !== 'none') {
    const fl = new Cut()
    yield* lapelFlower(fl, { colour: lapelFlowerColours[flower], shell, points: part.points, front, low, mm }, spent)
    if (fl.points.length) yield* mesh('LapelFlower', fl, { name: 'flower', side: DoubleSide, roughness: .65 }, i => tie(fl.anchors[i]), 1)
  }
  // The shirt shows in the opening and round the neck.
  const rim = cut.neck
  const covered = p => !(front.open(p) < (p.y > front.close - (low ? 110 : 20)*mm || blazer ? 34*mm : -1)) && !rim.some(q => q.distanceToSquared(p) < (26*mm)**2) && (p.z < front.centre.z ? 3 : p.x < 0 ? 1 : 2)
  mark(shirt, points.map(covered))
  const edges = root.getObjectByName('Bindings')
  mark(edges, vertices(edges).map(p => p.y > front.low - 60*mm && covered(p)))
  // A zip closes over the buttons. The coarse cloth hides them from where the opening is narrower than their strip.
  return p => blazer ? 0 : low && front.width(p.y) < 13*mm ? 5 : p.y < front.close - 12*mm ? 1 : 0
}

// Where the skin of an arm ends under a long sleeve, in mm below the eyes on the base shape: nearer the hand in a tight knitted cuff.
const wristLine = { loose: -732, tight: -750 }
/**
 * A coarse triangle reaches from the hand far up a long sleeve, where a turned hand pulls it out through the cloth.
 * Give it corners on the last row that the fine skin keeps, straight down the arm. `index` is the coarse list.
 */
export function shortenWrists({ geometry }, index, rest) {
  const { hidden } = geometry.attributes
  if (!hidden) return index
  const covered = i => Math.abs(rest[i][0]) > 140 && hidden.getX(i) === 3, hand = i => Math.abs(rest[i][0]) > 140 && !covered(i) && rest[i][1] < wristLine.loose
  const fine = geometry.index.array, rows = [new Set(), new Set()], swap = new Map(), place = i => new Vector3(...rest[i])
  for (let t = 0; t < fine.length; t += 3) {
    const face = [fine[t], fine[t+1], fine[t+2]]
    if (face.some(hand)) for (const i of face) if (covered(i)) rows[Number(rest[i][0] > 0)].add(i)
  }
  for (const [side, set] of rows.entries()) {
    if (!set.size) continue
    const row = [...set], centre = mean(row.map(place)), higher = mean(rest.flatMap((p, i) => covered(i) && p[0] > 0 === !!side && Math.abs(p[1] - wristLine.loose - 60) < 15 ? [place(i)] : []))
    const axis = higher.sub(centre).normalize(), round = p => p.sub(centre).addScaledVector(axis, -p.dot(axis)).normalize(), ways = row.map(i => round(place(i)))
    for (const i of new Set(index)) if (covered(i) && !set.has(i) && rest[i][0] > 0 === !!side) {
      const way = round(place(i))
      swap.set(i, row[ways.reduce((best, w, k) => w.dot(way) > ways[best].dot(way) ? k : best, 0)])
    }
  }
  const out = [], turn = ([a, b, c]) => place(b).sub(place(a)).cross(place(c).sub(place(a)))
  for (let t = 0; t < index.length; t += 3) {
    const face = [index[t], index[t+1], index[t+2]], short = face.some(hand) ? face.map(i => swap.get(i) ?? i) : face
    // Two corners on one place leave nothing, and one that passes the others would fold the skin back.
    if (short.every((i, k) => i === face[k]) || turn(short).dot(turn(face)) > 0) out.push(...short)
  }
  return out
}

/**
 * The skin round the neck runs on under the shirt. On a figure that moves its arms the shoulder lifts it through the
 * cloth beside the collar, so leave out what lies well inside. `rest` and `ring`, the rim of the neck, are on the base
 * shape in millimetres, so every body leaves out the same triangles. The throat stays down to 30 mm below the rim, where a collar opens.
 */
export function coverNeck(body, rest, ring, top) {
  const centre = mean(ring), old = body.geometry.attributes.hidden, collared = !roundNecked(top)
  const way = p => Math.atan2(p.x - centre.x, p.z - centre.z), far = p => Math.hypot(p.x - centre.x, p.z - centre.z), rim = ring.map(p => [way(p), far(p), p.y])
  mark(body, rest.map(([x, y, z], i) => {
    const p = new Vector3(x, y, z), a = way(p)
    if (old?.getX(i)) return old.getX(i)
    if (y > centre.y + 40 || y < centre.y - 170 && Math.abs(x) > 140) return 0
    const [, edge, high] = rim.reduce((best, next) => Math.cos(next[0] - a) > Math.cos(best[0] - a) ? next : best), out = far(p) - edge
    // A collar hides the rim itself. One that opens does not at the front.
    if (top === 'roll-neck' ? out > -12 && y < high + 20 : collared && Math.abs(a) > .9 && out > 2 && y < high + 4) return 5
    return y < high - 30 || Math.abs(a) > .6 && (out > 12 && y < high + 6 || y < high - (collared ? 6 : 18)) ? 3 : 0
  }))
}

export function* dressHuman(root, { top, sleeves: length, jacket, pattern, ...o }, mesh, { rest, follow, tuck, arms: places, skinIndex, coarse, jacketDye, pocketSquareDye, facing, vest }, spent) {
  const { height, detail } = o, jacketed = jacket !== 'none', christmas = top === 'christmas-jumper', jersey = top === 'long-sleeve', hooded = top === 'hoodie', long = hooded || top === 'roll-neck' || christmas || jersey || top === 'button-up' && length === 'long'
  const braced = o.braces && o.braces !== 'none'
  if (top === 't-shirt' && pattern === 'plain' && !jacketed && !braced) return
  const shirt = root.getObjectByName('Shirt'), dye = shirt.material.color.clone(), mm = height/1750
  let sleeves, fit
  if (top !== 't-shirt' || jacketed || braced) {
    const points = vertices(shirt), index = shirt.geometry.index.array, cut = openings(index, points)
    const buttoned = top === 'button-up', knitted = hooded || top === 'roll-neck' || christmas
    const shirtTies = bindTo(shirt, points)
    const body = root.getObjectByName('Skin'), skin = vertices(body)
    const arms = (long || jacketed) && cut.sleeves.map((ring, i) => armOf(ring, skin, places[i], mm))
    // The arm under a long sleeve ends well inside its cuff, at the same place on every shape.
    if (arms) mark(body, rest.map(([x, y]) => Math.abs(x) > 140 && y > wristLine[(knitted || jersey) && !jacketed ? 'tight' : 'loose'] && 3))
    // Over the shoulders the neck goes in, and both collars with it under a blazer.
    const leans = jacketed && jacket !== 'zip' ? yield* necking(skin, skinIndex ?? body.geometry.index.array, cut.neck, mm, spent) : undefined
    const under = jacketed && (yield* wearJacket(root, { ...o, jacket, top }, mesh, { shirt, points, cut, arms, ties: shirtTies, coarse, leans, dye: jacketDye, pocketSquareDye, facing, vest, mm }, spent))
    if (knitted) {
      const part = Object.assign(new Cut(), { dye }), rim = new Set(cut.neck), neckTies = bindTo(body, skin)
      if (hooded) {
        // Over a jacket the hood lies outside its collar. A closed one hides the rest.
        const on = { index, points, low: detail === 'low', mm }
        yield* hood(part, cut.neck, { ...on, skin, over: jacketed ? 14 : 0 }, spent)
        if (jacket !== 'zip') {
          yield* frontPocket(part, { ...on, bottom: tuck ? tuck.waist + 25*mm : Math.max(...cut.hem.filter(p => p.z > 0 && Math.abs(p.x) < 130*mm).map(p => p.y)) + 46*mm }, spent)
          yield* drawstrings(part, cut.neck, on, spent)
        }
        if (!tuck && !jacketed) {
          const level = mean(cut.hem).y, skirt = Array.from({ length: index.length/3 }, (_, t) => [0, 1, 2].map(k => points[index[3*t + k]])).filter(t => t.some(p => p.y < level + 75*mm)).flat().flatMap(p => p.toArray())
          yield* ribbedHem(part, cut.hem, { ...on, wall: (from, way) => hit(skirt, from, way) }, spent)
        }
      } else if (christmas) {
        yield* crewCollar(part, cut.neck, skin, { low: detail === 'low', mm }, spent)
        if (!tuck && !jacketed) yield* ribbedHem(part, cut.hem, { low: detail === 'low', mm }, spent)
      } else {
        yield* rollCollar(part, cut.neck, skin, { low: detail === 'low', mm }, spent)
      }
      yield* mesh('Tailoring', part, { name: 'rib knit', side: DoubleSide, roughness: .88 }, i => rim.has(part.anchors[i]) || christmas || hooded ? shirtTies(part.anchors[i]) : neckTies(part.anchors[i]), 1)
    }
    if (long || jacketed && buttoned) {
      const thread = pattern === 'plain' && !christmas ? dye : new Color(0xffffff), part = Object.assign(new Cut(), { dye: thread })
      for (const [i, arm] of arms.entries()) {
        if (!jacketed) yield* sleeve(part, cut.sleeves[i].map(p => part.add(p, thread, p)), arm, hooded ? { room: 8, short: 2, cuff: { deep: 56, proud: -3.5, tone: .9 }, tone: 1, low: detail === 'low', mm } : knitted ? { room: christmas ? 6 : 5, short: 2, cuff: { deep: 52, proud: -1.6, tone: .9 }, tone: 1, low: detail === 'low', mm }
          : jersey ? { room: 5, short: 2, cuff: { deep: 22, proud: -.6, tone: .96 }, tone: 1, low: detail === 'low', mm }
          : { room: 9, short: 0, cuff: { deep: 58, proud: 1.4, tone: 1 }, tone: 1, low: detail === 'low', mm }, spent)
        else if (buttoned && jacket !== 'zip') yield* shirtCuff(part, arm, { short: 0, mm }, spent)
      }
      if (part.points.length) sleeves = yield* mesh('Sleeves', part, { name: knitted || jersey ? 'jersey' : 'poplin', side: DoubleSide, roughness: christmas ? .92 : .84 }, i => { const a = part.anchors[i]; return Array.isArray(a) ? a : shirtTies(a) }, 1)
    }
    if (buttoned || top === 'polo') {
    if (buttoned && o.tie !== 'none') fit = { skin, index: skinIndex ?? body.geometry.index.array, length: o.neck, wing: o.collar === 'wing', snug: jacket === 'zip', flat: !!leans, anchors: new Map() }
    const bind = p => fit?.anchors.has(p) ? weightedTies(body, fit.anchors.get(p)) : shirtTies(p)
    yield* trim(mesh, 'Tailoring', buttoned ? 'poplin' : 'rib knit', bind, part => tailoring(part, index, points, { ...cut, sleeves: jacketed ? [] : cut.sleeves, sleeveDye: pattern === 'two-tone' ? o.shirtYarn ?? secondYarn(dye) : dye }, dye, mm, buttoned, detail === 'low', spent, tuck, jacket === 'zip', fit, buttoned && o.shirtButtons === 'studs', leans), follow)
    if (under) mark(root.getObjectByName('Tailoring'), vertices(root.getObjectByName('Tailoring')).map(under))
    if (buttoned) {
      // A sharp bend compresses skin and cloth differently. Omit only the
      // covered elbow faces, keeping all vertex numbers. Cut on the shared
      // rest surface in mm below the eyes, so all shapes have the same cut.
      const indices = body.geometry.index.array, covered = rest.map(([x, y]) => Math.abs(x) > 140 && y < -365 && y > -580)
      const up = length === 'elbow' && !long && !jacketed ? toElbow : 0, visible = []
      for (let i = 0; i < indices.length; i += 3) {
        const a = indices[i], b = indices[i+1], c = indices[i+2]
        if (up || !covered[a] || !covered[b] || !covered[c]) visible.push(a, b, c)
      }
      body.geometry.setIndex(visible)
      if (!long && !jacketed) {
      // At room distance a little more of the arm goes, for the rows round the elbow.
      // A higher roll leaves skin in view that the cut above takes, so all of it is marked instead.
      if (up || detail === 'low') mark(body, rest.map(([x, y]) => Math.abs(x) > 140 && y < (detail === 'low' ? -300 : -365) && y > up-580 && 3))
      const seam = new Set(cut.sleeves.flat()), armTies = bindTo(body, skin)
      const bind = p => seam.has(p) ? shirtTies(p) : armTies(p)
      const thread = pattern === 'plain' ? dye : new Color(0xffffff)
      sleeves = yield* trim(mesh, 'Sleeves', 'poplin', bind, function* (part) { for (const [i, edge] of cut.sleeves.entries()) yield* roll(part, edge, skin, thread, mm, detail === 'low', spent, up, places[i].elbow) })
      const points = vertices(sleeves)
      for (const edge of rims(sleeves.geometry.index.array)) {
        const centre = mean(edge.map(i => points[i]))
        if (centre.y < mean(cut.sleeves[Number(centre.x > 0)]).y - 100*mm) {
          yield* hang(root, sleeves, points, edge, 'sleeve', 'LowerArm', (95-up)*mm, spent, 31*mm)
        }
      }
      }
    }
    }
    if (braced) {
      const legs = root.getObjectByName('Trousers')
      if (legs) yield* leatherBraces(root, mesh, o, { shirt, legs, shirtTies, mm }, spent)
    }
  }
  if (spent()) yield
  if (christmas) christmasKnit(shirt, sleeves, dye, mm)
  else if (pattern === 'two-tone') twoTone(shirt, sleeves, mm, o.shirtYarn)
  else if (pattern !== 'plain') fabric(shirt, sleeves, pattern, undefined, o.shirtYarn)
  return fit?.throat
}
