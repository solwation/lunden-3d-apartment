import assert from 'node:assert/strict';
import { createHash, generateKeyPairSync, sign } from 'node:crypto';
import { test } from 'node:test';
import { mkdtemp, readdir, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { stageUnchangedManifests } from '../carry-release-manifests.mjs';
import { linkedSources, verifiedSetup } from '../stable-download.mjs';
import { checkRelease, promoteCheckedRelease } from '../promote-release.mjs';

const tag = 'content-72';
const { publicKey, privateKey } = generateKeyPairSync('ec', { namedCurve: 'P-256' });
const pem = publicKey.export({ type: 'spki', format: 'pem' });
const sha = data => createHash('sha256').update(data).digest('hex');
const prefix = '/repos/solwation/lunden-3d-apartment/releases';
const candidate = { id: 37, tag_name: tag, draft: false, prerelease: false, published_at: '2026-11-20T12:00:00Z' };

// Legacy asset contents must never be requested, even if they are missing or invalid.
const retired = ['lunden-manifest-linux-x64.json', 'lunden-manifest-linux-x64-test.json']
  .flatMap(name => [name, name + '.sig']).concat('Lunden-linux-x64');
function seedHistory(state) {
  for (const name of retired)
    state.previousAssets.set(name, { name, id: state.previousAssets.size + 1, size: 12, state: 'uploaded' });
}

function fixture(t) {
  const state = { previous: { ...candidate, id: 51, tag_name: 'content-70' }, target: { ...candidate },
    requests: [], candidateAssets: new Map(), previousAssets: new Map(), bodies: new Map(), previousBodies: new Map(),
    objects: new Map(), redirects: new Map() };
  function seedChannel(channel, previous = false, launcherUrl, sharedFile, platform) {
    const name = channel === 'stable' ? 'lunden-manifest.json' : 'lunden-manifest-test.json';
    const data = Buffer.from('fixture-' + channel);
    const url = 'https://fixture.invalid/' + channel;
    state.objects.set(url, data);
    const file = sharedFile ?? { url, size: data.length, sha256: sha(data) };
    const manifest = Buffer.from(JSON.stringify({ formatVersion: 1, channel, platform, published: '2026-11-20T12:00:00Z',
      app: { version: '1.0', minLauncher: '1.0', contentAbi: 'x', files: [
        { path: 'Lunden/Binaries/Win64/Lunden-Win64-Shipping.exe', ...file }] },
      content: { version: 72, requiresAbi: 'x', packages: [] },
      launcher: { ...file, version: launcherUrl ? '1.2.3' : '1.0', url: launcherUrl ?? file.url } }));
    const sig = sign('sha256', manifest, { key: privateKey, dsaEncoding: 'ieee-p1363' });
    const inventory = previous ? state.previousAssets : state.candidateAssets;
    const bodies = previous ? state.previousBodies : state.bodies;
    for (const [asset, bytes] of [[name, manifest], [name + '.sig', sig]]) {
      inventory.set(asset, { name: asset, id: inventory.size + 1, size: bytes.length, digest: 'sha256:' + sha(bytes), state: 'uploaded' });
      bodies.set(asset, bytes);
    }
    return name;
  }
  t.mock.method(globalThis, 'fetch', async (input, options) => {
    const url = new URL(input);
    const method = options.method ?? 'GET';
    const auth = new Headers(options.headers).get('Authorization');
    state.requests.push([method, url.href]);
    if (method === 'PATCH') {
      assert.equal(auth, 'Bearer fixture-token');
      assert.equal(options.redirect, 'error');
      assert.equal(url.hostname, 'api.github.com');
      assert.equal(url.pathname, prefix + '/37');
      assert.deepEqual(JSON.parse(options.body), { make_latest: 'true' });
      return Response.json(state.target);
    }
    assert.equal(method, 'GET');
    assert.equal(auth, null);
    assert.equal(options.credentials, 'omit');
    if (url.hostname === 'api.github.com') {
      if (url.pathname === prefix + '/tags/' + tag) return Response.json(state.target);
      if (url.pathname === prefix + '/latest') return state.previous ? Response.json(state.previous) : new Response(null, { status: 404 });
      if (url.pathname === prefix + '/37/assets') return Response.json([...state.candidateAssets.values()]);
      if (url.pathname === prefix + '/51/assets') return Response.json([...state.previousAssets.values()]);
    } else if (state.redirects.has(url.href)) {
      return new Response(null, { status: 302, headers: { Location: state.redirects.get(url.href) } });
    } else if (state.objects.has(url.href)) {
      return new Response(state.objects.get(url.href));
    } else if (url.hostname === 'github.com') {
      if (url.pathname.endsWith('-win-x64.exe')) return new Response(null, { status: 404 });
      assert(/^\/solwation\/lunden-3d-apartment\/releases\/(?:download\/content-7[02]|latest\/download)\//.test(url.pathname));
      const previous = url.pathname.includes('/download/content-70/');
      const bytes = (previous ? state.previousBodies : state.bodies).get(url.pathname.split('/').at(-1));
      if (previous) state.afterPreviousDownload?.();
      return new Response(bytes, { status: bytes ? 200 : 404 });
    } else if (url.hostname === 'fixture.invalid') {
      const bytes = state.objects.get(url.href);
      return new Response(bytes, { status: bytes ? 200 : 404 });
    }
    throw Error('Unmocked request: ' + url.href);
  });
  const dispatch = async () => {
    const checked = await checkRelease(tag, pem);
    return promoteCheckedRelease(tag, checked, 'fixture-token');
  };
  const writes = () => state.requests.filter(([method]) => method !== 'GET');
  return { state, seedChannel, dispatch, writes };
}

test('check both manifest pairs and every payload before the single PATCH to the checked ID', async t => {
  const { seedChannel, dispatch, writes, state } = fixture(t);
  for (const channel of ['test', 'stable']) {
    seedChannel(channel, true);
    seedChannel(channel);
  }
  await dispatch();
  assert.deepEqual(writes(), [['PATCH', 'https://api.github.com' + prefix + '/37']]);
  assert.deepEqual(state.requests.at(-1), writes()[0]);
  assert.deepEqual(state.requests.filter(([, url]) => url.startsWith('https://fixture.invalid/')),
    [['GET', 'https://fixture.invalid/stable'], ['GET', 'https://fixture.invalid/test']]);
});

test('each promotion fetches a shared URL once and verifies different URLs even with the same SHA and size', async t => {
  const { state, seedChannel, dispatch, writes } = fixture(t);
  const data = Buffer.from('identical but independently hosted');
  const common = { size: data.length, sha256: sha(data) };
  const windows = 'https://fixture.invalid/windows', launcher = 'https://fixture.invalid/launcher';
  for (const channel of ['stable', 'test'])
    seedChannel(channel, false, launcher, { url: windows, ...common });
  state.objects.set(windows, data);
  state.objects.set(launcher, data);
  const payloads = () => state.requests.filter(([, url]) => url.startsWith('https://fixture.invalid/'));

  await dispatch();
  assert.deepEqual(payloads(), [['GET', windows], ['GET', launcher]]);
  assert.equal(writes().length, 1);

  // A later check starts from scratch and must notice that the other URL is now wrong.
  state.objects.set(launcher, Buffer.alloc(data.length));
  await assert.rejects(dispatch(), /SHA-256 mismatch/);
  assert.deepEqual(payloads(), [['GET', windows], ['GET', launcher], ['GET', windows], ['GET', launcher]]);
  assert.equal(writes().length, 1);
});

for (const [field, conflict] of [['sha256', 'e'.repeat(64)], ['size', 1000]]) {
  test('conflicting ' + field + ' for the same normalized URL stops before payload GET or promotion', async t => {
    const { state, seedChannel, dispatch, writes } = fixture(t);
    const data = Buffer.from('shared');
    const url = 'https://fixture.invalid/shared';
    const shared = { url, sha256: sha(data), size: data.length };
    seedChannel('stable', false, undefined, shared);
    seedChannel('test', false, undefined, {
      ...shared, url: 'https://fixture.invalid:443/shared', [field]: conflict
    });
    state.objects.set(url, data);
    await assert.rejects(dispatch(), /Conflicting descriptions for one download URL across manifests/);
    assert(!state.requests.some(([, requested]) => requested.startsWith('https://fixture.invalid/')));
    assert.deepEqual(writes(), []);
  });
}

test('every signed manifest is checked before common payloads can be downloaded', async t => {
  const { state, seedChannel, dispatch, writes } = fixture(t);
  const url = 'https://fixture.invalid/shared';
  const data = Buffer.from('shared');
  const shared = { url, sha256: sha(data), size: data.length };
  seedChannel('stable', false, undefined, shared);
  const name = seedChannel('test', false, undefined, shared) + '.sig';
  const invalid = Buffer.alloc(64);
  state.bodies.set(name, invalid);
  state.candidateAssets.get(name).digest = 'sha256:' + sha(invalid);
  state.objects.set(url, data);

  await assert.rejects(dispatch(), /Invalid P-256/);
  assert(!state.requests.some(([, requested]) => requested === url));
  assert.deepEqual(writes(), []);
});

test('the combined plan requires public HTTPS URLs and applies the same rule to redirect targets', async t => {
  const { state, seedChannel, dispatch, writes } = fixture(t);
  const size = 5, sha256 = sha('local');
  const local = 'http://127.0.0.1:8080/payload';
  const publicUrl = 'https://fixture.invalid/public';
  seedChannel('stable', false, undefined, { url: publicUrl, sha256, size });
  seedChannel('test', false, undefined, { url: local, sha256, size });
  await assert.rejects(dispatch(), /require public HTTPS/);
  assert(!state.requests.some(([, requested]) => requested === publicUrl || requested === local));

  seedChannel('test', false, undefined, { url: publicUrl, sha256, size });
  state.redirects.set(publicUrl, local);
  await assert.rejects(dispatch(), /require public HTTPS/);
  assert.deepEqual(state.requests.filter(([, requested]) => requested === publicUrl), [['GET', publicUrl]]);
  assert(!state.requests.some(([, requested]) => requested === local));
  assert.deepEqual(writes(), []);
});

test('first release may publish the test channel alone', async t => {
  const { state, seedChannel, dispatch, writes } = fixture(t);
  state.previous = null;
  seedChannel('test');
  await dispatch();
  assert.equal(writes().length, 1);
});

test('advance from a mixed latest release without fetching or preserving retired assets', async t => {
  const { seedChannel, dispatch, writes, state } = fixture(t);
  for (const channel of ['stable', 'test']) {
    seedChannel(channel, true);
    seedChannel(channel);
  }
  seedHistory(state);
  await dispatch();
  assert.equal(writes().length, 1);
  assert(!state.requests.some(([, url]) => /linux/i.test(url)));
});

test('reject retired assets on the candidate before promotion', async t => {
  const { seedChannel, dispatch, writes, state } = fixture(t);
  seedChannel('test');
  for (const name of retired) {
    state.candidateAssets.set(name, { name, id: 8, size: 25, state: 'uploaded' });
    await assert.rejects(dispatch(), /retired Linux assets/);
    state.candidateAssets.delete(name);
  }
  assert.deepEqual(writes(), []);
});

for (const channel of ['stable', 'test']) {
  test('preserve the existing ' + channel + ' channel', async t => {
    const { seedChannel, dispatch, writes } = fixture(t);
    seedChannel(channel, true);
    seedChannel(channel === 'test' ? 'stable' : 'test');
    await assert.rejects(dispatch(), /Missing published asset/);
    assert.deepEqual(writes(), []);
  });
}

test('the first stable release after test-only releases carries both pairs (#2377)', async t => {
  const { seedChannel, dispatch, writes } = fixture(t);
  seedChannel('test', true);
  seedChannel('stable');
  await assert.rejects(dispatch(), /Missing published asset lunden-manifest-test/);
  assert.deepEqual(writes(), []);
  seedChannel('test');
  await dispatch();
  assert.deepEqual(writes(), [['PATCH', 'https://api.github.com' + prefix + '/37']]);
});

test('missing file, invalid signature or incomplete pair prevents any write', async t => {
  const { state, seedChannel, dispatch, writes } = fixture(t);
  seedChannel('test');
  state.objects.clear();
  await assert.rejects(dispatch(), /HTTP 404/);
  seedChannel('test');
  const name = 'lunden-manifest-test.json.sig';
  const invalid = Buffer.alloc(64);
  state.bodies.set(name, invalid);
  state.candidateAssets.get(name).digest = 'sha256:' + sha(invalid);
  await assert.rejects(dispatch(), /Invalid P-256/);
  state.candidateAssets.delete(name);
  await assert.rejects(dispatch(), /Missing published asset/);
  assert.deepEqual(writes(), []);
});

test('changed inventory or latest release between jobs prevents the write', async t => {
  const { state, seedChannel, writes } = fixture(t);
  seedChannel('test');
  const checked = await checkRelease(tag, pem);
  state.candidateAssets.get('lunden-manifest-test.json').id += 100;
  await assert.rejects(promoteCheckedRelease(tag, checked, 'fixture-token'), /changed/);
  state.candidateAssets.get('lunden-manifest-test.json').id -= 100;
  state.previous = null;
  await assert.rejects(promoteCheckedRelease(tag, checked, 'fixture-token'), /changed/);
  assert.deepEqual(writes(), []);
});

test('reject unsafe tags before requests, and reject drafts and prereleases', async t => {
  const { state, seedChannel, dispatch, writes } = fixture(t);
  for (const name of ['../content-1', 'app-v1.0.0-beta', 'content-2\n', 'latest', 'content-1/2'])
    await assert.rejects(checkRelease(name, pem), /Expected app-v/);
  assert.equal(state.requests.length, 0);
  seedChannel('test');
  state.target.draft = true;
  await assert.rejects(dispatch(), /published full release/);
  state.target.draft = false;
  state.target.prerelease = true;
  await assert.rejects(dispatch(), /published full release/);
  assert.deepEqual(writes(), []);
});

test('player links need a published stable channel and the actual matching versioned setup bytes', async t => {
  const { state, seedChannel } = fixture(t);
  const launcher = 'https://github.com/solwation/lunden-3d-apartment/releases/download/v1.2.3/Lunden.exe';
  const setup = launcher.replace('Lunden.exe', 'Kv-Lunden-Unreal-L1007-Setup-1.2.3-win-x64.exe');
  state.previous = state.target;
  seedChannel('test');
  await assert.rejects(verifiedSetup(pem), /Stable channel unavailable/);
  seedChannel('stable', false, launcher);
  await assert.rejects(verifiedSetup(pem), /404/);
  state.objects.set(setup, Buffer.from('x'));
  await assert.rejects(verifiedSetup(pem), /size mismatch/i);
  state.objects.set(setup, Buffer.from('wrong-contents'));
  await assert.rejects(verifiedSetup(pem), /mismatch/i);
  state.objects.set(setup, Buffer.from('fixture-stable'));
  assert.equal(await verifiedSetup(pem), setup);
  const inputs = await Promise.all(['README.md', 'index.html'].map(name =>
    readFile(new URL('../../../' + name, import.meta.url), 'utf8')));
  const linked = linkedSources(...inputs, setup);
  assert(linked.every(source => source.split(setup).length === 2));
  assert.deepEqual(linkedSources(...linked, setup), linked);
  assert.throws(() => linkedSources(inputs[0], '', setup), /marked download/);
  state.candidateAssets.delete('lunden-manifest.json.sig');
  await assert.rejects(verifiedSetup(pem), /sig/);
  seedChannel('stable', false, 'https://another.invalid/releases/download/v1.2.3/Lunden.exe');
  await assert.rejects(verifiedSetup(pem), /official/);
  state.bodies.delete('lunden-manifest.json');
  await assert.rejects(verifiedSetup(pem), /404/);
  state.target.prerelease = true;
  await assert.rejects(verifiedSetup(pem), /No published full release/);
  assert(state.requests.every(([method]) => method === 'GET'));
});

async function carryFixture(t) {
  const { state, seedChannel, writes } = fixture(t);
  const root = await mkdtemp(path.join(tmpdir(), 'lunden-carry-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  const publicKey = path.join(root, 'public.pem');
  const out = path.join(root, 'unchanged');
  await writeFile(publicKey, pem);
  const stage = replace => stageUnchangedManifests({ replace, publicKey, out });
  const seedAll = () => {
    for (const channel of ['stable', 'test']) seedChannel(channel, true);
    seedHistory(state);
  };
  return { state, seedChannel, seedAll, root, out, stage, writes };
}

for (const [replace, retained] of [
  [['test'], 'lunden-manifest.json'],
  [['stable'], 'lunden-manifest-test.json'],
  [['stable', 'test'], null]
]) {
  test('stage the exact unchanged signed pairs when updating ' + replace.join(', '), async t => {
    const { state, seedAll, out, stage, writes } = await carryFixture(t);
    seedAll();
    const expected = retained ? [retained, retained + '.sig'] : [];
    const result = await stage(replace);
    assert.equal(result.sourceTag, 'content-70');
    assert.equal(result.directory, out);
    assert.deepEqual(result.files.sort(), expected);
    assert.deepEqual((await readdir(out)).sort(), expected);
    for (const name of expected) assert.deepEqual(await readFile(path.join(out, name)), state.previousBodies.get(name));
    assert.deepEqual(state.requests.filter(([, url]) => !url.startsWith('https://api.github.com/')).map(([, url]) =>
      url.replace('https://github.com/solwation/lunden-3d-apartment/releases/download/content-70/', '')).sort(), expected);
    assert.deepEqual(writes(), []);
  });
}

test('carry a test-only release forward and leave an existing output directory untouched', async t => {
  const { seedChannel, out, stage } = await carryFixture(t);
  const name = seedChannel('test', true);
  assert.deepEqual((await stage(['stable'])).files, [name, name + '.sig']);
  const original = await readFile(path.join(out, name));
  await assert.rejects(stage(['stable']), { code: 'EEXIST' });
  assert.deepEqual(await readFile(path.join(out, name)), original);
});

test('invalid or incomplete unchanged pairs never leave staging files', async t => {
  const { state, seedAll, seedChannel, root, stage } = await carryFixture(t);
  seedAll();
  const name = 'lunden-manifest-test.json';
  const signature = state.previousAssets.get(name + '.sig');
  state.previousAssets.delete(name + '.sig');
  await assert.rejects(stage(['stable']), /Missing published asset/);
  assert.deepEqual(await readdir(root), ['public.pem']);

  const bad = Buffer.alloc(64);
  state.previousAssets.set(name + '.sig', { ...signature, digest: 'sha256:' + sha(bad) });
  state.previousBodies.set(name + '.sig', bad);
  await assert.rejects(stage(['stable']), /Invalid P-256/);
  assert.deepEqual(await readdir(root), ['public.pem']);

  seedChannel('test', true, undefined, undefined, 'linux-x64');
  await assert.rejects(stage(['stable']), /platform/i);
  assert.deepEqual(await readdir(root), ['public.pem']);

  for (const suffix of ['', '.sig']) {
    const source = 'lunden-manifest.json' + suffix;
    state.previousAssets.set(name + suffix, { ...state.previousAssets.get(source), name: name + suffix });
    state.previousBodies.set(name + suffix, state.previousBodies.get(source));
  }
  await assert.rejects(stage(['stable']), /Wrong release channel/);
  assert.deepEqual(await readdir(root), ['public.pem']);
});

test('a changed latest release during download stops before staging', async t => {
  const { state, seedAll, root, stage } = await carryFixture(t);
  seedAll();
  state.afterPreviousDownload = () => { state.previous = state.target; };
  await assert.rejects(stage(['test']), /Latest release changed/);
  assert.deepEqual(await readdir(root), ['public.pem']);
});

test('reject an unknown channel before reading release metadata', async t => {
  const { state, stage } = await carryFixture(t);
  for (const channel of ['win-test', 'linux-test', 'linux-stable'])
    await assert.rejects(stage([channel]), /Specify --replace/);
  assert.deepEqual(state.requests, []);
});
