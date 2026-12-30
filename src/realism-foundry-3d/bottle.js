import * as THREE from 'three'

// Radius and height in metres. A third coordinate gives the exponent of
// a superellipse, 2 for a circle. Label bounds are bottom, top, sweep.
const TURN = Math.PI * 2
const shapes = {
  // Bitters, with an oversized paper wrap and an open, narrow pourer.
  dash: { full: .099, label: [.008, .082, TURN], glass: [
    [.018, 0], [.021, .004], [.021, .088], [.01722, .1], [.0085, .122], [.0085, .126],
    [.0101, .128], [.0101, .137], [.0075, .138]] },
  beer: { full: .18, label: [.017, .105, TURN], glass: [
    [.029, 0], [.032, .002], [.033, .006], [.033, .116], [.032, .125], [.029, .135], [.02, .154],
    [.017, .166], [.013, .209], [.013, .216], [.015, .219], [.015, .222], [.013, .224], [.013, .233]] },
  // Scotch, a straight body and broad, round shoulders.
  malt: { full: .205, label: [.04, .135, 2.5], glass: [
    [.0335, 0], [.037, .004], [.0378, .012], [.0378, .166], [.0368, .178], [.032, .19], [.022, .2], [.0155, .209],
    [.0138, .22], [.0138, .247], [.0158, .249], [.0158, .262], [.0128, .264]] },
  // Whiskey in four flat sides under flat shoulders.
  square: { full: .186, label: [.03, .14, 1.5], glass: [
    [.0335, 0, 7], [.0355, .004, 7], [.036, .012, 7], [.036, .168, 7], [.0348, .176, 6], [.027, .186, 4], [.0165, .195, 2.4],
    [.014, .205], [.0136, .236], [.0156, .238], [.0156, .249], [.0126, .251]] },
  // A broad base drawn in towards the neck.
  pot: { full: .19, label: [.035, .115, 2.4], glass: [
    [.037, 0], [.0425, .006], [.0438, .02], [.0432, .06], [.0408, .11], [.0378, .148], [.033, .17], [.024, .188], [.0162, .2],
    [.0138, .212], [.0138, .24], [.0162, .242], [.0162, .254], [.0128, .256]] },
  // Gin, tall and straight, its shoulders cut off square.
  tall: { full: .212, label: [.045, .15, 2.3], glass: [
    [.0335, 0], [.0358, .003], [.0362, .012], [.0362, .194], [.035, .203], [.027, .211], [.018, .216], [.0148, .224],
    [.0145, .26], [.0165, .262], [.0165, .272], [.0128, .274]] },
  // Gin from an apothecary's jar: short, thick, a stub of a neck.
  apothecary: { full: .152, label: [.03, .105, 2.1], glass: [
    [.0405, 0], [.0438, .004], [.0445, .014], [.0445, .126], [.0425, .14], [.034, .152], [.022, .16], [.0165, .167],
    [.0158, .188], [.0185, .19], [.0185, .202], [.0138, .204]] },
  // Rum, squat, its shoulders sloping to a short neck.
  squat: { full: .156, label: [.028, .098, 2.3], glass: [
    [.042, 0], [.046, .005], [.0472, .016], [.047, .1], [.0448, .122], [.036, .144], [.0235, .159], [.0165, .17],
    [.0148, .182], [.0148, .202], [.0172, .204], [.0172, .215], [.0132, .217]] },
  // Vodka, a tall column rounding into a long neck.
  column: { full: .235, label: [.055, .155, 2.1], glass: [
    [.0318, 0], [.034, .003], [.0344, .012], [.0344, .2], [.0332, .216], [.0285, .231], [.0205, .243], [.0155, .254],
    [.0142, .266], [.0142, .283], [.0158, .285], [.0158, .294], [.0126, .296]] },
  // Liqueurs, a round flask, and a bell drawn in at the waist.
  round: { full: .142, label: [.032, .088, 1.9], glass: [
    [.03, 0], [.0365, .006], [.0445, .026], [.0482, .058], [.0462, .09], [.0375, .116], [.0255, .134], [.0165, .148],
    [.0138, .164], [.0138, .204], [.016, .206], [.016, .216], [.0126, .218]] },
  bell: { full: .19, label: [.028, .104, 2.3], glass: [
    [.0375, 0], [.0412, .005], [.042, .018], [.0385, .05], [.0345, .086], [.0322, .12], [.0325, .148], [.0338, .165],
    [.0305, .184], [.0212, .202], [.0148, .218], [.0134, .236], [.0134, .254], [.0154, .256], [.0154, .266], [.0124, .268]] },
  // Vermouth, slim, its shoulders one long slope.
  slim: { full: .24, label: [.036, .142, 2.8], glass: [
    [.0325, 0], [.035, .004], [.0354, .014], [.0354, .158], [.0335, .182], [.0275, .21], [.0202, .234], [.0155, .252],
    [.0142, .266], [.0142, .284], [.0158, .286], [.0158, .295], [.0126, .297]] },
  // Wine with high shoulders, sloping ones, none, and thick glass for the pressure.
  bordeaux: { full: .232, label: [.05, .14, 2.5], glass: [
    [.0335, 0], [.0364, .004], [.037, .014], [.037, .182], [.0358, .194], [.0296, .208], [.0205, .219], [.0153, .23],
    [.0138, .246], [.0136, .283], [.0148, .285], [.0148, .292], [.0136, .298], [.0112, .299]] },
  burgundy: { full: .226, label: [.036, .12, 2.5], glass: [
    [.0375, 0], [.0405, .004], [.0412, .014], [.0412, .132], [.039, .155], [.035, .18], [.029, .205], [.022, .23],
    [.0165, .252], [.0138, .27], [.0138, .28], [.015, .282], [.015, .289], [.0138, .295], [.0112, .296]] },
  flute: { full: .27, label: [.045, .125, 2.4], glass: [
    [.033, 0], [.0358, .004], [.0364, .014], [.0364, .128], [.0345, .162], [.0288, .206], [.0218, .246], [.0162, .278],
    [.0142, .3], [.014, .315], [.015, .317], [.015, .322], [.0138, .327], [.0112, .328]] },
  champagne: { full: .235, label: [.05, .13, 2.2], glass: [
    [.0385, 0], [.0425, .005], [.0438, .018], [.0438, .134], [.0418, .156], [.035, .184], [.026, .21], [.0192, .232],
    [.0164, .25], [.0152, .278], [.0178, .281], [.0178, .289], [.0152, .292], [.0148, .3], [.0116, .301]] },
}

const glassColours = { amber: 0x6a360d, clear: 0xe7f4ed, olive: 0x40511a, green: 0x22501a, blue: 0x264474 }
const liquidColours = { gold: 0xb84d07, amber: 0x993306, red: 0x540717, straw: 0xe9c778, clear: 0xdfece6 }

function section(rings, height, offset = 0) {
  const i = rings.findIndex(([, y]) => y >= height)
  const [r, y, corner = 2] = rings[i < 0 ? rings.length - 1 : i]
  if (i <= 0) return [r + offset, height, corner]
  const [r0, y0, c0 = 2] = rings[i - 1]
  const t = (height - y0) / (y - y0)
  return [r0 + (r - r0) * t + offset, height, c0 + (corner - c0) * t]
}

function between(rings, low, high, offset = 0) {
  return [
    section(rings, low, offset),
    ...rings.filter(([, y]) => y > low && y < high).map(([r, y, c]) => [r + offset, y, c]),
    section(rings, high, offset)
  ]
}

function loft(rings, segments, arc = TURN, crimp = false) {
  const position = [], uv = [], index = []
  const low = Math.min(...rings.map(r => r[1])), high = Math.max(...rings.map(r => r[1]))
  const row = segments + 1
  rings.forEach(([r, y, corner = 2], j) => {
    for (let k = 0; k <= segments; k++) {
      const a = arc * (k / segments - .5), s = Math.sin(a), c = Math.cos(a)
      const out = r * (Math.abs(s) ** corner + Math.abs(c) ** corner) ** (-1 / corner)
      const radius = crimp && j < 2 && k % 2 ? .9 * out : out
      position.push(radius * s, y, radius * c)
      uv.push(k / segments, high > low ? (y - low) / (high - low) : 0)
      if (!j || !k) continue
      const d = j * row + k, b = d - row
      if (rings[j - 1][0] > 0) index.push(b - 1, b, d)
      if (r > 0) index.push(b - 1, d, d - 1)
    }
  })
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(position, 3))
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2))
  g.setIndex(index)
  g.computeVertexNormals()
  if (arc >= 2 * Math.PI - 1e-6) {
    // The seam at the back is one edge, not two.
    const normal = g.attributes.normal
    const n = new THREE.Vector3(), m = new THREE.Vector3()
    for (let j = 0; j < rings.length; j++) {
      const a = j * row, b = a + segments
      n.fromBufferAttribute(normal, a).add(m.fromBufferAttribute(normal, b)).normalize()
      normal.setXYZ(a, n.x, n.y, n.z)
      normal.setXYZ(b, n.x, n.y, n.z)
    }
  }
  return g
}

function mesh(parent, name, geometry, material, pivot = 0) {
  const part = new THREE.Mesh(geometry.translate(0, -pivot, 0), material)
  part.name = name
  part.position.y = pivot
  parent.add(part)
  return part
}

const finish = (name, color, roughness, metalness = 0) =>
  new THREE.MeshStandardMaterial({ name, color, roughness, metalness })

function label(root, rings, [low, high, arc], n) {
  // Share the wall's meridians, even on a coarse square bottle.
  const steps = 2 * Math.round(n * arc / TURN / 2)
  const paper = finish('Blank paper', 0xf0e3c9, .65)
  paper.side = THREE.DoubleSide
  mesh(root, 'Label', loft(between(rings, low, high, n === 24 ? .0007 : .00025), steps, TURN * steps / n), paper)
}

// Integrate horizontal slices as in the bar. Subtract the punt, so the
// last few drops form a ring and never show through the underside.
function fill(root, inside, full, rise, level, colour, n) {
  if (!level) return
  const [radius, floor] = inside[0], toe = radius * .85
  const inner = y => toe * Math.max(0, 1 - (y - floor) / rise)
  const step = (full - floor) / 64
  const areas = Array.from({ length: 64 }, (_, i) => {
    const y = floor + (i + .5) * step
    return section(inside, y)[0] ** 2 - inner(y) ** 2
  })
  let rest = level * areas.reduce((a, b) => a + b, 0), top = full
  for (const [i, area] of areas.entries()) {
    if (rest <= area) {
      top = floor + (i + rest / area) * step
      break
    }
    rest -= area
  }
  const rings = [[inner(top), Math.min(floor + rise, top)], [toe, floor],
    ...between(inside, floor, top), [inner(top), top]]
  // A darker shoulder and a glint along the meniscus survive GLB export
  // without the bar's backlight shader. Keep the centre of the drink flat.
  const [r, , corner] = rings.at(-2)
  const edge = Math.min(.0008, (top - floor) * .2)
  rings.splice(-1, 0, [r - edge, top - edge, corner], [r - 2 * edge, top - edge, corner])
  rings.at(-1)[1] -= edge
  const geometry = loft(rings, n)
  const material = finish('Liquid ' + colour, liquidColours[colour], .15, .08)
  const colours = []
  for (const [j, [, y]] of rings.entries()) {
    const k = j === rings.length - 4 ? 1 : .35 + .5 * (top - y) / (top - floor)
    for (let i = 0; i <= n; i++) colours.push(k, k, k)
  }
  material.vertexColors = true
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(colours, 3))
  mesh(root, 'Liquid', geometry, material)
}

function closureFor(shape) {
  if (shape === 'dash') return 'dasher'
  if (shape === 'beer') return 'crown'
  if (shape === 'champagne') return 'wired'
  if (['burgundy', 'bordeaux', 'flute'].includes(shape)) return 'foil'
  if (['tall', 'column', 'slim'].includes(shape)) return 'screw'
  return 'stopper'
}

export function bottleHeight(shape) {
  if (shape === 'can') return .116
  if (!Object.hasOwn(shapes, shape)) throw RangeError('Check shape')
  const extra = { dasher: 0, crown: .003, foil: .0014, wired: .0255, screw: .0034, stopper: .0245 }
  return shapes[shape].glass.at(-1)[1] + extra[closureFor(shape)]
}

function close(root, rings, kind, n) {
  const lip = rings.at(-1)[1]
  const wide = Math.max(...rings.filter(([, y]) => y > lip - .025).map(([r]) => r))
  const gold = finish('Brass', 0xffc460, .31, .8)
  const cork = finish('Cork', 0xb98d5c, .86)
  const turned = finish('Lacquer', 0x311a14, .28, .24)
  const part = (name, outline, surface, pivot = lip) => mesh(root, name, loft(outline, n), surface, pivot)

  if (kind === 'dasher') {
    part('Dasher', [[.0053, lip - .008], [.0054, lip - .001], [.0058, lip], [.0015, lip],
      [.0015, lip - .008], [.0053, lip - .008]], gold)
  } else if (kind === 'crown') {
    // Crimp only the skirt. The opener can carry the cap by its centre.
    const cap = loft([[.015, .228], [.016, .229], [.015, .235], [.013, .236], [0, .236]], 48, TURN, true)
    const crown = mesh(root, 'Cap', cap, gold, .232)
    gold.side = THREE.DoubleSide
    mesh(crown, 'Liner', new THREE.CircleGeometry(.0129, n).rotateX(Math.PI / 2).translate(0, .002, 0), finish('Seal', 0xeee3cc, .8))
    part('Band', between(rings, .193, .196, .00025), gold, 0)
  } else if (kind === 'screw') {
    const r = wide + .0008, foot = lip - .017
    const cap = part('Cap', [[r, foot], [r + .0004, foot + .001], [r + .0004, foot + .003],
      [r, foot + .0035], [r, lip + .002], [r - .001, lip + .0032], [0, lip + .0034]], gold)
    cap.material.side = THREE.DoubleSide
  } else if (kind === 'stopper') {
    const stopper = new THREE.Group()
    stopper.name = 'Stopper'
    stopper.position.y = lip
    root.add(stopper)
    mesh(stopper, 'Cork', loft([[0, -.02], [.0094, -.02], [.0098, -.001], [.0102, .0035]], n), cork)
    mesh(stopper, 'Cap', loft([[0, .003], [wide * .8, .003], [wide + .0012, .0035], [wide + .0016, .006],
      [wide + .0016, .021], [wide + .0004, .0235], [wide * .6, .0245], [0, .0245]], n), turned)
  } else {
    // The lower foil stays on the neck after opening.
    const sparkling = kind === 'wired', foil = sparkling ? gold : finish('Foil', 0x611c24, .33, .54)
    foil.side = THREE.DoubleSide
    const cut = lip - .014, offset = sparkling ? .0009 : .0007
    part('Sleeve', between(rings, lip - (sparkling ? .096 : .062), cut, offset), foil, 0)
    const head = sparkling
      ? [[.0168, lip - .004], [.0162, lip + .003], [.0184, lip + .01], [.0182, lip + .017], [.0142, lip + .0235], [0, lip + .0255]]
      : [[.0128, lip + .0012], [0, lip + .0014]]
    part('Foil', [...between(rings, cut, lip - (sparkling ? .012 : .002), offset), ...head], foil)
    const top = sparkling
      ? [[.0098, lip], [.015, lip + .003], [.016, lip + .014], [.013, lip + .021], [0, lip + .022]]
      : [[.0092, lip - .0012], [0, lip - .0012]]
    part('Cork', [[0, lip - .025], [.0094, lip - .025], [.0098, lip - .002], ...top], cork)
  }
}

function can(root, top, level, colour, n) {
  const aluminium = finish('Aluminium', 0xe9e9e9, .27, .86)
  aluminium.side = THREE.DoubleSide
  const wall = [[0, .006], [.018, .003], [.024, 0], [.026, 0], [.028, .001], [.029, .004],
    [.032, .006], [.033, .009], [.033, top - .014], [.032, top - .011], [.027, top - .005],
    [.028, top - .002], [.028, top], [.026, top], [.025, top - .003], [.023, top - .004], [.021, top - .003]]
  mesh(root, 'Can', loft(wall, n), aluminium)
  label(root, wall, [.009, top - .014, TURN], n)
  fill(root, between(wall, .009, top - .014, -.0003), top - .014, .003, level, colour, n)

  // The cut begins just beyond the rivet. A shallow recess masks the
  // clearance around the moving plate when viewed from above.
  const lid = new THREE.Shape(), hole = new THREE.Path()
  lid.absarc(0, 0, .021, 0, TURN)
  hole.absellipse(0, -.012, .007, .007, 0, TURN, true)
  lid.holes.push(hole)
  const deck = top - .003
  mesh(root, 'Lid', new THREE.ShapeGeometry(lid, n / 2).rotateX(-Math.PI / 2), aluminium).position.y = deck
  const crease = new THREE.RingGeometry(.95, 1, n).scale(.007, .007, 1).rotateX(-Math.PI / 2)
  mesh(root, 'Crease', crease, finish('Scored metal', 0x484644, .4, .45)).position.set(0, deck - .00008, .012)
  const score = new THREE.CircleGeometry(1, n).scale(.0067, .0067, 1).rotateX(-Math.PI / 2)
  mesh(root, 'Score', score.translate(0, 0, -.007), aluminium).position.set(0, deck, .019)

  // The ring rises towards the back as its nose presses down into the score.
  const tab = new THREE.Group()
  tab.name = 'Tab'
  tab.position.set(0, deck + .0013, .003)
  root.add(tab)
  const ring = new THREE.TorusGeometry(.006, .00125, 8, n).scale(1, 1.48, .72).rotateX(Math.PI / 2)
  mesh(tab, 'Ring', ring, aluminium).position.z = -.01
  const nose = new THREE.Shape()
  nose.moveTo(-.006, .007)
  nose.lineTo(-.004, -.003)
  nose.quadraticCurveTo(0, -.01, .004, -.003)
  nose.lineTo(.006, .007)
  nose.quadraticCurveTo(0, 0, -.006, .007)
  const plate = new THREE.ExtrudeGeometry(nose, { depth: .0005, bevelThickness: .00025, bevelSize: .0003,
    bevelSegments: 2, curveSegments: n / 4 })
  mesh(tab, 'Nose', plate.rotateX(-Math.PI / 2).translate(0, -.00025, 0), aluminium)
  const rivet = loft([[.002, 0], [.002, .0018], [.0017, .0022], [0, .0023]], n / 2)
  mesh(root, 'Rivet', rivet, aluminium).position.set(0, deck, .003)
}

// The height includes the closure. For cans vary the straight wall only,
// keeping the same lid, tab, rim, shoulder and foot for a tall can.
export function bottle(options = {}) {
  const { shape = 'beer', height = null, glass = 'amber', liquid = 'gold', level = 1, detail = 'high' } = options
  for (const key of Object.keys(options)) {
    if (!['shape', 'height', 'glass', 'liquid', 'level', 'detail'].includes(key)) throw RangeError('Unknown option ' + key)
  }
  if (typeof shape !== 'string' || typeof glass !== 'string' || typeof liquid !== 'string' ||
      !Object.hasOwn(glassColours, glass) || !Object.hasOwn(liquidColours, liquid)) throw RangeError('Check shape, glass and liquid')
  if (height !== null && (!Number.isFinite(height) || height < .09 || height > .45)) throw RangeError('Check height')
  if (!Number.isFinite(level) || level < 0 || level > 1) throw RangeError('Check level')
  if (detail !== 'high' && detail !== 'low') throw RangeError('Check detail')
  const natural = bottleHeight(shape), n = detail === 'low' ? 24 : 72
  const root = new THREE.Group()
  root.name = shape === 'can' ? 'Drink can' : 'Bottle'
  if (shape === 'can') {
    can(root, height ?? natural, level, liquid, n)
    return { root }
  }
  const { glass: rings, full, label: paper } = shapes[shape]
  const lip = rings.at(-1)[1], kind = closureFor(shape)
  const rise = kind === 'wired' ? .016 : kind === 'foil' ? .012 : .006
  const [foot, , corner] = rings[0]
  const floor = .006
  const inside = between(rings, floor, lip - (kind === 'dasher' ? .016 : .026), -.0027)
  const throat = kind === 'dasher'
    ? [[.006, lip], [.0055, lip - .004]]
    : [[.0104, lip], [.0102, lip - .001], [.0102, lip - .025]]
  const outline = [[0, rise], [.016, rise * .57], [foot * .88, 0, corner], ...rings,
    ...throat, ...inside.slice().reverse(),
    [inside[0][0] * .85, floor], [0, floor + rise]]
  const material = new THREE.MeshPhysicalMaterial({
    name: 'Glass ' + glass, color: glassColours[glass], roughness: .08, transmission: 1, ior: 1.5, thickness: .003
  })
  mesh(root, 'Glass', loft(outline, n), material)
  label(root, rings, paper, n)
  fill(root, between(inside, floor + .0002, full, -.0002), full, rise, level, liquid, n)
  close(root, rings, kind, n)
  root.scale.setScalar((height ?? natural) / natural)
  return { root }
}
