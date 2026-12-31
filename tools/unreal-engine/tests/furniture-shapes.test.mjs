// #3496. node --test tools/unreal-engine/tests/furniture-shapes.test.mjs
import { execFileSync } from 'node:child_process';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

test('the forms and parts of the sofa and the armchair match the web', () => {
  execFileSync(process.execPath, [fileURLToPath(new URL('../furniture-shapes.mjs', import.meta.url)), '--check']);
});
