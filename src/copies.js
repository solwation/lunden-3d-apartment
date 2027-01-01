// #3545: one more of a piece of furniture, built while the page runs. What a copy is, is in its id (piececopy.js); rearrange.js decides
// when one is made and where it stands. A copy works like the piece it was made from: it can be sat on, lit, opened, watered, moved
// and configured. What can be taken from a piece (the bottles in a rack, a plant on a chest) stays with
// the original, and a copied screen shows its own programme: the shared films and computers stay with the originals.
import * as THREE from 'three';
import { FURNITURE } from './config.js';
import { placePiece } from './furniture.js';
import { installShape } from './pieceshape.js';
import { installLoft } from './loftbed.js';
import { configForm } from './piececonfig.js';
import { addReflector, dropReflector } from './reflections.js';
import { mirrorTarget } from './customizer.js';
import { dropRug } from './rugs.js';
import { Thing } from './things.js';
import { PlantPiece } from './plantpieces.js';
import { within } from './furnituregroups.js';
import { copyable } from './piececopy.js';

/** The same meshes once more, sharing geometry and materials. What they do is not copied. */
function twin(o, level) {
  if (o.userData.made) return null; // a mirror's image: made anew below
  let c;
  if (o.isInstancedMesh) { c = new THREE.InstancedMesh(o.geometry, o.material, o.count); c.instanceMatrix.copy(o.instanceMatrix); if (o.instanceColor) c.instanceColor = o.instanceColor.clone(); }
  else if (o.isMesh) c = new THREE.Mesh(o.geometry, o.material);
  else if (o.isLineSegments) c = new THREE.LineSegments(o.geometry, o.material);
  else c = new THREE.Group();
  c.position.copy(o.position); c.quaternion.copy(o.quaternion); c.scale.copy(o.scale);
  Object.assign(c, { name: o.name, visible: o.visible, castShadow: o.castShadow, receiveShadow: o.receiveShadow, renderOrder: o.renderOrder });
  for (const [key, value] of Object.entries(o.userData)) if (value === null || typeof value !== 'object' && typeof value !== 'function') c.userData[key] = value;
  for (const child of o.children) {
    const made = twin(child, level);
    if (made) c.add(made); else { const { unit, ...opts } = child.userData.made; addReflector(c, child.geometry, { ...opts, level }); }
  }
  return c;
}

export class Copies {
  /** `a`: { scene, camera, world, life, lights, visitLights, sonos, nests, handWash, watering, bedCare, holdables, laptops(l), detail(), loftDetail }. */
  constructor(a) { Object.assign(this, a); }

  get furniture() { return this.world.furniture; }
  /** Where a copy of `source` at `pos` belongs: a lamp in the ceiling has its room, everything its floor. */
  roomAt(source, level, pos) { return source.pendant ? this.world.roomMaps[level]?.exact(pos[0], pos[2]) ?? null : undefined; }

  /** Build it on floor `level` where the original has its home (a ceiling lamp: at `pos`). Returns the piece, or null. */
  make(source, id, level, pos) {
    if (!copyable(source)) return null;
    const room = this.roomAt(source, level, pos);
    if (room === null) return null;
    const piece = source.pendant ? this.pendant(source, level, pos, room) : source.holdable ? this.plant(source, id)
      : source.part || source.item.type === 'mirror' ? this.picture(source, level) : this.build(source, id, level);
    if (!piece) return null;
    Object.assign(piece, { id, level, room, copyOf: source });
    piece.object.updateMatrixWorld(true);
    this.life.scene.updateMatrixWorld?.(true);
    return piece;
  }
  ready(object) { this.lights.wash?.patch(object); this.visitLights.wash?.patch(object); }

  /** A picture, a poster or a mirror. */
  picture(source, level) {
    const object = twin(source.object, level), { item, name } = source;
    this.furniture.object.attach(object);
    source.home.decompose(object.position, object.quaternion, object.scale);
    if (item.type === 'mirror' && source.object.userData.door?.kind === 'mirror') this.furniture.interactives.push(mirrorTarget(object, source.object.userData.door.name, level));
    return { item: { ...item, level }, object, picture: true, name };
  }

  plant(source, id) {
    return this.watering.copy(source, () => {
      const model = twin(source.object), h = source.holdable, hidden = h.pot && !model.children.some((c) => c.visible);
      if (hidden) for (const c of model.children) c.visible = true; // (a pot in its window is drawn with the others there)
      source.home.decompose(model.position, model.quaternion, model.scale);
      model.visible = true; this.scene.add(model); model.updateMatrixWorld(true);
      const thing = new Thing(this.scene, this.camera, { model, kind: 'plant', name: h.name, fullName: h.fullName, back: 'sin plats' });
      thing.heldPose = { pos: h.heldPose.pos.clone(), rot: h.heldPose.rot.clone() };
      model.userData.keepHidden = () => thing.broken;
      this.holdables.push(thing); this.world.looseItems.push(thing.holder, model);
      this.ready(model);
      return new PlantPiece(id, thing, source.level);
    }, id);
  }

  pendant(source, level, pos, room) {
    const piece = this.lights.addPendant({ ...source.pendant.spec, level, room, x: pos[0], z: pos[2] }, this.world);
    this.ready(piece.object);
    return piece;
  }

  /** Any other piece of furniture, by the same builder as the original. */
  build(source, id, level) {
    const item = { ...FURNITURE.find((it) => it === source.item) ?? source.item, level, copy: true }, { world, furniture: f } = this;
    delete item.mediaId;
    const surfaces = [], interactives = [], lights = [], movable = [], shadowed = [];
    const object = placePiece(item, { group: f.object, segments: [[], []], footprints: [[], []], lights, interactives, surfaces, rearrangeSurfaces: f.rearrangeSurfaces, things: [], movable, shadowed });
    for (const extra of movable.slice(1)) { this.forgetMirrors(extra.object); extra.object.removeFromParent(); } // (its wall mirror is a piece of its own)
    object.userData.wallMirrors = undefined;
    const own = lights.filter((spec) => within(spec.object, object));
    f.surfaces.push(...surfaces); world.cupSurfaces.push(...surfaces); f.interactives.push(...interactives);
    f.object.children.find((o) => o.userData.contactShadows)?.userData.add(shadowed);
    this.ready(object);
    const piece = { item, object, picture: movable[0].picture, name: source.item.type === 'bunk' ? movable[0].name : source.name };
    for (const surface of object.userData.materialSurfaces ?? []) surface.prepare = (mesh) => this.ready(mesh);
    for (const spec of own) { world.lamps.push(spec); this.lights.addFloorLamp(spec); }
    for (const t of interactives) {
      if (t.kind === 'speaker') this.sonos.add(t);
      else if (t.kind === 'nest') this.nests.add(t);
      else if (t.kind === 'towel') this.handWash.addTowel(t);
      else if (t.kind === 'laptop' && t.laptop) this.addLaptop(t.laptop);
      if (t.kind === 'tv' && t.mesh && t.spill) this.lights.addScreen(t);
    }
    piece.id = id; piece.level = level; // (what follows asks for them)
    if (['palm', 'zzplant'].includes(item.type)) this.watering.plant(`furniture:${id}`, object);
    if (object.userData.bedCareCount) this.bedCare.add(piece);
    if (item.type === 'bunk') installLoft(piece, world, this.loftDetail);
    else if (configForm(id) && !object.userData.variant) installShape(piece, world, (made) => this.ready(made));
    return piece;
  }

  /** Its number was taken by somebody else's copy meanwhile. */
  rename(piece, id) {
    const old = piece.id, swap = (o) => { if (typeof o.id === 'string') o.id = o.id.replace(old, id); };
    piece.id = id;
    for (const u of this.bedCare.saved) if (u.piece === piece) swap(u);
    for (const p of this.watering.plants) if (p.root === piece.object) swap(p);
  }

  forgetMirrors(object) { object.traverse((o) => { if (o.userData.made) dropReflector(o); }); }

  /** Gone for good. Geometry and materials may be shared with the original, so their memory stays until the page is left. */
  drop(piece) {
    const { object } = piece, { world, furniture: f } = this, mine = (o) => within(o, object);
    const keep = (list, gone) => { for (let i = list.length - 1; i >= 0; i--) if (gone(list[i])) list.splice(i, 1); };
    for (const t of f.interactives.filter((t) => mine(t.pickable))) {
      if (t.kind === 'speaker') this.sonos.drop(t);
      if (t.kind === 'nest') this.nests.drop(t);
      if ((t.kind === 'tv' || t.kind === 'pc') && t.isOpen) t.toggle();
      if (t.kind === 'laptop') { t.laptop?.set(false); this.dropLaptop(t.laptop); }
    }
    keep(f.interactives, (t) => mine(t.pickable));
    for (const list of [f.surfaces, f.rearrangeSurfaces, world.cupSurfaces]) keep(list, mine);
    this.lights.dropLamps(object); keep(world.lamps, (s) => mine(s.object));
    f.object.children.find((o) => o.userData.contactShadows)?.userData.drop(object);
    this.forgetMirrors(object);
    if (piece.item.type === 'rug') dropRug(object);
    if (object.userData.bedCareCount) this.bedCare.drop(piece);
    this.watering.drop(object);
    if (piece.holdable) {
      const h = piece.holdable;
      if (h.held) h.putBack();
      keep(this.holdables, (x) => x === h); keep(world.looseItems, (x) => x === h.holder || x === object);
      h.holder.removeFromParent();
    }
    this.detail()?.drop(object);
    object.removeFromParent();
  }
}
