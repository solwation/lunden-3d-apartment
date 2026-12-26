// #3325: two web players (tools/unreal-engine/tests/life-web-client.mjs, the web's Items + LifeShare) in one room of the
// local Worker (cloudflare/dev.mjs). A makes a hot dog and an egg sandwich; B must see both with their cooked toppings.
//   node docs/verification/3325/hotdog-roundtrip.mjs [port=8737]
import { spawn } from 'node:child_process';
import readline from 'node:readline';
const port = Number(process.argv[2] ?? 8737), root = new URL('../../../', import.meta.url).pathname;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const procs = [];
const done = (code, msg) => { console.log(msg); for (const p of procs) p.kill(); process.exit(code); };
const server = spawn('node', ['cloudflare/dev.mjs', String(port)], { cwd: root, stdio: 'ignore' }); procs.push(server);
await sleep(1500);
function client(name) {
  const p = spawn('node', ['tools/unreal-engine/tests/life-web-client.mjs', `ws://127.0.0.1:${port}/players`, name], { cwd: root, stdio: ['pipe', 'pipe', 'inherit'] });
  procs.push(p);
  const c = { p, items: {}, live: false, refused: [], send: (o) => p.stdin.write(JSON.stringify(o) + '\n') };
  readline.createInterface({ input: p.stdout }).on('line', (l) => { const m = JSON.parse(l); if (m.items) c.items = m.items; if (m.live) c.live = true; if (m.refused) c.refused.push(m.refused); });
  return c;
}
const until = async (f, ms = 8000) => { for (let t = 0; t < ms; t += 100) { if (f()) return true; await sleep(100); } return false; };
const a = client('A'); if (!await until(() => a.live)) done(1, 'FAIL: A never live');
const b = client('B'); if (!await until(() => b.live)) done(1, 'FAIL: B never live');
const cooked = { cook: 1, cooked: true };
a.send({ create: ['hotdogBun', { at: 'world', pos: [0, 1, 0], yaw: 0 }, { parts: [{ type: 'sausage', amount: 1, machine: cooked }], prep: 'assembled' }] });
a.send({ create: ['breadSlice', { at: 'world', pos: [1, 1, 0], yaw: 0 }, { parts: [{ type: 'butter', amount: 5 }, { type: 'friedEgg', amount: 1, machine: cooked }], prep: 'assembled' }] });
const find = (c, type) => Object.values(c.items).find((r) => r.type === type && r.parts?.length);
const ok = await until(() => find(b, 'hotdogBun') && find(b, 'breadSlice'));
const bun = find(b, 'hotdogBun'), slice = find(b, 'breadSlice');
console.log('B sees hot dog:', JSON.stringify(bun ?? null));
console.log('B sees egg sandwich:', JSON.stringify(slice ?? null));
if (!ok || a.refused.length) done(1, `FAIL (refused: ${a.refused.join(', ') || 'none'})`);
const good = bun.parts[0].type === 'sausage' && bun.parts[0].machine?.cooked === true && slice.parts.some((p) => p.type === 'friedEgg' && p.machine?.cooked === true);
done(good ? 0 : 1, good ? 'PASS: both reached B with cooked toppings' : 'FAIL: toppings lost');
