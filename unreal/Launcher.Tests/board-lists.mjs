// BoardsBridgeTests.ListsAreTheWebs: what src/boards.js and src/leaderboard.js put in the top-list dialog for { boards, scores, me } on stdin.
// A row is name|day|value|own, without the emoji the game leaves out (boards-contract.mjs).
import fs from 'node:fs';
globalThis.localStorage = { getItem: () => null, setItem() {} };
const pen = new Proxy({}, { get: () => () => pen, set: () => true }); // (the faces are not read here)
class El { constructor() { this.kids = []; this.textContent = ''; this.className = ''; this.dataset = {}; this.style = {}; }
  append(...k) { this.kids.push(...k); } replaceChildren(...k) { this.kids = k; } setAttribute() {} getContext() { return pen; } addEventListener() {}
  get said() { return this.textContent + this.kids.map((k) => typeof k === 'string' ? k : k.said).join(''); } }
globalThis.document = { createElement: () => new El(), addEventListener() {} };
globalThis.Option = class { constructor(text, value) { Object.assign(this, { text, value, kids: [] }); } get said() { return ''; } };
const { Boards } = await import('../../src/boards.js'), { Leaderboard } = await import('../../src/leaderboard.js');
const { boards, scores, me } = JSON.parse(fs.readFileSync(0, 'utf8')), { rowKey } = await import('../../src/rowkey.js');
const plain = (t) => t.replace(/\s*\p{Extended_Pictographic}\ufe0f?\s?/gu, '').trim();
const lb = Object.assign(Object.create(Leaderboard.prototype), { confirmedName: me.name, myKey: await rowKey(me.id), top: scores });
const select = new El(), list = new El(), hint = new El(), out = {}, menu = [];
const web = new Boards(lb, {}, { select, list, hint });
const rows = () => list.kids.map((li) => { const [who, value] = li.kids; if (!value) return who.said;
  const [name, , day] = who.kids[1].kids.length ? [who.kids[1].textContent, '', who.kids[1].kids[1].textContent] : [who.kids[1].textContent];
  return [name, day ?? '', plain(value.textContent), li.className === 'me' ? '1' : ''].join('|'); }).join('\n');
web.lists = boards;
for (const o of select.kids.flatMap((k) => k.kids.length ? k.kids : [k])) {
  web.pick = o.value; hint.textContent = '';
  if (o.value === 'score') lb.fill(list, 'Inga resultat ännu'); else web.render();
  menu.push([o.value, plain(o.text), hint.textContent].join('|')); out[o.value] = rows(); }
console.log(JSON.stringify({ menu: menu.join('\n'), ...out }));
