import * as T from 'three'
import { lamp } from './lamp.js'
import { batch, finish, pixels } from './loft-parts.js'

function display() {
  // A static dusk landscape. No host interface or media is part of the asset.
  const map = pixels(256, 128, (u, v) => {
    const hill = .044*Math.sin(16*u) + .022*Math.sin(47*u)
    if (v < .12 + hill + .2*u) return [22, 32, 63]
    if (v < .48 + hill - .21*u) return [62, 58, 112]
    if (Math.hypot((u-.64)*2, v-.55) < .13) return [255, 227, 151]
    const glow = Math.exp(-(((v-.4)/.27)**2))
    return [46+209*glow, 80+61*glow, 168-57*glow]
  })
  return finish('Display', 0x333333, .28, 0, { map, emissive: 0xffffff, emissiveMap: map })
}

function keys(box, caps, w, h, z, columns = 15) {
  const pitch = w/columns
  for (let row = 0; row < 5; row++) {
    for (let i = 0; i < columns; i++) {
      const space = row === 4 && i === 4
      box(caps, (space ? 6 : 1)*pitch-.002, .004, .015, (i-(columns-1)/2+(space ? 2.5 : 0))*pitch, h, z+.018*row)
      if (space) i += 5
    }
  }
}

// Build the bezel around the glass. The solid back stays several millimetres
// behind the pixels even on the thin laptop lid, avoiding flicker at distance.
export function panel(add, transform, dark, w, h, depth, rim, segments = 1, screen = display()) {
  const edge = .006
  const strip = (width, height, x, y) => add(dark, transform(
    new T.BoxGeometry(width,height,edge,width === rim ? 1 : segments).translate(x,y,(depth-edge)/2)))
  for (const side of [-1,1]) {
    strip(w, rim, 0, side*(h-rim)/2)
    strip(rim, h-2*rim, side*(w-rim)/2, 0)
  }
  add(screen, transform(new T.PlaneGeometry(w-2*rim,h-2*rim,segments).translate(0,0,depth/2-.0005)))
}

function laptop(group, low, dark, silver) {
  const { add, box, rod, join } = batch(group, low)
  box(silver, .322, .014, .215, 0, .007, .023, .005)
  box(dark, .094, .001, .057, 0, .0145, .08, .003)
  keys(box, dark, .296, .016, -.058)
  rod(dark, .006, [-.134,.015,-.08], [.134,.015,-.08])
  const tilt = g => g.translate(0,.103,0).rotateX(-.21).translate(0,.015,-.08)
  tilt(box(silver, .322, .206, .004, 0, 0, -.003, .002))
  panel(add, tilt, dark, .32, .204, .01, .01)
  join()
}

function monitor(group, low, dark, silver, glow) {
  const { add, box, join } = batch(group, low)
  // Lunden's curved monitor on a rear arm. Bend the casing and glass together.
  function bend(g) {
    const p = g.attributes.position
    for (let i = 0; i < p.count; i++) {
      const theta = p.getX(i), r = 1 - p.getZ(i)
      p.setXYZ(i, r*Math.sin(theta), p.getY(i)+.286, 1-r*Math.cos(theta)-.01)
    }
    g.computeVertexNormals()
    return g
  }
  const n = low ? 12 : 32
  add(dark, bend(new T.BoxGeometry(.675, .293, .015, n).translate(0,0,-.003)))
  panel(add, bend, dark, .675, .293, .021, .011, n)
  box(silver, .18, .012, .089, 0,.006,-.013,.005)
  box(dark, .034, .284, .028, 0,.153,-.047,.004)
  box(dark, .048, .042, .025, 0,.281,-.027)
  box(glow, .051, .002, .002, 0,.144,.002)
  join()
}

export function tower(group, low, dark, silver, glow) {
  const { box, rod, add, join } = batch(group, low)
  const glass = finish('Smoke', 0x35455c, .15, .16, { transparent: true, opacity: .44, depthWrite: false })
  for (const x of [-.065,.065]) for (const z of [-.1,.1]) box(dark, .025,.014,.026,x,.007,z)
  box(dark, .18,.35,.219, 0,.189,-.017,.006)
  box(dark, .18,.022,.039, 0,.353,.108,.003)
  box(glass, .18,.328,.004, 0,.178,.125)
  for (const x of [-.086,.086]) box(dark,.008,.328,.031,x,.178,.108)
  for (const y of [.071,.178,.285]) {
    const ring = new T.TorusGeometry(.045,.004,low ? 4 : 7,low ? 14 : 28)
    add(glow, ring.translate(0,y,.113))
    rod(silver,.011,[0,y,.094],[0,y,.116])
    if (!low) for (let i=0; i<7; i++) {
      box(silver,.013,.032,.006,.007,.024,0).rotateZ(i*2*Math.PI/7).translate(0,y,.103)
    }
  }
  box(glow,.018,.004,.002,.062,.354,.128)
  for (const x of [-.065,-.044]) box(silver,.013,.005,.002,x,.354,.128)
  if (!low) for(let i=0; i<12; i++) box(silver,.003,.001,.12,(i-5.5)*.009,.3645,-.02)
  join()
}

export function headset(group, low, dark, silver, glow) {
  const { add, box, rod, join } = batch(group, low)
  box(dark, .14,.012,.109,0,.006,0,.005)
  rod(silver,.006,[0,.012,-.037],[0,.247,-.037])
  box(dark,.052,.016,.076,0,.246,-.01,.006)
  add(dark, new T.TorusGeometry(.083,.009,low ? 5 : 8,low ? 12 : 24,Math.PI).translate(0,.18,0))
  for (const s of [-1,1]) {
    rod(silver,.006,[s*.083,.133,0],[s*.083,.18,0])
    rod(dark,.045,[s*.051,.118,0],[s*.095,.118,0])
    const ring = new T.TorusGeometry(.033,.002,5,low ? 12 : 22)
    add(glow, ring.rotateY(Math.PI/2).translate(s*.096,.118,0))
  }
  join()
}

export function keyboard(group, low, dark, silver, glow, columns = 15) {
  const { box, join } = batch(group, low), wide = .319*columns/15
  box(dark,wide+.016,.014,.117,0,.007,0,.005)
  box(glow,wide-.009,.002,.002,0,.006,.059)
  keys(box, silver, wide, .016, -.036, columns)
  join()
}

export function mouse(group, low, dark, glow) {
  const { add, box, join } = batch(group, low)
  add(dark, new T.SphereGeometry(1, low ? 8 : 20, low ? 6 : 12, 0, 2*Math.PI, 0, Math.PI/2).scale(.033,.034,.054))
  box(glow,.005,.006,.019,0,.032,-.011,.002)
  join()
}

function books(group, low) {
  const { box, join } = batch(group, low)
  const paper = finish('Pages', 0xe9dcc1, .84)
  for (const [i, color] of [0x964934, 0x385968, 0xc98d58].entries()) {
    const jacket = finish('Cover'+i, color, .64)
    const w = .186-i*.014, d = .224-i*.009, y = .015+i*.03
    box(paper, w-.006,.026,d-.006,.001,y,0)
    for (const s of [-1,1]) box(jacket,w,.002,d,0,y+s*.014,0)
    box(jacket,.004,.028,d,-w/2+.002,y,0,.001)
  }
  join()
}

export function furnish(root, { computer, lamp: light, books: stack, headphones, detail }, desk) {
  const low = detail === 'low'
  const dark = finish('Graphite', 0x191d27, .45, .26)
  const silver = finish('Aluminium', 0x9197a3, .32, .78)
  const glow = finish('Ice', 0xb8edff, .41, 0, { emissive: 0x42c8ee })
  const items = new T.Group()
  items.name = 'DeskItems'
  root.add(items)
  const place = (name, x, z, group = new T.Group()) => {
    group.name = name
    group.position.set(x, desk.y, z)
    items.add(group)
    return group
  }
  if (computer === 'desktop') {
    tower(place('Tower', -.554, -.293), low, dark, silver, glow)
    monitor(place('Monitor', -.11, -.371), low, dark, silver, glow)
    keyboard(place('Keyboard', -.11, -.217), low, dark, silver, glow)
    mouse(place('Mouse', .137, -.217), low, dark, glow)
  }
  if (computer === 'laptop') laptop(place('Laptop', -.11, -.295), low, dark, silver)
  if (light === 'table') place('Lamp', -.98, -.295, lamp({ style: 'table', size: .66, detail }).root)
  if (stack === 'stack') books(place('Books', -.774, -.295), low)
  if (headphones === 'stand') headset(place('Headphones', .694, -.27), low, dark, silver, glow)
  return items
}
