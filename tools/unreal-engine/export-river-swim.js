import { SWIM, WALK } from '../../src/config.js';
import { deckAt, riverAt, riverPath, waterYAt } from '../../src/riverbridge.js';
import { parkDeckAt } from '../../src/riverpark.js';
import { slopeAt, splashBank, surfaceY, swimWater } from '../../src/farwalk.js';
import { currentDir } from '../../src/swim.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';

// The straight, open reach immediately east of the road bridge (#2358's first reach). Its west limit
// clears the deck, the fishing path and the piers before the bank search begins. #3335 keeps it as the
// reference reach the PIE tests stand on; the swim itself uses the whole chain below.
const START = [43, 120.8];
const END = [33, 120.8];
const STEP = .05;
// #3335: the whole river as a chain of short straight pieces along the web's centre line (riverPath), at most
// CHAIN_STEP m long, each with its own water line, wet half-widths and dry exits on both banks. The road and GC
// bridges (their piers, the under-bridge path and the fishing place) are left out with BRIDGE_PAD m of open water on
// each side, so the chain is two reaches, upstream and downstream of the bridges; the timber footbridge's deck lies
// 4 m over the water and is swum under, as on the web. Pieces outside the walkable square (WALK) are left out too.
const CHAIN_STEP = 5;
const BRIDGE_PAD = 1.5; // m, *guess*: the reference reach ends 1.7 m east of the road deck's edge over the water
const EXIT_MARGIN = .3; // m past the first dry spot, *guess*: the capsule's radius onto the bank
const SAMPLE = .25; // m along the centre line for the decks and the square
const EDGE_MARGIN = 2; // m inside WALK's square (splashBank looks for banks 1 m inside it)

function shores(r) {
  const water = waterYAt(r.x, r.z, r);
  return [-1, 1].map(side => {
    const offset = distance => [r.x + side * distance * r.nx, r.z + side * distance * r.nz];
    let wet = 0;
    while (wet + STEP < SWIM.exitReach && swimWater(...offset(wet + STEP))) wet += STEP;
    const edge = offset(wet + STEP);
    const bank = splashBank(...edge, water, SWIM.exitReach);
    if (!wet || !bank) throw Error('The swim reach no longer has a dry exit on each bank');
    const cross = (bank.x - r.x) * r.nx + (bank.z - r.z) * r.nz;
    if (side * cross <= wet || deckAt(bank.x, bank.z) !== null || surfaceY(bank.x, bank.z, water) < water + WALK.bankDry) {
      throw Error(`The swim exit at ${r.x.toFixed(2)}, ${r.z.toFixed(2)} does not reach its dry bank`);
    }
    return { wet: roundCm(wet * 100), exit: Math.abs(cross) };
  });
}

/** A dry exit for a swimmer at (x, z), water line y: the climb out (river_swim.py ClimbBank) ends there. As splashBank's
 *  spot: off the water and the decks, `WALK.bankDry` over the water line and no steeper than the walker stops on. */
function dry(x, z, y) {
  return !swimWater(x, z) && deckAt(x, z) === null && parkDeckAt(x, z) === null && surfaceY(x, z, y) >= y + WALK.bankDry
    && slopeAt(x, z, y).s <= WALK.maxSlope * WALK.slideOut;
}

/** The wet half-width on each bank at (x, z) across the piece's normal (m, `STEP`s from the centre line). */
function wetAt(x, z, nx, nz) {
  return [-1, 1].map(side => {
    let wet = 0;
    while (wet + STEP < SWIM.exitReach && swimWater(x + side * (wet + STEP) * nx, z + side * (wet + STEP) * nz)) wet += STEP;
    return wet;
  });
}

/** The nearest exit straight across from both ends of a piece on one bank (m, 0 = none within SWIM.exitReach of the water):
 *  the climb goes straight across the piece, so the spot must be dry at both its ends. */
function exitAcross(ends, side, wet) {
  for (let d = wet + STEP; d - wet < SWIM.exitReach; d += STEP) {
    const at = e => ends.every(([x, z, nx, nz]) => dry(x + side * e * nx, z + side * e * nz, waterYAt(x, z)));
    if (at(d) && at(d + EXIT_MARGIN)) return d + EXIT_MARGIN;
  }
  return 0;
}

/** A road or GC deck over the water within SWIM.exitReach across the centre line at (x, z). */
function decked(x, z, nx, nz) {
  for (let c = -SWIM.exitReach; c <= SWIM.exitReach; c += .25) if (deckAt(x + nx * c, z + nz * c) !== null) return true;
  return false;
}

const inside = (x, z) => x >= WALK.x0 + EDGE_MARGIN && x <= WALK.x1 - EDGE_MARGIN && z >= WALK.z0 + EDGE_MARGIN && z <= WALK.z1 - EDGE_MARGIN;
const cm = m => roundCm(m * 100);

/** #3335: the chain of swim pieces (see CHAIN_STEP), in the river's order, downstream. Each piece: a / b (Unreal cm, Z the
 *  water line there), wetCm / bankCm ([right, left]: across −, across +; bank 0 = no dry exit), head / tail (the first / last
 *  piece of a reach, whose open end the swimmer cannot pass). */
export function riverSwimChain() {
  const pieces = [];
  for (let k = 1; k < riverPath.length; k++) {
    const [ax, az] = riverPath[k - 1], [bx, bz] = riverPath[k];
    const len = Math.hypot(bx - ax, bz - az), dx = (bx - ax) / len, dz = (bz - az) / len, nx = -dz, nz = dx; // riverAt's normal
    const point = a => [ax + dx * a, az + dz * a];
    // the open stretches of this line: inside the square and BRIDGE_PAD from any deck over the water
    const n = Math.ceil(len / SAMPLE), along = i => len * i / n;
    const deck = Array.from({ length: n + 1 }, (_, i) => decked(...point(along(i)), nx, nz));
    const open = Array.from({ length: n + 1 }, (_, i) => inside(...point(along(i)))
      && !deck.some((d, j) => d && Math.abs(along(j) - along(i)) <= BRIDGE_PAD));
    for (let i = 0; i <= n;) {
      if (!open[i]) { if (i === n || !open[i + 1]) pieces.push(null); i++; continue; }
      let j = i;
      while (j < n && open[j + 1]) j++;
      const from = along(i), to = along(j), count = Math.ceil((to - from) / CHAIN_STEP);
      for (let q = 0; q < count && to > from; q++) {
        const [x0, z0] = point(from + (to - from) * q / count), [x1, z1] = point(from + (to - from) * (q + 1) / count);
        const samples = Math.ceil(Math.hypot(x1 - x0, z1 - z0)), wet = Array.from({ length: samples + 1 }, (_, i) =>
          wetAt(x0 + (x1 - x0) * i / samples, z0 + (z1 - z0) * i / samples, nx, nz)).reduce((m, w) => m.map((v, k) => Math.min(v, w[k])));
        if (!wet.every(w => w > 0)) { pieces.push(null); continue; }
        const ends = [[x0, z0, nx, nz], [x1, z1, nx, nz]], right = exitAcross(ends, -1, wet[0]), left = exitAcross(ends, 1, wet[1]);
        if (right && dry(...ends[0].slice(0, 2).map((v, k) => v - right * ends[0][2 + k]), waterYAt(x0, z0)) === false) throw Error('exit');
        pieces.push({
          a: webToUnrealRounded([x0, waterYAt(x0, z0), z0]), b: webToUnrealRounded([x1, waterYAt(x1, z1), z1]),
          wetCm: [cm(wet[0]), cm(wet[1])], bankCm: [cm(right), cm(left)],
        });
      }
      if (j < n) pieces.push(null);
      i = j + 1;
    }
  }
  const chain = [];
  pieces.forEach((piece, i) => {
    if (!piece) return;
    chain.push({ ...piece, head: !pieces[i - 1], tail: !pieces[i + 1] });
  });
  return chain;
}

/** A bounded profile of the same web water, without exporting a mesh or modifying the web. */
export function riverSwimMeasurements() {
  const a = riverAt(...START), b = riverAt(...END);
  if (a.segment !== b.segment) throw Error('The swim reach must stay on one straight river segment');
  const { x, z } = currentDir(a), waterPoint = r => webToUnrealRounded([r.x, waterYAt(r.x, r.z, r), r.z]);
  const sections = Array.from({ length: 13 }, (_, index) => {
    const alpha = index / 12;
    const r = riverAt(a.x + (b.x - a.x) * alpha, a.z + (b.z - a.z) * alpha);
    if (deckAt(r.x, r.z) !== null) throw Error('The local swim reach reaches a bridge deck');
    return shores(r);
  });
  const wetHalfCm = Math.min(...sections.flatMap(row => row.map(shore => shore.wet)));
  const bankOffsetCm = [0, 1].map(side => roundCm(100 * Math.max(...sections.map(row => row[side].exit))));
  return {
    version: 2,
    startCm: waterPoint(a), endCm: waterPoint(b),
    downstream: [x, z, 0], crossStream: [a.nx, a.nz, 0], wetHalfCm, bankOffsetCm,
    chain: riverSwimChain(),
    entryDepthCm: WALK.waterDepth * 100, bankDryCm: WALK.bankDry * 100, exitReachCm: SWIM.exitReach * 100,
    strokeCmPerSec: SWIM.speed * 100, currentCmPerSec: SWIM.current * 100, climbCmPerSec: SWIM.climbSpeed * 100,
    eyeCm: SWIM.eye * 100, bobCm: SWIM.bob * 100, bobHz: SWIM.bobHz,
  };
}
