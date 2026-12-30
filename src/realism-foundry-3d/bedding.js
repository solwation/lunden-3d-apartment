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

export function bedding(root, centre, deck, thickness, low) {
  const sheet = finish('Sheet', 0xeee7d9, .92)
  const mattress = new RoundedBoxGeometry(2, thickness, .9, low ? 1 : 3, .025)
  part(root, 'Mattress', mattress.translate(centre, deck+thickness/2, 0), sheet)
  const cushion = part(root, 'Pillow', pillow(low), finish('Linen', 0x9caeb3, .89))
  const made = quilt(low, false), loose = quilt(low, true)
  made.morphTargetsRelative = true
  for (const name of ['position', 'normal']) {
    const delta = loose.attributes[name], base = made.attributes[name]
    for (let i = 0; i < delta.array.length; i++) delta.array[i] -= base.array[i]
    delta.name = 'Rumple'
    made.morphAttributes[name] = [delta]
  }
  // The checked turn-back and binding follow the same UVs in both states.
  const map = pixels(256, 128, (u, v) => {
    const stripe = n => n%1 < .35
    const shade = .95 + .05*Math.sin(15*u+3*v)
    if (u > .845) {
      const c = 228 - 67*Number(stripe(u*24)) - 68*Number(stripe(v*14))
      return [c*.94, c*.97, c]
    }
    if (u > .834 || u < .012 || v < .013 || v > .987) return [232, 183, 142]
    return [176*shade, 98*shade, 69*shade]
  })
  const duvet = part(root, 'Duvet', made, finish('Quilt', 0xffffff, .88, 0, { map }))
  duvet.userData.berth = 0
  duvet.position.y = cushion.position.y = deck + thickness
  if (!low) {
    textile(cushion, 'twill')
    textile(duvet, 'twill')
  }
}
