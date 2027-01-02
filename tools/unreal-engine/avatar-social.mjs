// #2672: pure web -> Unreal contract for greeting another player and the greeter's wave (src/ghosts.js greet / wave,
// src/avatar.js armTarget.up, src/config.js GHOSTS, HUG, KISS; cloudflare/players.js PLAYERS.greetPhrases). #2957: GHOST_CAT.
//
//   node tools/unreal-engine/avatar-social.mjs [--check]
//
// Writes tools/unreal-engine/avatar-social.json: the greeting lines (an index on the wire, never text), the client's
// pause between greetings, the wave's length and arm target, and reference samples of the web's own right-hand target
// over the wave that the Unreal test compares with BPC_LundenLook.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const OUT = path.join(ROOT, 'tools/unreal-engine/avatar-social.json');
const check = process.argv.includes('--check');

globalThis.self ??= globalThis;
const C = await import(pathToFileURL(path.join(ROOT, 'src/config.js')).href);
const { armTarget } = await import(pathToFileURL(path.join(ROOT, 'src/avatar.js')).href);
const { SH, HIP } = await import(pathToFileURL(path.join(ROOT, 'src/olof.js')).href);
const W = await import(pathToFileURL(path.join(ROOT, 'src/conversationwire.js')).href);
const { hugAmount } = await import(pathToFileURL(path.join(ROOT, 'src/hug.js')).href);
const { kissAmount, kissRole } = await import(pathToFileURL(path.join(ROOT, 'src/kiss.js')).href);
const { idleHands } = await import(pathToFileURL(path.join(ROOT, 'src/avataridle.js')).href);
const { reactionPose, mixHand } = await import(pathToFileURL(path.join(ROOT, 'src/reactpose.js')).href);

// src/ghosts.js animate(): `hands.R = armTarget.up(-1, (G.wave - this.waveT) * 11)` (the rate is a literal there)
const ghosts = fs.readFileSync(path.join(ROOT, 'src/ghosts.js'), 'utf8');
const rateMatch = ghosts.match(/armTarget\.up\(-1, \(G\.wave - this\.waveT\) \* ([\d.]+)\)/);
if (!rateMatch) throw new Error('avatar-social: src/ghosts.js no longer waves with armTarget.up(-1, (G.wave - waveT) * rate)');
const phaseRate = Number(rateMatch[1]);
// cloudflare/players.js PLAYERS.greetPhrases: the room's bound on the phrase index (the embraces use reserved ones)
const players = fs.readFileSync(path.join(ROOT, 'cloudflare/players.js'), 'utf8');
const phrasesMatch = players.match(/greetPhrases:\s*(\d+)/);
if (!phrasesMatch) throw new Error('avatar-social: cloudflare/players.js has no PLAYERS.greetPhrases');

const round6 = (v) => Math.round(v * 1e6) / 1e6;
const r3 = (a) => a.map(round6);
const at0 = armTarget.up(1, 0), at90 = armTarget.up(1, Math.PI / 2);
const wave = C.GHOSTS.wave;
const samples = [0, 0.1, 0.4, 1, 1.7, wave - 0.05].map((t) => {
  const h = armTarget.up(-1, t * phaseRate);
  return { t: round6(t), at: r3(h.at), pole: r3(h.pole) };
});

// src/ghosts.js choices(): the row words of another player's menu (the verbs before the name)
const labelsMatch = ghosts.match(/const labels = \{ greet: '([^']+)', hug: '([^']+)', kiss: '([^']+)' \}/);
if (!labelsMatch) throw new Error('avatar-social: src/ghosts.js choices() no longer has its labels table');
// src/conversation.js rows(): the talk row, the conversation and reply rows, back, and Conversation.reason's words
const conv = fs.readFileSync(path.join(ROOT, 'src/conversation.js'), 'utf8');
const words = (re, what) => { const m = conv.match(re); if (!m) throw new Error('avatar-social: src/conversation.js: ' + what); return m[1]; };
if (!/\{ reason: '[^']+' \}\), \.\.\.\(id === 'greet'/.test(ghosts)) throw new Error('avatar-social: src/ghosts.js choices() lost its too-far reason');
const H = C.HUG;
const hugSamples = [0, 0.35, 0.7, 1.3, 1.9, 2.25, H.duration - 0.05, H.duration].map((t) => ({ t: round6(t), amount: round6(hugAmount(t)) }));
const K = C.KISS;
const kissSamples = [0, 0.4, K.contact, 1.0, K.release, 1.7, K.duration - 0.05, K.duration].map((t) => ({ t: round6(t), amount: round6(kissAmount(t)) }));
// #2995: src/kiss.js kissRole: exactly one of the words (any case) in the name; reference names with their roles
const roleNames = ['Sarah', 'olof', 'SARAH-Olof', 'Olofsdotter', 'Sarahs', 'Anna', '', 'sara'];
// #2995: src/ghosts.js updateHugs / updateKisses: a partner who walks off (past serverRange), leaves or draws a weapon ends it
if (!/updateHugs\(now\) \{[\s\S]*?canHug\(from, to, HUG\.serverRange\)[\s\S]*?this\.weapon\(\) : a\.h\)/.test(ghosts))
  throw new Error('avatar-social: src/ghosts.js updateHugs no longer lets go on distance and weapons');

const adultCm = C.AVATAR_HEIGHT.adult;
if (W.childHeight(adultCm) || !W.childHeight(adultCm - 1)) throw new Error('avatar-social: conversationwire.js childHeight no longer ends at AVATAR_HEIGHT.adult');
const between = (cm) => round6((C.avatarProportions(cm).body + C.avatarProportions(cm - 1).body) / 2);
const grownScale = between(C.AVATAR_HEIGHT.grown); // #3489: a marked grown-up is at least this tall
const childScale = round6((C.avatarProportions(adultCm).body + C.avatarProportions(adultCm - 1).body) / 2);

const out = {
  formatVersion: 1,
  what: 'Greeting another player (#673) and the greeter\'s wave, for the Unreal port (#2672). Positions in metres in the web figure\'s frame: x its left, y up, z forward, floor at 0.',
  greet: {
    hello: C.GHOSTS.hello,
    every: C.GHOSTS.greetEvery,
    phrases: Number(phrasesMatch[1]),
    reserved: { hug: C.HUG.phrase, kiss: C.KISS.phrase },
  },
  wave: {
    seconds: wave,
    phaseRate,
    // armTarget.up(side, phase): at = [side * (x + amp * sin(phase)), y, z], pole = [side * px, py, pz]
    up: { x: round6(at0.at[0]), amp: round6(at90.at[0] - at0.at[0]), y: round6(at0.at[1]), z: round6(at0.at[2]), pole: r3(at0.pole) },
    // the right shoulder joint standing (src/olof.js BONES.shoulderR on the hips at HIP): the target is placed relative
    // to the figure's actual shoulder, so it follows the body down as the web's `held` hand does
    shoulder: r3([-SH[0], HIP + SH[1], 0]),
    samples,
  },
  // src/ghosts.js choices + src/conversation.js rows: main page (talk, hug[, kiss]), talk page (greet, conversation[,
  // reply], back), conversation page (the kinds, back); E runs the marked row, 1-n pick, the wheel moves the mark
  menu: {
    reach: C.HOLD.reach,
    labels: { greet: labelsMatch[1], hug: labelsMatch[2], kiss: labelsMatch[3],
      talk: words(/row\('talk', `([^$`]+) \$\{g\.name\}`/, 'talk row'),
      conversation: words(/row\('conversation', '([^']+)'/, 'conversation row'),
      reply: words(/row\('reply', '([^']+)'/, 'reply row'),
      back: words(/row\('talk-back', '([^']+)'/, 'back row') },
    reasons: { near: (ghosts.match(/\{ reason: '([^']+)' \}\), \.\.\.\(id === 'greet'/) ?? [])[1],
      server: words(/return '(samtal kräver[^']+)'/, 'server reason'),
      armed: words(/return '(gå närmare utan vapen)'/, 'armed reason'),
      pending: words(/return '(vänta på bekräftelse)'/, 'pending reason'),
      soon: words(/'(vänta ett ögonblick)'/, 'soon reason') },
    notices: { unconfirmed: words(/this\.notice\('(Samtalet kunde[^']+)'\)/, 'unconfirmed notice'),
      stale: words(/this\.notice\('(Den repliken[^']+)'\)/, 'stale notice') },
  },
  // src/conversation.js / conversationwire.js / cloudflare/roomconversation.js: fixed lines by id, never text
  conversation: {
    version: C.CONVERSATION.version, range: C.CONVERSATION.range, serverRange: C.CONVERSATION.serverRange,
    every: C.CONVERSATION.everyMs / 1000, reply: C.CONVERSATION.replyMs / 1000, pending: C.CONVERSATION.pendingMs / 1000,
    // #3472: the kinds nobody uses with a child, and the figure scale (BP_LundenAvatar.HeightScale) below which a figure is one:
    // halfway between the last child's cm and the first adult's (src/conversationwire.js childHeight)
    adultOnly: Object.keys(W.CONVERSATION_LINES).filter(W.flirtKind), childScale, childCm: C.AVATAR_HEIGHT.adult, grownScale,
    kinds: W.CONVERSATION_KINDS, labels: W.CONVERSATION_LABELS, lines: W.CONVERSATION_LINES,
  },
  // src/hug.js, src/ghosts.js startHug / poseHug: the room's accepted hug (receipt id) on both players for `duration` s
  hug: {
    phrase: H.phrase, range: H.range, serverRange: H.serverRange, gap: H.gap, duration: H.duration, contact: H.contact,
    release: H.release, line: H.line, hands: H.hands, pole: H.pole, head: H.head,
    samples: hugSamples,
  },
  // #2995: src/kiss.js, src/ghosts.js startKiss / updateKisses, src/avatar.js update(kiss, kissReach, kissLift): the room's
  // accepted kiss (KISS.phrase, a complementary Sarah/Olof pair only) for `duration` s at kissAmount; reach = (distance -
  // faceGap) / (range - faceGap) clamped 0 … 1; at contact - hum the sound (sfx.kiss within soundRange of the eye), at
  // contact the hearts (Hearts(KISS.hearts, KISS.scale)) and the initiator's love (+1 `love`, receipts deduplicated)
  kiss: {
    phrase: K.phrase, range: K.range, serverRange: K.serverRange, duration: K.duration, contact: K.contact, release: K.release,
    lean: K.lean, head: K.head, forward: K.forward, faceGap: K.faceGap, mouthHeight: K.mouthHeight, line: K.line,
    // #3207: the pout (src/avatar.js uKiss x the vertex weight `pucker`: x narrowed by `narrow`, pushed forward `pucker` m)
    pucker: K.pucker, narrow: K.narrow,
    soundRange: K.soundRange, hum: K.hum, hearts: K.hearts, scale: K.scale,
    // src/pingping.js Hearts: life 1.6 s, 0.03 s apart; the points' size 0.045 x scale (screen-sized: at the player's fov,
    // as tools/unreal-engine/river-duck-day.mjs sizes the ducks' hearts)
    heartLife: 1.6, heartStagger: 0.03, heartCm: round6(0.045 * K.scale * Math.tan(C.PLAYER.fov * Math.PI / 360) * 100),
    sound: { humHz: K.humHz, humGain: K.humGain, overtoneGain: K.overtoneGain, smackHz: K.smackHz, smackQ: K.smackQ,
      smackGain: K.smackGain, smackDuration: K.smackDuration, smackAttack: K.smackAttack, popDuration: K.popDuration,
      popHz: K.popHz, popGain: K.popGain, soundGain: K.soundGain },
    samples: kissSamples,
    roles: roleNames.map((name) => ({ name, role: kissRole(name) })),
  },
  // #2957: src/ghostcat.js GhostCat.hands (src/config.js GHOST_CAT): a carried cat's cradle, the palms beneath its sides at
  // +-gripWidth (x the cat's size), gripY up and gripZ ahead; the left elbow towards `elbow`, the right one mirrored
  carryCat: { gripWidth: C.GHOST_CAT.gripWidth, gripY: C.GHOST_CAT.gripY, gripZ: C.GHOST_CAT.gripZ, elbow: C.GHOST_CAT.elbow },
};

// #2996: the BIO reactions (src/reactpose.js reactionPose, src/config.js REACT, cloudflare/players.js PLAYERS.reactions):
// the hands' targets relative to the hips [y, z] at phase 0 (sn = 0; the small per-phase wobble of the cry's and the
// scream's hands is left out) and reference poses the Unreal test compares with BPC_LundenLook
const R = C.REACT;
// (src/avatar.js update: the reaction's hips are [HIP - 0.02, CR.hipForward x crouch]; standing, crouch 0)
if (!fs.readFileSync(path.join(ROOT, 'src/avatar.js'), 'utf8').includes('reactionPose(react.kind, react.age, [HIP - 0.02, CR.hipForward * c])'))
  throw new Error('avatar-social: src/avatar.js no longer poses a reaction around [HIP - 0.02, CR.hipForward * c]');
const reactionsMatch = players.match(/^\s*reactions:\s*(\d+)/m);
if (!reactionsMatch || Number(reactionsMatch[1]) !== R.kinds.length) throw new Error('avatar-social: PLAYERS.reactions no longer matches REACT.kinds');
// #3210: the fallback voice when no recording exists (src/main.js onSelfReact / ghosts.onReact: greet.say's pitch per kind and rate are literals there),
// baked into tools/unreal-engine/voice/ by bake-react-voice.ps1
const mainText = fs.readFileSync(path.join(ROOT, 'src/main.js'), 'utf8');
const voiceRe = /K\.line, \{ pitch: K\.id === 'scream' \? ([\d.]+) : K\.id === 'laugh' \? ([\d.]+) : ([\d.]+), rate: ([\d.]+), voice: (?:0, name: leaderboard\.name|1, name: g\.name), take: K\.id \}/g;
const voiceMatches = [...mainText.matchAll(voiceRe)];
if (voiceMatches.length !== 2 || voiceMatches[0].slice(1).join() !== voiceMatches[1].slice(1).join())
  throw new Error('avatar-social: src/main.js no longer says a reaction line with one pitch per kind and one rate (onSelfReact, ghosts.onReact)');
const [, screamPitch, laughPitch, otherPitch, voiceRate] = voiceMatches[0].map(Number);
const voicePitch = (id) => (id === 'scream' ? screamPitch : id === 'laugh' ? laughPitch : otherPitch);
out.react = {
  duration: R.duration, ease: R.ease, every: R.every, hip: round6(HIP), hipDrop: 0.02,
  kinds: R.kinds.map((k, i) => {
    const p = reactionPose(i, 0, [0, 0]);
    return { id: k.id, label: k.label, key: k.keyLabel, hz: k.hz, head: k.head, lean: k.lean, shake: k.shake, mouth: k.mouth, line: k.line,
      voice: { pitch: voicePitch(k.id), rate: voiceRate },
      hands: { L: { at: r3(p.hands[0].at), pole: r3(p.hands[0].pole) }, R: { at: r3(p.hands[1].at), pole: r3(p.hands[1].pole) } },
      samples: [0.15, 0.9, 1.7, 3.3].map((t) => { const q = reactionPose(i, t, [0, 0]);
        return { t, amt: round6(q.amt), lean: round6(q.lean), head: round6(q.head), mouth: round6(q.mouth) }; }) };
  }),
};

// #3224: another player's sip / bite (src/avatarmouth.js mouthPose / mouthWeight, src/config.js MOUTH, SOUNDS.kinds): the right
// wrist to the mouth in the figure's frame (feet origin, x left, y up, z forward), the elbow's pole, the head tipped back and the
// torso leaned back by `head` / `lean` rad at full weight; the weight eases up over `up` and down over `down` of `dur` s
const { mouthWeight } = await import(pathToFileURL(path.join(ROOT, 'src/avatarmouth.js')).href);
for (const kind of ['sip', 'bite'])
  if (!C.SOUNDS.kinds.includes(kind)) throw new Error(`avatar-social: SOUNDS.kinds no longer has '${kind}'`);
out.mouth = {
  every: C.SOUNDS.every,
  kinds: ['sip', 'bite'].map((id) => { const M = C.MOUTH[id];
    return { id, dur: M.dur, up: M.up, down: M.down, head: M.head, lean: M.lean, hand: M.hand, pole: M.pole,
      samples: [0.1, 0.5, 0.9].map((t) => ({ t, w: round6(mouthWeight(id, t * M.dur)) })) }; }),
};

// #3026: the dances (src/config.js DANCE, src/avatar.js update: `dance` 1 floss, 2 Gangnam Style): the numbers the Unreal pose
// is written from, and reference poses at full weight from the web's own flossArm / gangnamHands: each hand from the hips
// as the dance has moved them, the hips' sway and drop, each foot's lift and step (m, figure frame)
const avatarText = fs.readFileSync(path.join(ROOT, 'src/avatar.js'), 'utf8').replace(/\r\n/g, '\n');
for (const line of ['const flossSway = -flossSn * FL.hipSway * fa, flossBob = FL.bob * (1 - Math.cos(2 * flossPh)) / 2 * fa;',
  'const gBob = gp ? (GN.squat + GN.bounce * Math.abs(Math.cos(gPh))) * ga : 0;', 'gPh = this.time * GN.hz * Math.PI;',
  'f[0] += (side * GN.footX - f[0]) * ga; f[1] += GN.lift * up * ga; f[2] += GN.footFwd * up * ga;', 'FL.lean * fa + GN.lean * ga'])
  if (!avatarText.includes(line)) throw new Error('avatar-social: src/avatar.js no longer dances with: ' + line);
const grab = (start) => { const i = avatarText.indexOf(start), j = avatarText.indexOf('\n};\n', i); if (i < 0 || j < 0) throw new Error('avatar-social: no ' + start); return avatarText.slice(i, j + 4); };
const MathUtils = { smoothstep: (x, lo, hi) => { const t = Math.min(1, Math.max(0, (x - lo) / (hi - lo))); return t * t * (3 - 2 * t); } };
const { flossArm, gangnamHands } = new Function('DANCE', 'HIP', 'SH', 'THREE', 'mixHand',
  grab('const flossArm = ') + '\n' + grab('const gangnamHands = ') + '\nreturn { flossArm, gangnamHands };')(C.DANCE, HIP, SH, { MathUtils }, mixHand);
const danceSample = (kind, t) => {
  const F = C.DANCE.floss, G = C.DANCE.gangnam, ph = t * F.hz * Math.PI * 2, gph = t * G.hz * Math.PI, rest = HIP - 0.02;
  const sway = kind === 1 ? -Math.sin(ph) * F.hipSway : 0, drop = kind === 1 ? F.bob * (1 - Math.cos(2 * ph)) / 2 : G.squat + G.bounce * Math.abs(Math.cos(gph));
  const hands = kind === 1 ? [flossArm(1, 1, Math.sin(ph), Math.cos(ph)), flossArm(-1, -1, Math.sin(ph), Math.cos(ph))] : gangnamHands(t, gph, rest - drop + SH[1] * 0.98);
  const up = (side) => kind === 1 ? 0 : Math.max(0, side * Math.sin(gph));
  return { t, sway: round6(sway), drop: round6(drop), lift: r3([up(1) * G.lift, up(-1) * G.lift]),
    hands: hands.map((h) => r3([h.at[0] - sway, h.at[1] - (rest - drop), h.at[2]])) };
};
out.dance = {
  ease: C.DANCE.ease, stepAway: C.DANCE.stepAway, floss: C.DANCE.floss, gangnam: C.DANCE.gangnam, shoulder: r3([SH[0], SH[1] * 0.98]), stanceX: 0.11,
  samples: { floss: [0.1, 0.23, 0.36, 0.5].map((t) => danceSample(1, t)), gangnam: [0.5, 0.7, 5.2, 12.6].map((t) => danceSample(2, t)) },
};

// #2348: a standing figure's living rest (src/avataridle.js, src/config.js AVATAR_IDLE; src/avatar.js: on below the walk
// speed and AVATAR_MOTION.groundCrouch). Each gesture's wrist targets and elbow poles (L, R), the targets' y from the hips.
out.idle = {
  ...C.AVATAR_IDLE, walkSpeed: C.AVATAR.walkSpeed, groundCrouch: C.AVATAR_MOTION.groundCrouch,
  hands: Object.fromEntries(['cross', 'pockets', 'stretch'].map((kind) => [kind, idleHands(kind, 0, SH[1]).map((h) => ({ at: r3(h.at), pole: r3(h.pole) }))])),
};

const text = JSON.stringify(out, null, 2) + '\n';
if (check) {
  const old = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf8').replace(/\r\n/g, '\n') : '';
  if (old !== text) {
    console.error('avatar-social: tools/unreal-engine/avatar-social.json is stale; run node tools/unreal-engine/avatar-social.mjs');
    process.exit(1);
  }
  console.log('avatar-social: avatar-social.json matches the web');
} else {
  fs.writeFileSync(OUT, text);
  console.log(`avatar-social: wrote ${path.relative(ROOT, OUT)}`);
}
