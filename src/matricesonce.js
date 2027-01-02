// #3595: three.js works out the place of every object in the scene at each render() call, and the wrappers around it (siteinstancebatch.js,
// tightfrustum.js) need the places before it does: three rounds over ~7 300 objects a picture, a fifth of the processor's time. The outermost
// wrapper does it once and the rest of that picture uses it. A picture within the picture (a mirror) gets its own round, as it may show or pose
// other things.
const held = new WeakSet();
/** Work out the places now, and `draw` without doing it again. */
export function matricesOnce(scene, camera, draw) {
  if (!camera.parent && camera.matrixWorldAutoUpdate) camera.updateMatrixWorld();
  if (!scene.matrixWorldAutoUpdate) return draw();
  scene.updateMatrixWorld();
  scene.matrixWorldAutoUpdate = false; held.add(scene);
  try { return draw(); } finally { scene.matrixWorldAutoUpdate = true; held.delete(scene); }
}
/** `draw` a picture within the picture, with its own round. */
export function matricesAgain(scene, draw) {
  if (!held.delete(scene)) return draw(); // (not what somebody else has turned off)
  scene.matrixWorldAutoUpdate = true;
  try { return draw(); } finally { scene.matrixWorldAutoUpdate = false; held.add(scene); }
}
