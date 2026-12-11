// #2681: where src/boulesync.js playBoule lands a throw, read back from its own replay frames, for SharedBouleTests
// (unreal/Launcher/SharedBoule.cs computes the same flight for the game). stdin: [{ aim: [x, z], seed, from: [x, y, z],
// balls: [[id, x, z], …] }] (balls already on the court, after a valid jack); stdout: [{ index, land: [x, z], flight, start }].
import { BOULE as B } from '../../../src/config.js';
import { circle, freshBoule, playBoule } from '../../../src/boulesync.js';
import { BoulePhysics } from '../../../src/boulephysics.js';
import { COURTYARD } from '../../../src/config.js';

let input = '';
for await (const chunk of process.stdin) input += chunk;
const out = JSON.parse(input).map(({ aim, seed, from, balls = [] }) => {
  const start = freshBoule(3);
  if (balls.length) {
    start.rules.phase = 'ball'; start.rules.turn = 1;
    for (const [id, x, z] of balls) Object.assign(start.objects[id], { x, z, active: true });
  }
  const r = playBoule(start, { k: 't', aim }, seed, from, true);
  if (r.error) throw new Error(r.error);
  const before = start.objects.map((o) => o.active), index = r.frames[1].objects.findIndex((o, i) => o.active && !before[i]);
  const o = start.objects[index], b = new BoulePhysics({ ...B, court: COURTYARD.boule }).bounds(o.r);
  const tx = Math.min(b.x1, Math.max(b.x0, aim[0])), tz = Math.min(b.z1, Math.max(b.z0, aim[1]));
  const flight = B.flight + B.flightPerM * Math.hypot(tx - circle.x, tz - circle.z);
  const f = r.frames.find((x) => x.t > 0 && x.t < flight), u = f.t / flight, p = f.objects[index];
  return { index, land: [from[0] + (p.x - from[0]) / u, from[2] + (p.z - from[2]) / u], flight, start };
});
process.stdout.write(JSON.stringify(out));
