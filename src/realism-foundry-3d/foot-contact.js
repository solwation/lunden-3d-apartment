// Keep planted feet on uneven ground. Plain JavaScript without dependencies.
// Metres, radians and seconds. +Y up. Heading 0 faces +Z, pi/2 faces +X.
// The solver only reads the gait. Apply its offsets to the ankle targets of your
// leg solver, and never feed them back into the gait that produced the input.

export const footDefaults = Object.freeze({
  ankle: .08,       // height of the ankle joint above the sole
  heel: .07,        // from ankle to heel, along the foot
  toe: .17,         // from ankle to toe tip
  maxSlope: .7,     // rise over run of the steepest walkable ramp, about 35 degrees
  flatness: .008,   // largest bump that still counts as one continuous slope
  maxRise: .5,      // ground further above the root than this gives no support
  maxDrop: .5,      // ground further below the root than this gives no support
  slack: .02        // leg extension available before the hips must sink
})
const positive = (value, name) => {
  if (!Number.isFinite(value) || value <= 0) throw RangeError('Expected positive ' + name)
  return value
}

// Ground under one foot. Five samples run from heel to toe. A continuous slope
// tilts the sole. A stair edge leaves it level on the tread that carries most of it.
function support(foot, root, scale, ground, o, edge) {
  const [x, , z] = foot.ankle, s = Math.sin(foot.heading ?? 0), c = Math.cos(foot.heading ?? 0)
  const run = (o.heel + o.toe) * scale
  const samples = [0, .25, .5, .75, 1].map(t => {
    const along = t * run - o.heel * scale
    const y = ground(x + s*along, z + c*along)
    const usable = Number.isFinite(y) && y <= root + o.maxRise*scale && y >= root - o.maxDrop*scale
    return usable ? { along, y } : null
  })
  const found = samples.filter(Boolean)
  if (found.length < 3) return null
  if (found.length === 5) {
    const slope = (found[4].y - found[0].y) / run
    const line = at => found[0].y + slope * (at - found[0].along)
    const steep = found.some((p, i) => i && Math.abs(p.y - found[i-1].y) > o.maxSlope * run / 4 + 1e-9)
    if (!steep && found.every(p => Math.abs(p.y - line(p.along)) <= o.flatness*scale)) {
      const lift = Math.max(...found.map(p => p.y - line(p.along)))
      return { y: line(0) + lift, pitch: Math.atan(slope) }
    }
  }
  if (edge === 'ankle') {
    // A walker's toes reach out over the next tread before the foot is moved there.
    const y = ground(x, z)
    return Number.isFinite(y) && y <= root + o.maxRise*scale && y >= root - o.maxDrop*scale ? { y, pitch: 0 } : null
  }
  const levels = found.map(p => p.y).sort((a, b) => a - b)
  return { y: levels[levels.length >> 1], pitch: 0 }
}

// feet: rows { ankle:[x,y,z], contact, heading }. x and z are world positions,
//       y is the intended ankle height above the root. contact runs from 0 (swing)
//       to 1 (planted), or pass a boolean.
// root: world height of the plane that the gait walks on.
// edge: which tread a foot on a stair edge stands on: 'sole', the one under most of it, or 'ankle', the one under its
//       ankle, for a host whose gait has already chosen the tread.
// ground(x,z): world height, or null where there is nothing to stand on.
// Each result has offset (add to the ankle's world position), pitch (positive lifts
// the toes, so set rotation.x = -pitch) and supported. hip is a vertical adjustment.
export function solveFeet({ feet, root = 0, scale = 1, ground, edge = 'sole', options = {} }) {
  return combine(readFeet({ feet, root, scale, ground, edge, options }))
}

function readFeet({ feet, root = 0, scale = 1, ground, edge = 'sole', options = {} }) {
  positive(scale, 'scale')
  if (!Number.isFinite(root)) throw RangeError('Expected finite root height')
  if (typeof ground !== 'function') throw TypeError('Expected a ground height function')
  if (edge !== 'sole' && edge !== 'ankle') throw RangeError('Expected edge sole or ankle')
  for (const key of Object.keys(options)) {
    if (!Object.hasOwn(footDefaults, key)) throw RangeError('Unknown option: ' + key)
    if (!Number.isFinite(options[key]) || options[key] < 0) throw RangeError('Check ' + key)
  }
  const o = { ...footDefaults, ...options }
  positive(o.heel + o.toe, 'foot length')
  const raw = feet.map(foot => {
    const contact = Number(foot.contact ?? 1)
    if (!foot.ankle?.every(Number.isFinite) || foot.ankle.length !== 3 || !Number.isFinite(foot.heading ?? 0)) {
      throw RangeError('Expected finite ankle and heading')
    }
    if (!(contact >= 0 && contact <= 1)) throw RangeError('Expected contact from 0 to 1')
    const found = support(foot, root, scale, ground, o, edge)
    const reach = found && found.y + o.ankle*scale / Math.cos(found.pitch) - root - foot.ankle[1]
    return { contact, supported: Boolean(found), reach: reach ?? 0, pitch: found?.pitch ?? 0 }
  })
  return { raw, slack: o.slack*scale }
}

// amount scales every foot's contact, which is how support and enabling fade.
function combine({ raw, slack }, amount = raw.map(foot => Number(foot.supported))) {
  const weights = raw.map((foot, i) => foot.contact * amount[i])
  const moves = raw.map((foot, i) => foot.reach * weights[i] + 0) // + 0 turns -0 into 0
  const sink = Math.min(0, ...moves.map(move => move + slack))
  // Raise the hips only by what every planted foot asks for.
  const top = Math.max(0, ...moves)
  const rise = Math.min(top, ...raw.map((foot, i) => top + (Math.max(0, foot.reach) - top) * weights[i]))
  return {
    feet: raw.map((foot, i) => ({ offset: [0, moves[i], 0], pitch: foot.pitch * weights[i] + 0, supported: foot.supported })),
    hip: sink < 0 ? sink : Math.max(0, rise)
  }
}

// Frame-by-frame use. update() takes the input of solveFeet plus dt and enabled.
// A planted foot follows the ground exactly. Only switching enabled off or on, and
// losing or finding support, eases over the given number of seconds.
export function footPlanter({ ease = .2 } = {}) {
  if (!Number.isFinite(ease) || ease < 0) throw RangeError('Expected ease time in seconds')
  let on, held
  const move = (from, to, dt) => ease === 0 ? to : from + Math.max(-dt/ease, Math.min(dt/ease, to - from))
  const smooth = t => t*t*(3 - 2*t)
  return {
    reset() { on = held = undefined },
    update({ dt, enabled = true, ...input }) {
      if (!Number.isFinite(dt) || dt < 0) throw RangeError('Expected dt in seconds')
      const now = readFeet(input)
      if (held?.length !== now.raw.length) held = undefined
      on = on === undefined ? Number(enabled) : move(on, Number(enabled), dt)
      held = now.raw.map((foot, i) => {
        const old = held?.[i], goal = Number(foot.supported)
        const weight = old ? move(old.weight, goal, dt) : goal
        // Without ground, keep the last correction and let its weight run out.
        const from = foot.supported || !old ? foot : old
        return { weight, reach: from.reach, pitch: from.pitch }
      })
      const raw = now.raw.map((foot, i) => ({ ...foot, reach: held[i].reach, pitch: held[i].pitch }))
      return combine({ raw, slack: now.slack }, held.map(h => smooth(h.weight) * smooth(on)))
    }
  }
}
