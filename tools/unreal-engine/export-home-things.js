import * as THREE from 'three';
import { KITCHEN } from '../../src/config.js';
import { cookRate } from '../../src/cookrules.js';
import { webToUnrealRounded } from './coordinates.mjs';
import { wateringRandom } from './export-watering.js';
import { AIRFRYER_BASKET_ID, FRIES_BAG_ID, airFryerRows, friesRows } from './export-airfryer.js';

// #2857, #2861, #2862, #2907: L1007 things main.js builds next to the world, so the world's own export never sees them: the
// star wands and the unicorn headband on Sovrum 3's east wall, the air fryer and the dishcloth in the kitchen, and the
// food in the cold cabinets that is not part of the kitchen's life stores (export-stored-life.js): the chicken, the beers,
// the fish fingers and the fries. The web's own classes supply their home poses. #2847: the chicken and the beers are the web's Holdables
// (src/chicken.js, src/beercan.js): their models are the nodes and `holdable` hands them to the carry export (#2901: the dishcloth too).
const SEED = 2857;
export const OVEN_TRAY_ID = 'furn_oven_tray'; // #2872
/** #2872: the OvenTray and the Chicken the last export built (export-oven.js reads the tray's spot and the bird's skins). */
export const homeThings = { ovenTray: null, chicken: null, airFryer: null, ovenFries: null, living: null, pingping: null };

/** [{ object, id, type, name, source, seed, holdable? }]: one exported node (with its parts) per thing, in world space. */
export async function exportHomeThings(world) {
  const sceneRandom = Math.random;
  Math.random = wateringRandom(SEED);
  try {
    const [{ Wand, headband }, { AirFryer }, { Cloth }, { Chicken }, { buildFish }, { Fries, FriesBunch }, { BeerShelf }] = await Promise.all(
      [import('../../src/toys.js'), import('../../src/airfryer.js'), import('../../src/cloth.js'), import('../../src/chicken.js'), // (literal paths: sources.mjs follows them)
        import('../../src/fishfingers.js'), import('../../src/fries.js'), import('../../src/beershelf.js')]);
    Math.random = wateringRandom(SEED); // again: the modules load in any order and draw while they do
    const camera = new THREE.PerspectiveCamera(), fridges = world.lids.filter((l) => l.kind === 'fridge');
    const fridge = fridges.find((l) => !l.freezer), freezer = fridges.find((l) => l.freezer);
    if (!fridge || !freezer) throw Error('Missing L1007 fridge or freezer');
    const things = [];
    const add = (id, type, name, source, object, holdable, seed = SEED + things.length) => things.push({ object, id, type, name, source, seed, ...(holdable && { holdable }) });
    // #3063: a wand is the web's Holdable (taken, waved, hung back; the magic is build_nerf.py's): its model is the node, its
    // hook a still node of its own (added last, on its own seed, so the things after keep theirs)
    const hooks = [];
    for (const i of [0, 1, 2]) {
      const wand = new Wand(new THREE.Group(), camera, i, null), hook = new THREE.Group();
      wand.model.updateWorldMatrix(true, true);
      for (const p of wand.holder.children.filter((c) => c.visible && c !== wand.model)) hook.attach(p);
      hooks.push(hook);
      add(`furn_wand_${i}`, 'wand', 'trollstaven', `src/toys.js#Wand; src/config.js#TOYS.wands (${i})`, wand.model, wand);
      things.at(-1).late = true; // (export-scene.js: after the other carry things, so their carry indices stay)
    }
    add('furn_unicorn_headband', 'headband', 'enhörningsdiademet', 'src/toys.js#headband; src/config.js#TOYS.wands.headband', headband());

    const fryer = new AirFryer(KITCHEN.baseTop + KITCHEN.worktop);
    fryer.object.traverse((o) => { if (o.material === fryer.glowMat) o.visible = false; }); // the vents' glow: only while it runs
    // its display is off at home: the mask that keeps the rest of the panel dark (emissiveMap) does not travel, so nor may the glow
    fryer.object.traverse((o) => { if (o.material?.emissiveMap) { o.material = o.material.clone(); o.material.emissive.set(0); o.material.emissiveMap = null; } });
    add('furn_airfryer', 'airfryer', 'airfryern', 'src/airfryer.js; src/config.js#AIRFRYER', fryer.object);
    Math.random = wateringRandom(SEED + 320);
    const fries = new Fries(new THREE.Group(), camera, freezer, fryer);
    homeThings.airFryer = airFryerRows(fryer);
    homeThings.airFryer.fries = friesRows(fries, new FriesBunch(fries));
    homeThings.ovenFries = {
      rate: cookRate('fries', 'oven'),
      // main.js vessels.oven places the same heap around the tray's spot.
      offset: webToUnrealRounded([0, 0.003 - fryer.plateY, -fries.cz]),
      centre: webToUnrealRounded([0, 0.014, 0]),
      texts: { full: 'Det får inte plats mer på ugnsplåten', frozen: 'Pommesen är frysta – sätt in plåten och stäng ugnsluckan',
        onTray: 'Pommesen ligger redan på ugnsplåten', inFryer: 'Pommesen ligger redan i airfryern',
        fish: 'Det ligger redan fiskpinnar på ugnsplåten', chicken: 'Det ligger redan kycklingen på ugnsplåten',
        busy: 'Det ligger redan pommes frites på ugnsplåten' },
      source: 'src/main.js vessels.oven and vesselBusy; src/fries.js pourTargetFor and takeTarget; src/cookrules.js',
    };
    fries.load.removeFromParent(); // the generated oven level instantiates the heap at runtime
    const basket = new THREE.Group();
    basket.position.copy(fryer.basket.getWorldPosition(new THREE.Vector3()));
    basket.updateMatrixWorld(true);
    basket.attach(fryer.basket);
    // #2901: the dishcloth is the web's Holdable (src/cloth.js): taken, put down and back like the chicken; wiping is BP_LundenMess's
    const cloth = new Cloth(new THREE.Group(), camera, world);
    cloth.model.updateWorldMatrix(true, true);
    add('furn_dishcloth', 'dishcloth', 'disktrasan', 'src/cloth.js', cloth.model, cloth);

    const chicken = new Chicken(new THREE.Group(), camera, fridge, null, null);
    chicken.model.updateWorldMatrix(true, true);
    add('furn_fridge_chicken', 'chicken', 'kycklingen', 'src/chicken.js', chicken.model, chicken);
    homeThings.chicken = chicken; // #2872: its skins' colours (export-oven.js)
    add('furn_freezer_fishfingers', 'fishfingers', 'fiskpinnarna', 'src/fishfingers.js#FishPack', buildFish(new THREE.Group(), camera, { lids: [freezer] }).object);
    fries.bag.model.updateWorldMatrix(true, true);
    add(FRIES_BAG_ID, 'fries', fries.bag.name, 'src/fries.js#FriesBag', fries.bag.model, fries.bag);
    things.at(-1).late = true;
    // The web refreshes its beers daily from the cloud; the export takes the repository's default shelf. The shelf hangs on a
    // stand-in with the fridge's pose, so the real fridge keeps its own children.
    const record = await (await fetch(new URL('../../data/beer-shelf-default.json', import.meta.url))).json();
    // (decoded here: beershelfdata.js rejects a record dated after the export page's fixed clock)
    const images = await Promise.all(record.beers.map(async (b) => { const im = new Image(); im.src = b.image; await im.decode(); return im; }));
    const stand = new THREE.Group();
    fridge.object.updateWorldMatrix(true, false);
    fridge.object.matrixWorld.decompose(stand.position, stand.quaternion, stand.scale);
    const shelf = new BeerShelf({ inside: fridge.inside, door: fridge.door, object: stand, t: 1 }, { record, images });
    const { BeerCan } = await import('../../src/beercan.js');
    Math.random = wateringRandom(SEED + 100); // (the cans' own draws stay off the sequence above)
    shelf.packages.forEach((p, i) => {
      const can = new BeerCan(new THREE.Group(), camera, shelf, p, i); // main.js beerCans: the package's object is its model
      stand.updateMatrixWorld(true);
      add(`furn_fridge_beer_${i}`, 'beer', p.beer.name, 'src/beershelf.js; src/beercan.js; data/beer-shelf-default.json', p.object, can);
    });
    // #2872: the oven tray (src/oventray.js OvenTray, #1887) at home on the oven's upper rack: a Holdable, so it is carried,
    // put down and slid back like the chicken. Last, on its own seed: the things above keep their random sequence.
    const oven = world.lids.find((l) => l.kind === 'appliance' && l.name === 'ugnen' && l.rack);
    if (!oven) throw Error('Missing L1007 oven');
    Math.random = wateringRandom(SEED + 200);
    const { OvenTray } = await import('../../src/oventray.js');
    const tray = new OvenTray(new THREE.Group(), camera, oven);
    tray.model.updateWorldMatrix(true, true);
    add(OVEN_TRAY_ID, 'oventray', 'ugnsplåten', 'src/oventray.js; src/config.js#OVEN_TRAY', tray.model, tray);
    homeThings.ovenTray = tray;
    hooks.forEach((hook, i) => add(`furn_wand_hook_${i}`, 'wand-hook', 'kroken', `src/toys.js#Wand parts; src/config.js#TOYS.wands (${i})`, hook, null, SEED + 300 + i));
    add(AIRFRYER_BASKET_ID, 'airfryer-basket', 'korgen i airfryern', 'src/airfryer.js; src/config.js#AIRFRYER.basket', basket, null, SEED + 310);
    // #2341: the living room's glasses and bottles (src/things.js; main.js buildThings(world.things)): BESTÅ's wine, champagne
    // and whisky glasses and whisky bottles, the wine rack's bottles. Holdables of their own; export-drinks.js pours them.
    const { buildThings } = await import('../../src/things.js');
    Math.random = wateringRandom(SEED + 400);
    const loose = world.things.filter((t) => ['glass', 'wine', 'champagne', 'whisky'].includes(t.kind));
    if (!loose.length) throw Error('Missing the living room glasses and bottles');
    homeThings.living = buildThings(new THREE.Group(), camera, loose).map((thing, i) => {
      thing.liquid?.mesh.removeFromParent(); // (empty at home: export-drinks.js bakes the levels)
      thing.model.updateWorldMatrix(true, true);
      const id = `furn_living_${thing.kind}_${i}`;
      add(id, thing.kind === 'glass' ? 'glass' : 'bottle', thing.name, 'src/things.js; src/furniture.js#besta, #winerack', thing.model, thing, SEED + 400 + i);
      things.at(-1).late = true; // (after the other carry things, so their carry indices stay)
      // (thing: its index in world.things, the web's shared room id `t<thing>`: main.js thingShare.register(`t${i}`))
      return { id, kind: thing.kind, name: thing.name, model: thing.model, inner: loose[i].inner, thing: world.things.indexOf(loose[i]) };
    });
    // #3348: Pingping (src/pingping.js, #269) between the pillows of the big bed: a Thing of his own, as main.js builds him
    // (buildThings(world.things)). The bed may have built him before models/pingping.glb came (the stand-in surface), so his
    // model takes the file's meshes first. Last, on its own seed: the things above keep their random sequence.
    const entry = world.things.find((t) => t.kind === 'pingping');
    if (!entry) throw Error('Missing Pingping in the bed');
    const { loadPingpingModel, pingpingModel } = await import('../../src/pingping.js');
    if (!(await loadPingpingModel())?.scene) throw Error('models/pingping.glb did not load');
    const meshes = pingpingModel();
    entry.model.clear();
    for (const part of [...meshes.children]) entry.model.add(part);
    Math.random = wateringRandom(SEED + 500);
    const [pingping] = buildThings(new THREE.Group(), camera, [entry]);
    pingping.model.updateWorldMatrix(true, true);
    add('furn_pingping', 'pingping', pingping.name, 'src/pingping.js; src/furniture.js#bed pingping; src/config.js#PINGPING', pingping.model, pingping, SEED + 500);
    things.at(-1).last = true; // (export-scene.js: after every other carry row, so theirs keep their indices)
    homeThings.pingping = pingping;
    return things;
  } finally {
    Math.random = sceneRandom;
  }
}
