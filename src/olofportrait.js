import { lowMemory } from './lowmemory.js';
import { modelURL } from './modelurl.js';

// Each visible Olof owns his expression, while the scene's meshes, materials
// and skin texture are shared. The parked, hidden driver costs no asset fetch.
let loading;
function portraitScene() {
  if (!loading) loading = import('three/addons/loaders/GLTFLoader.js').then(async ({ GLTFLoader }) => {
    const path = lowMemory ? '../models/olof-portrait-phone.glb' : '../models/olof-portrait-desktop.glb';
    const { scene } = await new GLTFLoader().loadAsync(modelURL(path, import.meta.url).href);
    const face = scene.getObjectByName('OlofFace');
    face.material.color.setScalar(face.material.userData.linearGain);
    return scene;
  }).catch(error => { loading = undefined; throw error; });
  return loading;
}

async function portrait(avatar) {
  if (!avatar.look.olofPortrait) return (await import(modelURL('./avatarhead.js', import.meta.url).href)).makeHead(avatar);
  return olofHead();
}

/** His own head, for one figure. */
export async function olofHead() {
  const root = (await portraitScene()).clone(true), face = root.getObjectByName('OlofFace'), lids = root.getObjectByName('OlofLids');
  const eyes = ['OlofEyeL','OlofEyeR'].map(name => root.getObjectByName(name));
  return {root, face, lids, eyes};
}

export function preparePortrait(avatar, replaceParts, eyeHeight, headY, partIDs) {
  const mesh = avatar.mesh, before = mesh.onBeforeRender;
  // #3478: the procedural face is for hits only. Nothing of the figure is drawn until its head is on, except where the head is not
  // seen (the own body, the mask) and after a failed download, until the next try.
  avatar.headless = () => avatar.human?.drawn() ? avatar.human.pending : !avatar.portrait && !avatar.suit && !avatar.portraitRetry;
  mesh.onBeforeRender = function (...args) {
    before.apply(this, args);
    if (avatar.human?.drawn()) return; // #3440: the shared person has a face of its own
    const own = avatar.material.userData.u.uSelfView.value.x;
    if (!own) avatar.ensurePortrait();
    mesh.geometry.setDrawRange(0, !own && avatar.headless() ? 0 : Infinity);
  };
  // Combat raycasts the skinned mesh directly. Keep its original head and
  // vertex IDs for contact even while only the body, or nothing yet, is drawn.
  const raycast = mesh.raycast;
  mesh.raycast = function (ray, hits) {
    const geometry = mesh.geometry, drawn = geometry.index, { start, count } = geometry.drawRange;
    if (avatar.portrait) geometry.setIndex(avatar.portrait.originalIndex);
    geometry.setDrawRange(0, Infinity);
    try { raycast.call(this, ray, hits); }
    finally { geometry.setIndex(drawn); geometry.setDrawRange(start, count); }
  };
  // Cards need the same face before their single paint. In the world, keep
  // loading lazy: a hidden character never asks for a head.
  avatar.ensurePortrait = () => {
    if (avatar.human?.drawn()) return avatar.human.ensure();
    if (avatar.portrait || avatar.disposed || avatar.suit || performance.now() < (avatar.portraitRetry || 0)) return;
    if (avatar.portraitPending) return avatar.portraitPending;
    avatar.portraitPending = portrait(avatar).then(p => {
      if (avatar.disposed) { p?.dispose?.(); return; }
      const {root} = p;
      const geometry = mesh.geometry, parts = geometry.attributes.facePart;
      const kept = p.fit ? p.fit(headY+eyeHeight,partIDs) : [];
      if (!p.fit) for (let i = 0; i < parts.count; i += 3) {
        if (!replaceParts.has(parts.getX(i))) kept.push(i, i + 1, i + 2);
      }
      avatar.portrait = {...p, originalIndex:geometry.index, bodyIndex:null};
      geometry.setIndex(kept);
      avatar.portrait.bodyIndex = geometry.index;
      root.position.y = eyeHeight + avatar.material.userData.u.uNeck.value;
      avatar.bones.head.add(root);
      mesh.onBeforeRender = before;
      geometry.setDrawRange(0, Infinity);
      showPortrait(avatar);
      updatePortrait(avatar);
      avatar.portraitReady?.();
    }).catch(error => {
      console.warn('Ansiktet kunde inte laddas', error);
      avatar.portraitRetry = performance.now() + 30000;
      avatar.portraitReady?.();
    }).finally(() => { avatar.portraitPending = null; });
    return avatar.portraitPending;
  };
}

export function showPortrait(avatar) {
  const p = avatar.portrait;
  if (!p) return;
  p.root.visible = !avatar.suit && !avatar.human?.worn;
  avatar.material.userData.u.uOlofHead.value = p.root.visible && p.lids ? 1 : 0;
  avatar.material.userData.u.uSharedHead.value = p.root.visible && !p.lids ? 1 : 0;
  avatar.mesh.geometry.setIndex(p.root.visible ? p.bodyIndex : p.originalIndex);
}

export function updatePortrait(avatar, p = avatar.portrait) {
  if (!p || !p.root.visible) return;
  const u = avatar.material.userData.u, shut = u.uBlink.value;
  const weights = p.face.morphTargetInfluences, target = p.face.morphTargetDictionary;
  if (p.lids) {
    p.lids.visible = shut > 0.02;
    p.lids.scale.y = shut;
    p.lids.position.y = (1 - shut) * p.lids.userData.hinge;
  } else {
    weights[target.blink] = shut;
    weights[target.kiss] = u.uKiss.value;
    for (const eye of p.eyes) eye.visible = shut < .93;
  }
  weights[target.speech] = u.uMouth.value;
  weights[target.smile] = Math.max(avatar.greetingSmile || 0, u.uExpr.value.x);
  for (const eye of p.eyes) {
    // The source eyeballs have a 14.4 mm radius. Match the gaze offset in metres.
    eye.rotation.y = Math.asin(Math.max(-0.75, Math.min(0.75, u.uGaze.value.x / 0.0144)));
    eye.rotation.x = -Math.asin(Math.max(-0.75, Math.min(0.75, u.uGaze.value.y / 0.0144)));
  }
}
