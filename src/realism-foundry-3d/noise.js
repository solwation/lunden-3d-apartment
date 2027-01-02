// Smooth noise in plain numbers.
function hash(x, y, z) {
  let h = Math.imul(x, 0x27d4eb2d) ^ Math.imul(y, 0x165667b1) ^ Math.imul(z, 0x1b873593)
  h = Math.imul(h ^ h >>> 15, 0x85ebca6b)
  h = Math.imul(h ^ h >>> 13, 0xc2b2ae35)
  return ((h ^ h >>> 16) >>> 0)/4294967296
}
/** Smooth noise from −1 to 1, one feature per unit. */
export function noise(x, y, z) {
  const a = Math.floor(x), b = Math.floor(y), c = Math.floor(z), f = t => t*t*(3 - 2*t), u = f(x - a), v = f(y - b), w = f(z - c)
  const m = (p, q, t) => p + (q - p)*t, row = (j, k) => m(hash(a, b + j, c + k), hash(a + 1, b + j, c + k), u)
  return 2*m(m(row(0, 0), row(1, 0), v), m(row(0, 1), row(1, 1), v), w) - 1
}

/** Numbers from 0 to 1 that a seed repeats. */
export function random(seed) {
  let s = seed >>> 0
  return () => { s = s + 0x6d2b79f5 >>> 0; let t = Math.imul(s ^ s >>> 15, s | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); return ((t ^ t >>> 14) >>> 0)/4294967296 }
}
