// The web's introduction and control help for the Windows game (#2716, part of #2361 and #2327).
// Writes help-contract.json from index.html (#overlay's highlights, #instructions' keyboard rows) and src/main.js (the start
// and pause texts showMenu sets), and the Windows help: one row per control the Windows game actually has, each tied to the
// web row it adapts (`web`, or null for a Windows-only control) and to the build lines that bind its keys (`unreal`: file
// and a line that must be there). Every web keyboard row is either adapted or listed in `notPorted` with the reason.
// build_ui.py reads the JSON for the menu's texts and its Kontroller page; test_help.py checks the page and plays the keys.
// `node tools/unreal-engine/help-contract.mjs --check` fails when the web's texts or rows or any binding line changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (input) => createHash('sha256').update(input).digest('hex');
const html = read('index.html'), main = read('src/main.js');
const plain = (s) => s.replace(/<[^>]+>/g, '').replace(/&amp;/g, '&').replace(/&gt;/g, '>').replace(/&lt;/g, '<').replace(/\s+/g, ' ').trim();

// The introduction: what the web's start overlay says to a visitor (main.js showMenu overrides the static kicker), and the
// pause variant.
const quoted = (key) => {
  const m = main.match(new RegExp(`if \\(${key}\\) ${key}\\.textContent = '([^']*)';`, 'g'));
  if (!m || m.length !== 2) throw new Error(`src/main.js showMenu no longer sets ${key} for pause and start`);
  return m.map((line) => line.match(/= '([^']*)'/)[1]); // [pause, start]
};
const [pauseKicker, startKicker] = quoted('kicker'), [pauseTitle, startTitle] = quoted('title'), [pauseDesc, startDesc] = quoted('desc');
const highlights = [...(html.match(/<div class="welcome-highlights">(.*?)<\/div>/)?.[1] ?? '').matchAll(/<span>([^<]*)<\/span>/g)].map((m) => m[1]);
if (highlights.length !== 3) throw new Error('index.html #overlay .welcome-highlights changed');
// (a visitor first sees the static texts of #overlay; showMenu sets the same title and description and a shorter kicker only
// when it shows the start screen again, so the static kicker is the one of the first visit)
const staticText = (id) => plain(html.match(new RegExp(`<[^>]* id="${id}"[^>]*>(.*?)</`))?.[1] ?? '');
if (staticText('menu-title') !== startTitle || staticText('menu-desc') !== startDesc) throw new Error('index.html #overlay and src/main.js showMenu disagree');
const intro = { start: { kicker: staticText('menu-kicker'), title: startTitle, desc: startDesc, kickerAgain: startKicker },
  pause: { kicker: pauseKicker, title: pauseTitle, desc: pauseDesc },
  highlights, controlsButton: 'Inställningar & kontroller' };
if (!html.includes('Inställningar &amp; kontroller <span aria-hidden="true">↗</span>')) throw new Error('index.html #menu-settings changed');

// The web's keyboard help: #instructions' first .keys grid (the touch grid is the web's own: no touch in the Windows game).
const block = html.slice(html.indexOf('<div id="instructions" hidden>'), html.indexOf('<div class="keys touch-help">'));
const cells = [...block.matchAll(/<span>(.*?)<\/span><span>(.*?)<\/span>/g)].map((m) => ({ keys: plain(m[1]), action: plain(m[2]) }));
if (cells.length < 10) throw new Error('index.html #instructions changed shape');

// The Windows help. `web` is the index of the web row it adapts. `unreal` names lines in the build scripts that bind the
// keys; test_help.py plays every key with a `play` step.
const P = 'tools/unreal-engine/python/';
const WINDOWS = [
  { section: 'keyboard', keys: 'W A S D', action: 'gå', web: 0, play: 'move',
    unreal: [[P + 'build_player.py', '"Forward": "W", "Back": "S", "Left": "A", "Right": "D",']] },
  { section: 'keyboard', keys: 'Mus', action: 'titta', web: 1, play: 'look',
    unreal: [[P + 'build_player.py', '"LookX": "MouseX", "LookY": "MouseY", "Jump": "SpaceBar",']] },
  { section: 'keyboard', keys: 'Vänster Shift', action: 'spring', web: 2, play: 'run',
    unreal: [[P + 'build_player.py', '"Run": "LeftShift", "Crouch": "LeftControl",']] },
  { section: 'keyboard', keys: 'Vänster Ctrl', action: 'håll inne för att huka dig (sittande: res dig)', web: 3, play: 'crouch',
    unreal: [[P + 'build_player.py', '"Run": "LeftShift", "Crouch": "LeftControl",'],
      [P + 'rest_use.py', 'B=g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="LeftControl"))']] },
  { section: 'keyboard', keys: 'Mellanslag', action: 'hoppa (sittande: res dig)', web: null, play: 'jump',
    unreal: [[P + 'build_player.py', '"LookX": "MouseX", "LookY": "MouseY", "Jump": "SpaceBar",'],
      [P + 'rest_use.py', 'up = g.op("BooleanOR", A=g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="SpaceBar"),']] },
  { section: 'keyboard', keys: 'Mellanslag', action: 'med jetpacken på: lyft (C eller Ctrl ner fortare)', web: 4, play: 'jetpack',
    unreal: [[P + 'build_jetpack.py', 'g.set("Up", key_down(g, ("SpaceBar", "Gamepad_FaceButton_Bottom")))'],
      [P + 'build_jetpack.py', 'g.set("DownKey", key_down(g, ("C", "LeftControl", "RightControl", "Gamepad_FaceButton_Right")))']] },
  { section: 'keyboard', keys: 'E eller vänsterklick', action: 'öppna, stäng och använd det du tittar på', web: 7, play: 'use',
    unreal: [[P + 'build_ui.py', 'mapping.map_key(ASSETS.load_asset(IA_MEASURE_SUPPRESS_USE), key("E"))']] },
  { section: 'keyboard', keys: 'E med något i handen', action: 'lägg ner det där du tittar; mot luften: ät det (fisk, stekt ägg)', web: 9, play: 'place',
    unreal: [[P + 'build_hand.py', 'd.run(me + ":Release", Location=d.get("PlaceLocation"), Rotation=d.get("PlaceRotation"), Returned=False)']] },
  { section: 'keyboard', keys: 'R', action: 'vrid det du håller innan du lägger ner det', web: null, play: 'turn',
    unreal: [[P + 'hand_place.py', 'TURN_KEYS = ("R", "Gamepad_RightShoulder")']] },
  { section: 'keyboard', keys: 'F1–F4, F6', action: 'välj en plats i fickan (hjulet bläddrar)', web: null, play: 'slot',
    unreal: [['src/inventoryhud.js', "export const INVENTORY_KEYS = ['F1', 'F2', 'F3', 'F4', 'F6'];"]] },
  { section: 'keyboard', keys: 'Q', action: 'mätläge av/på · klicka på två ytor för att mäta', web: 12, play: 'measure',
    unreal: [[P + 'build_ui.py', 'mapping.map_key(ASSETS.load_asset(IA_MEASURE_PICK), key("LeftMouseButton"))']] },
  { section: 'keyboard', keys: 'K', action: 'visa/dölj kartan', web: 14, play: 'map',
    unreal: [[P + 'build_ui.py', '# K toggles the current view only. The action is disabled while paused.']] },
  { section: 'keyboard', keys: 'Enter', action: 'skriv i chatten (i det delade rummet)', web: 15, play: 'chat',
    unreal: [[P + 'shared_chat_widget.py', 'g.branch(g.pure("PlayerController:WasInputKeyJustPressed", controller(g), Key="Enter"))']] },
  { section: 'keyboard', keys: 'Esc', action: 'pausmenyn (släpper musen); i menyn: tillbaka', web: 16, play: 'menu',
    unreal: [[P + 'build_ui.py', 'mapping.map_key(ASSETS.load_asset(IA_MENU), key("Escape"))']] },
  { section: 'pad', keys: 'Vänster spak', action: 'gå', web: 0, play: 'padMove',
    unreal: [[P + 'build_gamepad.py', 'for key, axis in (("Gamepad_LeftY", "Forward"), ("Gamepad_LeftX", "Right")):']] },
  { section: 'pad', keys: 'Höger spak', action: 'titta', web: 1, play: 'padLook', unreal: [[P + 'build_gamepad.py', 'Gamepad_RightY']] },
  { section: 'pad', keys: 'LB', action: 'spring', web: 2, play: 'padRun',
    unreal: [[P + 'build_player.py', '"Run": "Gamepad_LeftShoulder"}  # #2334']] },
  { section: 'pad', keys: 'B', action: 'huka dig (sittande: res dig)', web: 3, play: 'padCrouch',
    unreal: [[P + 'build_player.py', '"Crouch": "Gamepad_FaceButton_Right"']] },
  { section: 'pad', keys: 'A', action: 'hoppa (sittande: res dig)', web: null, play: 'padJump',
    unreal: [[P + 'build_player.py', 'GAMEPAD = {"Jump": "Gamepad_FaceButton_Bottom"']] },
  { section: 'pad', keys: 'A', action: 'med jetpacken på: lyft (B ner fortare)', web: null, play: 'padJetpack',
    unreal: [[P + 'build_jetpack.py', 'g.set("Up", key_down(g, ("SpaceBar", "Gamepad_FaceButton_Bottom")))']] },
  { section: 'pad', keys: 'X', action: 'som E: öppna, stäng, använd och lägg ner', web: 7, play: 'padUse',
    unreal: [[P + 'pad_input.py', '"E": "Gamepad_FaceButton_Left",           # X']] },
  { section: 'pad', keys: 'RB', action: 'vrid det du håller', web: null, play: 'padTurn',
    unreal: [[P + 'hand_place.py', 'TURN_KEYS = ("R", "Gamepad_RightShoulder")']] },
  { section: 'pad', keys: 'Styrkors upp', action: 'visa/dölj kartan', web: 14, play: 'padMap', unreal: [[P + 'build_ui.py', 'Gamepad_DPad_Up']] },
  { section: 'pad', keys: 'Styrkors höger', action: 'mätläge av/på (RT sätter en punkt)', web: 12, play: 'padMeasure',
    unreal: [[P + 'build_ui.py', 'measuring.map_key(ASSETS.load_asset(IA_MEASURE_PICK), key("Gamepad_RightTrigger"))']] },
  { section: 'pad', keys: 'Start', action: 'pausmenyn; i menyn: B eller Start tillbaka', web: 16, play: 'padMenu', unreal: [[P + 'build_ui.py', 'Gamepad_Special_Right']] },
];
for (const row of WINDOWS) for (const [file, line] of row.unreal) if (!read(file).includes(line)) throw new Error(`${file} no longer binds ${row.keys}: ${line}`);
for (const row of WINDOWS) if (row.web !== null && !cells[row.web]) throw new Error(`no web row ${row.web} for ${row.keys}`);

// The web rows the Windows game does not have (yet), and why. Every web row is adapted above or listed here.
const NOT_PORTED = {
  5: 'no Spindelmannendräkt in the Windows game',
  6: 'the arrow keys turn the view on the web only while a touchpad is locked by typing; the Windows game turns with the mouse or the right stick',
  8: 'no weapons or throwing ball in the hand; a held thing is used with E (row "E med något i handen") and each game names its own keys on screen',
  10: 'sound is set under Inställningar (volume sliders); no M key',
  11: 'no empty-flat view in the Windows game',
  13: 'Tab: statistics and the map are Statistik in the menu and K',
};
for (let i = 0; i < cells.length; i++) {
  const adapted = WINDOWS.some((row) => row.web === i);
  if (adapted === (i in NOT_PORTED)) throw new Error(`web row ${i} (${cells[i].keys}) must be adapted or listed as not ported, not both`);
}
const notPorted = Object.entries(NOT_PORTED).map(([i, why]) => ({ web: Number(i), why }));

const page = { title: 'Kontroller', intro: 'Så styr du Lunden i Windows. Sidan finns kvar under Inställningar & kontroller i menyn.',
  sections: { keyboard: 'Tangentbord och mus', pad: 'Handkontroll' } };
const sources = Object.fromEntries(['index.html', 'src/main.js', 'tools/unreal-engine/help-contract.mjs'].map((p) => [p, hash(read(p))]));
const contract = { formatVersion: 1, sources: { 'tools/unreal-engine/help-contract.mjs': sources['tools/unreal-engine/help-contract.mjs'] },
  intro, web: cells, page, rows: WINDOWS.map(({ unreal, ...row }) => ({ ...row, unreal: unreal.map(([file, line]) => ({ file, line })) })), notPorted };
const output = new URL('./help-contract.json', import.meta.url);
const bytes = JSON.stringify(contract, null, 2) + '\n';
if (process.argv.includes('--check')) {
  if (!fs.existsSync(output) || fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n') !== bytes) throw new Error('Help contract is out of date: run node tools/unreal-engine/help-contract.mjs');
} else fs.writeFileSync(output, bytes);
console.log(`help-contract: ${cells.length} web rows (${cells.length - notPorted.length} adapted, ${notPorted.length} not ported), ${WINDOWS.length} Windows rows`);
