import { random } from './noise.js'

// The numbers of grass: what grows on one square metre, how a blade bends and is cut, and the picture of it from above.
// No three.js here. Metres.

const { PI, cos, exp, floor, hypot, max, min, sin, sqrt } = Math, TAU = 2*PI
export const clamp = (x, a = 0, b = 1) => min(b, max(a, x)), smooth = (a, b, x) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }
const mix = (a, b, t) => a.map((v, i) => v + (b[i] - v)*t)
/** A hex colour in linear light. */
export const linear = hex => [hex >> 16, hex >> 8 & 255, hex & 255].map(v => (v /= 255) <= .04045 ? v/12.92 : ((v + .055)/1.055)**2.4)

/**
 * Height as it stands. `tall` is how long the blades would be beside it: a mown lawn has longer blades that are all cut.
 * `tufts` is the share that stands in tussocks, `stems` the share with a seed head and `waves` how uneven it is from
 * place to place.
 */
export const kinds = {
  lawn: { height: .04, tall: [1.15, 2.3], mown: true, blades: 5600, width: .003, lean: .85, tufts: .1, stems: 0, waves: .1, dry: .03, rows: 1, shade: .85, far: 16 },
  rough: { height: .1, tall: [.35, 1.15], blades: 4000, width: .0036, lean: .85, tufts: .4, stems: .003, waves: .3, dry: .07, rows: 3, shade: .7, far: 24 },
  long: { height: .45, tall: [.35, 1.05], blades: 2300, width: .0052, lean: .8, tufts: .5, stems: .016, waves: .2, dry: .08, rows: 3, shade: .5, far: 40 },
  pasture: { height: .09, tall: [.22, 1.2], blades: 4300, width: .0034, lean: .9, tufts: .35, stems: .0015, waves: .55, dry: .1, rows: 3, shade: .74, far: 24 },
  meadow: { height: .5, tall: [.25, .8], blades: 1900, width: .004, lean: .7, tufts: .3, stems: .05, waves: .24, dry: .1, rows: 3, shade: .54, far: 40 }
}
/** Two greens that blades lie between, the colour of a dead blade, and how the season changes height, dead share and lean. */
export const seasons = {
  spring: { greens: [0x4f8a24, 0x8fbb3c], dead: 0xb7a56a, seed: 0x8fa552, dry: .8, height: .8, lean: 1, stems: .25 },
  summer: { greens: [0x45752a, 0x87a845], dead: 0xbfae70, seed: 0xa8975a, dry: 1, height: 1, lean: 1, stems: 1 },
  dry: { greens: [0x7d8446, 0xb5ac62], dead: 0xd0bb7c, seed: 0xc2a768, dry: 5, height: .85, lean: 1.15, stems: 1 },
  autumn: { greens: [0x56702f, 0x98994a], dead: 0xad9458, seed: 0x9c8050, dry: 2.8, height: .85, lean: 1.3, stems: .6 },
  winter: { greens: [0x6b7143, 0x9a9159], dead: 0xa8976a, seed: 0x8f7a54, dry: 6, height: .5, lean: 1.9, stems: .25 }
}
/** How many of the blades a level shows, and how much wider they are for it. `rows` is the most steps along a blade. */
export const levels = { full: { keep: 1, widen: 1, rows: 3, picture: 512 }, light: { keep: .24, widen: 2.2, rows: 2, picture: 256 }, far: { keep: .055, widen: 4.6, rows: 1, picture: 256 } }

/** Broad waves of taller and greener grass, −1 to 1. The shader has the same. */
export const waves = (x, z) => .6*sin(.83*x + 1.7*sin(.61*z + .4))*sin(1.07*z - .37*x + 2.1) + .4*sin(2.9*x + 1.3*sin(2.3*z))*sin(3.1*z - .9*x)
export const wavesGLSL = 'float grassWaves(vec2 p) { return .6*sin(.83*p.x + 1.7*sin(.61*p.y + .4))*sin(1.07*p.y - .37*p.x + 2.1) + .4*sin(2.9*p.x + 1.3*sin(2.3*p.y))*sin(3.1*p.y - .9*p.x); }'

/** What a type of grass has where nothing else is said. */
export const ownGrass = (type = 'lawn', season = 'summer') => ({ flowers: type === 'meadow' ? 'mixed' : 'none', height: kinds[type]?.height, tufts: kinds[type]?.tufts, dry: kinds[type]?.dry, month: { spring: 5, summer: 7, dry: 7, autumn: 9, winter: 1 }[season] })

/** The settings of a piece of grass, checked and with the season in. */
export function grassSettings({ type = 'lawn', season = 'summer', height = ownGrass(type).height, density = 1, width = 1, lean = 1, tufts = ownGrass(type).tufts, dry = ownGrass(type).dry, seed = 1 } = {}) {
  for (const [name, v, list] of [['type', type, kinds], ['season', season, seasons]]) if (!Object.hasOwn(list, v)) throw RangeError(`Invalid ${name}: ${v}`)
  for (const [name, v, a, b] of [['height', height, .01, 1.5], ['density', density, .2, 1.5], ['width', width, .5, 2], ['lean', lean, 0, 2], ['tufts', tufts, 0, 1], ['dry', dry, 0, 1]]) if (!Number.isFinite(v) || v < a || v > b) throw RangeError(`Invalid ${name}: ${v}`)
  if (!Number.isInteger(seed) || seed < 0 || seed > 9999) throw RangeError('Invalid seed: ' + seed)
  const k = kinds[type], s = seasons[season], stands = k.mown ? height : height*s.height
  // `top` is where the length map's full value cuts. Above all blades for grass that nobody has mown.
  return { type, season, height: stands, density, width: k.width*width, lean: k.lean*lean*s.lean, tufts, dry: clamp(dry*s.dry), seed, mown: !!k.mown, waves: k.waves, shade: k.shade, top: k.mown ? stands : stands*max(k.tall[1], k.stems ? 1.15 : 0)*(1 + k.waves)*1.25 }
}

/**
 * Everything that grows on one square metre, repeated without a seam. Blades stand in an order where the first of them
 * are a fair sample of all, so a level further away draws fewer from the front.
 */
export function grassTile(settings) {
  const { type, season, height, density, width, lean, tufts, dry, seed } = settings, k = kinds[type], s = seasons[season], r = random(seed*7919 + 31)
  const count = Math.round(k.blades*density), clumps = Array.from({ length: Math.round(9 + 26*tufts) }, () => ({ x: r(), z: r(), r: (.02 + .05*r())*(height > .2 ? 1.5 : 1), tall: .85 + .4*r() }))
  const greens = s.greens.map(linear), dead = linear(s.dead), seedColour = linear(s.seed)
  const blades = { count, x: new Float32Array(count), z: new Float32Array(count), heading: new Float32Array(count), height: new Float32Array(count), lean: new Float32Array(count), width: new Float32Array(count), stem: new Uint8Array(count), colour: new Float32Array(3*count) }
  for (let i = 0; i < count; i++) {
    const stem = r() < k.stems*s.stems, tuft = r() < tufts && clumps[floor(r()*clumps.length)], u = r(), v = r(), way = TAU*r()
    let x = u, z = v, heading = TAU*r(), tall = k.tall[0] + (k.tall[1] - k.tall[0])*r()**.8, bow = lean*(.25 + 1.1*r())
    if (tuft) {
      // A tussock leans outwards from its middle, and the blades there are the longest.
      const d = tuft.r*sqrt(-2*Math.log(1 - .94*u))*.75
      x = tuft.x + d*cos(way); z = tuft.z + d*sin(way); heading = way + (r() - .5)*1.5
      tall *= tuft.tall*(1.12 - .3*clamp(d/tuft.r/2)); bow *= .55 + .8*clamp(d/tuft.r/1.6)
    }
    const gone = r() < dry, c = gone ? mix(dead, greens[1], .25*r()) : mix(greens[0], greens[1], r()), tone = .82 + .36*r()
    blades.x[i] = x - floor(x); blades.z[i] = z - floor(z); blades.heading[i] = heading
    blades.height[i] = height*(stem ? .82 + .33*r() : tall*(gone ? .8 : 1))
    blades.lean[i] = stem ? .06 + .3*r()*r() : min(1.5, bow*(gone ? 1.35 : 1))
    blades.width[i] = stem ? .0016 + .0008*r() : width*(.7 + .6*r())
    blades.stem[i] = stem ? 1 : 0
    blades.colour.set((stem ? mix(seedColour, greens[1], .35*r()) : c).map(v => v*tone), 3*i)
  }
  return blades
}

/** How wide a blade is along its length, and a stem with its seed head. 1 at the foot. */
export const profile = (t, stem) => stem ? .42 + 1.5*exp(-(((t - .87)/.09)**2)) - .42*smooth(.93, 1, t) : 1 - t*t*t
export const profileGLSL = 'float grassProfile(float t, bool stem) { return stem ? .42 + 1.5*exp(-pow((t - .87)/.09, 2.)) - .42*smoothstep(.93, 1., t) : 1. - t*t*t; }'.replace('pow((t - .87)/.09, 2.)', '(t - .87)/.09*(t - .87)/.09')

/** Where a blade is at `t`, as [out along its heading, up]. */
export const along = (t, height, lean) => [height*lean*t*t, height*t*(1 - .38*lean*t)]
/** Darkness down among the blades: what share of the light reaches `y` in grass that stands `deep`. */
export const lightAt = (y, deep, shade) => shade*.5 + (1 - shade*.5)*smooth(0, 1, y/max(.005, deep*.85))

/** One of four ways that a tile can lie, so that the same square metre is not seen twice side by side. */
export const tileTurn = (i, j, seed) => { let h = Math.imul(i, 374761393) + Math.imul(j, 668265263) + Math.imul(seed, 2147483629) | 0; h = Math.imul(h ^ h >>> 13, 1274126177); h ^= h >>> 16; return [h & 3, (h >>> 8 & 65535)/65536] }
/** A point or a way in a tile after it has been laid. */
export const turned = (turn, x, z) => turn === 0 ? [x, z] : turn === 1 ? [-z, x] : turn === 2 ? [-x, -z] : [z, -x]

/**
 * The square metre from above, in sRGB bytes that repeat in both directions. It is painted from the same blades, so far
 * ground has the colour of near grass. Returns its `mean` and the colour from the `side`, both in linear light.
 */
export function grassPicture(settings, tile, size) {
  const { height, top, mown, shade, season } = settings, n = size*size, deep = new Float32Array(n).fill(-1), rgb = new Float32Array(3*n), r = random(settings.seed + 5), s = seasons[season]
  const soil = mix(linear(0x5a4a34), linear(s.greens[0]), mown ? .62 : .45).map(v => v*.55)
  for (let i = 0; i < n; i++) { const v = .8 + .4*r(); for (let c = 0; c < 3; c++) rgb[3*i + c] = soil[c]*v }
  // Short growth and fallen blades below those that are modelled. Only the picture has them.
  const fallen = mix(linear(s.greens[0]), linear(s.dead), .12 + .4*clamp(settings.dry*1.5)), low = linear(s.greens[1])
  for (let i = 0; i < 9000; i++) {
    const long = .008 + .022*r(), a = TAU*r(), x0 = r(), z0 = r(), steps = Math.ceil(long*size*1.2), c = mix(fallen, low, .6*r()*r()).map(v => v*(.45 + .4*r())*(.35 + .65*shade))
    for (let k = 0; k <= steps; k++) for (let b = 0; b < (size > 300 ? 2 : 1); b++) { const d = long*k/steps, x = floor((x0 + d*cos(a))*size - b*sin(a)), z = floor((z0 + d*sin(a))*size + b*cos(a)), p = ((z % size + size) % size)*size + (x % size + size) % size; for (let q = 0; q < 3; q++) rgb[3*p + q] = c[q] }
  }
  for (let i = 0; i < tile.count; i++) {
    const h = tile.height[i], lean = tile.lean[i], stem = tile.stem[i], end = mown ? min(1, top/h) : 1, dx = cos(tile.heading[i]), dz = sin(tile.heading[i])
    const long = hypot(...along(end, h, lean)), steps = max(2, Math.ceil(long*size*1.3)), tone = r()*.16
    for (let a = 0; a <= steps; a++) {
      const t = end*a/steps, [out, up] = along(t, h, lean), half = max(.35, tile.width[i]/2*profile(t, stem)*size), light = lightAt(up, min(height, top), shade) - tone
      for (let b = -half; b <= half; b += .7) {
        const x = floor((tile.x[i] + dx*out)*size - dz*b), z = floor((tile.z[i] + dz*out)*size + dx*b), p = ((z % size + size) % size)*size + (x % size + size) % size
        if (up < deep[p]) continue
        deep[p] = up
        for (let c = 0; c < 3; c++) rgb[3*p + c] = tile.colour[3*i + c]*light
      }
    }
  }
  // From the side mostly the lit tops are seen. `side` is their colour.
  const side = [0, 0, 0]
  let seen = 0
  for (let i = 0; i < tile.count; i++) { const w = tile.width[i]*tile.height[i]*(tile.stem[i] ? 1.6 : 1); seen += w; for (let c = 0; c < 3; c++) side[c] += tile.colour[3*i + c]*w }
  const pixels = new Uint8Array(4*n), mean = [0, 0, 0]
  for (let i = 0; i < n; i++) {
    for (let c = 0; c < 3; c++) { const v = clamp(rgb[3*i + c]); mean[c] += v/n; pixels[4*i + c] = Math.round(255*(v <= .0031308 ? 12.92*v : 1.055*v**(1/2.4) - .055)) }
    pixels[4*i + 3] = 255
  }
  return { pixels, size, mean, side: side.map(v => v/seen*(mown ? .71 : season === 'winter' ? .56 : .62)*lightAt(.6, 1, shade)) }
}
