// Stage unchanged signed manifest pairs for the next Unreal release.
import { mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';
import { fetchUnchangedManifests } from './promote-release.mjs';

export async function stageUnchangedManifests({ replace, publicKey, out }) {
  const directory = path.resolve(out);
  const { sourceTag, pairs } = await fetchUnchangedManifests(replace, await readFile(publicKey, 'utf8'));
  // Reserve a new directory only after every pair is verified.
  await mkdir(directory);
  try {
    for (const [name, bytes] of pairs) await writeFile(path.join(directory, name), bytes, { flag: 'wx' });
  } catch (error) {
    await rm(directory, { recursive: true, force: true });
    throw error;
  }
  return { sourceTag, directory, files: [...pairs.keys()] };
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  try {
    const { values } = parseArgs({ options: {
      replace: { type: 'string', multiple: true }, 'public-key': { type: 'string' }, out: { type: 'string' }
    } });
    if (!values.replace || !values['public-key'] || !values.out)
      throw Error('Usage: node tools/unreal-engine/carry-release-manifests.mjs --replace CHANNEL --public-key FILE --out NEW_DIR');
    const { sourceTag, directory, files } = await stageUnchangedManifests({
      replace: values.replace, publicKey: values['public-key'], out: values.out
    });
    console.log(`${sourceTag} → ${directory}`);
    console.log(files.length ? files.join('\n') : 'No unchanged manifest pairs.');
  } catch (error) {
    console.error('Could not stage release manifests:', error.message);
    process.exitCode = 1;
  }
}
