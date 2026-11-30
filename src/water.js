import * as THREE from 'three';
import { sfx } from './audio.js';
import { showerStream, showerSprayMaterial } from './shower-stream.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { TAP_LEVER as P, SHOWER_SPRAY as S, FINISH } from './config.js';

// Running water: every tap and shower outlet (world.taps, from interior.js) can be turned on
// with E. A tap pours a thin stream into its basin, a shower sprays separate nozzle jets onto the floor,
// with a splash ring and a positional hiss until it is turned off.

function streakTexture() {
  const c = document.createElement('canvas');
  c.width = 64; c.height = 256;
  const g = c.getContext('2d');
  g.fillStyle = 'rgba(255,255,255,0.35)';
  g.fillRect(0, 0, 64, 256);
  for (let i = 0; i < 40; i++) {
    g.fillStyle = `rgba(255,255,255,${0.4 + Math.random() * 0.6})`;
    g.fillRect(Math.random() * 64, Math.random() * 256, 1 + Math.random() * 2, 20 + Math.random() * 60);
  }
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return t;
}

const tex = streakTexture();
const waterMat = new THREE.MeshStandardMaterial({
  color: 0xd6ecf7, map: tex, transparent: true, opacity: 0.7, roughness: 0.05, depthWrite: false, side: THREE.DoubleSide,
});
const splashMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.45, depthWrite: false });
const sprayMat = showerSprayMaterial();

// One merged movable mesh per basin mixer; kept outside the static interior batch.
function leverMesh(spec) {
  const J = P.joint, parts = [new THREE.CylinderGeometry(J.radius, J.radius, J.length, J.segments).rotateZ(Math.PI / 2)];
  if (spec.style === 'side') {
    const S = P.side;
    parts.push(
      new THREE.SphereGeometry(J.radius, J.segments, 8).scale(0.3, 1, 1).translate(-J.length / 2, 0, 0),
      new THREE.CylinderGeometry(0.007, 0.008, 0.014, 16).rotateX(Math.PI / 2).translate(0, 0, 0.007),
      new THREE.CylinderGeometry(0.0032, 0.0040, S.length - 0.014, 16).rotateX(Math.PI / 2).translate(0, 0, (S.length - 0.014) / 2 + 0.012),
      new THREE.SphereGeometry(0.0045, 16, 12).translate(0, 0, S.length)
    );
  } else {
    const S = P.top;
    parts.push(
      new THREE.CylinderGeometry(0.0165, 0.0175, S.height + 0.003, J.segments).translate(0, (S.height + 0.003) / 2, 0),
      new THREE.CylinderGeometry(0.015, 0.0165, 0.002, J.segments).translate(0, S.height + 0.0035, 0),
      new THREE.CylinderGeometry(0.0055, 0.0065, 0.016, 16).rotateX(Math.PI / 2).translate(0, S.height, 0.01),
      new THREE.BoxGeometry(S.width, 0.004, S.length - 0.016).translate(0, S.height, (S.length + 0.016) / 2),
      new THREE.CylinderGeometry(0.002, 0.002, S.length - 0.016, 12).rotateX(Math.PI / 2).translate(-S.width / 2, S.height, (S.length + 0.016) / 2),
      new THREE.CylinderGeometry(0.002, 0.002, S.length - 0.016, 12).rotateX(Math.PI / 2).translate(S.width / 2, S.height, (S.length + 0.016) / 2),
      new THREE.CylinderGeometry(0.002, 0.002, S.width, 12).rotateZ(Math.PI / 2).translate(0, S.height, S.length)
    );
  }
  const geometries = parts.map(g => g.index ? g.toNonIndexed() : g), geometry = mergeGeometries(geometries);
  for (const g of new Set([...parts, ...geometries])) g.dispose();
  const mesh = new THREE.Mesh(geometry, spec.material); mesh.castShadow = mesh.receiveShadow = true;
  return mesh;
}

export function tapLeverFrame(spec) {
  const frame = new THREE.Group();
  frame.position.fromArray(spec.pos);
  frame.rotation.y = Math.atan2(spec.dir[0], spec.dir[1]);
  frame.add(leverMesh(spec));
  return frame;
}

export function tapLeverRotation(t) {
  const eased = t * t * (3 - 2 * t);
  return -THREE.MathUtils.degToRad(P.angle) * eased;
}

export const TAP_WATER_MOTION = { streamScroll: -2.2, splashAmplitude: 0.15, splashRadiansPerSecond: 23 };

function waterLength(spec) {
  return Math.max(0.05, spec.pos[1] - spec.basin);
}

export function tapBasinStream(spec) {
  const len = waterLength(spec), radius = Math.max(spec.r, 0.009);
  const geo = new THREE.CylinderGeometry(radius, radius * 0.75, len, 10, 1, true);
  const down = new THREE.Vector3(0, -1, 0), dir = new THREE.Vector3(...spec.dir).normalize();
  const q = new THREE.Quaternion().setFromUnitVectors(down, dir);
  geo.translate(0, -len / 2, 0).applyQuaternion(q);
  return new THREE.Mesh(geo, waterMat);
}

export function tapSplashRing(spec) {
  const splash = new THREE.Mesh(new THREE.RingGeometry(0.01, spec.shower ? 0.2 : 0.03, 24).rotateX(-Math.PI / 2), splashMat);
  const len = waterLength(spec), [dx, dy, dz] = spec.dir;
  const k = len / Math.max(0.2, -dy);
  const tileHeight = spec.shower ? FINISH.floorTileTop : 0;
  splash.position.set(dx * k, -len + tileHeight + 0.003, dz * k);
  return splash;
}

export class Tap {
  constructor(spec) {
    Object.assign(this, { name: spec.name, kind: 'tap', isOpen: false, spec });
    this.object = new THREE.Group();
    this.object.position.fromArray(spec.pos);
    this.stream = spec.shower ? showerStream(spec, sprayMat) : tapBasinStream(spec);
    this.stream.renderOrder = 2;
    this.splash = tapSplashRing(spec);
    this.stream.visible = this.splash.visible = false;
    this.object.add(this.stream, this.splash);
    // Basin controls live at the lever; shower thermostats keep their existing targets.
    const pick = new THREE.Mesh(new THREE.SphereGeometry(spec.lever ? P.pickRadius : spec.shower ? 0.12 : 0.07, 12, 8), new THREE.MeshBasicMaterial());
    pick.visible = false;
    if (spec.lever) {
      const L = spec.lever, length = P[L.style].length;
      this.leverFrame = tapLeverFrame(L);
      this.leverFrame.userData.moving = true;
      this.leverFrame.position.sub(this.object.position);
      this.lever = this.leverFrame.children[0];
      this.lever.userData.door = this;
      this.object.add(this.leverFrame);
      pick.position.set(0,P.pickRadius*.25,length*.5);
      pick.scale.y=P.pickHeight;
      this.leverFrame.add(pick);
      this.outlineRoot=this.lever;this.outlineOwner=this;
      this.leverProgress=0;
    } else {
      const [px,py,pz]=spec.pick??spec.pos;
      const [x, y, z] = spec.pos;
      pick.position.set(px-x,py-y+(spec.pick?0:0.05),pz-z);
      this.object.add(pick);
    }
    pick.userData.door=this;
    this.pickable=pick;
    this.t = 0;
    this.sound = null;
    this.flowOpen=false;
  }

  /** Is (x, feetY, z) standing in this shower's spray? */
  hits(x, y, z) {
    if (!this.isOpen || !this.spec.shower || Math.abs(y - this.spec.basin) > 0.5) return false;
    const p = this.splash.getWorldPosition(this.splash.position.clone());
    return Math.hypot(x - p.x, z - p.z) < 0.4;
  }

  get verb() { return this.isOpen ? 'stänga av' : 'sätta på'; }

  toggle() {
    this.isOpen = !this.isOpen;
    this.syncFlow();
  }

  syncFlow() {
    this.stream.visible = this.splash.visible = this.isOpen;
    if(this.flowOpen===this.isOpen)return;
    this.flowOpen=this.isOpen;
    const [x, y, z] = this.spec.pos;
    if (this.isOpen) this.sound = sfx.water({ x, y: this.spec.basin + 0.2, z }, this.spec.shower);
    else { this.sound?.stop(); this.sound = null; }
  }

  update(dt) {
    this.syncFlow();
    if(this.lever) {
      const target=this.isOpen?1:0, delta=Math.max(0,dt)/P.seconds;
      this.leverProgress+=THREE.MathUtils.clamp(target-this.leverProgress,-delta,delta);
      this.lever.rotation.x = tapLeverRotation(this.leverProgress);
    }
    if (!this.isOpen) return;
    this.t += dt;
    const { splashAmplitude, splashRadiansPerSecond } = TAP_WATER_MOTION;
    const s = 1 + splashAmplitude * Math.sin(this.t * splashRadiansPerSecond);
    this.splash.scale.set(s, 1, s);
  }
}

/** Scroll the shared water texture (call once per frame). */
export function animateWater(dt) {
  tex.offset.y += dt * TAP_WATER_MOTION.streamScroll;
  sprayMat.map.offset.y -= dt * S.speed;
}
