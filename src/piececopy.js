// More than one of the same piece of furniture (#3545): how a copy is named in the shared layout. `f-copy-3-sofa-0-4.1-12.2-0-0` is
// copy number 3 of `f-sofa-0-4.1-12.2-0-0`. A copy is an ordinary entry there, so an older page simply does not show it. No Three and
// no DOM: the Worker reads ids with the same code.
const COPY = /^f-copy-(\d{1,6})-/;

export const isCopy = (id) => COPY.test(id);
/** The id of the piece that was copied: what it is, and which choices it has. Any other id is its own. */
export const sourceId = (id) => String(id).replace(COPY, 'f-');
/** A copy of a copy is a copy of the same original. */
export const copyId = (number, id) => `f-copy-${number}-${sourceId(id).slice(2)}`;
/** A number no copy among `ids` has. */
export const nextCopy = (ids) => ids.reduce((most, id) => Math.max(most, Number(COPY.exec(id)?.[1] ?? 0)), 0) + 1;

const ONE_OF_A_KIND = ['basketholder', 'xmastree']; // the ball belongs to its holder; the tree comes and goes with Christmas
/** Can there be more of it? */
export const copyable = (piece) => !!piece && !piece.materialOnly && !ONE_OF_A_KIND.includes(piece.item.type);
