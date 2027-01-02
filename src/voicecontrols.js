// #3588. The mirror keeps one undo step per drag, including a change made by typing.
import { initAudio, isMuted } from './audio.js';
import { decodeVoice, encodeVoice, speakers, voiceControls, voiceFor } from './avatarvoice.js';
import { playVoice } from './voiceplay.js';

export function addVoiceControls(panel, { change, preview }) {
  const section = document.createElement('section');
  section.className = 'customizer-section';
  section.innerHTML = `<label class="customizer-select">Röst<select id="avatar-voice"></select></label>
    <div class="voice-buttons"><button type="button" id="voice-listen">Provlyssna</button>
    <button type="button" id="voice-reset">Återställ röst</button></div>
    <p class="voice-status" role="status"></p>`;
  panel.append(section);
  const select = section.querySelector('select'), listen = section.querySelector('#voice-listen');
  const status = section.querySelector('[role=status]');
  for (const { id, name } of speakers) select.add(new Option(name, id));

  let selected, actual, turn, frame, lastPaint;
  function paint(now) {
    // Don't redraw the full figure while loading, or queue every frame on a slow GPU.
    const view = preview();
    if (view?.avatar && turn.state === 'playing' && now - lastPaint >= 40) {
      lastPaint = now;
      view.avatar.updateMouth(.04);
      view.paint();
    }
    frame = requestAnimationFrame(paint);
  }
  function stop() {
    if (turn) {
      turn.stop();
      turn = null;
      cancelAnimationFrame(frame);
      const view = preview();
      if (view?.avatar) {
        view.avatar.stopTalking();
        view.avatar.updateMouth(1);
        view.paint();
      }
    }
    listen.textContent = 'Provlyssna';
    status.textContent = '';
  }
  listen.addEventListener('click', () => {
    if (turn) return stop();
    if (isMuted()) { status.textContent = 'Slå på ljudet i spelet för att lyssna.'; return; }
    initAudio();
    const playing = playVoice(actual, 'hi', { replace: true });
    if (!playing) { status.textContent = 'Ingen inspelning tillgänglig.'; return; }
    turn = playing;
    listen.textContent = 'Stoppa';
    preview()?.avatar?.followVoice(turn);
    lastPaint = 0;
    frame = requestAnimationFrame(paint);
    playing.ended.then(reason => {
      if (turn !== playing) return;
      stop();
      if (reason === 'failed') status.textContent = 'Kunde inte spela upp rösten. Försök igen.';
    });
  });
  select.addEventListener('change', () => change(encodeVoice(select.value, selected.settings)));
  section.querySelector('#voice-reset').addEventListener('click', () => change(''));
  const sliders = voiceControls.map(({ key, label, min, max, step }) => {
    const scale = key === 'pitch' ? 1 : 100;
    const row = document.createElement('div'), title = document.createElement('span'), slider = document.createElement('input');
    row.className = 'customizer-slider';
    title.textContent = label;
    Object.assign(slider, { type: 'range', id: 'voice-' + key, min: min * scale, max: max * scale, step: step * scale });
    slider.setAttribute('aria-label', label);
    slider.dataset.unit = scale === 1 ? 'st' : '%';
    slider.addEventListener('input', () => change(encodeVoice(selected.id, { ...selected.settings, [key]: Number(slider.value) / scale })));
    row.append(title, slider);
    section.append(row);
    return () => { slider.value = Math.round(selected.settings[key] * scale); };
  });
  function show(look, name) {
    stop();
    selected = decodeVoice(look.voice);
    actual = voiceFor(look, name);
    select.value = selected.id;
    const automatic = speakers.find(v => v.id === voiceFor({ ...look, voice: '' }, name).id);
    select.options[0].text = automatic?.id ? 'Automatisk · ' + automatic.name : 'Automatisk · barn';
    if (!actual.id) status.textContent = 'Barnrösten finns ännu inte inspelad.';
    for (const update of sliders) update();
  }
  return { show, stop };
}
