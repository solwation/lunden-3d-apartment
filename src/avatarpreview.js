import * as THREE from 'three';
import { Avatar } from './avatar.js';
import { wornLook } from './avataroutwear.js'; // #2147
import { AVATAR_EDITOR, WARM } from './config.js';

/** On-demand mirror preview of the same model, shaders and proportions as the game.
 * Its private, capped drawing buffer is copied into a 2D canvas; no animation loop or world renderer state. */
export class AvatarPreview {
  constructor(canvas) {
    this.canvas = canvas;
    this.size = [220, 310];
    this.renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(1.5, globalThis.devicePixelRatio || 1));
    this.renderer.setSize(220, 310);
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x263747);
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x8a7f72, 1.6));
    const sun = new THREE.DirectionalLight(0xfff2e0, 2.2);
    sun.position.set(2, 4, 3);
    this.scene.add(sun);
    this.camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01, 20);
  }

  /** The mirror editor (#3424): the picture fills `width` × `height` CSS px. The figure is only rebuilt for a new look; turning and
   * moving between views redraw the same one. Everybody else uses `draw`. */
  resize(width, height) {
    const E = AVATAR_EDITOR, w = Math.max(1, Math.round(width)), h = Math.max(1, Math.round(height));
    if (this.size[0] === w && this.size[1] === h) return;
    this.size = [w, h];
    this.renderer.setPixelRatio(Math.min(E.maxRatio, globalThis.devicePixelRatio || 1, Math.sqrt(E.maxPixels / (w * h))));
    this.renderer.setSize(w, h);
    if (this.avatar && this.view) { this.at = null; this.frame(); }
  }

  show(look, { view = 'body', yaw = 0, glide = true } = {}) {
    const key = JSON.stringify(look);
    if (key !== this.lookKey) {
      this.lookKey = key;
      this.avatar?.object.removeFromParent();
      this.avatar?.dispose();
      const avatar = this.avatar = new Avatar(wornLook(look, true), undefined, { closeUp: true });
      avatar.update(0, {});
      this.scene.add(avatar.object);
      avatar.object.updateMatrixWorld(true);
      const q = new THREE.Quaternion(), level = avatar.object.getWorldQuaternion(new THREE.Quaternion());
      for (const foot of [avatar.bones.footL, avatar.bones.footR]) foot?.quaternion.copy(foot.parent.getWorldQuaternion(q).invert().multiply(level)); // the game's floor levels the soles; there is none here
      avatar.portraitReady = () => { if (this.avatar === avatar) this.paint(); };
    }
    this.avatar.object.rotation.y = yaw;
    if (view !== this.view) { this.view = view; this.from = this.at; this.since = performance.now(); this.glide = glide && this.at ? AVATAR_EDITOR.glide : 0; }
    this.frame();
  }

  /** Where the camera is now, between the last view and this one. */
  frame() {
    cancelAnimationFrame(this.gliding);
    const { avatar } = this, V = AVATAR_EDITOR.views[this.view], [w, h] = this.size, goal = new THREE.Vector4(0, V.y ?? 0, 0, Math.max(V.h, V.w * h / w));
    avatar.object.updateMatrixWorld(true);
    if (V.bone) {
      const p = avatar.bones[V.bone].getWorldPosition(new THREE.Vector3()), k = avatar.bones[V.bone].getWorldScale(new THREE.Vector3()).y; // a child's head is larger for its body
      goal.set(p.x, p.y + V.up * k, 0, goal.w * k);
    }
    const t = this.glide ? Math.min(1, (performance.now() - this.since) / this.glide) : 1;
    this.at = t < 1 && this.from ? this.from.clone().lerp(goal, t * t * (3 - 2 * t)) : goal;
    const { x, y, w: high } = this.at, wide = high * w / h;
    Object.assign(this.camera, { left: -wide / 2, right: wide / 2, top: high / 2, bottom: -high / 2 });
    this.camera.position.set(x, y, 4);
    this.camera.lookAt(x, y, 0);
    this.camera.updateProjectionMatrix();
    this.paint();
    if (t < 1) this.gliding = requestAnimationFrame(() => { if (this.avatar) this.frame(); });
  }

  draw(look, { closeup = false, yaw = 0, grip = '', card = false } = {}) { // #2016: `grip` shows a hand shape (avatargrip.js) in the right hand
    this.avatar?.object.removeFromParent();
    this.avatar?.dispose();
    const avatar = this.avatar = new Avatar(wornLook(look, true), undefined, { closeUp: true }); // #2147: the preview wears the chosen outer layer
    avatar.object.rotation.y = yaw;
    avatar.update(0, {});
    if (grip) { avatar.setGrip('R', grip); avatar.updateGrip(10); }
    this.scene.add(avatar.object);
    avatar.object.updateMatrixWorld(true);
    const target = new THREE.Vector3(0, 1.05, 0);
    if (closeup) {
      avatar.bones.head.getWorldPosition(target);
      target.y += 0.1 * avatar.object.scale.y;
    }
    // Fixed full-body framing makes height changes visible. Head framing follows the actual skeleton.
    const height = closeup ? 0.68 : 2.35, width = height * 220 / 310;
    Object.assign(this.camera, { left: -width / 2, right: width / 2, top: height / 2, bottom: -height / 2 });
    this.camera.position.copy(target).add(new THREE.Vector3(0, 0, 4));
    this.camera.lookAt(target);
    this.camera.updateProjectionMatrix();
    if (card) return avatar.ensurePortrait().then(()=>{
      if (this.avatar !== avatar || avatar.headless()) return false;
      return this.paint().then(() => this.avatar === avatar);
    });
    avatar.portraitReady = () => { if (this.avatar === avatar) this.paint(); };
    this.paint();
  }

  /** Draw the figure once its head is on (#3478); until then the canvas keeps the previous one. */
  paint() { return this.painting = this.draws(); }

  async draws() {
    const { avatar } = this;
    if (avatar?.headless?.()) { avatar.ensurePortrait(); return; }
    avatar?.human?.sync(); // #3440: with the feet levelled above
    // #3595: a dozen programs of half a second each on Direct3D: hold the page for none of them
    const turn = this.turn = (this.turn ?? 0) + 1, made = [...this.renderer.compile(this.scene, this.camera)], until = performance.now() + WARM.heavy;
    const ready = () => made.every((m) => this.renderer.properties.get(m).currentProgram?.isReady() ?? true);
    while (!ready() && performance.now() < until) {
      await new Promise((go) => setTimeout(go, 20));
      if (this.avatar !== avatar || !avatar) return;
      if (this.turn !== turn) return this.painting; // (a later call draws what is there then)
    }
    this.renderer.render(this.scene, this.camera);
    const source = this.renderer.domElement;
    this.canvas.width = source.width;
    this.canvas.height = source.height;
    this.canvas.getContext('2d').drawImage(source, 0, 0);
  }

  dispose() {
    cancelAnimationFrame(this.gliding);
    this.avatar?.object.removeFromParent();
    this.avatar?.dispose();
    this.avatar = null;
    this.renderer.dispose();
    this.renderer.forceContextLoss();
  }
}
