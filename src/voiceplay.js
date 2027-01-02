// #3588. Preview and world share the master mute and Foundry's cap.
// The catalogue is local. No MP3 is requested before a line is actually played.
import { audioParts, isMuted } from './audio.js';
import { createVoicePlayer } from './realism-foundry-3d/voice-player.js';
import { voiceLine } from './avatarvoice.js';

let player;
export function playVoice({ id, settings }, line, { position, volume = 1, replace = false } = {}) {
  const url = voiceLine(id, line), audio = audioParts();
  if (!url || !audio || isMuted()) return null;
  return playSource(url, { settings, position, volume, replace });
}

function playSource(url, { settings, position, volume, replace, signal }) {
  const { ctx, master } = audioParts();
  player ??= createVoicePlayer(ctx, { output: master });
  const output = ctx.createGain();
  output.gain.value = .45 * volume; // headroom even for raised voices
  output.connect(master);
  const turn = player.play(url, { ...settings, output, position, replace, signal });
  turn.ended.then(() => setTimeout(() => output.disconnect(), 3000)); // allow the room to ring
  return turn;
}

// Decode both parts before starting. A slow connection must not split a time or
// weather report halfway through. The speaker can be silenced even during a fetch.
export async function playAnswer(urls, position, signal, clock = false) {
  const audio = audioParts();
  if (!audio || !urls.length || isMuted() || signal.aborted) return false;
  const { ctx, master } = audio;
  player ??= createVoicePlayer(ctx, { output: master });
  const parts = await Promise.all(urls.map(url => player.prepare(url, {}, signal)));
  if (isMuted() || signal.aborted) return false;
  // Piper appends 150 ms of silence after each sentence. A clock prefix ends mid-sentence.
  const gap = clock && parts.length === 2 ? Math.round(.15 * ctx.sampleRate) : 0;
  const joined = ctx.createBuffer(1, parts.reduce((n, p) => n + p.length, 0) - gap, ctx.sampleRate);
  let at = 0;
  for (const part of parts) {
    joined.copyToChannel(part.getChannelData(0), 0, at);
    at += part.length - gap;
  }
  const turn = playSource(joined, { position, volume: 1, signal });
  return (await turn.ended) !== 'failed';
}
