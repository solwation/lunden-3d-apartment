import { catEntryId, registry } from '../../src/bestiary.js';
import { BESTIARY_FRAME_LIMIT, CAT_AIM_HEIGHT } from '../../src/bestiaryworld.js';
import { CAT_PHOTO_FRAME } from '../../src/catphoto.js';
import { BESTIARY } from '../../src/config.js';

// #2666: the families whose animals are ported to Unreal. Their modules (imported below with literal paths, so
// sources.mjs counts them as export sources) register the web's cards as a side effect.
export const PORTED_FAMILIES = ['cats', 'ducks', 'squirrels', 'ponies', 'fish', 'insects', 'figures', 'hedgehogs'];

const card = (entry) => ({ id: entry.id, number: entry.no, name: entry.name, variant: entry.variant,
  family: entry.family.label, rarity: entry.rarity?.label ?? '', facts: entry.facts,
  info: { size: entry.info.size ?? '', weight: entry.info.weight ?? '', where: entry.info.where ?? '',
    when: entry.info.when ?? '', likes: entry.info.likes ?? '' } });

export async function exportBestiary(courtyardCat) {
  await Promise.all([import('../../src/cat.js'), import('../../src/ducks.js'), import('../../src/squirrels.js'),
    import('../../src/paddock.js'), import('../../src/riverfish.js'), import('../../src/outdoorcats.js'), import('../../src/marks.js'),
    import('../../src/santa.js'), import('../../src/olof.js'), import('../../src/pingping.js'), import('../../src/hedgehogs.js')]); // #3183: figure:santa, figure:olof; #3383: figure:pingping
  const id = catEntryId(courtyardCat.breed, courtyardCat.coat);
  const kanel = registry.get(id);
  if (!kanel) throw Error(`The courtyard cat has no Web bestiary card: ${id}`);
  const families = new Set(PORTED_FAMILIES);
  const { width, height, radius, minFov, maxFov } = CAT_PHOTO_FRAME;
  return {
    version: 3,
    observeSeconds: BESTIARY.observeEvery,
    maxDistanceCm: BESTIARY.seenDistance * 100,
    frameLimit: BESTIARY_FRAME_LIMIT,
    occlusionChecks: BESTIARY.occlusionChecks,
    // The lift above each animal's origin that src/bestiaryworld.js BestiaryObserver.candidates() looks at (metres there).
    aimCm: { cat: CAT_AIM_HEIGHT * 100, duck: 40, squirrelPerScale: 12, pony: 100, fish: 0, hedgehog: 8 },
    photo: { width, height, radiusCm: radius * 100, minFov, maxFov },
    // #2668: the encounter-photo album (src/bestiarystore.js maxPhotos, src/bestiaryphotos.js BestiaryPhotoQueue).
    album: { maxPhotos: BESTIARY.maxPhotos, globalSeconds: BESTIARY.photoGlobalEvery, queue: BESTIARY.photoQueue,
      perEntrySeconds: BESTIARY.photoEveryMs / 1000 },
    entry: { ...card(kanel), actorTag: `courtyard-cat:${courtyardCat.name}`, actorName: courtyardCat.name, aimCm: CAT_AIM_HEIGHT * 100 },
    // Every web card of a ported family; build_bestiary.py shows those its watch list (the placed animals) can reach.
    cards: registry.list().filter((entry) => families.has(entry.family.id)).map(card),
    source: 'src/bestiaryworld.js BestiaryObserver; src/bestiarymetadata.js registerCats; src/ducks.js, src/squirrels.js, '
      + 'src/paddock.js, src/riverfish.js, src/outdoorcats.js, src/marks.js, src/santa.js, src/olof.js, src/pingping.js, src/hedgehogs.js creature(); src/catphoto.js CAT_PHOTO_FRAME; src/bestiaryphotos.js BestiaryPhotoQueue',
  };
}
