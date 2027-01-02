// #3516: models are made and improved in Realism Foundry 3D, never here (AGENTS.md "Improve models in Foundry, never here").
//   node --test tools/foundry-only.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync } from 'node:fs';

const root = new URL('../', import.meta.url), read = (p) => readFileSync(new URL(p, root));
const RULE = 'Read AGENTS.md "Improve models in Foundry, never here".';

// Files that may use Foundry's code, and why. A file belongs here when it chooses, places, moves, lights or exports the
// shared model. One that changes its shape, fit, material or detail does that work in Foundry instead. Where that is still
// done here, the reason names the issue that moves it; never add to that part.
const USERS = {
  'src/pasture.js': 'paddock positions, regrowth clock, old saves and six-bit room packets for the shared grass length map',
  'src/voiceplay.js': 'play recorded lines through the game audio bus',
  'src/avatarvoice.js': 'the saved voice recipe and the choice of a Swedish recording',
  'src/avatarbuild.js': 'the figure code\'s height and build as body-shape options',
  'src/avatarfootik.js': 'the ground under the game\'s feet for foot-contact',
  'src/avatarhaircut.js': 'the chosen hairstyle, colours and length on the game\'s own head, and the room in its hats',
  'src/avatarhuman.js': 'the game\'s pose, light and fading on the shared person',
  'src/avatarhumanlook.js': 'a player\'s look as Foundry\'s options, and what the release lacks',
  'src/avataroutwear.js': 'the chosen colour of the outer layer, as a number',
  'src/avatarwear.js': 'the cloth colours as numbers, and the nearest of the look\'s own',
  'src/avatarwhiskers.js': 'the chosen beard, brows and colours, and where the game\'s own head has its eyes and mouth',
  'src/birdmodel.js': 'Foundry\'s birds as two poses a flock is drawn between',
  'src/bestiarymodels.js': 'the duck on its card in the binder',
  'src/bikemodel.js': 'the bicycle\'s options, origin, levels of detail and how each place draws it',
  'src/butterflymodel.js': 'which species the cats chase, its size and beat, the spell\'s grey ones and the painted mark',
  'src/catfigure.js': 'which of Foundry\'s cats each breed and coat is, and what the game\'s cat does as the model\'s own movements',
  'src/duckfigure.js': 'what the game\'s ducks do as the model\'s own movements',
  'src/hedgehogs.js': 'the hedgehog made a little at a time, which of its movements when, its place and light, the worm in its mouth',
  'src/sandpitmodels.js': 'the sandbox\'s toys and the worm as things to hold and put down, and the turned turf',
  'tools/foundry-sandpit-entry.js': 'what the sandbox\'s bundle exports',
  'src/ducks.js': 'the drake and the hen made a little at a time, their place and light',
  'src/nerfmodels.js': 'the toy board\'s blasters, gear and sabre hilt: our colours, which way they point and where the grip is',
  'src/musselmodel.js': 'the blue species, its two poses and the length a mussel is scaled by',
  'src/ponymodel.js': 'which coat and rug each of our ponies has, its calm movements, and the wind and flies on the shared coat',
  'src/sharkfigure.js': 'the shark\'s forms in the game\'s frame, one draw each',
  'src/riverfishmodel.js': 'which of Foundry\'s fish each species is, the instances in the river and the dark water over them',
  'src/scooters.js': 'the e-scooter\'s options and origin, its places, riding and tuning, and the screwdriver',
  'src/bottles.js': 'the home\'s bottles: sizes, colours, labels and places (stretching them moves to Foundry: #3520)',
  'src/contents.js': 'the hall wardrobe\'s coats: cuts, colours, sizes and places',
  'src/cups.js': 'the home\'s cups: colours, coffee and places',
  'src/curtains.js': 'Livia\'s lace curtains: cloth, colour, rail, drawing and daylight',
  'src/furniture.js': 'the home\'s sofa, armchair, bedside chest, bookcase, cabinets, desk, desk chair, TV bench and Walter\'s chest: options, place and what lies in the drawers',
  'src/lights.js': 'the spotlight bar\'s and the lampshade\'s place, colours, aim and light',
  'src/loftmodel.js': 'the loft bed\'s options, bedding state and place',
  'src/piececonfig.js': 'Swedish names for Foundry\'s own options',
  'src/sitetrees.js': 'where each tree stands, its month, wind, fading and which ones are drawn',
  'src/squirrelmodel.js': 'the squirrels\' own colours, winter coat and movements on the shared body',
  'src/stuff.js': 'the home\'s clothes on hangers: cuts, colours, sizes and rods',
  'src/xmastree.js': 'the tree\'s size, lights, season and place',
  'src/treegrow.js': 'one grown tree as the arrays and pictures this site draws, in a worker',
  'tools/build-avatar-heads.mjs': 'the players\' heads from the shared reader and mixing',
  'tools/foundry-parameters.mjs': 'reads the options out of the release',
  'tools/foundry-people-entry.js': 'what the people bundle contains',
  'tools/unreal-engine/avatar-brows.mjs': 'the earlier brows in the export to Unreal, until its figure is Foundry\'s whole person (#3530)',
  'tools/unreal-engine/avatar-hair.mjs': 'export to Unreal',
  'tools/unreal-engine/avatar-person-bake.mjs': 'export to Unreal',
  'tools/unreal-engine/avatar-person-pieces.mjs': 'export to Unreal',
  'tools/unreal-engine/avatar-person.html': 'the export to Unreal beside the web\'s person',
  'tools/unreal-engine/avatar-person.mjs': 'export to Unreal',
  'tools/unreal-engine/avatar-portrait.mjs': 'export to Unreal (how much beard is over each point of the face)',
  'tools/unreal-engine/avatar-whiskers.mjs': 'export to Unreal',
  'tools/unreal-engine/even-glaze.js': 'the mug\'s gloss as one value for Unreal',
  'tools/unreal-engine/export-courtyard-cat.js': 'export to Unreal',
  'tools/unreal-engine/export-digging.js': 'export to Unreal (the textures\' colours read into the vertices, one mesh a thing)',
  'tools/unreal-engine/export-hedgehogs.js': 'export to Unreal (the nose joined to the skin as its second material)',
  'tools/unreal-engine/export-river-ducks.js': 'export to Unreal',
  'tools/unreal-engine/furniture-shapes.mjs': 'export to Unreal',
};

const isTest = (p) => /(^|\/)tests?\/|\.test\.mjs$|test\.mjs$|browser\.cjs$|game\.cjs$/.test(p);
const USES = /['"`][^'"`\n]*(?:realism-foundry-3d\/|\/foundry-[\w-]+\.js)/; // (also a dynamic import's list of names)

test('the synced Foundry files are exactly the release', () => {
  const { files } = JSON.parse(read('src/realism-foundry-3d/foundry.lock.json'));
  const edited = Object.entries(files).filter(([name, hash]) => createHash('sha256').update(read(`src/realism-foundry-3d/${name}`)).digest('hex') !== hash);
  assert.deepEqual(edited.map(([name]) => name), [], `Edited here. ${RULE}`);
  const extra = readdirSync(new URL('src/realism-foundry-3d/', root)).filter((name) => name !== 'foundry.lock.json' && !(name in files));
  assert.deepEqual(extra, [], `Not from the release. ${RULE}`);
});

test('every file that uses Foundry\'s code has a reason', () => {
  const found = ['src', 'tools'].flatMap((dir) => readdirSync(new URL(dir, root), { recursive: true }).map((p) => `${dir}/${p.replaceAll('\\', '/')}`))
    .filter((p) => /\.(m?js|cjs|html)$/.test(p) && !/^src\/(realism-foundry-3d\/|foundry-)|node_modules|^tools\/foundry-only/.test(p) && !isTest(p) && USES.test(read(p).toString()));
  assert.deepEqual(found.filter((p) => !(p in USERS)), [], `New use of Foundry's code without a reason in USERS. ${RULE}`);
  assert.deepEqual(Object.keys(USERS).filter((p) => !found.includes(p)), [], 'No longer uses Foundry: take it off the list.');
});
