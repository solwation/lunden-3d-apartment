import * as T from 'three'
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js'
import { lamp } from './lamp.js'
import { batch, finish, part, pixels, sweep } from './loft-parts.js'

function display(aspect) {
  // Close up the same view has soft edges, haze between its ridges and a round sun.
  if (aspect) {
    const h = 384, w = Math.round(h * aspect / 4) * 4, over = (a, b, t) => a.map((c, i) => c + (b[i] - c) * t), edge = d => Math.min(1, Math.max(0, .5 - d * h))
    const ridge = (u, k) => .05 * Math.sin(16 * u + 2 * k) + .024 * Math.sin(47 * u + k) + .009 * Math.sin(113 * u + 5 * k) + .004 * Math.sin(271 * u)
    const map = pixels(w, h, (u, v) => {
      const glow = Math.exp(-(((v - .42) / .25) ** 2)), sun = Math.hypot((u - .64) * aspect, v - .56)
      let c = [44 + 211 * glow, 78 + 76 * glow, 166 - 46 * glow]
      c = over(c, [255, 214, 150], .5 * Math.exp(-((sun / .2) ** 2)))
      c = over(c, [255, 236, 186], edge(sun - .075))
      for (const [base, slope, k, near, far] of [[.5, -.1, 3, [126, 92, 140], [214, 130, 132]], [.43, -.2, 0, [60, 54, 108], [110, 78, 132]], [.12, .2, 1, [14, 22, 46], [34, 42, 78]]]) {
        const top = base + slope * u + ridge(u, k)
        c = over(c, over(near, far, Math.min(1, Math.max(0, 1 - 5 * (top - v)))), edge(v - top))
      }
      return c
    })
    return finish('Display', 0x333333, .22, 0, { map, emissive: 0xffffff, emissiveMap: map })
  }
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

// The widths of the caps in each row, in units of one letter. Every row is 15 wide.
const LETTERS = n => Array(n).fill(1)
const ROWS = [[...LETTERS(13), 2], [1.5, ...LETTERS(12), 1.5], [1.75, ...LETTERS(11), 2.25], [2.25, ...LETTERS(10), 2.75], [1.25, 1.25, 1.25, 6.25, 1.25, 1.25, 1.25, 1.25]]

// Caps with sloping sides. A board of 19 has a block of four to the right of the letters.
function fineKeys(add, caps, w, h, z, columns, tall) {
  const pitch = w / columns
  for (const [row, widths] of ROWS.entries()) {
    let left = -w / 2
    for (const units of [...widths, ...LETTERS(Math.max(0, columns - 15))]) {
      const wide = units * pitch - .0018, cap = new T.BoxGeometry(wide, tall, .0162), { position: p } = cap.attributes
      const slope = Math.min(.0022, .45 * tall)
      for (let i = 0; i < p.count; i++) if (p.getY(i) > 0) p.setXYZ(i, p.getX(i) - Math.sign(p.getX(i)) * slope, p.getY(i), p.getZ(i) * (1 - slope / .0081) - .2 * slope)
      cap.computeVertexNormals()
      add(caps, cap.translate(left + units * pitch / 2, h, z + .018 * row))
      left += units * pitch
    }
  }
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

// A lead from a device to a socket. It hangs down behind the worktop, which has a ledge of its frame there.
function cable(group, dark, points, { plug } = {}) {
  const line = new T.CatmullRomCurve3(points.map(p => new T.Vector3(...p)), false, 'centripetal')
  const pieces = [new T.TubeGeometry(line, 20 * points.length, .0025, 6)]
  if (plug) {
    const [x, y, z] = plug
    pieces.push(sweep(.037, .037, .018, [[0, 0], [0, .014], [.003, .018], [.0085, .021], [.0095, .034], [.012, .036]]).translate(x, y, z))
  }
  part(group, 'Cable', mergeGeometries(pieces), dark)
}

// From the ledge up over the edge and into a socket of the power strip.
const SOCKET = { y: .0099, z: -.396, ledge: -.449 }
function leadTo(group, dark, start, x, drop) {
  const { x: gx, z: gz } = group.position, back = SOCKET.ledge - gz, to = x - gx, [sx, sy, sz] = start
  cable(group, dark, [start, [sx, Math.min(sy, .03), back + .006], [sx + .004, .002, back], [sx + .03, drop, back],
    [sx + .25 * (to - sx), drop, back - .0002], [sx + .7 * (to - sx), drop, back + .0002], [to - .03, drop, back], [to - .004, .006, back - .001],
    [to, .05, back + .02], [to, .058, SOCKET.z - gz - .008], [to, .044, SOCKET.z - gz]], { plug: [to, SOCKET.y, SOCKET.z - gz] })
}

// A slim case with rounded corners in the XY plane, its glass side toward +Z at depth / 2.
function screenCase(add, transform, dark, w, h, depth, rim, { along = 1, bulge = .004, screen = display(w / h) } = {}) {
  const f = depth / 2, r = .009
  const shell = sweep(w, h, r, [
    [.06, -f - bulge], [.03, -f - .8 * bulge], [.004, -f], [.0012, -f + .0014], [0, -f + .004], [0, f - .0016], [.0006, f - .0005], [.0016, f], [.0016, f],
    [rim, f], [rim, f], [rim, f - .003],
  ], { along, corner: 4, caps: [true, false] })
  add(dark, transform(shell.rotateX(Math.PI / 2)))
  add(screen, transform(new T.PlaneGeometry(w - 2 * rim, h - 2 * rim, along).translate(0, 0, f - .0011)))
}

function laptop(group, low, dark, silver) {
  const { add, box, rod, join } = batch(group, low)
  const tilt = g => g.translate(0,.103,0).rotateX(-.21).translate(0,.015,-.08)
  if (low) {
    box(silver, .322, .014, .215, 0, .007, .023, .005)
    box(dark, .094, .001, .057, 0, .0145, .08, .003)
    keys(box, dark, .296, .016, -.058)
    rod(dark, .006, [-.134,.015,-.08], [.134,.015,-.08])
    tilt(box(silver, .322, .206, .004, 0, 0, -.003, .002))
    panel(add, tilt, dark, .32, .204, .01, .01)
    return join()
  }
  // A thin base on rubber feet, with the keys in a shallow tray and a touch pad in its palm rest.
  add(silver, sweep(.322, .215, .011, [[.012, .0015], [.003, .0025], [.0006, .0055], [0, .009], [0, .0125], [.0008, .0137], [.002, .014]]).translate(0, 0, .023))
  for (const x of [-.13, .13]) for (const z of [-.06, .106]) add(dark, new T.CylinderGeometry(.007, .006, .002, 16).translate(x, .001, z))
  add(dark, sweep(.302, .093, .004, [[0, .0135], [.0004, .0146]]).translate(0, 0, -.022))
  fineKeys(add, dark, .298, .0154, -.058, 15, .0022)
  add(silver, sweep(.106, .062, .004, [[0, .0135], [.0005, .0147]]).translate(0, 0, .086))
  for (const s of [-1, 1]) for (const [y, z] of [[.0072, -.05], [.0072, -.03]]) box(dark, .001, .0035, s < 0 ? .009 : .012, s * .1608, y, z)
  rod(dark, .0052, [-.134,.015,-.08], [.134,.015,-.08])
  for (const s of [-1, 1]) rod(silver, .0054, [s * .1345, .015, -.08], [s * .1375, .015, -.08])
  // Aluminium behind, black glass round the picture, and the eye of a camera.
  tilt(add(silver, sweep(.322, .206, .009, [[.03, -.005], [.003, -.005], [.0008, -.0042], [0, -.003], [0, .0012], [.0008, .002]], { corner: 4 }).rotateX(Math.PI / 2)))
  screenCase(add, tilt, dark, .319, .203, .0076, .007, { bulge: 0 })
  tilt(add(silver, new T.CircleGeometry(.0013, 12).translate(0, .0985, .00385)))
  join()
  leadTo(group, dark, [-.1608, .0072, -.066], .42, -.0163)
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
  if (low) {
    const n = 12
    add(dark, bend(new T.BoxGeometry(.675, .293, .015, n).translate(0,0,-.003)))
    panel(add, bend, dark, .675, .293, .021, .011, n)
    box(silver, .18, .012, .089, 0,.006,-.013,.005)
    box(dark, .034, .284, .028, 0,.153,-.047,.004)
    box(dark, .048, .042, .025, 0,.281,-.027)
    box(glow, .051, .002, .002, 0,.144,.002)
    return join()
  }
  screenCase(add, bend, dark, .675, .293, .021, .009, { along: 40, bulge: .007 })
  // A chin below the picture holds the light. The foot is one plate with a turned edge.
  box(glow, .012, .0012, .0012, 0, .1444, .0005)
  add(silver, sweep(.21, .096, .016, [[.004, 0], [.0006, .0012], [0, .003], [0, .0056], [.0012, .0074], [.004, .008]]).translate(0, 0, -.0125))
  add(dark, sweep(.036, .018, .0088, [[-.006, .008], [-.002, .0095], [0, .014], [0, .3], [.002, .303], [.006, .304]], { corner: 6 }).translate(0, 0, -.046))
  add(dark, sweep(.07, .07, .008, [[.002, -.045], [0, -.043], [0, -.02]], { corner: 4 }).rotateX(Math.PI / 2).translate(0, .281, 0))
  for (const y of [.2, .1]) box(silver, .037, .003, .0186, 0, y, -.046, .001)
  join()
  leadTo(group, dark, [.05, .225, -.02], .42, -.0163)
}

export function tower(group, low, dark, silver, glow) {
  const { box, rod, add, join } = batch(group, low)
  const slot = finish('Slot', 0x08090c, .9)
  const glass = finish('Smoke', 0x35455c, .15, .16, { transparent: true, opacity: .44, depthWrite: false })
  for (const x of [-.065,.065]) for (const z of [-.1,.1]) box(dark, .025,.014,.026,x,.007,z, low ? 0 : .003)
  if (low) {
    box(dark, .18,.35,.219, 0,.189,-.017,.006)
  } else {
    // Side panels hang on the body with a narrow gap around them, held by thumbscrews behind.
    add(dark, sweep(.1764, .219, .006, [[.003, .0125], [0, .0155], [0, .3595], [.0012, .3628], [.004, .364]]).translate(0, 0, -.017))
    for (const s of [-1, 1]) {
      add(dark, sweep(.212, .334, .004, [[0, .0868], [0, .0892], [.0006, .0898], [.0016, .09]], { corner: 3 }).rotateX(-Math.PI / 2).rotateY(Math.PI / 2).scale(s, 1, 1).translate(0, .1875, -.0185))
      for (const y of [.05, .325]) {
        const head = new T.CylinderGeometry(.005, .005, .004, 12)
        add(silver, head.rotateX(Math.PI / 2).translate(s * .082, y, -.1245))
      }
      for (let i = 0; i < 9; i++) box(slot, .0006, .003, .058, s * .0901, .075 + i * .0075, .035)
    }
  }
  box(dark, .18,.022,.039, 0,.353,.108,.003)
  box(glass, .18,.328,.004, 0,.178,.125)
  for (const x of [-.086,.086]) box(dark,.008,.328,.031,x,.178,.108)
  for (const y of [.071,.178,.285]) {
    const ring = new T.TorusGeometry(.045,.004,low ? 4 : 7,low ? 14 : 28)
    add(glow, ring.translate(0,y,.113))
    rod(silver,.011,[0,y,.094],[0,y,.116])
    if (!low) for (let i=0; i<9; i++) {
      // Each blade is a curved, twisted sheet.
      const blade = new T.BoxGeometry(.019, .031, .0011, 2, 4, 1), { position: p } = blade.attributes
      for (let k = 0; k < p.count; k++) {
        const r = p.getY(k) + .0265, turn = .75 - 11 * (r - .011), x = p.getX(k)
        p.setXYZ(k, x * Math.cos(turn) + 9 * (r - .011) ** 2, r, p.getZ(k) + x * Math.sin(turn) + 30 * x * x)
      }
      blade.computeVertexNormals()
      add(silver, blade.rotateZ(i*2*Math.PI/9).translate(0,y,.1005))
    }
  }
  box(glow,.018,.004,.002,.062,.354,.128)
  for (const x of [-.065,-.044]) box(silver,.013,.005,.002,x,.354,.128)
  if (!low) for(let i=0; i<12; i++) box(slot,.004,.0006,.12,(i-5.5)*.009,.3641,-.02)
  join()
}

export function headset(group, low, dark, silver, glow) {
  const { add, box, rod, join } = batch(group, low), soft = finish('Cushion', 0x121318, .78)
  if (!low) {
    add(dark, sweep(.14, .109, .02, [[.003, 0], [0, .002], [0, .009], [.0015, .0112], [.005, .012]], { corner: 8 }))
    rod(silver,.006,[0,.012,-.037],[0,.247,-.037])
    add(dark, sweep(.052, .076, .012, [[.004, .238], [0, .242], [0, .25], [.003, .2535], [.01, .254]], { corner: 6 }).translate(0, 0, -.01))
    // A sprung band with a soft pad below, and cups on forks with stuffed cushions.
    const band = (r, tube, wide, arc, turn) => new T.TorusGeometry(r, tube, 8, 36, arc).rotateZ(turn).scale(1, 1, wide)
    add(silver, band(.087, .0022, 5, Math.PI, 0).translate(0, .18, 0))
    add(dark, band(.0805, .0052, 2.4, 2.1, .52).translate(0, .18, 0))
    const turned = (points, s) => new T.LatheGeometry(points.map(([r, x]) => new T.Vector2(r, x)), 28).rotateZ(-Math.PI / 2).scale(s, 1, 1).translate(0, .118, 0)
    const facing = (g, s) => s > 0 ? g : g.setIndex([...g.index.array].reverse())
    for (const s of [-1,1]) {
      rod(silver,.0042,[s*.087,.15,0],[s*.087,.182,0])
      box(dark,.008,.02,.022,s*.0872,.178,0,.003)
      const cup = turned([[.036, .066], [.043, .069], [.0452, .076], [.0445, .086], [.039, .0935], [.03, .0955], [1e-4, .0955]], s)
      const pad = turned([[.021, .068], [.0225, .056], [.029, .0505], [.038, .051], [.0445, .058], [.0435, .067], [.036, .0695]], s)
      add(dark, facing(cup, s))
      add(soft, facing(pad, s))
      add(dark, facing(turned([[1e-4, .062], [.023, .062]], s), s))
      const ring = new T.TorusGeometry(.033,.0016,6,36)
      add(glow, ring.rotateY(Math.PI/2).translate(s*.0952,.118,0))
    }
    return join()
  }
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
  const { add, box, join } = batch(group, low), wide = .319*columns/15
  if (!low) {
    add(dark, sweep(wide + .016, .117, .008, [[.003, 0], [.0004, .002], [0, .004], [0, .0112], [.001, .0132], [.0035, .014]]))
    box(glow,wide-.009,.002,.0012,0,.0065,.0585)
    fineKeys(add, silver, wide, .0166, -.036, columns, .0066)
    return join()
  }
  box(dark,wide+.016,.014,.117,0,.007,0,.005)
  box(glow,wide-.009,.002,.002,0,.006,.059)
  keys(box, silver, wide, .016, -.036, columns)
  join()
}

export function mouse(group, low, dark, glow) {
  const { add, box, join } = batch(group, low)
  if (low) {
    add(dark, new T.SphereGeometry(1, 8, 6, 0, 2*Math.PI, 0, Math.PI/2).scale(.033,.034,.054))
    box(glow,.005,.006,.019,0,.032,-.011,.002)
    return join()
  }
  // A palm-shaped shell, highest behind the middle, with a groove between its two buttons.
  const dome = new T.SphereGeometry(1, 48, 22, 0, 2 * Math.PI, 0, Math.PI / 2)
  // One point at the top and along the seam of the sphere, so that it is smooth there too.
  dome.deleteAttribute('normal')
  dome.attributes.uv.array.fill(0)
  const shell = mergeVertices(dome, 1e-5), { position: p } = shell.attributes
  for (let i = 0; i < p.count; i++) {
    const sx = p.getX(i), sy = p.getY(i), sz = p.getZ(i), r = Math.hypot(sx, sz), square = r ? (Math.abs(sx / r) ** 2.8 + Math.abs(sz / r) ** 2.8) ** (-1 / 2.8) : 1
    const x = sx * square, z = sz * square, rise = Math.max(0, 1 - r ** 3.2) ** .62 || 0
    const groove = .0011 * Math.exp(-((x / .035) ** 2)) * (z < .05 ? 1 : 0) + .0011 * Math.exp(-(((z - .05) / .035) ** 2)) * (r < .97 ? 1 : 0)
    p.setXYZ(i, .032 * x * (1 - .1 * Math.exp(-(((z - .1) / .5) ** 2))), rise * (.036 - .011 * (z - .25) ** 2 - .009 * Math.max(0, -z)) - groove * rise + .0006 * sy, .0535 * z)
  }
  shell.computeVertexNormals()
  add(dark, shell)
  add(dark, new T.CylinderGeometry(.0085, .0085, .0058, 28).rotateZ(Math.PI / 2).translate(0, .0236, -.026))
  for (const x of [-.0031, .0031]) add(glow, new T.TorusGeometry(.0083, .0005, 5, 28).rotateY(Math.PI / 2).translate(x, .0236, -.026))
  join()
}

function books(group, low) {
  const made = batch(group, low), pieces = [], { box, join } = made
  const add = (material, g) => { pieces.push(g); return made.add(material, g) }
  // Lines of single leaves, seen on the three cut sides.
  const lines = low ? null : pixels(4, 128, (u, v) => Array(3).fill(222 + 33 * Math.abs(Math.sin(v * 977) * Math.sin(v * 311))))
  const paper = finish('Pages', 0xe9dcc1, .84, 0, lines ? { map: lines } : {}), band = finish('Band', 0xc9a24e, .42, .7)
  for (const [i, color] of [0x964934, 0x385968, 0xc98d58].entries()) {
    const jacket = finish('Cover'+i, color, .64)
    const w = .186-i*.014, d = .224-i*.009, y = .015+i*.03
    if (!low) {
      // Leaves between boards, a hollow fore edge and a round back with two raised bands.
      const leaves = new T.BoxGeometry(w - .007, .0262, d - .008, 4, 6, 1), { position: p, uv, normal: n } = leaves.attributes
      for (let k = 0; k < p.count; k++) {
        if (!n.getY(k)) uv.setXY(k, .5, .5 + p.getY(k) / .0262 * .98)
        else uv.setXY(k, .5, .5)
        if (p.getX(k) > w / 2 - .004) p.setX(k, p.getX(k) - .003 * (1 - (p.getY(k) / .0131) ** 2))
      }
      leaves.computeVertexNormals()
      add(paper, leaves.translate(.0005, y, 0))
      const turn = [0, -.008, .006][i]
      for (const s of [-1, 1]) add(jacket, sweep(w, d, .0025, [[.0006, -.00115], [0, -.0005], [0, .0005], [.0006, .00115]], { corner: 2 }).translate(0, y + s * .01385, 0))
      const back = (r, z0, z1) => new T.CylinderGeometry(r, r, z1 - z0, 14, 1, false, Math.PI, Math.PI).scale(.42, 1, 1).rotateX(Math.PI / 2).translate(-w / 2 + .0064, y, (z0 + z1) / 2)
      add(jacket, back(.015, -d / 2, d / 2))
      for (const z of [-.3, .3]) add(band, back(.0153, z * d - .002, z * d + .002))
      for (const g of pieces.splice(0)) g.rotateY(turn)
      continue
    }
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
