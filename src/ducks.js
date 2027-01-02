import { discoverCreature } from './bestiaryevents.js';
import { creature } from './bestiarymetadata.js';
import { DuckKiss } from './duckkiss.js';
import { Hearts } from './pingping.js';
import * as THREE from 'three';
import { DuckFlock, DUCKS, heldBread, bagWithBread, feedBread } from './duckbrain.js';
import { duckHabitat } from './duckhabitat.js';
import { duckSteps } from './foundry-duck.js';
import { DuckFigure } from './duckfigure.js';
import { DUCK_MODEL } from './config.js';
import { lowMemory } from './lowmemory.js';
import { heldItem } from './holdable.js';
import { sfx } from './audio.js';
import { DuckActivity, wakeVertices, wakeVertexCount, DUCK_MOTION } from './duckmotion.js';
import { waterYAt } from './riverbridge.js';
import { duckNight, duckLureNear, DUCK_LIFE } from './ducklife.js';

export class Ducks {
  constructor({ scene, camera, life, ground, say, hour = () => 12 }) {
    Object.assign(this, { camera, life, ground, say, hour, quackCooldown: 0, quacks: 0, feeds: 0 });
    this.habitat = duckHabitat(ground);
    this.flock = new DuckFlock(this.habitat);
    this.kiss = new DuckKiss({
      config: DUCKS.kiss,
      bill: DUCK_MODEL.bill,
      habitat: this.habitat,
      seen: b => this.kissVisible(b),
      burst: p => {
        this.kissHearts ??= new Hearts(scene, DUCKS.kiss.hearts, DUCKS.kiss.heartScale);
        this.kissHearts.burst({ ...p.point, y: p.point.y + DUCKS.kiss.heartLift });
      }
    });
    this.animals = this.flock.brains.map(brain => {
      const mesh = new THREE.Group(); // the model joins it when somebody comes near (build)
      mesh.name = brain.female ? 'river-duck-female' : 'river-duck-male';
      scene.add(mesh);
      const pick = new THREE.Mesh(new THREE.BoxGeometry(...DUCKS.pick.size), new THREE.MeshBasicMaterial());
      pick.visible = false;
      scene.add(pick);
      const target = { kind: 'duck', name: 'ankan med bröd', verb: 'mata', pickable: pick, toggle: () => this.feed(brain) };
      Object.defineProperties(target, {
        blocked: { get: () => !(heldBread(life, heldItem()) ?? bagWithBread(life, heldItem())) || brain.cooldown > 0 },
        blockedText: { get: () => brain.cooldown > 0 ? 'Ankan tuggar' : [heldItem()?.item, ...(life.carried?.('breadBag') ?? [])].some(it => it?.type === 'breadBag' && it.amount < 1) ? 'Brödpåsen är tom' : 'Ta med brödpåsen eller håll en brödskiva utan pålägg' }
      });
      pick.userData.door = target;
      // Own seeded behaviour stream, separate from the brain's random sequence (goals/quacks stay identical).
      return { brain, mesh, pick, target, activity: new DuckActivity(brain.seed * 31 + brain.id + 2126), figure: new DuckFigure(brain.seed), duck: null };
    });

    this.wake = this.buildWake(scene);
    this.update(0, false);
  }

  /** Make the next bird's model, DUCK_MODEL.buildMs of each frame. The two of a kind share shape and plumage. */
  build() {
    const a = this.animals.find(a => !a.duck);
    if (!a) return;
    this.buildEnd = performance.now() + DUCK_MODEL.buildMs;
    this.making ??= duckSteps({ bird: a.brain.female ? 'hen' : 'drake', size: DUCK_MODEL.size, detail: lowMemory ? 'light' : 'full' }, () => performance.now() > this.buildEnd);
    const { done, value } = this.making.next();
    if (!done) return;
    this.making = null;
    a.duck = value;
    value.root.traverse(o => { o.castShadow = false; });
    a.mesh.add(value.root);
    this.onBuilt?.(value.root);
  }

  /** One shared transparent ribbon batch for all V wakes; hidden (no draw) whenever no bird leaves a wake. */
  buildWake(scene) {
    const n = wakeVertexCount(), arm = DUCK_MOTION.wake.segments, count = this.animals.length;
    const pos = new Float32Array(n * count * 3), col = new Float32Array(n * count * 4), index = [];
    for (let d = 0; d < count; d++) for (let side = 0; side < 2; side++) for (let i = 0; i < arm; i++) {
      const v = d * n + side * (arm + 1) * 2 + i * 2;
      index.push(v, v + 2, v + 1, v + 1, v + 2, v + 3);
    }
    const g = new THREE.BufferGeometry(), c = new THREE.Color(DUCK_MOTION.wake.color);
    for (let i = 0; i < n * count; i++) col.set([c.r, c.g, c.b, 0], i * 4);
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('color', new THREE.BufferAttribute(col, 4).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(n * count * 3).map((_, i) => i % 3 === 1 ? 1 : 0), 3));
    g.setIndex(index);
    const mesh = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ vertexColors: true, transparent: true, depthWrite: false, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 }));
    Object.assign(mesh, { name: 'river-duck-wake', frustumCulled: false, visible: false, renderOrder: 1 });
    scene.add(mesh);
    return { mesh, alpha: new Float32Array(n), n };
  }

  updateWake(dt, hidden) {
    const W = this.wake, g = W.mesh.geometry, pos = g.attributes.position.array, col = g.attributes.color.array, M = DUCK_MOTION.wake;
    let any = false;
    this.animals.forEach((a, d) => {
      const s = !hidden && a.mesh.visible ? a.activity.wake : 0;
      if (s <= 0) { if (a.wakeShown) { for (let i = 0; i < W.n; i++) col[(d * W.n + i) * 4 + 3] = 0; a.wakeShown = false; } return; }
      const b = a.brain, mask = a.wakeMask ??= new Uint8Array(W.n / 2);
      // Bank test (drawn ground above the water hides that part of an arm), refreshed a few times a second per bird.
      const fresh = (a.wakeAge = (a.wakeAge ?? 0) - dt) <= 0 || !a.wakeShown;
      if (fresh) { a.wakeAge = M.maskEvery; a.wakeLevel = waterYAt(b.x, b.z); }
      let k = 0;
      const water = fresh ? (x, z) => (mask[k++] = this.ground(x, z) < a.wakeLevel - M.lift) : () => mask[k++] === 1;
      wakeVertices(b, s, a.wakeLevel + M.lift, water, pos.subarray(d * W.n * 3, (d + 1) * W.n * 3), W.alpha);
      for (let i = 0; i < W.n; i++) col[(d * W.n + i) * 4 + 3] = W.alpha[i];
      a.wakeShown = any = true;
    });
    if (any || W.mesh.visible) { g.attributes.position.needsUpdate = g.attributes.color.needsUpdate = true; }
    W.mesh.visible = any;
  }

  kissVisible(b) {
    const p = this.camera.position;
    if (Math.hypot(p.x - b.x, p.y - b.y, p.z - b.z) > Math.min(DUCKS.near, DUCKS.kiss.near)) return false;
    this.camera.updateMatrixWorld();
    const v = (this.kissV ??= new THREE.Vector3()).set(b.x, b.y + this.kiss.bill.y, b.z).project(this.camera);
    return Math.abs(v.x) < 1 && Math.abs(v.y) < 1 && v.z > -1 && v.z < 1;
  }

  targets() {
    return this.animals.filter(a => a.mesh.visible).map(a => a.pick);
  }

  feed(brain) {
    if (brain.cooldown > 0 || Math.hypot(this.camera.position.x - brain.x, this.camera.position.z - brain.z) > DUCKS.feedReach || Math.abs(this.camera.position.y - brain.y) > DUCKS.maxFeedHeight || !feedBread(this.life, heldItem())) return false;
    this.kiss.interrupt(brain);
    brain.feed();
    this.feeds++;
    discoverCreature(`duck:${brain.female ? 'female' : 'male'}`, 'feed');
    this.onFeed?.();
    this.say('Ankan åt en bit bröd');
    this.quack(brain);
    return true;
  }

  quack(b) {
    if (this.quackCooldown > 0) return;
    this.quackCooldown = DUCKS.quackCooldown;
    this.quacks++;
    sfx.quack({ x: b.x, y: b.y + .5, z: b.z }, b.female);
  }

  update(dt, hidden) {
    this.quackCooldown = Math.max(0, this.quackCooldown - dt);
    // Bread in sight draws them: a slice or the bag in the hand, not a bag in the inventory (#3575).
    const held = heldItem(), bag = held?.item?.type === 'breadBag' ? bagWithBread(this.life, held) : null;
    const bread = heldBread(this.life, held) ?? (bag && bag === held.item ? bag : null), p = this.camera.position;
    const food = bread ? { x: p.x, z: p.z, y: p.y } : null;
    // #2126: a player rushing at a duck (not offering bread) startles it into a short take-off.
    const last = this.lastPlayer ??= p.clone(), vx = dt > 0 ? (p.x - last.x) / dt : 0, vz = dt > 0 ? (p.z - last.z) / dt : 0, T = DUCK_MOTION.takeoff;
    last.copy(p);
    if (!hidden) for (const a of this.animals) {
      const b = a.brain, dx = b.x - p.x, dz = b.z - p.z, d = Math.hypot(dx, dz);
      const toward = (vx * dx + vz * dz) / (d || 1), disturbed = !food && d < T.disturb && toward < T.maxSpeed && Math.abs(p.y - b.y) < DUCKS.maxFeedHeight && toward > T.disturbSpeed;
      b.restAlert=Math.max(0,(b.restAlert??0)-dt); if(disturbed)b.restAlert=DUCK_LIFE.alert;
      if(disturbed||duckLureNear(b,food,this.habitat)){b.roosting=false;b.sleeping=false;}
      const wasAir=a.activity.airborne;
      a.activity.update(dt, b, { disturbed, asleep: d >= DUCKS.near });
      if(wasAir!==a.activity.airborne && d<DUCKS.near) sfx.duckWings({x:b.x,y:b.y+.3,z:b.z},b.swimming);
      if(a.activity.airborne)b.restAlert=DUCK_LIFE.alert;
    }
    this.kiss.update(dt, this.flock, food, hidden);
    if (!hidden) {
      for (const b of this.flock.update(dt, food, b => !this.kiss.owns(b) && Math.hypot(p.x - b.x, p.z - b.z) < DUCKS.near, duckNight(this.hour()))) {
        this.quack(b);
      }
    }
    if (this.kissHearts) {
      if (hidden || !this.kiss.pair) this.kissHearts.points.visible = false;
      else this.kissHearts.update(dt);
    }
    let near = false;
    for (const a of this.animals) {
      const b = a.brain, d = Math.hypot(p.x - b.x, p.z - b.z);
      a.mesh.visible = !hidden && d < DUCKS.draw;
      if (d < DUCKS.draw + DUCK_MODEL.ahead) near = true;
      const pose = a.figure.update(dt, b, a.activity);
      a.mesh.position.set(b.x, b.y + a.figure.lift, b.z);
      a.mesh.rotation.y = b.yaw;
      if (a.duck && a.mesh.visible) a.duck.setPose(pose);
      a.pick.position.set(b.x, b.y + DUCKS.pick.height, b.z);
      a.pick.rotation.y = b.yaw;
      a.mesh.updateMatrixWorld();
      a.pick.updateMatrixWorld();
    }
    if (near && !hidden) this.build();
    this.updateWake(dt, hidden);
  }
}

for (const [female, no] of [[false, 48], [true, 49]]) {
  creature({
    id: `duck:${female ? 'female' : 'male'}`,
    no,
    name: female ? 'Gräsand · hona' : 'Gräsand · hane',
    family: 'ducks',
    modelVersion: 3,
    variant: female ? 'Brunspräcklig dräkt' : 'Grönt huvud',
    model: { kind: 'duck', female },
    info: {
      size: 'Cirka 50–65 cm (uppskattning)',
      weight: '0,7–1,5 kg (uppskattning)',
      where: 'Stränder och vatten i Höje å',
      when: 'Dag och kväll',
      likes: 'Lugnt vatten och sällskap'
    },
    facts: [
      'Honans bruna dräkt ger kamouflage.',
      'Paret håller ofta ihop med honan framför.'
    ]
  });
}
