// #2897 (part of #2653): the yellow letterbox's hatch and the binoculars in it (src/mailbox.js, src/binoculars.js, #1706/#1747)
// for Unreal. main.js builds them next to the world; this builds them with the same classes and arguments, so the hatch
// hangs where the game hangs it. The fixed body is already in the backdrop (campusfacades.js merges it into the school's
// white trim, the `fond` zone). The hatch (an Openable 'flap', kind 'cabinet') becomes a storage row and the binoculars a
// carry item. Both are loose things of the l1007 zone (as the snowman is one of l1007-uteplats), so the hatch is kept by
// BP_LundenHomeKeep and the binoculars by the hand's save without an interaction copy of another zone.
import * as THREE from 'three';
import { BINOCULARS } from '../../src/config.js';
import { renderedTerrainY } from '../../src/surroundings.js';

export const MAILBOX_ID = 'furn_mailbox_hatch';
export const BINOCULARS_ID = 'furn_binoculars';

export async function exportMailbox(camera) {
  const { buildMailbox, mailboxGround } = await import('../../src/mailbox.js');
  const root = new THREE.Group();
  const { group, lid, binoculars } = buildMailbox(root, camera, mailboxGround(renderedTerrainY));
  binoculars.model.visible = true; // (the web hides them while the hatch is shut; here the shut box hides them)
  return { root, group, lid, binoculars };
}

/** interaction.binoculars: the scope's numbers (src/config.js BINOCULARS) and texts, for the zoom in the hand. */
export function binocularsRow() {
  const { zooms, zoomStart, hint, baseFov, sensitivity, mask } = BINOCULARS;
  return { id: BINOCULARS_ID, hatch: MAILBOX_ID, zooms, zoomStart, hint, baseFov, sensitivity, mask,
    prompt: { raise: 'Högerklick: kika', lower: 'Högerklick: sänk kikaren' },
    source: 'src/binoculars.js, src/mailbox.js, src/main.js (wheel, prompt), src/config.js BINOCULARS, MAILBOX' };
}
