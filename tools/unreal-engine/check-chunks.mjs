// Check the #3300 content chunk table in unreal/Lunden/Config/DefaultGame.ini against the content tree.
// Each LundenChunk* asset type (and the Map type for the core chunk) labels the packages in its folders with one pakchunk ID. The Asset Manager names
// such guessed primary assets by their short asset name, so two assets with the same name in one type would
// warn and leave one of them to chance. The check also keeps the ID/priority rules the comment in the ini states.
import { readdir, readFile, stat } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');

export function parseChunkTypes(ini) {
  const types = [];
  for (const line of ini.split(/\r?\n/)) {
    const type = /^\+PrimaryAssetTypesToScan=\(PrimaryAssetType="(LundenChunk[A-Za-z0-9]+|Map)"/.exec(line);
    if (!type) continue;
    const rules = /Rules=\(Priority=(-?\d+),ChunkId=(\d+),bApplyRecursively=(True|False),CookRule=(\w+)\)\)$/.exec(line);
    if (!rules) throw new Error('Unreadable rules for ' + type[1]);
    types.push({ name: type[1], priority: Number(rules[1]), chunk: Number(rules[2]), recursive: rules[3] === 'True', cookRule: rules[4],
      editorOnly: /bIsEditorOnly=True/.test(line), dirs: [...line.matchAll(/\(Path="([^"]+)"\)/g)].map(m => m[1]) });
  }
  return types;
}

// CustomPrimaryAssetRules that move part of the Map type (sublevels in one folder) into its own chunk.
export function parseMapRules(ini) {
  const rules = [];
  for (const line of ini.split(/\r?\n/)) {
    const m = /^\+CustomPrimaryAssetRules=\(PrimaryAssetType="Map",FilterDirectory=\(Path="([^"]+)"\),FilterString="",Rules=\(Priority=(-?\d+),ChunkId=(\d+),bApplyRecursively=(True|False),CookRule=(\w+)\)\)$/.exec(line);
    if (/^\+CustomPrimaryAssetRules=/.test(line) && !m) throw new Error('Unreadable CustomPrimaryAssetRules: ' + line);
    if (m) rules.push({ name: 'Map:' + m[1], dir: m[1], priority: Number(m[2]), chunk: Number(m[3]), recursive: m[4] === 'True', cookRule: m[5] });
  }
  return rules;
}

async function assetNames(dir) {
  const names = [];
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    if (entry.isDirectory()) names.push(...await assetNames(path.join(dir, entry.name)));
    else if (/\.(uasset|umap)$/i.test(entry.name)) names.push(entry.name.replace(/\.[^.]+$/, '').toLowerCase());
  }
  return names;
}

export async function checkChunks(ini, contentRoot) {
  const types = parseChunkTypes(ini), problems = [], warnings = [];
  const core = types.find(t => t.name === 'Map'), folders = types.filter(t => t !== core), levels = parseMapRules(ini);
  if (!core || !folders.length) problems.push('Expected LundenChunk* asset types and the Map core chunk in DefaultGame.ini.');
  if (!/^bGenerateChunks=True$/m.test(ini) || !/^bForceOneChunkPerFile=True$/m.test(ini))
    problems.push('Chunked packaging needs bGenerateChunks=True and bForceOneChunkPerFile=True.');
  const seenDirs = levels.map(level => ({ type: level.name, dir: level.dir }));
  // The engine's Map type names worlds by package path, so it cannot clash. It is the recursive core chunk: the
  // highest priority manages shared references first, and the highest ID lets a folder chunk keep its own packages.
  if (core) {
    if (!core.dirs.includes('/Game/Lunden/Maps') || !core.recursive) problems.push('The Map type must scan /Game/Lunden/Maps recursively.');
    for (const type of [...folders, ...levels])
      if (type.chunk >= core.chunk || type.priority >= core.priority) problems.push(`${type.name} must have a lower chunk ID and priority than the Map core chunk.`);
    // A sublevel chunk only works for worlds the Map type scans; it recurses so that what only its levels reach follows.
    for (const level of levels) {
      if (!core.dirs.includes(level.dir)) problems.push(`${level.name}: the Map type must scan ${level.dir}.`);
      if (!level.recursive || level.cookRule !== 'Unknown') problems.push(`${level.name} must be recursive with CookRule=Unknown.`);
      if (folders.some(t => t.chunk === level.chunk)) problems.push(`${level.name} must not share chunk ${level.chunk} with a folder type.`);
    }
  }
  for (const type of folders) {
    if (!type.editorOnly || type.cookRule !== 'Unknown') problems.push(type.name + ' must be editor-only with CookRule=Unknown.');
    if (type.recursive) problems.push(type.name + ' must not apply recursively (it would take the Blueprints it references from the core chunk).');
    if (type.chunk < 1) problems.push(type.name + ' must not label chunk 0 (engine and global content).');
    const names = new Map();
    for (const dir of type.dirs) {
      if (!dir.startsWith('/Game/')) { problems.push(type.name + ': not a /Game path: ' + dir); continue; }
      for (const other of seenDirs)
        if ((dir + '/').startsWith(other.dir + '/') || (other.dir + '/').startsWith(dir + '/'))
          problems.push(`${type.name}: ${dir} overlaps ${other.type}'s ${other.dir}`);
      seenDirs.push({ type: type.name, dir });
      const local = path.join(contentRoot, ...dir.slice('/Game/'.length).split('/'));
      // Generated folders come from the local import (git-ignored); a missing one only leaves its chunk smaller.
      if (!await stat(local).then(s => s.isDirectory(), () => false)) { warnings.push(type.name + ': no local folder ' + dir); continue; }
      for (const name of await assetNames(local)) {
        if (names.has(name)) problems.push(`${type.name}: asset name ${name} occurs in both ${names.get(name)} and ${dir}`);
        else names.set(name, dir);
      }
    }
  }
  return { types, problems, warnings };
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  const ini = await readFile(path.join(repo, 'unreal/Lunden/Config/DefaultGame.ini'), 'utf8');
  const { types, problems, warnings } = await checkChunks(ini, path.join(repo, 'unreal/Lunden/Content'));
  for (const warning of warnings) console.warn('warning: ' + warning);
  for (const problem of problems) console.error(problem);
  if (problems.length) process.exit(1);
  const chunks = new Set([...types, ...parseMapRules(ini)].map(t => t.chunk));
  console.log(`chunks ok: ${types.length} asset types and ${parseMapRules(ini).length} sublevel rules in ${chunks.size} chunks`);
}
