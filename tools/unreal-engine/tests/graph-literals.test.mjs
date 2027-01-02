// #3208: a number literal on the B pin of a struct-by-number operator (Multiply_VectorFloat, Divide_VectorFloat,
// Add_VectorFloat, Multiply_LinearColorFloat) is dropped by the promotable operator once A is linked: the pin takes
// A's struct type, keeps nothing, and the product is zero. The builders feed such numbers as typed pins
// (KismetSystemLibrary:MakeLiteralDouble); this scan keeps a bare number or constant from coming back.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const dir = new URL('../python/', import.meta.url);
// These build under typed_literals (drawing_hand.py), which turns every number into a Conv_StringToDouble pin first:
// drawing_hand.py in build(), build_board_portraits.py for its whole run in main() (#3385).
const WRAPPED = new Set(['drawing_hand.py', 'build_board_portraits.py']);
const OPERATOR = /"(?:[\w/.]+:)?\w+_(?:Vector|Vector2D|Rotator|LinearColor)(?:Float|Double)"/g;
const BARE = /^[-+*/().\s\d]*(?:[A-Z][A-Z0-9_]*[-+*/().\s\d]*)*$/;

function topLevelArgs(text, from) {
  const args = [];
  let depth = 1, start = from, quote = null;
  for (let i = from; i < text.length; i++) {
    const c = text[i];
    if (quote) { if (c === quote && text[i - 1] !== '\\') quote = null; continue; }
    if (c === '"' || c === "'") quote = c;
    else if ('([{'.includes(c)) depth++;
    else if (')]}'.includes(c)) { if (--depth === 0) { args.push(text.slice(start, i)); return args; } }
    else if (c === ',' && depth === 1) { args.push(text.slice(start, i)); start = i + 1; }
  }
  return args;
}

export function bareNumbers(name, text) {
  const found = [];
  for (const m of text.matchAll(OPERATOR)) {
    const b = topLevelArgs(text, m.index + m[0].length).map((a) => a.trim()).find((a) => /^B\s*=/.test(a));
    const value = b?.replace(/^B\s*=\s*/, '').replace(/#.*$/gm, '').trim();
    if (value && BARE.test(value) && /[\dA-Z]/.test(value)) {
      found.push(`${name}:${text.slice(0, m.index).split('\n').length} ${m[0]} B=${value}`);
    }
  }
  return found;
}

test('the scan finds a bare number or constant on B and passes a pin', () => {
  const sample = [
    'g.op("Multiply_VectorFloat", A=front, B=TEXT_OUT)',
    'g.op("Multiply_VectorFloat", A=g.get("Ahead"), B=300.0)',
    'fn.f(M + "Divide_VectorFloat", A=v, B=2 * HALF)',
    'g.op("Multiply_VectorFloat", A=v, B=g.pure("KismetSystemLibrary:MakeLiteralDouble", Value=3.0))',
    'g.op("Multiply_VectorFloat", A=v, B=along)',
  ].join('\n');
  assert.equal(bareNumbers('x.py', sample).length, 3);
});

test('no builder sets a number literal on a struct-by-number operator', () => {
  const found = fs.readdirSync(dir).filter((f) => f.endsWith('.py') && !WRAPPED.has(f))
    .flatMap((f) => bareNumbers(f, fs.readFileSync(new URL(f, dir), 'utf8')));
  assert.deepEqual(found, []);
});

/** Calls to the array library by a name it has not: a file's constant (`A = "KismetArrayLibrary:"`) and the name added to it are read together. */
export function arrayCalls(name, text) {
  const prefixes = new Map([...text.matchAll(/^(\w+) = "((?:[\w/.]+\.)?KismetArrayLibrary:\w*)"/gm)].map((m) => [m[1], m[2]])), found = [];
  const check = (path, at) => { const call = path.split(':')[1]; if (call && !/^(Array_\w+|FilterArray|SetArrayPropertyByName)$/.test(call)) found.push(`${name}:${text.slice(0, at).split('\n').length} ${call}`); };
  for (const m of text.matchAll(/\b(\w+) \+ "(\w+)"/g)) if (prefixes.has(m[1])) check(prefixes.get(m[1]) + m[2], m.index);
  for (const m of text.matchAll(/"((?:[\w/.]+\.)?KismetArrayLibrary:\w+)"(?! \+)/g)) if (!m[1].endsWith('Array_')) check(m[1], m.index);
  return found;
}

test('the array library is called by the names it has (#3503: AddUnique stopped the drawings after an hour of builds)', () => {
  assert.deepEqual(arrayCalls('x.py', 'A = "KismetArrayLibrary:"\ng.run(A + "AddUnique")\ng.run(A + "Array_AddUnique")\n'), ['x.py:2 AddUnique']);
  assert.deepEqual(arrayCalls('x.py', 'A = "KismetArrayLibrary:Array_"\ng.run(A + "AddUnique")\n'), []);
  assert.deepEqual(fs.readdirSync(dir).filter((f) => f.endsWith('.py')).flatMap((f) => arrayCalls(f, fs.readFileSync(new URL(f, dir), 'utf8'))), []);
});

test('a new Sequence node has two outputs (#3579: then_2 stopped the furniture layout)', () => {
  const found = fs.readdirSync(dir).filter((f) => f.endsWith('.py')).flatMap((f) => [...fs.readFileSync(new URL(f, dir), 'utf8').matchAll(/"then_(?:[2-9]|\d\d)"/g)].map((m) => `${f} ${m[0]}`));
  assert.deepEqual(found, []);
});
