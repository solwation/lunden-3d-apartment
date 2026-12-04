import { SWIM, WALK } from '../../src/config.js';
import { deckAt, riverAt, waterYAt } from '../../src/riverbridge.js';
import { splashBank, surfaceY, swimWater } from '../../src/farwalk.js';
import { currentDir } from '../../src/swim.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';

// The straight, open reach immediately east of the road bridge. Its west limit
// clears the deck, the fishing path and the piers before the bank search begins.
const START = [43, 120.8];
const END = [33, 120.8];
const STEP = .05;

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
    version: 1,
    startCm: waterPoint(a), endCm: waterPoint(b),
    downstream: [x, z, 0], crossStream: [a.nx, a.nz, 0], wetHalfCm, bankOffsetCm,
    entryDepthCm: WALK.waterDepth * 100, bankDryCm: WALK.bankDry * 100, exitReachCm: SWIM.exitReach * 100,
    strokeCmPerSec: SWIM.speed * 100, currentCmPerSec: SWIM.current * 100, climbCmPerSec: SWIM.climbSpeed * 100,
    eyeCm: SWIM.eye * 100, bobCm: SWIM.bob * 100, bobHz: SWIM.bobHz,
  };
}
