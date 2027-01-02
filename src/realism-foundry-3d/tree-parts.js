// A broadleaf tree as plain numbers: its wood and leaves as arrays, and its pictures as pixels. Nothing here or in what
// it imports needs three.js, so a worker can do all of it while the page goes on. tree.js makes an object of them.
import { noise } from './noise.js'
import { barkPixels, twigPixels } from './tree-paint.js'
import { branchesOf, clamp, crownOf, growSteps, kinds, lerp, smooth, spraysOf } from './tree-shape.js'
import { never } from './steps.js'

const { cos, exp, hypot, max, min, PI, round, sin, sqrt } = Math

/** Each level keeps the same skeleton. `cover` is how densely leaves cover the crown, `open` how much they face outwards, `fine` how small a leaf is on its card, `thin` is the thinnest branch in metres, `leaves` the twigs with leaves, `shrub` how many more of them a shrub gets than its size asks for, `picture` the pixels. */
export const levels = {
  full: { leaves: 8000, shrub: 1, cover: 5, open: .8, folds: 1, fine: 1, thin: .009, sides: [16, 9, 5, 3], picture: 1024, bark: 512 },
  light: { leaves: 1900, shrub: 1.5, cover: 5, open: 1.3, folds: 1, fine: .6, thin: .024, sides: [8, 5, 3, 3], picture: 512, bark: 256 },
  far: { leaves: 340, shrub: 2.6, cover: 4.8, open: 2.2, folds: 1, fine: .42, thin: .05, sides: [5, 3, 3, 3], picture: 256, bark: 128 },
  distant: { leaves: 110, shrub: 3.2, cover: 4.6, open: 2.6, folds: 1, fine: .42, thin: .09, sides: [4, 3, 3, 3], picture: 256, bark: 128 }
}
const summer = { maple: 0x6b8f3a, youngMaple: 0x789b40, linden: 0x76983c, oak: 0x64843a, birch: 0x7e9b46, cherry: 0x6a8c3e, weepingBirch: 0x7e9b46, willow: 0x8a9f50, hazel: 0x7a9a44, dogwood: 0x6f9448, spirea: 0x86a552, barberry: 0x7d3540, rhododendron: 0x4b6c34 }
const autumn = { maple: 0xe39a2e, youngMaple: 0xe8862c, linden: 0xe0bc45, oak: 0xa87436, birch: 0xe6bf3c, cherry: 0xd2622f, weepingBirch: 0xe6bf3c, willow: 0xd9c04a, hazel: 0xd9b23e, dogwood: 0xa8403a, spirea: 0xd98a3a, barberry: 0xc0392c }
// Young leaves are yellow-green, but red on a purple barberry. Dogwood has red twigs.
const young = { barberry: 0xa4483f }, twig = { dogwood: 0xd8443a }
/** How a season dresses the twigs: leaf colour, leaf size, the share of twigs with leaves, and how much leaves differ. */
export const seasons = {
  bud: { size: .5, share: .75, colour: k => young[k] ?? 0xb4bf52, vary: .12 },
  blossom: { size: .8, share: .95, colour: () => 0xffffff, vary: .05, flowers: true },
  spring: { size: .85, share: 1, colour: k => summer[k], towards: 0xb4cc4c, vary: .1 },
  summer: { size: 1, share: 1, colour: k => summer[k], vary: .12 },
  autumn: { size: 1, share: .8, colour: k => autumn[k], vary: .4 },
  bare: { size: 1.15, share: .45, colour: k => twig[k] ?? 0x6b5a4c, vary: .1, bare: true }
}

/** How a species is dressed in a season. An evergreen keeps its leaves, and most shrubs flower among theirs. */
export function dressOf(species, season) {
  const { evergreen, stems } = kinds[species], dress = seasons[season], leafy = dress.flowers && stems && species !== 'hazel'
  if (leafy) return { ...seasons.summer, colour: dress.colour, vary: .05, flowers: summer[species] }
  if (evergreen) return seasons.summer
  return dress.towards && young[species] ? { ...dress, towards: young[species] } : dress
}

// Pictures are made once for each species and size. A tree's own are copies, to keep or to send on.
const pictures = new Map()
function* picture(key, make) {
  if (!pictures.has(key)) pictures.set(key, yield* make())
  return pictures.get(key)
}

const cross = (a, b) => [a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0]]
const unit = a => { const l = hypot(...a) || 1; return a.map(v => v/l) }
const arrays = ({ P, N, U, C, I, T }) => ({ position: new Float32Array(P), normal: new Float32Array(N), uv: new Float32Array(U), color: new Float32Array(C), ...T && { tangent: new Float32Array(T) }, index: P.length/3 > 65535 ? new Uint32Array(I) : new Uint16Array(I) })

/** Trunk and branches as tubes that start inside what they grow from. */
function* woodSteps(crown, nodes, level, thin, kind, seed, spent) {
  const white = kind === 'birch' || kind === 'weepingBirch'
  const P = [], N = [], U = [], C = [], I = [], T = level.bark > 128 ? [] : null, { trunk, wide, low, tall } = crown, full = level.fine === 1
  for (const { run, own } of branchesOf(nodes)) {
    if (spent()) yield
    const thick = nodes[run[own]].r, hangs = nodes[run[own]].hangs
    // The shoots of a weeping tree are drawn near by only. From further away their leaves and twigs show them.
    if (own && (hangs ? !full : thick < thin)) continue
    // Places along the run: smoothed, and closer together at the foot of the trunk.
    let line = run.map((i, k) => {
      const n = nodes[i], a = nodes[run[max(own ? 1 : 0, k - 1)]].p, b = nodes[run[min(run.length - 1, k + 1)]].p
      return { p: k && k < run.length - 1 && !(own && k === 1) ? n.p.map((v, j) => v*.5 + (a[j] + b[j])*.25) : n.p, r: own && !k ? thick*1.25 : n.r }
    })
    for (let k = line.length - 2; k > 1; k--) line[k].p = line[k].p.map((v, j) => v*.5 + (line[k - 1].p[j] + line[k + 1].p[j])*.25)
    if (hangs) line = line.filter((n, k) => k < 2 || k % 4 === 0 || k === line.length - 1)
    else if (own) {
      const keep = line.findIndex((n, k) => k > 1 && n.r < thin)
      if (keep > 0) line = line.slice(0, keep + 1)
      if (level.shrub > 2 && crown.s.stems) line = line.filter((n, k) => !k || k % 4 === 2 || k === line.length - 1)
      // A limb swells where it joins.
      if (line.length > 2) line.splice(1, 0, { p: line[0].p.map((v, j) => lerp(v, line[1].p[j], .45)), r: thick*1.12 })
    } else {
      const [a, b] = line, foot = (full ? [.012, .035, .07, .13, .22, .36, .55] : [.06, .22]).map(y => y*crown.height*.1*1.6).filter(y => y < b.p[1]*.9)
      line.splice(1, 0, ...foot.map(y => ({ p: a.p.map((v, j) => lerp(v, b.p[j], y/b.p[1])), r: lerp(a.r, b.r, y/b.p[1]) })))
      const tip = line.findIndex(n => n.r < level.thin*.7)
      if (tip > 0) line = line.slice(0, tip + 1)
      if (!full && level.thin > .03) line = line.filter((n, k) => k < 2 || k % 3 === 0 || k === line.length - 1)
    }
    const r0 = own ? thick : trunk*1.3, sides = hangs ? 3 : level.sides[r0 > .09 ? 0 : r0 > .035 ? 1 : r0 > .014 ? 2 : 3], turns = max(1, round(2*PI*thick/.42)), first = P.length/3
    let side = null, along = own ? .37*run[1] : 0, last = null
    for (const [k, { p, r }] of line.entries()) {
      const a = line[max(0, k - 1)].p, b = line[min(line.length - 1, k + 1)].p, way = unit(b.map((v, j) => v - a[j]))
      if (!own && !k) way.splice(0, 3, 0, 1, 0)
      if (!side) side = unit(cross(way, Math.abs(way[1]) > .9 ? [1, 0, 0] : [0, 1, 0]))
      const dot = side.reduce((t, v, j) => t + v*way[j], 0)
      side = unit(side.map((v, j) => v - way[j]*dot))
      const up = cross(way, side), end = k === line.length - 1
      if (last) along += hypot(...p.map((v, j) => v - last[j]))
      last = p
      // Roots spread at the foot. Higher up the trunk is only a little uneven.
      const y = p[1], flare = own ? 0 : exp(-y/(trunk*2.1)), t = clamp((y - low)/tall), deep = clamp(1 - hypot(p[0], p[2])/max(.1, wide*crown.outline(clamp(t, .05, .95))))
      const dim = (own ? 1 : lerp(1, .78, flare))*lerp(1, .55, smooth(.1, .8, t > 0 ? deep : 0)), twig = smooth(.03, .008, r)
      for (let s = 0; s <= sides; s++) {
        const q = 2*PI*(s % sides)/sides, c = cos(q), d = sin(q), root = flare*(.42 + .5*max(0, noise(c*1.5 + seed, d*1.5, 4))*1.9), uneven = own ? 0 : .07*noise(c*1.4 + seed, d*1.4 + y*1.3, 8)*(1 - flare)
        const R = (end && (own || r < .02) ? 0 : r)*(1 + root + uneven), n = side.map((v, j) => v*c + up[j]*d)
        P.push(...p.map((v, j) => max(j === 1 ? 0 : -Infinity, v + n[j]*R)))
        N.push(...unit(own ? n : n.map((v, j) => v + (j === 1 ? .8*flare : 0))))
        U.push(s/sides*turns, along/.84)
        T?.push(...side.map((v, j) => up[j]*c - v*d), 1)
        // Young twigs are smooth and brown, also on a birch, whose foot is dark and split.
        const base = white ? [lerp(1, .2, twig), lerp(1, .15, twig), lerp(1, .12, twig)] : [lerp(1, .95, twig), lerp(1, .84, twig), lerp(1, .74, twig)]
        const burnt = white && !own ? lerp(1, .22, smooth(.1, .5, exp(-y/(trunk*5)) + .25*noise(c*2 + 3, y*3, d*2 + seed))) : 1
        C.push(...base.map(v => v*dim*burnt))
      }
      if (k) for (let s = 0; s < sides; s++) { const a = first + (k - 1)*(sides + 1) + s, b = a + sides + 1; I.push(a, a + 1, b, a + 1, b + 1, b) }
    }
  }
  return arrays({ P, N, U, C, I, T })
}

/** Leaves as small curved cards, each a twig from the picture. */
function* leafSteps(crown, sprays, level, season, size, spent) {
  const P = [], N = [], U = [], C = [], I = [], { low, tall } = crown, folds = level.folds
  for (const { at, along, face, size: own, stretch = 1, deep, high, cell, hue } of sprays) {
    if (spent()) yield
    const half = size*own*.5/sqrt(stretch), long = size*own*stretch, side = cross(face, along), sag = .2*long, first = P.length/3
    const kind = season.bare ? 3 : cell, u0 = (kind & 1)*.5, v0 = (kind >> 1)*.5, flip = hue < .5 ? 1 : -1
    // The top twigs end at the tree's height,
    at[1] -= max(0, at[1] + max(0, along[1])*long + Math.abs(side[1])*half + .1*long - crown.height)
    // and no twig hangs far below the crown.
    const under = at[1] + min(0, along[1])*long - Math.abs(side[1])*half - .15*long
    at[1] += max(0, crown.hem - under)
    // Light falls off into the crown and towards its underside.
    const shade = lerp(1, .62, smooth(.05, .8, deep))*lerp(.84, 1.04, smooth(0, .8, high)), warm = season.vary*(hue*2 - 1)
    const out = unit([at[0], (at[1] - low - tall*.32)*.9, at[2]])
    for (let k = 0; k <= folds; k++) {
      const t = k/folds, centre = at.map((v, j) => v + along[j]*long*t + face[j]*sag*(t*.6 - t*t)), bow = folds > 1 ? .1*long*sin(PI*min(1, t + .2)) : 0
      for (const s of [-1, 1]) {
        P.push(...centre.map((v, j) => max(j === 1 ? .02 : -Infinity, v + side[j]*half*s - face[j]*bow*.5)))
        N.push(...unit(out.map((v, j) => v*.75 + face[j]*.45 + side[j]*s*.12 + along[j]*(t - .4)*.25)))
        U.push(u0 + .5*t, v0 + .25 + .25*s*flip)
        C.push(shade*(1 + warm*.35), shade*(1 - warm*.55), shade*(1 - warm*.3))
      }
      if (k) { const a = first + 2*k - 2; I.push(a, a + 2, a + 1, a + 1, a + 2, a + 3) }
    }
  }
  return arrays({ P, N, U, C: C.map(v => min(1, v)), I })
}

// The limbs of the latest trees, since a tree is often made at several levels and in several seasons.
const grown = new Map()

/**
 * What `tree` is made of: `wood` and `leaves` with arrays named as in a geometry, `bark` { colour, normal, width, height }
 * and `twigs` { pixels, size } in rows from the bottom, `skeleton` and `crown`. `pictures: false` leaves the pixels out,
 * for more trees of a species that share one set.
 */
export function* treeParts({ species = 'maple', season = 'summer', height = 9, spread = 1, girth = 1, pruned = 0, seed = 1, detail = 'full', pictures: painted = true } = {}, spent = never) {
  for (const [name, value, known] of [['species', species, kinds], ['season', season, seasons], ['detail', detail, levels]]) if (!Object.hasOwn(known, value)) throw RangeError(`Unknown ${name}: ${value}`)
  for (const [name, value, low, high] of [['height', height, ...kinds[species].stems ? [.3, 6] : [2, 30]], ['spread', spread, .6, 1.6], ['girth', girth, .6, 1.8], ['pruned', pruned, 0, 1], ['seed', seed, 0, 9999]]) if (!(value >= low && value <= high)) throw RangeError(`${name} must be from ${low} to ${high}`)
  if (!Number.isInteger(seed)) throw RangeError('seed must be a whole number')
  const level = levels[detail], dress = dressOf(species, season), { stems, few } = kinds[species], crown = crownOf({ species, seed, height, spread, girth, pruned }), key = [species, seed, height, spread, girth, pruned].join()
  const nodes = grown.get(key) ?? (yield* growSteps(crown, seed, spent))
  grown.delete(key)
  grown.set(key, nodes)
  if (grown.size > 8) grown.delete(grown.keys().next().value)

  const fine = level.thin*(dress.bare || season === 'bud' ? .6 : 1)
  // A shrub's twigs are thin, and its stems show at every level.
  const wood = yield* woodSteps(crown, nodes, level, stems ? min(crown.trunk*.95, fine*clamp(height/(level.fine === 1 ? 2.7 : 5))) : fine, species, seed, spent)
  // Twigs cover the crown about twice over, whatever their number. Few ones are larger.
  const cover = 4*PI*crown.wide*(crown.tall + crown.wide)/3.2, many = level.leaves*(stems ? min(1, few*level.shrub) : 1), count = round(many*dress.share)
  const size = min(sqrt(cover*level.cover/many), detail === 'full' ? .9 : 9)*dress.size*(dress.bare ? 1.1 : 1), sprays = spraysOf(crown, nodes, seed, count, size, level.open)
  const leaves = yield* leafSteps(crown, sprays, level, dress, size, spent)

  // The leaves make up the last part to the exact height, a per cent or so. The wood stays on the skeleton, the same at every level.
  const up = leaves.position
  let top = 0
  for (let i = 1; i < up.length; i += 3) top = max(top, up[i])
  for (let i = 1; i < up.length; i += 3) if (up[i] > crown.low) up[i] = crown.low + (up[i] - crown.low)*(height - crown.low)/(top - crown.low)

  const skeleton = nodes.flatMap((n, i) => n.parent < 0 || n.r < min(.012, crown.trunk*.7) ? [] : [{ from: nodes[n.parent].p.slice(), to: n.p.slice(), r0: nodes[n.parent].stem && !n.stem ? n.r : nodes[n.parent].r, r1: n.r, trunk: n.stem }])
  // The crown is uneven: nine tenths of its leaves lie within this radius.
  const out = sprays.map(({ at }) => hypot(at[0], at[2])).sort((a, b) => a - b), made = { wood, leaves, skeleton, crown: { bottom: crown.low, top: height, radius: out[Math.floor(out.length*.9)] } }
  if (!painted) return made
  const bark = yield* picture(`bark ${species} ${level.bark}`, () => barkPixels(species, level.bark, spent))
  const twigs = yield* picture(`twigs ${species} ${level.picture} ${level.fine} ${!!dress.flowers}`, () => twigPixels(species, level.picture, level.fine, dress.flowers ?? false, spent))
  return { ...made, bark: { ...bark, colour: bark.colour.slice(), normal: bark.normal.slice() }, twigs: { pixels: twigs.slice(), size: level.picture } }
}
