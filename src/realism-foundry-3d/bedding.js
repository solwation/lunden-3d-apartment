import * as T from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { textile } from './finishes.ts'
import { finish, part, pixels, sweep } from './loft-parts.js'
import { cutLeaves } from './bedding-leaves.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'

// Like Lunden's bedding, the two skins meet at a single sewn perimeter.
// At a corner, turn the diagonal inward so the two faces share no triangle.
function shell(nx, nz, sample) {
  const pos = [], uv = [], index = [], top = [], bottom = []
  function point(x, y, z, u, v) {
    pos.push(x, y, z)
    uv.push(u, v)
    return pos.length/3 - 1
  }
  for (let j = 0; j <= nz; j++) for (let i = 0; i <= nx; i++) {
    const u = i/nx, v = j/nz
    const [x, high, low, z, s = u, t = v] = sample(u, v)
    const a = point(x, high, z, s, t)
    top.push(a)
    bottom.push(i && j && i < nx && j < nz ? point(x, low, z, s, t) : a)
  }
  for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
    const a = j*(nx+1) + i, b = a+1, c = a+nx+1, d = c+1
    const corners = (!i && !j) || (i === nx-1 && j === nz-1) ? [a,c,d,a,d,b] : [a,c,b,b,c,d]
    for (const k of corners) index.push(top[k])
    for (const k of corners.reverse()) index.push(bottom[k])
  }
  const geo = new T.BufferGeometry()
  geo.setAttribute('position', new T.Float32BufferAttribute(pos, 3))
  geo.setAttribute('uv', new T.Float32BufferAttribute(uv, 2))
  geo.setIndex(index)
  geo.computeVertexNormals()
  return geo
}

function pillow() {
  return shell(10, 14, (u, v) => {
    const s = -Math.cos(Math.PI*u), t = -Math.cos(Math.PI*v)
    const x = .607 + .206*s*(1-.055*(1-t*t)), z = .336*t*(1-.04*(1-s*s))
    const fill = (1-Math.abs(s)**3.2)*(1-Math.abs(t)**3.2)
    const dent = .022*Math.exp(-6*(s*s+t*t))
    const rise = .106 + .006*Math.cos(s*9+t*3) - dent
    return [x, .028+rise*fill, .028*(1-fill), z]
  })
}

function quilt(rumpled) {
  return shell(36, 18, (u, v) => {
    const edge = Math.min(1, 25*u, 25*(1-u), 17*v, 17*(1-v))
    const round = Math.sqrt(edge*(2-edge))
    const puff = Math.abs(Math.sin(u*8*Math.PI))*Math.abs(Math.sin(v*5*Math.PI))
    const cuff = .029*Math.exp(-(((u-.912)/.046)**2))
    const rise = .018 + .005*puff + .002*Math.cos(23*u+9*v) + cuff
    let x = -1.083 + 1.442*u, z = (v-.5)*.864
    let lift = 0
    if (rumpled) {
      // Draw the head end towards the foot. The fabric gathers into oblique
      // ridges, with a deeper fold on one side and a flat patch at the foot.
      const wave = 22*u + 3.8*v + Math.sin(8*v)
      x -= u*(.42+.13*Math.cos(4*v)) + .014*u*Math.sin(wave)
      z = z*(1-.24*u) + .059*u*Math.sin(10*u+2*v)
      lift = u*(.075*(.5+.5*Math.sin(wave))**2 + .039*(.5+.5*Math.cos(17*v-5*u))**2)
    }
    const mid = rise + lift
    return [x, mid + rise*round, mid - rise*round, z]
  })
}

const step = (a, b, x) => T.MathUtils.smoothstep(x, a, b)
const bump = x => Math.exp(-x * x)
// A fold in cloth has a narrow top and a wide, flat valley.
const fold = (turn, sharp) => (.5 + .5 * Math.sin(turn)) ** sharp
// Points gather at both edges, where a filled cover turns over.
const gathered = t => t - .11 * Math.sin(2 * Math.PI * t)

// A down duvet sewn in boxes inside a loose cover. Both poses share their points.
function filledQuilt(rumpled) {
  return shell(92, 48, (i, j) => {
    const u = gathered(i), v = gathered(j), m = 1.442 * u, n = .864 * v
    const side = Math.min(m, 1.442 - m, n, .864 - n), round = Math.sqrt(1 - (1 - Math.min(1, side / .034)) ** 2)
    // Distance to the nearest seam of the boxes, 24 by 22 cm.
    const seam = Math.min(Math.abs(m / .24 - Math.round(m / .24)) * .24, Math.abs(n / .216 - Math.round(n / .216)) * .216)
    const puff = 1 - Math.exp(-((seam / .045) ** 2))
    const drift = .5 * Math.sin(5.1 * m + 3.7 * n) + .5 * Math.sin(3.3 * m - 8.3 * n + 1)
    // The cover is larger than its filling, so it lies in small slanting creases.
    const crease = .0045 * fold(31 * m + 24 * n + 2.4 * drift, 3) * step(-.3, .6, drift) + .004 * fold(38 * n - 17 * m + 3 * drift, 3) * step(.2, -.7, drift)
    // At the head the cover turns back over itself in a second layer.
    const back = .011 * step(.836, .85, u) + .006 * bump((u - .862) / .018)
    let rise = .019 + .009 * puff + .003 * drift + crease + back
    let x = -1.083 + m, z = n - .432, lift = 0
    if (rumpled) {
      const pull = u * u * (1.5 - .5 * u), wave = 19 * u + 4.2 * v + 1.3 * Math.sin(7 * v) + .7 * drift
      const big = fold(wave, 1.5), small = fold(2.3 * wave - 9 * v + 2 * drift, 2.5)
      x -= u * (.42 + .13 * Math.cos(4 * v)) + .028 * pull * Math.sin(wave + .9)
      z = z * (1 - .24 * u) + .059 * u * Math.sin(10 * u + 2 * v)
      lift = pull * (.066 * big * (.75 + .25 * Math.sin(9 * v + 1)) + .017 * small + .025 * fold(15 * v - 5 * u, 2))
      rise += .006 * pull * small
    }
    const mid = rise + lift
    return [x, mid + rise * round, mid - rise * round, z, u, v]
  })
}

// Filled to its corners, with a cord in the seam and the cloth drawn in along it.
function filledPillow() {
  const outline = (s, t) => [.607 + .206 * s * (1 - .05 * (1 - t * t)), .336 * t * (1 - .035 * (1 - s * s))]
  const body = shell(32, 44, (u, v) => {
    const s = -Math.cos(Math.PI * u), t = -Math.cos(Math.PI * v), [x, z] = outline(s, t)
    const fill = (1 - Math.abs(s) ** 3.4) * (1 - Math.abs(t) ** 3.4)
    const near = Math.min(.206 * (1 - Math.abs(s)), .336 * (1 - Math.abs(t)))
    const along = .206 * (1 - Math.abs(s)) < .336 * (1 - Math.abs(t)) ? z : x
    const pleat = .006 * fold(118 * along + 2 * Math.sin(31 * along), 2) * bump((near - .028) / .024)
    const dent = .03 * bump(Math.hypot(s + .1, .85 * t) / .42)
    const crease = .005 * fold(9 * s + 15 * t * s + 4 * t, 3) * bump(Math.hypot(s, t) / .8)
    const rise = .112 + .005 * Math.cos(s * 4 + t * 3) - dent - crease
    return [x, .028 + rise * fill - pleat, .028 * (1 - fill), z]
  })
  const line = []
  for (const [from, to] of [[[-1, -1], [1, -1]], [[1, -1], [1, 1]], [[1, 1], [-1, 1]], [[-1, 1], [-1, -1]]]) for (let i = 0; i < 12; i++) {
    const k = .5 - .5 * Math.cos(Math.PI * (i + .5) / 12), [x, z] = outline(from[0] + k * (to[0] - from[0]), from[1] + k * (to[1] - from[1]))
    line.push(new T.Vector3(x, .028, z))
  }
  const cord = new T.TubeGeometry(new T.CatmullRomCurve3(line, true), 96, .0032, 6, true), { uv } = cord.attributes
  // The cord takes the colour at the very edge of the case.
  for (let i = 0; i < uv.count; i++) uv.setXY(i, 0, .5)
  return mergeGeometries([body, cord])
}

// Foam that bulges between two corded seams, under a top that rolls over at its edge.
function filledMattress(thickness) {
  const t = thickness / 2, body = [[.03, -t], [.012, -t + .002], [.005, -t + .008], [.005, -t + .008]]
  for (let i = 0; i <= 6; i++) body.push([.0045 - .0035 * Math.sin(i * Math.PI / 6), (i / 3 - 1) * (t - .009)])
  body.push([.005, t - .008], [.005, t - .008], [.012, t - .0025], [.026, t - .0006], [.05, t])
  const cord = y => {
    const round = Array.from({ length: 9 }, (_, i) => [.0038 - .0038 * Math.sin(i * Math.PI / 4), y - .0038 * Math.cos(i * Math.PI / 4)])
    return sweep(2, .9, .05, round, { caps: [false, false] })
  }
  return mergeGeometries([sweep(2, .9, .05, body), cord(t - .0085), cord(.0085 - t)])
}

function peach(isCase) {
  // The checked turn-back and binding follow the same UVs in both states.
  return pixels(isCase ? 96 : 256, 128, (u, v) => {
    const stripe = n => n%1 < .35
    const shade = .95 + .05*Math.sin(15*u+3*v)
    if (u > .845) {
      const c = 228 - 67*Number(stripe(u*(isCase ? 7 : 24))) - 68*Number(stripe(v*(isCase ? 11 : 14)))
      return [c*.94, c*.97, c]
    }
    if (u > .834 || u < .012 || v < .013 || v > .987) return [232, 183, 142]
    return [176*shade, 98*shade, 69*shade]
  })
}

// Dyed in one long fade from the head to the foot, lilac inside and on the
// case. The bands waver a little where the dye ran. A little deeper than in a bright
// photo, since the room's light lifts them again.
const dusk = [[189, 175, 215], [200, 182, 221], [222, 194, 227], [242, 202, 224], [244, 191, 199], [245, 181, 174], [244, 177, 165], [221, 173, 168], [188, 180, 188], [169, 180, 194], [164, 176, 190]]
function duskFade(x, z, inside, isCase) {
  const wave = Math.sin(5 * z + 1) + .6 * Math.sin(13 * z + 4 * x)
  if (inside || isCase) return [190, 175, 217].map(c => c + 2 * Math.sin(7 * x + wave))
  const at = Math.min(Math.max((1.442 - x) / 1.442 + .006 * wave, 0), .9999) * (dusk.length - 1)
  const i = Math.floor(at), t = at - i, soft = t * t * (3 - 2 * t)
  return dusk[i].map((c, k) => c + (dusk[i + 1][k] - c) * (t + soft) / 2)
}

// Cut the two pieces from the same bolt. Coordinates here are metres on
// the flat cut, including the contrast binding and the turned-back strip.
const prints = {
  pineCheck(x, z, cuff) {
    const stripe = m => Math.abs(m / .096 - Math.round(m / .096))
    const a = stripe(x), b = stripe(z)
    if (Math.abs(a - .31) < .024 || Math.abs(b - .31) < .024) return [196, 159, 87]
    const layers = Number(a < .21) + Number(b < .21)
    return [[231, 229, 198], [119, 160, 138], [34, 88, 78]][cuff ? 2 - layers : layers]
  },
  indigoStripe(x, z, cuff) {
    const repeat = (cuff ? x : z) / .12
    const d = Math.abs(repeat - Math.round(repeat))
    if (d < .16) return [34, 55, 96]
    if (d > .22 && d < .29) return [97, 139, 173]
    return [235, 230, 215]
  },
  marigold(x, z, cuff) {
    // Offset alternating rows of eight-petal flowers with two pointed leaves.
    const row = Math.round(z / .136)
    const col = x / .15 + (row % 2) * .5
    const dx = (col - Math.round(col)) * .15, dz = z - row * .136
    const r = Math.hypot(dx, dz)
    if (r < .012) return [106, 49, 37]
    if (r < .031 + .009 * Math.cos(8 * Math.atan2(dz, dx))) return [239, 157, 48]
    if (Math.abs(dx) + 1.8 * Math.abs(dz) < .091 && Math.abs(dx - dz) > .052) return [102, 137, 96]
    return cuff ? [247, 215, 171] : [133, 52, 57]
  },
  cutLeaves,
  duskFade,
}

const fabrics = ['peach', 'mist', ...Object.keys(prints)]

function fabric(name, isCase, low) {
  const label = isCase ? 'Linen' : 'Quilt'
  const roughness = isCase ? .89 : .88
  if (name === 'mist' && isCase) return finish(label, 0x9caeb3, roughness)
  if (name === 'peach') return finish(isCase ? 'Linen-peach' : label, 0xffffff, roughness, 0, { map: peach(isCase) })
  const w = isCase ? .412 : 1.442, h = isCase ? .672 : .864
  const density = low ? 200 : 400
  const map = pixels(Math.round(w * density), Math.round(h * density), (u, v) => {
    const x = u * w, z = v * h
    const edge = Math.min(x, w - x, z, h - z)
    const cuff = isCase ? .35 : 1.218
    // These run to the seam, without a contrast binding.
    if (name === 'cutLeaves' || name === 'duskFade') return prints[name](x, z, !isCase && x > cuff, isCase, 1 / density)
    if (edge < .009 || Math.abs(x - cuff) < .005) return [242, 222, 187]
    if (name === 'mist') return x > cuff ? [115, 145, 153] : [156, 174, 179]
    return prints[name](x, z, x > cuff)
  })
  return finish(label + '-' + name, 0xffffff, roughness, 0, { map })
}

/** The fabric alone, for a host's own bed. U runs from the foot to the head and V across. On a `cover` the last .155 of U is the inside. */
export function beddingFabric({ fabric: name = 'peach', piece = 'cover', detail = 'high' } = {}) {
  if (!fabrics.includes(name) || !['cover', 'case'].includes(piece) || !['low', 'high'].includes(detail)) throw RangeError('Check bedding fabric')
  return fabric(name, piece === 'case', detail === 'low')
}

export function setBedding(root, state) {
  if (state !== 'made' && state !== 'unmade') throw RangeError('Check bedding')
  root.getObjectByName('Duvet').morphTargetInfluences[0] = state === 'unmade' ? 1 : 0
}

function dress(root, centre, top, low, { duvetCover = 'peach', pillowcase = 'mist', bedding = 'made' }) {
  if (!fabrics.includes(duvetCover) || !fabrics.includes(pillowcase)) throw RangeError('Check duvet cover and pillowcase')
  const cushion = part(root, 'Pillow', low ? pillow() : filledPillow(), fabric(pillowcase, true, low))
  if (cushion.material.map) {
    // The stuffed shell bunches vertices at the seam. Undo the cosine
    // spacing for the print, leaving the seam at the edge of the cut.
    const uv = cushion.geometry.attributes.uv
    const cut = t => .5 - .5 * Math.cos(Math.PI * t)
    for (let i = 0; i < uv.count; i++) uv.setXY(i, cut(uv.getX(i)), cut(uv.getY(i)))
  }
  const sew = low ? quilt : filledQuilt, made = sew(false), loose = sew(true)
  made.morphTargetsRelative = true
  for (const name of ['position', 'normal']) {
    const delta = loose.attributes[name], base = made.attributes[name]
    for (let i = 0; i < delta.array.length; i++) delta.array[i] -= base.array[i]
    delta.name = 'Rumple'
    made.morphAttributes[name] = [delta]
  }
  const duvet = part(root, 'Duvet', made, fabric(duvetCover, false, low))
  duvet.userData.berth = 0
  // The original loft bed has its sleeping area 117.5 mm left of the frame origin.
  duvet.position.x = cushion.position.x = centre + .1175
  duvet.position.y = cushion.position.y = top
  if (!low) {
    textile(cushion, 'twill')
    textile(duvet, 'twill')
  }
  setBedding(root, bedding)
}

export function bedding(root, centre, deck, thickness, low, options = {}) {
  const sheet = finish('Sheet', 0xeee7d9, .92)
  const mattress = low ? new RoundedBoxGeometry(2, thickness, .9, 1, .025) : filledMattress(thickness)
  const mesh = part(root, 'Mattress', mattress.translate(centre, deck+thickness/2, 0), sheet)
  if (!low) textile(mesh, 'plain')
  dress(root, centre, deck + thickness, low, options)
}

/** A duvet and pillow for a 2 × .9 m mattress. Origin on its top centre, head at +X. */
export function bedLinen({ detail = 'high', ...options } = {}) {
  if (!['low', 'high'].includes(detail)) throw RangeError('Check detail')
  const root = new T.Group()
  root.name = 'BedLinen'
  dress(root, 0, 0, detail === 'low', options)
  return { root, setBedding: state => setBedding(root, state) }
}
