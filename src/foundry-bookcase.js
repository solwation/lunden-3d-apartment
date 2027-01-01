// ../realism-foundry-3d/src/bookcase.js
import * as T2 from "three";

// ../realism-foundry-3d/src/loft-parts.js
import * as T from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { mergeGeometries, mergeVertices } from "three/addons/utils/BufferGeometryUtils.js";
var finish = (name, color, roughness, metalness = 0, options = {}) => new T.MeshStandardMaterial({ name, color, roughness, metalness, ...options });
function part(parent, name, geometry, material) {
  const mesh = new T.Mesh(geometry, material);
  mesh.name = name;
  parent.add(mesh);
  return mesh;
}
function batch(parent, low) {
  const pieces = /* @__PURE__ */ new Map();
  function add(material, geometry) {
    if (!pieces.has(material)) pieces.set(material, []);
    pieces.get(material).push(geometry);
    return geometry;
  }
  function box(material, w, h, d, x, y, z, radius = 0) {
    let g = radius && !low ? new RoundedBoxGeometry(w, h, d, 1, radius) : new T.BoxGeometry(w, h, d);
    if (material.userData.tile) metric(g, material.userData.tile);
    if (radius && !low) g = mergeVertices(g);
    return add(material, g.translate(x, y, z));
  }
  function rod(material, r, a, b, sides = low ? 8 : 16) {
    const start = new T.Vector3(...a), end = new T.Vector3(...b);
    const axis = end.clone().sub(start), mid = start.lerp(end, 0.5);
    const turn = new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), axis.clone().normalize());
    const g = new T.CylinderGeometry(r, r, axis.length(), sides), { uv } = g.attributes, { tile } = material.userData;
    if (tile) for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * Math.max(1, Math.round(2 * Math.PI * r / tile)), uv.getY(i) * axis.length() / tile);
    return add(material, g.applyQuaternion(turn).translate(...mid));
  }
  function join() {
    for (const [material, list] of pieces) {
      part(parent, parent.name + "-" + material.name, mergeGeometries(list), material);
    }
  }
  return { add, box, rod, join };
}
function metric(geometry, tile) {
  const { position: p, normal: n, uv } = geometry.attributes, flat = geometry.index ? 1 : 3;
  for (let i = 0; i < p.count; i += flat) {
    let [x, y, z] = [0, 0, 0];
    for (let k = i; k < i + flat; k++) {
      x += n.getX(k);
      y += n.getY(k);
      z += n.getZ(k);
    }
    const side = Math.abs(x) >= Math.max(Math.abs(y), Math.abs(z)) ? [p.getZ, p.getY] : Math.abs(y) >= Math.abs(z) ? [p.getX, p.getZ] : [p.getX, p.getY];
    for (let k = i; k < i + flat; k++) uv.setXY(k, side[0].call(p, k) / tile, side[1].call(p, k) / tile);
  }
  return geometry;
}

// ../realism-foundry-3d/src/veneer.js
import { BufferGeometry as BufferGeometry2, DataTexture as DataTexture3, Float32BufferAttribute as Float32BufferAttribute2, LinearFilter as LinearFilter3, LinearMipmapLinearFilter as LinearMipmapLinearFilter3, MeshPhysicalMaterial as MeshPhysicalMaterial2, MeshStandardMaterial as MeshStandardMaterial3, MirroredRepeatWrapping, RepeatWrapping as RepeatWrapping2, SRGBColorSpace as SRGBColorSpace3 } from "three";

// ../realism-foundry-3d/src/finishes.ts
import * as THREE from "three";
function noise(seed) {
  let s = seed >>> 0;
  return () => {
    s = Math.imul(s, 1664525) + 1013904223 >>> 0;
    return s / 4294967296;
  };
}

// ../realism-foundry-3d/src/veneer.js
var SINES = Float64Array.from({ length: 16384 }, (_, i) => Math.sin(i * Math.PI / 8192));
var TURN = 8192 / Math.PI;
function walnut({ base, contrast = 1 }, seed) {
  const random = noise(4320 + seed), fibres = Float64Array.from({ length: 2048 }, random), scale = 1024 / 1.68;
  let state = fibres[2047] * 4294967296 | 0;
  return (xs, zs, fine) => {
    const turn = xs.map((x) => x * scale * Math.PI / 512), wave = turn.map(Math.sin);
    return (row, out) => {
      let s = state;
      for (let x = 0; x < xs.length / fine; x++) {
        let sum = 0;
        for (let v = 0; v < fine; v++) for (let u = 0; u < fine; u++) {
          const t = turn[fine * x + u], y = zs[fine * row + v] * scale;
          const d = y + 6 * SINES[TURN * (t + y * 0.026) & 16383] + 1.8 * SINES[TURN * (t * 3 - y * 0.037) & 16383];
          const ring = TURN * (d + 19 * SINES[TURN * (d * 0.032 + wave[fine * x + u]) & 16383]);
          s = Math.imul(s, 1664525) + 1013904223 | 0;
          const spell = 1 + 0.75 * SINES[0.037 * ring & 16383];
          sum += 0.95 + contrast * (spell * (0.13 * SINES[0.16 * ring & 16383] + 0.09 * SINES[0.47 * ring & 16383] + 0.06 * SINES[2.4 * ring & 16383]) + 0.28 * (fibres[Math.floor(4 * d) & 2047] - 0.5) + 0.17 * ((s >>> 0) / 4294967296 - 0.5));
        }
        sum /= fine * fine;
        const dark = 0.22 * contrast * Math.max(0, 0.95 - sum);
        for (let c = 0; c < 3; c++) out[4 * x + c] = base[c] * (sum + dark * (c - 1));
      }
      state = s;
    };
  };
}
var VENEER = [1.68, 0.84];
var sheets = /* @__PURE__ */ new Map();
function veneer({ name = "Lacquered veneer", low = false, sheen = 0.2, ...options } = {}) {
  const [columns, rows] = low ? [64, 128] : [256, 512], key = columns;
  if (!sheets.has(key)) {
    const fine = low ? 4 : 2, data = new Uint8Array(columns * rows * 4).fill(255), line = new Float64Array(4 * columns);
    const points = (count, metres) => Float64Array.from({ length: count * fine }, (_, i) => (i + 0.5) / fine / count * metres);
    const row = walnut({ base: [254, 254, 254] }, 9)(points(columns, VENEER[0]), points(rows, VENEER[1]), fine);
    for (let y = 0, i = 0; y < rows; y++) {
      row(y, line);
      for (let x = 0; x < columns; x++, i += 4) {
        const n = line[4 * x];
        data.fill(n < 232 ? n : 255 - 23 * Math.exp((232 - n) / 23), i, i + 3);
      }
    }
    sheets.set(key, data);
  }
  const map = new DataTexture3(sheets.get(key).slice(), columns, rows);
  map.wrapS = RepeatWrapping2;
  map.wrapT = MirroredRepeatWrapping;
  map.generateMipmaps = true;
  map.minFilter = LinearMipmapLinearFilter3;
  map.magFilter = LinearFilter3;
  map.anisotropy = 8;
  map.colorSpace = SRGBColorSpace3;
  map.needsUpdate = true;
  if (low) return new MeshStandardMaterial3({ name, map, roughness: Math.min(1, sheen + 0.16), ...options });
  return new MeshPhysicalMaterial2({ name, map, roughness: 0.55, specularIntensity: 0.25, clearcoat: 1, clearcoatRoughness: sheen, ...options });
}
function grainUv(geometry, along = "x", seed = 0, scale = [1 / VENEER[0], 1 / VENEER[1]]) {
  const { position, normal } = geometry.attributes, uv = new Float32Array(position.count * 2), axes = [];
  const at = { x: (i) => position.getX(i), y: (i) => position.getY(i), z: (i) => position.getZ(i) };
  const facing = { x: (i) => Math.abs(normal.getX(i)), y: (i) => Math.abs(normal.getY(i)), z: (i) => Math.abs(normal.getZ(i)) };
  const [a, b] = ["x", "y", "z"].filter((k) => k !== along), low = {}, high = {};
  for (let i = 0; i < position.count; i++) {
    const end = facing[along](i) > Math.max(facing[a](i), facing[b](i));
    axes.push(end ? a : along, end || facing[a](i) > facing[b](i) ? b : a);
  }
  axes.forEach((axis, n) => {
    const k = axis + n % 2, place = uv[n] = at[axis](n >> 1) * scale[n % 2];
    low[k] = Math.min(low[k] ?? Infinity, place);
    high[k] = Math.max(high[k] ?? -Infinity, place);
  });
  const wide = Math.max(...Object.keys(low).filter((k) => k[1] === "1").map((k) => high[k] - low[k]));
  const shift = [(seed * 0.618034 + 0.13) % 1, (seed * 0.754878 + 0.07) % 1 * Math.max(0, 1 - wide)];
  axes.forEach((axis, n) => {
    uv[n] += shift[n % 2] - low[axis + n % 2];
  });
  return geometry.setAttribute("uv", new Float32BufferAttribute2(uv, 2));
}

// ../realism-foundry-3d/src/bookcase.js
var WOOD = { blackBrown: 3681833, white: 16053489, oak: 14134909 };
var bookcaseColours = Object.keys(WOOD);
var SIDE = 0.018;
var POST = 0.057;
var SHELF = 0.016;
var BACK = 4e-3;
var RAIL = 0.057;
var TOP = 0.13;
var LOW = 0.125;
var inside = (v, a, b) => Number.isFinite(v) && v >= a && v <= b;
function bookcase(options = {}) {
  const { width = 0.62, depth = 0.24, height = 1.65, shelves = 5, backs = "ends", colour = "blackBrown", detail = "high" } = options;
  if (!inside(width, 0.35, 1.2) || !inside(depth, 0.18, 0.45) || !inside(height, 0.6, 2.4)) throw RangeError("Check size");
  if (!Number.isInteger(shelves) || !inside(shelves, 2, 8)) throw RangeError("Check shelves");
  if (!["ends", "all", "none"].includes(backs) || !Object.hasOwn(WOOD, colour) || !["low", "high"].includes(detail)) throw RangeError("Check finish");
  const step = (height - TOP - LOW) / (shelves - 1);
  if (step < 0.15) throw RangeError("Allow at least 15 cm per shelf. Choose fewer shelves or a taller bookcase");
  const low = detail === "low", edge = 12e-4, root = new T2.Group();
  root.name = "Bookcase";
  const wood = colour === "white" ? finish("Wood", WOOD.white, 0.47) : veneer({ name: "Wood", low, color: WOOD[colour], sheen: 0.42 });
  if (wood.map) {
    const { data } = wood.map.image;
    for (let i = 0; i < data.length; i++) data[i] += (255 - data[i]) * (colour === "oak" ? 0.27 : 0.6);
  }
  const metal = finish("Screws", 12172220, 0.35, 0.9), parts = batch(root, low), inner = width - 2 * SIDE;
  let sheet = 0;
  const board = (w, h, d, x, y, z2, along, radius = edge) => {
    const g = parts.box(wood, w, h, d, x, y, z2, radius);
    return colour === "white" ? g : grainUv(g, along, ++sheet);
  };
  const tops = Array.from({ length: shelves }, (_, i) => LOW + i * step);
  for (const s of [-1, 1]) {
    const x = s * (width - SIDE) / 2;
    for (const t of [-1, 1]) board(SIDE, height, POST, x, height / 2, t * (depth - POST) / 2, "y");
    for (const y of [height - RAIL / 2, LOW - SHELF - RAIL / 2 + 0.012]) board(SIDE - 16e-4, RAIL, depth - 2 * POST + 2e-3, x, y, 0, "z", 0);
    for (const y of tops) for (const t of [-1, 1]) {
      const g = new T2.CylinderGeometry(42e-4, 42e-4, 16e-4, low ? 6 : 16);
      parts.add(metal, g.rotateZ(Math.PI / 2).translate(s * width / 2, y - SHELF / 2, t * (depth / 2 - POST / 2)));
    }
  }
  for (const y of tops) board(inner, SHELF, depth - 6e-3, 0, y - SHELF / 2, 0, "x");
  const z = -depth / 2 + 0.012;
  for (let i = 0; i < shelves - 1; i++) {
    if (backs === "none" || backs === "ends" && i && i < shelves - 2) continue;
    const from = tops[i], room = step - SHELF;
    const split = backs === "ends" && shelves > 2 && i === shelves - 2 ? 0.56 : 1;
    board(inner, room * split, BACK, 0, from + room * split / 2, z, "x", 0);
    if (split < 1) board(inner, room * (1 - split), BACK, 0, from + room * (1 + split) / 2, z - 5e-4, "x", 0);
  }
  parts.join();
  const footprint = { x0: -width / 2, x1: width / 2, z0: -depth / 2, z1: depth / 2 };
  const places = tops.map((y, i) => ({ y, x: [-inner / 2, inner / 2], z: [z + BACK / 2, depth / 2 - 3e-3], room: i < shelves - 1 ? step - SHELF : Infinity }));
  root.userData = { footprint, shelves: places.map(({ room, ...place }) => ({ ...place, room: Number.isFinite(room) ? room : null })) };
  return { root, shelves: places, footprint };
}
export {
  bookcase,
  bookcaseColours
};
