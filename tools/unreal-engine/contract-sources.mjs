// #3341: src/config.js, audio-params.json and a contract's own generator change for many reasons that leave the contract's
// values alone. What a contract takes from them is in its values, so their hashes alone never make it out of date:
// settleSources puts the stored hash of those files back when nothing else in the contract differs. The file then stays
// byte for byte, and with it the stamps of the assets built from it. The hash of every other source (the web code a
// port transcribes) still counts: a change there fails --check until the port is looked at again.
const VALUE_FILES = ['src/config.js', 'tools/unreal-engine/audio-params.json'];

/** `contract` with the stored source hashes that do not matter; `stored` is the contract file's text, `generator` its script. */
export function settleSources(contract, stored, generator) {
  let old;
  try { old = JSON.parse(stored); } catch { return contract; } // missing or broken: written anew
  if (!old?.sources) return contract;
  const sources = { ...contract.sources };
  for (const file of [...VALUE_FILES, generator]) if (file in sources && old.sources[file]) sources[file] = old.sources[file];
  const settled = { ...contract, sources };
  return JSON.stringify(settled) === JSON.stringify(old) ? settled : contract;
}
