import assert from 'node:assert/strict';
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { checkChunks, parseChunkTypes, parseMapRules } from '../check-chunks.mjs';

const type = (name, dirs, priority, chunk, extra = 'bIsEditorOnly=True', recursive = 'False') =>
  `+PrimaryAssetTypesToScan=(PrimaryAssetType="${name}",AssetBaseClass="/Script/CoreUObject.Object",bHasBlueprintClasses=False,${extra},` +
  `Directories=(${dirs.map(d => `(Path="${d}")`).join(',')}),SpecificAssets=,Rules=(Priority=${priority},ChunkId=${chunk},bApplyRecursively=${recursive},CookRule=Unknown))`;
const packaging = 'bGenerateChunks=True\nbForceOneChunkPerFile=True\n' +
  '+PrimaryAssetTypesToScan=(PrimaryAssetType="Map",AssetBaseClass="/Script/Engine.World",bHasBlueprintClasses=False,bIsEditorOnly=True,' +
  'Directories=((Path="/Game/Maps"),(Path="/Game/Lunden/Maps"),(Path="/Game/Lunden/C")),SpecificAssets=,Rules=(Priority=100,ChunkId=10,bApplyRecursively=True,CookRule=Unknown))\n';
const levels = (dir, priority, chunk, recursive = 'True') =>
  `+CustomPrimaryAssetRules=(PrimaryAssetType="Map",FilterDirectory=(Path="${dir}"),FilterString="",Rules=(Priority=${priority},ChunkId=${chunk},bApplyRecursively=${recursive},CookRule=Unknown))\n`;

test('accepts unique names per type and rejects duplicates, overlaps and inverted priorities', async t => {
  const root = await mkdtemp(path.join(tmpdir(), 'lunden-chunks-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  for (const dir of ['Lunden/A/x', 'Lunden/B', 'Lunden/C'])
    await mkdir(path.join(root, dir), { recursive: true });
  await writeFile(path.join(root, 'Lunden/A/x/M_Same.uasset'), '');
  await writeFile(path.join(root, 'Lunden/B/M_Same.uasset'), '');
  await writeFile(path.join(root, 'Lunden/C/Level.umap'), '');

  const good = packaging + levels('/Game/Lunden/C', 50, 9) + [type('LundenChunk1A', ['/Game/Lunden/A'], 5, 1), type('LundenChunk2B', ['/Game/Lunden/B'], 4, 2)].join('\n');
  assert.deepEqual((await checkChunks(good, root)).problems, []);
  assert.deepEqual(parseChunkTypes(good).map(t => [t.name, t.chunk, t.priority, t.dirs]), [
    ['Map', 10, 100, ['/Game/Maps', '/Game/Lunden/Maps', '/Game/Lunden/C']], ['LundenChunk1A', 1, 5, ['/Game/Lunden/A']], ['LundenChunk2B', 2, 4, ['/Game/Lunden/B']]]);

  const problems = async ini => (await checkChunks(ini, root)).problems.join('\n');
  assert.match(await problems(packaging + type('LundenChunk1AB', ['/Game/Lunden/A', '/Game/Lunden/B'], 5, 1)), /m_same occurs in both/);
  assert.match(await problems(packaging + [type('LundenChunk1A', ['/Game/Lunden/A'], 5, 1), type('LundenChunk2X', ['/Game/Lunden/A/x'], 4, 2)].join('\n')), /overlaps/);
  assert.match(await problems(packaging + type('LundenChunk1A', ['/Game/Lunden/A'], 100, 1)), /lower chunk ID and priority/);
  assert.match(await problems(packaging + type('LundenChunk10A', ['/Game/Lunden/A'], 5, 10)), /lower chunk ID and priority/);
  assert.deepEqual(parseMapRules(good), [{ name: 'Map:/Game/Lunden/C', dir: '/Game/Lunden/C', priority: 50, chunk: 9, recursive: true, cookRule: 'Unknown' }]);
  assert.match(await problems(packaging + levels('/Game/Lunden/B', 50, 9)), /Map type must scan/);
  assert.match(await problems(packaging + levels('/Game/Lunden/C', 100, 9)), /lower chunk ID and priority/);
  assert.match(await problems(packaging + levels('/Game/Lunden/C', 50, 9, 'False')), /must be recursive/);
  assert.match(await problems(packaging + levels('/Game/Lunden/C', 50, 1) + type('LundenChunk1A', ['/Game/Lunden/A'], 5, 1)), /must not share chunk 1/);
  assert.match(await problems(packaging + levels('/Game/Lunden/C', 50, 9) + type('LundenChunk1C', ['/Game/Lunden/C'], 5, 1)), /overlaps/);
  assert.match(await problems(packaging + type('LundenChunk1A', ['/Game/Lunden/A'], 5, 1, 'bIsEditorOnly=True', 'True')), /recursively/);
  assert.match(await problems(packaging.replace('bApplyRecursively=True', 'bApplyRecursively=False') + type('LundenChunk1A', ['/Game/Lunden/A'], 5, 1)), /Map type must/);
  assert.match(await problems(packaging + type('LundenChunk0A', ['/Game/Lunden/A'], 5, 0)), /chunk 0/);
  assert.match(await problems(packaging + type('LundenChunk1A', ['/Game/Lunden/A'], 5, 1, 'bIsEditorOnly=False')), /editor-only/);
  const missing = await checkChunks(packaging + type('LundenChunk1Z', ['/Game/Lunden/Z'], 5, 1), root);
  assert.deepEqual([missing.problems, missing.warnings], [[], ['LundenChunk1Z: no local folder /Game/Lunden/Z']]);
  assert.match(await problems(type('LundenChunk1A', ['/Game/Lunden/A'], 5, 1)), /bGenerateChunks/);
});

test('the project chunk table parses and keeps the core map chunk last', async () => {
  const ini = await readFile(new URL('../../../unreal/Lunden/Config/DefaultGame.ini', import.meta.url), 'utf8');
  const types = parseChunkTypes(ini);
  assert.ok(types.length > 0);
  const core = types.find(t => t.name === 'Map');
  assert.ok(core?.dirs.includes('/Game/Lunden/Maps'));
  assert.equal(Math.max(...[...types, ...parseMapRules(ini)].map(t => t.chunk)), core.chunk);
  assert.ok(parseMapRules(ini).some(r => r.dir === '/Game/Lunden/Generated/Interaction'));
  assert.equal(Math.max(...types.filter(t => t.name.startsWith('LundenChunk') || t === core).map(t => t.priority)), core.priority);
});
