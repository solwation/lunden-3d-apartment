// #2603: additive campus geometry. School and parking surfaces already live in the backdrop's
// access batches; cars and the rendered terrain are also exported by their established zones.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { FOOTBALL } from '../../src/config.js';
import { footballFootprints } from '../../src/footballgeo.js';
import { renderedTerrainY } from '../../src/surroundings.js';
import { webToUnrealRounded } from './coordinates.mjs';
import { footprintCollision } from './export-parked-vehicles.js';

const CAMPUS_MESH_NAMES = /^(football-static|school-swing-seats)$/;
export const CAMPUS_OBJECTS = {
  test: ({ object }) => CAMPUS_MESH_NAMES.test(object.name),
  toString: () => String(CAMPUS_MESH_NAMES),
};

export function addFootballNets(football) {
  // Interchange imports triangle meshes. Use the web's actual net strands as the cylinder centrelines.
  const source = football.getObjectByName('football-nets');
  const strands = source.geometry.getAttribute('position');
  const up = new THREE.Vector3(0, 1, 0), start = new THREE.Vector3(), end = new THREE.Vector3();
  const direction = new THREE.Vector3(), centre = new THREE.Vector3();
  const rotation = new THREE.Quaternion();
  const pieces = [];
  for (let i = 0; i < strands.count; i += 2) {
    start.fromBufferAttribute(strands, i);
    end.fromBufferAttribute(strands, i + 1);
    direction.subVectors(end, start);
    const length = direction.length();
    rotation.setFromUnitVectors(up, direction.divideScalar(length));
    centre.addVectors(start, end).multiplyScalar(0.5);
    // 6 mm diameter keeps the strands visually distinct from the 70 mm goal posts.
    const strand = new THREE.CylinderGeometry(0.003, 0.003, length, 4, 1, true);
    strand.applyQuaternion(rotation).translate(...centre.toArray());
    pieces.push(strand);
  }
  const material = new THREE.MeshStandardMaterial({ color: source.material.color, roughness: 0.82 });
  const net = new THREE.Mesh(mergeGeometries(pieces), material);
  for (const strand of pieces) strand.dispose();
  net.name = 'football-net-mesh';
  football.add(net);
  net.updateWorldMatrix(true, false);
  return net;
}

export function campusData(football) {
  const footprints = footballFootprints();
  const blockers = football.footprints.map((foot, i) => {
    const [x0, z0] = foot[0], [x1, z1] = foot[2];
    const y = football.ground((x0 + x1) / 2, (z0 + z1) / 2);
    const kind = footprints[i].kind;
    const top = foot.top ?? y + (kind === 'goal-post' ? FOOTBALL.goalHeight : FOOTBALL.fountain.height);
    return {
      id: `campus_${kind.replace('-', '_')}_${i}`, zone: 'campus', foot: [...foot],
      base: Math.min(y, ...foot.map(p => football.ground(...p))), top,
    };
  });
  // The mapped footpath between Freinet and Sankt Thomas passes just south of the yard hedge.
  const route = [[72, -108], [63, -108], [56, -108], [53, -104]].map(([x, z]) => {
    const web = [x, renderedTerrainY(x, z), z];
    return { web, unreal: webToUnrealRounded(web) };
  });
  return { blockers, route };
}

export function campusCollision(root, campus) {
  return footprintCollision(root, campus.blockers, 'src/footballmodel.js football footprints');
}
