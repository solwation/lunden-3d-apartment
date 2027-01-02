// #3588. Only shipped lines may name files. A changed answer, date or lighting preset
// without a recording keeps the browser's speech and the same caption.
export function nestClips(rows, text) {
  const match = rows.find(row => row.text === text);
  if (match) return [match.id];
  const prefix = rows.find(row => text.startsWith(row.text + ' ') &&
    rows.some(end => end.text === text.slice(row.text.length + 1)));
  if (!prefix) return [];
  return [prefix.id, rows.find(end => end.text === text.slice(prefix.text.length + 1)).id];
}

let catalogue;
export async function nestSources(text) {
  const url = new URL('../data/voices/nest.json', import.meta.url);
  catalogue ??= fetch(url).then(response => {
    if (!response.ok) throw Error('Missing speaker lines');
    return response.json();
  }).catch(error => { catalogue = null; throw error; });
  return nestClips(await catalogue, text).map(id => new URL(id + '.mp3', url).href);
}
