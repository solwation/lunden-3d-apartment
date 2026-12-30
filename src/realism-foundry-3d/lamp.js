import { textile } from './finishes.ts'
import * as THREE from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { material } from './materials.js'

function turned(profile, sides) {
  const g = new THREE.LatheGeometry(profile.map(([r, h]) => new THREE.Vector2(r, h)), sides)
  // At the axis the bar keeps the UV seam but drops the collapsed triangle.
  if (profile.some(([r]) => r === 0)) {
    const index = g.index.array, kept = []
    for (let i = 0; i < index.length; i += 3) {
      if (profile[index[i] % profile.length][0]) kept.push(index[i], index[i + 1], index[i + 2])
    }
    g.setIndex(kept)
  }
  return g
}

function add(parent, name, geometry, finish) {
  const mesh = new THREE.Mesh(geometry, finish)
  mesh.name = name
  parent.add(mesh)
  return mesh
}

// A vertical falloff under the fittings, or a pair of samples across each
// fold. Embed the field in glTF so a host needs no custom shader.
function emission(levels, width = 1) {
  const pixels = []
  for (const level of levels) {
    const c = Math.round(255 * new THREE.Color().setScalar(level).convertLinearToSRGB().r)
    pixels.push(c, c, c, 255)
  }
  return Object.assign(new THREE.DataTexture(new Uint8Array(pixels), width, levels.length / width), {
    colorSpace: THREE.SRGBColorSpace, magFilter: THREE.LinearFilter, minFilter: THREE.LinearFilter, needsUpdate: true,
  })
}

// Lunden's opal diffuser. A dimmed lamp still reflects its surroundings.
function diffuser(colour, glow, strength, tint, emissiveMap) {
  return new THREE.MeshStandardMaterial({
    name: 'Diffuser', color: tint, roughness: .35, emissive: colour, emissiveIntensity: strength * glow, emissiveMap,
  })
}

function pendant(root, metal, sides, colour, glow, drop) {
  // The bar measures heights from the centre of the globe. Hang the assembly
  // below the ceiling plate so a host can swing it about the rod's top.
  const ceiling = .285 + drop
  const canopy = turned([
    [.006, -.035], [.034, -.022], [.05, -.004],
  ], sides).translate(0, ceiling, 0)
  const plate = new THREE.CylinderGeometry(.055, .055, .004, sides).translate(0, ceiling - .002, 0)
  add(root, 'Canopy', mergeGeometries([canopy, plate]), metal)
  const hanging = new THREE.Group()
  hanging.name = 'Pendant'
  hanging.position.y = ceiling - .035
  root.add(hanging)
  const centre = .12 - hanging.position.y
  const rod = turned([[.006, -drop], [.006, 0]], sides / 2)
  const crown = turned([
    [.066, .068], [.07, .076], [.048, .098], [.02, .106], [.012, .13], [0, .132],
  ], sides).translate(0, centre, 0)
  const finial = turned([[0, -.12], [.008, -.114], [.006, -.104], [.016, -.099], [.014, -.094]], sides / 2)
    .translate(0, centre, 0)
  add(hanging, 'Suspension', mergeGeometries([rod, crown, finial]), metal)
  const steps = sides / 2
  const arc = Array.from({ length: steps + 1 }, (_, i) => {
    const angle = -Math.PI / 2 + i * (Math.PI / 2 + Math.asin(.07 / .098)) / steps
    return [.098 * Math.cos(angle), .098 * Math.sin(angle)]
  })
  const opal = diffuser(colour, glow, .91, 0x675341, emission([.14, .23, .4, .68, .9, 1, .77, .23]))
  add(hanging, 'Opal', turned(arc, sides), opal).position.y = centre
}

function bars(count, radius, width, height, y) {
  return Array.from({ length: count }, (_, i) => new THREE.BoxGeometry(width, height, width)
    .translate(0, y, radius).rotateY(2 * Math.PI * i / count))
}

function sconce(root, metal, sides, colour, glow) {
  // Lunden's plate and arm meet the bar's tapered lower stem.
  const bracket = [
    new RoundedBoxGeometry(.06, .11, .025, 1, .006).translate(0, .157, -.0825),
    new THREE.CylinderGeometry(.008, .008, .07, sides / 2).rotateX(Math.PI / 2).translate(0, .14, -.035),
    new THREE.SphereGeometry(.011, sides / 2, 8).translate(0, .14, -.022),
  ]
  add(root, 'Bracket', mergeGeometries(bracket.map(g => g.index ? g.toNonIndexed() : g)), metal)
  const stem = turned([[0, -.36], [.014, -.36], [.025, -.2], [.067, -.156], [.067, -.13], [0, -.13]], sides)
  const cap = turned([[0, .13], [.064, .13], [.067, .15], [.023, .16], [.007, .2], [0, .2]], sides)
  add(root, 'Sconce', mergeGeometries([stem, cap, ...bars(10, .057, .005, .28, 0)]), metal).position.y = .36
  const shade = turned([[.054, -.13], [.058, .13]], sides)
  const glass = diffuser(colour, glow, 1.3, 0x836039, emission([.32, .68, .9, 1, 1, .9, .68, .32]))
  add(root, 'Glass', shade, glass).position.y = .36
}

// Keep the bar's four brightness samples per fold in a 2 × 4 emissive map.
// Each face spans the two columns, reversed on the way out of the fold.
function pleats(sides) {
  const shade = turned([[.139, .294], [.119, .36], [.093, .445], [0, .445]], sides)
  const { position, uv } = shade.attributes
  for (let i = 0; i < position.count; i++) {
    const fold = Math.floor(i / 4) % 2
    if (fold) {
      position.setX(i, position.getX(i) * .966)
      position.setZ(i, position.getZ(i) * .966)
    }
    uv.setXY(i, .25 + fold * .5, (i % 4 + .5) / 4)
  }
  return shade
}

function table(root, metal, sides, colour, glow) {
  const hardware = [turned([
    [0, 0], [.086, 0], [.086, .011], [.078, .015], [.076, .023], [.036, .029],
    [.03, .04], [.019, .042], [.013, .063], [.012, .244], [.022, .25],
    [.02, .26], [.03, .287], [.013, .312], [.013, .448], [.022, .458], [0, .477],
  ], sides)]
  for (const h of [.075, .082, .22, .227]) {
    hardware.push(turned([[.012, h], [.016, h], [.016, h + .005], [.012, h + .005]], sides / 2))
  }
  for (const [r, h] of [[.14, .294], [.094, .445]]) {
    hardware.push(turned([[r - .004, h - .003], [r, h - .003], [r, h + .004], [r - .004, h + .004], [r - .004, h - .003]], sides))
  }
  add(root, 'Stand', mergeGeometries(hardware), metal)
  add(root, 'Sleeve', turned([[.014, .085], [.014, .219]], sides / 2), material('mahogany', { color: 0x261918 }))
  const folds = [1.16, 1.98, .83, .4].flatMap(level => [level / 1.98, .52 * level / 1.98])
  const silk = diffuser(colour, glow, 1.98, 0x5c2f15, emission(folds, 2))
  silk.name = 'Silk'
  silk.side = THREE.DoubleSide
  silk.roughness = .86
  add(root, 'Shade', pleats(sides * 2), silk)
}

function votive(root, metal, sides, colour, glow) {
  const base = turned([[0, 0], [.045, 0], [.047, .007], [.043, .012], [.041, .018], [0, .018]], sides)
  const lip = turned([[.038, .078], [.041, .078], [.041, .083], [.038, .084], [.038, .078]], sides)
  add(root, 'Holder', mergeGeometries([base, lip, ...bars(20, .0395, .003, .064, .048)]), metal)
  const cup = turned([[.038, .018], [.0395, .079], [.037, .081], [0, .079]], sides)
  const glass = diffuser(colour, glow, .61, 0xad410b, emission([.19, .45, .79, 1, .94, .72, .46, .28]))
  add(root, 'Votive', cup, glass)
  add(root, 'Wick', new THREE.CylinderGeometry(.0009, .001, .007, 8), material('ink')).position.y = .082
  if (!glow) return
  const flame = candleFlame(sides, colour, glow)
  flame.position.y = .083
  root.add(flame)
  return flame
}

export function candleFlame(sides, colour, glow) {
  const shape = new THREE.SphereGeometry(.007, sides / 2, sides / 4).scale(1, 2.3, 1).translate(0, .013, 0)
  // Draw the top of the bar's ellipsoid to a point as the wick burns.
  const { position, uv } = shape.attributes
  for (let i = 0; i < position.count; i++) {
    const taper = 1 - uv.getY(i) ** 2
    position.setX(i, position.getX(i) * taper)
    position.setZ(i, position.getZ(i) * taper)
  }
  const fire = diffuser(colour, glow, 6, 0xa93b09, emission([.04, .33, .85, 1, .86, .51, .28, .12]))
  const flame = new THREE.Mesh(shape, fire)
  flame.name = 'Flame'
  return flame
}

const fixtures = {
  pendant: { build: pendant, y: .12, range: 5 },
  sconce: { build: sconce, y: .36, range: 3.5 },
  table: { build: table, y: .36, range: 5 },
  votive: { build: votive, y: .1, range: 1.31 },
}
const colours = { warm: 0xffb467, amber: 0xff801e, ivory: 0xffebce }

/** Standing on Y=0, in metres. Only the host places a light, using these local coordinates. */
export function lamp({
  style = 'pendant', size = 1, drop = .32, finish = 'brass', colour = 'warm', glow = 1, detail = 'high'
} = {}) {
  if (!Object.hasOwn(fixtures, style) || !Object.hasOwn(colours, colour) ||
    !['brass', 'steel'].includes(finish) || !['high', 'low'].includes(detail)) throw RangeError('Check lamp style and finish')
  if (![size, drop, glow].every(Number.isFinite) || size < .5 || size > 2 || drop < .04 || drop > 1.5 || glow < 0 || glow > 1)
    throw RangeError('Check lamp size, drop and glow')
  const root = new THREE.Group()
  root.name = 'Lamp'
  const { build, y, range } = fixtures[style]
  const flame = build(root, material(finish), detail === 'low' ? 24 : 48, colours[colour], glow, drop / size)
  if (style === 'table' && detail === 'high') textile(root.getObjectByName('Shade'), 'silk', size)
  // Bake scale into child transforms so root.localToWorld() takes metres.
  for (const part of root.children) {
    part.position.multiplyScalar(size)
    part.scale.multiplyScalar(size)
  }
  const light = { position: [0, y * size, 0], range: range * size, colour: colours[colour], glow }
  root.userData.light = light
  return { root, light, flame }
}
