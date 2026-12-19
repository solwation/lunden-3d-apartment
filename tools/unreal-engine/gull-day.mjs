// #2945: the web's gulls for Unreal (src/birds.js Birds: the GPU flock's circles; src/birdflock.js gullSpots, GullRoost).
// The web's gull is a pure function of time: its circle (birds.js vert: centre + (cos, sin)(a0 + t w) r, altitude + a bob) and, for
// the low ones, GullRoost's landing cycles (a seeded period and offset: glide down from the circle to a roof ridge or river bank
// spot, stand, rise back into the circle). This builds the app's own Birds on the export's site, reads its seeds and asks its
// roost for every cycle of one day; gulls.py evaluates the same formulas in Blueprint at BP_LundenSky.Hour x 3600 (the web's page
// clock becomes the sky's day clock, so every Windows player sees the same gull at the same place) and flushes a standing gull
// locally when the eye comes near, as GullRoost.flush. `checks` are poses from the web's own code for the PIE test.
import { Group, Vector3 } from 'three';
import { Birds } from '../../src/birds.js';
import { BIRDS, BIRD_LIFE as L, GULL_SURFACE as S, SKYLAYER } from '../../src/config.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';
import { birdRotator } from './small-birds-day.mjs';

export const GULL_DAY = 86400; // s: the sky's day clock
const r6 = (v) => Math.round(v * 1e6) / 1e6, r2 = (v) => Math.round(v * 100) / 100;

/** The app's Birds on `src` (main.js birdSources), its perches read (setupLife), with no small birds. */
export function webGulls(src) {
  const day = { month: 7, daylight: 1, above: 0, overcast: 0, uniforms: { uWhite: { value: 0 } } };
  const birds = new Birds({ scene: new Group(), camera: { position: new Vector3() }, day, center: BIRDS.center, sources: () => src, small: false });
  birds.setupLife();
  return birds;
}

/** The rows of measurements.json site.smallBirds.gulls. */
export function gullRows(src) {
  const birds = webGulls(src), roost = birds.life.roost, a = birds.seeds.a, b = birds.seeds.b, G = L.gull;
  const c = birds.uniforms.uCenter.value, circle = (i, t) => { const o = {}; roost ? roost.circle(i, t, o) : null; return o; };
  const gulls = [];
  for (let i = 0; i < birds.count; i++) {
    // (the seeds unrounded: the phase a0 + t w at an afternoon's t would drift metres along the circle with a rounded w)
    const j = i * 4, row = { a0: a[j], radiusCm: a[j + 1] * 100, altCm: a[j + 2] * 100, w: a[j + 3], phase: b[i * 2],
      high: b[i * 2 + 1] === 1, cycles: [] };
    if (roost && i < birds.low) {
      const g = roost.gulls[i];
      for (let k = 0; g.offset + k * g.period < GULL_DAY; k++) {
        const t0 = g.offset + k * g.period, cy = roost.cycle(i, t0 + 1e-6);
        if (!cy || cy.k !== k) continue;
        const from = circle(i, cy.t0), spot = cy.spot;
        row.cycles.push({ t0: r6(cy.t0), land: r6(cy.land), up: r6(cy.up), end: r6(cy.end),
          fromCm: webToUnrealRounded([from.x, from.y, from.z]), spotCm: webToUnrealRounded([spot.x, spot.y + G.standY, spot.z]),
          yaw: r6(Math.atan2(spot.x - from.x, spot.z - from.z)), kind: spot.kind });
      }
    }
    gulls.push(row);
  }
  // poses from the web's own roost and circle for the test: per low gull the middle of a glide and of a stand, and a circling moment
  const checks = [], pose = (i, t0, what) => {
    const t = r2(t0), p = { on: false }; // (the pose at the rounded moment the test sets)
    if (roost && i < birds.low) roost.pose(i, t, p);
    let x, y, z, yaw, pitch = 0, bank, fold = 0;
    if (p.on) ({ x, y, z, yaw, pitch, bank, fold } = p);
    else {
      const j = i * 4, ph = a[j] + t * a[j + 3], s = Math.sign(a[j + 3]);
      x = c.x + Math.cos(ph) * a[j + 1]; z = c.z + Math.sin(ph) * a[j + 1]; y = a[j + 2] + Math.sin(t * S.bobHz + a[j] * S.seedPhase) * S.bobAmplitude;
      yaw = Math.atan2(-Math.sin(ph) * s, Math.cos(ph) * s); bank = -s * BIRDS.bank + Math.sin(t * S.bankRate + a[j]) * S.bankSway;
    }
    checks.push({ gull: i, what, t, cm: webToUnrealRounded([x, y, z]), rot: birdRotator(yaw, pitch, bank), fold: r2(fold), standing: !!p.standing,
      kind: p.on ? roost.cycle(i, t)?.spot.kind ?? null : null });
  };
  for (let i = 0; i < birds.count; i++) {
    const cy = gulls[i].cycles.filter((q) => q.t0 > 10 * 3600 && q.t0 < 16 * 3600); // daylight hours
    if (cy.length) {
      const q = cy[0], bank = cy.find((r) => r.kind === 'bank');
      pose(i, (q.t0 + q.land) / 2, 'glide'); pose(i, (q.land + q.up) / 2, 'stand');
      if (bank) pose(i, (bank.land + bank.up) / 2, 'stand');
      pose(i, (q.up + q.end) / 2, 'rise');
    }
    pose(i, 13 * 3600 + 17.3 * i, 'circle');
  }
  return {
    centreCm: webToUnrealRounded([c.x, 0, c.z]), farCm: BIRDS.far * 100, sizeCm: roundCm(BIRDS.span * 100), flapHz: BIRDS.flap,
    landFlapHz: G.flapHz, bank: BIRDS.bank, bob: { hz: S.bobHz, cm: S.bobAmplitude * 100, seedPhase: S.seedPhase },
    glideGate: S.glideGate, glideRate: S.glideRate, bankSway: S.bankSway, bankRate: S.bankRate, takeoff: G.takeoff, flushCm: G.flush * 100,
    flushUpCm: 600, cloudy: SKYLAYER.cloudy, day: GULL_DAY, spots: (roost?.spots ?? []).length, gulls, checks,
    source: 'src/birds.js Birds (seeds, setupLife, update, vert); src/birdflock.js gullSpots, GullRoost; src/config.js BIRDS, GULL_SURFACE, BIRD_LIFE.gull',
  };
}
