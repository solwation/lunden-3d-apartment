// #2348: how a figure aims the weapon it holds (src/avataraim.js, src/ghosts.js animate), for Unreal.
//
//   node tools/unreal-engine/avatar-aim.mjs [--check]
//
// writes tools/unreal-engine/avatar-aim.json: per weapon the web's arm targets at gaze pitch 0 (web figure frame: x its left,
// y up, z forward, m), how they move with the pitch (y + sinM sin p, z + reachM (cos p - 1); the elbows' y + poleSinM sin p),
// the torso's lean per pitch, the saber's cut and reference samples of the web's own aimPose, which the Unreal test compares
// with the figure's wrists. The formula is checked here against aimPose over the whole pitch range.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const OUT = path.join(ROOT, 'tools/unreal-engine/avatar-aim.json');
const src = (name) => import(pathToFileURL(path.join(ROOT, 'src', name)).href);
const { AVATAR_AIM: A } = await src('config.js');
const { aimPose, aimKind } = await src('avataraim.js');
const G = await src('avatargrip.js');
const { armTarget } = await src('avatar.js');

const round = (v) => Math.round(v * 1e4) / 1e4 + 0;
const vec = (a) => a.map(round);
const side = (o) => (o ? { at: vec(o.at), pole: vec(o.pole) } : null);
const ghosts = fs.readFileSync(path.join(ROOT, 'src/ghosts.js'), 'utf8');
const literal = (re) => { const m = ghosts.match(re); if (!m) throw new Error(`src/ghosts.js changed: ${re}`); return m.slice(1).map(Number); };
// the ordinary armed hand, and the saber's cut on it (`swing` kinds keep them; aimPose leaves their arms alone)
const [lift] = literal(/hands\.R = armTarget\.forward\(-1, ([\d.]+)\);\s*hands\.R\.at\[0\]/);
const [cutX, cutY] = literal(/hands\.R\.at\[0\] \+= ([\d.]+) \* sw; hands\.R\.at\[1\] \+= ([\d.]+) \* sw;/);
const [propPitch, propYaw] = literal(/this\.prop\.rotation\.set\((-[\d.]+) \* sw \+ \(aim\.R \? aim\.tilt : 0\), ([\d.]+) \* sw, 0\)/);
const [swingSeconds] = literal(/const SWING = ([\d.]+)/);

const items = Object.keys(A.byWeapon).filter((key) => key !== 'web').map((key) => {
  const kind = aimKind(key), K = A.kinds[kind], aims = kind !== 'swing';
  const zero = aimPose(key, 0);
  const item = {
    key, kind, grip: G.gripFor('', key), carryLean: 0,
    R: side(aims ? zero.R : armTarget.forward(-1, lift)), L: side(zero.L),
    sinM: aims ? K.R.reach : 0, reachM: aims ? K.R.reach : 0,
    lSinM: K.L?.reach ?? 0, lReachM: K.L?.reach ?? 0,
    poleSinM: 0, lean: aims ? K.lean : 0, tilt: aims, swingM: aims ? [0, 0, 0] : [cutX, cutY, 0], samples: [],
  };
  if (aims) item.poleSinM = round(aimPose(key, 1).R.pole[1] - zero.R.pole[1]) / Math.sin(1);
  item.poleSinM = round(item.poleSinM);
  for (const degrees of [-35, 35, 80]) {
    const p = degrees * Math.PI / 180, got = aimPose(key, p);
    if (!aims) break;
    const q = Math.max(-A.pitchLimit, Math.min(A.pitchLimit, p));
    for (const [hand, sin, reach] of [['R', item.sinM, item.reachM], ['L', item.lSinM, item.lReachM]]) {
      if (!got[hand]) continue;
      const want = [item[hand].at[0], item[hand].at[1] + sin * Math.sin(q), item[hand].at[2] + reach * (Math.cos(q) - 1)];
      if (want.some((v, i) => Math.abs(v - got[hand].at[i]) > 2e-4)) throw new Error(`aimPose changed: ${key} ${hand} at ${degrees}`);
      if (Math.abs(item[hand].pole[1] + item.poleSinM * Math.sin(q) - got[hand].pole[1]) > 2e-4) throw new Error(`aimPose changed: ${key} pole`);
    }
    if (Math.abs(got.lean - item.lean * q) > 1e-6 || Math.abs(got.tilt - q) > 1e-6) throw new Error(`aimPose changed: ${key} lean / tilt`);
    item.samples.push({ pitch: degrees, R: side(got.R), L: side(got.L), lean: round(got.lean), tilt: round(got.tilt) });
  }
  return item;
});

const json = JSON.stringify({ formatVersion: 1, writer: 'tools/unreal-engine/avatar-aim.mjs', pitchLimit: A.pitchLimit,
  cut: { seconds: swingSeconds, propPitch, propYaw }, items }, null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (!fs.existsSync(OUT) || fs.readFileSync(OUT, 'utf8').replaceAll('\r\n', '\n') !== json) {
    console.error('avatar-aim.json is stale: run node tools/unreal-engine/avatar-aim.mjs');
    process.exit(1);
  }
  console.log('avatar-aim.json is current.');
} else {
  fs.writeFileSync(OUT, json);
  console.log('Wrote avatar-aim.json.');
}
