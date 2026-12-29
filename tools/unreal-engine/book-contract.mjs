// #3347: reading the book on the tray table by the armchair (src/book.js #140, main.js showBook) in the Windows game.
// Writes book-contract.json: the story's title, author and pages turned from book.js's HTML into plain text (a heading,
// the paragraphs, the italic and centred ones marked), the spread arithmetic, the controls, the words and the colours of
// index.html's #book-panel, and the stats key (main.js bump('read') per opening). build_book.py builds the reading
// panel (WBP_LundenBook) and BPC_LundenBook from it. `node tools/unreal-engine/book-contract.mjs --check` fails when
// the web changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { settleSources } from './contract-sources.mjs';

const read = path => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = input => createHash('sha256').update(input).digest('hex');
const files = ['src/book.js', 'src/main.js', 'index.html', 'src/hudicons.js', 'src/hudicons.css', 'tools/unreal-engine/book-contract.mjs'];
const sources = Object.fromEntries(files.map(path => [path, hash(read(path))]));

// The lines the port follows; a change there must be looked at again.
const LINES = {
  'src/book.js': [
    "get spreads() { return Math.ceil((PAGES.length + 1) / 2); } // the title page first",
    "const page = (i) => (i < 0 ? `<div class=\"titlepage\"><h2>${TITLE}</h2><p>${AUTHOR}</p></div>` : PAGES[i] ?? '');",
    "const a = this.spread * 2 - 1;",
    "this.left.innerHTML = page(a) + (a >= 0 ? `<span class=\"no\">${a + 1}</span>` : '');",
    "this.right.innerHTML = page(a + 1) + (PAGES[a + 1] ? `<span class=\"no\">${a + 2}</span>` : '');",
    "this.info.textContent = `Uppslag ${this.spread + 1} av ${this.spreads}`;",
    "if (v) { this.render(); sfx.paper(this.where()); }",
    "const s = Math.max(0, Math.min(this.spreads - 1, this.spread + d));",
    "if (code === 'KeyA' || code === 'ArrowLeft') { this.turn(-1); return true; }",
    "if (code === 'KeyD' || code === 'ArrowRight') { this.turn(1); return true; }",
    "onTake() { sfx.paper(this.where()); }",
    "onUse() { this.onRead(true); }",
    "pick: { pos: home.clone().setY(B.y + 0.02), size: [0.26, 0.06, 0.3] }, cooldown: 0.3, useLabel: 'Läs',"],
  'src/main.js': [
    "if (show) bump('read'); // statistics and points (#197)",
    "if (!show && book.reading) { showBook(false); return; }",
    "if (book.reading) { book.turn(1); return 'page'; }",
    "else if (book.reading && book.key(e.code)) e.preventDefault();",
    "const own = heldItem()?.useLabel && !heldItem().useAlt && !heldItem().clickIsUse ? ` · högerklick: ${heldItem().useLabel.toLowerCase()}` : ''; // (#443)"],
  // ◀ ▶ become hudicons.js's chevrons on its glass buttons (48 px square, a 22 px icon)
  'src/hudicons.js': ["for(const p of ['book','cal'])for(const [act,icon] of [['prev','left'],['next','right']])setIcon(document.querySelector('#'+p+'-panel [data-act='+act+']'),icon);"],
  'src/hudicons.css': [":root { --hud-glass: rgba(24,30,36,.68); --hud-edge: rgba(255,255,255,.32); --hud-blur: 2px; }",
    "#hud .hud-icon-button, body.touch #hud .hud-icon-button, .hud-icon-button { min-width: 48px; min-height: 48px; padding: 10px; }"],
  'index.html': [
    "#book-panel { position: fixed; inset: 0; z-index: 5; display: grid; place-items: center; background: rgba(20, 35, 45, 0.35); }",
    "#book-panel .spread { display: grid; grid-template-columns: 1fr 1fr; width: min(820px, calc(100vw - 32px)); height: min(540px, calc(100vh - 110px)); background: #f6f0de; box-shadow: 0 14px 40px rgba(0,0,0,.4), inset 0 0 0 6px #2f4f6b; border-radius: 6px; color: #2a2a2a; font: 16px/1.5 Georgia, 'Times New Roman', serif; }",
    "#book-panel .page { position: relative; padding: 30px 30px 34px; overflow: auto; }",
    "#book-panel .left { border-right: 1px solid #d8ceb3; background: linear-gradient(to left, #e8dfc6, #f6f0de 12%); }",
    "#book-panel h3 { margin: 0 0 .6em; font-size: 18px; }",
    "#book-panel p { margin: 0 0 .8em; text-indent: 1em; }",
    "#book-panel .titlepage h2 { font-size: 30px; margin: 0 0 .4em; }",
    "#book-panel .no { position: absolute; bottom: 10px; left: 0; right: 0; text-align: center; font-size: 12px; opacity: .6; }",
    "<div class=\"row\"><button data-act=\"prev\" aria-label=\"Bläddra bakåt\">◀</button><button data-act=\"next\" aria-label=\"Bläddra framåt\">▶</button><span class=\"info\"></span><span style=\"flex:1\"></span><span>A D bläddrar · E stänger</span></div>"],
};
for (const [file, lines] of Object.entries(LINES)) {
  const text = read(file);
  for (const line of lines) if (!text.includes(line)) throw new Error(`${file} no longer says: ${line} (update book-contract.mjs and build_book.py)`);
}

// The story: book.js's own constants (template literals without ${}), read as data
const book = read('src/book.js');
const constant = name => {
  const m = new RegExp(`const ${name} = ([\\s\\S]*?);\\n`).exec(book);
  if (!m) throw new Error(`src/book.js has no const ${name}`);
  if (m[1].includes('${')) throw new Error(`src/book.js ${name} now interpolates: read it another way`);
  return Function(`"use strict"; return (${m[1]});`)();
};
const TITLE = constant('TITLE'), AUTHOR = constant('AUTHOR'), PAGES = constant('PAGES');

const entities = s => s.replaceAll('&nbsp;', '\u00a0').replaceAll('&amp;', '&').replaceAll('&lt;', '<').replaceAll('&gt;', '>');
const plain = s => entities(s.replace(/<[^>]+>/g, '')).replace(/\s+/g, ' ').trim();
const pages = PAGES.map((html, i) => {
  const rest = html.replace(/^<h3>([\s\S]*?)<\/h3>/, '');
  const heading = rest === html ? '' : plain(/^<h3>([\s\S]*?)<\/h3>/.exec(html)[1]);
  const paragraphs = [...rest.matchAll(/<p( style="[^"]*")?>([\s\S]*?)<\/p>/g)].map(([, style, body]) => ({
    text: plain(body),
    ...(/^\s*<i>[\s\S]*<\/i>\s*$/.test(body) ? { italic: true } : {}),
    ...(style?.includes('text-align:center') ? { centre: true } : {}),
  }));
  const left = rest.replace(/<p( style="[^"]*")?>[\s\S]*?<\/p>/g, '').trim();
  if (left) throw new Error(`src/book.js page ${i + 1} has markup the port does not read: ${left}`);
  return { heading, paragraphs };
});

const contract = {
  formatVersion: 1,
  sources,
  title: TITLE,
  author: AUTHOR,
  // spread s shows page 2s − 1 on the left (−1 = the title page) and 2s on the right; a page's number is its index + 1
  pages,
  spreads: Math.ceil((PAGES.length + 1) / 2),
  // the controls while reading (book.key, main.js click / keydown / the panel's buttons); the pad repeats them as
  // pad_input.py does (X = E, RT = the left mouse button, B = Esc, the D-pad and the left stick = the arrow keys)
  keys: {
    previous: ['A', 'Left', 'Gamepad_DPad_Left', 'Gamepad_LeftStick_Left', 'Gamepad_LeftShoulder'],
    next: ['D', 'Right', 'Gamepad_DPad_Right', 'Gamepad_LeftStick_Right', 'Gamepad_RightShoulder', 'Gamepad_RightTrigger'],
    close: ['E', 'Escape', 'Gamepad_FaceButton_Left', 'Gamepad_FaceButton_Right', 'Gamepad_Special_Right'],
  },
  // opening: the held book's own use (Holdable.use: the right mouse button, the pad's LT; useLabel 'Läs')
  open: { key: 'RightMouseButton', pad: 'Gamepad_LeftTrigger' },
  texts: { info: 'Uppslag {n} av {m}', keys: 'A D bläddrar · E stänger', prompt: 'Högerklick: läs', padPrompt: 'LT: läs', previous: '‹', next: '›', close: '×' },
  // index.html #book-panel, in CSS pixels
  look: {
    dim: [20, 35, 45, 0.35], paper: 'f6f0de', shade: 'e8dfc6', rule: 'd8ceb3', ink: '2a2a2a', cloth: '2f4f6b', clothWidth: 6,
    width: 820, height: 540, padding: [30, 30, 34, 30], text: 16, lineHeight: 1.5, heading: 18, title: 30, number: 12,
    numberOpacity: 0.6, paragraphGap: 0.8, headingGap: 0.6, indent: 1,
    // the turning buttons: hudicons.css's glass .hud-icon-button with the left / right chevron
    button: { size: 48, glass: [24, 30, 36, 0.68], icon: 22 },
  },
  stats: { read: 'read' },
};

const output = new URL('./book-contract.json', import.meta.url);
let stored = '';
try { stored = fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n'); } catch {}
const bytes = JSON.stringify(settleSources(contract, stored, 'tools/unreal-engine/book-contract.mjs', ['src/main.js', 'index.html', 'src/hudicons.js', 'src/hudicons.css']), null, 2) + '\n';
if (process.argv.includes('--check')) {
  if (stored !== bytes) throw new Error('Book contract is out of date: run node tools/unreal-engine/book-contract.mjs');
} else fs.writeFileSync(output, bytes);
console.log(`book-contract: "${TITLE}" by ${AUTHOR}, ${pages.length} pages, ${contract.spreads} spreads`);
