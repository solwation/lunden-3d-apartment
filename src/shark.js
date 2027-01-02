import { creature } from './bestiarymetadata.js';
import * as THREE from 'three';
import { SHARK as S } from './config.js';
import { Holdable, heldItem, setHeld } from './holdable.js';
import { forgetBicycleHand } from './keep.js';
import { sharkAt } from './sharkswim.js';
import { riverProject, riverPoint } from './riverfishswim.js';
import { sfx } from './audio.js';
import { carcassGeometry, finGeometry, sharkBone, sharkSkin, shapeGeometry, skeletonGeometry } from './sharkfigure.js';

// #1769: the rare shark in Höje å. Where and when come from src/sharkswim.js (pure, the same for everybody); the catch record from the room
// (src/riverfishsync.js, cloudflare/riverfish.js). This file draws:
// - the fin in the river while the window is open and nobody has caught it: a grey dorsal fin cutting the surface, a dark shape under it,
//   a V of wake behind it and rings it leaves (deterministic: one per SHARK.ring.every s at the shark's place then);
// - the caught shark on the bank where it was landed: the whole body (minus the fin) for SHARK.body s, then its skeleton for SHARK.bones s;
// - SharkFin, the fin you get in the hand (a Holdable with no home, like a caught fish; Fishing keeps it in keep.js's `fishing` part).
// Cost: nothing at the start (every mesh is built the first time it is needed and hidden beyond SHARK.drawDist m). Near the river during
// the window: five submitted passes (fin, shadow, two transparent wake passes, rings); near the carcass: one (body 9,140 triangles, or the skeleton 4,564). The models are Realism Foundry 3D's (#3557, src/sharkfigure.js). No texture, no
// light, no shadow casting in the river.

const NONE = { name: '', kind: 'none', pickable: new THREE.Object3D(), blocked: true };
const V = new THREE.Vector3();

/** The fin you get in the hand (#1769): a Holdable with no home (taken, put down anywhere; taking something else lays it at your feet). */
export class SharkFin extends Holdable {
  /** host: the Fishing (dropSpot); at: where it starts. */
  constructor(scene, camera, host, at) {
    const mesh = new THREE.Mesh(finGeometry(S.fin, true), sharkSkin());
    mesh.castShadow = true; mesh.userData.noDetail = true;
    const model = new THREE.Group(); model.add(mesh);
    const sphere = new THREE.Sphere(), hit = new THREE.Vector3();
    mesh.raycast = function (rc, out) { sphere.set(this.localToWorld(V.set(0, S.fin * 0.4, 0)), S.fin * 0.55); if (rc.ray.intersectSphere(sphere, hit)) out.push({ distance: rc.ray.origin.distanceTo(hit), point: hit.clone(), object: this }); };
    super(scene, camera, { name: 'hajfenan', verb: 'ta', backName: '', backVerb: 'lägga ned', model,
      home: { pos: at.clone(), rot: new THREE.Euler(0, 0, Math.PI / 2) },
      heldPose: { pos: new THREE.Vector3(0.16, -0.42, -0.72), rot: new THREE.Euler(0.1, Math.PI / 2 - 0.15, 0) }, // (its profile towards the eye)
      pick: { pos: at.clone(), size: [0.01, 0.01, 0.01] }, cooldown: 0.3 });
    Object.assign(this, { host, isSharkFin: true, outdoorPlace: true, mesh });
  }
  get target() { return this.broken || this.held ? NONE : this.takeTarget; }
  putBack() { if (!this.held) return; this.placeAt(this.host.dropSpot(0.5), Math.random() * 6.28); }
  onTake() { sfx.splash?.(this.where()); }
  remove() {
    if (this.held) { this.held = false; if (heldItem() === this) setHeld(null); }
    forgetBicycleHand(this);
    this.broken = true; this.placed = false; this.model.removeFromParent(); this.model.visible = false;
  }
}

const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), P = new THREE.Vector3(), SC = new THREE.Vector3(), UP = new THREE.Vector3(0, 1, 0), TINT = new THREE.Color();

export class Shark {
  /** scene, camera; sync: the RiverFishSync (clock, seed, the catch record). */
  constructor({ scene, camera, sync }) { Object.assign(this, { scene, camera, sync, built: false, o: {}, ro: {}, finShown: false, shownPhase: null, hunter: null }); }
  build() {
    if (this.built) return;
    this.built = true;
    const add = (m, name) => { m.name = name; m.visible = false; m.raycast = () => {}; m.userData.noDetail = true; m.castShadow = m.receiveShadow = false; this.scene.add(m); return m; };
    this.fin = add(new THREE.Mesh(finGeometry(S.fin * 1.15), sharkSkin()), 'shark-fin');
    this.shadow = add(new THREE.Mesh(shapeGeometry(), new THREE.MeshBasicMaterial({ color: 0x141c20, transparent: true, opacity: 0.55 })), 'shark-shadow');
    this.shadow.scale.y = S.shadowFlat;
    this.shadow.renderOrder = 2;
    { // the wake: a V of two additive wedges from the fin backwards, bright at the fin and fading out
      const { len, width } = S.wake, p = [0, 0, 0.1, width / 2, 0, -len, width / 2 - 0.55, 0, -len, 0, 0, 0.1, -width / 2 + 0.55, 0, -len, -width / 2, 0, -len];
      const c = [0.32, 0.32, 0.32, 0, 0, 0, 0, 0, 0, 0.32, 0.32, 0.32, 0, 0, 0, 0, 0, 0];
      const g = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(p, 3)).setAttribute('color', new THREE.Float32BufferAttribute(c, 3));
      this.wake = add(new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide })), 'shark-wake');
      this.wake.renderOrder = 3;
    }
    const ringGeo = new THREE.RingGeometry(0.9, 1, 28, 1).rotateX(-Math.PI / 2); ringGeo.deleteAttribute('uv');
    this.rings = add(new THREE.InstancedMesh(ringGeo, new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }), 3), 'shark-rings');
    this.rings.setColorAt(0, TINT.setScalar(1)); this.rings.frustumCulled = false; this.rings.renderOrder = 3;
    // the caught shark lying on its side (the body), and its skeleton
    this.body = add(new THREE.Mesh(carcassGeometry(), sharkSkin()), 'shark-body');
    this.bones = add(new THREE.Mesh(skeletonGeometry(), sharkBone()), 'shark-bones');
  }
  /** The shark as a bite candidate (Fishing.appetite) when it swims within `r` m of (x, z): [{ shark, id: -1, species: 'haj', x, y, z }]. */
  near(x, z, r) {
    const w = this.sync.sharkWindow();
    if (!w) return [];
    const o = sharkAt(w, this.sync.t, {}, this.sync.seed);
    return o.show > 0.5 && Math.hypot(o.x - x, o.z - z) <= r ? [{ shark: true, id: -1, born: 0, species: 'haj', x: o.x, y: o.y, z: o.z, rise: 1 }] : [];
  }
  /** The fin, shadow and wake at `o` ({ x, y, z, yaw, speed, show }) at fish time `t`. */
  place(o, t) {
    const sway = 0.06 * Math.sin(t * 1.3);
    this.fin.position.set(o.x, o.y - S.fin * 1.15 * (1 - o.show) - 0.04, o.z); this.fin.rotation.set(0, o.yaw + sway, 0.04 * Math.sin(t * 0.9));
    this.shadow.position.set(o.x - Math.sin(o.yaw) * S.len * 0.2, o.y + 0.012, o.z - Math.cos(o.yaw) * S.len * 0.2); this.shadow.rotation.set(0, o.yaw, 0);
    this.wake.position.set(o.x, o.y + 0.02, o.z); this.wake.rotation.set(0, o.yaw, 0); this.wake.scale.set(1, 1, 0.4 + Math.min(1, o.speed / 0.5));
  }
  /** Per frame (RiverFish.update). hidden: underground. */
  update(dt, hidden = false, daylight = 1) {
    const cam = this.camera.position, t = this.sync.t, seed = this.sync.seed, w = hidden ? null : this.sync.sharkWindow();
    let fin = false;
    if (w) {
      const o = sharkAt(w, t, this.o, seed);
      if (o.show > 0 && Math.hypot(o.x - cam.x, o.z - cam.z) < S.drawDist) {
        this.build(); fin = true;
        this.place(o, t);
        const glow = 0.3 * (0.25 + 0.75 * Math.max(0, Math.min(1, daylight)));
        let n = 0;
        for (let j = 0; j < 3; j++) {
          const at = (Math.floor(t / S.ring.every) - j) * S.ring.every, age = t - at;
          if (at < w.start || age >= S.ring.life) continue;
          const ro = sharkAt(w, at, this.ro, seed), u = age / S.ring.life, rad = S.ring.r[0] + (S.ring.r[1] - S.ring.r[0]) * Math.sqrt(u);
          P.set(ro.x, ro.y + 0.02, ro.z); SC.set(rad, 1, rad); Q.identity();
          this.rings.setMatrixAt(n, M.compose(P, Q, SC)); this.rings.setColorAt(n, TINT.setScalar(glow * (1 - u) * (1 - u))); n++;
        }
        this.rings.count = n; this.rings.instanceMatrix.needsUpdate = true; this.rings.instanceColor.needsUpdate = true;
        this.fin.visible = this.shadow.visible = this.wake.visible = true; this.rings.visible = n > 0;
      }
    }
    const h = hidden || fin ? null : this.hunter; // #1947: the shark after a swimmer (src/sharkhunt.js) borrows the same fin, shadow and wake
    if (h && h.show > 0 && Math.hypot(h.x - cam.x, h.z - cam.z) < S.drawDist) {
      this.build(); fin = true; this.place(h, t);
      this.fin.visible = this.shadow.visible = this.wake.visible = true; this.rings.visible = false;
    }
    if (!fin && this.finShown) this.fin.visible = this.shadow.visible = this.wake.visible = this.rings.visible = false;
    this.finShown = fin;
    // the caught shark on the bank
    const rec = this.sync.shark, phase = hidden || !rec ? null : this.sync.sharkPhase();
    const show = phase && Math.hypot(rec.p[0] - cam.x, rec.p[2] - cam.z) < S.drawDist ? phase : null;
    if (show) {
      this.build();
      if (show === 'body') {
        this.body.position.set(rec.p[0], rec.p[1], rec.p[2]);
        if (this.turnedFor !== rec) { // the grey back (-x of the shark) away from the river, towards whoever walks up from land: turned end for end when it faces the water
          const q = riverProject(rec.p[0], rec.p[2]), c = riverPoint(q.s), away = q.d >= 0 ? 1 : -1;
          this.body.rotation.y = rec.r + ((Math.cos(rec.r) * c.nx - Math.sin(rec.r) * c.nz) * away > 0 ? Math.PI : 0); this.turnedFor = rec;
        }
      }
      else { this.bones.position.set(rec.p[0], rec.p[1], rec.p[2]); this.bones.rotation.y = rec.r; }
    }
    if (this.built) { this.body.visible = show === 'body'; this.bones.visible = show === 'bones'; }
    this.shownPhase = show;
  }
  state() {
    const w = this.sync.sharkWindow(), o = w ? sharkAt(w, this.sync.t, {}, this.sync.seed) : null;
    return { window: w, at: o && { x: o.x, y: o.y, z: o.z, show: o.show }, finShown: this.finShown, record: this.sync.shark, phase: this.sync.sharkPhase(), shown: this.shownPhase, pending: this.sync.sharkPending, test: this.sync.sharkTestOn,
      tris: this.built ? Object.fromEntries(['fin', 'body', 'bones'].map((k) => [k, (this[k].geometry.index ?? this[k].geometry.attributes.position).count / 3])) : null };
  }
}

creature({id:'fish:shark',no:57,modelVersion:3,name:'Haj',family:'fish',level:4,model:{kind:'shark'},info:{size:'Ovanligt stor åbesökare',weight:'Mäts när den fångas',where:'Höje å',when:'Sällsynt besök',likes:'Att visa ryggfenan'},facts:['En särskilt sällsynt varelse i spelets å.','Fena och fångad kropp är samma varelse, inte egna arter.']});
