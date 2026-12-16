// #2892 (part of #2651): L1007's dishwasher for Unreal (src/dishwasher.js buildRacks and DishProgramme, src/stores.js the
// racks' stores). The door and the two racks are storage rows (export-interaction-motion.js dishwasherTargets) and the
// racks' slots interaction.carry.stores (export-stored-life.js exportDishwasher), so this writes rows only: the door's and
// the racks' ids, the stores, the programme's seconds, the panel on the door's top band (its pick box, door shut), the LED
// and the red spot on the floor, the types the machine takes and the web's texts.
import { DISHWASHER, ITEMS } from '../../src/config.js';
import { webToUnrealRounded } from './coordinates.mjs';

const at = (v) => webToUnrealRounded(v);

/** lids: world.lids; nodeOf(object): the exported storage id of a front's pivot. */
export function dishwasherRows(lids, nodeOf) {
  const door = lids.find((l) => l.name === 'diskmaskinen' && l.racks);
  if (!door?.panelAt) throw Error('Missing the L1007 dishwasher (buildRacks)');
  const id = (o) => { const n = nodeOf(o.object); if (!n) throw Error(`Missing the exported pivot of ${o.name}`); return n; };
  const P = door.panelAt, out = door.racks[0].normal;
  const safe = Object.entries(ITEMS).filter(([, d]) => d.tags?.includes('dishwasherSafe'));
  return {
    door: id(door), racks: door.racks.map(id), stores: { lower: 'dwLower', upper: 'dwUpper', tray: 'dwTray' },
    seconds: DISHWASHER.seconds,
    // the panel's pick box over the door's top band, the LED on it and the spot on the floor (world, door shut); the panel
    // and the LED ride with the door
    panel: { centre: at(P.pos.toArray()), halfCm: at(P.size.map((v) => v / 2)).map(Math.abs) },
    normal: [out.x, out.z, out.y].map((v) => Math.round(v * 1e4) / 1e4),
    led: at(P.led.toArray()), floor: at(P.floor.toArray()), ledRadiusCm: 0.4, spotRadiusCm: 3.5, // (dishwasher.js: 4 mm, 3.5 cm)
    // DishProgramme.sounds: the LED's colours (power cut, running, paused, done, idle) and the spot's
    colours: { off: '#1a0a0a', running: '#ff3322', paused: '#ffaa22', done: '#33dd55', idle: '#331111', spot: '#ff2a1a' },
    plates: safe.filter(([, d]) => d.tags.includes('dish') && !d.tags.includes('glass')).map(([t]) => t),
    glasses: safe.filter(([, d]) => d.tags.includes('glass')).map(([t]) => t),
    tools: safe.filter(([, d]) => d.tags.includes('tool')).map(([t]) => t),
    texts: {
      power: 'Strömmen är borta', shut: 'Stäng luckan först', clean: 'Allt i maskinen är redan rent', empty: 'Diskmaskinen är tom',
      busy: 'Diskmaskinen är igång – vänta tills den är klar', done: 'Disken är klar', running: 'Diskar', paused: 'Pausad – stäng luckan',
      left: 'kvar', tray: 'Bestick i bestickkorgen', rackFirst: 'Fäll ner luckan först', racksIn: 'Skjut in korgarna först',
    },
    source: 'src/dishwasher.js, src/stores.js, src/config.js DISHWASHER',
  };
}
