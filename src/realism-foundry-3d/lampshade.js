import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { batch, finish, part, pixels } from './loft-parts.js'

// Metres. The ceiling is Y=0 and the lamp hangs below it.
const cloths = { teal: 0x0d6f80, black: 0x1b1a1b, white: 0xe9e6df }
// Colour of the foil, how it reflects, and the light it throws back.
const linings = { copper: [0xc06a35, .36, .85, 0xff8a3c], brass: [0xc7962f, .36, .85, 0xffae48], white: [0xf3eee4, .7, 0, 0xffd9a0] }
const cords = { white: 0xeeece6, black: 0x161617 }
const { PI } = Math

// One motif in millimetres round its centre: an open bracket and three nested strokes that curl at the ends.
// Each is a centre line with half its width in the middle.
const cuts = [
  [.55, [-11, 17], [-19.5, 13.5], [-20, 0], [-19, -6], [-13, -11.5]],
  [.6, [-2, 13.5], [8, 8], [8.5, 0], [8, -5], [-2, -11]],
  [1.15, [-2.5, 20], [0, 15], [14.5, 7], [15, 0], [14, -7], [1, -14.5], [-1.5, -18]],
  [1.5, [4, 19], [6.5, 14.5], [20, 7], [20.5, -3], [19, -13.5], [8, -17], [5, -20]],
]

function outline([half, ...points], scale, steps) {
  const line = new T.CatmullRomCurve3(points.map(([x, y]) => new T.Vector3(x, y)), false, 'catmullrom', .35)
  const left = [], right = []
  for (let i = 0; i <= steps; i++) {
    const t = i / steps, p = line.getPoint(t), d = line.getTangent(t)
    const w = half * (.3 + .7 * Math.sin(PI * (.08 + .84 * t)) ** .6)
    left.push(new T.Vector2(p.x - d.y * w, p.y + d.x * w).multiplyScalar(scale))
    right.push(new T.Vector2(p.x + d.y * w, p.y - d.x * w).multiplyScalar(scale))
  }
  return new T.Path([...left, ...right.reverse()])
}

// The cloth as one flat pattern piece, bent round the lamp. Cut through, with a plain hem at each end.
function wall(radius, height, low) {
  const hem = .022, around = Math.max(12, Math.round(2 * PI * radius / .0628)), rows = Math.max(3, Math.round((height - 2 * hem) / .0572))
  const w = 2 * PI * radius / around, h = (height - 2 * hem) / rows, sides = low ? 3 : 6, flat = []
  const edge = Array.from({ length: sides + 1 }, (_, i) => new T.Vector2(-w / 2 + i * w / sides, -h / 2))
  const tile = new T.Shape([...edge, ...edge.map(p => p.clone().negate())])
  tile.holes = cuts.map(cut => outline(cut, Math.min(w / .0628, h / .0572) / 1000, low ? 7 : 16))
  const motif = new T.ShapeGeometry(tile, 1), band = new T.PlaneGeometry(w, hem, sides, 1)
  for (let i = 0; i < around; i++) {
    const x = (i + .5) * w
    for (let j = 0; j < rows; j++) flat.push(motif.clone().translate(x, hem + (j + .5) * h, 0))
    for (const y of [hem / 2, height - hem / 2]) flat.push(band.clone().translate(x, y, 0))
  }
  const g = mergeGeometries(flat), { position, normal, uv } = g.attributes
  for (let i = 0; i < position.count; i++) {
    const a = position.getX(i) / radius, y = position.getY(i)
    position.setXYZ(i, radius * Math.sin(a), y - height, radius * Math.cos(a))
    normal.setXYZ(i, Math.sin(a), 0, Math.cos(a))
    uv.setXY(i, a / (2 * PI), y / height)
  }
  return g
}

function inside(g, gap, radius) {
  const lining = g.clone(), { position, normal, uv } = lining.attributes, index = lining.index.array
  for (let i = 0; i < position.count; i++) {
    position.setXYZ(i, position.getX(i) * (1 - gap / radius), position.getY(i), position.getZ(i) * (1 - gap / radius))
    normal.setXYZ(i, -normal.getX(i), 0, -normal.getZ(i))
  }
  for (let i = 0; i < index.length; i += 3) [index[i], index[i + 1]] = [index[i + 1], index[i]]
  uv.needsUpdate = true
  return lining
}

// Brightest beside the bulb and darker towards the hems.
function falloff() {
  const map = pixels(1, 32, (x, y) => Array(3).fill(255 * (.3 + .7 * Math.exp(-9 * (y - .5) ** 2))))
  map.name = 'Falloff'
  return map
}

/** In metres, hanging from Y=0. The host places the light at `light.position`. */
export function lampshade({
  diameter = .44, height = .33, drop = .5, colour = 'teal', lining = 'copper', cord = 'white', glow = 1, detail = 'high'
} = {}) {
  if (![diameter, height, drop, glow].every(Number.isFinite) || diameter < .25 || diameter > .8 || height < .2 || height > .6 ||
    drop < .1 || drop > 2 || glow < 0 || glow > 1) throw RangeError('Check lampshade size, drop and glow')
  if (!Object.hasOwn(cloths, colour) || !Object.hasOwn(linings, lining) || !Object.hasOwn(cords, cord) || !['high', 'low'].includes(detail))
    throw RangeError('Check lampshade colours and detail')
  const low = detail === 'low', round = low ? 16 : 32, R = diameter / 2
  const [foil, rough, metal, warm] = linings[lining]
  const cloth = finish('Cloth', cloths[colour], .82)
  const inner = finish('Lining', foil, rough, metal, { emissive: warm, emissiveIntensity: .9 * glow, emissiveMap: falloff() })
  const wire = finish('Wire', 0x171718, .45, .6), plastic = finish('Cord', cords[cord], .55)
  const bulb = finish('Bulb', 0xf4efe6, .35, 0, { emissive: 0xffc98a, emissiveIntensity: 3 * glow })
  const root = new T.Group(), shade = new T.Group()
  root.name = 'Lampshade'
  shade.name = 'Shade'
  shade.position.y = -drop
  const outer = wall(R, height, low)
  part(shade, 'Cloth', outer, cloth)
  part(shade, 'Lining', inside(outer, .0008, R), inner)
  const frame = batch(shade, low), hub = -.03, hoop = (r, tube, y) =>
    frame.add(wire, new T.TorusGeometry(r, tube, low ? 4 : 8, round * 3).rotateX(PI / 2).translate(0, y, 0))
  hoop(R - .0026, .0015, -.0015)
  hoop(R - .0026, .0015, .0015 - height)
  hoop(.022, .0025, hub)
  for (let i = 0; i < 4; i++) {
    const a = PI / 4 + i * PI / 2, x = Math.sin(a), z = Math.cos(a)
    frame.rod(wire, .0012, [.022 * x, hub, .022 * z], [(R - .003) * x, -.002, (R - .003) * z])
  }
  // The holder grips the hub and the bulb hangs at the middle of the shade.
  const middle = Math.min(-.1, -height / 2), ball = .03
  frame.add(plastic, new T.CylinderGeometry(.014, .0195, .03, round).translate(0, hub + .017, 0))
  frame.add(plastic, new T.CylinderGeometry(.0195, .0195, .034, round).translate(0, hub - .015, 0))
  frame.join()
  const throat = hub - .032, glass = [[0, middle - ball], ...[.2, .4, .6, .8].map(t => [ball * Math.sin(PI * t), middle - ball * Math.cos(PI * t)]), [.013, throat]]
  part(shade, 'Bulb', new T.LatheGeometry(new T.SplineCurve(glass.map(p => new T.Vector2(...p))).getPoints(low ? 8 : 20), round), bulb)
  root.add(shade)
  const top = batch(root, low)
  top.rod(plastic, .0032, [0, -drop + hub + .03, 0], [0, -.02, 0])
  top.add(plastic, new T.CylinderGeometry(.046, .05, .022, round * 2).translate(0, -.011, 0))
  top.join()
  const light = { position: [0, middle - drop, 0], colour: warm, glow }
  root.userData.light = light
  return { root, shade, light }
}
