import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

const [, , threePath, glbPath, browserProofPath] = process.argv;
const {Matrix4, Quaternion, Vector3} = await import(pathToFileURL(threePath).href);
const glb = readFileSync(glbPath);
if (glb.toString('ascii', 0, 4) !== 'glTF' || glb.readUInt32LE(4) !== 2
    || glb.readUInt32LE(8) !== glb.length || glb.toString('ascii',16,20) !== 'JSON') {
  throw Error('Expected actual glTF 2 export');
}
const source = JSON.parse(glb.toString('utf8', 20, 20 + glb.readUInt32LE(12)));
const panes = [];
function visit(index, parent, ancestry) {
  const node = source.nodes[index];
  const local = node.matrix ? new Matrix4().fromArray(node.matrix) :
    new Matrix4().compose(new Vector3(...(node.translation ?? [0,0,0])),
      new Quaternion(...(node.rotation ?? [0,0,0,1])), new Vector3(...(node.scale ?? [1,1,1])));
  const world = parent.clone().multiply(local);
  if (node.mesh !== undefined) {
    for (const primitive of source.meshes[node.mesh].primitives) {
      if (source.materials[primitive.material]?.name !== 'phys_a9cce3_r2_m0_a10') continue;
      const {min, max} = source.accessors[primitive.attributes.POSITION];
      const corners = [];
      for (const x of [min[0], max[0]]) for (const y of [min[1], max[1]])
        for (const z of [min[2], max[2]]) corners.push(new Vector3(x,y,z).applyMatrix4(world));
      const vector = fn => ['x','y','z'].map(key => fn(...corners.map(v => v[key])));
      const low = vector(Math.min);
      const high = vector(Math.max);
      if (high[2] < 12.5) continue;
      if (!node.extras?.id || high[2]-low[2] > 0.018) throw Error('Unexpected closed patio pane extent');
      panes.push({id:node.extras.id, parents:ancestry, min:low, max:high});
    }
  }
  for (const child of node.children ?? []) visit(child, world, [...ancestry, node.extras?.id ?? node.name]);
}
for (const index of source.scenes[source.scene ?? 0].nodes) visit(index, new Matrix4(), []);
if (panes.length !== 7 && panes.length !== 8) throw Error('Unexpected south pane count ' + panes.length);
const shot = JSON.parse(readFileSync(browserProofPath, 'utf8')).shots[0];
const rayMatches = {};
for (const sample of shot.rawGlass.positions) {
  const actual = panes.find(({min,max}) => Math.abs(sample.point[2]-max[2]) < 0.0005 &&
    sample.point[0] >= min[0] && sample.point[0] <= max[0] &&
    sample.point[1] >= min[1] && sample.point[1] <= max[1]);
  if (!actual) throw Error('No exact patio globe for live ray: ' + JSON.stringify(sample));
  rayMatches[actual.id] = (rayMatches[actual.id] ?? 0) + 1;
}
console.log(JSON.stringify({glbSha256:createHash('sha256').update(glb).digest('hex'), panes, rayMatches},null,2));
