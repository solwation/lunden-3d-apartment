import * as THREE from 'three';
import { lampLit } from './lamplit.js';

// The models one plays and digs with (#3572): the sandbox's toys, an earthworm and the hole a spade leaves, all Realism Foundry 3D's
// (src/foundry-sandpit.js), loaded when the first of them is needed. The builders are life-sim views (lifemodels.js `buildModel`): an empty
// group at once, the model in it as soon as it is there.

let library;
export const sandpitLibrary = () => (library ??= import('./foundry-sandpit.js'));

/** Put `root` into a view's group: aimed at like the rest of it, with the shadows of an ordinary small thing. */
function fill(group, root, shadow = true) {
  root.traverse((m) => { m.userData.door = group.userData.door; if (m.isMesh) m.castShadow = m.receiveShadow = shadow; });
  group.add(root);
}
/** A box to aim at round something small. */
function pick(group, size, y) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(...size), new THREE.MeshBasicMaterial({ visible: false }));
  m.position.y = y; m.userData.ghost = true; // (not a thing standing there)
  group.add(m);
  return m;
}

export function sandToy(def) {
  const object = new THREE.Group(), view = { object, grip: [0, 0.02, 0] };
  pick(object, def.toy.item === 'mould' ? [0.16, 0.08, 0.16] : def.toy.item === 'bucket' ? [0.2, 0.18, 0.2] : [0.16, 0.07, 0.46], def.toy.item === 'bucket' ? 0.08 : 0.03);
  view.ready = sandpitLibrary().then(({ sandToys }) => {
    const toy = sandToys({ ...def.toy, detail: 'light' }), { root, set } = toy;
    view.lift = set ? (k) => set({ lift: k }) : null;
    view.lift?.(1);
    view.grip.splice(0, 3, ...toy.places.grip); // (config.js `held` puts this spot in the hand)
    fill(object, root); view.show(view.last);
  }).catch((error) => console.warn('sand toy', error));
  /** A bucket hangs in its handle. */
  view.show = (item) => { view.last = item; view.lift?.(item?.place?.at === 'hand' ? 1 : 0); };
  return view;
}

/** A worm: lying where it is put, over the finger in the hand. `view.play(name)` starts a movement ('Wriggle' | 'Burrow'); `view.tick(dt)`. */
export function earthworm() {
  const object = new THREE.Group(), view = { object, grip: [0, 0, 0], length: 0.1, now: 'Wriggle' };
  pick(object, [0.2, 0.07, 0.2], 0.03);
  view.ready = sandpitLibrary().then((lib) => {
    view.forms = Object.fromEntries(['lying', 'hanging'].map((pose) => {
      const { root, clips } = lib.earthworm({ pose, length: view.length, detail: 'light' }), mixer = new THREE.AnimationMixer(root);
      const actions = Object.fromEntries(clips.map((c) => [c.name, mixer.clipAction(c)]));
      if (actions.Burrow) { actions.Burrow.setLoop(THREE.LoopOnce); actions.Burrow.clampWhenFinished = true; }
      fill(object, root); root.traverse((m) => { if (m.isMesh) m.castShadow = false; });
      return [pose, { root, mixer, actions }];
    }));
    view.lamp = lampLit(object); // outdoors at night (src/digging.js)
    view.forms.hanging.actions.Wriggle.play(); view.play(view.now); view.show(view.last);
  }).catch((error) => console.warn('earthworm', error));
  view.show = (item) => {
    view.last = item; if (!view.forms) return;
    const held = item?.place?.at === 'hand';
    view.forms.hanging.root.visible = held; view.forms.lying.root.visible = !held;
  };
  view.play = (name) => {
    view.now = name; if (!view.forms) return;
    const { mixer, actions } = view.forms.lying; mixer.stopAllAction(); actions[name].reset().play();
  };
  view.tick = (dt) => { if (view.forms) for (const f of Object.values(view.forms)) if (f.root.visible) f.mixer.update(dt); };
  return view;
}
