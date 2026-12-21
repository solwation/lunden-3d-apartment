// #3039: our car (src/car.js, a white Renault Megane E-Tech) for the Unreal port. The web builds it from
// models/car-megane.glb (src/carmodel.js buildMeganeFromGLB) and drives it along fixed routes: called by the key in the
// hall it backs out of its stall in the garage, drives out through the garage door and round to our door; sent away
// it goes back into the stall (car.js arrival / departure, CAR.garage, CAR.arrive, CAR.leave). This writes:
//  - the model zone `car-model`: every visible mesh of a `new Car()` standing at the origin (car-local = world), so the
//    nodes keep their place in the car; each node's row says what it hangs on (the body, a door, a wheel);
//  - `interaction.car`: the doors' hinges, the wheels' hubs, the front seats' eye points and pick boxes, the size, the
//    web's speeds, and the four routes sampled by the web's own `route` / `place` (the position, yaw and pitch the web
//    gives the car at each point of its path, the ground under the axles included), in Unreal units.
import * as THREE from 'three';
import { CAR, CAR_LIGHTS, GARAGE, OLOF_DRIVE, REST, SITE } from '../../src/config.js';
import { Car } from '../../src/car.js';
import { loadMeganeModel, MEGANE } from '../../src/carmodel.js';
import { curvature, curveWindow, wheelAngle } from '../../src/olofdrive.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';

export const CAR_ZONE = 'car-model';
// #3229: literals in src/car.js (updateLamps: the LED strips' emissive at night / by day; update: the blinkers' 2.5 while
// blinkT counts down from 1.2 s) and src/main.js (car.update(dt, day.daylight < 0.35, player): night)
const LED_DAY = 0.3, LED_NIGHT = 2.2, BLINK = 2.5, BLINK_TIME = 1.2, NIGHT_DAYLIGHT = 0.35;
const hex = (c) => '#' + c.toString(16).padStart(6, '0');
const deg = (r) => +(r * 180 / Math.PI).toFixed(4);
const at = (v) => webToUnrealRounded(v.toArray());

/** The model zone and the car's rows. `world`: the web world (its hall key, world.carKey); `garage`: the web Garage (car.garage: inside(), the door); `groundY`: the terrain. */
export async function exportCar(world, garage, groundY, formatVersion, copyGeometry, nameMaterial) {
  if (!(await loadMeganeModel())) throw Error('Could not load models/car-megane.glb for our car');
  const car = new Car();
  car.garage = garage;
  car.ground = (x, z) => (garage.inside(x, z) ? GARAGE.floor : groundY(x, z)); // main.js
  const g = car.object;
  g.visible = true;
  g.position.set(0, 0, 0);
  g.rotation.set(0, 0, 0);
  g.updateMatrixWorld(true);

  const root = new THREE.Group();
  root.name = CAR_ZONE;
  root.userData = { id: CAR_ZONE, zone: CAR_ZONE, kind: 'zone', formatVersion };
  // what each mesh hangs on: a door (its pivot), a wheel (its hub), else the body
  const owners = new Map();
  car.doors.forEach((d, i) => d.pivot.traverse((o) => owners.set(o, `door${i}`)));
  car.wheels.forEach((w, i) => w.traverse((o) => owners.set(o, `wheel${i}`)));
  car.steering?.traverse((o) => owners.set(o, 'steering')); // #3229: turned about its column (car.js driveFeel)
  // left out: the lamps' glow decal and contact shadow (Unreal lights and shadows the car itself), the learner plate
  // (hidden until used), the invisible pick meshes. #3229: the reverse lamps are kept (hidden until it backs up)
  const skip = new Set();
  for (const o of [car.glow.mesh, car.learnerSign]) o?.traverse((m) => skip.add(m));
  const shown = new Set();
  car.reverseLamps?.traverse((m) => shown.add(m));
  // #3229: the lamps' materials, whose emissive car.js updateLamps drives (the Blueprint sets EmissiveStrength)
  const lampOf = new Map([[car.lightMat, 'led'], [car.tailMat, 'tail'], [car.blinkMat, 'blink'], [car.reverseLamps?.material, 'reverse']]);
  g.traverse((m) => { if (m.name === 'carShadow') m.traverse((k) => skip.add(k)); });
  const materials = new Map(), parts = [];
  let triangles = 0;
  g.traverse((mesh) => {
    if (!mesh.isMesh || skip.has(mesh)) return;
    for (let o = mesh; o; o = o.parent) if (!o.visible && !shown.has(o)) return;
    const lamp = lampOf.get(mesh.material);
    let material = materials.get(mesh.material);
    if (!material) {
      const copy = mesh.material.clone();
      // the blinkers are dark until they blink: exported at their blink so the import keeps them emissive (the
      // Blueprint sets them dark at once)
      if (lamp === 'blink') copy.emissiveIntensity = BLINK;
      material = nameMaterial(copy, `car-megane-${(mesh.material.name || 'm').toLowerCase().replace(/[^a-z0-9]+/g, '-')}-${materials.size + 1}`);
      materials.set(mesh.material, material);
    }
    const geometry = copyGeometry(mesh.geometry, false);
    if (!geometry) return;
    const id = `car_part_${parts.length + 1}`;
    const node = new THREE.Mesh(geometry, material);
    node.name = id;
    node.userData = { id, zone: CAR_ZONE, kind: 'interactive', noCollision: true, ...(mesh.castShadow ? {} : { castShadow: false }) };
    mesh.matrixWorld.decompose(node.position, node.quaternion, node.scale);
    root.add(node);
    triangles += (geometry.index?.count ?? geometry.getAttribute('position').count) / 3;
    let owner = 'body';
    for (let o = mesh; o && owner === 'body'; o = o.parent) owner = owners.get(o) ?? 'body';
    parts.push({ node: id, on: owner, ...(lamp ? { lamp } : {}) });
  });
  if (!parts.some((p) => p.on.startsWith('door')) || !parts.some((p) => p.on.startsWith('wheel'))) throw Error('Our car exported without doors or wheels');

  const worldAt = (o) => o.getWorldPosition(new THREE.Vector3());
  const doors = car.doors.map((d) => ({
    name: d.name, front: d.front, side: d.side, hinge: at(worldAt(d.pivot)),
    // pivot.rotation.y = side * angle (web +Y); a Unreal yaw is the opposite sense
    openYaw: deg(-d.side * CAR.doorOpen),
    pick: (() => { const b = new THREE.Box3().setFromObject(d.pivot, true); return { centre: at(b.getCenter(new THREE.Vector3())),
      half: webToUnrealRounded(b.getSize(new THREE.Vector3()).multiplyScalar(0.5).toArray()).map(Math.abs) }; })(),
  }));
  const wheels = car.wheels.map((w) => ({ hub: at(worldAt(w)) }));
  // #3229: the steering wheel's pivot (its own origin) and column axis (car frame: web x, y, z -> Unreal x, z, y, as
  // webToUnreal maps a direction), and the lamps (car.js updateLamps, carlights.js lampTargets / easeLamp)
  const axis = car.steering?.userData.axis;
  const steering = car.steering ? { pivot: at(worldAt(car.steering)), axis: [axis.x, axis.z, axis.y].map((v) => +v.toFixed(6)),
    ease: OLOF_DRIVE.ease } : null;
  const lamps = { movingSpeed: CAR_LIGHTS.movingSpeed * 100, brakeDecel: CAR_LIGHTS.brakeDecel * 100, fadeOn: CAR_LIGHTS.fadeOn,
    fadeOff: CAR_LIGHTS.fadeOff, tailDay: CAR_LIGHTS.tailDay, tailNight: CAR_LIGHTS.tailNight, tailBrake: CAR_LIGHTS.tailBrake,
    ledDay: LED_DAY, ledNight: LED_NIGHT, blink: BLINK, blinkTime: BLINK_TIME, night: NIGHT_DAYLIGHT,
    beam: { len: CAR_LIGHTS.beam.len * 100, side: CAR_LIGHTS.beam.side * 100, color: hex(CAR_LIGHTS.beam.color) },
    red: { color: hex(CAR_LIGHTS.red.color) }, white: { color: hex(CAR_LIGHTS.white.color) } };
  const seats = car.seats.map((s) => ({
    name: s.seat.name, side: Math.sign(s.seat.z), driver: s.seat.z < 0,
    eye: at(new THREE.Vector3(s.seat.x, s.seat.y + REST.sitEye, s.seat.z)),
    pick: { centre: at(worldAt(s.pickable)), half: [27.5, 25, 27.5] }, // BoxGeometry(0.55, 0.55, 0.5): x, z, y
    door: car.doors.findIndex((d) => d.front && d.side === Math.sign(s.seat.z)),
  }));

  // the routes (car.js arrival / departure for `via`), each point as `place` puts the car there
  function sampled(via, leaving) {
    car.via = via;
    const path = leaving ? car.departure() : car.arrival();
    car.path = path;
    const points = path.pts.map((_, i) => {
      car.d = path.len[i];
      car.place();
      const p = g.position;
      // #3229: the steering wheel's target there (car.js update: curveWindow / curvature / wheelAngle), degrees
      const [d0, d1] = curveWindow(path.len[i], path.len.at(-1), path.revEnd), k = curvature(car.at(d0).yaw, car.at(d1).yaw, d0, d1);
      return [...at(p), deg(-g.rotation.y), deg(g.rotation.z), garage.inside(p.x, p.z) ? 1 : 0, roundCm(path.len[i] * 100),
        deg(wheelAngle(k, path.len[i] < path.revEnd))];
    });
    return { via, leaving, points, revEnd: roundCm(path.revEnd * 100), door: path.door == null ? -1 : roundCm(path.door * 100),
      length: roundCm(path.len.at(-1) * 100) };
  }
  const routes = { garageOut: sampled('garage', false), garageIn: sampled('garage', true),
    streetIn: sampled('street', false), streetOut: sampled('street', true) };

  const key = world.carKey?.object;
  if (!key) throw Error('Missing the car key in the L1007 hall (world.carKey)');
  key.updateWorldMatrix(true, true);
  const gd = SITE.terrain.garageDoor;
  return {
    root, triangles,
    rows: {
      zone: CAR_ZONE, parts, doors, wheels, seats, routes, steering, lamps,
      size: [CAR.l * 100, CAR.w * 100, CAR.h * 100], wheelR: MEGANE.wheelR * 100,
      speed: CAR.speed * 100, brake: CAR.brake * 100, slow: CAR.garage.slow * 100, length: CAR.l * 100,
      doorSpeed: 7, // car.js update: angle += (target − angle) · min(1, dt · 7)
      plate: CAR.plate,
      key: { at: at(worldAt(key)), cabinet: 'nyckelskåpet' }, // the key on its hook in the hall's key cabinet (keycabinet.js)
      garageDoor: { x: gd.x * 100, y0: gd.z0 * 100, y1: gd.z1 * 100 }, // car.js inOpening: SITE.terrain.garageDoor (plan x, z)
      texts: { key: 'bilnyckeln', keyVerb: 'trycka på', seat: 'sätta dig i', door: 'öppna', doorShut: 'stänga' },
      source: 'src/car.js Car (arrival, departure, place, update, toggleDoor, targets, spot, updateLamps, driveFeel), src/carlights.js, src/olofdrive.js, src/carmodel.js buildMeganeFromGLB, src/config.js CAR, REST.sitEye, GARAGE.floor, src/main.js car.ground',
    },
  };
}
