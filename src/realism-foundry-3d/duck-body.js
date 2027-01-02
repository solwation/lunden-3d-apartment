import { never } from './steps.js'

// The shape of a duck and what moves it, in plain numbers: centimetres, feet on y = 0, facing +Z. Nothing here needs Three.js.
// One closed shell runs along the spine from the tail to the bill. Everything else is fixed to it.
const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x
const ease = (x, a, b) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }
const mix = (a, b, t) => a + (b - a)*t

/** Along the spine: z, y, tilt of the cross section in degrees, half width, height above and below. */
const mallard = [
  [-20.5, 15.2, -2, 2.6, .55, .7], [-18.2, 14.9, -3, 4.0, 1.7, 2.0], [-14.5, 14.5, -4, 6.0, 3.5, 4.1], [-9.5, 14.0, -2, 7.7, 5.1, 6.0], [-4, 13.9, 2, 8.6, 5.9, 6.9],
  [2, 14.4, 7, 8.5, 5.9, 7.0], [6.8, 15.6, 18, 7.6, 5.4, 6.7], [10.1, 18.0, 41, 6.0, 4.7, 5.5], [11.8, 21.3, 68, 4.3, 3.7, 4.1], [12.3, 24.6, 86, 3.1, 3.0, 3.1],
  [12.5, 27.3, 86, 2.7, 2.75, 2.7], [13.2, 29.7, 66, 2.85, 2.9, 2.65], [14.9, 31.5, 32, 3.05, 2.75, 2.8], [17, 31.9, 8, 2.8, 2.4, 2.6], [18.8, 31.5, -4, 2.15, 1.75, 1.85], [20.1, 31.1, -8, 1.5, 1.1, 1.2]]
const downy = [
  [-6.9, 6.9, 8, .5, .35, .4], [-6.0, 6.8, 6, 1.35, 1.0, 1.1], [-4.6, 6.6, 4, 2.3, 1.9, 1.9], [-2.9, 6.5, 2, 3.0, 2.6, 2.6], [-1, 6.5, 4, 3.3, 2.85, 2.9],
  [1, 6.7, 10, 3.2, 2.75, 2.9], [2.6, 7.3, 24, 2.85, 2.4, 2.7], [3.7, 8.5, 46, 2.35, 2.1, 2.25], [4.1, 9.7, 68, 1.95, 1.85, 1.85], [4.2, 10.7, 78, 1.8, 1.75, 1.7],
  [4.3, 11.6, 76, 1.8, 1.8, 1.65], [4.6, 12.5, 58, 1.9, 1.85, 1.65], [5.3, 13.2, 32, 1.95, 1.8, 1.7], [6.3, 13.4, 10, 1.75, 1.5, 1.5], [7.2, 13.15, -4, 1.3, 1.05, 1.1], [7.85, 12.95, -10, .85, .65, .7]]

/** Each bird: its spine, and where the other parts sit. Rows are places along the spine, and turns go from the back (0) to the belly (1). */
export const birds = {
  drake: { rows: mallard, eye: { row: 13.05, turn: .375, r: .56 }, bill: { long: 5.5, wide: 1.36, high: 1.35 }, hip: [4.1, 10.6, -1.2], heel: [4.5, 5.1, -3.5], toe: [4.7, .75, .6], foot: 6.2, shank: .42, tail: { long: 8.2, wide: 4.6 }, curls: 1, wings: true, withers: 20 },
  hen: { rows: mallard.map(([z, y, tilt, w, up, down], i) => [z*.94, y, tilt, w*(i < 8 ? .96 : .95), up*.95, down*.96]), eye: { row: 13.05, turn: .375, r: .54 }, bill: { long: 5.1, wide: 1.3, high: 1.28 }, hip: [3.9, 10.6, -1.1], heel: [4.3, 5.1, -3.4], toe: [4.5, .75, .5], foot: 5.9, shank: .4, tail: { long: 7.4, wide: 4.4 }, curls: 0, wings: true, withers: 20 },
  duckling: { rows: downy, eye: { row: 12.9, turn: .38, r: .36 }, bill: { long: 1.9, wide: .62, high: .58 }, hip: [1.55, 5.1, -.4], heel: [1.7, 2.7, -1.3], toe: [1.8, .35, .3], foot: 2.7, shank: .2, tail: { long: 1.5, wide: .8 }, curls: 0, wings: false, withers: 8.5 }
}
export const details = { full: { along: 78, round: 36, wing: 30, bill: [14, 16], leg: 10 }, light: { along: 26, round: 14, wing: 14, bill: [6, 8], leg: 5 } }
const SIDES = ['Left', 'Right'], LIMBS = ['Lid', 'Wing', 'Arm', 'Forearm', 'Hand', 'Thigh', 'Shin', 'Foot']
/** The bones in the order of the rig, whatever the bird. Left is +X. */
export const jointNames = ['Hips', 'Tail', 'Neck1', 'Neck2', 'Neck3', 'Head', 'Jaw', ...SIDES.flatMap(side => LIMBS.map(name => name + side))]
export const parentOf = { Tail: 'Hips', Neck1: 'Hips', Neck2: 'Neck1', Neck3: 'Neck2', Head: 'Neck3', Jaw: 'Head', ...Object.fromEntries(SIDES.flatMap(s => [['Lid', 'Head'], ['Wing', 'Hips'], ['Arm', 'Hips'], ['Forearm', 'Arm'], ['Hand', 'Forearm'], ['Thigh', 'Hips'], ['Shin', 'Thigh'], ['Foot', 'Shin']].map(([a, b]) => [a + s, LIMBS.includes(b) ? b + s : b]))) }

/** Where each picture lies in the texture: u, v, width and height, in shares. */
export const islands = { body: [0, 0, 1, .5], folded: [0, .505, 1, .17], top: [0, .68, .5, .195], under: [.5, .68, .5, .195], tail: [0, .88, .2, .12], bill: [.22, .88, .2, .12], foot: [.44, .88, .12, .12], eye: [.58, .88, .05, .12], curl: [.65, .88, .05, .12], lid: [.72, .88, .05, .12] }
const inside = (name, u, v) => { const [x, y, w, h] = islands[name], e = .0025; return [x + e + clamp(u)*(w - 2*e), y + e + clamp(v)*(h - 2*e)] }

/** The smooth spine: at(row) gives the centre and section there, on(row, turn, out) a place on the skin and share(row) its length along it. */
export function spineOf(bird) {
  const { rows } = birds[bird], last = rows.length - 1
  const at = row => {
    const i = Math.min(last - 1, Math.max(0, Math.floor(row))), t = clamp(row - i), [a, b, c, d] = [rows[Math.max(0, i - 1)], rows[i], rows[i + 1], rows[Math.min(last, i + 2)]]
    const [z, y, tilt, w, up, down] = b.map((v, k) => v + t/2*(c[k] - a[k] + t*(2*a[k] - 5*v + 4*c[k] - d[k] + t*(3*(v - c[k]) + d[k] - a[k]))))
    return { z, y, tilt: tilt*Math.PI/180, w, up, down }
  }
  const on = (row, turn, out = 0) => {
    const s = at(row), a = turn*Math.PI, c = Math.cos(a), x = Math.sin(a), h = (c > 0 ? s.up : s.down)
    // A little fuller than an ellipse, like feathers over flesh.
    const k = 1 + .05*Math.sin(2*a)**2, n = h*c*k, across = s.w*x*k, l = Math.hypot(c/h, x/s.w) || 1
    const nn = n + out*c/h/l, xx = across + out*x/s.w/l
    return [xx, s.y + nn*Math.cos(s.tilt), s.z - nn*Math.sin(s.tilt)]
  }
  const fine = 12, lengths = [0]
  for (let i = 1; i <= last*fine; i++) { const a = at((i - 1)/fine), b = at(i/fine); lengths.push(lengths[i - 1] + Math.hypot(b.z - a.z, b.y - a.y)) }
  const share = row => { const x = clamp(row, 0, last)*fine, i = Math.min(lengths.length - 2, Math.floor(x)); return mix(lengths[i], lengths[i + 1], x - i)/lengths.at(-1) }
  const rowAt = part => { let i = 0; while (i < lengths.length - 2 && lengths[i + 1] < part*lengths.at(-1)) i++; const a = lengths[i], b = lengths[i + 1]; return (i + clamp((part*lengths.at(-1) - a)/(b - a)))/fine }
  return { at, on, share, rowAt, last, long: lengths.at(-1) }
}

/** The bones of a standing bird, in centimetres. */
export function restOf(bird) {
  const b = birds[bird], spine = spineOf(bird), point = row => { const p = spine.at(row); return [0, p.y, p.z] }, k = b.withers/20, out = {
    Hips: [0, spine.at(4).y, spine.at(4).z], Tail: point(1.3), Neck1: point(7.1), Neck2: point(9), Neck3: point(10.6), Head: point(12)
  }
  const face = spine.at(spine.last)
  out.Jaw = [0, face.y - .45*b.bill.high, face.z - 1.1*k]
  SIDES.forEach((side, i) => {
    const s = i ? -1 : 1, flip = ([x, y, z]) => [s*x, y, z]
    out['Lid' + side] = flip(spine.on(b.eye.row, b.eye.turn, -.5*b.eye.r))
    out['Wing' + side] = flip(spine.on(6.4, .3))
    out['Arm' + side] = flip([5.4*k, 17.2*k, 6.4*k])
    out['Forearm' + side] = flip([16.4*k, 17.6*k, 3.2*k])
    out['Hand' + side] = flip([27.5*k, 17.6*k, 7.4*k])
    out['Thigh' + side] = flip(b.hip); out['Shin' + side] = flip(b.heel); out['Foot' + side] = flip(b.toe)
  })
  return out
}

/** Collects vertices with their bones, so that the whole bird is one mesh. */
class Shell {
  position = []; uv = []; joints = []; weights = []; index = []; parts = []
  get count() { return this.position.length/3 }
  add([x, y, z], uv, held) {
    this.position.push(x, y, z); this.uv.push(...uv)
    const list = held.filter(h => h[1] > .004).sort((a, b) => b[1] - a[1]).slice(0, 4), total = list.reduce((s, h) => s + h[1], 0)
    for (let k = 0; k < 4; k++) { this.joints.push(list[k] ? jointNames.indexOf(list[k][0]) : 0); this.weights.push(list[k] ? list[k][1]/total : 0) }
    return this.count - 1
  }
  /** Turns the triangles from `first` on, all or none. */
  face(first, out) {
    const { position: p, index } = this, middle = [0, 0, 0], count = index.length - first
    for (let i = first; i < index.length; i++) for (let k = 0; k < 3; k++) middle[k] += p[3*index[i] + k]/count
    let much = 0
    for (let i = first; i < index.length; i += 3) {
      const [a, b, c] = [3*index[i], 3*index[i + 1], 3*index[i + 2]], u = [0, 1, 2].map(k => p[b + k] - p[a + k]), v = [0, 1, 2].map(k => p[c + k] - p[a + k]), n = [u[1]*v[2] - u[2]*v[1], u[2]*v[0] - u[0]*v[2], u[0]*v[1] - u[1]*v[0]]
      for (let k = 0; k < 3; k++) much += n[k]*(out ? out[k] : p[a + k] - middle[k])
    }
    if (much < 0) for (let i = first; i < index.length; i += 3) [index[i + 1], index[i + 2]] = [index[i + 2], index[i + 1]]
  }
  /** A net of rows × columns. `round` closes each row. Its faces look away from its middle, or toward `out` when that is given. */
  net(rows, columns, vertex, { round = false, out } = {}) {
    const from = this.count, first = this.index.length, wide = round ? columns : columns + 1
    for (let i = 0; i <= rows; i++) for (let j = 0; j < wide; j++) this.add(...vertex(i/rows, j/columns))
    for (let i = 0; i < rows; i++) for (let j = 0; j < columns; j++) { const a = from + i*wide + j, b = from + i*wide + (j + 1) % wide; this.index.push(a, b, b + wide, a, b + wide, a + wide) }
    this.face(first, out)
    return from
  }
  part(name, build) { const from = this.index.length; build(); this.parts.push({ name, start: from, count: this.index.length - from }) }
}

/** Which bones carry the spine at a row. */
const SPINE = [['Tail', .9], ['Hips', 2.2], ['Hips', 6.6], ['Neck1', 8], ['Neck2', 9.8], ['Neck3', 11.1], ['Head', 12.3]]
function carry(row) {
  let i = 0
  while (i < SPINE.length - 1 && row > SPINE[i + 1][1]) i++
  if (row <= SPINE[0][1] || i === SPINE.length - 1) return [[SPINE[i][0], 1]]
  const t = ease(row, SPINE[i][1], SPINE[i + 1][1])
  return SPINE[i][0] === SPINE[i + 1][0] ? [[SPINE[i][0], 1]] : [[SPINE[i][0], 1 - t], [SPINE[i + 1][0], t]]
}

/** The folded wing lies over the side: a (0 shoulder, 1 tip) and b (0 back edge, 1 lower edge) to a row and turn of the spine. */
const FOLD = [[7.25, .30, .02, 0], [6.9, .33, .1, .25], [6.1, .345, .165, .55], [5, .335, .2, .72], [4, .3, .2, .78], [3, .25, .175, .8], [2.1, .2, .13, .85], [1.35, .16, .085, 1.0], [.7, .14, .045, 1.05]]
function foldAt(a) {
  const x = a*(FOLD.length - 1), i = Math.min(FOLD.length - 2, Math.floor(x)), t = x - i, s = t*t*(3 - 2*t)
  return FOLD[i].map((v, k) => mix(v, FOLD[i + 1][k], k ? s : t))
}
/** The open wing seen from above, along the span: leading and trailing edge. */
const LEAD = [[5, 8.2], [12, 7.2], [20, 7.4], [28, 9.8], [34, 8.6], [40, 5.6], [45, .8], [47.5, -4]], TRAIL = [[5, -6.5], [14, -7.5], [26, -7], [30, -8.6], [36, -9.4], [41, -9], [45, -7.6], [47.5, -5]]
const along = (table, x) => { let i = 0; while (i < table.length - 2 && x > table[i + 1][0]) i++; const [a, b] = [table[i], table[i + 1]]; return mix(a[1], b[1], clamp((x - a[0])/(b[0] - a[0]))) }
const SPAN = [5, 47.5]

/** The whole bird: { bird, detail, position, normal, tangent, uv, index, joints, weights, parts, rest } in typed arrays and centimetres, so a worker can hand it over. */
export function* duckShapeSteps({ bird, detail = 'full' }, spent = never) {
  if (!Object.hasOwn(birds, bird)) throw RangeError('Unknown bird: ' + bird)
  if (!Object.hasOwn(details, detail)) throw RangeError('Unknown detail: ' + detail)
  const b = birds[bird], D = details[detail], spine = spineOf(bird), rest = restOf(bird), k = b.withers/20, s = new Shell(), { last } = spine
  s.part('Body', () => {
    s.net(D.along, D.round, (i, j) => { const row = spine.rowAt(i), turn = j*2, half = turn <= 1 ? turn : 2 - turn, p = spine.on(row, half); return [[turn <= 1 ? p[0] : -p[0], p[1], p[2]], inside('body', i, half), carry(row)] }, { round: true })
    for (const row of [0, last]) {
      const c = spine.at(row), middle = s.add([0, c.y, c.z], inside('body', row/last, .5), carry(row)), from = row ? D.along*D.round : 0, first = s.index.length
      for (let j = 0; j < D.round; j++) s.index.push(middle, from + j, from + (j + 1) % D.round)
      s.face(first, [0, 0, row ? 1 : -1])
    }
  })
  if (spent()) yield
  // The tail: a fan of stiff feathers, a little cupped.
  s.part('Tail', () => {
    const { z, y } = spine.at(.9), n = detail === 'full' ? 16 : 8, { long, wide } = b.tail
    for (const side of [1, -1]) s.net(n === 16 ? 5 : 3, n, (i, j) => {
      const q = 2*j - 1, notch = b.wings ? .05*Math.abs(Math.sin(j*Math.PI*8)) : 0, l = long*i*(1 - .3*q*q - notch*i), w = mix(.62, 1, i)*wide*q
      return [[w, y + .25*k - .05*l - .13*w*w/wide + side*.06*k*(1 - i), z - .6*k - l], inside('tail', j, side > 0 ? i*.5 : .5 + i*.5), [['Tail', 1]]]
    }, { out: [0, side, 0] })
  })
  if (b.curls) s.part('Curls', () => {
    const { z, y } = spine.at(1), n = detail === 'full' ? 9 : 5
    for (const [x, turn, size] of [[-.55, -.35, 1], [.5, .3, .92], [0, .05, 1.12]]) for (const side of [1, -1]) s.net(n, 1, (i, across) => {
      const j = side > 0 ? across : 1 - across, a = 4.1*i, r = 1.35*size*(1 - .35*i), w = (j - .5)*.95*(1 - .6*i*i), up = y + 1.1 + r*(1 - Math.cos(a)), back = z - 1.4 - 1.6*i - r*Math.sin(a)
      return [[x + w*Math.cos(turn) + turn*2.2*i, up, back + w*Math.sin(turn)], inside('curl', j, i), [['Tail', 1]]]
    }, { out: [0, 0, side] })
  })
  if (spent()) yield
  SIDES.forEach((side, n) => {
    const sign = n ? -1 : 1, flip = ([x, y, z]) => [sign*x, y, z]
    s.part('Folded wing ' + side.toLowerCase(), () => s.net(D.wing, detail === 'full' ? 10 : 5, (i, j) => {
      const [row, turn, half, lift] = foldAt(i), q = 2*j - 1, edge = 1 - Math.abs(q)**3
      const p = spine.on(row, clamp(turn + q*half, .01), (lift*(b.wings ? 1 : .55)*edge + (i > .8 ? .35*(i - .8)/.2 : 0) - .12)*k*(i > .985 ? .8 : 1))
      return [flip(p), inside('folded', i, j), [['Wing' + side, 1]]]
    }, { out: [sign, .4, 0] }))
    if (b.wings) for (const face of [1, -1]) s.part((face > 0 ? 'Wing top ' : 'Wing under ') + side.toLowerCase(), () => {
      const feathers = detail === 'full' ? 22 : 11, columns = 2*feathers, rows = detail === 'full' ? 7 : 4
      s.net(rows, columns, (i, j) => {
        const x = mix(...SPAN, j), tip = ease(x, 29, 46), lead = along(LEAD, x), trail = along(TRAIL, x), notch = Math.round(j*columns) % 2 ? 0 : mix(.035, .3, tip)*ease(i, .5, 1)
        // Feathers near the tip point outwards, so the gaps between them do too.
        const z = mix(lead, trail, i*(1 - notch)), chord = lead - trail, arch = .07*chord*Math.sin(Math.PI*Math.min(1, i*1.25)**.7)*(1 - .6*tip), thick = .055*chord*(1 - i)**1.2*Math.sqrt(Math.min(1, 9*i))*(1 - tip)
        const elbow = ease(x, 14.5, 18.5), wrist = ease(x, 25.5, 30)
        return [flip([x*k + tip*i*(j < .999 ? 1.6 : 0)*k, (17.4 + arch + face*(thick + .02) - 1.2*Math.max(0, i - .6)*(1 - tip))*k, z*k]), inside(face > 0 ? 'top' : 'under', j, i), [['Arm' + side, 1 - elbow], ['Forearm' + side, elbow*(1 - wrist)], ['Hand' + side, wrist]]]
      }, { out: [0, face, 0] })
    })
    // The eye, and a lid that turns down over it.
    const e = spine.on(b.eye.row, b.eye.turn, -.5*b.eye.r), m = detail === 'full' ? 12 : 6
    s.part('Eye ' + side.toLowerCase(), () => s.net(m/2, m, (i, j) => {
      const a = i*Math.PI/2, t = j*2*Math.PI, r = b.eye.r
      return [flip([e[0] + r*Math.cos(a)*.85, e[1] + r*Math.sin(a)*Math.sin(t), e[2] + r*Math.sin(a)*Math.cos(t)]), inside('eye', .5, i), [['Head', 1]]]
    }, { round: true, out: [sign, 0, 0] }))
    s.part('Lid ' + side.toLowerCase(), () => s.net(m, m/2, (i, j) => {
      // A slice of a ball that turns about Z: shut it covers the eye, open it lies inside the brow.
      const a = i*Math.PI, t = (j - .5)*2.3, r = b.eye.r*1.05
      return [flip([e[0] + r*Math.sin(a)*Math.cos(t)*.9, e[1] + r*Math.sin(a)*Math.sin(t), e[2] + r*Math.cos(a)]), inside('lid', .5, j), [['Lid' + side, 1]]]
    }, { out: [sign, 0, 0] }))
    // Leg and webbed foot.
    s.part('Leg ' + side.toLowerCase(), () => {
      const [h, e2, t] = [b.hip, b.heel, b.toe], r = b.shank
      const tube = (from, to, r0, r1, bone, steps, skin) => s.net(steps, D.leg, (i, j) => {
        const a = j*2*Math.PI, c = from.map((v, q) => mix(v, to[q], i)), d = to.map((v, q) => v - from[q]), l = Math.hypot(d[1], d[2]), rr = mix(r0, r1, skin ? i**1.4 : i)*(1 + (skin || steps < 3 ? 0 : .3*Math.cos(Math.PI*i)**8))
        return [flip([c[0] + rr*Math.cos(a), c[1] + rr*Math.sin(a)*d[2]/l, c[2] - rr*Math.sin(a)*d[1]/l]), skin ? inside('body', .36 + .05*i, .86 + .1*Math.cos(a)) : inside('foot', .1 + .2*Math.abs(2*j - 1), i*.9), bone(i)]
      }, { round: true })
      // The thigh has feathers nearly to the heel.
      tube(h, h.map((v, q) => mix(v, e2[q], .97)), 2.1*k, r*1.25, i => [['Thigh' + side, 1 - ease(i, .8, 1)*.4], ['Shin' + side, ease(i, .8, 1)*.4]], detail === 'full' ? 4 : 2, true)
      tube(e2, t, r*1.1, r*.95, i => [['Thigh' + side, .5*(1 - ease(i, 0, .2))], ['Shin' + side, .5 + .5*ease(i, 0, .2) - .5*ease(i, .8, 1)], ['Foot' + side, .5*ease(i, .8, 1)]], detail === 'full' ? 5 : 2)
      // Three toes with a web between them, and a small toe behind.
      const F = b.foot, fan = detail === 'full' ? 12 : 4, out = q => F*(1 - .16*Math.sin(q*Math.PI*2)**2)*(1 - .12*Math.abs(2*q - 1))
      for (const face of [1, -1]) s.net(detail === 'full' ? 4 : 1, fan, (i, j) => {
        const a = (j - .5)*1.12 + .1, l = (i*1.0)*out(j), toe = Math.cos(j*Math.PI*4)*.5 + .5, high = face > 0 ? (toe**4*.2*k + .1*k)*(1 - .5*i) + .32*k*(1 - i)**2 : 0
        return [flip([t[0] + l*Math.sin(a), .05*k + high, t[2] - .5*k + l*Math.cos(a)]), inside('foot', .35 + .6*j, face > 0 ? i : 1), [['Foot' + side, 1]]]
      }, { out: [0, face, 0] })
      s.net(2, Math.min(6, D.leg), (i, j) => { const a = j*2*Math.PI, r2 = r*.5*(1 - .8*i); return [flip([t[0] - .5*k*i + r2*Math.cos(a), t[1] + .25*k - .6*k*i + r2*Math.sin(a), t[2] - .3*k - 1.3*k*i]), inside('foot', .2, .3), [['Foot' + side, 1]]] }, { round: true })
    })
  })
  if (spent()) yield
  // The bill: broad and flat in front, high at the face. Two halves, and the lower one opens.
  const { long, wide, high } = b.bill, face = spine.at(last), [rows, round] = D.bill
  const width = t => wide*(.98 - .16*Math.sin(Math.PI*clamp(t*1.5)) + .13*ease(t, .4, .8))*Math.sqrt(Math.max(0, 1 - (clamp((t - .74)/.26))**2*.97))
  for (const upper of [true, false]) s.part(upper ? 'Upper bill' : 'Lower bill', () => {
    const from = s.net(rows, round, (i, j) => {
      const t = 1 - (1 - i)**1.7, a = j*2*Math.PI, c = Math.cos(a), x = Math.sin(a), w = width(t)*(upper ? 1 : .88), z = face.z - .9*k + t*(long + .9*k)*(upper ? 1 : .95), fall = -.75*k*ease(t, 0, 1)*.9
      const top = upper ? high*(1 - .78*ease(t, -.1, .72)) + .05*k : .03*k, low = upper ? .07*k + .12*k*t : high*.42*(1 - .7*t)
      const y = face.y + fall + .18*k*ease(t, .7, 1) + (c > 0 ? top*c : low*c)*(Math.abs(x) > .98 ? .7 : 1) - (upper ? .12*high : .28*high*(1 - .55*t) + .05*k)
      return [[w*Math.sign(x)*Math.abs(x)**.8, y, z], inside('bill', t, upper ? .48*(.5 + .5*c) : .55 + .4*(.5 - .5*c)), [[upper ? 'Head' : 'Jaw', 1]]]
    }, { round: true })
    const tip = s.add(s.position.slice(3*(from + rows*round), 3*(from + rows*round) + 3).map((v, q) => q ? v : 0), inside('bill', 1, upper ? .3 : .8), [[upper ? 'Head' : 'Jaw', 1]])
    const first = s.index.length
    for (let j = 0; j < round; j++) s.index.push(tip, from + rows*round + j, from + rows*round + (j + 1) % round)
    s.face(first, [0, 0, 1])
  })
  const normal = normalsOf(s.position, s.index), tangent = tangentsOf(s, normal)
  return { bird, detail, position: new Float32Array(s.position), normal: new Float32Array(normal), tangent: new Float32Array(tangent), uv: new Float32Array(s.uv), index: new Uint32Array(s.index), joints: new Uint16Array(s.joints), weights: new Float32Array(s.weights), parts: s.parts, rest }
}
/** Along u, and whether the relief's +Y (toward v = 0) is left or right of it. Where the picture is mirrored, a corner is split in two. */
function tangentsOf(s, n) {
  const sums = [new Float64Array(s.position.length), new Float64Array(s.position.length)], used = [new Uint8Array(s.count), new Uint8Array(s.count)], { position: p, uv, index } = s, hands = []
  for (let i = 0; i < index.length; i += 3) {
    const [a, b, c] = [index[i], index[i + 1], index[i + 2]], du1 = uv[2*b] - uv[2*a], dv1 = uv[2*b + 1] - uv[2*a + 1], du2 = uv[2*c] - uv[2*a], dv2 = uv[2*c + 1] - uv[2*a + 1], area = du1*dv2 - du2*dv1, hand = area > 0 ? 1 : 0
    hands.push(hand)
    for (const v of [a, b, c]) { used[hand][v] = 1; if (Math.abs(area) > 1e-12) for (let k = 0; k < 3; k++) sums[hand][3*v + k] += ((p[3*b + k] - p[3*a + k])*dv2 - (p[3*c + k] - p[3*a + k])*dv1)/area*Math.abs(area)*1e4 }
  }
  const count = s.count, twins = new Map(), out = []
  const along = (v, hand) => {
    const N = [n[3*v], n[3*v + 1], n[3*v + 2]], T = [0, 1, 2].map(k => sums[hand][3*v + k]), d = N[0]*T[0] + N[1]*T[1] + N[2]*T[2]
    let t = T.map((x, k) => x - N[k]*d), l = Math.hypot(...t)
    if (l < 1e-9) { t = Math.abs(N[2]) < .9 ? [N[1], -N[0], 0].map((x, k) => Math.hypot(N[0], N[1]) > .1 ? x : k ? 0 : 1) : [1, 0, 0]; const e = t[0]*N[0] + t[1]*N[1] + t[2]*N[2]; t = t.map((x, k) => x - N[k]*e); l = Math.hypot(...t) }
    return [t[0]/l, t[1]/l, t[2]/l, hand ? -1 : 1]
  }
  for (let v = 0; v < count; v++) {
    out.push(...along(v, used[0][v] && !used[1][v] ? 0 : 1))
    if (!used[0][v] || !used[1][v]) continue
    twins.set(v, s.count)
    for (const [list, wide] of [[p, 3], [n, 3], [uv, 2], [s.joints, 4], [s.weights, 4]]) for (let k = 0; k < wide; k++) list.push(list[wide*v + k])
  }
  for (const v of twins.keys()) out.push(...along(v, 0))
  hands.forEach((hand, i) => { if (!hand) for (let k = 3*i; k < 3*i + 3; k++) index[k] = twins.get(index[k]) ?? index[k] })
  return out
}
function normalsOf(p, index) {
  const n = new Array(p.length).fill(0)
  for (let i = 0; i < index.length; i += 3) {
    const [a, b, c] = [3*index[i], 3*index[i + 1], 3*index[i + 2]], u = [0, 1, 2].map(k => p[b + k] - p[a + k]), v = [0, 1, 2].map(k => p[c + k] - p[a + k])
    const f = [u[1]*v[2] - u[2]*v[1], u[2]*v[0] - u[0]*v[2], u[0]*v[1] - u[1]*v[0]]
    for (const q of [a, b, c]) for (let k = 0; k < 3; k++) n[q + k] += f[k]
  }
  for (let i = 0; i < n.length; i += 3) { const l = Math.hypot(n[i], n[i + 1], n[i + 2]); if (l < 1e-9) { n[i + 1] = 1; continue } n[i] /= l; n[i + 1] /= l; n[i + 2] /= l }
  return n
}
