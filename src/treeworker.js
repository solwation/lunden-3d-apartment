// Grows the site's trees beside the page (#3585, src/treegrow.js): one message in per job, one out. Started by src/sitetrees.js.
import { buffersOf, growTree } from './treegrow.js';

self.onmessage = ({ data }) => {
  try { const made = growTree(data); self.postMessage({ id: data.id, made }, buffersOf(made)); }
  catch (e) { self.postMessage({ id: data.id, error: String(e?.message ?? e) }); }
};
