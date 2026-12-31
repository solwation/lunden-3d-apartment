// ../realism-foundry-3d/src/sofa.js
import * as T2 from "three";
import { mergeGeometries as mergeGeometries2, mergeVertices as mergeVertices2 } from "three/addons/utils/BufferGeometryUtils.js";
import { RoundedBoxGeometry as RoundedBoxGeometry2 } from "three/addons/geometries/RoundedBoxGeometry.js";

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

// ../realism-foundry-3d/src/finishes.ts
import * as THREE from "three";
function noise(seed) {
  let s = seed >>> 0;
  return () => {
    s = Math.imul(s, 1664525) + 1013904223 >>> 0;
    return s / 4294967296;
  };
}
var byte = (v) => Math.max(0, Math.min(255, Math.round(v * 255)));
function mapOf(data, size, color) {
  const map = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  map.wrapS = map.wrapT = THREE.RepeatWrapping;
  map.generateMipmaps = true;
  map.minFilter = THREE.LinearMipmapLinearFilter;
  map.magFilter = THREE.LinearFilter;
  map.anisotropy = 4;
  if (color) map.colorSpace = THREE.SRGBColorSpace;
  map.needsUpdate = true;
  return map;
}
function texture(size, pixel, color) {
  const data = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const [r, g, b] = pixel(x, y);
      const i = (y * size + x) * 4;
      data[i] = byte(r);
      data[i + 1] = byte(g);
      data[i + 2] = byte(b);
      data[i + 3] = 255;
    }
  }
  return mapOf(data, size, color);
}
function textile(mesh, weave, scale = 1) {
  const { material, geometry } = mesh;
  const m = material instanceof THREE.MeshPhysicalMaterial ? material : new THREE.MeshPhysicalMaterial();
  if (m !== material) {
    const defines = m.defines;
    THREE.MeshStandardMaterial.prototype.copy.call(m, material);
    m.defines = defines;
    m.sheen = weave === "silk" ? 0.6 : weave === "pile" ? 0.52 : 0.25;
    m.sheenColor.set(16770775);
    if (weave === "pile" && m.map) m.sheenColor.lerp(m.color, 0.8);
    m.sheenRoughness = weave === "silk" ? 0.32 : weave === "pile" ? 0.45 : 0.65;
    mesh.material = m;
  }
  const channel = m.map || m.emissiveMap ? 1 : 0;
  const { position } = geometry.attributes;
  const uv = new THREE.BufferAttribute(new Float32Array(position.count * 2), 2);
  for (let i = 0; i < position.count; i++) {
    const x = position.getX(i), y = position.getY(i), z = position.getZ(i);
    uv.setXY(i, (x + 0.42 * z) * scale / 0.012, (y - 0.88 * z) * scale / 0.012);
  }
  geometry.setAttribute(channel ? "uv1" : "uv", uv);
  textileTangents(geometry, channel);
  if (m.normalMap) return;
  const size = 48, random = noise(707), height = new Float32Array(size * size);
  const at = (x, y) => height[(y + size) % size * size + (x + size) % size];
  const wave = (cycles) => Math.cos(2 * Math.PI * cycles);
  for (let i = 0; i < height.length; i++) {
    const u = i % size / size, v = Math.floor(i / size) / size;
    const fuzz = random() - 0.5;
    height[i] = weave === "pile" ? fuzz : weave === "twill" ? 0.55 * wave(9 * u - 6 * v) + 0.18 * wave(16 * v) + 0.22 * fuzz : weave === "knit" ? 0.45 * wave(8 * u) + 0.32 * wave(10 * v + 0.28 * wave(8 * u)) + 0.25 * fuzz : 0.38 * (wave(12 * u) + wave(12 * v)) + 0.22 * wave(6 * u) * wave(6 * v) + 0.18 * fuzz;
  }
  const relief = weave === "silk" ? 0.11 : 0.26;
  const n = new THREE.Vector3();
  m.normalMap = texture(size, (x, y) => {
    n.set(relief * (at(x - 1, y) - at(x + 1, y)), relief * (at(x, y - 1) - at(x, y + 1)), 1).normalize();
    return [0.5 + 0.5 * n.x, 0.5 + 0.5 * n.y, 0.5 + 0.5 * n.z];
  }, false);
  m.normalMap.channel = channel;
  if (!m.roughnessMap) {
    const rough = weave === "silk" ? 0.48 : m.roughness;
    m.metalnessMap = m.roughnessMap = texture(size, (x, y) => [0, rough - 0.14 * at(x, y), 1], false);
    m.roughnessMap.channel = channel;
    m.roughness = 1;
  }
}
function textileTangents(geometry, channel) {
  const { uv, uv1 } = geometry.attributes;
  if (channel) geometry.setAttribute("uv", uv1);
  geometry.computeTangents();
  if (channel) geometry.setAttribute("uv", uv);
  const { tangent, normal } = geometry.attributes;
  const t = new THREE.Vector3();
  for (let i = 0; i < tangent.count; i++) {
    if (t.fromBufferAttribute(tangent, i).lengthSq() > 0.99) continue;
    const n = new THREE.Vector3().fromBufferAttribute(normal, i).normalize();
    t.set(0, 1, 0);
    if (Math.abs(n.y) > 0.9) t.set(1, 0, 0);
    if (n.lengthSq()) t.cross(n).normalize();
    tangent.setXYZW(i, t.x, t.y, t.z, 1);
  }
}

// ../realism-foundry-3d/src/sofa.js
var SEAT = 0.44;
var LEG = 0.15;
var ARM = 0.12;
var ARM_TOP = 0.64;
var BASE = SEAT - 0.14;
var BACK = 0.28;
var WELT = 32e-4;
var sofaFabrics = {
  sage: 10990490,
  sand: 13221032,
  white: 15855594,
  cream: 15459023,
  greige: 11774620,
  taupe: 9076081,
  lightGrey: 13027010,
  grey: 9276810,
  blueGrey: 7900314,
  olive: 6713434,
  wine: 5971499,
  charcoal: 4868942,
  black: 2500134
};
var sofaLegs = { oak: 13215354, walnut: 6242090, black: 2039325 };
function contour(w, d, radius, steps) {
  const r = Math.min(radius, w / 2 - 1e-3, d / 2 - 1e-3), x = w / 2 - r, z = d / 2 - r, points = [];
  const corners = [[x, z], [x, -z], [-x, -z], [-x, z]];
  const at = ([cx, cz], a) => [cx + r * Math.cos(a), cz + r * Math.sin(a)];
  for (const [k, corner] of corners.entries()) {
    const start = (1 - k) * Math.PI / 2, end = at(corner, start - Math.PI / 2), next = at(corners[(k + 1) % 4], start - Math.PI / 2);
    for (let i = 0; i < steps; i++) points.push(at(corner, start - i / steps * Math.PI / 2));
    for (let i = 0; i < steps; i++) points.push(end.map((v, n) => v + (next[n] - v) * i / steps));
  }
  return points;
}
var cord = (points, low) => new T2.TubeGeometry(new T2.CatmullRomCurve3(points, true), low ? 24 : 48, WELT, low ? 3 : 4, true);
function cushion(w, h, d, { crown, radius, edge = 0.02, bulge = 0 }, low) {
  const rim = contour(w, d, radius, low ? 3 : 4), n = rim.length, sides = low ? 2 : 3;
  const position = [], uv = [], index = [];
  const point = (x, y, z) => {
    position.push(x, y, z);
    uv.push(x / w + 0.5, z / d + 0.5);
    return position.length / 3 - 1;
  };
  const top = h / 2 - edge, bottom = 5e-3 - h / 2;
  const loops = [];
  const middle = point(0, h / 2 + crown, 0);
  for (const f of low ? [0.6, 0.93, 1] : [0.38, 0.7, 0.9, 0.97, 1]) {
    const round = edge * Math.sqrt(1 - f ** 6);
    loops.push(rim.map(([x, z]) => point(
      x * f,
      top + round + crown * (1 - (2 * x * f / w) ** 2) * (1 - (2 * z * f / d) ** 2),
      z * f + (z > 0 ? bulge * Math.sin(f * Math.PI) * z * f * 2 / d : 0)
    )));
  }
  for (let s = 1; s <= sides; s++) {
    const f = s / sides, arch = Math.sin(f * Math.PI), wide = 1 + 0.015 * arch;
    loops.push(rim.map(([x, z]) => point(x * wide, top + (bottom - top) * f, z * wide + (z > 0 ? bulge * arch / 2 : 0))));
  }
  const under = point(0, -h / 2, 0), last = loops.at(-1);
  for (let i = 0; i < n; i++) {
    const j = (i + 1) % n;
    index.push(middle, loops[0][i], loops[0][j], under, last[j], last[i]);
    for (let k = 1; k < loops.length; k++) {
      const [a, b, c, e] = [loops[k - 1][i], loops[k - 1][j], loops[k][i], loops[k][j]];
      index.push(a, c, b, b, c, e);
    }
  }
  const shell = new T2.BufferGeometry();
  shell.setAttribute("position", new T2.Float32BufferAttribute(position, 3));
  shell.setAttribute("uv", new T2.Float32BufferAttribute(uv, 2));
  shell.setIndex(index);
  shell.computeVertexNormals();
  return mergeGeometries2([shell, ...[top, bottom].map((y) => cord(rim.map(([x, z]) => new T2.Vector3(x, y, z)), low))]);
}
function block(x0, x1, y0, y1, z0, z1, radius, low) {
  const w = x1 - x0, h = y1 - y0, d = z1 - z0;
  const box = new RoundedBoxGeometry2(w, h, d, low ? 1 : 3, Math.min(radius, w / 2, h / 2, d / 2));
  return mergeVertices2(box).translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
}
function armFront(low) {
  const h = ARM_TOP - LEG, r = 0.055;
  const bend = (v, half) => Math.max(0, Math.abs(v) - (half - r));
  return cord(contour(ARM - 0.012, h - 0.016, 0.035, 3).map(([x, y]) => new T2.Vector3(x, y, 1e-3 - r + Math.sqrt(Math.max(0, r * r - bend(x, ARM / 2) ** 2 - bend(y, h / 2) ** 2)))), low);
}
function section({ x0, x1, back, front, armFrontZ, seats, left, right }, low) {
  const cloth = [
    block(x0, x1, LEG, BASE, back, front, 0.02, low),
    block(x0, x1, BASE, BASE + 0.3, back, back + 0.14, 0.03, low)
  ];
  const short = armFrontZ < front, a = x0 + (right && !short ? ARM : 0), b = x1 - (left && !short ? ARM : 0);
  const width = (b - a) / seats, length = front - back - BACK + 0.08;
  const seat = cushion(width - 0.01, 0.15, length, { crown: 0.014, radius: 0.045, bulge: 8e-3 }, low);
  const rest = cushion(width - 0.02, 0.19, 0.42, { crown: 0.016, radius: 0.05 }, low).rotateX(Math.PI / 2 - 0.16);
  for (let i = 0; i < seats; i++) {
    const x = a + width * (i + 0.5);
    cloth.push(seat.clone().translate(x, BASE + 0.061, front - length / 2 + 0.01));
    cloth.push(rest.clone().translate(x, SEAT + 0.19, back + 0.235));
  }
  for (const x of [right && x0 + ARM / 2, left && x1 - ARM / 2]) if (x !== false) {
    cloth.push(block(x - ARM / 2, x + ARM / 2, LEG, ARM_TOP, back, armFrontZ, 0.055, low));
    cloth.push(armFront(low).translate(x, (ARM_TOP + LEG) / 2, armFrontZ));
  }
  const legs = [];
  for (const x of [x0 + 0.06, x1 - 0.06]) for (const z of [back + 0.06, front - 0.06]) {
    legs.push(new T2.CylinderGeometry(0.022, 0.016, LEG, low ? 8 : 12).translate(x, LEG / 2, z));
  }
  const sitting = back + BACK, footprint = [{ x0, x1, z0: back, z1: sitting, solid: true }];
  if (right) footprint.push({ x0, x1: x0 + ARM, z0: sitting, z1: armFrontZ, solid: true });
  if (left) footprint.push({ x0: x1 - ARM, x1, z0: sitting, z1: armFrontZ, solid: true });
  footprint.push({ x0: x0 + (right ? ARM : 0), x1: x1 - (left ? ARM : 0), z0: sitting, z1: armFrontZ });
  if (short) footprint.push({ x0, x1, z0: armFrontZ, z1: front });
  return { cloth, legs, footprint };
}
var range = (value, min, max, name) => {
  if (!Number.isFinite(value) || value < min - 1e-9 || value > max + 1e-9) throw RangeError("Check " + name);
};
var choose = (list, key, name) => {
  if (!Object.hasOwn(list, key)) throw RangeError("Check " + name);
  return list[key];
};
function sofaSeats({ width = 2.82, chaise = "right", chaiseWidth = 0.9, seats = "auto" } = {}) {
  const inner = chaise === "none" ? width - 2 * ARM : width - chaiseWidth - ARM;
  return { inner, seats: seats === "auto" ? Math.max(1, Math.min(4, Math.round(inner / 0.9))) : seats };
}
function sofa({
  width = 2.82,
  depth = 0.89,
  seats = "auto",
  chaise = "right",
  chaiseWidth = 0.9,
  chaiseDepth = 1.58,
  fabric = "sage",
  legs = "oak",
  detail = "high"
} = {}, host = {}) {
  range(width, 0.7, 3.6, "width");
  range(depth, 0.75, 1.1, "depth");
  range(chaiseWidth, 0.7, 1.1, "chaiseWidth");
  range(chaiseDepth, 1.2, 1.9, "chaiseDepth");
  if (!["left", "right", "none"].includes(chaise)) throw RangeError("Check chaise");
  if (!["high", "low"].includes(detail)) throw RangeError("Check detail");
  if (!["auto", 1, 2, 3, 4].includes(seats)) throw RangeError("Check seats");
  const size = sofaSeats({ width, chaise, chaiseWidth, seats });
  if (!(size.inner / size.seats > 0.44)) throw RangeError("Check width per seat");
  const color = choose(sofaFabrics, fabric, "fabric"), wood = choose(sofaLegs, legs, "legs");
  const low = detail === "low", back = -depth / 2, front = depth / 2;
  const main = { x0: -width / 2, x1: width / 2, back, front, armFrontZ: front, seats: size.seats, left: true, right: true };
  const parts = [main];
  if (chaise !== "none") {
    const right = chaise === "right", edge = right ? main.x0 + chaiseWidth : main.x1 - chaiseWidth;
    parts.push({ x0: right ? main.x0 : edge, x1: right ? edge : main.x1, back, front: back + chaiseDepth, armFrontZ: front, seats: 1, left: !right, right });
    main[right ? "x0" : "x1"] = edge;
    main[chaise] = false;
  }
  const built = parts.map((p) => section(p, low));
  const root = new T2.Group();
  root.name = "Sofa";
  const cover = part(root, "Upholstery", mergeGeometries2(built.flatMap((b) => b.cloth)), host.cloth ?? finish("Fabric", color, 0.95));
  if (!low && !host.cloth) textile(cover, "plain");
  part(root, "Legs", mergeGeometries2(built.flatMap((b) => b.legs)), host.wood ?? finish("Legs", wood, 0.55));
  const places = parts.flatMap((p, i) => {
    const a = p.x0 + (p.right && !i ? ARM : 0), b = p.x1 - (p.left && !i ? ARM : 0), step = (b - a) / p.seats;
    return Array.from({ length: p.seats }, (_, n) => {
      const x = i ? (p.x0 + p.x1) / 2 : a + step * (n + 0.5);
      return { seat: [x, SEAT, back + 0.365], ...i ? { legsUp: true } : { feet: [[x - 0.1, 0, front + 0.12], [x + 0.1, 0, front + 0.12]] } };
    });
  });
  const surfaces = parts.map((p) => ({ x0: p.x0 + (p.right ? ARM : 0.06), x1: p.x1 - (p.left ? ARM : 0.06), z0: back + BACK, z1: p.front - 0.06, y: SEAT }));
  Object.assign(root.userData, { seats: places, surfaces, footprint: built.flatMap((b) => b.footprint) });
  return { root, seats: places };
}
export {
  sofa,
  sofaFabrics,
  sofaLegs,
  sofaSeats
};
