// #3096: the web's relief for Unreal: a material's own normal map (Foundry's weaves and wood), or its bump map worked out as one.
// Interchange's glTF masters read `normalTexture` (bHasNormalTexture, NormalTexture, NormalScale), and every copy of them in the
// project keeps that, so the picture needs no material graph of its own.
//
// three's bump map tilts the normal by bumpScale times the height's change from one screen pixel to the next, whatever the
// distance (bumpmap_pars_fragment normalises the surface's derivatives). A normal map has one fixed slope, so the slope here is the
// one the web shows where TEXELS texels cover a pixel: a few steps from a cushion or a towel. Nearer the web is flatter.
//
// A bump map whose strength is written in metres (bark 0.004, brick 0.0045, gravel 0.0006 ...) therefore tilts nothing one can see on
// the web either: no normal leaves the vertical by more than the 8-bit map's own step or two. Those give no normal map.
import * as THREE from 'three';

const LARGEST = 1024; // px: relief is fine-grained and blurs long before the colour does
// Measured against the web in the same light (docs/verification/3096/relief/): the ribbed cushion 1.5 m off is closest at 2, a towel 1 m off at 1-1.5
const TEXELS = 1.75;
const SEEN = 3; // of 255: the smallest tilt worth a map
const linear = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);

/** The picture as rows of RGBA bytes, in the order three uploads them before flipY. */
function pixels(image) {
  if (image.data) {
    if (!(image.data instanceof Uint8Array || image.data instanceof Uint8ClampedArray) || image.data.length !== image.width * image.height * 4) return null;
    return image;
  }
  const canvas = document.createElement('canvas');
  [canvas.width, canvas.height] = [image.naturalWidth || image.width, image.naturalHeight || image.height];
  if (!canvas.width || !canvas.height) return null;
  const g = canvas.getContext('2d', { willReadFrequently: true });
  g.drawImage(image, 0, 0);
  return g.getImageData(0, 0, canvas.width, canvas.height);
}

/** Half the size, averaged. */
function half({ data, width, height }) {
  const w = width >> 1, h = height >> 1, out = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) for (let c = 0; c < 4; c++) {
    const at = (i, j) => data[((2 * y + j) * width + 2 * x + i) * 4 + c];
    out[(y * w + x) * 4 + c] = (at(0, 0) + at(1, 0) + at(0, 1) + at(1, 1) + 2) >> 2;
  }
  return { data: out, width: w, height: h };
}

/**
 * Normals (RGBA bytes, green along +v as three reads them) from a height picture's red channel: `scale` is bumpScale, `srgb` whether
 * three decodes the picture first (a colour map used as its own bump map), `up` whether the first row is at the top (v = 1: flipY).
 */
export function bumpNormals({ data, width, height }, { scale, srgb = false, up = true, wrapS = true, wrapT = true }) {
  const tall = new Float32Array(width * height), out = new Uint8Array(width * height * 4);
  for (let i = 0; i < tall.length; i++) { const v = data[i * 4] / 255; tall[i] = srgb ? linear(v) : v; }
  const edge = (i, n, wraps) => (wraps ? (i + n) % n : Math.min(n - 1, Math.max(0, i)));
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    const at = (i, j) => tall[edge(y + j, height, wrapT) * width + edge(x + i, width, wrapS)];
    const du = (at(1, 0) - at(-1, 0)) / 2, dv = (at(0, 1) - at(0, -1)) / 2 * (up ? -1 : 1);
    const nx = -scale * du, ny = -scale * dv, long = Math.hypot(nx, ny, 1), k = (y * width + x) * 4;
    out.set([Math.round(127.5 * (nx / long + 1)), Math.round(127.5 * (ny / long + 1)), Math.round(127.5 * (1 / long + 1)), 255], k);
  }
  return { data: out, width, height };
}

/** Whether a picture of normals tilts any of them enough to be seen. */
export const seen = ({ data }) => data.some((v, i) => i % 4 < 2 && Math.abs(v - 127.5) > SEEN);

/** glTF's green points up in the picture, which is -v in the file's UVs; three's points along +v. (three's own loader turns it back.) */
function turned({ data, width, height }) {
  const out = Uint8Array.from(data);
  for (let i = 1; i < out.length; i += 4) out[i] = 255 - out[i];
  for (let i = 3; i < out.length; i += 4) out[i] = 255;
  return { data: out, width, height };
}

const made = new Map();
/** The material's relief as a glTF normal map, { id, texture, scale }, or null. The same picture and sampling give the same one. */
export function reliefOf(m) {
  const map = m.normalMap ?? m.bumpMap;
  if (!map?.image || map.channel || ( // (Unreal takes tangents from the first UV channel; no exported piece has its relief on the second)
    m.normalMap ? !m.normalScale.x : !m.bumpScale)) return null;
  const wraps = (w) => w !== THREE.ClampToEdgeWrapping, strength = m.normalMap ? 1 : m.bumpScale;
  const kind = m.normalMap ? `normal ${Math.sign(m.normalScale.y)}` : `bump ${strength}`;
  const key = `${map.uuid} ${kind}`;
  if (!made.has(key)) {
    let picture = pixels(map.image);
    if (!picture) { made.set(key, null); return null; }
    if (m.normalMap) picture = m.normalScale.y > 0 ? turned(picture) : picture;
    else {
      while (Math.max(picture.width, picture.height) > LARGEST && !(picture.width % 2 || picture.height % 2)) picture = half(picture);
      picture = bumpNormals(picture, { scale: TEXELS * strength, srgb: map.colorSpace === THREE.SRGBColorSpace, up: map.flipY, wrapS: wraps(map.wrapS), wrapT: wraps(map.wrapT) });
      if (!seen(picture)) { made.set(key, null); return null; }
      picture = turned(picture);
    }
    let hash = 0x811c9dc5;
    for (const v of picture.data) hash = Math.imul(hash ^ v, 0x01000193) >>> 0;
    const sampling = [map.flipY, map.wrapS, map.wrapT, ...map.offset.toArray(), ...map.repeat.toArray(), map.rotation].join(' ');
    for (const c of sampling) hash = Math.imul(hash ^ c.charCodeAt(0), 0x01000193) >>> 0;
    const id = `n${picture.width}x${picture.height}_${hash.toString(16).padStart(8, '0')}`;
    const same = [...made.values()].find((r) => r?.id === id);
    made.set(key, same ?? { id, texture: textureOf(map, picture, `T_relief_${id}`) });
  }
  const found = made.get(key);
  return found && { ...found, scale: m.normalMap ? m.normalScale.x : 1 };
}

function textureOf(map, { data, width, height }, name) {
  const canvas = document.createElement('canvas');
  [canvas.width, canvas.height] = [width, height];
  canvas.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(data), width, height), 0, 0);
  const random = Math.random; // (the texture's UUID must not advance the seeded export sequence)
  let out;
  Math.random = () => 0.5;
  try { out = new THREE.CanvasTexture(canvas); } finally { Math.random = random; }
  out.name = name; out.flipY = map.flipY;
  [out.wrapS, out.wrapT, out.rotation] = [map.wrapS, map.wrapT, map.rotation];
  out.offset.copy(map.offset); out.repeat.copy(map.repeat); out.center.copy(map.center);
  return out;
}
