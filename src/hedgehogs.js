import * as THREE from 'three';
import { HEDGEHOGS } from './config.js';
import { HedgehogBrain } from './hedgehogbrain.js';
import { Hearts } from './pingping.js';
import { creature } from './bestiarymetadata.js';
import { discoverCreature } from './bestiaryevents.js';
import { lampLit } from './lamplit.js';
import { sfx } from './audio.js';

// #3572: hedgehogs on the lawns at night (src/hedgehogbrain.js says what they do, this file draws them). Realism Foundry 3D's hedgehog
// (src/foundry-hedgehog.js) is made once, a few milliseconds a frame, when somebody comes near the first of them at night; the
// others are clones with a skeleton and a mixer of their own. The gaits and the movements are the model's own clips.

const C = HEDGEHOGS, ONCE = new Set(['curl', 'uncurl', 'eat']), frame = () => new Promise((done) => (document.hidden ? setTimeout(done, 0) : requestAnimationFrame(() => done())));

export class Hedgehogs {
  /** `ground(x, z)`; `walkable(x, z)`: grass; `trees` [{ x, z }]; `people()`: everybody in sight [{ id, x, y, z, low }]; `worms`: the
   * Digging (its `nearest` and `eat`); `onFed(wormId)`. */
  constructor({ scene, camera, ground, walkable, trees = [], people, worms, month = () => 7, daylight = () => 1, lamp = () => 0, onFed = null, lowMemory = false }) {
    Object.assign(this, { scene, camera, ground, people, worms, month, daylight, lamp, onFed, lowMemory, night: false, seen: new Map(), model: null });
    this.now = () => Date.now() / 1000; // tests replace it
    this.drawDist = lowMemory ? C.drawDistPhone : C.drawDist;
    this.animals = C.animals.map((spec, id) => ({ spec, brain: new HedgehogBrain(spec, id, { trees, ok: walkable }), group: null, snuffle: 3 + id * 2, clip: '' }));
    this.v = new THREE.Vector3();
  }

  async build() {
    const [{ hedgehogSteps }, { clone }, { earthworm }] = await Promise.all([import('./foundry-hedgehog.js'), import('three/addons/utils/SkeletonUtils.js'), import('./foundry-sandpit.js')]);
    let until = 0;
    const steps = hedgehogSteps({ detail: 'light' }, () => performance.now() > until), ms = C.buildMs[this.lowMemory ? 1 : 0];
    for (;;) {
      until = performance.now() + ms;
      const { done, value } = steps.next();
      if (done) { this.model = value; break; }
      await frame();
    }
    // where the mouth is when it picks something up
    this.model.seek('eat', 0.25); this.mouth = this.model.mouth.getWorldPosition(new THREE.Vector3()).z; this.model.seek('walk', 0);
    await frame();
    for (const a of this.animals) {
      const root = clone(this.model.root), group = a.group = new THREE.Group();
      group.name = `hedgehog-${a.spec.name}`; group.scale.setScalar(a.spec.size); group.visible = false; group.add(root);
      root.traverse((m) => { if (m.isMesh) { m.castShadow = m.receiveShadow = true; m.raycast = () => {}; m.userData.noDetail = true; } });
      a.mouth = root.getObjectByName('Mouth');
      a.mixer = new THREE.AnimationMixer(root);
      a.actions = Object.fromEntries(this.model.clips.map((c) => { const k = a.mixer.clipAction(c); if (ONCE.has(c.name)) { k.setLoop(THREE.LoopOnce); k.clampWhenFinished = true; } return [c.name, k]; }));
      a.brain.mouth = this.mouth * a.spec.size;
      const worm = earthworm({ detail: 'light', pose: 'straight' }); // the one in its mouth
      a.worm = worm.root; a.worm.visible = false; a.worm.traverse((m) => { if (m.isMesh) { m.raycast = () => {}; m.frustumCulled = false; } });
      a.lit = [lampLit(group), lampLit(a.worm)];
      this.scene.add(group, a.worm);
      this.onBuilt?.(group);
      await frame();
    }
    this.hearts = new Hearts(this.scene, C.hearts, C.heartScale);
  }

  /** How everybody moves: { x, z, speed, still, low }. */
  watch(dt) {
    const list = [], now = new Set();
    for (const p of this.people()) {
      const s = this.seen.get(p.id) ?? { x: p.x, z: p.z, still: 0, speed: 0 }, d = Math.hypot(p.x - s.x, p.z - s.z);
      if (dt > 0) { const v = d > 5 ? 0 : d / dt; s.speed += (v - s.speed) * Math.min(1, dt * 6); s.still = v < C.shy.slow ? s.still + dt : 0; }
      Object.assign(s, { x: p.x, z: p.z, low: !!p.low }); this.seen.set(p.id, s); now.add(p.id);
      list.push(s);
    }
    for (const id of this.seen.keys()) if (!now.has(id)) this.seen.delete(id);
    return list;
  }
  /** Would nobody notice something appearing at (x, z)? */
  unseen(x, z) {
    const eye = this.camera.position, d = Math.hypot(x - eye.x, z - eye.z);
    if (d > C.unseen) return true;
    this.camera.getWorldDirection(this.v);
    return d > 2 && ((x - eye.x) * this.v.x + (z - eye.z) * this.v.z) / d < 0.2;
  }

  update(dt, hidden = false) {
    const eye = this.camera.position, [from, to] = C.months, m = this.month(), light = this.daylight();
    this.night = m >= from && m <= to && light < (this.night ? C.light : C.dark);
    if (!this.night && this.animals.every((a) => !a.brain.out)) { if (this.shown) for (const a of this.animals) this.hide(a); this.shown = false; this.seen.clear(); return; }
    if (!this.building && !hidden && this.animals.some((a) => Math.hypot(a.spec.home[0] - eye.x, a.spec.home[1] - eye.z) < C.buildDist)) this.building = this.build().catch((error) => { console.warn('hedgehogs', error); });
    const people = this.watch(dt), now = this.now();
    for (const a of this.animals) {
      const b = a.brain, d = Math.hypot(b.x - eye.x, b.z - eye.z);
      const said = b.update(dt, { now, night: this.night, people: d < 60 ? people : [], worm: (x, z, r, id) => this.worms?.nearest(x, z, r, id) ?? null, unseen: d > 60 || this.unseen(b.x, b.z) });
      if (said === 'bite') this.bite(a);
      if (said === 'fed') this.fed(a);
      if (a.group) this.draw(a, dt, d, hidden);
    }
    this.hearts?.update(dt);
    this.shown = true;
  }
  hide(a) { if (a.group) { a.group.visible = false; a.worm.visible = false; } }

  draw(a, dt, d, hidden) {
    const b = a.brain, g = a.group, y = this.ground(b.x, b.z);
    g.visible = !hidden && b.out && d < this.drawDist && Number.isFinite(y) && Math.abs(y - this.camera.position.y) < 12;
    if (b.st !== 'eat') a.worm.visible = false;
    if (!g.visible) return;
    const s = Math.sin(b.yaw), c = Math.cos(b.yaw), e = 0.12, front = this.ground(b.x + s * e, b.z + c * e), back = this.ground(b.x - s * e, b.z - c * e);
    g.position.set(b.x, y, b.z);
    g.rotation.set(Math.abs(front - back) < 0.15 ? Math.atan2(back - front, 2 * e) : 0, b.yaw, 0, 'YXZ');
    const lamp = this.lamp(b.x, y, b.z); for (const lit of a.lit) lit(lamp);
    const name = b.act;
    if (name !== a.clip) {
      const next = a.actions[name], old = a.actions[a.clip];
      next.reset().play();
      if (old) { old.fadeOut(0.2); next.fadeIn(0.2); }
      a.clip = name;
    }
    a.actions[name].timeScale = b.rate;
    a.mixer.update(dt);
    if (a.worm.visible) this.slurp(a);
    if ((a.snuffle -= dt) < 0) {
      a.snuffle = C.snuffle[0] + Math.random() * (C.snuffle[1] - C.snuffle[0]);
      if (d < C.hear && !['freeze', 'curl', 'ball'].includes(b.st)) sfx.snuffle?.(g.position);
    }
  }
  /** The mouth closes round the end of the worm: the one on the grass becomes the one in the mouth. */
  bite(a) {
    const b = a.brain, w = b.worm;
    this.worms?.eat(w.id);
    if (!a.group?.visible) return;
    a.mixer.update(0); a.group.updateMatrixWorld(true);
    const at = a.mouth.getWorldPosition(new THREE.Vector3()), far = Math.atan2(w.x - b.end[0], w.z - b.end[1]);
    a.hang = { yaw: far, from: at.clone() };
    a.worm.visible = true; this.slurp(a);
    sfx.chew(at, 0.35);
  }
  /** It goes in from the end, with every bite. */
  slurp(a) {
    const k = Math.min(1, (a.brain.t / (2.4 * C.chew) - 0.25) / 0.55), half = 0.05, left = 1 - k;
    if (left < 0.03) { a.worm.visible = false; return; }
    a.group.updateMatrixWorld(true);
    const at = a.mouth.getWorldPosition(this.v), low = this.ground(at.x, at.z) + 0.004, drop = Math.min(0.9, Math.max(0, (at.y - low) / (2 * half * left)));
    const yaw = a.hang.yaw, flat = Math.sqrt(1 - drop * drop);
    a.worm.scale.set(1, 1, left);
    a.worm.position.set(at.x + Math.sin(yaw) * flat * half * left, at.y - drop * half * left, at.z + Math.cos(yaw) * flat * half * left);
    a.worm.rotation.set(Math.asin(drop), yaw, 0, 'YXZ');
  }
  fed(a) {
    a.worm.visible = false;
    if (a.group?.visible) { this.hearts.burst({ x: a.group.position.x, y: a.group.position.y + 0.14, z: a.group.position.z }); discoverCreature('hedgehog', 'feed'); }
    this.onFed?.(a.brain.fedWorm.id, a.spec.name);
  }

  /** For tests. */
  state() { return this.animals.map(({ spec, brain: b, group }) => ({ name: spec.name, st: b.st, act: b.act, x: b.x, z: b.z, visible: !!group?.visible, calm: b.calm })); }
}

creature({ id: 'hedgehog', no: 66, name: 'Igelkott', family: 'hedgehogs', level: 1, model: { kind: 'hedgehog' },
  info: { size: 'Omkring 25 cm lång', weight: '0,8–1,2 kg (uppskattning)', where: 'Innergårdens gräsmattor och parken vid Höje å', when: 'Från skymning till gryning, april–oktober', likes: 'Daggmask och lugn och ro' },
  facts: ['En vuxen igelkott har flera tusen taggar.', 'Den rullar ihop sig till en boll när den blir rädd.', 'Den ser dåligt men hör och luktar sig fram till maskar och skalbaggar.', 'På vintern sover den i en hög av löv.', 'Ge den aldrig mjölk. Den tål det inte.'] });
