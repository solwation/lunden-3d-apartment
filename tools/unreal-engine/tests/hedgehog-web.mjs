// #3581: the web's HedgehogBrain (src/hedgehogbrain.js) played over scripted nights for hedgehog_brain_test.py: prints
// { rows, runs: [{ animal, start, seconds, people, worm, dawn, steps: [[st, x, z, yaw, act, rate], ...] }] }.
import { HEDGEHOGS as C } from '../../../src/config.js';
import { HedgehogBrain } from '../../../src/hedgehogbrain.js';
import { Hedgehogs } from '../../../src/hedgehogs.js';
import { hedgehogRows } from '../export-hedgehogs.js';

const MOUTH = 0.14, DT = 1 / 30;
// a made-up site: a path across the park's lawn, a slope, and some trees
const trees = [[-41, 24], [-39.6, 21.5], [-43, 27], [-36, 30], [2, 22], [-8, 23.4], [-70, 105]].map(([x, z]) => ({ x, z }));
const ok = (x, z) => !(z > 107.2 && z < 108.4) && x < 20, ground = (x, z) => 0.05 * x - 0.08 * Math.max(0, z - 60);
const rows = { ...hedgehogRows({ ground, trees, ok }, MOUTH), clips: [] };

// people: [s, x, z, low] relative to the animal's place at the start; between two rows somebody walks straight
const RUNS = [
  { animal: 0, start: 1e6, seconds: 240, people: [[0, 90, 90, 0]] },
  { animal: 1, start: 2.2e6, seconds: 90, people: [[0, 9, 0, 0], [5, 3, 0, 0], [30, 3, 0, 0], [31, 2, 0, 0], [60, 20, 0, 0]] }, // walks up, stands, comes nearer
  { animal: 2, start: 3.4e6, seconds: 80, people: [[0, 6, 2, 0], [4, 0.6, 0.2, 0], [12, 0.6, 0.2, 0], [20, 30, 2, 0]] }, // right up to it: it curls up
  { animal: 0, start: 4.1e6, seconds: 70, people: [[0, 2.1, 0, 1]], worm: [1.4, 1.1, 0.7] }, // somebody crouches with a worm beside them
  { animal: 1, start: 5.3e6, seconds: 60, people: [[0, -12, 3, 0], [10, 12, 3, 0]], worm: [-2, -0.6, 2.1] }, // somebody runs past
  { animal: 1, start: 7.7e6, seconds: 60, people: [[0, 6, 1, 0], [3, 2.6, -1.3, 0], [5, 2.6, 1.3, 0], [7, 2.6, -1.3, 0], [9, 2.6, 1.3, 0], [11, 2.6, -1.3, 0], [13, 30, 3, 0]] }, // paces beside it: it runs off
  { animal: 2, start: 6.2e6, seconds: 160, people: [[0, 5, 5, 1]], dawn: 20 }, // it goes home
];
const at = (list, t) => {
  let i = 0; while (i < list.length - 1 && list[i + 1][0] <= t) i++;
  const a = list[i], b = list[i + 1] ?? a, k = b === a ? 0 : (t - a[0]) / (b[0] - a[0]);
  return { x: a[1] + (b[1] - a[1]) * k, z: a[2] + (b[2] - a[2]) * k, low: !!a[3] };
};
const runs = RUNS.map((run) => {
  const b = new HedgehogBrain(C.animals[run.animal], run.animal, { trees, ok, mouth: MOUTH * C.animals[run.animal].size });
  const from = b.scheduled(C.epoch + run.start), seen = { seen: new Map() }, steps = [], people = run.people.map(([t, x, z, low]) => [t, x + from.x, z + from.z, low]);
  let worm = run.worm ? { id: 'w', x: run.worm[0] + from.x, z: run.worm[1] + from.z, yaw: run.worm[2], length: 0.1 } : null;
  const where = worm && [worm.x, worm.z, worm.yaw], events = [];
  for (let i = 0; i * DT < run.seconds; i++) {
    const p = at(people, i * DT), d = Math.hypot(b.x - p.x, b.z - p.z), night = !(run.dawn && i * DT >= run.dawn);
    seen.people = () => [{ id: 'me', ...p }];
    const list = Hedgehogs.prototype.watch.call(seen, DT);
    const said = b.update(DT, { now: C.epoch + run.start + i * DT, night, people: d < 60 ? list : [], unseen: d > C.unseen || (d > 2 && -(b.z - p.z) / d < 0.2), // (the eye looks north)
      worm: (x, z, r, id = null) => (worm && Math.hypot(worm.x - x, worm.z - z) < r ? worm : null) });
    if (said) events.push([said, i]);
    if (said === 'bite') worm = null;
    steps.push([b.st, b.x, b.z, b.yaw, b.act, b.rate]);
  }
  return { ...run, people, worm: where, events, steps };
});
console.log(JSON.stringify({ rows, dt: DT, runs }));
