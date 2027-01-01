import * as THREE from 'three';
import { GLTFExporter } from 'three/examples/jsm/exporters/GLTFExporter.js';
import {finGeometry,skeletonGeometry} from '../src/shark.js';
import {sharkBodyGeometry} from '../src/sharksurface.js';
import {SHARK} from '../src/config.js';
import fs from 'node:fs';
import path from 'node:path';

// Polyfill FileReader for GLTFExporter in Node.js
class NodeFileReader {
  readAsArrayBuffer(blob) {
    blob.arrayBuffer().then((buf) => {
      this.result = buf;
      if (this.onloadend) this.onloadend();
    });
  }
}
globalThis.FileReader = NodeFileReader;

// -------------------------------------------------------------
// The rare shark (until Foundry has its fin and skeleton: #3557)
// -------------------------------------------------------------
export function buildSharkModel() {
  const root=new THREE.Group();root.name='Shark_Scene';
  const material=new THREE.MeshStandardMaterial({vertexColors:true,roughness:.8,side:THREE.DoubleSide});
  const add=(name,geometry)=>{const mesh=new THREE.Mesh(geometry,material);mesh.name=name;root.add(mesh);return mesh;};
  add('Shark_fin',finGeometry(SHARK.fin,true,false));
  add('Shark_body',sharkBodyGeometry().clone().scale(SHARK.len,SHARK.len,SHARK.len));
  add('Shark_skeleton',skeletonGeometry(false));
  // Separate intact inspection variant. Runtime carcass intentionally lacks its
  // first dorsal: that is the existing held fin. Never overlay alternatives.
  add('Shark_whole',sharkBodyGeometry(true).clone().scale(SHARK.len,SHARK.len,SHARK.len));
  return root;
}

const out = path.resolve(process.cwd(), 'models/shark.glb'), scene = buildSharkModel();
new GLTFExporter().parse(scene, (glb) => { fs.writeFileSync(out, Buffer.from(glb)); console.log(`${out}: ${glb.byteLength} bytes`); }, (err) => { throw err; }, { binary: true, embedImages: false });
