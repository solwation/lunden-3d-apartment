import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { coatCut } from './outerwear.js'

// X along the rail, Y up, Z across the shoulders. Lengths below the hanger in metres.
const lengths = { shirt: .72, tee: .62, dress: 1, skirt: .45, trousers: .62, jacket: .8, parka: .78, coat: 1.05 }
const { sin, cos, PI } = Math

// Closed, flattened sections. Folds grow towards the hem. Pinch the sides back
// to the seam instead of ending the folds in sharp points there.
function drape(rows, low) {
  const count = low ? 16 : 32, positions = [], indices = []
  for (const [j, [y, width, thick, depth = 0, offset = 0]] of rows.entries()) {
    for (let i = 0; i < count; ++i) {
      const t = i * 2 * PI / count, v = sin(t)
      const fold = depth * (sin(v * 11 + y) + .42 * cos(v * 18 - y)) * cos(t) ** 2
      positions.push(thick * cos(t) + fold, y + depth * sin(9 * v), offset + v * width)
      const a = j * count + i, b = j * count + (i + 1) % count
      if (j) indices.push(a - count, b - count, a, a, b - count, b)
    }
  }
  const last = (rows.length - 1) * count
  for (let i = 1; i < count - 1; i++) indices.push(0, i + 1, i, last, last + i, last + i + 1)
  const g = new T.BufferGeometry()
  g.setAttribute('position', new T.Float32BufferAttribute(positions, 3))
  g.setIndex(indices)
  g.computeVertexNormals()
  return g
}

/** A single indexed mesh with vertex colours. The centre of a 24 mm rod is at the origin. */
export function onHanger(kind, colour, size = 1, detail = 'high') {
  if (!Object.hasOwn(lengths, kind) || !Number.isInteger(colour) || colour < 0 || colour > 0xffffff ||
      !Number.isFinite(size) || size < .55 || size > 1.1 || !['high', 'low'].includes(detail)) throw RangeError('Check hanger options')
  const low = detail === 'low', pieces = [], tint = new T.Color(colour), shade = n => tint.clone().multiplyScalar(n)
  function put(g, c) {
    g.deleteAttribute('uv')
    if (c !== undefined) {
      const data = new Float32Array(3 * g.attributes.position.count), rgb = new T.Color(c)
      for (let k = 0; k < data.length; k += 3) rgb.toArray(data, k)
      g.setAttribute('color', new T.BufferAttribute(data, 3))
    }
    pieces.push(g)
  }
  const span = .22 * Math.min(1, .35 + .65 * size), len = lengths[kind] * size
  const outer = kind === 'jacket' || kind === 'coat'
  const drop = .046
  const bar = -.05 - drop, metal = 0xa2a19d, wood = 0xb48353
  // Hook, neck, sloping arms and the trouser bar. The inside of the hook rests on the rod.
  put(new T.TorusGeometry(.015, .003, 6, 18, 1.5 * PI).rotateY(PI / 2), metal)
  const neck = outer ? .045 : .035
  put(new T.CylinderGeometry(.003, .003, neck, 8).translate(0, -.015 - neck / 2, 0), metal)
  // Under a shoulder seam the arms are slim, lie below the cloth and end short of the sleeve.
  // A trouser or skirt hanger shows its full width.
  const [reach, fall, top, thick, high] = kind === 'skirt' || kind === 'trousers' ? [.89, drop, .05, .016, .012]
    : outer ? [.68, .14 * len, .06, .008, .009] : [kind === 'dress' ? .58 : .72, drop, .05, .01, .01]
  for (const s of [-1, 1]) put(new T.BoxGeometry(thick, high, Math.hypot(span * reach, fall))
    .rotateX(s * Math.atan2(fall, span * reach)).translate(0, -top - fall / 2, s * span * reach / 2), wood)
  if (kind === 'skirt' || kind === 'trousers')
    put(new T.CylinderGeometry(.005, .005, 1.8 * span, 8).rotateX(PI / 2).translate(0, bar, 0), wood)
  const cloth = (rows, tone = tint) => put(drape(rows, low), tone)
  if (outer) {
    // Use the same lapels, lining, pockets and sleeves as the loose coat.
    // Neighbouring garments press the cloth flatter on a crowded rail.
    const { parts } = coatCut({ cloth: tint, under: shade(.66), lining: shade(.45), button: 0x251f1c, label: 0xcac0a2 },
      { hanging: true, simple: low, adult: true })
    for (const cut of Object.values(parts)) {
      put(cut.skin().geometry.rotateY(PI / 2).scale(.39, len / .84, span / .26).translate(0, -.046, 0))
    }
  } else if (kind === 'trousers') {
    const w = span * .8
    put(new T.CylinderGeometry(.013, .013, w * 2, 12).rotateX(PI / 2).translate(0, bar, 0), tint)
    for (const s of [-1, 1]) {
      const z = s * w * .5
      cloth([[bar, w * .5, .013, 0, z], [bar - .15 * len, w * .5, .016, .002, z],
        [bar - .48 * len, w * .44, .012, .005, z], [bar - .5 * len, w * .44, .013, .004, z]])
    }
  } else if (kind === 'skirt') {
    for (const s of [-1, 1]) put(new T.BoxGeometry(.032, .032, .022).translate(0, bar - .007, s * span * .55), metal)
    cloth([[bar, span * .68, .011], [bar - .03, span * .68, .014], [bar - .5 * len, span * .89, .017, .004],
      [bar - len, span * 1.13, .021, .009]])
  } else if (kind === 'parka') {
    // Quilted channels, with the hood lying down the back. Front towards +X like the coat.
    const top = -.052, w = span * .94, hem = top - len, channels = 6, step = 4
    const quilt = (from, to, count, row) => Array.from({ length: count * step + 1 }, (_, i) => {
      const t = i / (count * step)
      return row(from + (to - from) * t, .6 + .4 * Math.abs(sin(PI * t * count)) ** .5, t)
    })
    const body = quilt(bar, hem + .035, channels, (y, puff, t) => [y, w * (.97 + .03 * puff), (.019 + .004 * t) * puff, .0015])
    cloth([[top, .32 * w, .012], ...body])
    cloth([[hem + .038, .97 * w, .015], [hem + .019, .95 * w, .017], [hem, .95 * w, .015]], shade(.68))
    for (const s of [-1, 1]) {
      const end = top - .8 * len, out = t => s * w * (.85 + .18 * Math.min(1, 4 * t) ** .5)
      cloth([[bar + .012, .02, .012, 0, s * w * .84], ...quilt(bar - .012, end + .026, 5, (y, puff, t) => [y, (.046 - .008 * t) * (.8 + .2 * puff), .021 * puff, 0, out(t)])])
      cloth([[end + .028, .03, .013, 0, out(1)], [end, .028, .014, 0, out(1)]], shade(.68))
    }
    // The zip follows the channels, and a flap covers each pocket.
    const at = y => {
      const i = Math.max(1, body.findIndex(r => r[0] <= y)), [a, b] = [body[i - 1], body[i]], t = (y - a[0]) / (b[0] - a[0])
      return a[2] + t * (b[2] - a[2])
    }
    for (let i = 1; i < body.length; i++) {
      const [a, b] = [body[i - 1], body[i]], rise = b[0] - a[0], out = b[2] - a[2]
      put(new T.BoxGeometry(.003, Math.hypot(rise, out) + .001, .008).rotateZ(Math.atan2(out, -rise))
        .translate((a[2] + b[2]) / 2 + .001, (a[0] + b[0]) / 2, 0), shade(.3))
    }
    const pocket = top - .66 * len
    for (const s of [-1, 1]) put(new T.BoxGeometry(.004, .016, .3 * w).rotateX(s * .5).translate(at(pocket) * .9, pocket, s * w * .55), shade(.6))
    // The empty hood, the rolled edge round the neck and the dark opening inside it.
    const deep = .26 * len, hood = [[top + .012, .3, .007], [top, .4, .0095], [top - .25 * deep, .47, .0105], [top - .6 * deep, .46, .0105],
      [top - .85 * deep, .34, .009], [top - deep, .14, .005]]
    put(drape(hood.map(([y, half, thick]) => [y, half * w, thick, .0012]), low).translate(-.0195, 0, 0), tint)
    cloth([[top + .016, .29 * w, .014], [top + .003, .36 * w, .019], [top - .012, .4 * w, .018]], shade(.8))
    cloth([[top + .0165, .24 * w, .009], [top + .012, .25 * w, .0095]], shade(.35))
  } else {
    const top = -.052, dress = kind === 'dress', w = span * (dress ? .74 : .92)
    const rows = [[top, .32 * w, .011], [bar, w, .016], [top - .23 * len, w, .018, .003]]
    if (dress) rows.push([top - .38 * len, .83 * w, .014, .002])
    const hem = dress ? span * 1.17 : w
    cloth([...rows, [top - .68 * len, (w + hem) / 2, .016, .005], [top - len, hem, .017, .007]])
    if (dress) cloth([[top - .37 * len, .86 * w, .017], [top - .4 * len, .88 * w, .018]], shade(.65))
    else for (const s of [-1, 1]) {
      const end = top - len * (kind === 'tee' ? .28 : .81)
      cloth([[bar + .009, .021, .012, 0, s * w * .85], [bar - .035, .039, .015, 0, s * w],
        [end + .02, .031, .014, .003, s * (w + .018)], [end, .031, .015, .003, s * (w + .018)]])
    }
    cloth([[top + .008, .29 * w, .013], [top - .009, .38 * w, .016]], shade(.72))
    if (kind === 'shirt') for (let i = 1; i <= 5; i++)
      put(new T.SphereGeometry(.004, 6, 4).translate(.018, top - len * i / 6, 0), 0xeee7d6)
  }
  return mergeGeometries(pieces)
}
