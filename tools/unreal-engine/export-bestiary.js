import { catEntryId, registry } from '../../src/bestiary.js';
import { BESTIARY_FRAME_LIMIT, CAT_AIM_HEIGHT } from '../../src/bestiaryworld.js';
import { CAT_PHOTO_FRAME } from '../../src/catphoto.js';
import { BESTIARY } from '../../src/config.js';

export function exportBestiary(courtyardCat) {
  const id = catEntryId(courtyardCat.breed, courtyardCat.coat);
  const card = registry.get(id);
  if (!card) throw Error(`The courtyard cat has no Web bestiary card: ${id}`);
  const { width, height, radius, minFov, maxFov } = CAT_PHOTO_FRAME;
  return {
    version: 1,
    observeSeconds: BESTIARY.observeEvery,
    maxDistanceCm: BESTIARY.seenDistance * 100,
    frameLimit: BESTIARY_FRAME_LIMIT,
    photo: { width, height, radiusCm: radius * 100, minFov, maxFov },
    entry: { id, actorTag: `courtyard-cat:${courtyardCat.name}`, actorName: courtyardCat.name, aimCm: CAT_AIM_HEIGHT * 100,
      number: card.no, name: card.name, variant: card.variant, family: card.family.label, facts: card.facts, info: card.info },
    source: 'src/bestiaryworld.js outdoorCats; src/bestiarymetadata.js registerCats; src/catphoto.js CAT_PHOTO_FRAME',
  };
}
