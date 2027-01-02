// #3595: the local figure's shader takes Direct3D about half a minute, and the picture must never wait for it: node --test tools/avatarshader3595.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import { Avatar } from '../src/avatar.js';
import { AvatarHuman } from '../src/avatarhuman.js';
import { humanRecipe } from '../src/avatarhumanlook.js';
import { useWarmUp } from '../src/programready.js';
import { mirrorTarget } from '../src/reflections.js';
import { newPlayerLook } from '../src/config.js';

const figure = () => { const a = new Avatar(newPlayerLook(7)); a.human ??= new AvatarHuman(a, humanRecipe(a.look)); a.dress(); return a; };
const suit = (a, on) => { a.suit = on; a.dress(); }; // (setSuit paints its picture on a canvas)
const source = (m) => { const s = { uniforms: {}, vertexShader: T.ShaderLib.standard.vertexShader, fragmentShader: T.ShaderLib.standard.fragmentShader }; m.onBeforeCompile(s, null); return s.fragmentShader; };

test("the local figure's material is not on the mesh while Foundry's person is what shows", () => {
  const a = figure();
  assert.equal(a.mesh.material.name, 'avatar-nothing');
  a.material.userData.u.uSelfView.value.x = 1; a.dress();
  assert.equal(a.mesh.material.name, 'avatar-nothing', 'our own body from above waits for the person');
  a.human.inBed = true; a.dress();
  assert.equal(a.mesh.material, a.lighter.plain);
  const plain = source(a.mesh.material), base = T.ShaderLib.standard.fragmentShader.length;
  assert.ok(plain.length < base + 3000, `${plain.length - base} more than three.js's own`); assert.match(plain, /vSelfPart.*discard/); assert.match(plain, /outgoingLight \*= uLight/);
  assert.notEqual(a.lighter.plain.customProgramCacheKey(), a.material.customProgramCacheKey());
});

test('a heavy material goes on when its program is there, and is asked for once', async () => {
  const asked = []; let there;
  useWarmUp({ ready: (o) => { asked.push(o[0].material); return new Promise((r) => { there = r; }); } });
  try {
    const a = figure(); assert.equal(asked.length, 0);
    suit(a, true); a.dress();
    assert.equal(a.mesh.material.name, 'avatar-nothing');
    suit(a, false); suit(a, true);
    assert.deepEqual(asked, [a.lighter.lean]);
    there(); await 0; await 0;
    assert.equal(a.mesh.material, a.lighter.lean);
    suit(a, false); assert.equal(a.mesh.material.name, 'avatar-nothing');
    suit(a, true); assert.equal(a.mesh.material, a.lighter.lean); assert.equal(asked.length, 1);
    a.dispose();
  } finally { useWarmUp(null); }
});

test('in the suit the skin, hair and cloth are constants the compiler drops, and the rest follows the original', () => {
  const a = figure(); suit(a, true); const lean = a.lighter.lean;
  assert.match(source(lean), /const float uSuit = 1\.0;/);
  assert.doesNotMatch(source(lean), /uniform float uSuit\b/);
  assert.match(source(a.material), /uniform float uSuit,/);
  assert.notEqual(lean.customProgramCacheKey(), a.material.customProgramCacheKey());
  assert.notEqual(lean.id, a.material.id);
  a.material.opacity = .5; assert.equal(lean.opacity, .5);
});

test('mirrors use the programs of the screen on every device', () => assert.equal(mirrorTarget().isXRRenderTarget, true));
