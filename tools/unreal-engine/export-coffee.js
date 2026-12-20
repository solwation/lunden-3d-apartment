// The L1007 coffee route uses the web's real fixtures and home poses. Each
// rigid model names its imported parts, so the native actor can move them
// together while changing the liquid and grounds independently.
import * as THREE from 'three';
import { seeded } from '../../src/birdflock.js';
import { CUPS, MOCCAMASTER } from '../../src/config.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';
import { handPose } from './export-hand.js';

export const COFFEE_ZONE = 'l1007-coffee';

export async function exportCoffee(world, machine, tap, formatVersion, copyGeometry, nameMaterial) {
  // The coffee jar draws grain and dust while its module loads. Seed the
  // kitchen separately so the cup designs and glazing agree in both a
  // scoped L1007 export and a complete export.
  const previous = Math.random;
  Math.random = seeded(2341);
  try {
    const { buildCoffeeJar } = await import('../../src/coffeejar.js');
    const { buildCups } = await import('../../src/cups.js');
    Math.random = seeded(2341); // again: how much loading drew depends on which modules another exporter loaded first (#2857)
    return coffeeModels(world, machine, tap, formatVersion, copyGeometry, nameMaterial, buildCups, buildCoffeeJar);
  } finally {
    Math.random = previous;
  }
}

function coffeeModels(world, machine, tap, formatVersion, copyGeometry, nameMaterial, buildCups, buildCoffeeJar) {
  const fixtures = new THREE.Group();
  const camera = new THREE.PerspectiveCamera();
  const kitchen = { ...world, lids: [machine] };
  const cups = buildCups(fixtures, camera, kitchen, world.cupCabinet);
  const jar = buildCoffeeJar(fixtures, camera, kitchen);
  fixtures.updateMatrixWorld(true);
  machine.object.updateWorldMatrix(true, true);

  const root = new THREE.Group();
  root.name = COFFEE_ZONE;
  root.userData = { id: COFFEE_ZONE, zone: COFFEE_ZONE, kind: 'zone', formatVersion };
  const at = o => webToUnrealRounded(o.getWorldPosition(new THREE.Vector3()).toArray());
  function heldPose(position, rotation) {
    const view = v => [-v.z, v.x, v.y];
    return {
      location: view(position).map(n => roundCm(n * 100)),
      axes: Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
        .map(([axis, vector]) => [axis, view(new THREE.Vector3(...vector).applyEuler(rotation)).map(roundCm)])),
    };
  }
  // #2619: the hand round a tool at its held pose (export-hand.js; Hand.gripOf briefly takes the model out of its parent)
  const heldHand = (tool) => handPose(tool, tool.heldPose.pos.clone(), new THREE.Quaternion().setFromEuler(tool.heldPose.rot), tool.model.scale);
  const materialKeys = new Map();
  let triangles = 0;
  function part(mesh, id) {
    let material = materialKeys.get(mesh.material);
    if (!material) {
      material = nameMaterial(mesh.material.clone(), id + '-material');
      materialKeys.set(mesh.material, material);
    }
    const geometry = copyGeometry(mesh.geometry, false);
    const node = new THREE.Mesh(geometry, material);
    node.name = id;
    node.userData = { id, zone: COFFEE_ZONE, kind: 'interactive', ...(mesh.castShadow ? {} : { castShadow: false }) };
    mesh.matrixWorld.decompose(node.position, node.quaternion, node.scale);
    root.add(node);
    triangles += (geometry.index?.count ?? geometry.getAttribute('position').count) / 3;
    return id;
  }
  function model(object, id, excluded = []) {
    const parts = [];
    const box = new THREE.Box3();
    object.traverseVisible(mesh => {
      if (!mesh.isMesh || excluded.includes(mesh)) return;
      box.expandByObject(mesh, true);
      parts.push(part(mesh, id + '-' + (parts.length + 1)));
    });
    if (!parts.length) throw Error('Empty L1007 coffee model: ' + id);
    return { position: at(object), parts, pick: {
      centre: webToUnrealRounded(box.getCenter(new THREE.Vector3()).toArray()),
      halfCm: webToUnrealRounded(box.getSize(new THREE.Vector3()).multiplyScalar(0.5).toArray()).map(Math.abs),
    } };
  }
  const led = machine.object.children.find(mesh => mesh.material === machine.led);
  const switchOn = new THREE.Mesh(led.geometry, led.material.clone());
  switchOn.castShadow = led.castShadow;
  switchOn.material.emissiveIntensity = 2.2;
  switchOn.matrixWorld.copy(led.matrixWorld);
  const door = cups.cabinet.object;
  const cabinet = model(cups.group[0], 'coffee-cabinet', door.children);
  const cabinetDoor = model(door, 'coffee-cabinet-door');
  cups.cabinet.isOpen = true;
  cups.cabinet.update(1);
  const doorYaw = -THREE.MathUtils.radToDeg(door.rotation.y);
  cups.cabinet.isOpen = false;
  cups.cabinet.update(1);

  // Keep the liquid geometry in its fully visible source pose. Native scales or
  // hides these parts after loading, including when restoring a saved brew.
  machine.jugWater = 1;
  machine.water = 1;
  machine.grounds = MOCCAMASTER.maxScoops;
  machine.snap();
  machine.setFill(1);
  fixtures.updateMatrixWorld(true);
  machine.object.updateWorldMatrix(true, true);
  const cupModels = cups.cups.slice(0, CUPS.n).map((cup, index) => {
    const id = 'coffee-cup-' + (index + 1);
    cup.take();
    const held = heldPose(cup.model.position, cup.model.rotation);
    held.hand = handPose(cup, cup.model.position.clone(), cup.model.quaternion.clone(), cup.model.scale); // #2619
    cup.goHome(index);
    cup.setFill(1);
    cup.model.updateWorldMatrix(true, true);
    // glTF has no back-side-only material. Preserve the ceramic inner surface.
    cup.inner.material.side = THREE.DoubleSide;
    // The thin stain sits on opaque porcelain. Bake its sRGB mixture into a
    // lit surface so native exposure affects the residue along with the cup.
    const stain = cup.plain.color.clone().convertLinearToSRGB().lerp(
      cup.ring.material.color.clone().convertLinearToSRGB(), cup.ring.material.opacity,
    ).convertSRGBToLinear();
    const ring = new THREE.Mesh(cup.ring.geometry, new THREE.MeshStandardMaterial({ color: stain, roughness: 0.8 }));
    ring.castShadow = false;
    ring.matrixWorld.copy(cup.ring.matrixWorld);
    return { ...model(cup.model, id, [cup.coffee, cup.ring]), id, held,
      liquid: part(cup.coffee, id + '-liquid'), ring: part(ring, id + '-ring'), design: cup.design };
  });
  const rows = {
    zone: COFFEE_ZONE,
    tap: tap.id,
    brewSeconds: MOCCAMASTER.brewSeconds,
    maxScoops: MOCCAMASTER.maxScoops,
    potSharePerCup: CUPS.pour,
    counter: webToUnrealRounded(cups.cups[0].counter.toArray()),
    cabinet: { ...cabinet, door: { ...cabinetDoor, openYaw: doorYaw } },
    machine: {
      ...model(machine.object, 'coffee-maker', [led, machine.tankWater, machine.groundsMesh]),
      switch: { part: part(led, 'coffee-switch'), onPart: part(switchOn, 'coffee-switch-on'), position: at(led) },
      tank: { water: part(machine.tankWater, 'coffee-tank-water'), height: roundCm(100 * machine.tankH) },
      filter: { grounds: part(machine.groundsMesh, 'coffee-filter-grounds') },
    },
    jar: { ...model(jar.object, 'coffee-jar', jar.lid.children), lid: model(jar.lid, 'coffee-jar-lid') },
    scoop: {
      ...model(jar.scoop.model, 'coffee-scoop', [jar.scoop.heap]),
      id: 'coffee-scoop',
      held: { ...heldPose(jar.scoop.heldPose.pos, jar.scoop.heldPose.rot), hand: heldHand(jar.scoop) },
      grounds: part(jar.scoop.heap, 'coffee-scoop-grounds'),
    },
    jug: {
      ...model(cups.jug.model, 'coffee-jug', [machine.jugWaterMesh, machine.coffee]),
      id: 'coffee-jug',
      held: { ...heldPose(cups.jug.heldPose.pos, cups.jug.heldPose.rot), hand: heldHand(cups.jug) },
      height: roundCm(100 * (machine.jugH - 0.03)),
      water: part(machine.jugWaterMesh, 'coffee-jug-water'),
      coffee: part(machine.coffee, 'coffee-jug-coffee'),
    },
    cups: cupModels,
  };
  return { root, triangles, rows };
}
