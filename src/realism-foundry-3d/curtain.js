import { BufferAttribute, BufferGeometry, Color, CylinderGeometry, DoubleSide, Group, Mesh, MeshStandardMaterial, RepeatWrapping } from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { colourMap } from './loft-parts.js'
import { jitter } from './patches.js'

// A lace curtain gathered on a rod. Metres, +X along the rod, +Y up and +Z into the room.
//
// The picture is the cloth itself laid flat: net, sprays of roses and a scalloped
// border down both sides. Its alpha is how much thread there is, so the holes stay
// open and two folds on top of each other are darker than one.
// All sizes are visual estimates. The pattern is drawn here.

const tau = Math.PI*2
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x))
const ease = (x, a, b) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }
const mix = (a, b, t) => a + (b - a)*t

export const laceColours = { grey: 0x6a656d, white: 0xf3f1ec, ivory: 0xe6dac2, black: 0x26242a }
const rodColours = { black: 0x1d1d20, white: 0xeeece7, brass: 0xb08a46 }
const rodRadius = .0125, capRadius = .0165, hem = .03, pocket = .045
const scallop = { period: 1/10, depth: .013, band: .0075 }

/** The thread of `cloth` metres of lace, and the height of its repeat: coverage 0–1, bottom row first. */
export function lacePattern(cloth, detail = 'high') {
  const w = detail === 'low' ? 1024 : 2048, h = w/2, px = cloth/w, repeat = h*px
  const thread = new Float32Array(w*h)
  // Lay one motif over the net. `shape` answers with its thickness at a point, or less than 0 outside it.
  const stamp = (x, y, reach, turn, shape) => {
    const c = Math.cos(turn), s = Math.sin(turn)
    for (let j = Math.floor((y - reach)/px); j <= (y + reach)/px; j++) {
      const row = (j%h + h)%h*w
      for (let i = Math.max(0, Math.floor((x - reach)/px)); i <= Math.min(w - 1, (x + reach)/px); i++) {
        const dx = (i + .5)*px - x, dy = (j + .5)*px - y, t = shape(dx*c + dy*s, dy*c - dx*s)
        if (t >= 0) thread[row + i] = Math.max(thread[row + i], t)
      }
    }
  }
  const soft = d => clamp(d/px + .5)
  // Woven figures keep open lines between their petals and along the veins.
  const rose = (x, y, r, seed) => stamp(x, y, r*1.02, seed, (a, b) => {
    const from = Math.hypot(a, b), angle = Math.atan2(b, a)
    let open = 1
    for (const [k, petals, phase] of [[1, 6, 0], [.68, 5, .5], [.38, 3, 1.1]]) {
      const edge = r*k*(.84 + .16*Math.abs(Math.cos(petals*angle/2 + phase)))
      if (k === 1 && from > edge) return -1
      if (k < 1) open = Math.min(open, soft(Math.abs(from - edge) - .0008))
      if (k === 1) open = Math.min(open, from > r*.68 ? soft(Math.abs(Math.cos(petals*angle/2 + phase))*from*.5 - .0006) : 1)
    }
    return .38 + .5*open
  })
  const leaf = (x, y, length, turn) => stamp(x + Math.cos(turn)*length/2, y + Math.sin(turn)*length/2, length/2, turn, (a, b) => {
    const wide = length*.27*Math.sqrt(Math.max(0, 1 - (2*a/length)**2))*(1 - .5*a/length)
    return Math.abs(b) > wide ? -1 : .4 + .46*soft(Math.abs(b) - .0005)
  })
  // A stem bends along its way and carries leaves in pairs and a bud at the tip.
  const stem = (x, y, turn, length, bend, seed) => {
    const steps = Math.ceil(length/.0016)
    for (let i = 0; i <= steps; i++) {
      stamp(x, y, .0016, 0, (a, b) => Math.hypot(a, b) < .0009 ? .8 : -1)
      if (i && i%8 === 0) for (const side of [-1, 1]) leaf(x, y, mix(.019, .011, i/steps)*(.85 + .3*jitter(i, seed + side)), turn + side*(.75 + .3*jitter(i, seed + 3*side)))
      turn += bend/steps; x += Math.cos(turn)*length/steps; y += Math.sin(turn)*length/steps
    }
    rose(x, y, .007, seed)
  }
  const spray = (x, y, turn, size, seed) => {
    stem(x, y, turn, .062*size, .9, seed)
    stem(x, y, turn + Math.PI + .5, .05*size, -1.1, seed + 1)
    stem(x, y, turn + 1.75, .034*size, 1.3, seed + 2)
    for (let i = 0; i < 6; i++) leaf(x + Math.cos(turn + i*tau/6)*.013*size, y + Math.sin(turn + i*tau/6)*.013*size, .02*size, turn + i*tau/6 + .25)
    rose(x, y, .0165*size, seed)
  }
  // Staggered sprays over the field with a sprig between them, and a winding garland inside each border.
  const field = cloth - .2, columns = Math.max(3, Math.round(field/.17)), rows = Math.round(repeat/.2)
  for (let i = 0; i < columns; i++) for (let j = 0; j < rows; j++) {
    const n = i*rows + j, x = .1 + field*(i + .5)/columns, y = repeat*(j + .5*(i%2) + .25)/rows, up = n%3 === 2 ? -1 : 1
    spray(x + .03*(jitter(n, 1) - .5), y + .03*(jitter(n, 2) - .5), up*Math.PI/2 + 1.3*(jitter(n, 3) - .5), 1.15 + .3*jitter(n, 4), n)
    stem(x + .03*(jitter(n, 5) - .5), y + repeat*.42/rows, Math.PI/2 + 2*(jitter(n, 6) - .5), .05, 1.4*(jitter(n, 7) - .5), n)
  }
  for (const side of [-1, 1]) {
    const from = side > 0 ? cloth : 0, turns = 4, vine = y => from - side*(.05 + .015*Math.sin(tau*turns*y/repeat)), steps = 88
    for (let i = 0; i < steps; i++) {
      const y = repeat*i/steps, next = repeat*(i + 1)/steps, along = Math.atan2(next - y, vine(next) - vine(y))
      for (let k = 0; k < 6; k++) stamp(mix(vine(y), vine(next), k/6), mix(y, next, k/6), .0016, 0, (a, b) => Math.hypot(a, b) < .001 ? .8 : -1)
      if (i%2) leaf(vine(y), y, .016 + .008*jitter(i, side), along + (i%4 === 1 ? 1 : -1)*(.7 + .4*jitter(i, 2)))
    }
    for (let j = 0; j < turns*2; j++) { const y = repeat*(j + .5)/turns/2; rose(vine(y), y, j%2 ? .013 : .019, j) }
  }

  // Six-sided net. Whole cells fit the repeat, so that it continues without a seam.
  const cells = Math.round(repeat/(Math.sqrt(3)*(detail === 'low' ? .0052 : .0036))), cell = repeat/(Math.sqrt(3)*cells), tall = cell*Math.sqrt(3)
  const inside = (x, y) => {
    const a = Math.abs(x - Math.round(x/cell)*cell), b = Math.abs(y - Math.round(y/tall)*tall)
    return Math.max(a, a*.5 + b*Math.sqrt(.75))
  }
  const half = detail === 'low' ? .0006 : .00045
  for (let j = 0; j < h; j++) {
    const y = (j + .5)*px
    for (let i = 0; i < w; i++) {
      const at = j*w + i, x = (i + .5)*px, near = Math.min(x, cloth - x)
      const edge = near < .03 ? near - scallop.depth*(1 - Math.abs(Math.sin(Math.PI*y/(repeat*scallop.period)))) : 1
      const wall = cell/2 - Math.min(inside(x, y), inside(x + cell/2, y + tall/2))
      let t = Math.max(thread[at], .74*clamp(.5 + (half - wall)/px))
      if (edge < scallop.band) t = Math.max(t, .93 - .25*ease(Math.abs(edge - scallop.band*.55), .0012, .0002))
      thread[at] = t*soft(edge)
    }
  }
  return { thread, width: w, height: h, repeat }
}

/** The cloth's material. Share one between the panels of a window. */
export function laceMaterial({ cloth = 1.4, colour = 'grey', detail = 'high' } = {}) {
  const { thread, width, height, repeat } = lacePattern(cloth, detail), data = new Uint8Array(4*width*height)
  for (let i = 0; i < thread.length; i++) {
    const shade = Math.round(255*(.86 + .14*ease(thread[i], .35, .9)))
    data.set([shade, shade, shade, Math.round(255*thread[i])], 4*i)
  }
  const map = colourMap(data, width, height)
  map.wrapT = RepeatWrapping
  map.anisotropy = 8
  const material = new MeshStandardMaterial({ name: 'Lace', map, color: new Color(laceColours[colour] ?? colour), roughness: .95, side: DoubleSide, transparent: true, depthWrite: false })
  material.forceSinglePass = true
  material.userData.repeat = repeat
  return material
}

/**
 * One panel of `cloth` metres, from the top of the rod down to y = 0.
 * `lay(a, b, sweep)` gathers it between a and b along the rod. The cloth towards the floor
 * is drawn in by that share of its width, towards b when `hold` is 1 and a when it is −1.
 */
export function lacePanel(material, { cloth = 1.4, height = 2.1, hold = 1, seed = 1, detail = 'high' } = {}) {
  const low = detail === 'low', cols = low ? 84 : 224, drop = low ? 14 : 30, repeat = material.userData.repeat
  // Rows: up behind the rod, over it and down the front, then a hem turned up behind.
  // The pocket's own allowance lies double inside it.
  const rows = [], over = low ? 4 : 8, top = height - capRadius
  rows.push([top + .004, -.9, 0], [top - pocket + .004, -.9, 0], [top - pocket, -1, 0], [top, -1, 0])
  for (let i = 1; i < over; i++) rows.push([top + (rodRadius + .002)*Math.sin(Math.PI*i/over), -Math.cos(Math.PI*i/over), 0])
  rows.push([top, 1, 0], [top - pocket, 1, 0])
  for (let i = 1; i <= drop; i++) rows.push([(top - pocket)*(1 - i/drop), 1, 0])
  rows.push([hem, 1, 1])
  const count = rows.length*(cols + 1), position = new Float32Array(3*count), uv = new Float32Array(2*count), index = []
  let down = 0
  rows.forEach(([y, z], j) => {
    if (j) down += Math.hypot(y - rows[j-1][0], (z - rows[j-1][1])*rodRadius)
    for (let i = 0; i <= cols; i++) {
      uv.set([i/cols, -down/repeat], 2*(j*(cols + 1) + i))
      if (i && j) { const n = j*(cols + 1) + i; index.push(n - cols - 2, n - 1, n, n - cols - 2, n, n - cols - 1) }
    }
  })
  const geometry = new BufferGeometry()
  geometry.setAttribute('position', new BufferAttribute(position, 3))
  geometry.setAttribute('uv', new BufferAttribute(uv, 2))
  geometry.setIndex(index)
  const mesh = new Mesh(geometry, material)
  mesh.name = 'Lace panel'
  // The folds keep their place in the cloth and are not all alike. The free borders hang flatter.
  const folds = Math.max(4, Math.round(cloth/.13)), phase = [], share = [0], flat = []
  for (let i = 0; i <= cols; i++) {
    const u = i/cols, border = 1 - ease(Math.min(u, 1 - u), .02, .13)
    flat.push(border)
    phase.push(tau*(folds*u + .34*Math.sin(tau*2.3*u + seed) + .2*Math.sin(tau*5.1*u + 2*seed)))
    if (i) share.push(share[i-1] + 1 + 1.9*border + .35*Math.sin(tau*3.2*u + 3*seed))
  }
  function lay(a, b, sweep = 0) {
    const length = cloth/folds, wide = b - a
    rows.forEach(([y, z, turned], j) => {
      const t = clamp((top - pocket - y)/(top - pocket)), into = 1 - (1 - clamp(t/.68))**2
      const w = wide*(1 - sweep*into), away = (wide - w)*.9, left = hold > 0 ? a + away : b - away - w
      const deep = clamp(Math.sqrt(Math.max(0, (length/2)**2 - (w/folds/2)**2))*.52, .002, .036)
      for (let i = 0; i <= cols; i++) {
        const n = 3*(j*(cols + 1) + i), p = phase[i], loose = ease(t, 0, .16), calm = 1 - .72*flat[i]
        const fold = Math.sin(p) + .3*Math.sin(p*.5 + seed + 1.3*t)
        const ruffle = .0022*Math.sin(3*p + seed)*(1 - loose)
        position[n] = left + w*share[i]/share[cols] + loose*calm*Math.min(.011, w/folds*.3)*Math.sin(2*p + .5)
        position[n+1] = y
        position[n+2] = z*(rodRadius + .002)*(1 - loose) + ruffle*z + loose*deep*calm*fold*(.86 + .3*t) - .0016*turned
      }
    })
    geometry.attributes.position.needsUpdate = true
    geometry.computeVertexNormals()
    geometry.computeBoundingBox()
    geometry.computeBoundingSphere()
    return mesh
  }
  return { mesh, lay }
}

/** A round rod along X with its end caps inside `width`, centred on the origin. */
export function curtainRod({ width = 1.4, rod = 'black', detail = 'high' } = {}) {
  const sides = detail === 'low' ? 10 : 24, parts = [new CylinderGeometry(rodRadius, rodRadius, width - .05, sides).rotateZ(Math.PI/2)]
  for (const side of [-1, 1]) parts.push(new CylinderGeometry(capRadius, capRadius, .035, sides).rotateZ(Math.PI/2).translate(side*(width/2 - .0175), 0, 0))
  const mesh = new Mesh(mergeGeometries(parts), new MeshStandardMaterial({ name: 'Rod', color: rodColours[rod], roughness: rod === 'brass' ? .3 : .45, metalness: rod === 'brass' ? 1 : .15 }))
  mesh.name = 'Curtain rod'
  return mesh
}

export function curtain({ width = 1.5, height = 2.1, cloth = 1.4, panels = 'pair', drawn = .45, sweep = .45, colour = 'grey', rod = 'black', detail = 'high' } = {}) {
  for (const [v, min, max] of [[width, .8, 2.6], [height, 1, 2.8], [cloth, 1, 2], [drawn, 0, 1], [sweep, 0, .7]])
    if (!Number.isFinite(v) || v < min || v > max) throw RangeError('Check curtain size')
  if (!['pair', 'left', 'right'].includes(panels) || !(Object.hasOwn(laceColours, colour) || /^#[0-9a-f]{6}$/i.test(colour)) || !Object.hasOwn(rodColours, rod) || !['high', 'low'].includes(detail))
    throw RangeError('Check curtain options')
  const root = new Group(), material = laceMaterial({ cloth, colour, detail }), hung = []
  root.name = 'Curtain'
  for (const side of panels === 'pair' ? [-1, 1] : [panels === 'left' ? -1 : 1]) {
    const panel = lacePanel(material, { cloth, height, hold: side, seed: side > 0 ? 1 : 4, detail })
    panel.mesh.name = side > 0 ? 'RightPanel' : 'LeftPanel'
    root.add(panel.mesh)
    hung.push({ side, ...panel })
  }
  const pole = curtainRod({ width, rod, detail })
  pole.position.y = height - capRadius
  root.add(pole)
  /** 0 is pushed aside and 1 covers the window. The cloth falls straighter the further it is drawn. */
  function draw(amount) {
    if (!Number.isFinite(amount) || amount < 0 || amount > 1) throw RangeError('Check drawn')
    const end = width/2 - .04, span = end*(panels === 'pair' ? 1 : 2), least = Math.min(cloth*.17, span), w = mix(least, span, amount)
    for (const { side, lay } of hung) lay(side > 0 ? end - w : -end, side > 0 ? end : w - end, sweep*(1 - amount**3))
  }
  draw(drawn)
  return { root, draw }
}
