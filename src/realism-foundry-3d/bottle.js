import * as THREE from 'three'

// Radius and height in metres. A third coordinate gives the exponent of
// a superellipse, 2 for a circle and 1 for the rounded triangle. The
// optional fourth value is the half-depth along Z, otherwise equal to
// the radius along X. Label bounds are bottom, top, sweep.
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
  // A broad front panel, with one rounded corner towards the back.
  triangular: { full: .207, label: [.042, .136, 1.75], glass: [
    [.039, 0, 1], [.043, .005, 1], [.04428, .012, 1], [.04428, .164, 1], [.043, .176, 1.05],
    [.037, .189, 1.25], [.024, .202, 1.68], [.015, .212], [.0138, .222], [.0138, .246],
    [.0158, .248], [.0158, .261], [.0128, .263]] },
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

const glassColours = { amber: 0xc47b33, clear: 0xf9fffb, olive: 0x8c9a39, green: 0x5caa38, blue: 0x507bc1 }
const liquidColours = { gold: 0xb84d07, amber: 0x993306, red: 0x540717, straw: 0xe9c778, clear: 0xdfece6 }

function section(rings, height, offset = 0) {
  const i = rings.findIndex(([, y]) => y >= height)
  const [r, y, corner = 2, z = r] = rings[i < 0 ? rings.length - 1 : i]
  if (i <= 0) return [r + offset, height, corner, z + offset]
  const [r0, y0, c0 = 2, z0 = r0] = rings[i - 1]
  const t = (height - y0) / (y - y0)
  return [r0 + (r - r0) * t + offset, height, c0 + (corner - c0) * t, z0 + (z - z0) * t + offset]
}

function between(rings, low, high, offset = 0) {
  return [
    section(rings, low, offset),
    ...rings.filter(([, y]) => y > low && y < high).map(([r, y, c, z = r]) => [r + offset, y, c, z + offset]),
    section(rings, high, offset)
  ]
}

// Round the changes of slope between the paper and the finish. Cut back
// by at most 5 mm on each side so the label, fill marks and fittings stay put.
function shoulders(rings, start, end) {
  return rings.flatMap(([r, y, c = 2, z = r], i) => {
    if (y <= start || y >= end) return [rings[i]]
    const toward = ([radius, height, corner = 2, depth = radius]) => {
      const t = Math.min(.45, .005 / Math.hypot(radius - r, height - y), (y - start) / Math.abs(height - y))
      return [(radius - r) * t, (height - y) * t, (corner - c) * t, (depth - z) * t]
    }
    const a = toward(rings[i - 1]), b = toward(rings[i + 1])
    return [0, .5, 1].map(t => [r, y, c, z].map((x, k) => x + (1 - t) ** 2 * a[k] + t ** 2 * b[k]))
  })
}

// A threefold polar curve. At .12 the sides are still convex. Normalize
// the widest meridian (75 degrees) and fit the depth to a 75.44 mm shelf
// space at 88.56 mm width. Fade to a circle as the shoulder narrows.
function radial(s, c, corner) {
  if (corner >= 2) return (Math.abs(s) ** corner + Math.abs(c) ** corner) ** (-1 / corner)
  const z = c / .8856
  const triangle = 1 / (1.0548 * Math.hypot(s, z) * (1 + .12 * Math.cos(3 * Math.atan2(s, z))))
  return 1 + (2 - corner) * (triangle - 1)
}

function loft(rings, segments, arc = TURN, crimp = false, gap = 0, backGap = 0, panel = null) {
  const position = [], uv = [], index = []
  const low = Math.min(...rings.map(r => r[1])), high = Math.max(...rings.map(r => r[1]))
  const row = segments + 1
  rings.forEach(([r, y, corner = 2, z = r], j) => {
    for (let k = 0; k <= segments; k++) {
      const a = arc * (k / segments - .5), s = Math.sin(a), c = Math.cos(a)
      const out = r * radial(s, c, corner)
      const radius = crimp && j < 2 && k % 2 ? .9 * out : out
      if (panel) position.push(r * panel[k][0], y, r * panel[k][1])
      else position.push(radius * s, y, (z === r ? radius : z * radial(s, c, corner)) * c)
      uv.push(panel ? panel[k][2] / arc + .5 : k / segments, high > low ? (y - low) / (high - low) : 0)
      if (!j || !k || j === gap || j === backGap) continue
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

const labelSteps = (arc, n) => 2 * Math.round(n * arc / TURN / 2)

// A small repeating relief leaves the entire colour map free for host artwork.
function paperGrain(width, height) {
  const size = 64, data = new Uint8Array(size * size * 4)
  let seed = 198
  const fibre = () => 128 + ((seed = Math.imul(seed, 1664525) + 1013904223 | 0) >> 25)
  for (let i = 0; i < data.length; i += 4) data.set([fibre(), fibre(), 255, 255], i)
  const grain = new THREE.DataTexture(data, size, size)
  grain.wrapS = grain.wrapT = THREE.RepeatWrapping
  grain.repeat.set(Math.max(1, Math.round(width / .019)), height / .019)
  grain.generateMipmaps = true
  grain.minFilter = THREE.LinearMipmapLinearFilter
  grain.magFilter = THREE.LinearFilter
  grain.needsUpdate = true
  return grain
}

// Cut a panel of the original length from the resized wall. Walk its
// actual facets from the middle, including a partial facet at the edge.
function cutPanel(corner, steps, n, ratio, aspect) {
  const original = meridians(n, null, corner).slice(n / 2)
  const ring = aspect === 1 ? original : meridians(n, null, corner, aspect).slice(n / 2)
  const length = (ring, i) => Math.hypot(ring[i][0] - ring[i-1][0], ring[i][1] - ring[i-1][1])
  let left = 0
  for (let i = 1; i <= steps / 2; i++) left += length(original, i) / ratio
  for (let i = 1; i < ring.length; i++) {
    const d = length(ring, i)
    if (left <= d) {
      const [x, z] = ring[i-1], t = left / d
      return 2 * Math.atan2(x + (ring[i][0] - x) * t, z + (ring[i][1] - z) * t)
    }
    left -= d
  }
  return TURN
}

function label(root, rings, [low, high, arc], n, can = false, panel = null) {
  // Share the wall's meridians, even on a coarse square bottle.
  const steps = panel ? panel.length - 1 : labelSteps(arc, n), sweep = panel ? arc : TURN * steps / n
  const paper = can ? finish('Blank paper', colours.aluminium, .34, .77) : finish('Blank paper', 0xeee0bf, .8)
  paper.side = THREE.DoubleSide
  // Leave depth clearance at grazing angles even after export, where
  // polygon offset is unavailable. Roll the cut edges down to the glass.
  const offset = can ? 0 : n === 24 ? .0007 : .00055
  const rows = between(rings, low, high, offset)
  if (!can && n === 72) {
    paper.normalMap = paperGrain(rows[0][0] * sweep, high - low)
    paper.normalScale.set(.21, .21)
    rows.splice(1, 0, section(rings, low + .00022, offset))
    rows.splice(-1, 0, section(rings, high - .00022, offset))
    rows[0][0] -= .00032
    rows[0][3] -= .00032
    rows.at(-1)[0] -= .00032
    rows.at(-1)[3] -= .00032
  }
  const geometry = loft(rows, steps, sweep, false, 0, 0, panel)
  if (paper.normalMap) geometry.computeTangents()
  mesh(root, 'Label', geometry, paper)
}

// Integrate horizontal slices as in the bar. Subtract the punt, so the
// last few drops form a ring and never show through the underside.
// Every level of detail takes the height of the surface from here.
function surface(inside, full, rise, level) {
  const [radius, floor] = inside[0], toe = radius * .85
  const inner = y => toe * Math.max(0, 1 - (y - floor) / rise)
  const step = (full - floor) / 64
  const areas = Array.from({ length: 64 }, (_, i) => {
    const y = floor + (i + .5) * step
    const [r, , , z] = section(inside, y)
    return r * z - inner(y) ** 2 * (inside[0][3] / radius)
  })
  let rest = level * areas.reduce((a, b) => a + b, 0), top = full
  for (const [i, area] of areas.entries()) {
    if (rest <= area) {
      top = floor + (i + rest / area) * step
      break
    }
    rest -= area
  }
  return { top, toe, inner }
}

// A full, opaque sleeve replaces the hidden strip. Grazing wall triangles
// can otherwise win a multisample depth test behind the paper. Keep an
// overlap at either cut, including below a partially filled meniscus.
function wrapped(rings, low, high, paper) {
  const ordinary = () => ({ rows: between(rings, low, high), gap: 0 })
  if (!paper || paper[2] !== TURN) return ordinary()
  // The straight can sleeve covers the entire drink up to the lid.
  if (paper[0] === low) return { rows: between(rings, low, high), gap: 1 }
  const bottom = paper[0] + .0002, top = Math.min(paper[1] - .0002, high - .001)
  if (top <= bottom) return ordinary()
  const lower = between(rings, low, bottom)
  return { rows: [...lower, ...between(rings, top, high)], gap: lower.length }
}

function fill(root, inside, full, rise, level, colour, n, paper) {
  if (!level) return
  const floor = inside[0][1], { top, toe, inner } = surface(inside, full, rise, level)
  const { rows, gap } = wrapped(inside, floor, top, paper)
  const foot = inside[0][2] === 1 ? 1 : 2
  const inset = (r, y) => [r, y, foot, r * (inside[0][3] / inside[0][0])]
  const rings = [inset(inner(top), Math.min(floor + rise, top)), inset(toe, floor),
    ...rows, inset(inner(top), top)]
  // A darker shoulder and a glint along the meniscus survive GLB export
  // without the bar's backlight shader. Keep the centre of the drink flat.
  const [r, , corner, z] = rings.at(-2)
  const edge = Math.min(.0008, (top - floor) * .2)
  rings.splice(-1, 0, [r - edge, top - edge, corner, z - edge], [r - 2 * edge, top - edge, corner, z - 2 * edge])
  rings.at(-1)[1] -= edge
  const geometry = loft(rings, n, TURN, false, gap && gap + 2)
  const material = finish('Liquid ' + colour, liquidColours[colour], .15, .08)
  // Even a full wrap can have a meniscus behind it. Bias grazing
  // fragments away from the paper, as on shelf glass.
  material.polygonOffset = true
  material.polygonOffsetFactor = material.polygonOffsetUnits = 1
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

// How far each closure stands above the lip.
const extra = { dasher: 0, crown: .003, foil: .0014, wired: .0255, screw: .0034, stopper: .0245, cork: .0165 }

const widest = (rings, below) => Math.max(...rings.map(([r]) => r).filter((_, i) => rings[i][1] > rings.at(-1)[1] - below))
const crowned = rings => Math.max(...between(rings, rings.at(-1)[1] - .005, rings.at(-1)[1]).map(([r]) => r))

// Compare the finish of the neck with what the closure holds on to.
const holds = {
  // A crown crimps below a lip about 26–30 mm wide.
  crown: rings => crowned(rings) >= .0125 && crowned(rings) <= .0152,
  // A screw cap ends in the hollow under the bead.
  screw: (rings, at) => at(.017) < widest(rings, .025) - .0008,
  // Corks need the 20 mm bore. The dash bottle has a narrow one.
  stopper: rings => rings.at(-1)[0] > .011,
  cork: rings => rings.at(-1)[0] > .011,
  // Foil lies on a neck. It cannot be drawn over a shoulder or the wide
  // ring for the wire.
  foil: (rings, at) => rings.at(-1)[0] > .011 && at(.062) < .022 && widest(rings, .025) < .017,
  wired: (rings, at) => rings.at(-1)[0] > .011 && at(.096) < .0285
}

/** The closures that fit a shape, as values of `closure`. */
export function bottleClosures(shape) {
  if (shape === 'can') return ['standard']
  if (typeof shape !== 'string' || !Object.hasOwn(shapes, shape)) throw RangeError('Check shape')
  const rings = shapes[shape].glass, at = depth => section(rings, rings.at(-1)[1] - depth)[0]
  return ['standard', ...Object.keys(holds).filter(kind => holds[kind](rings, at))]
}

function chosen(shape, closure) {
  const fitting = bottleClosures(shape)
  if (closure !== 'standard' && !Object.hasOwn(holds, closure)) throw RangeError('Check closure')
  if (!fitting.includes(closure)) throw RangeError(`Closure ${closure} does not fit shape ${shape}. Choose ${fitting.join(', ')}`)
  return closure === 'standard' ? closureFor(shape) : closure
}

export function bottleHeight(shape, closure = 'standard') {
  const kind = chosen(shape, closure)
  return shape === 'can' ? .116 : shapes[shape].glass.at(-1)[1] + extra[kind]
}

const colours = { brass: 0xffc460, cork: 0xb98d5c, lacquer: 0x311a14, foil: 0x611c24, aluminium: 0xe9e9e9 }

// The outlines of the closures. The close-up and shelf models share them.
const outlines = {
  crown(rings, lip) {
    const out = crowned(rings) - .013
    return [[.015 + out, lip - .005], [.016 + out, lip - .004], [.015 + out, lip + .002], [.013 + out, lip + .003], [0, lip + .003]]
  },
  screw(rings, lip) {
    const r = widest(rings, .025) + .0008, foot = lip - .017
    return [[r, foot], [r + .0004, foot + .001], [r + .0004, foot + .003],
      [r, foot + .0035], [r, lip + .002], [r - .001, lip + .0032], [0, lip + .0034]]
  },
  // From the lip, where the stopper pivots.
  stopper(rings) {
    const wide = widest(rings, .025)
    return [[0, .003], [wide * .8, .003], [wide + .0012, .0035], [wide + .0016, .006],
      [wide + .0016, .021], [wide + .0004, .0235], [wide * .6, .0245], [0, .0245]]
  },
  // Pushed back into an opened bottle by hand.
  cork: (rings, lip) => [[0, lip - .021], [.0092, lip - .021], [.0098, lip - .002],
    [.0102, lip + .0145], [.0096, lip + .0161], [.0088, lip + .0165], [0, lip + .0165]],
  foil: (rings, lip) => [[Math.max(.0128, rings.at(-1)[0] + .0007), lip + .0012], [0, lip + .0014]],
  wired: (rings, lip) => [[.0168, lip - .004], [.0162, lip + .003], [.0184, lip + .01], [.0182, lip + .017], [.0142, lip + .0235], [0, lip + .0255]]
}
// Foot of the foil and top of the part that follows the neck, both below the lip.
const wraps = { foil: { foot: .062, head: .002, offset: .0007 }, wired: { foot: .096, head: .012, offset: .0009 } }
const cutBelow = .014

function close(root, rings, kind, own, n) {
  const lip = rings.at(-1)[1]
  const gold = finish('Brass', colours.brass, .31, .8)
  const cork = finish('Cork', colours.cork, .86)
  const turned = finish('Lacquer', colours.lacquer, .28, .24)
  const part = (name, outline, surface, pivot = lip) => mesh(root, name, loft(outline, n), surface, pivot)

  if (own === 'dasher') {
    part('Dasher', [[.0053, lip - .008], [.0054, lip - .001], [.0058, lip], [.0015, lip],
      [.0015, lip - .008], [.0053, lip - .008]], gold)
  }
  if (kind === 'dasher') return
  if (kind === 'crown') {
    // Crimp only the skirt. The opener can carry the cap by its centre.
    const cap = loft(outlines.crown(rings, lip), 48, TURN, true)
    const crown = mesh(root, 'Cap', cap, gold, lip - .001)
    gold.side = THREE.DoubleSide
    mesh(crown, 'Liner', new THREE.CircleGeometry(crowned(rings) - .0001, n).rotateX(Math.PI / 2).translate(0, .002, 0), finish('Seal', 0xeee3cc, .8))
    if (own === 'crown') part('Band', between(rings, .193, .196, .00025), gold, 0)
  } else if (kind === 'screw') {
    const cap = part('Cap', outlines.screw(rings, lip), gold)
    cap.material.side = THREE.DoubleSide
  } else if (kind === 'stopper') {
    const stopper = new THREE.Group()
    stopper.name = 'Stopper'
    stopper.position.y = lip
    root.add(stopper)
    mesh(stopper, 'Cork', loft([[0, -.02], [.0094, -.02], [.0098, -.001], [.0102, .0035]], n), cork)
    mesh(stopper, 'Cap', loft(outlines.stopper(rings), n), turned)
  } else {
    // The lower foil stays on the neck after opening.
    const wrap = wraps[kind] ?? wraps[own], sparkling = wrap === wraps.wired
    const foil = sparkling ? gold : finish('Foil', colours.foil, .33, .54)
    foil.side = THREE.DoubleSide
    const cut = lip - cutBelow
    if (wrap) part('Sleeve', between(rings, lip - wrap.foot, cut, wrap.offset), foil, 0)
    if (kind === 'cork') {
      part('Cork', outlines.cork(rings, lip), cork)
      return
    }
    part('Foil', [...between(rings, cut, lip - wrap.head, wrap.offset), ...outlines[kind](rings, lip)], foil)
    const top = sparkling
      ? [[.0098, lip], [.015, lip + .003], [.016, lip + .014], [.013, lip + .021], [0, lip + .022]]
      : [[.0092, lip - .0012], [0, lip - .0012]]
    part('Cork', [[0, lip - .025], [.0094, lip - .025], [.0098, lip - .002], ...top], cork)
  }
}

// A domed bottom stands on an annular foot. The drawn shoulder contracts
// into the double seam, then curls down to the recessed lid.
const canWall = (top, fine = false) => [
  [0, .006], [.018, .0036], [.024, 0], [.0255, 0], [.0265, .0008], [.028, .0036],
  ...fine ? [[.0305, .0052]] : [], [.0325, .007], [.03325, .009],
  [.03325, top - .014], [.0326, top - .0115],
  ...fine ? [[.0314, top - .0098], [.028, top - .007]] : [],
  [.026, top - .0045], ...fine ? [[.0259, top - .0033], [.0268, top - .003]] : [],
  [.0272, top - .0025], [.0272, top - .0006], ...fine ? [[.0269, top - .00015]] : [],
  [.0263, top], ...fine ? [[.0256, top - .00028]] : [],
  [.025, top - .001], [.024, top - .0046], ...fine ? [[.023, top - .0048], [.022, top - .0035]] : [],
  [.021, top - .003]
]

function can(root, top, level, colour, n) {
  const aluminium = finish('Aluminium', colours.aluminium, .27, .86)
  aluminium.side = THREE.DoubleSide
  const wall = canWall(top, n === 72)
  // The printable sleeve replaces the straight wall, just as on the shelf.
  const start = wall.findIndex(([, y]) => y === top - .014)
  mesh(root, 'Can', loft(wall, n, TURN, false, start), aluminium)
  label(root, wall, [.009, top - .014, TURN], n, true)
  fill(root, between(wall, .009, top - .014, -.00055), top - .014, .003, level, colour, n, [.009, top - .014, TURN])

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

// Drop the rings that shape an outline by less than `off` metres.
function lighter(rings, off) {
  const [r0, y0] = rings[0], [r1, y1] = rings.at(-1), long = Math.hypot(r1 - r0, y1 - y0)
  let far = off, at = 0
  for (let i = 1; i < rings.length - 1; i++) {
    const [r, y] = rings[i]
    const away = long ? Math.abs((r1 - r0) * (y0 - y) - (r0 - r) * (y1 - y0)) / long : Math.hypot(r - r0, y - y0)
    if (away > far) [far, at] = [away, i]
  }
  return at ? [...lighter(rings.slice(0, at + 1), off).slice(0, -1), ...lighter(rings.slice(at), off)] : [rings[0], rings.at(-1)]
}

// The corners of a ring with radius 1, from the back round to the back, as
// x, z and angle. The front view keeps its full width. A square bottle has its
// corners cut by two or three edges, so its four sides stay flat.
function meridians(sides, shape, corner = 2, aspect = 1) {
  if (aspect !== 1) return meridians(sides, shape, corner).map(([x, z, a]) =>
    [x, z * aspect, x === 0 ? a : Math.atan2(x, z * aspect)])
  if (sides > 12 || !['square', 'triangular'].includes(shape)) return Array.from({ length: sides + 1 }, (_, k) => {
    const a = TURN * (k / sides - .5), s = Math.sin(a), c = Math.cos(a), r = radial(s, c, corner)
    return [s * r, c * r, a]
  })
  if (shape === 'triangular') {
    // Keep the two widest meridians even on the eight-sided shelf mesh.
    const half = sides === 8 ? [45, 75, 135, 180] : [30, 55, 75, 105, 145, 180]
    return [...half.toReversed().map(d => -d), 0, ...half].map(d => {
      const a = d * TURN / 360, s = Math.sin(a), c = Math.cos(a), r = radial(s, c, corner)
      return [r * s, r * c, a]
    })
  }
  const each = sides / 4, quarter = TURN / 8, t = (corner - 2) / 5
  const wide = quarter * (each - 1) / each * (1 - t) + (each === 2 ? .12 : .16) * t
  const radius = a => (Math.abs(Math.sin(a)) ** corner + Math.abs(Math.cos(a)) ** corner) ** (-1 / corner)
  const scale = 1 / (radius(quarter - wide) * Math.cos(quarter - wide))
  const points = [[0, -1, -TURN / 2]]
  for (const middle of [-3, -1, 1, 3]) for (let i = 0; i < each; i++) {
    const a = middle * quarter + wide * (2 * i / (each - 1) - 1)
    points.push([scale * radius(a) * Math.sin(a), scale * radius(a) * Math.cos(a), a])
  }
  return [...points, [0, -1, TURN / 2]]
}

// The part of those corners that a label covers. Its edges and any points
// between two corners lie on the flat side, so the paper follows the glass.
function covered(points, sweep) {
  const end = sweep / 2
  const angles = [-end, ...points.map(p => p[2]).filter(a => Math.abs(a) < end - 1e-6), end]
  return angles.flatMap((a, i) => {
    // A print bends evenly round the bottle. Keep it so on a wide side.
    const from = angles[i - 1], steps = i && a - from > TURN / 7.9 ? 4 : 1
    return i ? Array.from({ length: steps }, (_, k) => from + (a - from) * (k + 1) / steps) : [a]
  }).map(angle => onEdge(points, angle))
}

function onEdge(points, angle) {
  const a = Math.abs(angle) < 1e-9 ? 0 : angle
  const i = Math.max(1, points.findIndex(p => p[2] >= a - 1e-9)), [px, pz] = points[i - 1], [qx, qz] = points[i]
  const sin = Math.sin(a), cos = Math.cos(a)
  const r = (px * qz - pz * qx) / (sin * (qz - pz) - cos * (qx - px))
  return [r * sin, r * cos, a, r]
}

// An outer surface only, with the same attributes on every part. A ring is
// radius, height, corner and linear colour. Two rings in one place change the
// colour there. No faces are drawn up to the ring at `gap`.
function shell(rings, around, sweep = TURN, gap = 0) {
  const position = [], normal = [], uv = [], colour = [], index = []
  const low = Math.min(...rings.map(r => r[1])), high = Math.max(...rings.map(r => r[1]))
  const slope = rings.slice(1).map(([r, y], j) => {
    // A long straight wall must not flatten the first shoulder normal.
    const [r0, y0] = rings[j], wide = j + 1 === gap ? 0 : (r + r0) / Math.max(.002, Math.hypot(y - y0, r - r0))
    return [wide * (y - y0), wide * (r0 - r)]
  })
  const same = (i, j) => rings[j] && rings[i][0] === rings[j][0] && rings[i][1] === rings[j][1]
  rings.forEach(([r, y, corner, tint, depth = r], j) => {
    const points = around(corner, r ? depth / r : 1), row = points.length
    const beside = [j - 1, j, ...j && same(j, j - 1) ? [j - 2] : [], ...same(j, j + 1) ? [j + 1] : []]
    const [out, up] = beside.reduce(([a, b], i) => slope[i] ? [a + slope[i][0], b + slope[i][1]] : [a, b], [0, 0])
    // Weigh the two sides that meet at a corner by their widths.
    const side = i => points[i + 1] ? [points[i][1] - points[i + 1][1], points[i + 1][0] - points[i][0]] : null
    const closed = sweep >= TURN - 1e-6
    points.forEach(([x, z, a], k) => {
      const [left, right] = [side(k - 1 < 0 ? closed ? row - 2 : 0 : k - 1), side(k + 1 < row ? k : closed ? 0 : k - 1)]
      const nx = left[0] + right[0], nz = left[1] + right[1], flat = Math.hypot(nx, nz), long = Math.hypot(out, up) || 1
      position.push(r * x, y, r * z)
      normal.push(nx / flat * out / long, up / long, nz / flat * out / long)
      uv.push(a / sweep + .5, high > low ? (y - low) / (high - low) : 0)
      colour.push(...tint)
      if (!j || !k || j === gap || same(j, j - 1)) return
      const d = j * row + k, b = d - row
      if (rings[j - 1][0] > 0) index.push(b - 1, b, d)
      if (r > 0) index.push(b - 1, d, d - 1)
    })
  })
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(position, 3))
  g.setAttribute('normal', new THREE.Float32BufferAttribute(normal, 3))
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2))
  g.setAttribute('color', new THREE.Float32BufferAttribute(colour, rings[0][3].length))
  g.setIndex(index)
  return g
}

// Coloured by vertices, so that four materials cover a shelf of any mixture.
function shelfMaterials() {
  const glass = finish('Shelf glass', 0xffffff, .08), paper = finish('Blank paper', 0xf0e3c9, .65)
  const metal = finish('Shelf metal', 0xffffff, .3, .82), plain = finish('Shelf cork and lacquer', 0xffffff, .42, .08)
  glass.transparent = true
  // Seen almost edge on, glass and label round to the same depth. Let the label win.
  glass.polygonOffset = true
  glass.polygonOffsetFactor = glass.polygonOffsetUnits = 1
  for (const material of [glass, paper, metal, plain]) material.vertexColors = true
  // A cap is open below. Its inside is seen from under a high shelf.
  metal.side = plain.side = THREE.DoubleSide
  return { glass, paper, metal, plain }
}
const linear = (hex, by = 1) => new THREE.Color(hex).multiplyScalar(by).toArray()
const paint = (rings, tint) => rings.map(([r, y, corner = 2, z]) => [r, y, corner, tint, z])
const white = [1, 1, 1]
// A tolerance no eye makes out from a metre away.
const TOLERANCE = .0009

function shelfLabel(root, rings, [low, high, sweep], sides, shape, offset, material, aspect) {
  mesh(root, 'Label', shell(paint(between(rings, low, high, offset), white),
    corner => covered(meridians(sides, shape, corner, aspect), sweep), sweep), material)
}

function shelfBottle(root, shape, profile, kind, own, top, rise, colour, liquid, sides, sweep) {
  const { glass: rings, label } = profile
  const { glass, paper, metal, plain } = shelfMaterials()
  const lip = rings.at(-1)[1]
  const round = () => meridians(sides, false)
  const wrap = kind === 'cork' ? wraps[own] : wraps[kind]
  // Leave out what the closure hides. Keep the foot of the foil in the outline,
  // so that foil and glass turn at the same heights and never cross.
  const foot = wrap ? lip - wrap.foot : lip, end = kind === 'screw' ? lip - .015 : kind === 'crown' ? lip - .003 : lip
  const below = lighter(between(rings, 0, Math.min(foot, end)), colour === 'clear' ? TOLERANCE / 3 : TOLERANCE)
  const neck = wrap && lighter(between(rings, foot, lip), TOLERANCE)
  const body = kind === 'crown' || kind === 'screw' ? below : wrap && kind !== 'cork' ? [...below, section(neck, foot + .002)]
    : [...below, ...(wrap ? neck.slice(1) : []), [0, lip]]
  // The close-up lets light through two walls and the drink. Bake that here.
  const pale = colour === 'clear', wall = linear(glassColours[colour]), drink = linear(liquidColours[liquid])
  const water = pale && liquid === 'clear'
  // A clear wall contributes a faint highlight on each pass. Tinted glass
  // has just the front pass: let the background show through the neck.
  const empty = [...wall.map(c => pale ? .24 * c : c * .34), pale ? .10 : .87]
  const full = [...wall.map((c, i) => c * (pale ? drink[i] : .26 + .56 * drink[i])), water ? .18 : pale ? .68 : .93]
  const skin = [[0, rise], ...body], even = top === null || top >= body.at(-1)[1]
  const edge = section(body, top ?? 0)
  const wallGeometry = shell(even ? paint(skin, top === null ? empty : full) : [
    ...paint([skin[0], ...body.filter(([, y]) => y < top - 1e-9), edge], full),
    ...paint([edge, ...body.filter(([, y]) => y > top + 1e-9)], empty)
  ], (corner, aspect) => meridians(sides, shape, corner, aspect))
  if (pale) {
    // Draw the far wall first. Reuse the vertices and keep a single pass
    // for a whole mixed shelf, even when reloaded from glTF.
    const faces = wallGeometry.index.array
    wallGeometry.setIndex([...faces.toReversed(), ...faces])
  }
  mesh(root, 'Glass', wallGeometry, glass)
  shelfLabel(root, below, [label[0], label[1], sweep], sides, shape, .0007, paper, profile.aspect)

  const part = (name, outline, tone, material, pivot = lip, by = 1) =>
    mesh(root, name, shell(paint(outline, linear(tone, by)), round), material, pivot)
  const cap = outline => lighter(outline, TOLERANCE * .7)
  if (own === 'dasher' && kind === 'dasher') part('Dasher', [[rings.at(-1)[0], lip], [.0058, lip], [0, lip - .002]], colours.brass, metal)
  else if (kind === 'crown') {
    part('Cap', cap(outlines.crown(rings, lip)), colours.brass, metal, lip - .001)
    if (own === 'crown') part('Band', between(below, .193, .196, .0005), colours.brass, metal, 0)
  }
  else if (kind === 'screw') part('Cap', cap(outlines.screw(rings, lip)), colours.brass, metal)
  else if (kind === 'stopper') {
    const stopper = new THREE.Group()
    stopper.name = 'Stopper'
    stopper.position.y = lip
    root.add(stopper)
    mesh(stopper, 'Cork', shell(paint([[.0102, 0], [.0102, .003]], linear(colours.cork)), round), plain)
    mesh(stopper, 'Cap', shell(paint(cap(outlines.stopper(rings)), linear(colours.lacquer)), round), plain)
  }
  if (wrap) {
    // Tin foil is duller than the brass it shares a material with.
    const [tone, by] = wrap === wraps.wired ? [colours.brass, 1] : [colours.foil, 1.5]
    const along = high => between(neck, foot, high, wrap.offset)
    if (kind === 'cork') part('Sleeve', along(lip - cutBelow), tone, metal, 0, by)
    else part('Foil', [...along(lip - wrap.head), ...cap([[0, lip - .005], ...outlines[kind](rings, lip)]).slice(1)], tone, metal, lip, by)
  }
  if (kind === 'cork') part('Cork', cap(outlines.cork(rings, lip).slice(2)), colours.cork, plain)
}

function shelfCan(root, top, sides) {
  const { paper, metal } = shelfMaterials(), wall = canWall(top), tint = linear(colours.aluminium)
  const round = () => meridians(sides, false), label = [.009, top - .014, TURN]
  shelfLabel(root, wall, label, sides, false, 0, paper)
  // The printed sleeve is the wall here, so only the ends are metal.
  const low = [[0, .006], ...lighter(wall.slice(2, 8), TOLERANCE)], high = lighter([...wall.slice(8, 15), [0, top - .003]], TOLERANCE)
  mesh(root, 'Can', shell(paint([...low, ...high], tint), round, TURN, low.length), metal)
  const tab = shell([[1, -.0009, 2, linear(colours.aluminium, .3)], [.86, .0004, 2, tint], [0, .0004, 2, tint]], round)
  const plate = mesh(root, 'Tab', tab.scale(.0072, 1, .0128).translate(0, 0, -.0055), metal)
  plate.position.set(0, top - .003 + .0013, .003)
}

/** Body half-width and adjustment range at the requested height, in metres. */
export function bottleRadius(shape, height = null, closure = 'standard') {
  const nominal = bottleHeight(shape, closure)
  if (height !== null && (!Number.isFinite(height) || height < .09 || height > .45)) throw RangeError('Check height')
  if (shape === 'can') return { natural: .03325, min: .03325, max: .03325 }
  const natural = Math.max(...shapes[shape].glass.map(([r]) => r)) * ((height ?? nominal) / nominal)
  return { natural, min: natural * .75, max: natural * 1.3 }
}

// Keep the finish and bore as drawn. Move the shoulder in proportion to
// its distance from the neck. Glass thickness is applied afterwards.
function sized(shape, ratio, n, deep) {
  const profile = shapes[shape]
  if (ratio === 1 && deep === 1) return profile
  const neck = shape === 'dash' ? .0101 : .019
  const glass = profile.glass.map(([r, y, c]) => {
    const weight = Math.max(0, Math.min(1, (r - neck) / .01))
    const scaled = by => r * (1 + weight * (by - 1))
    return [scaled(ratio), y, c, scaled(deep)]
  })
  const [low, high, arc] = profile.label
  if (arc === TURN) return { ...profile, glass }
  const corner = glass[0][2] ?? 2
  const aspect = deep / ratio
  const sweep = cutPanel(corner, labelSteps(arc, n), n, ratio, aspect)
  return { ...profile, glass, aspect, label: [low, high, sweep], panel: covered(meridians(n, null, corner, aspect), sweep) }
}

// The height includes the closure. For cans vary the straight wall only,
// keeping the same lid, tab, rim, shoulder and foot for a tall can.
export function bottle(options = {}) {
  const { shape = 'beer', height = null, radius = null, depth = null, optics = 'transmission', glass = 'amber', liquid = 'gold', level = 1, closure = 'standard', detail = 'high', sides = 12 } = options
  for (const key of Object.keys(options)) {
    if (!['shape', 'height', 'radius', 'depth', 'optics', 'glass', 'liquid', 'level', 'closure', 'detail', 'sides'].includes(key)) throw RangeError('Unknown option ' + key)
  }
  if (typeof shape !== 'string' || typeof glass !== 'string' || typeof liquid !== 'string' ||
      !Object.hasOwn(glassColours, glass) || !Object.hasOwn(liquidColours, liquid)) throw RangeError('Check shape, glass and liquid')
  if (!Number.isFinite(level) || level < 0 || level > 1) throw RangeError('Check level')
  if (!['high', 'low', 'shelf'].includes(detail)) throw RangeError('Check detail')
  if (sides !== 8 && sides !== 12) throw RangeError('Check sides')
  const natural = bottleHeight(shape, closure), shelf = detail === 'shelf', n = detail === 'low' ? 24 : 72
  const width = bottleRadius(shape, height, closure)
  if (radius !== null && (!Number.isFinite(radius) || radius < width.min || radius > width.max)) throw RangeError('Check radius for ' + shape + ' at this height')
  if (depth !== null && (shape !== 'square' || !Number.isFinite(depth) || depth < 2 * width.min || depth > 2 * width.max)) throw RangeError('Check depth for ' + shape + ' at this height')
  if (!['transmission', 'alpha'].includes(optics)) throw RangeError('Check optics')
  const root = new THREE.Group()
  root.name = shape === 'can' ? 'Drink can' : 'Bottle'
  // Shelf paper is as wide as on the default model, so the print does not jump.
  const wide = arc => TURN * labelSteps(arc, shelf ? 72 : n) / (shelf ? 72 : n)
  const size = (height ?? natural) / natural
  // The heights in metres that a host stands, fills, prints and pours by.
  const pointsOf = (scale, top, lip, fill, [low, high, arc]) => ({
    top, lip: scale * lip, fill: level ? scale * fill : null, label: { low: scale * low, high: scale * high, sweep: wide(arc) }
  })
  if (shape === 'can') {
    const top = height ?? natural, high = top - .014
    if (shelf) shelfCan(root, top, sides)
    else can(root, top, level, liquid, n)
    return { root, points: pointsOf(1, top, top, surface(between(canWall(top), .009, high, -.00055), high, .003, level).top, [.009, high, TURN]) }
  }
  const ratio = (radius ?? width.natural) / width.natural
  const profile = sized(shape, ratio, n, depth === null ? ratio : depth / (2 * width.natural))
  const { glass: rings, full, label: paper } = profile
  const lip = rings.at(-1)[1], own = closureFor(shape), kind = chosen(shape, closure)
  // The bottle itself is the same whatever closes it.
  const rise = own === 'wired' ? .016 : own === 'foil' ? .012 : .006
  const [foot, , corner, heel = foot] = rings[0]
  const floor = .006
  const inside = between(rings, floor, lip - (own === 'dasher' ? .016 : .026), -.0027)
  const drink = between(inside, floor + .0002, full, -.0002)
  const { top } = surface(drink, full, rise, level)
  const points = pointsOf(size, height ?? natural, lip, top, paper)
  if (profile.panel) points.label.sweep = paper[2]
  const wall = meridians(shelf ? sides : n, shape, corner, profile.aspect)
  // The hand closes around the body, halfway up the paper. Keep the
  // angular profile for square and triangular sections.
  const held = {
    at: (points.label.low + points.label.high) / 2, to: points.lip,
    radius: y => section(rings, y / size)[0] * size,
    radiusAt(y, angle) {
      const [r, , c, z] = section(rings, y / size)
      const onPaper = y >= points.label.low && y <= points.label.high && Math.abs(angle) <= points.label.sweep / 2
      const factor = c === (corner ?? 2) ? onEdge(wall, angle)[3] : z !== r
        ? onEdge(meridians(shelf ? sides : n, shape, c, z / r), angle)[3] : radial(Math.sin(angle), Math.cos(angle), c)
      return (r + (onPaper ? (shelf || n === 24 ? .0007 : .00055) : 0)) * factor * size
    }
  }
  // Aim the thumb at the near corner of a rectangular bottle. A round
  // grip can leave it reaching past the shorter side.
  if (shape === 'square' && profile.aspect && profile.aspect !== 1) held.thumbAngle = Math.atan(profile.aspect)
  root.scale.setScalar(size)
  if (shelf) {
    shelfBottle(root, shape, profile, kind, own, level ? top : null, rise, glass, liquid, sides, points.label.sweep)
    return { root, points, held }
  }
  const throat = own === 'dasher'
    ? [[.006, lip], [.0055, lip - .004]]
    : [[.0104, lip], [.0102, lip - .001], [.0102, lip - .025]]
  const outer = n === 72 ? shoulders(rings, paper[1], lip - (own === 'dasher' ? .013 : .024)) : rings
  const { rows, gap } = wrapped(outer, 0, lip, paper)
  // Reuse the low-detail budget of the wrap for the two cut edges.
  const coarse = n === 24 && gap
  if (coarse && throat.length === 3) throat.splice(1, 1)
  const base = [[0, rise], ...coarse ? [] : [[Math.min(.016, foot * .9), rise * .57]], [foot * .88, 0, corner, heel * .88]]
  const cavity = coarse ? lighter(inside, .00125) : inside
  const back = wrapped(cavity, floor, cavity.at(-1)[1], paper)
  const outline = [...base, ...rows, ...throat, ...back.rows.toReversed(),
    [inside[0][0] * .85, floor, corner === 1 ? 1 : 2, inside[0][3] * .85], [0, floor + rise]]
  const material = optics === 'alpha' ? new THREE.MeshStandardMaterial({
    name: 'Glass ' + glass, color: glassColours[glass], roughness: .08, metalness: .12,
    transparent: true, opacity: glass === 'clear' ? .12 : .52, depthWrite: false
  }) : new THREE.MeshPhysicalMaterial({
    name: 'Glass ' + glass, color: glassColours[glass], roughness: .08, transmission: 1, ior: 1.5, thickness: .003
  })
  const cut = gap && gap + base.length, rear = back.gap && outline.length - 2 - back.gap
  mesh(root, 'Glass', loft(outline, n, TURN, false, cut, rear), material)
  label(root, rings, paper, n, false, profile.panel)
  fill(root, drink, full, rise, level, liquid, coarse ? 20 : n, paper)
  close(root, rings, kind, own, n)
  return { root, points, held }
}
