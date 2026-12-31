import { Box3, Vector3 } from 'three';
import { overlaps } from './furnituregroups.js';
import { create, footprint, rest } from './loftmodel.js';
import { surfaceBox } from './furniture.js';
import { restTarget } from './rest.js';
import { CUPS, LIFE } from './config.js';
import { configForm, validConfig } from './piececonfig.js';

// A desk can be changed repeatedly. Only the generated model owns these
// resources. Never dispose the bedroom's original shared meshes or linens.
function release(root) {
  const assets = new Set();
  root.traverse(m => {
    if (!m.isMesh) return;
    assets.add(m.geometry);
    assets.add(m.material);
    for (const value of Object.values(m.material)) if (value?.isTexture) assets.add(value);
  });
  for (const a of assets) a.dispose();
  root.removeFromParent();
}

export function installLoft(piece, world, detail) {
  const object = piece.object, data = object.userData, target = data.interact;
  const bunk = { children: object.children.slice(), footprint: data.footprint, rest: data.rest, linen: data.materialSurfaces };
  const boxes = [];
  let model;
  data.variant = {
    surface: 'variant', choice: 'original',
    form: configForm(piece.id),
    occupied: (choice) => choice.startsWith('loft-'), // things on the desk have to go before it changes
    obstruction(choice, saved) {
      if (choice === 'original' || saved.startsWith('loft-')) return;
      const neighbours = world.furniture.movable.filter(p => p !== piece && p.level === piece.level && p.object.visible);
      const blocker = neighbours.find(p =>
        p.item.type !== 'rug' && overlaps(object, footprint, p.object, p.object.userData.footprint ?? []));
      if (blocker) return blocker;
      // The reading lamps have no floor footprint. Their shades protrude
      // through the rear edge of the desk at the old lower bunk's head.
      const local = object.matrixWorld.clone().invert();
      const bounds = new Box3(new Vector3(-.475, 0, footprint[0].z0), new Vector3(.475, 1.8, footprint[0].z1));
      return neighbours.find(p => p.item.type === 'walllamp' &&
        bounds.intersectsBox(new Box3().setFromObject(p.object).applyMatrix4(local)));
    },
    apply(choice) {
      if (!validConfig(piece.id, choice)) choice = 'original';
      if (choice === this.choice) return false;
      const next = choice === 'original' ? null : create(choice, detail);
      if (model) {
        for (const list of [world.furniture.surfaces, world.cupSurfaces]) {
          for (const box of boxes) {
            const i = list.indexOf(box);
            if (i !== -1) list.splice(i, 1);
          }
        }
        boxes.length = 0;
        release(model);
      } else object.remove(...bunk.children);
      model = next;
      data.footprint = model ? footprint : bunk.footprint;
      data.rest = model ? rest : bunk.rest;
      data.bedCareCount = model ? 1 : 2;
      data.materialSurfaces = model ? [] : bunk.linen;
      if (model) {
        object.add(model);
        for (const r of model.userData.surfaces) {
          const box = surfaceBox(r, world.furniture.surfaces);
          box.userData.loftDesk = true;
          box.userData.noLaptop = true; // the desk has its own laptop option
          boxes.push(box);
          world.cupSurfaces.push(box);
          model.add(box);
        }
        model.traverse(m => { m.userData.door = target; });
      } else object.add(...bunk.children);
      // Keep references held by the interaction list and the blocked getter.
      // restTarget reads rotation.y. XYZ folds a saved half-turn into X and Z.
      object.rotation.reorder('YXZ');
      const { x, y, z } = object.position;
      const placed = restTarget(object, { x, z, level: piece.level }, y);
      target.spots.splice(0, target.spots.length, ...placed.spots);
      piece.name = target.name = placed.name;
      piece.switchBed(model?.getObjectByName('Duvet'));
      this.choice = choice;
      return true;
    },
  };
}

// A free strip can be narrower than a mug. Test in local space even after
// arbitrary turns. World-grid snapping would cross strips or the desk edge.
export function fitsDesk(box, point, item, yaw, cups) {
  const { width, depth } = box.geometry.parameters;
  const fits = (at, margin) => {
    const p = box.worldToLocal(at);
    return Math.abs(p.x) + margin <= width / 2 && Math.abs(p.z) + margin <= depth / 2;
  };
  if (!item.isCup) return fits(point.clone(), LIFE.place.margin);
  // The ceramic model extends 75 mm along +X including its 7 mm handle tube.
  const handle = new Vector3(Math.cos(yaw), 0, -Math.sin(yaw)).multiplyScalar(.068).add(point);
  return fits(point.clone(), CUPS.r) && fits(handle, .007) &&
    !cups.some(c => c.state === 'placed' && c.model.position.distanceTo(point) < 2 * CUPS.r);
}
