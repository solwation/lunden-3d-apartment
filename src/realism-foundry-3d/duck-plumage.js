import { birds, islands, spineOf } from './duck-body.js'
import { noise } from './noise.js'
import { never } from './steps.js'

// The plumage of a duck, painted feather by feather into three pictures: colour, relief and shine. Only numbers in byte
// arrays, so a worker or another engine can use them. u and v are those of duck-body.js.
const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x
const ease = (x, a, b) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }
const bump = (x, r) => Math.exp(-x*x/(r*r)), mix = (a, b, t) => a + (b - a)*t
const near = (x, a, b, soft) => ease(x, a - soft, a + soft)*(1 - ease(x, b - soft, b + soft))
const hash = (a, b) => { let h = Math.imul(a + 7919, 0x27d4eb2d) ^ Math.imul(b + 104729, 0x165667b1); h = Math.imul(h ^ h >>> 15, 0x85ebca6b); return ((h ^ h >>> 13) >>> 0)/4294967296 }
const rgb = hex => [hex >> 16 & 255, hex >> 8 & 255, hex & 255].map(v => v/255)

/** The colours of each bird, as sRGB. */
export const plumages = {
  drake: { head: 0x0d4a2e, sheen: 0x1b3f7a, ring: 0xf1ede3, breast: 0x45251d, flank: 0xbdbab2, line: 0x77746d, belly: 0xcbc8c0, back: 0x75695b, mantle: 0x9d978b, rump: 0x101514, tail: 0xd9d4c8, tailMiddle: 0x6d6257, wing: 0x80776b, wingEdge: 0x9b9285, flight: 0x5c5249, blue: 0x35408a, under: 0xe3dfd6, bill: 0xb9aa35, billDark: 0x1f1d17, leg: 0xd8601f, eye: 0x1c100a, curl: 0x0d1012 },
  hen: { head: 0xa98a61, sheen: 0x4a3626, ring: 0xc4a880, breast: 0xa07b4f, flank: 0xa98a60, line: 0x3b2a1c, belly: 0xb99c74, back: 0x8a6c48, mantle: 0x91734d, rump: 0x7f6343, tail: 0xc3ad88, tailMiddle: 0x6d5439, wing: 0x7e6a51, wingEdge: 0xb79c75, flight: 0x5d4e3f, blue: 0x3a448a, under: 0xddd6c8, bill: 0xc9702a, billDark: 0x33281e, leg: 0xd56a2a, eye: 0x1c100a, curl: 0x4a3626 },
  duckling: { head: 0xe3bf52, sheen: 0x3b2b1a, ring: 0xe9c65a, breast: 0xe5c15a, flank: 0xd9b458, line: 0x3f2f1d, belly: 0xecd37e, back: 0x4a3822, mantle: 0x4a3822, rump: 0x42311e, tail: 0x42311e, tailMiddle: 0x33261a, wing: 0x54402a, wingEdge: 0xdab552, flight: 0x4a3822, blue: 0x4a3822, under: 0xe5c96f, bill: 0x4d4a47, billDark: 0x2c2a29, leg: 0x4a4436, eye: 0x120c08, curl: 0x3b2b1a }
}

/** Overlapping feathers with their tips toward 0. tips: where each row ends; count(row): feathers across 0…1. */
function shingles(tips, count) {
  const out = { edge: 0, across: 0, id: 0, long: 1 }, from = i => tips[i], search = s => { let a = 0, b = tips.length - 1; while (a < b) { const m = a + b + 1 >> 1; if (tips[m] <= s) a = m; else b = m - 1 } return a }
  const numbers = tips.map((_, i) => count(i))
  return (s, v) => {
    const top = search(s)
    for (let k = top; k >= Math.max(0, top - 3); k--) {
      const n = numbers[k], long = (from(k + 1) ?? from(k) + from(k) - from(k - 1)) - from(k), x = v*n + .5*(k & 1), j = Math.floor(x), r = (x - j - .5)*1.72, wobble = (hash(k, j) - .5)*.35*long
      const behind = s - from(k) + wobble - 1.05*long*(1 - Math.sqrt(Math.max(0, 1 - Math.min(1, r*r))))
      if (behind >= 0 || k === Math.max(0, top - 3)) { out.edge = Math.max(0, behind); out.across = r; out.id = hash(k*3 + 1, j); out.long = long; return out }
    }
    return out
  }
}

/** Colour, height, roughness and metalness of a pixel. */
class Ink {
  c = [0, 0, 0]; h = 0; rough = .8; metal = 0
  set(colour) { for (let i = 0; i < 3; i++) this.c[i] = colour[i]; this.h = 0; this.rough = .82; this.metal = 0 }
  over(colour, k) { for (let i = 0; i < 3; i++) this.c[i] += (colour[i] - this.c[i])*k }
  times(k) { for (let i = 0; i < 3; i++) this.c[i] *= k }
  /** The relief and the shade of one feather: a raised rim, a shaft and fine barbs. */
  feather(f, strong = 1, shaft = 1) {
    const e = f.edge/f.long
    this.h += strong*(.55*Math.exp(-e*2.6) - .2*Math.exp(-e*22)) + .1*strong*shaft*bump(f.across, .07)
    this.times(1 - .2*strong*Math.exp(-e*13) + .07*strong*(f.id - .5)*2 + .05*strong*Math.sin(f.across*34 + e*9))
  }
}

function painters(bird) {
  const P = Object.fromEntries(Object.entries(plumages[bird]).map(([k, v]) => [k, rgb(v)])), spine = spineOf(bird), chick = bird === 'duckling', drake = bird === 'drake', { long } = spine, unit = long/62
  const size = row => chick ? .55 : row < 1.5 ? 1.9 : row < 6.3 ? mix(2.4, 1.5, ease(row, 3.5, 6.3)) : row < 9 ? mix(1.5, .75, ease(row, 6.3, 8.6)) : mix(.75, .45, ease(row, 9, 11))
  const tips = [-1], counts = [], round = row => { const p = spine.at(row); return Math.PI*Math.sqrt((p.w**2 + ((p.up + p.down)/2)**2)/2) }
  while (tips.at(-1) < long) tips.push(tips.at(-1) + size(spine.rowAt(clamp(tips.at(-1)/long)))*(chick ? 1 : .8))
  for (const s of tips) { const row = spine.rowAt(clamp(s/long)); counts.push(Math.max(2, Math.round(round(row)/size(row)))) }
  const skin = shingles(tips, i => counts[i]), wingRows = [-.05, .035, .1, .17, .24, .33, .44, .5, .555, .61, .665, .72, .775, .83, .885, .94, 1]
  const folded = shingles(wingRows.map(x => x*26), i => i < 8 ? 3 : i < 11 ? 5 : 8), coverts = shingles([-.2, 0, .9, 1.7, 2.4, 3.1, 3.7, 4.3, 4.9], i => 26 + 4*i)
  const white = [.94, .93, .89], black = rgb(0x14130f), dark = P.line
  const eyeRow = birds[bird].eye.row, eyeTurn = birds[bird].eye.turn

  const body = (ink, u, v) => {
    const row = spine.rowAt(u), s = u*long, f = skin(s, v), n = noise(s*.9, v*14, 3), fine = noise(s*3.2, v*50, 8), head = ease(row, drake ? 8.9 : 9.3, drake ? 9.3 : 10.4)
    if (chick) {
      // Down: no feathers, just soft hairs along the body.
      ink.set(P.flank)
      ink.over(P.belly, ease(v + .05*n, .6, .8)*(1 - head)); ink.over(P.breast, ease(row, 6, 8)); ink.over(P.head, head)
      const upper = (1 - ease(v + .05*n, mix(.44, .36, ease(row, 5, 8)), mix(.56, .46, ease(row, 5, 8))))
      ink.over(P.back, upper*(1 - ease(row, 9.5, 10.6)))
      for (const [r, t] of [[5.6, .3], [2.1, .32]]) ink.over(P.ring, .9*bump(row - r, .55)*bump(v - t + .02*n, .09))
      // A dark cap, a line through the eye and a spot on the cheek.
      ink.over(P.sheen, head*(1 - ease(v + .03*n, .15, .25))*(1 - ease(row, 14.6, 15))); ink.over(P.sheen, .95*ease(row, 11.4, 11.9)*bump(v - eyeTurn - .01*n, .05)); ink.over(P.sheen, .75*bump(row - 11.6, .4)*bump(v - .6, .05))
      const hair = noise(s*1.6 + .6*n, v*150, 5)
      ink.times(1 + .16*hair + .07*fine); ink.h = .34*hair + .2*fine; ink.rough = .95
      return
    }
    if (drake) {
      ink.set(P.flank)
      ink.over(P.belly, ease(v, .7, .9))
      // Fine wavy lines across the flanks and shoulders.
      const wave = Math.sin(s*23 + 2.2*noise(s*1.4, v*26, 1) + 5*f.across*f.across), lines = near(row, 2.6, 6.7, .3)
      ink.over(P.line, lines*(.2 + .34*ease(wave, -.1, .8))*(1 - .6*ease(v, .68, .86)))
      ink.over(P.mantle, near(v, .1, .3, .05)*near(row, 2.4, 7, .4)*.75)
      ink.over(P.back, (1 - ease(v + .03*n, .15, .27))*near(row, 1.6, 7.3, .4))
      ink.over(P.rump, (1 - ease(row + .2*n, 1.9, 2.5)))
      ink.over(white, .85*near(row, 1.9, 2.6, .18)*near(v, .42, .72, .05))
      ink.over(P.breast, ease(row + .22*n + .5*bump(v - .5, .25), 6.35, 6.9)*(1 - head))
      if (row > 6.5 && head < .5) ink.times(1 - .1*Math.exp(-f.edge/f.long*5))
      ink.feather(f, (1 - .9*head)*mix(.38, .62, ease(row, 6.3, 7)), .5*(1 - head))
      const ring = near(row + .06*n, 8.84, 9.16, .06)*ease(v, .05, .16), green = ease(row + .05*n, 9.08, 9.2)
      ink.over(P.head, green)
      if (green > 0) {
        // The gloss turns to blue and violet on the cheek and the neck.
        ink.over(P.sheen, green*(.2 + .34*ease(noise(s*.25, v*3, 9), -.2, .6))*(1 - .7*ease(row, 12.3, 13.6))); ink.over(black, green*(.28*(1 - ease(v, .08, .24)) + .5*ease(row, 14.3, 15)))
        ink.rough = mix(ink.rough, .36, green); ink.metal = .62*green
        const soft = green*(1 - .85*ease(row, 13.9, 14.8)); ink.times(1 + soft*(.16*noise(s*2.2, v*60, 5) + .08*fine)); ink.h += soft*.14*noise(s*2, v*80, 6)
      }
      ink.over(P.ring, ring)
      if (ring > .3) { ink.metal *= 1 - ring; ink.rough = mix(ink.rough, .85, ring) }
      if (row < 2.3) { ink.rough = .48; ink.metal = .2*(1 - ease(row, 1.9, 2.4)) }
      return
    }
    // The hen: each feather dark with a pale rim and a pale arrow inside.
    ink.set(P.flank)
    ink.over(P.breast, ease(row, 6, 7.5)); ink.over(P.belly, .7*ease(v, .72, .9)); ink.over(P.back, 1 - ease(v, .18, .36))
    const e = f.edge/f.long, a = Math.abs(f.across), heart = ease(e - .14*a + .03*n, .17, .3), arrow = bump(e - .58 - .5*a, .11), much = mix(.9, .45, ease(v, .68, .9))*(1 - ease(row, 8.6, 10))
    ink.over(dark, much*heart*(1 - .75*arrow)*(.72 + .28*f.id))
    ink.feather(f, 1 - .75*head, 1 - head)
    // Head: pale with fine dark streaks, a dark cap and a dark line through the eye.
    ink.over(P.head, head); ink.over(P.ring, head*ease(v, .6, .8)*.8)
    const streak = ease(noise(s*1.5, v*95, 4), .02, .5)
    ink.over(P.sheen, head*streak*mix(.62, .1, ease(v, .55, .8))); ink.over(P.sheen, head*.85*(1 - ease(v + .02*n, .14, .23))*(1 - ease(row, 14.7, 15)))
    ink.over(P.sheen, .88*ease(row, 11.1, 11.8)*bump(v - eyeTurn - .008 - .012*n, .042)); ink.over(P.ring, head*.6*ease(row, 12, 12.6)*bump(v - eyeTurn + .1, .04))
    ink.h += head*.14*noise(s*2, v*80, 6)
  }

  const wing = (ink, u, v) => {
    const n = noise(u*18, v*7, 2), f = folded(u*26, v)
    ink.set(P.wing)
    if (chick) { ink.over(P.wingEdge, .85*ease(u + .1*n, .62, .8)); const hair = noise(u*9, v*40, 5); ink.times(1 + .15*hair); ink.h = .3*hair; ink.rough = .95; return }
    // From the shoulder: coverts, then the shining mirror low on the side, long grey feathers above it and dark tips behind.
    const e = f.edge/f.long
    if (drake) ink.over(P.wingEdge, .5*(1 - ease(u, .3, .6))*(1 - Math.exp(-e*4)))
    else { ink.over(dark, .62*ease(e, .1, .24)*(.7 + .3*f.id)); ink.over(P.wingEdge, .8*(1 - ease(e, .07, .2))) }
    ink.feather(f, .9)
    // Three long feathers that lie over the rest.
    const q = v*4.2 + .25*Math.sin(u*3), t = Math.min(2, Math.floor(q)), part = q - t, lies = ease(u, .36, .42)*(1 - ease(u, .8 - .06*t, .83 - .06*t))*(q < 2.5 ? 1 : 0)
    if (lies) { ink.over(mixed(P.wing, P.wingEdge, .35 + .3*t/2), lies); ink.times(1 - lies*(.3*bump(part, .1) + .22*bump(part - .5, .035) + .03*Math.sin(u*420 + part*30))); ink.h = mix(ink.h, .5 - .5*part*part, lies) }
    const low = ease(v + .01*n, .6, .625), bar = (a, b) => low*near(u, a, b, .006)
    ink.over(black, .9*bar(.5, .68))
    const blue = bar(.535, .65)
    ink.over(P.blue, blue)
    if (blue > .2) { const r = Math.abs((u*9) % 1 - .5); ink.times(1 - .3*blue*ease(r, .4, .5)); ink.metal = .55*blue; ink.rough = mix(ink.rough, .3, blue) }
    ink.over(white, .95*(bar(.487, .508) + bar(.677, .7)))
    const end = ease(u - .1*(v - .5), .74, .8)*(1 - lies), stripe = (v*7 + u*3) % 1
    // The feathers of the breast lie over its front.
    if (drake) ink.over(P.breast, (1 - ease(u + .05*n + .02*f.across*f.across, .015, .055))*ease(v, .3, .55))
    ink.over(P.flight, end); ink.times(1 - end*(.35*bump(stripe, .12) + .05*Math.sin(u*300)))
  }
  const open = under => (ink, u, v) => {
    // u from the shoulder to the tip, v from the front edge to the back.
    const q = u*22, j = Math.floor(q), r = (q - j - .5)*2, f = coverts((1 - v/.52)*4.9, u), inner = near(u, .24, .545, .012), flying = ease(v + .035*Math.abs(r)**2, .5, .53)
    ink.set(under ? P.under : P.wing)
    if (!under && bird === 'hen') ink.over(P.wingEdge, .7*(1 - ease(f.edge/f.long, .1, .3)))
    ink.feather(f, under ? .5 : 1)
    if (flying) {
      const feather = under ? mixed(P.under, P.flight, .42) : P.flight
      ink.over(feather, flying)
      if (!under) ink.over(P.wingEdge, flying*.4*ease(-r, .1, .9)*(1 - inner))
      if (!under && inner) {
        const bar = (a, b) => flying*inner*near(v, a, b, .008)
        ink.over(black, bar(.53, .96)); ink.over(P.blue, bar(.6, .87)); ink.metal = .7*bar(.6, .87); ink.rough = mix(ink.rough, .3, bar(.6, .87)); ink.over(white, bar(.505, .555) + bar(.925, 1.1))
      }
      ink.times(1 - flying*(.3*bump(r - .97, .09) + .3*bump(r + .12, .045) + .035*Math.sin(v*260 + Math.abs(r)*22))); ink.h = mix(ink.h, .45 - .35*r + .2*bump(r + .12, .05), flying)
    }
    if (under) ink.times(1 - .1*ease(v, .3, .5))
  }
  const tail = (ink, u, v) => {
    const q = u*16, r = (q % 1 - .5)*2, middle = bump(u - .5, .2), far = v < .5 ? v*2 : (v - .5)*2
    ink.set(P.tail); ink.over(P.tailMiddle, middle*.85); ink.over(P.rump, (1 - ease(far, .12, .34))*(drake ? 1 : .5))
    if (bird === 'hen') ink.over(dark, .5*bump((far*5 + Math.abs(r)*.5) % 1 - .5, .22))
    ink.times((v < .5 ? 1 : .86)*(1 - .3*bump(Math.abs(r) - 1, .14) - .2*bump(r, .06))); ink.h = .3 - .3*r*r; ink.rough = .7
  }
  const bill = (ink, u, v) => {
    const n = noise(u*16, v*30, 4), top = v < .515, height = v/.48
    ink.set(P.bill)
    if (chick) { ink.over(rgb(0xb98a7c), .7*ease(u, .8, .95)) }
    else if (bird === 'hen') ink.over(P.billDark, top ? .85*ease(height + .25*n, .5, .85)*near(u, .1, .82, .12) : 0)
    else ink.over(rgb(0x8c8a36), .5*ease(height, .5, 1)*(1 - u))
    // The nail at the end, the nostril and the edge of the mouth.
    ink.over(P.billDark, .92*(top ? ease(u, .88, .91)*ease(height, .45, .7) : 0)); ink.over(black, top ? .95*bump(u - .3, .045)*bump(height - .78, .1) : 0); ink.times(1 - .3*(top ? bump(height, .06) : 0) + .05*n)
    ink.h = top ? -.5*bump(u - .3, .04)*bump(height - .78, .09) + .04*n : .2*Math.sin(u*120)*bump(height - 1.15, .1); ink.rough = .42
  }
  const foot = (ink, u, v) => {
    const n = noise(u*40, v*40, 2), toe = u > .35 ? Math.cos((u - .35)/.6*Math.PI*4)*.5 + .5 : 0, web = u > .35 ? 1 - toe**3 : 0
    ink.set(P.leg); ink.times(1 - .22*web - .07*Math.abs(Math.sin(v*90))*(u < .33 || toe > .7 ? 1 : .25) + .08*n); ink.over(black, .8*ease(v, .955, .985)*ease(toe, .85, .95))
    ink.h = .16*Math.sin(v*90)*(1 - web); ink.rough = .5
  }
  const eye = (ink, u, v) => { ink.set(P.eye); ink.over(rgb(0x4a2a14), .8*near(v, .38, .62, .04)); ink.over([.01, .01, .01], 1 - ease(v, .34, .4)); ink.rough = .06; ink.h = 0 }
  const curl = (ink, u) => { ink.set(P.curl); ink.times(1 - .3*bump(u - .5, .1)); ink.rough = .4; ink.metal = .3 }
  const lid = ink => { ink.set(drake ? mixed(P.head, P.sheen, .3) : P.head); ink.times(.8) }
  return { body, folded: wing, top: open(false), under: open(true), tail, bill, foot, eye, curl, lid }
}
const mixed = (a, b, t) => a.map((v, i) => v + (b[i] - v)*t)

/** { size, colour, relief, shine }: RGBA bytes, the first row at v = 0. Colour is sRGB, relief a normal map with +Y toward v = 0 (as glTF has it),
 * and shine holds roughness in green and metalness in blue, as in glTF. */
export function* duckPaintSteps({ bird, size }, spent = never) {
  const paint = painters(bird), colour = new Uint8Array(size*size*4), relief = new Uint8Array(size*size*4), shine = new Uint8Array(size*size*4), height = new Float32Array(size*size), ink = new Ink()
  const boxes = Object.entries(islands).map(([name, [x, y, w, h]]) => ({ name, draw: paint[name], x0: Math.floor(x*size), x1: Math.ceil((x + w)*size), y0: Math.floor(y*size), y1: Math.ceil((y + h)*size), x, y, w, h }))
  for (let j = 0; j < size; j++) {
    if (spent()) yield
    for (const b of boxes) {
      if (j < b.y0 || j >= b.y1) continue
      const v = clamp(((j + .5)/size - b.y)/b.h)
      for (let i = b.x0; i < Math.min(size, b.x1); i++) {
        b.draw(ink, clamp(((i + .5)/size - b.x)/b.w), v)
        const k = j*size + i, to = 4*k
        for (let c = 0; c < 3; c++) colour[to + c] = Math.round(255*clamp(ink.c[c]))
        shine[to] = 255; shine[to + 1] = Math.round(255*clamp(ink.rough)); shine[to + 2] = Math.round(255*clamp(ink.metal)); colour[to + 3] = shine[to + 3] = 255; height[k] = ink.h
      }
    }
  }
  const strong = 1.7*size/1024
  for (let j = 0; j < size; j++) {
    if (spent()) yield
    for (let i = 0; i < size; i++) {
      const k = j*size + i, dx = (height[j*size + Math.max(0, i - 1)] - height[j*size + Math.min(size - 1, i + 1)])*strong, dy = (height[Math.max(0, j - 1)*size + i] - height[Math.min(size - 1, j + 1)*size + i])*strong, l = Math.hypot(dx, dy, 1)
      relief[4*k] = Math.round(127.5 + 127.5*dx/l); relief[4*k + 1] = Math.round(127.5 - 127.5*dy/l); relief[4*k + 2] = Math.round(127.5 + 127.5/l); relief[4*k + 3] = 255
    }
  }
  return { size, colour, relief, shine }
}
