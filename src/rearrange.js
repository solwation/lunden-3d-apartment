import { FurnitureGroups, shown, within, physicalBounds, overlaps } from './furnituregroups.js';
import { playerLocalStorage as localStorage } from './playerprofiles.js';
import { MATERIAL_VERSION, validMaterialChoice } from './materialcatalog.js';
import { isPrivateCode, layoutWriteCredential } from './privatecodes.js';
import * as THREE from 'three';
import { LEVELS, LIFE, LIGHTING, PIECE_COPIES, REARRANGE } from './config.js';
import { cloudUrl } from './cloud.js';
import { migrateLayout } from './layoutmigrations.js';
import { rugLift, rugSupport } from './rugs.js';
import { inPoly, crosses } from './player.js';
import { isStowed } from './holdable.js';
import { showcasePlaces } from './showcase.js';
import { GhostLines } from './ghostlines.js';
import { copyable, isCopy, sourceId, copyId, nextCopy } from './piececopy.js';

// #465: preview locally; only confirmed, revision-checked moves enter the shared arrangement.
const FULL = `Det finns redan ${PIECE_COPIES.max} kopior i hemmet. Ta bort någon i Förrådet först.`;
const CACHE = 'lunden.furniture.layout', UNLOCK = 'lunden.furniture.unlocked';
const NAMES = { tonstad: 'skåpet Tonstad', alsted: 'skänken Alsted', anjavitrin: 'vitrinskåpet Anja', anjaskank: 'skänken Anja', paula: 'skänken Paula', laiva: 'bokhyllan', plaindesk: 'det vita skrivbordet', deskchair: 'skrivbordsstolen', kullen: 'nattduksbordet', tillydesk: 'datorskrivbordet', batmanchair: 'Batman-stolen', besta: 'vitrinskåpet', winerack: 'vinstället', stringshelf: 'stringhyllan', pineapple: 'ananaspegeln', byas: 'TV-bänken', daybed: 'dagbädden', sofa: 'soffan', armchair: 'fåtöljen', ottoman: 'pallen', rug: 'mattan', pictures: 'tavlan', painting: 'tavlan', kposters: 'affischerna', skansnasTable: 'matbordet', skansnasChair: 'stolen', coffeetable: 'soffbordet', slattable: 'uteplatsbordet', randerstable: 'sidobordet', aborgtable: 'bordet', aborgchair: 'stolen', floorlamp: 'golvlampan', tubelamp: 'lampan', worklamp: 'lampan', walllamp: 'vägglampan', bed: 'sängen', bunk: 'våningssängen', malm: 'byrån', daybed: 'sängen', gamingdesk: 'skrivbordet', gamingchair: 'stolen', laptop: 'datorn', tv: 'TV:n', palm: 'växten', zzplant: 'garderobsblomman', planter: 'växten', parasol: 'parasollen', secretary: 'sekretären', sidetable: 'sängbordet', veronasofa: 'utesoffan', dynbox: 'dynboxen', weberkettle: 'klotgrillen', huego: 'lampan', symfonisk: 'högtalaren', photoframe: 'fotoramen', nesthub: 'skärmen', nestmini: 'högtalaren', xmastree: 'julgranen', coatrack: 'klädhängaren', shoerack: 'skohyllan', dani: 'lampan', nordkisa: 'sängbordet', hookrail: 'krokarna', towelhooks: 'handdukskrokarna', nordli: 'byrån', klk: 'klädkammarens inredning', cleaning: 'städsakerna', alex: 'skrivbordet', vanity: 'sminkbordet', smastad: 'byrån' };
const crossesLevels = (piece) => ['pictures', 'painting', 'kposters'].includes(piece.item.type);
/** What lies in Förrådet from the start (#3543) has no floor of its own: alone in hand it can be placed on the floor you are on. */
const roams = (piece) => !!piece.item.stored && !piece.copyOf; // (a copy is built for the floor: copyFits)
// Floors have disjoint height intervals; the saved world transform identifies the storey.
/** The floor a pose is on, also for what stands on the floor itself (#3545). */
const storeyOf = (y) => LEVELS.reduce((found, l, i) => y > l.floor - 0.1 ? i : found, 0);
const levelAt = (y) => LEVELS.findIndex(l => y > l.floor && y < l.floor + l.ceiling);
const usesSupport = (piece) => !!piece.holdable || piece.item.type === 'laptop' || piece.item.type === 'symfonisk' || (piece.item.type === 'tv' && piece.item.mount !== 'wall');
/** #3529: a TV hangs on the wall without a foot or stands on one, wherever the aim is (`userData.mount`, furniture.js). */
const mountOf = (piece) => piece.object.userData.mount;
const V = THREE.Vector3, Q = THREE.Quaternion, M = THREE.Matrix4;
const read = (key, fallback) => { try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; } };
function worldPose(o, matrix) {
  o.parent?.updateWorldMatrix(true, false);
  const local = o.parent ? o.parent.matrixWorld.clone().invert().multiply(matrix) : matrix;
  local.decompose(o.position, o.quaternion, o.scale); o.updateMatrixWorld(true);
}
const matrixOf = (pose) => new M().compose(new V(...pose.pos), new Q(...pose.quat), new V(1, 1, 1));
const homeOf = (h) => new M().compose(h.home.pos, new Q().setFromEuler(h.home.rot ?? new THREE.Euler()), new V(1, 1, 1));
const poseOf = (matrix) => { const p = new V(), q = new Q(); matrix.decompose(p, q, new V()); return { pos: p.toArray(), quat: q.toArray() }; };

/** Where a piece belongs: a pot plant's own place, although it may be in a hand just now (#3492). */
const standing = (p) => p.holdable ? p.pose() : p.object.matrixWorld.clone();

export class Rearrange extends FurnitureGroups {
  constructor({ scene, camera, world, player, life, carryables, marks, busy, changed, status, materialOnly = [], copies = null }, url = cloudUrl()) {
    super(world, carryables);
    Object.assign(this, { scene, camera, player, life, marks, busy, changed, status, url, copies });
    this.materialPieces = [...this.pieces, ...materialOnly];
    if (new Set(this.materialPieces.map(p => p.id)).size !== this.materialPieces.length) throw Error('Duplicate material ids');
    this.byId = new Map(this.pieces.map((p) => [p.id, p]));
    if (this.byId.size !== this.pieces.length) throw Error('Duplicate furniture ids');
    scene.updateMatrixWorld(true);
    for (const p of this.pieces) this.admit(p);
    // #3491: what belongs on which piece: its place there goes along also while it is in a hand or lies somewhere else
this.belongs = this.homesOnPieces();
    try { localStorage.removeItem(UNLOCK); } catch {} // retire the old persistent unlock
    this.unlocked = false; this.enabled = false; this.saving = false;
    this.shadows = world.furniture.object.children.find((o) => o.userData.contactShadows);
    this.ray = new THREE.Raycaster(); this.ray.layers.enableAll();
    this.ghost = new THREE.Group(); this.ghost.visible = false; this.ghost.userData.ghost = true; scene.add(this.ghost);
    this.ghostMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: REARRANGE.fill, depthWrite: false });
    this.lines = new GhostLines(); // #3521: the piece as a line drawing, white where it can stand, red where it cannot
    this.materialVersion = 0;
    this.state = { revision: 0, pieces: {} };
    this.apply(read(CACHE, this.state), { restore: true });
    this.initialRemote = true; // cache and the first accepted remote layout hydrate absolute saved Life poses
    this.ready = this.sync();
    this.timer = setInterval(() => this.sync(), REARRANGE.poll);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) this.sync(); });
    addEventListener('online', () => this.sync());
  }
  /** A piece as built, in its own place: what it is called, where that is and how it stands on a floor. */
  admit(p) {
    p.name = NAMES[p.item.type] ?? (p.name === p.item.type ? 'möbeln' : p.name); p.home = p.object.matrixWorld.clone(); p.homeLevel = p.level; p.revision = 0; p.stored = !!p.item.stored;
    const bounds = physicalBounds(p.object, true), floor = LEVELS[p.level].floor, y = p.home.elements[13], lift = p.object.userData.floorRugLift ?? 0;
    p.floorRest = bounds.isEmpty() ? 0 : Math.abs(bounds.min.y - floor - lift) < REARRANGE.supportGap ? y - floor - lift : y - bounds.min.y;
    if (mountOf(p)) p.floorRest = 0; // standing, its origin is under its foot
  }
  // --- Copies (#3545, copies.js): in the shared layout a copy is an ordinary entry, so it is moved, put away and configured like
  // everything else. What is in the layout is built here, what is no longer there goes.
  /** A new piece like `source`, in Förrådet so far. */
  addCopy(source, id, level, pos) {
    const p = this.copies?.make(source, id, level, pos);
    if (!p) return null;
    this.admit(p); p.stored = true;
    this.pieces.push(p); this.materialPieces.push(p); this.byId.set(id, p);
    this.marks.list = null; this.setAway(p, true); this.copies.detail()?.add(p.object);
    return p;
  }
  dropCopy(p) {
    for (const list of [this.pieces, this.materialPieces]) { const i = list.indexOf(p); if (i !== -1) list.splice(i, 1); }
    this.byId.delete(p.id); this.belongs.delete(p); this.copies.drop(p); this.marks.list = null;
  }
  /** Is it built for where the layout has it (its floor; a ceiling lamp: its room)? */
  copyFits(p, level, pos) { return p.level === level && p.room === this.copies.roomAt(p.copyOf, level, pos); }
  syncCopies(state) {
    if (!this.copies) return [];
    const gone = [], valid = (e) => Array.isArray(e?.pos) && e.pos.length === 3 && e.pos.every(Number.isFinite) && Number.isInteger(e.revision);
    for (const p of this.pieces.filter((q) => q.copyOf)) {
      const e = state.pieces[p.id];
      if (valid(e) && (e.stored || this.copyFits(p, storeyOf(e.pos[1]), e.pos))) continue;
      if (!p.stored) this.dropLoose(p, this.looseOn(p));
      gone.push({ p }); this.dropCopy(p);
    }
    for (const [id, e] of Object.entries(state.pieces)) {
      if (!isCopy(id) || this.byId.has(id) || !valid(e)) continue;
      const source = this.byId.get(sourceId(id)); // (one that this version of the home does not have is left alone)
      if (source) this.addCopy(source, id, storeyOf(e.pos[1]), e.pos);
    }
    return gone;
  }
  copyable(piece) { return !!this.copies && copyable(piece); }
  /** One more of it, like it looks now: in hand with the same rules as what is taken out of Förrådet. It exists once it is put down. */
  duplicate(piece = this.selected?.piece ?? this.target?.piece) {
    if (!this.enabled || this.saving || this.busy() || !this.copyable(piece)) return false;
    if (this.selected?.copy) return false; // one at a time
    this.cancel();
    if (this.pieces.filter((p) => p.copyOf).length >= PIECE_COPIES.max) { this.say(FULL); return false; }
    const source = this.byId.get(sourceId(piece.id)), { level } = this.player, at = this.player.pos;
    const copy = source && this.addCopy(source, copyId(nextCopy(this.pieces.map((p) => p.id)), source.id), level, [at.x, LEVELS[level].floor, at.z]);
    if (!copy) { this.say('Ställ dig i rummet där lampan ska hänga.'); return false; }
    const choices = Object.entries(this.state.materials?.[piece.id] ?? {}).filter(([, c]) => c.choice !== 'original').map(([surface, c]) => ({ surface, choice: c.choice }));
    const wanted = (surface) => choices.find((c) => c.surface === surface)?.choice, { variant } = copy.object.userData;
    if (variant && wanted(variant.surface)) variant.apply(wanted(variant.surface));
    for (const s of copy.object.userData.materialSurfaces ?? []) if (wanted(s.id)) s.apply(wanted(s.id));
    if (!this.begin(copy, true)) { this.dropCopy(copy); return false; }
    this.selected.copy = choices;
    this.say(`Sikta där kopian av ${piece.name} ska stå och placera.`); return true;
  }
  /** A copy in Förrådet is thrown away for good. An original only ever lies there. */
  async discard(piece) {
    if (!this.enabled || !piece?.copyOf || !piece.stored || this.saving || this.busy()) return false;
    this.cancel(); this.saving = true;
    const { name } = piece;
    try {
      const next = await this.write([{ id: piece.id, base: piece.revision, remove: true }]);
      if (next.pieces[piece.id]) throw Error('Servern kan inte ta bort kopior ännu. Försök igen senare.');
      this.saving = false; this.pending = null; this.apply(next); this.say(`Kopian av ${name} är borttagen.`); return true;
    } catch (e) { this.saving = false; this.cancel(); this.say(e.message || 'Kunde inte spara.'); await this.sync(); return false; }
  }
  /** piece → the loose things whose own place (`home`, a world pose) is on or in it. */
  homesOnPieces() {
    const tops = new Map(this.pieces.flatMap((p) => this.supports(p).map((s) => [s, p]))), surfaces = [...tops.keys()], out = new Map();
    for (const h of this.carryables()) {
      if (!h.model || h.item || h.homeParent || !h.home?.pos?.isVector3 || h.placed || h.held || h.broken || !shown(h.model)) continue;
      const p = h.furnitureHome ? this.pieces.find((q) => within(h.furnitureHome, q.object)) : tops.get(this.closestSupport(h.model, surfaces));
      if (p) out.set(p, [...(out.get(p) ?? []), h]);
    }
    return out;
  }
  unlock(code) {
    if (!isPrivateCode(code.trim())) return false;
    this.unlocked = true; // local game mechanic only, ends with this page
    this.enable(true); return true;
  }
  enable(on) {
    if (on && (!this.unlocked || this.busy())) { const why = this.unlocked && this.busy(); this.say(typeof why === 'string' ? why : 'Lägg ifrån dig det du håller och res dig först.'); return false; }
    if (this.saving) { if (!on) this.enabled = false; return !on; } // a confirmed write finishes even if the user exits
    this.cancel(); this.enabled = !!on; this.say(on ? 'Sikta på en möbel, tavla eller spegel och välj den.' : 'Ommöblering avslutad'); return true;
  }
  /** What comes along without a pose of its own in the layout: not the plants that have one (#3492). */
  looseOn(piece, own = (p) => p.revision > 0) { return super.looseOn(piece).filter((h) => !(h.piece?.inPlace && own(h.piece))); }
  say(text) { this.message = text; this.status?.(text); }
  closestSupport(object, surfaces) {
    const b = physicalBounds(object), center = b.getCenter(new V()), at = object.getWorldPosition(new V());
    const inside = (s, p) => p.x >= s.min.x && p.x <= s.max.x && p.z >= s.min.z && p.z <= s.max.z;
    return surfaces.filter(s => Math.abs(b.min.y - s.max.y) < REARRANGE.supportGap &&
      (inside(s, center) || (Math.abs(at.y - b.min.y) < REARRANGE.supportGap && inside(s, at))))
      .sort((a, b2) => Math.abs(b.min.y - a.max.y) - Math.abs(b.min.y - b2.max.y))[0];
  }
  begin(piece, fromStore = false) {
    if (!this.enabled || this.saving || this.busy() || !piece || piece.materialOnly || (fromStore ? !piece.stored : !shown(piece.object))) return false;
    this.cancel();
    if (fromStore) this.setAway(piece, false); // seen while its preview is made; what stands in its old place is not its own
    this.scene.updateMatrixWorld(true);
    const group = fromStore ? [piece] : this.groupFor(piece);
    for (const p of group) p.lifted?.(true);
    const original = piece.object.matrixWorld.clone();
    const loose = fromStore ? [] : [...new Set(group.flatMap((p) => this.looseOn(p, (q) => group.includes(q))))];
    this.selected = { piece, group, level: piece.level, original, fromStore, base: Object.fromEntries(group.map((p) => [p.id, p.revision])), loose };
    this.turn = 0; this.held = null; this.lift = 0; this.valid = false; this.facing = this.ahead = null;
    this.selected.hung = mountOf(piece)?.hung;
    this.drawGhost(); worldPose(this.ghost, original);
    this.selected.bounds = physicalBounds(piece.object);
    for (const p of group) { if (p === piece || !p.holdable || p.inPlace) p.object.visible = false; if (p.item.type === 'rug') p.object.userData.rugPreviewSupport = true; }
    for (const h of loose) h.model.visible = false;
    this.tintGhost(); this.ghost.visible = true;
    this.say('Sikta på en ny plats och placera föremålet.'); return true;
  }
  /** The preview's body and lines, from the piece's own meshes. */
  drawGhost() {
    const { piece, group, loose, original } = this.selected;
    this.ghost.clear(); this.parts = [];
    const inverse = original.clone().invert();
    for (const root of [...group.filter((p) => p === piece || !p.holdable || p.inPlace).map((p) => p.object), ...loose.map((h) => h.model)]) {
      root.traverse((o) => {
        if (!o.isMesh || !shown(o) || !o.geometry || o.userData.surface !== undefined || o.userData.noGhost || o.material?.blending === THREE.AdditiveBlending) return;
        let m;
        if (o.isInstancedMesh) { m = new THREE.InstancedMesh(o.geometry, this.ghostMat, o.count); m.instanceMatrix = o.instanceMatrix; }
        else m = new THREE.Mesh(o.geometry, this.ghostMat);
        m.matrixAutoUpdate = false; m.matrix.multiplyMatrices(inverse, o.matrixWorld); m.raycast = () => {}; this.ghost.add(m);
        this.parts.push({ geometry: o.geometry, matrix: m.matrix, instances: o.isInstancedMesh ? o : null });
      });
    }
    this.lines.show(this.parts); this.ghost.add(this.lines);
  }
  /** #3529: the TV in hand in the other form, when the aim goes between a wall and something to stand on. */
  setHung(hung) {
    const { piece } = this.selected, { object } = piece;
    if (!mountOf(piece).set(hung)) return;
    this.marks.list = null; // (the form's own meshes)
    object.visible = true; this.drawGhost(); object.visible = false;
  }
  /** The wall a TV at `matrix` has its back to, if it is parallel to it: how far behind its origin, else null. */
  wallBehind(level, matrix) {
    const at = new V().setFromMatrixPosition(matrix), n = new V(0, 0, 1).transformDirection(matrix);
    let gap = null;
    for (const [x0, z0, x1, z1] of this.world.levels[level]?.wallSegments ?? []) {
      const ex = x1 - x0, ez = z1 - z0, length = Math.hypot(ex, ez), along = ((at.x - x0) * ex + (at.z - z0) * ez) / length;
      if (along < 0 || along > length || Math.abs(ex * n.x + ez * n.z) > 0.01 * length) continue;
      const d = (at.x - x0) * n.x + (at.z - z0) * n.z;
      if (d > -0.01 && (gap === null || d < gap)) gap = d;
    }
    return gap;
  }
  /** Does a TV hang at `matrix`? Its pose says so, so the shared layout needs nothing more: one that stands has its foot between
   * itself and the wall, and its origin under the foot instead of in the middle of the picture. */
  hangs(piece, matrix, gap = this.wallBehind(piece.level, matrix)) {
    if (matrix.elements.every((v, i) => Math.abs(v - piece.home.elements[i]) < 0.001)) return piece.item.mount === 'wall';
    return gap !== null && gap < REARRANGE.wallGap && matrix.elements[13] - mountOf(piece).half > LEVELS[piece.level].floor + 0.01;
  }
  /** The wall the aim meets, for a TV: { pos, quat, fits }, or null (then it stands). */
  hangAt(piece) {
    const { origin, direction } = this.ray.ray, hit = this.marks.hit(origin, origin.clone().addScaledVector(direction, REARRANGE.reach));
    if (!hit?.normal || Math.abs(hit.normal.y) > 0.1 || this.player.level !== piece.level) return null;
    const n = hit.normal.clone().setY(0).normalize(), quat = new Q().setFromAxisAngle(new V(0, 1, 0), Math.atan2(n.x, n.z));
    const pos = hit.point.clone(), matrix = new M().compose(pos, quat, new V(1, 1, 1)), gap = this.wallBehind(piece.level, matrix);
    if (gap === null || gap >= REARRANGE.wallGap) return null; // the side of a cupboard, a picture, a door
    const { floor, ceiling } = LEVELS[piece.level], { half } = mountOf(piece), wide = piece.item.w / 2 - 0.02, high = half - 0.02;
    // wall behind all of it: not across a window, a doorway or a corner
    const fits = pos.y - half > floor + 0.02 && pos.y + half < floor + ceiling - 0.02 && [[-wide, -high], [wide, -high], [-wide, high], [wide, high]]
      .every(([x, y]) => this.marks.hit(new V(x, y, 0.12).applyMatrix4(matrix), new V(x, y, -0.03).applyMatrix4(matrix))?.normal);
    return { pos, quat, fits };
  }
  cancel() {
    if (this.saving) return;
    if (this.selected) {
      if (mountOf(this.selected.piece)?.set(this.selected.hung, this.wallBehind(this.selected.piece.level, this.selected.original))) this.marks.list = null;
      for (const p of this.selected.group) { p.object.visible = true; p.lifted?.(false); delete p.object.userData.rugPreviewSupport; }
      this.selected.piece.level = this.selected.level;
      if (this.selected.fromStore) this.setAway(this.selected.piece, true); // back to Förrådet
      for (const h of this.selected.loose) h.model.visible = true;
    }
    const config = this.config ?? this.selected?.config;
    this.config = null;
    if (config) this.revertConfig(config);
    if (this.selected?.copy && !this.selected.kept) this.dropCopy(this.selected.piece); // never put down
    this.selected = null; this.ghost.visible = false; this.ghost.clear(); this.lines.empty(); this.parts = []; this.valid = false;
    if (this.pending) { const s = this.pending, restore = !!this.pendingRestore; this.pending = null; this.pendingRestore = false; this.apply(s, { restore }); }
  }
  rotate() { if (this.selected && !this.saving) this.turn += THREE.MathUtils.degToRad(LIFE.place.turn); }
  /** Turns the piece freely, by any number of degrees (#3494); + = the way R turns it. */
  twist(degrees) {
    if (!this.selected || this.saving || !Number.isFinite(degrees)) return false;
    this.turn += THREE.MathUtils.degToRad(degrees);
    const turned = Math.round(THREE.MathUtils.radToDeg(Math.atan2(Math.sin(this.turn), Math.cos(this.turn))));
    this.say(`Vriden ${Math.abs(turned)}° ${turned < 0 ? 'medurs' : 'moturs'}.`); return true;
  }
  /** One wheel event (#3494): up = the way R turns. Pixels, lines or pages, so a trackpad is as fine as its own steps. */
  wheel(e) {
    const px = -e.deltaY * (e.deltaMode === 1 ? 33 : e.deltaMode === 2 ? 400 : 1);
    return this.twist(THREE.MathUtils.clamp(px * REARRANGE.wheelTurn, -REARRANGE.wheelMax, REARRANGE.wheelMax));
  }
  /** The turn button held down (#3494): after a moment the piece turns steadily. Letting go tells whether it did (then the click is no tap). */
  holdTurn(on) {
    const spun = !!this.held?.spun;
    this.held = on && this.selected && !this.saving ? { from: performance.now() + REARRANGE.holdDelay, spun: false } : null;
    return spun;
  }
  /** A pendant's height (#1106): one step up (+1) or down (−1) while it is being placed; the next update clamps it. */
  raise(dir) {
    if (!this.selected?.piece.pendant || this.saving) return false;
    this.lift += dir * LIGHTING.pendantMove.step; this.liftAsked = true; return true;
  }
  update() {
    if (this.selected) this.lines.work();
    this.camera.updateMatrixWorld(); this.ray.setFromCamera({ x: 0, y: 0 }, this.camera); this.ray.far = REARRANGE.reach;
    if (!this.selected) {
      const roots = this.materialPieces.filter((p) => p.level === this.player.level && shown(p.object) && p.inWorld !== false);
      const hit = this.ray.intersectObjects(roots.map((p) => p.object), true).find((h) => shown(h.object) || (h.object.userData.plantPart && shown(h.object.parent))); // (a pot in a window is drawn by the merged plants)
      const piece = hit && roots.find((p) => within(hit.object, p.object));
      const wall = hit && this.marks.hit(this.ray.ray.origin, hit.point);
      const clear = !wall || wall.point.distanceTo(this.ray.ray.origin) >= hit.distance - 0.08;
      this.target = piece && clear ? { kind: 'rearrange', name: piece.name, verb: piece.materialOnly ? 'konfigurera' : 'flytta', piece } : null;
      return;
    }
    if (this.saving) { this.target = { kind: 'rearrange', blocked: true, blockedText: 'Sparar möbleringen…' }; return; }
    if (this.held) {
      const now = performance.now(), ms = Math.min(now - this.held.from, 100);
      if (ms > 0) { this.held.from = now; this.held.spun = true; this.twist(REARRANGE.holdTurn * ms / 1000); }
    }
    const { piece, original, bounds } = this.selected;
    if (roams(piece) && this.selected.group.length === 1 && LEVELS[this.player.level]) piece.level = this.player.level;
    const old = poseOf(original), q = new Q(...old.quat), pos = new V(); let valid = true, destination = piece.level, supportHit = null;
    const mount = mountOf(piece), hang = mount && this.hangAt(piece);
    if (mount) this.setHung(!!hang);
    if (piece.place) { // a pendant (#1106): along the ceiling of its room, at the height asked for
      const r = piece.place({ ray: this.ray.ray, camera: this.camera, original, turn: this.turn, lift: this.lift, reach: REARRANGE.reach, grid: LIFE.place.floorGrid });
      valid = r.valid && this.player.level === piece.level;
      if (valid) {
        pos.copy(r.pos); q.copy(r.quat); this.lift = r.lift;
        if (this.liftAsked) { this.liftAsked = false; this.say(piece.pendant.spec.flush ? 'Lampan sitter fast i taket.' : `Lampan hänger ${piece.pendant.bottomAt(pos.y).toFixed(2).replace('.', ',')} m över golvet.`); }
      }
    } else if (hang) {
      pos.copy(hang.pos); q.copy(hang.quat); // (level: ↻ turns only what stands)
    } else if (piece.picture) {
      const hit = this.marks.hit(this.ray.ray.origin, this.ray.ray.origin.clone().addScaledVector(this.ray.ray.direction, REARRANGE.reach));
      valid = !!hit?.normal && Math.abs(hit.normal.y) < 0.1;
      if (valid) {
        this.facing = hit.normal.clone().setY(0).normalize(); this.ahead = hit.point.distanceTo(this.ray.ray.origin);
        const below = piece.object.userData.wallOrigin; // #3550: hooks have their origin on the floor (saved places count on it), and hang level
        pos.copy(hit.point).addScaledVector(hit.normal, below ? 0 : 0.008);
        q.setFromUnitVectors(new V(0, 0, 1), hit.normal).multiply(new Q().setFromAxisAngle(new V(0, 0, 1), below ? 0 : this.turn));
        destination = crossesLevels(piece) ? levelAt(pos.y) : piece.level;
        const level = LEVELS[destination];
        valid = !!level && destination === this.player.level && pos.y > level.floor + 0.2 && pos.y < level.floor + level.ceiling - 0.2;
        if (below) pos.y -= below;
      }
    } else {
      const floor = LEVELS[piece.level].floor;
      const plane = new THREE.Plane(new V(0, 1, 0), -floor);
      let at = this.ray.ray.intersectPlane(plane, new V()), height = floor;
      if (usesSupport(piece) || mount) {
        const surfaces = [...this.world.cupSurfaces, ...(this.world.furniture.rearrangeSurfaces ?? [])].filter(s => shown(s.parent) && !s.userData.soft
          && !(piece.item.type === 'laptop' && s.userData.noLaptop)
          && (!s.userData.rearrangeType || s.userData.rearrangeType === piece.item.type)
          && !this.selected.group.some(p => within(s, p.object))
          && s.userData.surface >= floor && s.userData.surface < floor + LEVELS[piece.level].ceiling);
        const hit = this.ray.intersectObjects(surfaces, false).find(h => h.face?.normal.y > 0.9);
        if (hit) { at = hit.point; height = hit.object.userData.surface; supportHit = hit.object; }
      }
      valid = !!at && at.distanceTo(this.camera.position) <= REARRANGE.reach && this.player.level === piece.level;
      // #3531: not through a wall or a door: the floor behind it is out of sight, and the piece would seem to vanish
      if (valid) { const { origin, direction } = this.ray.ray; valid = Math.hypot(at.x - origin.x, at.z - origin.z) <= this.wallAhead(origin, direction); }
      if (valid) {
        const grid = supportHit && (piece.holdable || supportHit.userData.rearrangeType === 'laptop') ? LIFE.place.grid : LIFE.place.floorGrid;
        pos.set(Math.round(at.x / grid) * grid, height + (mount ? 0 : old.pos[1] - bounds.min.y), Math.round(at.z / grid) * grid);
        q.premultiply(new Q().setFromAxisAngle(new V(0, 1, 0), this.turn));
        if (height === floor) {
          const matrix = new M().compose(pos, q, new V(1, 1, 1));
          pos.y = floor + piece.floorRest + (piece.item.type === 'rug' ? 0 : this.rugFor(piece, matrix));
        }
        valid = pos.x >= 0.2 && pos.x <= this.world.size.x - 0.2 && pos.z >= -2 && pos.z <= this.world.size.z + 5;
      }
    }
    const placed = valid; // there is a place to try; what follows is whether it fits
    if (valid) {
      this.candidate = new M().compose(pos, q, new V(1, 1, 1));
      if (hang && !hang.fits) valid = false;
      // The centre ray can be safe while a rotated or snapped open laptop overhangs the vanity.
      if (supportHit?.userData.supportArea && piece.object.userData.supportOutline) {
        supportHit.parent.updateWorldMatrix(true, false);
        const local = supportHit.parent.matrixWorld.clone().invert(), area = supportHit.userData.supportArea;
        for (const [x, z] of piece.object.userData.supportOutline) {
          const p = new V(x, 0, z).applyMatrix4(this.candidate).applyMatrix4(local);
          if (p.x < area.x0 || p.x > area.x1 || p.z < area.z0 || p.z > area.z1) { valid = false; break; }
        }
      }
      if (!piece.picture && piece.item.type !== 'rug') {
        const walls = this.world.levels[piece.level].wallSegments;
        for (const r of mount?.outline ?? piece.object.userData.footprint ?? []) {
          const poly = [[r.x0,r.z0],[r.x1,r.z0],[r.x1,r.z1],[r.x0,r.z1]].map(([x,z]) => { const v = new V(x,0,z).applyMatrix4(this.candidate); return [v.x,v.z]; });
          if (walls.some((wall) => inPoly(poly, wall[0], wall[1]) || poly.some((p,i) => crosses(...p, ...poly[(i+1)%4], wall)))) valid = false;
        }
      }
      worldPose(this.ghost, this.candidate);
      if (piece.item.type === 'besta' || piece.item.type === 'stringshelf' || piece.object.userData.wallOrigin || crossesLevels(piece)) {
        const box = new THREE.Box3().setFromObject(this.ghost), level = LEVELS[destination];
        valid &&= box.min.y >= level.floor + .02 && box.max.y <= level.floor + level.ceiling - .02;
      }
    }
    if (!valid) this.showInvalid(placed && (piece.picture || hang || supportHit));
    this.valid = valid; this.tintGhost(); this.ghost.visible = true;
    this.target = { kind: 'rearrange', name: piece.name, verb: 'placera', blocked: !valid, blockedText: piece.place ? 'Sikta på taket i lampans rum' : piece.picture ? 'Sikta på en vägg' : mount ? 'Sikta på en vägg, en avställningsyta eller golvet' : usesSupport(piece) ? 'Sikta på en avställningsyta eller golvet' : 'Sikta på golvet inom räckhåll' };
  }
  tintGhost() { const c = this.valid ? REARRANGE.good : REARRANGE.bad; this.ghostMat.color.set(c); this.lines.tint(c); }
  /** #3521: where the piece is shown while it cannot stand there: the same aim, turn, height and grid as a place that works, but not
   * past the wall ahead and never out of reach. Only the preview is moved: `candidate` and `valid` know nothing of it. `here` = it
   * already is where the aim is (on a top that is too small, on a wall that is too low). */
  showInvalid(here) {
    if (here) return;
    const { piece, original } = this.selected, { origin, direction } = this.ray.ray, level = LEVELS[this.player.level] ?? LEVELS[piece.level], { floor } = level, ceiling = floor + level.ceiling;
    const pos = new V(), q = new Q(), old = new V(), grid = LIFE.place.floorGrid, snap = (n) => Math.round(n / grid) * grid;
    original.decompose(old, q, new V());
    if (piece.picture) {
      const hit = this.marks.hit(origin, origin.clone().addScaledVector(direction, REARRANGE.reach)), ahead = new V(direction.x, 0, direction.z);
      if (hit?.normal && Math.abs(hit.normal.y) < 0.1) this.facing = hit.normal.clone().setY(0).normalize();
      else if (!this.facing || this.facing.dot(ahead) > -0.2) this.facing = ahead.lengthSq() > 1e-6 ? ahead.normalize().negate() : new V(0, 0, 1); // (that of the wall it came from, until one looks elsewhere)
      if (hit?.point) this.ahead = hit.point.distanceTo(origin);
      pos.copy(hit?.point ?? origin.clone().addScaledVector(direction, this.ahead ?? REARRANGE.ahead)).addScaledVector(this.facing, 0.008);
      const below = piece.object.userData.wallOrigin;
      pos.y = THREE.MathUtils.clamp(pos.y, floor + 0.2, ceiling - 0.2) - (below ?? 0);
      q.setFromUnitVectors(new V(0, 0, 1), this.facing).multiply(new Q().setFromAxisAngle(new V(0, 0, 1), below ? 0 : this.turn));
    } else {
      const flat = Math.hypot(direction.x, direction.z), drop = origin.y - (piece.pendant && direction.y > 0.02 ? ceiling : floor);
      const aimed = drop * direction.y < 0 ? -drop * flat / direction.y : Infinity; // where the aim meets the floor (a lamp: or the ceiling)
      const far = Math.min(aimed, Math.sqrt(Math.max(0, REARRANGE.reach ** 2 - drop ** 2)), this.wallAhead(origin, direction)), k = flat > 1e-4 ? far / flat : 0;
      pos.set(snap(origin.x + direction.x * k), floor + piece.floorRest, snap(origin.z + direction.z * k));
      q.premultiply(new Q().setFromAxisAngle(new V(0, 1, 0), this.turn));
      if (piece.pendant) pos.y = THREE.MathUtils.clamp(old.y - LEVELS[piece.level].floor + floor + this.lift, piece.pendant.spec.flush ? ceiling : floor + LIGHTING.pendantMove.minBottom - piece.pendant.hangMin, ceiling - piece.pendant.topDepth);
      else if (piece.item.type !== 'rug') pos.y = floor + piece.floorRest + this.rugFor(piece, new M().compose(pos, q, new V(1, 1, 1)));
    }
    worldPose(this.ghost, new M().compose(pos, q, new V(1, 1, 1)));
  }
  /** How far along the floor to the first wall or door leaf the aim crosses (past furniture and glass, and under what hangs). */
  wallAhead(origin, direction) {
    const flat = Math.hypot(direction.x, direction.z), dx = direction.x / flat, dz = direction.z / flat;
    let least = Infinity;
    const { level } = this.player, leaves = (this.world.doors ?? []).filter((d) => d.kind === 'swing' && !d.glazed && levelAt(d.object.position.y + 1) === level).map((d) => d.segment());
    if (flat > 1e-4) for (const [x0, z0, x1, z1] of [...(this.world.levels[level]?.wallSegments ?? []), ...leaves]) {
      const ex = x1 - x0, ez = z1 - z0, det = ex * dz - ez * dx;
      if (Math.abs(det) < 1e-9) continue;
      const wx = x0 - origin.x, wz = z0 - origin.z, t = (ex * wz - ez * wx) / det, u = (dx * wz - dz * wx) / det;
      if (t > 0 && t < least && u >= 0 && u <= 1) least = t;
    }
    return least;
  }
  async act(target = this.target) {
    if (!target || target.blocked || this.saving) return false;
    if (!this.selected) return this.begin(target.piece);
    return this.confirm();
  }
  /** Is there something on a shape that has to be cleared before it changes (the loft bed's desk)? */
  occupied(piece) {
    const v = piece.object.userData.variant;
    return !!v?.occupied?.(v.choice) && (this.looseOn(piece).length > 0 || this.groupFor(piece).length > 1);
  }
  deskOccupied(piece) {
    if (!this.occupied(piece)) return false;
    this.say('Plocka undan från loftsängens skrivbord först.');
    return true;
  }
  async restoreOriginal(piece = this.selected?.piece ?? this.target?.piece) {
    if (!piece || piece.materialOnly || this.saving) return false;
    if (this.selected?.copy) { this.cancel(); return true; }
    if (piece.copyOf) return this.store(piece); // (a copy has no place of its own to go back to)
    if (piece.object.userData.variant?.occupied?.(piece.object.userData.variant.choice)) {
      this.cancel();
      if (this.deskOccupied(piece)) return false;
    }
    if (this.selected?.piece !== piece && !this.begin(piece)) return false;
    this.candidate = piece.homePose?.() ?? piece.home.clone(); this.valid = true;
    return this.confirm(this.variantResets([piece])); // same attachments, atomic write and conflict handling as a normal move
  }
  async write(moves, extra = {}) {
    if (this.url) {
      const r = await fetch(this.url + '/furniture', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ credential: layoutWriteCredential(), moves, ...extra }) });
      const body = await r.json();
      if (r.status === 409 && body.state) { this.pending = body.state; throw Error('Någon annan ändrade möbleringen. Försök igen.'); }
      if (body.error === 'copies') throw Error(FULL);
      if (!r.ok) throw Error('Kunde inte spara. Försök igen när anslutningen fungerar.');
      return body;
    }
    const next = structuredClone(this.state); next.revision++;
    for (const p of moves) if (p.remove) { delete next.pieces[p.id]; if (next.materials) delete next.materials[p.id]; } else next.pieces[p.id] = { pos: p.pos, quat: p.quat, revision: next.revision, ...(p.stored ? { stored: true } : {}) };
    for (const m of extra.materials ?? []) { next.materials ??= {}; next.materials[m.id] = { ...next.materials[m.id], [m.surface]: { choice: m.choice, revision: next.revision } }; }
    return next;
  }
  // --- Konfigurera (#3484): the piece's shape (its `variant`) and the materials of its surfaces are tried on the piece itself,
  // seen only here, and saved for everyone in one write with the revision of every choice.
  configurable(piece) { return !!piece && !piece.stored && !!(piece.object.userData.variant?.form || piece.object.userData.materialSurfaces?.length); }
  savedChoice(piece, surface, state = this.state) { return state.materials?.[piece.id]?.[surface]?.choice ?? 'original'; }
  beginConfig(piece = this.selected?.piece ?? this.target?.piece) {
    if (!this.enabled || this.saving || this.busy() || !this.configurable(piece)) return false;
    this.cancel(); this.scene.updateMatrixWorld(true); // (a piece being moved is hidden behind its preview until then)
    if (!shown(piece.object)) return false;
    const variant = piece.object.userData.variant;
    this.config = { piece, choices: {}, occupied: this.occupied(piece),
      base: Object.fromEntries([variant?.surface, ...(piece.object.userData.materialSurfaces ?? []).map((s) => s.id)].filter(Boolean).map((id) => [id, this.state.materials?.[piece.id]?.[id]?.revision ?? 0])) };
    return true;
  }
  /** What the piece has now: tried, else saved. */
  configChoice(surface) { return this.config.choices[surface] ?? this.savedChoice(this.config.piece, surface); }
  /** Try one choice on the piece. */
  configure(surface, choice) {
    const edit = this.config;
    if (!edit || this.saving || !validMaterialChoice(edit.piece.id, surface, choice)) return false;
    const { variant, materialSurfaces } = edit.piece.object.userData;
    if (choice === this.savedChoice(edit.piece, surface)) delete edit.choices[surface]; else edit.choices[surface] = choice;
    if (surface === variant?.surface) this.showConfig(edit);
    else { const s = materialSurfaces?.find((x) => x.id === surface); if (s) this.applyMaterialSurface(s, choice); }
    return true;
  }
  showConfig(edit) {
    const { piece } = edit, { variant } = piece.object.userData, choiceOf = (id) => edit.choices[id] ?? this.savedChoice(piece, id);
    if (variant?.apply(choiceOf(variant.surface))) this.marks.invalidate(piece.object);
    for (const s of piece.object.userData.materialSurfaces ?? []) if (s.choice !== choiceOf(s.id)) this.applyMaterialSurface(s, choiceOf(s.id)); // (a new shape has new cloth)
    piece.object.updateMatrixWorld(true);
  }
  revertConfig(edit) { if (Object.keys(edit.choices).length) this.showConfig({ ...edit, choices: {} }); }
  /** Why the tried shape cannot be saved: { text, move } (move: it can be with the piece somewhere else), or null. */
  configProblem(edit = this.config) {
    const { piece, choices, occupied } = edit, v = piece.object.userData.variant, name = piece.name;
    if (!v || choices[v.surface] === undefined) return null;
    const saved = this.savedChoice(piece, v.surface);
    if (occupied) return { text: `Plocka undan det som ligger på ${name} först.`, move: false };
    const blocker = v.obstruction?.(choices[v.surface], saved);
    if (blocker) return { text: `${blocker.name[0].toUpperCase()}${blocker.name.slice(1)} är i vägen. Flytta ${name} dit den får plats.`, move: true };
    if (!this.fits(piece, piece.object.userData.footprint)) return { text: `${name[0].toUpperCase()}${name.slice(1)} får inte plats här. Flytta den dit den får plats.`, move: true };
    return null;
  }
  /** What the tried shape comes to stand in: allowed, as when moving, but said. */
  configNote({ piece, choices } = this.config) {
    const v = piece.object.userData.variant;
    if (!v || choices[v.surface] === undefined) return '';
    const inWay = this.pieces.filter((p) => p !== piece && p.level === piece.level && !p.picture && p.item.type !== 'rug' && shown(p.object) && p.object.userData.footprint?.length
      && overlaps(piece.object, piece.object.userData.footprint, p.object, p.object.userData.footprint)).map((p) => p.name);
    return inWay.length ? `Står nu i samma plats som ${new Intl.ListFormat('sv').format(inWay)}. Flytta det ena efteråt.` : '';
  }
  configPatch(edit) {
    const { variant, materialSurfaces } = edit.piece.object.userData, there = new Set([variant?.surface, ...(materialSurfaces ?? []).map((s) => s.id)]);
    return Object.entries(edit.choices).filter(([surface]) => there.has(surface)).map(([surface, choice]) => ({ id: edit.piece.id, surface, choice, base: edit.base[surface] ?? this.state.materials?.[edit.piece.id]?.[surface]?.revision ?? 0 }));
  }
  configSavable() {
    if (!this.url || this.materialVersion === MATERIAL_VERSION) return true;
    this.say('Valen kan inte sparas nu. Kontrollera anslutningen och försök igen.'); return false;
  }
  async confirmConfig() {
    const edit = this.config;
    if (!edit || this.saving) return false;
    const problem = this.configProblem(edit), materials = this.configPatch(edit), note = this.configNote(edit);
    if (problem) { this.say(problem.text); return false; }
    if (!materials.length) { this.cancel(); this.say('Inget ändrades.'); return true; }
    if (!this.configSavable()) return false;
    this.saving = true;
    try {
      const next = await this.write([], { materials });
      if (this.url && next.materialVersion !== MATERIAL_VERSION) throw Error('Servern stöder inte valet ännu. Försök igen senare.');
      this.saving = false; this.pending = null; this.cancel(); this.apply(next); // (put back first: apply() then carries out the whole change)
      this.say(`Valen för ${edit.piece.name} är sparade ${this.url ? 'och delas med alla' : 'lokalt'}.${note && ' ' + note}`); return true;
    } catch (e) { this.saving = false; this.cancel(); this.say(e.message || 'Kunde inte spara.'); await this.sync(); return false; }
  }
  /** The tried shape does not fit here: move the piece with it, both saved when it is put down. */
  moveConfigured() {
    const edit = this.config;
    if (!edit || this.saving || edit.piece.materialOnly || !this.configSavable()) return false;
    this.config = null;
    if (!this.begin(edit.piece)) { this.config = edit; this.cancel(); return false; }
    this.selected.config = edit; this.say(`Sikta där ${edit.piece.name} ska stå och placera.`); return true;
  }
  applyMaterialSurface(surface, choice) {
    const support = surface.affectsSupport ? this.snapshotRugSupport() : null;
    surface.apply(choice);
    const changes = this.reconcileRugSupport(support);
    if (changes.length) { if (this.overlay) this.overlay.recompute(); else this.refresh(); this.changed?.(changes); }
  }
  async restoreAll(expectedRevision = this.state.revision) {
    if (!this.enabled || this.saving || this.busy()) return false;
    this.cancel();
    if (this.pieces.some(p => this.deskOccupied(p))) return false;
    if (this.state.revision !== expectedRevision) { this.say('Möbleringen ändrades medan frågan var öppen. Öppna återställningen igen.'); return false; }
    const moves = this.pieces.map(p => ({ id: p.id, base: p.revision, ...(p.copyOf ? { ...poseOf(standing(p)), stored: true } : { ...poseOf(p.home), ...(p.item.stored ? { stored: true } : {}) }) })); // (copies go to Förrådet)
    this.saving = true;
    try {
      const next = await this.write(moves, { resetAll: true, expectedRevision, ...this.variantResets(this.pieces) });
      this.saving = false; this.pending = null; this.apply(next);
      this.say(this.url ? 'All möblering är återställd för alla besökare.' : 'All möblering är återställd lokalt.'); return true;
    } catch (e) {
      this.saving = false; this.cancel(); this.say(e.message); await this.sync(); return false;
    }
  }
  /** #1569: a piece with switchable shapes (Olof's desk): its stored choice for one layout write. */
  variantPatch(p, choice) {
    const v = p.object.userData.variant;
    return { id: p.id, surface: v.surface, choice, base: this.state.materials?.[p.id]?.[v.surface]?.revision ?? 0 };
  }
  /** Restoring returns a reshaped piece to its default shape in the same write; nothing extra while none is stored. */
  variantResets(pieces) {
    const materials = pieces.filter(p => !p.copyOf && p.object.userData.variant && (this.state.materials?.[p.id]?.[p.object.userData.variant.surface]?.choice ?? 'original') !== 'original')
      .map(p => this.variantPatch(p, 'original'));
    return materials.length ? { materials } : {};
  }
  /** Do footprint rectangles `rects` stay clear of the walls with the piece where it stands now? */
  fits(piece, rects, matrix = piece.object.matrixWorld) {
    const walls = this.world.levels[piece.level].wallSegments;
    return rects.every((r) => {
      const poly = [[r.x0,r.z0],[r.x1,r.z0],[r.x1,r.z1],[r.x0,r.z1]].map(([x,z]) => { const v = new V(x,0,z).applyMatrix4(matrix); return [v.x,v.z]; });
      return !walls.some((wall) => inPoly(poly, wall[0], wall[1]) || poly.some((p,i) => crosses(...p, ...poly[(i+1)%4], wall)));
    });
  }
  /** Save another shape for the piece where it stands. */
  async setShape(piece, choice) {
    if (!this.beginConfig(piece)) return false;
    if (!this.configure('variant', choice)) { this.cancel(); return false; }
    if (await this.confirmConfig()) return true;
    if (this.config) { const why = this.message; this.cancel(); this.say(why); }
    return false;
  }
  async confirm(extra = {}) {
    if (!this.selected || !this.valid || this.saving) return false;
    const selection = this.selected, delta = this.candidate.clone().multiply(selection.original.clone().invert());
    const moves = selection.group.map((p) => ({ id: p.id, base: selection.base[p.id], ...poseOf(p === selection.piece ? this.candidate : delta.clone().multiply(standing(p))) }));
    this.saving = true;
    try {
      if (selection.config) extra = { ...extra, materials: [...(extra.materials ?? []), ...this.configPatch(selection.config)] };
      const { piece, copy } = selection;
      const made = () => ({ ...extra, materials: [...(extra.materials ?? []), ...copy.map((c) => ({ id: piece.id, ...c, base: 0 }))] });
      let next;
      try { next = await this.write(moves, copy?.length ? made() : extra); } catch (e) {
        const there = copy && this.pending?.pieces; // somebody else's copy got the number meanwhile: take the next one
        if (!there?.[piece.id]) throw e;
        this.byId.delete(piece.id); this.copies.rename(piece, moves[0].id = copyId(nextCopy(Object.keys(there)), piece.copyOf.id)); this.byId.set(piece.id, piece);
        next = await this.write(moves, copy.length ? made() : extra);
      }
      selection.kept = true;
      if (selection.piece.holdable?.placed) selection.piece.holdable.placed = false; // put down for the moment: now it stands where it was moved
      this.saving = false; this.pending = null; this.cancel(); this.confirming = true; try { this.apply(next); } finally { this.confirming = false; } this.say(this.url ? 'Möbleringen är sparad och delas med alla.' : 'Möbleringen är sparad lokalt.'); return true;
    } catch (e) {
      this.saving = false; this.cancel(); this.say(e.message || 'Kunde inte spara flytten.'); await this.sync(); return false;
    }
  }
  // --- Förrådet (#3481): pieces put away. In the shared layout they are ordinary entries with `stored: true` and the pose
  // where they last stood, so an older page simply still shows them. Away = hidden like what the Christmas tree hides
  // (`seasonHidden`): no collision, no target, no light, no support.
  /** What is in Förrådet, the last one put there first. A Christmas tree out of season is not listed. */
  storedPieces() {
    return this.pieces.filter((p) => p.stored && !(p === this.overlay?.tree && !this.overlay.active)).sort((a, b) => b.revision - a.revision || a.name.localeCompare(b.name, 'sv'));
  }
  setAway(p, away) {
    if (away && p.holdable?.held) p.holdable.putBack();
    const there = !away && (p !== this.overlay?.tree || this.overlay.active !== false);
    p.object.visible = there;
    if (there) delete p.object.userData.seasonHidden; else p.object.userData.seasonHidden = true;
    p.lifted?.(away);
    p.pendant?.setAway?.(away); // a ceiling lamp's light goes with it
  }
  /** Put a piece away, with the pieces standing on it. Loose things on it land on what is under them. */
  async store(piece = this.selected?.piece ?? this.target?.piece) {
    if (!this.enabled || !piece || piece.materialOnly || piece.stored || this.saving || this.busy()) return false;
    this.cancel();
    if (!shown(piece.object)) return false;
    this.scene.updateMatrixWorld(true);
    if (this.deskOccupied(piece)) return false;
    const group = this.groupFor(piece), moves = group.map((p) => ({ id: p.id, base: p.revision, ...poseOf(standing(p)), stored: true }));
    this.saving = true;
    try {
      const next = await this.write(moves);
      if (!moves.every((m) => next.pieces[m.id]?.stored)) throw Error('Servern stöder inte Förrådet ännu. Försök igen senare.');
      this.saving = false; this.pending = null; this.apply(next);
      this.say(`${piece.name[0].toUpperCase()}${piece.name.slice(1)}${group.length > 1 ? ` och ${group.length - 1} till` : ''} ligger nu i Förrådet.`); return true;
    } catch (e) { this.saving = false; this.cancel(); this.say(e.message || 'Kunde inte spara.'); await this.sync(); return false; }
  }
  /** Take a piece out: it is in hand with the same rules as a move. Cancelled, it stays in Förrådet. */
  take(piece) {
    if (!piece?.stored || !this.begin(piece, true)) return false;
    if (piece.copyOf && !this.copyFits(piece, this.player.level, this.player.pos.toArray())) { // a copy can go anywhere: built for where one is
      const { level } = this.player, { x, z } = this.player.pos, { id, revision, copyOf } = piece; this.cancel();
      if (this.byId.get(id) !== piece || !piece.stored) return false; // (somebody else was there meanwhile)
      if (this.copies.roomAt(copyOf, level, [x, 0, z]) === null) { this.say('Ställ dig i rummet där lampan ska hänga.'); return false; }
      this.dropCopy(piece); piece = this.addCopy(copyOf, id, level, [x, LEVELS[level].floor, z]); piece.revision = revision;
      this.showConfig({ piece, choices: {} }); this.copies.detail()?.refresh();
      if (!this.begin(piece, true)) return false;
    }
    this.say(piece.level === this.player.level || crossesLevels(piece) || roams(piece) ? `Sikta där ${piece.name} ska stå och placera.` : `Gå till våningen där ${piece.name} hör hemma (${LEVELS[piece.level].name}) och placera.`);
    return true;
  }
  /** #3578: the glasses and bottles of `p`, which is put away: when one of them would land on a cabinet with glass doors, all of them stand on the
   *  shelves behind the glass instead. thing → its new world pose. */
  showcase(p, under) {
    const out = new Map(), mine = (this.belongs.get(p) ?? []).filter((h) => (h.kind === 'glass' || h.drink) && h.size && !(h.piece?.revision > 0));
    if (!mine.length) return out;
    const shelves = this.world.furniture.surfaces.filter((s) => s.userData.showcase), of = (q) => shelves.filter((s) => within(s, q.object)).map((s) => s.userData.showcase);
    const q = this.pieces.find((q) => q !== p && !q.stored && !q.holdable && q.level === p.level && shown(q.object) && of(q).length
      && mine.some((h) => { const at = h.home.pos, y = under(at, at.y); return this.supports(q).some((s) => Math.abs(s.max.y - y) < 1e-4 && at.x >= s.min.x && at.x <= s.max.x && at.z >= s.min.z && at.z <= s.max.z); }));
    if (!q) return out;
    const sized = mine.map(({ size: s, drink }) => ({ wide: Math.max(s.x, s.z), high: s.y, bottle: !!drink }));
    const turn = new Q().setFromRotationMatrix(q.object.matrixWorld).multiply(new Q().setFromRotationMatrix(p.object.matrixWorld).invert());
    showcasePlaces(of(q), sized).forEach((at, i) => { if (at) out.set(mine[i], new M().compose(new V(at.x, at.y + 0.001, at.z).applyMatrix4(q.object.matrixWorld), turn.clone().multiply(new Q().setFromEuler(mine[i].home.rot)), new V(1, 1, 1))); });
    return out;
  }
  /** Loose things on a piece being put away: straight down on the nearest surface under them, else the floor. */
  dropLoose(p, loose) {
    const surfaces = this.pieces.filter((q) => !q.stored && !q.holdable && q.level === p.level && shown(q.object)).flatMap((q) => this.supports(q));
    const under = (c, y) => Math.max(LEVELS[p.level].floor + rugLift(p.level, c.x, c.z), ...surfaces.filter((s) => c.x >= s.min.x && c.x <= s.max.x && c.z >= s.min.z && c.z <= s.max.z && s.max.y < y + REARRANGE.supportGap).map((s) => s.max.y));
    const restoring = this.restoringWorldItems; this.restoringWorldItems = false; // a restored thing on a table that is gone falls too
    p.dropped = new Map(); // thing → its place on the piece, for when that comes back
    const inverse = p.object.matrixWorld.clone().invert(), cased = this.showcase(p, under), moved = (h, delta, from) => { p.dropped.set(h, inverse.clone().multiply(from)); return delta; };
    for (const h of loose) {
      const b = physicalBounds(h.model), c = b.getCenter(new V());
      if (b.isEmpty()) continue;
      const dy = under(c, b.min.y) + 0.001 - b.min.y, from = h.model.matrixWorld.clone(), to = !h.placed && cased.get(h);
      if (to) this.carry(h, moved(h, to.clone().multiply(from.clone().invert()), from));
      else if (dy < 0) this.carry(h, moved(h, new M().makeTranslation(0, dy, 0), from));
    }
    for (const h of this.belongs.get(p) ?? []) if ((!loose.includes(h) || h.placed) && !(h.piece?.revision > 0)) { // its place there, while it is somewhere else (#3491)
      const at = h.home.pos, dy = under(at, at.y) + 0.001 - at.y, from = homeOf(h), to = cased.get(h);
      if (to) this.carryHome(h, moved(h, to.clone().multiply(from.clone().invert()), from));
      else if (dy < 0) this.carryHome(h, moved(h, new M().makeTranslation(0, dy, 0), from)); else p.dropped.delete(h);
    }
    this.restoringWorldItems = restoring;
  }
  carry(h, delta) {
    if (this.restoringWorldItems && h.lifeItem) return; // already-restored world coordinates are not a new furniture move
    this.marks.invalidate(h.model);
    const before = h.model.matrixWorld.clone(), after = delta.clone().multiply(before), pose = poseOf(after);
    if (h.item) {
      const yaw = new THREE.Euler().setFromQuaternion(new Q(...pose.quat), 'YXZ').y;
      this.life.items.move(h.item, { ...h.item.place, pos: pose.pos, yaw });
    } else {
      worldPose(h.model, after);
      for (const key of ['lastAt', 'placedAt']) if (h[key]?.isVector3) h[key].applyMatrix4(delta);
      if (!h.placed && !h.homeParent && h.home?.pos) this.carryHome(h, delta);
      if (this.confirming && h.placed) this.onCarried?.(h);
    }
  }
  /** The place a thing goes back to, without the thing. */
  carryHome(h, delta) {
    h.home.pos.applyMatrix4(delta);
    const dq = new Q().setFromRotationMatrix(delta); h.home.rot?.setFromQuaternion(dq.multiply(new Q().setFromEuler(h.home.rot)));
    if (h.holder) { h.holder.updateWorldMatrix(true, false); worldPose(h.holder, delta.clone().multiply(h.holder.matrixWorld)); }
  }
  rugFor(piece, matrix = piece.object.matrixWorld) {
    const points = [];
    for (const r of piece.object.userData.footprint ?? []) for (const [x, z] of [[r.x0,r.z0],[r.x1,r.z0],[r.x1,r.z1],[r.x0,r.z1]]) {
      const p = new V(x, 0, z).applyMatrix4(matrix); points.push([p.x, p.z]);
    }
    if (!points.length) points.push([matrix.elements[12], matrix.elements[14]]);
    return rugSupport(piece.level, points); // the original 2cm headboard/wall slack is preserved
  }
  // Used for actual rug moves; a height-changing material can use the same before/after boundary.
  snapshotRugSupport() {
    this.scene.updateMatrixWorld(true);
    const pieces = new Map(), supported = new Set();
    for (const p of this.pieces) {
      if (p.picture || p.item.type === 'rug' || !shown(p.object)) continue;
      const at = standing(p), lift = this.rugFor(p, at), floor = LEVELS[p.level].floor;
      if (Math.abs(at.elements[13] - floor - p.floorRest - lift) < REARRANGE.supportGap) pieces.set(p, lift);
      for (const h of this.looseOn(p)) supported.add(h);
    }
    const loose = [];
    for (const h of this.carryables()) {
      if (!h.model || h.held || h.broken || h.piece?.inPlace || !shown(h.model) || supported.has(h) || (h.item && h.item.place.at !== 'world')) continue;
      const b = physicalBounds(h.model), at = h.model.getWorldPosition(new V());
      const level = LEVELS.findIndex((l,i) => Math.abs(b.min.y-l.floor-rugLift(i,at.x,at.z)) < REARRANGE.supportGap);
      if (level < 0) continue;
      const lift = rugLift(level, at.x, at.z);
      loose.push({ h, level, lift, rest: at.y - b.min.y, gap: h.placed || h.item ? 0.001 : Math.max(0, b.min.y - LEVELS[level].floor - lift) });
    }
    return { pieces, loose };
  }
  placePiece(p, matrix) {
    const delta = matrix.clone().multiply(p.object.matrixWorld.clone().invert());
    const rest = p.object.userData.interact;
    for (const spot of rest?.spots ?? []) { spot.pos.applyMatrix4(delta); spot.aimPos?.applyMatrix4(delta); spot.yaw += new THREE.Euler().setFromRotationMatrix(delta, 'YXZ').y; }
    this.marks.invalidate(p.object);
    for (const spec of this.world.lamps) if (within(spec.object, p.object)) {
      for (const lamp of spec.lamp?.room.lamps ?? []) { lamp.pos.applyMatrix4(delta); lamp.axis?.transformDirection(delta); delete lamp.roomName; }
    }
    if (p.holdable) p.settle(matrix); else worldPose(p.object, matrix);
    p.placed?.(); // a pendant's cords and light (#1106)
    return { p, matrix, delta };
  }
  reconcileRugSupport(snapshot, moved = new Set()) {
    if (!snapshot) return [];
    const changes = [], handled = new Set(), carried = new Set();
    for (const p of moved) if (!p.picture && p.item.type !== 'rug' && !snapshot.pieces.has(p)) snapshot.pieces.set(p, 0);
    const candidates = [...snapshot.pieces].sort(([a], [b]) => standing(a).elements[13] - standing(b).elements[13]);
    for (const [p, oldLift] of candidates) {
      if (handled.has(p) || !shown(p.object)) continue;
      const lift = this.rugFor(p, standing(p)), y = standing(p).elements[13], floor = LEVELS[p.level].floor;
      if (Math.abs(y - floor - p.floorRest - lift) > REARRANGE.supportGap + Math.max(lift, oldLift)) continue; // now on a table, not the floor
      if (!moved.has(p) && Math.abs(lift - oldLift) < 1e-7) continue;
      const dy = floor + p.floorRest + lift - y;
      if (Math.abs(dy) < 1e-7) continue;
      const group = this.groupFor(p).filter(piece => piece.item.type !== 'rug' && !piece.picture), delta = new M().makeTranslation(0, dy, 0);
      const loose = [...new Set(group.flatMap(piece => this.looseOn(piece, (q) => group.includes(q))))];
      const surfaces = [];
      for (const piece of group) {
        let matrix = delta.clone().multiply(standing(piece));
        if (piece !== p && piece.inPlace !== false) {
          const support = this.closestSupport(piece.object, surfaces);
          if (support) { matrix = piece.object.matrixWorld.clone(); matrix.elements[13] = support.max.y + piece.floorRest; }
        }
        changes.push(this.placePiece(piece, matrix)); handled.add(piece);
        surfaces.push(...this.supports(piece));
      }
      for (const h of loose) if (!carried.has(h)) {
        const support = this.closestSupport(h.model, surfaces);
        if (support) {
          const b = physicalBounds(h.model), gap = h.placed || h.item ? 0.001 : Math.max(0, b.min.y - support.max.y + dy); // (`support` already stands dy off: #3491)
          this.carry(h, new M().makeTranslation(0, support.max.y + gap - b.min.y, 0));
        } else this.carry(h, delta);
        carried.add(h);
      }
    }
    for (const { h, level, lift: oldLift, rest, gap } of snapshot.loose) {
      if (carried.has(h) || h.held || !shown(h.model)) continue;
      const at = h.model.getWorldPosition(new V()), lift = rugLift(level, at.x, at.z);
      if (Math.abs(lift - oldLift) < 1e-7) continue;
      const dy = LEVELS[level].floor + lift + rest + gap - at.y;
      if (Math.abs(dy) > 1e-7) this.carry(h, new M().makeTranslation(0, dy, 0));
    }
    return changes;
  }
  apply(state, { restore = false } = {}) {
    state = migrateLayout(state);
    if (!state || !Number.isInteger(state.revision) || !state.pieces || typeof state.pieces !== 'object') return;
    if (state.revision < this.state.revision) return;
    if (this.selected || this.config || this.saving) { this.pending = state; this.pendingRestore = restore || this.pendingRestore; return; }
    const previousRestore = this.restoringWorldItems;
    this.restoringWorldItems = restore;
    try {
    this.scene.updateMatrixWorld(true);
    // a piece whose default spot moved gets a new id (furniture.js: from its x/z): an entry under its old id carries over
    // when it was confirmed somewhere else, and is dropped when it still holds the old default (a full reset writes every
    // home pose) so the new default applies
    // `olds` = every earlier default [x, z] of the piece (#1298: the String shelf had two); stale entries under any old id go, the first one
    // confirmed away from all the old defaults carries over to the current id
    const carryOld = (type, ...olds) => {
      const piece = this.pieces.find((p) => p.item.type === type);
      if (!piece || state.pieces[piece.id]) return;
      const oldIds = Object.keys(state.pieces).filter((k) => k.startsWith(`f-${type}-`));
      let carry = null;
      for (const oldId of oldIds) {
        const entry = state.pieces[oldId];
        delete state.pieces[oldId];
        const moved = olds.every(([x, z]) => Math.hypot(entry.pos?.[0] - x, entry.pos?.[2] - z) > 0.05);
        if (moved && !carry) carry = entry;
      }
      if (carry) state.pieces[piece.id] = carry;
    };
    carryOld('stringshelf', [2.152, 4.55], [2.152, 4.16]); // #1298: from under the clock (#1272, #1291) to the old kitchen shelf's wall
    carryOld('xmastree', [1.08, 11.5]); // #591: from the palm corner (#571) to the armchair corner
    // #571: what the Christmas tree hides is shown again while poses change (a hidden piece moved elsewhere takes the
    // things on it along); the layer re-judges the overlap afterwards
    const gone = this.syncCopies(state);
    const fresh = (p) => Number.isInteger(state.pieces[p.id]?.revision) && state.pieces[p.id].revision > p.revision;
    const revealed = !!this.overlay && this.pieces.some(fresh) && this.overlay.reveal();
    const materialChanged = this.pieces.some(p => (p.object.userData.materialSurfaces ?? []).some(s => s.choice !== (state.materials?.[p.id]?.[s.id]?.choice ?? 'original')));
    const shapeChanged = this.pieces.some(p => { const v = p.object.userData.variant; return v && v.choice !== this.savedChoice(p, v.surface, state); });
    const support = this.pieces.some(fresh) || materialChanged || shapeChanged ? this.snapshotRugSupport() : null;
    const changes = [];
    for (const p of this.pieces) {
      const next = state.pieces[p.id];
      if (!next || !Number.isInteger(next.revision) || next.revision <= p.revision || !Array.isArray(next.pos) || next.pos.length !== 3 || !next.pos.every(Number.isFinite) || !Array.isArray(next.quat) || next.quat.length !== 4 || !next.quat.every(Number.isFinite)) continue;
      const matrix = matrixOf(next), delta = matrix.clone().multiply(standing(p).invert());
      // out of Förrådet: only what belongs on it and was never touched comes along, to its place on it
      const back = p.stored ? [...(p.dropped ?? [])].filter(([h]) => !h.placed && !h.held && !h.broken && !h.item && !isStowed(h)) : [];
      changes.push({ p, next, matrix, delta, back, loose: p.stored ? back.map(([h]) => h) : this.looseOn(p, (q) => !!state.pieces[q.id]) });
    }
    const carried = new Set();
    const away = [];
    for (const { p, next, matrix, delta, loose, back } of changes) {
      const fallen = p.dropped;
      for (const [h, at] of back) if (!carried.has(h)) { this.carry(h, matrix.clone().multiply(at).multiply(h.model.matrixWorld.clone().invert())); carried.add(h); }
      if (p.stored && !next.stored) {
        p.dropped = null; this.setAway(p, false);
        for (const q of this.pieces) for (const [h] of back) q.dropped?.delete(h); // (back where it belongs: a piece it had fallen on does not take it along later)
      }
      const apart = (this.belongs.get(p) ?? []).filter((h) => !loose.includes(h) && !carried.has(h) && !state.pieces[h.piece?.id]); // (in a hand, put down elsewhere, shot to pieces)
      for (const h of loose) if (!carried.has(h)) { this.carry(h, delta); if (h.placed && this.belongs.get(p)?.includes(h)) this.carryHome(h, delta); carried.add(h); }
      for (const h of apart) this.carryHome(h, fallen?.has(h) ? matrix.clone().multiply(fallen.get(h)).multiply(homeOf(h).invert()) : delta);
      this.placePiece(p, matrix); p.revision = next.revision;
      if (next.stored && !p.stored) away.push([p, loose]);
      p.stored = next.stored === true;
      if (crossesLevels(p) || roams(p)) {
        const level = levelAt(next.pos[1] + (roams(p) ? 0.1 : 0)); // (its origin is on the floor)
        if (level >= 0) { p.level = level; p.object.userData.level = level; if (p.object.userData.interact) p.object.userData.interact.level = level; }
      }
      if (p.item.type === 'rug') { p.item.x = next.pos[0]; p.item.z = next.pos[2]; p.item.rot = THREE.MathUtils.radToDeg(new THREE.Euler().setFromQuaternion(new Q(...next.quat), 'YXZ').y) - 180; }
    }
    if (away.length) { this.scene.updateMatrixWorld(true); const fallen = new Set(); for (const [p, loose] of away) { this.dropLoose(p, loose.filter((h) => !fallen.has(h))); for (const h of loose) fallen.add(h); } }
    for (const [p] of away) this.setAway(p, true);
    // Older clients placed the TV partly inside the bench. All clients repair that old pose
    // on load; the next confirmed move writes the corrected pose through the usual revision check.
    for (const p of this.pieces.filter(mountOf)) {
      const gap = this.wallBehind(p.level, p.object.matrixWorld), hung = this.hangs(p, p.object.matrixWorld, gap);
      if (mountOf(p).set(hung, gap)) { this.marks.list = null; this.marks.invalidate(p.object); }
      if (hung) continue;
      this.lowerOldTv(p);
      const b = physicalBounds(p.object), at = new V().setFromMatrixPosition(p.object.matrixWorld);
      for (const bench of this.pieces.filter(b => b.item.type === 'byas' && b.level === p.level)) {
        const bottom = new V().setFromMatrixPosition(bench.object.matrixWorld).y;
        const top = this.supports(bench).find(s => at.x >= s.min.x && at.x <= s.max.x && at.z >= s.min.z && at.z <= s.max.z);
        if (top && b.min.y >= bottom - .01 && b.min.y < top.max.y - .001) {
          const matrix = p.object.matrixWorld.clone(); matrix.elements[13] += top.max.y - b.min.y;
          worldPose(p.object, matrix); this.marks.invalidate(p.object); break;
        }
      }
    }
    // #1569: a piece's stored shape (missing = its default); its footprint changes, so collision is rebuilt below
    for (const p of this.pieces) {
      const v = p.object.userData.variant, choice = v && this.savedChoice(p, v.surface, state), loose = v && v.choice !== choice ? this.looseOn(p) : [];
      if (!v?.apply(choice)) continue;
      this.marks.invalidate(p.object); this.shadows?.userData.reshape(p.object, p.object.userData.footprint);
      p.object.updateMatrixWorld(true);
      const tops = this.supports(p), falls = loose.filter((h) => !this.closestSupport(h.model, tops)); // (#3484: the chaise is on the other side now)
      if (falls.length) this.dropLoose(p, falls);
      changes.push({ p, matrix: p.object.matrixWorld.clone(), delta: new M() });
    }
    // A restored bunk exposes its original linen choices again in this same update.
    for (const p of this.materialPieces) for (const surface of p.object.userData.materialSurfaces ?? []) {
      surface.apply(state.materials?.[p.id]?.[surface.id]?.choice ?? 'original');
    }
    changes.push(...this.reconcileRugSupport(support, new Set(changes.map(c => c.p))));
    this.state = state;
    try { localStorage.setItem(CACHE, JSON.stringify(state)); } catch {}
    if (this.overlay && (revealed || changes.length || gone.length)) this.overlay.recompute(); // (+ refresh)
    else if (changes.length || gone.length) this.refresh();
    if (changes.length || gone.length) this.changed?.([...changes, ...gone]);
    this.initialRemote = false; // only an actually applied valid revision completes initial remote hydration
    } finally { this.restoringWorldItems = previousRestore; }
  }
  /** Before #3529 a wall TV on the floor kept its wall form, with its middle half its height up: now its foot is on the floor. */
  lowerOldTv(p) {
    if (p.item.mount !== 'wall') return;
    const matrix = p.object.matrixWorld.clone(), base = LEVELS[p.level].floor + this.rugFor(p, matrix), { x, y, z } = new V().setFromMatrixPosition(matrix);
    if (Math.abs(y - mountOf(p).half - base) > 0.03) return;
    if (this.pieces.some((q) => q !== p && q.level === p.level && shown(q.object) && this.supports(q).some((s) => Math.abs(s.max.y - y) < REARRANGE.supportGap && x >= s.min.x && x <= s.max.x && z >= s.min.z && z <= s.max.z))) return;
    matrix.elements[13] = base; worldPose(p.object, matrix); this.marks.invalidate(p.object);
  }
  refresh() {
    const f = this.world.furniture;
    for (const a of [...f.segments, ...f.footprints]) a.length = 0;
    f.object.updateMatrixWorld(true);
    for (const obj of f.object.children) {
      const piece = this.pieces.find((p) => p.object === obj); if (!piece || obj.userData.seasonHidden) continue; // (#571: the tree out of season, what it hides)
      for (const r of obj.userData.footprint ?? []) {
        const pts = [[r.x0,r.z0],[r.x1,r.z0],[r.x1,r.z1],[r.x0,r.z1]].map(([x,z]) => { const v = obj.localToWorld(new V(x,0,z)); return [v.x,v.z]; });
        const top = r.solid ? undefined : obj.userData.standTop; // a low seat you can jump up on (#693): its world top y
        if (top !== undefined) pts.top = obj.localToWorld(new V(0, top, 0)).y;
        f.footprints[piece.level].push(pts);
        for (let i=0;i<4;i++) f.segments[piece.level].push(top !== undefined ? [...pts[i],...pts[(i+1)%4],pts.top] : [...pts[i],...pts[(i+1)%4]]);
      }
    }
    for (const surface of f.surfaces) surface.userData.surface = new THREE.Box3().setFromObject(surface).max.y;
    this.world.refreshFurniture();
    for (const p of this.pieces) if (p.stored && p !== this.selected?.piece) p.object.visible = false; // (F's own switch shows every loose thing)
  }
  async sync() {
    if (!this.url || this.pulling || this.saving) return;
    this.pulling = true;
    try { const r = await fetch(this.url + '/furniture', { cache: 'no-store' }); if (r.ok) { const state = await r.json(); this.materialVersion = state.materialVersion ?? 0; this.apply(state, { restore: !!this.initialRemote }); } }
    catch { /* keep cached arrangement; a confirmed move still needs server acceptance */ }
    finally { this.pulling = false; }
  }
}
