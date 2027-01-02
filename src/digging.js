import * as THREE from 'three';
import { COURTYARD, DIGGING as D } from './config.js';
import { sandbox, inSandbox } from './sandbox.js';
import { sandpitLibrary } from './sandpitmodels.js';
import { stepInfo } from './stepsurface.js';
import { snowLies } from './snowcover.js';
import { heldItem } from './holdable.js';
import { lampLit } from './lamplit.js';
import { sfx } from './audio.js';

// #3572: a spade and some other toys lie in the courtyard's sandboxes; with the spade one digs on a lawn for worms. The toys and the worms are
// life-sim instances (ITEMS in config.js): carried, pocketed, put down, saved and shared with the room like everything else there. A sandbox is
// their store, so a toy goes back to where it lay. What is ours here: where one may dig and why not, the holes (saved for this player,
// `digs` in the home's stock; the grass closes over them in real time) and the worms that lie on grass, which go down again after a while.

const TOYS = [['sandSpade', 'spade', 0.6], ['sandBucket', 'bucket', 0.3], ['sandMould', 'mould', 0.2], ['sandRake', 'rake', -1.9]];
const isSpade = (life, item) => life.items.has(item, 'spade');

/** Why one cannot dig at (x, y, z), in Swedish, or null on a lawn. */
export function digRefusal(world, { x, y, z }, month = 7) {
  if (inSandbox(x, z)) return 'I sanden finns inga maskar – gräv i en gräsmatta';
  if (COURTYARD.beds.some((b) => x > b.x0 && x < b.x1 && z > b.z0 && z < b.z1)) return 'Gräv inte i odlingslådan – prova gräsmattan';
  const s = stepInfo(world, { x, y, z });
  if (s.where !== 'ground') return 'Här går det inte att gräva – prova gräsmattan';
  if (s.road) return 'Asfalten är för hård – prova gräsmattan';
  if (s.surface === 'hard') return 'Plattorna är för hårda – prova gräsmattan';
  if (s.surface !== 'grass') return 'I gruset finns inga maskar – prova gräsmattan';
  if (snowLies(month)) return 'Marken är frusen';
  return null;
}

export class Digging {
  /** `ground(x, z)`: the drawn ground; `rain()`: weather.rain; `onWorm()`: one was found. */
  constructor({ scene, camera, life, world, ground, month = () => 7, rain = () => 0, say = () => {}, lamp = () => 0, onWorm = null, rnd = Math.random }) {
    Object.assign(this, { scene, camera, life, world, ground, month, rain, say, lamp, onWorm, rnd, holes: [], worms: new Map(), wetUntil: 0, mesh: null, clock: 0, boxes: [], lying: new Map(), spadeT: 0 });
    this.elsewhere = () => 0; // (type, store, slot) → how many of them other players have (main.js: lifeshare.js)
    this.now = () => Date.now() / 1000; // tests replace it
    COURTYARD.sandboxes.forEach((_, i) => this.box(i));
    this.target = { kind: 'life', name: 'gräsmattan', dig: null, pickable: new THREE.Object3D(), blocked: false };
    this.target.options = () => life.options(this.target);
    this.target.toggle = () => life.run(this.target);
    this.actions();
    life.keepPart('digs', { save: () => (this.holes.length ? this.holes.map((h) => [+h.x.toFixed(2), +h.z.toFixed(2), +h.yaw.toFixed(2), Math.round(h.t)]) : null), load: (v) => this.load(v) });
    life.items.on((kind, item) => { if (item.type !== 'earthworm') return; if (kind === 'remove') this.worms.delete(item.id); else if (kind !== 'change') this.worms.set(item.id, { item, t: 0, down: 0, stay: D.stay + (this.rnd() * 2 - 1) * D.spread, claimed: 0 }); });
  }

  // --- the sandbox as the toys' place ---------------------------------------------------------------------------------------
  box(i) {
    const I = this.life.items, { box: s, y, spots } = sandbox(i), id = `sandbox${i}`, root = new THREE.Group(), toys = TOYS.slice(0, i ? 3 : 4);
    root.name = id; this.scene.add(root);
    const anchors = toys.map(([, spot, yaw]) => {
      const [x, z] = spots[spot], a = new THREE.Object3D(), e = 0.08;
      a.position.set(x, y(x, z) - 0.006, z); // a little way into the sand, and lying as it slopes
      const n = new THREE.Vector3(y(x - e, z) - y(x + e, z), 2 * e, y(x, z - e) - y(x, z + e)).normalize();
      a.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), n).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), yaw));
      root.add(a);
      return a;
    });
    I.addStore({ id, name: 'sandlådan', slots: toys.map(() => ({ size: 'm' })), accepts: ['sandToy'], fullText: 'Sandlådan är full av leksaker' });
    this.life.anchors.set(id, (slot) => anchors[slot]);
    const pick = new THREE.Mesh(new THREE.BoxGeometry(s.x1 - s.x0 - 0.3, 0.06, s.z1 - s.z0 - 0.3), new THREE.MeshBasicMaterial({ visible: false }));
    pick.position.set((s.x0 + s.x1) / 2, 0.16, (s.z0 + s.z1) / 2); root.add(pick);
    const ray = pick.raycast.bind(pick);
    pick.raycast = (r, hits) => { if (this.holdsToy) ray(r, hits); }; // (only with a toy to put back in the hand)
    const target = { kind: 'life', name: 'sandlådan', store: id, pickable: pick, outlineRoot: root };
    target.options = () => this.life.options(target); target.toggle = () => this.life.run(target);
    Object.defineProperties(target, { blocked: { get: () => !target.options().some((a) => !a.reason) }, blockedText: { get: () => target.options()[0]?.reason ?? null } });
    pick.userData.door = target;
    (this.life.storeTargets ??= []).push(target);
    toys.forEach(([type], slot) => this.life.stock.push([type, id, slot, () => !this.elsewhere(type, id, slot)])); // (not while another player has it)
    this.boxes.push({ id, empty: 0, wait: D.spade.back + this.rnd() * D.spade.spread });
  }
  /** #3590: the room's things have replaced ours (lifeshare.js): toys it has never had are laid out, and a spade at once. */
  refill() { for (const b of this.boxes) { this.life.restock(b.id); b.empty = Infinity; } this.spades(0); }
  /** #3590: every sandbox has a spade. One that is gone (another player has it, or left it somewhere) is made up for after a while, unless
   *  this player carries one; a spade left lying about is tidied away in the end, so they do not gather. */
  spades(dt) {
    const I = this.life.items, S = D.spade, all = I.ofType('sandSpade'), carrying = all.some((i) => i.place.at === 'hand' || i.place.at === 'pocket');
    for (const b of this.boxes) {
      if (all.some((i) => i.place.at === 'slot' && i.place.store === b.id)) { b.empty = 0; continue; }
      if ((b.empty += dt) < b.wait || carrying) continue;
      if (all.filter((i) => i.home?.store === b.id).length + this.elsewhere('sandSpade', b.id) >= S.most) continue;
      const slot = I.check({ type: 'sandSpade' }, { at: 'slot', store: b.id, slot: 0 }) ? I.freeSlot(b.id, { type: 'sandSpade' }) : 0;
      if (slot >= 0 && this.life.create('sandSpade', { at: 'slot', store: b.id, slot }, { home: { at: 'slot', store: b.id, slot: 0 } })) b.empty = 0;
    }
    const lying = new Map();
    for (const i of all) {
      if (i.place.at !== 'world') continue;
      const key = i.place.pos.join(), was = this.lying.get(i.id), t = was?.key === key ? was.t + dt : 0;
      if (t > S.tidy) I.remove(i); else lying.set(i.id, { key, t });
    }
    this.lying = lying;
  }
  get holdsToy() { const h = heldItem(); return !!h?.lifeItem && this.life.items.has(h.item, 'sandToy'); }

  // --- digging ---------------------------------------------------------------------------------------------------------
  /** With the spade in the hand, aimed at a spot outdoors where it could be put down (main.js `placeTarget`): dig there, or put it down. */
  aim(item, place) {
    if (!item?.lifeItem || item.life !== this.life || !place || place.item !== item || !isSpade(this.life, item.item) || this.indoors?.(place.point)) return null;
    this.target.dig = place;
    return this.target;
  }
  actions() {
    const life = this.life, A = life.actions, why = (c) => digRefusal(this.world, c.raw.dig.point, this.month());
    const near = (c) => this.holes.some((h) => Math.hypot(h.x - c.raw.dig.point.x, h.z - c.raw.dig.point.z) < D.space);
    A.define({
      id: 'dig', order: 0, duration: D.seconds, label: 'gräva efter mask',
      applies: (c) => !!c.raw?.dig && !why(c),
      check: (c, { committing } = {}) => (!committing && near(c) ? 'Här har du redan grävt – prova en bit bort' : null),
      reserve: (c) => ({ inputs: [c.held] }),
      animate: (c, k, job) => this.stab(c, k, job),
      commit: (c, job) => this.turn(job.at ?? c.raw.dig.point),
      done: (c) => this.rest(c), cancel: (c) => this.rest(c),
      consumes: 'nothing', result: 'a hole in the lawn and perhaps a worm beside it',
    });
    A.define({
      id: 'putSpade', order: 20, label: (c) => `lägga ner ${life.items.name(c.held)}`, applies: (c) => !!c.raw?.dig,
      run: (c) => c.heldView.placeAt(c.raw.dig.point, c.raw.dig.yaw), consumes: 'nothing', result: 'the spade lies there',
    });
    A.define({ id: 'noDig', order: 40, label: 'gräva efter mask', applies: (c) => !!c.raw?.dig && !!why(c), check: why, run: () => {}, consumes: 'nothing', result: 'nothing: it says why' });
  }
  /** The spade goes down `stabs` times; earth flies at the turn of each. */
  stab(c, k, job) {
    const v = c.heldView; if (!v?.held) return;
    job.at ??= c.raw.dig.point.clone();
    const h = v.heldPose, n = Math.floor(k * D.stabs), u = k * D.stabs - n, down = k >= 1 ? 0 : Math.sin(Math.PI * Math.min(1, u * 1.35)) ** 2;
    v.model.position.set(h.pos.x * (1 - 0.35 * down), h.pos.y - D.lift * down, h.pos.z - 0.1 * down);
    v.model.rotation.set(h.rot.x + D.dip * down, h.rot.y, h.rot.z);
    if (u > 0.35 && job.stabbed !== n && k < 1) { job.stabbed = n; sfx.dig?.(job.at); }
  }
  rest(c) { const v = c.heldView; if (v?.held) { v.model.position.copy(v.heldPose.pos); v.model.rotation.copy(v.heldPose.rot); } }
  /** The turf at `p` is turned, and there may be a worm. */
  turn(p) {
    const yaw = Math.atan2(this.camera.position.x - p.x, this.camera.position.z - p.z);
    this.holes.push({ x: p.x, z: p.z, yaw, t: this.now() });
    if (this.holes.length > D.maxHoles) this.holes.shift();
    this.show(); this.draw();
    const odds = this.worms.size >= D.maxWorms ? 0 : this.now() < this.wetUntil ? D.wet : D.chance;
    if (this.rnd() >= odds) { this.say(this.worms.size >= D.maxWorms ? 'Ingen mask här. Mata igelkottarna med dem du har.' : 'Ingen mask här. Prova en bit bort.'); return true; }
    // it lies on the edge of the hole toward the one who dug
    const s = Math.sin(yaw), c = Math.cos(yaw), x = p.x + s * D.beside, z = p.z + c * D.beside;
    const worm = this.life.create('earthworm', { at: 'world', pos: [x, this.ground(x, z) + 0.02, z], yaw: yaw + 1.2 });
    if (worm) { this.say('En mask! Ta den innan den gräver ner sig igen.'); this.onWorm?.(worm); }
    return true;
  }

  // --- the holes -------------------------------------------------------------------------------------------------------
  load(v) {
    this.holes = (Array.isArray(v) ? v : []).filter((h) => Array.isArray(h) && h.length === 4 && h.every(Number.isFinite)).slice(-D.maxHoles).map(([x, z, yaw, t]) => ({ x, z, yaw, t }));
    if (this.holes.length) this.show();
    this.draw();
  }
  /** The drawn turf: one instanced mesh, made with the first hole. */
  show() {
    this.building ??= sandpitLibrary().then(({ dugTurf }) => {
      const { root, mesh } = dugTurf({ size: D.hole, grass: 'summer', detail: 'light' });
      root.updateMatrixWorld(true);
      const m = this.mesh = new THREE.InstancedMesh(mesh.geometry.applyMatrix4(mesh.matrixWorld), mesh.material, D.maxHoles);
      Object.assign(m, { name: 'dug-turf', receiveShadow: true, frustumCulled: false, count: 0 });
      m.raycast = () => {}; m.userData.noDetail = true;
      this.lit = lampLit(m);
      this.scene.add(m); this.onBuilt?.(m);
      this.draw();
    }).catch((error) => { this.building = null; console.warn('dug turf', error); });
  }
  draw() {
    const m = this.mesh; if (!m) return;
    const now = this.now(), M = new THREE.Matrix4(), q = new THREE.Quaternion(), t = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0), e = 0.15;
    this.holes.forEach((h, i) => {
      const left = D.regrow - (now - h.t), k = Math.max(0.01, Math.min(1, left / D.fade)), g = (x, z) => this.ground(x, z), y = g(h.x, h.z);
      const n = new THREE.Vector3(g(h.x - e, h.z) - g(h.x + e, h.z), 2 * e, g(h.x, h.z - e) - g(h.x, h.z + e)).normalize();
      q.setFromUnitVectors(up, n).multiply(t.setFromAxisAngle(up, h.yaw));
      m.setMatrixAt(i, M.compose(new THREE.Vector3(h.x, y - 0.03 * (1 - k), h.z), q, new THREE.Vector3(1, k, 1)));
    });
    m.count = this.holes.length; m.visible = m.count > 0;
    m.instanceMatrix.needsUpdate = true;
  }

  // --- the worms ---------------------------------------------------------------------------------------------------------
  /** Does the worm lie on grass (and not on a table, a walk or a floor)? */
  onGrass({ place }) {
    if (place?.at !== 'world') return false;
    const [x, y, z] = place.pos;
    return !inSandbox(x, z) && Math.abs(y - this.ground(x, z)) < 0.1 && stepInfo(this.world, { x, y, z }).surface === 'grass';
  }
  /** The nearest worm on the grass within `reach` m (or the one called `id`): { id, x, z, yaw, length }, else null. Whoever asks for one by id has it. */
  nearest(x, z, reach, id = null) {
    let best = null, d = reach;
    for (const w of this.worms.values()) {
      if (!w.grass || w.down || (id !== null && w.item.id !== id)) continue;
      const [wx, , wz] = w.item.place.pos, r = Math.hypot(wx - x, wz - z);
      if (r < d) { d = r; best = w; }
    }
    if (!best) return null;
    if (id !== null) best.claimed = this.clock + 1; // somebody is on the way: it stays up
    return { id: best.item.id, x: best.item.place.pos[0], z: best.item.place.pos[2], yaw: best.item.place.yaw ?? 0, length: 0.1 };
  }
  /** It was eaten. */
  eat(id) { const it = this.life.items.get(id); if (it) this.life.items.remove(it); }

  update(dt) {
    this.clock += dt;
    if ((this.spadeT += dt) >= 1) { this.spades(this.spadeT); this.spadeT = 0; }
    if (this.rain() > 0.05) this.wetUntil = this.now() + D.rainMemory;
    if (this.holes.length && this.lit) { const h = this.holes.at(-1); this.lit(this.lamp(h.x, this.ground(h.x, h.z), h.z)); }
    if (this.holes.length && (this.drawT = (this.drawT ?? 0) + dt) > 0.5) {
      this.drawT = 0;
      const now = this.now(), n = this.holes.length;
      this.holes = this.holes.filter((h) => now - h.t < D.regrow && now >= h.t - 60);
      if (this.holes.length !== n || this.holes.some((h) => D.regrow - (now - h.t) < D.fade)) this.draw();
    }
    for (const w of this.worms.values()) {
      const at = w.item.place, view = this.life.view(w.item);
      if (w.at !== at) { w.at = at; w.grass = this.onGrass(w.item); w.t = 0; if (w.down) { w.down = 0; view?.view.play('Wriggle'); } }
      if (at.at !== 'pocket' && view && (at.at === 'hand' || this.camera.position.distanceToSquared(view.model.position) < 200)) { const p = at.at === 'hand' ? this.camera.position : view.model.position; view.view.tick(dt); view.view.lamp?.(this.lamp(p.x, p.y, p.z)); }
      if (!w.grass) continue;
      if (w.down) { if ((w.down += dt) > D.burrow) this.life.items.remove(w.item); continue; }
      if (w.claimed > this.clock) continue;
      if ((w.t += dt) > w.stay) { w.down = 1e-3; view?.view.play('Burrow'); }
    }
  }
}
