import { BufferAttribute } from 'three';
import { loftBed } from './foundry-loft-bed.js';
import { REST } from './config.js';

// Keep the original bed's head clear of the wall. The 2.275 m frame grows
// towards the foot. Foundry faces +Z, our bunk and its ladder face +X.
const offset = .1;
export const footprint = [{ x0: -.475, x1: .475, z0: offset - 1.1375, z1: offset + 1.1375 }];
export const rest = { kind: 'lie', name: 'loftsängen', verb: 'lägga dig i',
  spots: [{ x: 0, z: offset - .607, y: 1.585, body: 1.608 - REST.avatarLieSink }] };

export function create(choice, detail) {
  const [, computer, flags] = choice.split('-');
  const { root } = loftBed({ detail, computer, lamp: flags & 1 ? 'table' : 'none',
    books: flags & 2 ? 'stack' : 'none', headphones: flags & 4 ? 'stand' : 'none',
    // Walter's own bedding (#3536, docs/sangklader-mygglasvinge.jpg): IKEA MYGGLASVINGE, drawn by Foundry.
    duvetCover: 'cutLeaves', pillowcase: 'cutLeaves' });
  root.rotation.y = Math.PI / 2;
  root.position.z = offset;
  root.traverse(m => {
    if (m.isMesh) m.castShadow = m.receiveShadow = true;
  });
  const duvet = root.getObjectByName('Duvet');
  const mask = new Uint8Array(duvet.geometry.attributes.position.count).fill(1);
  duvet.geometry.setAttribute('bedCare', new BufferAttribute(mask, 1));
  return root;
}
