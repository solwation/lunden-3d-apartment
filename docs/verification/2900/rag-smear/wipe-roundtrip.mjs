// #2900 wipe round trip through the real Worker room (cloudflare/life.js) and the web's MessShare (src/lifeshare.js).
// Usage: node wipe-roundtrip.mjs <checkout>
import { pathToFileURL } from 'node:url';
const root = process.argv[2];
const { RoomLife } = await import(pathToFileURL(`${root}/cloudflare/life.js`));
const { MessShare } = await import(pathToFileURL(`${root}/src/lifeshare.js`));
const { cleanMessMessage } = await import(pathToFileURL(`${root}/src/lifesync.js`));
const store = new Map();
const storage = { get: async (k) => store.get(k), put: async (k, v) => { store.set(k, v); }, delete: async (k) => store.delete(k) };
const inbox = { web: [], win: [] };
const web = { name: 'web' }, win = { name: 'win' };
let clock = 100000;
const room = new RoomLife({ storage }, (ws, text) => inbox[ws === web ? 'web' : 'win'].push(JSON.parse(text)), () => [{ ws: web, a: { i: 'a' } }, { ws: win, a: { i: 'b' } }], () => clock);
const aw = {}, aWin = {};
const ok = (c, m) => { if (!c) { console.error('FAIL', m); process.exit(1); } console.log('ok', m); };
// The room holds two worktop crumbs and a table crumb (put there by the web).
const seed = { t: 'lm', o: [['crumb', 0, 2, 0.9, 3, 'worktop', 'kitchen', 0.5, 1], ['crumb', 0, 2.1, 0.9, 3.1, 'worktop', 'kitchen', 0.25, 2], ['crumb', 0, 2, 0.75, 4, 'table', 'kitchen', 0.3, 0]] };
await room.messy(web, aw, cleanMessMessage(JSON.stringify(seed)).o, clock);
const mess = { spots: [], redraw() {} };
const share = new MessShare({ mess, connected: () => true, send: (m) => { sent.push(m); return true; }, now: () => clock / 1000 });
const sent = [];
await room.messWelcome(web);
share.receive(inbox.web.at(-1));
ok(mess.spots.length === 3, 'web sees the three spots');
// 1. Windows -> web: the Launcher's wipe message (SharedMessTests.TheClothWipes...: Next() after `shared lw`).
clock += 1000;
const windowsWipe = '{"t":"lm","o":[["crumb",0,2,0.9,3,"worktop","kitchen",-0.5,1],["crumb",0,2.1,0.9,3.1,"worktop","kitchen",-0.25,2]]}';
const parsed = cleanMessMessage(windowsWipe);
ok(parsed && parsed.n === undefined && parsed.o.length === 2, 'the Worker accepts the Windows wipe (no receipt)');
inbox.web.length = 0; inbox.win.length = 0;
await room.messy(win, aWin, parsed.o, clock, parsed.n);
ok(room.mess.size === 1, 'the room keeps only the table crumb');
const toWeb = inbox.web.at(-1);
ok(toWeb && toWeb.s.every((r) => r[7] === 0), 'the web hears amount 0 for both: ' + JSON.stringify(toWeb.s));
share.receive(toWeb);
ok(mess.spots.length === 1 && mess.spots[0].surf === 'table', 'the web view drops the wiped crumbs');
ok(inbox.win.at(-1)?.s.length === 2, 'Windows hears the same rows back');
// 2. web -> Windows: the web's cloth (src/cloth.js wipe -> Mess.take) takes the table crumb; MessShare sends the negative delta.
clock += 1000;
mess.spots = [];
share.update();
const webWipe = sent.at(-1);
ok(webWipe?.o?.length === 1 && webWipe.o[0][7] === -0.3, 'the web sends ' + JSON.stringify(webWipe));
inbox.win.length = 0;
const pw = cleanMessMessage(JSON.stringify(webWipe));
await room.messy(web, aw, pw.o, clock, pw.n);
ok(room.mess.size === 0, 'the room is clean');
const toWin = inbox.win.at(-1);
console.log('to Windows:', JSON.stringify(toWin));
ok(JSON.stringify(toWin) === '{"t":"lm","s":[["crumb",0,2,0.75,4,"floor",null,0,0]]}', 'Windows hears the row SharedMessTests feeds it (amount 0)');
console.log('LUNDEN_2900_WIPE_ROUNDTRIP_OK');
