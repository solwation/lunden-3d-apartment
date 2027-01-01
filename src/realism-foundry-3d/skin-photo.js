import { faceSurface } from './people.js'
import { gainByte } from './skin-map.js'

// A skin map from a few photos of one person, for human({ skinMap }). Everything happens
// in memory here. Photos of real people, and maps made from them, belong to that person:
// keep them out of this repository.

const { hypot, exp, log, min, max, abs, sin, cos } = Math, clamp = (x, a = 0, b = 1) => min(b, max(a, x))
const ease = (x, a, b) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }

/** The points to mark, with the person's own left and right, in millimetres on the base shape. */
export const facePoints = {
  rightEye: { at: [-29.3, 0, 13], label: 'the pupil of their right eye' }, leftEye: { at: [29.3, 0, 13], label: 'the pupil of their left eye' },
  nose: { at: [0, -40.8, 41.2], label: 'the tip of the nose' },
  rightMouth: { at: [-24, -71.6, 21], label: 'the right corner of their mouth' }, leftMouth: { at: [24, -71.6, 21], label: 'the left corner of their mouth' },
  chin: { at: null, label: 'the lowest point of the chin' },
  rightEar: { at: [-72, -8, -65], label: 'where the ear meets the cheek' }, leftEar: { at: [72, -8, -65], label: 'where the ear meets the cheek' }
}
/** The points of each view. left shows the left side of their face. */
export const photoViews = {
  front: ['rightEye', 'leftEye', 'nose', 'rightMouth', 'leftMouth', 'chin'],
  left: ['leftEye', 'nose', 'leftMouth', 'chin', 'leftEar'], right: ['rightEye', 'nose', 'rightMouth', 'chin', 'rightEar']
}
/** Where a point lies on the base shape. */
export function pointAt(name) {
  const point = facePoints[name]
  if (!Object.hasOwn(facePoints, name)) throw RangeError('Unknown point: ' + name)
  // The underside of the chin, where the outline turns.
  return point.at ??= faceSurface().at.filter(p => abs(p[0]) < 4 && p[2] > 2 && p[1] < -90).reduce((a, p) => p[1] < a[1] ? p : a, [0, 0, 0])
}

// A camera an arm's length away: turned by yaw, pitch and roll, then scaled and moved.
const AWAY = 800
function camera([yaw, pitch, roll, size, tx, ty]) {
  const [a, b, c, d, e, f] = [sin(yaw), cos(yaw), sin(pitch), cos(pitch), sin(roll), cos(roll)], s = exp(size)
  return ([x, y, z]) => {
    const u = b*x - a*z, w = a*x + b*z, v = d*y - c*w, near = c*y + d*w, k = s*AWAY/(AWAY - near)
    return [tx + k*(f*u - e*v), ty - k*(e*u + f*v), near]
  }
}
function solve(matrix, right) {
  const m = matrix.map((row, i) => [...row, right[i]]), n = m.length
  for (let i = 0; i < n; i++) {
    const p = m.slice(i).reduce((best, row, k) => abs(row[i]) > abs(m[best][i]) ? i + k : best, i);
    [m[i], m[p]] = [m[p], m[i]]
    for (let r = 0; r < n; r++) if (r !== i) { const f = m[r][i]/m[i][i]; for (let c = i; c <= n; c++) m[r][c] -= f*m[i][c] }
  }
  return m.map((row, i) => row[n]/row[i])
}
/** The camera that sees the marked points where they are. Returns it with the mean miss in millimetres. */
function fit(marks) {
  const homes = marks.map(([name]) => pointAt(name)), seen = marks.map(([, at]) => at), spread = i => max(...seen.map(p => p[i])) - min(...seen.map(p => p[i]))
  const middle = [0, 1].map(k => seen.reduce((s, p) => s + p[k], 0)/seen.length), size = max(spread(0), spread(1), 1)/110
  let best
  for (const yaw of [-1.3, -.7, 0, .7, 1.3]) {
    let state = [yaw, 0, 0, log(size), middle[0], middle[1] - 45*size]
    const miss = s => { const see = camera(s); return homes.flatMap((p, i) => { const q = see(p); return [q[0] - seen[i][0], q[1] - seen[i][1]] }).concat([s[1]*size*4, s[2]*size*2]) }
    for (let turn = 0; turn < 40; turn++) {
      const now = miss(state), steps = [1e-4, 1e-4, 1e-4, 1e-4, .01, .01], jac = steps.map((h, k) => { const s = [...state]; s[k] += h; return miss(s).map((v, i) => (v - now[i])/h) })
      const move = solve(jac.map((a, i) => jac.map((b, j) => a.reduce((s, v, n) => s + v*b[n], 0)*(i === j ? 1.001 : 1) + (i === j ? 1e-9 : 0))), jac.map(a => -a.reduce((s, v, n) => s + v*now[n], 0)))
      const limit = min(1, .4/max(1e-9, ...move.slice(0, 4).map(abs)))
      state = state.map((v, k) => v + move[k]*limit)
    }
    const left = miss(state).slice(0, -2), error = hypot(...left)/Math.sqrt(homes.length)/exp(state[3])
    if (Number.isFinite(error) && abs(state[0]) < 1.9 && abs(state[1]) < .9 && (!best || error < best.error)) best = { state, error }
  }
  return best
}

const pairs = [['rightEye', 'leftEye'], ['rightMouth', 'leftMouth']]
const views = { front: 'Front', left: 'Their left side', right: 'Their right side' }

// Explain a failed fit using the same camera as the texture projection.
// Never infer a left/right swap just from horizontal screen coordinates.
function match({ width, height, data, view = 'front', points }) {
  if (!Object.hasOwn(photoViews, view)) throw RangeError('Unknown view: ' + view)
  if (!(width > 0 && height > 0) || data?.length !== width*height*4) throw RangeError('Expected RGBA pixels')
  function fail(message, marks, correction) {
    throw Object.assign(RangeError(views[view] + ' — ' + message), { view, marks, correction })
  }
  for (const name of photoViews[view]) {
    const p = points?.[name]
    if (!Number.isFinite(p?.[0]) || !Number.isFinite(p?.[1])) fail('Mark ' + facePoints[name].label + '.', [name])
  }
  const marks = Object.entries(points)
  for (const [name] of marks) pointAt(name)
  const label = name => facePoints[name].label
  for (const [i, [name, p]] of marks.entries()) {
    const overlap = marks.slice(i+1).find(([, q]) => hypot(p[0]-q[0], p[1]-q[1]) < 1)
    if (overlap) fail('Points overlap. Separate ' + label(name) + ' and ' + label(overlap[0]) + '.', [name, overlap[0]])
  }
  const best = fit(marks)
  if (best && best.error <= 18) return projection(marks, best)
  // Withhold one point at a time. Only single it out when removing it
  // gives a good fit and the runner-up is clearly worse.
  const trials = marks.map(([name], i) => ({ name, error: fit(marks.filter((_, j) => j !== i))?.error ?? Infinity }))
    .sort((a, b) => a.error - b.error)
  const [first, second] = trials
  if (view === 'front') {
    // Look along the face, from the eyes towards the mouth. The sign of
    // the cross product stays the same even with the head tilted.
    const [eyes, mouth] = pairs.map(([a, b]) => [0, 1].map(i => (points[a][i] + points[b][i])/2))
    const [x, y] = mouth.map((v, i) => v - eyes[i])
    const reversed = pairs.filter(([a, b]) => (points[b][0]-points[a][0])*y < (points[b][1]-points[a][1])*x)
    if (reversed.length) {
      const other = new Map(reversed.flatMap(([a, b]) => [[a, b], [b, a]]))
      const fixed = fit(marks.map(([name, p]) => [name, points[other.get(name)] ?? p]))
      if (fixed && fixed.error < 12 && fixed.error < first.error + 3) {
        const what = reversed.length === 2 ? 'pupils and mouth corners' : reversed[0] === pairs[0] ? 'pupils' : 'mouth corners'
        fail('The ' + what + ' are marked in reverse order. Their right goes on the left of the photo.', reversed.flat(), { swap: reversed })
      }
    }
  }
  if (view !== 'front') {
    const mirror = fit(marks.map(([name, [x, y]]) => [name, [width - x, y]]))
    if (mirror && mirror.error < 9 && mirror.error < first.error + 3 && mirror.state[0]*(view === 'left' ? 1 : -1) > .4) {
      const side = view === 'left' ? 'left' : 'right'
      fail('This may be the opposite side or a mirrored photo. Check the nose and ear. The nose should face ' + side + '.', ['nose', side + 'Ear'], { flip: true })
    }
  }
  if (first.error < 10 && second.error > first.error*1.5 + 2) {
    fail('Check ' + label(first.name) + '. The other points fit much better without this mark.', [first.name])
  }
  fail('No single point explains the poor fit. Start by checking ' + label(first.name) + ' and ' + label(second.name) + '.', [first.name, second.name])
}
function projection(marks, best) {
  const homes = marks.map(([name]) => pointAt(name)), seen = marks.map(([, at]) => at)
  const see = camera(best.state), pulls = homes.map((p, i) => { const q = see(p); return [q[0], q[1], seen[i][0] - q[0], seen[i][1] - q[1]] }), soft = (9*exp(best.state[3]))**2
  // Then every place is pulled along by the marked points near it.
  return { error: best.error, yaw: best.state[0], see: p => {
    const q = see(p)
    let sum = 0, x = 0, y = 0
    for (const [px, py, dx, dy] of pulls) { const w = 1/((q[0] - px)**2 + (q[1] - py)**2 + soft)**2; sum += w; x += w*dx; y += w*dy }
    return [q[0] + x/sum, q[1] + y/sum, q[2]]
  } }
}

// A soft mean that leaves out what is not seen.
function broad(values, weights, size, radius) {
  let sum = values.map((v, i) => v*weights[i]), share = Float32Array.from(weights)
  const pass = (from, step, line) => {
    const out = new Float32Array(from.length)
    for (let n = 0; n < size; n++) {
      let total = 0
      const at = i => from[n*line + i*step]
      for (let i = 0; i < radius; i++) total += at(i)
      for (let i = 0; i < size; i++) { if (i + radius < size) total += at(i + radius); if (i - radius - 1 >= 0) total -= at(i - radius - 1); out[n*line + i*step] = total }
    }
    return out
  }
  for (let k = 0; k < 3; k++) { sum = pass(pass(sum, 1, size), size, 1); share = pass(pass(share, 1, size), size, 1) }
  return sum.map((v, i) => share[i] > 1e-3 ? v/share[i] : 0)
}
// Hair over the face is much darker than the skin beside it and covers more than a mole does.
function withoutHair(light, share, size) {
  const tone = Float32Array.from(share, (s, k) => s > 0 ? .3*light[0][k] + .6*light[1][k] + .1*light[2][k] : 0), levels = []
  for (let k = 0; k < share.length; k += 7) if (share[k] > .5) levels.push(tone[k])
  const middle = levels.sort((a, b) => a - b)[levels.length >> 1], seen = Float32Array.from(share, s => s > 0 ? 1 : 0)
  // The light falls off round the face, so the skin nearby is the measure.
  const skin = broad(tone, Float32Array.from(share, (s, k) => s > 0 && tone[k] > .3*middle ? s : 0), size, Math.round(size/16))
  const dark = broad(Float32Array.from(share, (s, k) => s > 0 && tone[k] < .52*(skin[k] || middle) ? 1 : 0), seen, size, Math.round(size/170))
  const hair = broad(Float32Array.from(dark, d => d > .12 ? 1 : 0), seen, size, Math.round(size/85))
  for (let k = 0; k < share.length; k++) share[k] *= 1 - ease(hair[k], 0, .3)
}

/**
 * photos: [{ data, width, height, view, points: { leftEye: [x, y], … } }], where data is RGBA
 * from the upper left corner and points are pixels. One front view is enough. Side views
 * fill in the cheeks. strength: how much of the photo's detail is kept.
 * Returns { data, width, height, error } for human({ skinMap }). error is in millimetres.
 */
export function skinFromPhotos(photos, { size = 512, strength = 1.15 } = {}) {
  if (!Array.isArray(photos) || !photos.length) throw RangeError('Expected at least one photo')
  if (![256, 512, 1024].includes(size)) throw RangeError('Expected size 256, 512 or 1024')
  if (!(strength >= 0 && strength <= 2)) throw RangeError('Expected strength from 0 to 2')
  const cameras = photos.map(match)
  const { under, N, eyeX } = faceSurface(), count = size*size, detail = new Float32Array(count*3), total = new Float32Array(count)
  const places = Array(count), errors = []
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const u = clamp((x + .5)/size*N - .5, 0, N - 1.001), v = clamp((y + .5)/size*N - .5, 0, N - 1.001), i = Math.floor(u), j = Math.floor(v)
    const [a, b, c, d] = [j*N + i, j*N + i + 1, (j + 1)*N + i, (j + 1)*N + i + 1].map(k => under.subarray(3*k, 3*k + 3))
    if (![a, b, c, d].every(p => p[1] || p[2])) continue
    const p = [0, 1, 2].map(k => (a[k]*(1 - u + i) + b[k]*(u - i))*(1 - v + j) + (c[k]*(1 - u + i) + d[k]*(u - i))*(v - j))
    const e = [0, 1, 2].map(k => b[k] - a[k]), f = [0, 1, 2].map(k => c[k] - a[k]), n = [e[1]*f[2] - e[2]*f[1], e[2]*f[0] - e[0]*f[2], e[0]*f[1] - e[1]*f[0]], long = hypot(...n) || 1
    const ax = abs(p[0]), eye = hypot((ax - eyeX)/17, p[1]/9.5), brow = hypot((ax - eyeX - 2)/25, (p[1] - 16)/8), round = abs(Math.atan2(p[0], p[2] + 76))
    // Eyes, brows and hair are grown by the generator, so the photo's own are left out.
    // So are the nostrils and the lips, which have their own shape and colour, and what faces down into shadow.
    const lips = exp(-((p[0]/31)**4) - ((p[1] + 71)/13)**4)
    const keep = (1 - .85*lips)*ease(n[1]/long, -.75, -.35)*ease(eye, .95, 1.6)*(1 - exp(-(((ax - 9)/8)**2) - ((p[1] + 50)/7)**2))*ease(brow, .85, 1.2)*(1 - ease(p[1] + 14*round, 58, 72))*(1 - ease(round, 1.3, 1.55))*ease(p[1], -125, -100)
    if (keep > .01) places[y*size + x] = { p, n: n.map(q => q/long), keep, turn: Math.atan2(p[0], p[2] + 76) }
  }
  const sides = photos.map(photo => photo.view)
  for (const [index, { data, width, height, view = 'front' }] of photos.entries()) {
    const { see, error, yaw } = cameras[index], away = [sin(yaw), 0, cos(yaw)], depth = new Map(), cell = q => Math.round(q[0]/width*160) + 1000*Math.round(q[1]/width*160)
    errors.push(error)
    const seen = places.map(place => {
      const q = see(place.p), key = cell(q)
      if (q[2] > (depth.get(key) ?? -Infinity)) depth.set(key, q[2])
      return q
    })
    const share = new Float32Array(count), light = [0, 1, 2].map(() => new Float32Array(count)), linear = Float32Array.from({ length: 256 }, (_, i) => (i/255)**2.2)
    seen.forEach((q, k) => {
      const facing = places[k].n.reduce((s, v, i) => s + v*away[i], 0), u = q[0] - .5, v = q[1] - .5, i = Math.floor(u), j = Math.floor(v)
      if (facing < .2 || i < 0 || j < 0 || i >= width - 1 || j >= height - 1 || q[2] < depth.get(cell(q)) - 14) return
      // The front photo alone shows the middle of the face. A side photo takes over round the cheek.
      const { turn } = places[k], round = ease(abs(turn), .55, .95)
      const part = view === 'front' ? 1 - .97*round*sides.includes(turn > 0 ? 'left' : 'right') : round*(turn > 0 === (view === 'left'))
      share[k] = ease(facing, .2, .75)*places[k].keep*part
      for (let c = 0; c < 3; c++) {
        const at = (x, y) => linear[data[4*(y*width + x) + c]]
        light[c][k] = (at(i, j)*(1 - u + i) + at(i + 1, j)*(u - i))*(1 - v + j) + (at(i, j + 1)*(1 - u + i) + at(i + 1, j + 1)*(u - i))*(v - j)
      }
    })
    withoutHair(light, share, size)
    // The person's own tone and the photo's light are broad. What differs from them is skin.
    light.forEach((values, c) => {
      const mean = broad(values, share, size, Math.round(size/42))
      for (let k = 0; k < count; k++) if (share[k]) detail[3*k + c] += share[k]*clamp(strength*log((values[k] + .012)/(mean[k] + .012)), -.75, .25)
    })
    for (let k = 0; k < count; k++) total[k] += share[k]
  }
  const out = new Uint8Array(count*4), plain = gainByte(1)
  for (let k = 0; k < count; k++) {
    const fade = total[k] ? places[k].keep*ease(total[k], 0, .6)/total[k] : 0
    for (let c = 0; c < 3; c++) out[4*k + c] = fade ? gainByte(exp(detail[3*k + c]*fade)) : plain
    out[4*k + 3] = 255
  }
  return { data: out, width: size, height: size, error: max(...errors) }
}
