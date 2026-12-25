// #2348: another player's figure reaching for a door handle or a loose thing (src/avatarreach.js), for Unreal.
//
//   node tools/unreal-engine/avatar-reach.mjs [--check]
//
// writes tools/unreal-engine/avatar-reach.json: the web's REACH and crouch constants and reference samples of the web's
// own reachPose, which the Unreal test compares with BPC_LundenLook.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const OUT = path.join(ROOT, 'tools/unreal-engine/avatar-reach.json');
const src = (name) => import(pathToFileURL(path.join(ROOT, 'src', name)).href);
const { REACH, AVATAR_CROUCH: C } = await src('config.js');
const { reachPose } = await src('avatarreach.js');

const round = (v) => Math.round(v * 1e4) / 1e4 + 0;
const vec = (a) => a.map(round);
// figure frame: x its left, y up from the floor, z forward
const samples = [['handle', [-0.25, 1.0, 0.55]], ['low', [0.3, 0.2, 0.5]], ['floor', [-0.1, 0.02, 0.6]]].map(([name, local]) => {
  const p = reachPose(local, REACH.up + REACH.hold / 2);
  return { name, local, side: p.side, at: vec(p.hand.at), pole: vec(p.hand.pole), crouch: round(p.crouch), lean: round(p.lean), head: round(p.head) };
});
const json = JSON.stringify({ formatVersion: 1, writer: 'tools/unreal-engine/avatar-reach.mjs', reach: REACH,
  crouch: { lean: C.lean, hipDrop: C.hipDrop, hipForward: C.hipForward }, samples }, null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (!fs.existsSync(OUT) || fs.readFileSync(OUT, 'utf8').replaceAll('\r\n', '\n') !== json) {
    console.error('avatar-reach.json is stale: run node tools/unreal-engine/avatar-reach.mjs');
    process.exit(1);
  }
  console.log('avatar-reach.json is current.');
} else {
  fs.writeFileSync(OUT, json);
  console.log('Wrote avatar-reach.json.');
}
