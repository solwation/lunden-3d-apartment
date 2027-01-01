import { textile } from './finishes.ts'
import * as THREE from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { material } from './materials.js'
import { turnedMetal } from './metalwork.js'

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

// Metal as it comes off the lathe, each corner [r, y, fillet]. At low detail the corners stay and the light is spread over them.
const spun = (corners, sides, low) => low ? turned(corners, sides) : turnedMetal(corners, sides)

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
    const [red, green, blue, alpha = 1] = level.length ? level : [level, level, level]
    pixels.push(...new THREE.Color(red, green, blue).convertLinearToSRGB().toArray().map(c => Math.round(255 * c)), Math.round(255 * alpha))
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

// Light inside glass or a flame is strongest where the eye looks straight through it, and fades to `edge` along the
// outline. `core` is the bulb behind the glass. `soft` lets the outline itself fade. A GLB keeps the map alone.
function lit(mesh, edge, core = 0, soft = false) {
  const { material } = mesh
  material.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader.replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
      float facing = saturate(abs(dot(normal, isOrthographic ? vec3(0., 0., 1.) : normalize(vViewPosition))));
      totalEmissiveRadiance *= mix(${edge.toFixed(3)}, 1., facing) + ${core.toFixed(3)} * pow(facing, 14.);
      ${soft ? 'diffuseColor.a *= smoothstep(.05, .75, facing);' : ''}`)
  }
  material.customProgramCacheKey = () => ['lamp', edge, core, soft].join()
  return mesh
}

function pendant(root, metal, sides, colour, glow, drop, low) {
  // The bar measures heights from the centre of the globe. Hang the assembly
  // below the ceiling plate so a host can swing it about the rod's top.
  const ceiling = .285 + drop
  const canopy = spun([
    [.006, -.035], [.034, -.022, .04], [.05, -.004],
  ], sides, low).translate(0, ceiling, 0)
  const plate = new THREE.CylinderGeometry(.055, .055, .004, sides).translate(0, ceiling - .002, 0)
  add(root, 'Canopy', mergeGeometries([canopy, plate]), metal)
  const hanging = new THREE.Group()
  hanging.name = 'Pendant'
  hanging.position.y = ceiling - .035
  root.add(hanging)
  const centre = .12 - hanging.position.y
  const rod = turned([[.006, -drop], [.006, 0]], sides / 2)
  const crown = spun([
    [.066, .068], [.07, .076, .004], [.048, .098, .03], [.02, .106, .012], [.012, .13, .002], [0, .132],
  ], sides, low).translate(0, centre, 0)
  const finial = spun([[0, -.12], [.008, -.114, .004], [.006, -.104, .003], [.016, -.099, .002], [.014, -.094]], sides / 2, low)
    .translate(0, centre, 0)
  add(hanging, 'Suspension', mergeGeometries([rod, crown, finial]), metal)
  const steps = sides / 2
  const arc = Array.from({ length: steps + 1 }, (_, i) => {
    const angle = -Math.PI / 2 + i * (Math.PI / 2 + Math.asin(.07 / .098)) / steps
    return [.098 * Math.cos(angle), .098 * Math.sin(angle)]
  })
  const opal = diffuser(colour, glow, .91, 0x675341, emission([.14, .23, .4, .68, .9, 1, .77, .23]))
  const globe = add(hanging, 'Opal', turned(arc, sides), opal)
  globe.position.y = centre
  if (!low) lit(globe, .3, .7)
}

// Bars that lean with the glass, from radius `foot` to `top`, and sit a little into it.
function bars(count, foot, top, width, height, y) {
  return Array.from({ length: count }, (_, i) => {
    const bar = new THREE.BoxGeometry(width, height, width), { position } = bar.attributes
    for (let k = 0; k < position.count; k++) position.setZ(k, position.getZ(k) + foot + (top - foot) * (position.getY(k) / height + .5))
    return bar.translate(0, y, 0).rotateY(2 * Math.PI * i / count)
  })
}

function sconce(root, metal, sides, colour, glow, drop, low) {
  // Lunden's plate and arm meet the bar's tapered lower stem.
  const bracket = [
    new RoundedBoxGeometry(.06, .11, .025, 1, .006).translate(0, .157, -.0825),
    new THREE.CylinderGeometry(.008, .008, .07, sides / 2).rotateX(Math.PI / 2).translate(0, .14, -.035),
    new THREE.SphereGeometry(.011, sides / 2, 8).translate(0, .14, -.022),
  ]
  add(root, 'Bracket', mergeGeometries(bracket.map(g => g.index ? g.toNonIndexed() : g)), metal)
  const stem = spun([[0, -.36], [.014, -.36, .002], [.025, -.2, .05], [.067, -.156, .006], [.067, -.13, .002], [0, -.13]], sides, low)
  const cap = spun([[0, .13], [.064, .13, .001], [.067, .15, .004], [.023, .16, .02], [.007, .2, .003], [0, .2]], sides, low)
  add(root, 'Sconce', mergeGeometries([stem, cap, ...bars(10, .0554, .0596, .005, .27, 0)]), metal).position.y = .36
  const shade = turned([[.054, -.13], [.058, .13]], sides)
  const glass = diffuser(colour, glow, 1.3, 0x836039, emission([.32, .68, .9, 1, 1, .9, .68, .32]))
  const pane = add(root, 'Glass', shade, glass)
  pane.position.y = .36
  if (!low) lit(pane, .35, .5)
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

function table(root, metal, sides, colour, glow, drop, low) {
  const hardware = [spun([
    [0, 0], [.086, 0, .001], [.086, .011, .002], [.078, .015, .002], [.076, .023, .004], [.036, .029, .006],
    [.03, .04, .004], [.019, .042, .002], [.013, .063, .02], [.012, .244, .003], [.022, .25, .002],
    [.02, .26, .003], [.03, .287, .008], [.013, .312, .01], [.013, .448, .004], [.022, .458, .003], [0, .477],
  ], sides, low)]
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

function votive(root, metal, sides, colour, glow, drop, low) {
  const base = spun([[0, 0], [.045, 0, .002], [.047, .007, .003], [.043, .012, .003], [.041, .018, .001], [0, .018]], sides, low)
  const lip = turned([[.038, .078], [.041, .078], [.041, .083], [.038, .084], [.038, .078]], sides)
  add(root, 'Holder', mergeGeometries([base, lip, ...bars(20, .0389, .0402, .003, .064, .048)]), metal)
  const cup = turned([[.038, .018], [.0395, .079], [.037, .081], [0, .079]], sides)
  const glass = diffuser(colour, glow, .61, 0xad410b, emission([.19, .45, .79, 1, .94, .8, .84, 1]))
  add(root, 'Votive', cup, glass)
  add(root, 'Wick', new THREE.CylinderGeometry(.0007, .001, .0105, 8), material('ink', { color: 0x120d0a })).position.y = .0838
  if (!glow) return
  const flame = candleFlame(sides, colour, glow, !low)
  flame.position.y = .083
  root.add(flame)
  return flame
}

// From the blue foot over the wick, through the bright body, to an orange tip: the colour and how solid it is.
const FLAME = [[.01, .06, .9, .4], [.12, .14, .6, .5], [.8, .6, .35, .8], [1, 1, 1, .95], [1, .92, .8, .9], [.9, .66, .4, .75], [.6, .3, .12, .45], [.3, .1, .02, .1]]

/** One flame on its wick, for lamps and candles. `layered` has a hotter core in a veil that fades at the outline. */
export function candleFlame(sides, colour, glow, layered = false) {
  const shape = new THREE.SphereGeometry(.007, sides / 2, sides / (layered ? 2 : 4)).scale(1, 2.3, 1).translate(0, .013, 0)
  // Draw the top of the bar's ellipsoid to a point as the wick burns.
  const { position, uv } = shape.attributes
  for (let i = 0; i < position.count; i++) {
    const taper = 1 - uv.getY(i) ** 2
    position.setX(i, position.getX(i) * taper)
    position.setZ(i, position.getZ(i) * taper)
  }
  if (layered) {
    shape.computeVertexNormals()
    // A sphere keeps an unused vertex at each pole, which gets no normal.
    const { normal } = shape.attributes
    for (let i = 0; i < normal.count; i++) if (!normal.getX(i) && !normal.getY(i) && !normal.getZ(i)) normal.setY(i, Math.sign(position.getY(i) - .01))
  }
  const map = emission(layered ? FLAME : FLAME.map(level => level.slice(0, 3)))
  const flame = new THREE.Mesh(shape, diffuser(colour, glow, layered ? 3.5 : 6, 0xa93b09, map))
  flame.name = 'Flame'
  if (!layered) return flame
  const veil = { transparent: true, depthWrite: false, map }
  Object.assign(flame.material, veil)
  const core = new THREE.Mesh(shape, new THREE.MeshStandardMaterial({
    name: 'Hot core', color: 0x1a0f04, emissive: 0xffec9e, emissiveIntensity: 7 * glow, emissiveMap: map, ...veil,
  }))
  core.name = 'Core'
  core.scale.set(.6, .74, .6)
  core.position.y = .003
  // Over its own veil, whichever way the host sorts them.
  core.renderOrder = 1
  flame.add(lit(core, .5, 0, true))
  return lit(flame, .6, 0, true)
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
  const flame = build(root, material(finish), detail === 'low' ? 24 : 48, colours[colour], glow, drop / size, detail === 'low')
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
