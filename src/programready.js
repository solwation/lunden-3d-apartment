// #3595: Direct3D compiles the figure's shaders in seconds, the local figure's in about half a minute, and the first draw with an unfinished program
// holds the whole page that long. Whoever brings a heavy material asks here first and shows it when its program is there. Without a
// warm-up (tests, the previews' own renderers) the answer is null: draw at once.
let warm = null;
export const useWarmUp = (w) => { warm = w; };
/** `objects`: meshes in the game's scene with the materials they will wear. A promise for their programs, or null when there is nothing to wait for. */
export const programsReady = (objects) => warm?.ready(objects) ?? null;
