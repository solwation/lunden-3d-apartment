// #3341: src/config.js, audio-params.json and a contract's own generator change for many reasons that leave the contract's
// values alone. What a contract takes from them is in its values, so their hashes alone never make it out of date:
// settleSources puts the stored hash of those files back when nothing else in the contract differs. The file then stays
// byte for byte, and with it the stamps of the assets built from it. The hash of every other source (the web code a
// port transcribes) still counts: a change there fails --check until the port is looked at again.
//
// #3411: the same holds for a big shared file (src/main.js, index.html …) a generator names in `followed`: one it takes only
// checked lines or computed values from. The generator must stop by itself when one of those is gone (followLines, a regular
// expression that has to match, or a digest of what it computed); the rest of the file is not the contract's business.
const VALUE_FILES = ['src/config.js', 'tools/unreal-engine/audio-params.json'];

/** Throws when web source `file` (its `text`) no longer has each of the `lines` a port follows; `where` says what to update. */
export function followLines(file, text, lines, where) {
  for (const line of lines) if (!text.includes(line)) throw new Error(`${file} no longer says: ${line} (update ${where})`);
}

/** `contract` with the stored source hashes that do not matter; `stored` is the contract file's text, `generator` its script,
 *  `followed` the shared files whose used parts the generator checks itself (#3411). */
export function settleSources(contract, stored, generator, followed = []) {
  let old;
  try { old = JSON.parse(stored); } catch { return contract; } // missing or broken: written anew
  if (!old?.sources) return contract;
  const sources = { ...contract.sources };
  for (const file of [...VALUE_FILES, generator, ...followed]) if (file in sources && old.sources[file]) sources[file] = old.sources[file];
  const settled = { ...contract, sources };
  return JSON.stringify(settled) === JSON.stringify(old) ? settled : contract;
}
