import { Color, DataTexture, DoubleSide, LinearFilter, SRGBColorSpace, Vector3 } from 'three'
import { vertices } from './clothes.js'
import { reach } from './jackets.js'
import { Form } from './patches.js'
import { skirtSurface } from './skirt.js'

const { abs, sin, cos, max, min, PI } = Math
const mix = (a, b, t) => a + (b-a)*t
const point = (x, y, z, shade) => [1000*x, 1000*y, 1000*z, shade]

export function checkApronMap(picture, apron) {
  const { data, width, height } = picture ?? {}
  if (apron === 'none') throw RangeError('apronMap needs an apron')
  if (!(data instanceof Uint8Array || data instanceof Uint8ClampedArray) || ![width, height].every(n => Number.isInteger(n) && n > 0) || data.length !== 4*width*height) throw RangeError('apronMap needs width, height and RGBA bytes')
}

// Top row first. Transparent pixels show the actual cloth dye. Leave host bytes alone.
function print({ data, width, height }, dye) {
  const base = new Color(dye).convertLinearToSRGB().toArray(), rgba = new Uint8Array(data)
  for (let i = 0; i < rgba.length; i += 4) {
    for (let j = 0; j < 3; j++) rgba[i+j] = Math.round(mix(base[j]*255, rgba[i+j], rgba[i+3]/255))
    rgba[i+3] = 255
  }
  const map = new DataTexture(rgba, width, height)
  map.colorSpace = SRGBColorSpace
  map.magFilter = map.minFilter = LinearFilter
  map.needsUpdate = true
  return map
}

// The bar's canvas apron. Take the shoulder and chest from the dressed body,
// and cut the open lower panel on the same rings and rig as the skirt.
export function* dressApron(root, mesh, hanging, o, spent) {
  const { low, follow, seat, dye, picture } = o
  const { waist, size } = hanging, mm = size/1000
  const part = yield* skirtSurface(hanging, { low, follow, seat, period: .1, apron: o.apronLength, vest: !!root.getObjectByName('Waistcoat') }, spent)
  const { position, index, tones, belt } = part
  const cloth = { name: 'canvas', side: DoubleSide, roughness: .84 }
  yield* mesh('ApronSkirt', { position, index, colours: tones.flatMap(t => [t,t,t]) }, { ...cloth, color: dye }, part.tie, 1)
  const sew = (name, form, material) => mesh(name, form, material, i => follow(new Vector3().fromArray(form.position, 3*i)), 1)

  const pts = [], ids = []
  for (const name of ['Shirt', 'Waistcoat']) {
    const piece = root.getObjectByName(name)
    if (!piece) continue
    for (const i of piece.geometry.index.array) ids.push(i + pts.length)
    pts.push(...vertices(piece))
    if (spent()) yield
  }
  const sample = f => (x, y) => max(f(x, y), f(x - 6*mm, y), f(x + 6*mm, y))
  const front = sample(reach(ids, pts, ['x','y','z']))
  if (spent()) yield
  const back = sample(reach(ids, pts.map(p => new Vector3(p.x, p.y, -p.z)), ['x','y','z']))
  if (spent()) yield
  const above = sample(reach(ids, pts, ['x','z','y']))
  if (spent()) yield

  const top = o.neck[1] - 170*mm, bib = new Form(), bottom = waist - 12*mm
  // Follow the waistband exactly at the join and ease the canvas over the shirt.
  const row = Array.from({ length: 41 }, (_, i) => belt(.7 - i*.01))
  const depth = x => {
    const at = row.findIndex(p => p[0] >= x), i = at < 0 ? row.length-1 : max(1,at), a = row[i-1], b = row[i]
    return mix(a[2], b[2], (x-a[0])/(b[0]-a[0] || 1))
  }
  const surface = (x, y) => {
    const t = min(1, max(0, (y-waist)/(100*mm)))
    const z = max(front(x,y), front(.88*x,y) - 6*mm, 40*mm) + (12 + 2*sin(x/mm*.16 + y/mm*.012))*mm
    return max(front(x,y) + 6*mm, mix(depth(x), z, t))
  }
  // A slim waist gets a narrower bib, or it stands out at the sides. Its print keeps its size.
  const snug = 1 + .17*min(0, o.slim), wide = v => mix(146*snug, 130*mix(1, snug, .5), v)
  if (picture) bib.uv = []
  bib.patch(picture ? 0xffffff : dye, low ? 12 : 32, low ? 10 : 24, (u,v) => {
    const x = (2*u-1)*wide(v)*mm, y = mix(bottom, top, v)
    if (picture) bib.uv.push(snug < 1 ? .5 + (u-.5)*wide(v)/mix(146,130,v) : u,1-v)
    return point(x, y, surface(x,y), u === 0 || u === 1 || v === 1 ? .78 : 1)
  })
  yield* sew('Apron', bib, { ...cloth, ...picture && { map: print(picture, dye) } })

  const straps = new Form(), studs = new Form(), loop = o.apronBack === 'neck', leather = o.apronStraps === 'leather'
  for (const side of [-1,1]) {
    const x = side*112*mm, start = top - 28*mm
    const crest = max(o.neck[1] - 65*mm, ...Array.from({ length: 19 }, (_, i) => above(x, o.neck[2] + (i-9)*6*mm)))
    const shoulder = crest - 30*mm
    const path = [], steps = low ? 8 : 16
    for (let i = 0; i <= steps; i++) {
      const y = mix(start, shoulder, i/steps)
      path.push([x, y, max(surface(x,y), front(x,y) + 10*mm) + 3*mm, 1, 0])
    }
    const a = path.at(-1)[2], b = -max(back(x,shoulder),35*mm) - 9*mm
    for (let i = 1; i < steps; i++) {
      const z = mix(a,b,i/steps)
      path.push([x, max(shoulder, above(x,z)) + 6*mm, z, 1, 0])
    }
    const [end,,rear] = belt(-side*.105)
    for (let i = 0; i <= 2*steps; i++) {
      const t = i/(2*steps), angle = t*PI/2
      const u = loop ? x*cos(angle) : mix(x,end,t)
      const y = loop ? shoulder - 40*mm*sin(angle) : mix(shoulder,waist,t)
      const lift = !loop && side === 1 ? 4*mm*max(0,1-abs(u)/(55*mm)) : 0
      const z = -max(back(u,y), 35*mm) - 9*mm - lift
      path.push([u, y, loop ? z : mix(z, rear, max(0, 10*t-9)), loop ? cos(angle) : 1, loop ? -side*sin(angle) : (end-x)/(shoulder-waist)*min(1,5*t)])
    }
    // Ease over the shoulder, where the depth and height samples meet.
    for (let pass = 0; pass < 3; pass++) {
      const old = path.map(p => [...p])
      for (let i = steps-2; i <= 2*steps+2; i++) for (const k of [1,2])
        path[i][k] = (old[i-1][k] + 2*old[i][k] + old[i+1][k])/4
    }
    straps.patch(leather ? 0x743f28 : dye, low ? 3 : 6, path.length-1, (u,v) => {
      const [x,y,z,dx,dy] = path[Math.round(v*(path.length-1))], d = (2*u-1)*11*mm/Math.hypot(dx,dy)
      return point(x + d*dx, y + d*dy, z, u === 0 || u === 1 ? .55 : 1)
    })
    for (const h of [7,21]) {
      const y = start + h*mm, z = surface(x,y) + 5*mm
      studs.patch(0xe5b05c, low ? 8 : 16, low ? 2 : 4, (u,v) => {
        const angle = 2*PI*u, r = (1-v)*5*mm
        return point(x + r*cos(angle), y + r*sin(angle), z + 3*mm*sin(v*PI/2))
      })
    }
    if (spent()) yield
  }
  yield* sew('ApronStraps', straps, leather ? { name: 'leather', roughness: .52, side: DoubleSide } : cloth)
  yield* sew('ApronRivets', studs, { name: 'brass', metalness: .76, roughness: .35, side: DoubleSide })

  const ties = new Form(), z = belt(0)[2] - 8*mm
  ties.patch(dye, low ? 36 : 80, 3, (u,v) => {
    const [x,y,z] = belt(1-u)
    // Pull the free sides of the belt snug. Only the front covers two layers.
    const side = sin(2*PI*u)
    return point(x + (2 + 3*v)*mm*side**7, y + (v-.54)*30*mm, z*1.05, v === 0 || v === 1 ? .67 : 1)
  })
  for (const s of [-1,1]) {
    ties.patch(dye, low ? 10 : 24, 3, (u,v) => {
      const a = u*PI
      return point(s*(6 + 80*sin(a))*mm, waist + (10*sin(a) + 15*sin(2*a) + (v-.5)*20)*mm, z - (16 + 16*cos(a))*mm, .9 + .1*sin(a))
    })
    ties.patch(dye, low ? 5 : 12, 3, (u,v) => point(s*(7 + 34*u + 23*v + 5*sin(u*7))*mm, waist - (142*u + 8*v)*mm, z - (9 + 56*u + 8*sin(PI*u))*mm, v === 0 || v === 1 ? .75 : 1))
  }
  ties.patch(dye, 12, 6, (u,v) => point((16 - 12*(2*v-1)**8)*mm*cos(2*PI*u), waist + (v-.5)*34*mm, z - (18 + (20 - 16*(2*v-1)**8)*sin(2*PI*u))*mm))
  yield* sew('ApronTies', ties, cloth)
  return part.keep
}
