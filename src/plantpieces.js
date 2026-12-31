import * as THREE from 'three';
import { LEVELS } from './config.js';
import { isStowed } from './holdable.js';
import { within } from './furnituregroups.js';

// #3492: every pot plant is a piece of Möblera om, although it stays a Holdable that E lifts in ordinary play. The piece's pose is the
// plant's own place (`home`): where it stands when nobody has it in the hand or has put it down somewhere for the moment. Moving
// the piece moves that place, saved and shared like any furniture. Used by rearrange.js through `holdable`, `pose()`, `settle()`,
// `lifted()`, `inPlace` and `homePose()`.

const turn = new THREE.Quaternion(), one = new THREE.Vector3(1, 1, 1);

export class PlantPiece {
  constructor(id, holdable, level, support = null) {
    Object.assign(this, { id, holdable, level, support, name: holdable.name, item: { type: 'plant', level }, object: holdable.model });
    holdable.piece = this;
    this.onSupport = support && support.object.matrixWorld.clone().invert().multiply(holdable.homeMatrix());
  }
  /** At its own place (not in a hand, a pocket or put down elsewhere, not in pieces)? */
  get inPlace() { const h = this.holdable; return !h.held && !h.placed && !h.broken && !isStowed(h); }
  /** Somewhere to aim at in the rooms? */
  get inWorld() { const h = this.holdable; return !h.held && !h.broken && !isStowed(h); }
  pose() { return this.holdable.homeMatrix(); }
  /** Its default place: on its own furniture wherever that stands now. */
  homePose() { return this.support && !this.support.stored ? this.support.object.matrixWorld.clone().multiply(this.onSupport) : this.home.clone(); }
  /** Its place is `matrix` from now on; the plant itself comes along unless it is somewhere else. */
  settle(matrix) {
    const h = this.holdable, from = new THREE.Matrix4().compose(h.home.pos, turn.setFromEuler(h.home.rot), one), at = this.inPlace;
    const delta = matrix.clone().multiply(from.invert());
    matrix.decompose(h.home.pos, turn, new THREE.Vector3()); h.home.rot.setFromQuaternion(turn);
    h.holder.applyMatrix4(delta); h.holder.updateMatrixWorld(true); // the box "put it back" is aimed at
    h.homeMoved?.();
    if (at) { const seen = h.model.visible; h.goHome(); h.model.visible = seen; h.model.updateMatrixWorld(true); }
  }
  /** Shown as a model of its own while it is being moved or lies in Förrådet (a pot in a window is part of a merged mesh). */
  lifted(on) { this.holdable.setAway?.(on || !this.inPlace || !!this.stored || !!this.holdable.moved); }
}

/** The pieces for the pots on the window boards and the plants standing on furniture (things.js `plant`). Ids: the window and the
 * place in it; the furniture's type, floor and the plant's number there. */
export function plantPieces(sillPots, things, movable) {
  const levelOf = (y) => Math.max(0, LEVELS.findIndex((l) => y > l.floor - 0.5 && y < l.floor + l.ceiling)), count = new Map(), out = [];
  for (const h of sillPots) out.push(new PlantPiece(`f-pot-sill-${h.pot.sill}-${h.pot.k}`, h, levelOf(h.home.pos.y)));
  for (const h of things) {
    if (h.kind !== 'plant' || h.homeParent || !h.home?.pos?.isVector3) continue;
    const support = movable.find((p) => within(h.furnitureHome, p.object)), key = support ? `${support.item.type}-${support.level}` : 'loose', n = count.get(key) ?? 0;
    count.set(key, n + 1);
    out.push(new PlantPiece(`f-pot-${key}-${n}`, h, levelOf(h.home.pos.y), support));
  }
  return out;
}
