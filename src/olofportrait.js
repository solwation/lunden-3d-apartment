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

export function preparePortrait(avatar, replaceParts, eyeHeight) {
  const mesh = avatar.mesh, before = mesh.onBeforeRender;
  mesh.onBeforeRender = function (...args) {
    before.apply(this, args);
    if (avatar.portraitPending || avatar.suit || performance.now() < (avatar.portraitRetry || 0)) return;
    avatar.portraitPending = portraitScene().then(scene => {
      if (avatar.disposed) return;
      const root = scene.clone(true), face = root.getObjectByName('OlofFace'), lids = root.getObjectByName('OlofLids');
      const geometry = mesh.geometry, parts = geometry.attributes.facePart;
      const kept = [];
      for (let i = 0; i < parts.count; i += 3) {
        if (!replaceParts.has(parts.getX(i))) kept.push(i, i + 1, i + 2);
      }
      const eyes = ['OlofEyeL','OlofEyeR'].map(name => root.getObjectByName(name));
      avatar.portrait = {root, face, lids, eyes, originalIndex:geometry.index, bodyIndex:null};
      geometry.setIndex(kept);
      avatar.portrait.bodyIndex = geometry.index;
      // Combat raycasts the skinned mesh directly. Keep its original head and
      // vertex IDs for contact even while only the body is drawn.
      const raycast = mesh.raycast;
      mesh.raycast = function (ray, hits) {
        const drawn = geometry.index;
        geometry.setIndex(avatar.portrait.originalIndex);
        try { raycast.call(this, ray, hits); }
        finally { geometry.setIndex(drawn); }
      };
      root.position.y = eyeHeight;
      avatar.bones.head.add(root);
      mesh.onBeforeRender = before;
      showPortrait(avatar);
      updatePortrait(avatar);
      avatar.portraitReady?.();
    }).catch(error => {
      console.warn('Olofs ansikte kunde inte laddas', error);
      avatar.portraitRetry = performance.now() + 30000;
    }).finally(() => { avatar.portraitPending = null; });
  };
}

export function showPortrait(avatar) {
  const p = avatar.portrait;
  if (!p) return;
  p.root.visible = !avatar.suit;
  avatar.mesh.geometry.setIndex(p.root.visible ? p.bodyIndex : p.originalIndex);
}

export function updatePortrait(avatar) {
  const p = avatar.portrait;
  if (!p || !p.root.visible) return;
  const u = avatar.material.userData.u, shut = u.uBlink.value;
  p.lids.visible = shut > 0.02;
  p.lids.scale.y = shut;
  p.lids.position.y = (1 - shut) * p.lids.userData.hinge;
  const weights = p.face.morphTargetInfluences, target = p.face.morphTargetDictionary;
  weights[target.speech] = u.uMouth.value;
  weights[target.smile] = Math.max(avatar.greetingSmile || 0, u.uExpr.value.x);
  for (const eye of p.eyes) {
    // The source eyeballs have a 14.4 mm radius. Match the gaze offset in metres.
    eye.rotation.y = Math.asin(Math.max(-0.75, Math.min(0.75, u.uGaze.value.x / 0.0144)));
    eye.rotation.x = -Math.asin(Math.max(-0.75, Math.min(0.75, u.uGaze.value.y / 0.0144)));
  }
}
