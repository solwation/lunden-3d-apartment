// #3411: is swim-pose.json still what the web's figure does? The figure's files (src/avatar.js, olof.js, ghosts.js) change for
// heads, hair and clothes too, so their whole-file hashes say nothing about the swimming. What the port takes from them is
// checked by itself: the clips by a digest of their tracks (swim-pose-clips.json), the eases and rules by the lines below, the
// numbers by swim-pose.json. Its own file, since build_avatar_rig.py hashes swim-pose.mjs into the rig's stamp (an edit there
// means a rebuild in the editor); `swim-pose.mjs --check` stays the strict comparison, whole files included.
//   node tools/unreal-engine/swim-pose-check.mjs [--write]    (--write: the digests, after a run of swim-pose.mjs)
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { buildAvatarModel } from '../buildavatarglb.mjs';
import { CLIPS, KICKS, contract, swimClip } from './swim-pose.mjs';
import { followLines, settleSources } from './contract-sources.mjs';

const FIGURE = ['tools/buildavatarglb.mjs', 'src/avatar.js', 'src/olof.js', 'src/ghosts.js'];
const LINES = {
  'src/avatar.js': [
    "const kickMix = (u) => (u >= 1 ? 0 : Math.min(1, u * 8, (1 - u) * 5));",
    "swim ? 1 : 0, Math.min(1, dt * SW.ease));",
    "swim && speed > SW.strokeSpeed ? 1 : 0, Math.min(1, dt * 4));",
    "swim ? THREE.MathUtils.clamp(dive, 0, 1) : 0, Math.min(1, dt * DV.ease));",
    "dt * Math.PI * 2 * SW.strokeHz * st * THREE.MathUtils.clamp(speed / SWIM.speed, 0.6, 1.4);",
    "swimStroke() { if ((this.kickT ?? 9) > SWIM.kick.pause * 0.8) this.kickT = 0; }"],
  'src/ghosts.js': [
    "const wet = swimProbe && !this.pose && !this.gx && !this.bikeMesh && !this.air ? swimProbe(this.root.position) : null;",
    "const dive = wet ? this.crouch ?? 0 : 0;",
    "const top = wet.water - this.root.position.y - line * this.avatar.object.scale.y, deep = Math.min(top, SWIM.dive.eyeOverBed - line * this.avatar.object.scale.y);",
    "this.swimDy = amt * (top + (deep - top) * dv);",
    "if (wet) { vx -= wet.cx; vz -= wet.cz;",
    "if (wet && sp <= 8 && sp > SWIM.kick.avatar.over && sp - this.speed > SWIM.kick.avatar.jump) this.avatar.swimStroke();",
    "if (wet) sink(this.avatar.swimAmt, this.avatar.swimLine, this.avatar.diveAmt);"],
};

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const digestFile = new URL('./swim-pose-clips.json', import.meta.url);

/** Each clip's digest: its tracks to 0.1 mm / 1e-4 of a quaternion, so another platform's last decimals do not count. */
const digests = Object.fromEntries([...CLIPS, ...KICKS].map((c) => {
  const { clip } = swimClip(c, buildAvatarModel().bones);
  const rows = clip.tracks.map((t) => t.name + [...t.values].map((v) => Math.round(v * 1e4) / 1e4 || 0).join());
  return [c.name, createHash('sha256').update(rows.join('\n')).digest('hex')];
}));
if (process.argv.includes('--write')) fs.writeFileSync(digestFile, JSON.stringify(digests, null, 1) + '\n');

for (const [file, lines] of Object.entries(LINES)) followLines(file, read(file), lines, 'swim-pose.mjs, peer_swim.py and build_avatar_rig.py');
const kept = JSON.parse(fs.readFileSync(digestFile, 'utf8')), changed = Object.keys(digests).filter((name) => digests[name] !== kept[name]);
if (changed.length) throw new Error(`the web's swimming clips changed (${changed.join(', ')}): run node tools/unreal-engine/swim-pose.mjs, then swim-pose-check.mjs --write, and rebuild the avatar rig`);
const stored = read('tools/unreal-engine/swim-pose.json');
if (JSON.stringify(settleSources(await contract(), stored, 'tools/unreal-engine/swim-pose.mjs', FIGURE), null, 1) + '\n' !== stored) throw new Error('swim-pose.json is stale: node tools/unreal-engine/swim-pose.mjs');
console.log('swim-pose.json is current');
