import * as T from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { textile } from './finishes.ts'
import { finish, part, pixels } from './loft-parts.js'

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
    const [x, high, low, z] = sample(u, v)
    const a = point(x, high, z, u, v)
    top.push(a)
    bottom.push(i && j && i < nx && j < nz ? point(x, low, z, u, v) : a)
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

function pillow(low) {
  return shell(low ? 10 : 24, low ? 14 : 32, (u, v) => {
    const s = -Math.cos(Math.PI*u), t = -Math.cos(Math.PI*v)
    const x = .607 + .206*s*(1-.055*(1-t*t)), z = .336*t*(1-.04*(1-s*s))
    const fill = (1-Math.abs(s)**3.2)*(1-Math.abs(t)**3.2)
    const dent = .022*Math.exp(-6*(s*s+t*t))
    const rise = .106 + .006*Math.cos(s*9+t*3) - dent
    return [x, .028+rise*fill, .028*(1-fill), z]
  })
}

function quilt(low, rumpled) {
  return shell(low ? 36 : 68, low ? 18 : 32, (u, v) => {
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
    if (edge < .009 || Math.abs(x - cuff) < .005) return [242, 222, 187]
    if (name === 'mist') return x > cuff ? [115, 145, 153] : [156, 174, 179]
    return prints[name](x, z, x > cuff)
  })
  return finish(label + '-' + name, 0xffffff, roughness, 0, { map })
}

export function setBedding(root, state) {
  if (state !== 'made' && state !== 'unmade') throw RangeError('Check bedding')
  root.getObjectByName('Duvet').morphTargetInfluences[0] = state === 'unmade' ? 1 : 0
}

function dress(root, centre, top, low, { duvetCover = 'peach', pillowcase = 'mist', bedding = 'made' }) {
  if (!fabrics.includes(duvetCover) || !fabrics.includes(pillowcase)) throw RangeError('Check duvet cover and pillowcase')
  const cushion = part(root, 'Pillow', pillow(low), fabric(pillowcase, true, low))
  if (cushion.material.map) {
    // The stuffed shell bunches vertices at the seam. Undo the cosine
    // spacing for the print, leaving the seam at the edge of the cut.
    const uv = cushion.geometry.attributes.uv
    const cut = t => .5 - .5 * Math.cos(Math.PI * t)
    for (let i = 0; i < uv.count; i++) uv.setXY(i, cut(uv.getX(i)), cut(uv.getY(i)))
  }
  const made = quilt(low, false), loose = quilt(low, true)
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
  const mattress = new RoundedBoxGeometry(2, thickness, .9, low ? 1 : 3, .025)
  part(root, 'Mattress', mattress.translate(centre, deck+thickness/2, 0), sheet)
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
