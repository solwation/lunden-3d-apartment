// ../realism-foundry-3d/src/desk-chair.js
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

// ../realism-foundry-3d/src/finishes.ts
import * as THREE from "three";
function noise(seed) {
  let s = seed >>> 0;
  return () => {
    s = Math.imul(s, 1664525) + 1013904223 >>> 0;
    return s / 4294967296;
  };
}
function lattice(size, random) {
  const values = Float64Array.from({ length: size * size }, random);
  return (u, v) => {
    const x = u * size, y = v * size;
    const x0 = Math.floor(x), y0 = Math.floor(y);
    const left = (x0 % size + size) % size, right = left + 1 === size ? 0 : left + 1;
    const low = (y0 % size + size) % size * size, high = low + size === size * size ? 0 : low + size;
    const fx = x - x0, fy = y - y0;
    const sx = fx * fx * (3 - 2 * fx), sy = fy * fy * (3 - 2 * fy);
    const top = values[low + left] + (values[low + right] - values[low + left]) * sx;
    const bottom = values[high + left] + (values[high + right] - values[high + left]) * sx;
    return top + (bottom - top) * sy;
  };
}

// ../realism-foundry-3d/src/desk-chair.js
var SHELL = { white: 15856109, black: 1842463, grey: 9146001 };
var PAD = { lightGrey: 12171190, darkGrey: 4934993, orange: 13197871, lilac: 11049149 };
var deskChairColours = Object.keys(SHELL);
var deskChairPads = ["none", ...Object.keys(PAD)];
var { PI, abs, cos, sin, sign, exp } = Math;
var mix = (a, b, t) => a + (b - a) * t;
var clamp = (x) => Math.min(1, Math.max(0, x));
var inside = (v, a, b) => Number.isFinite(v) && v >= a && v <= b;
var spine = new T2.CatmullRomCurve3([[0.24, 3e-3], [0.21, 2e-3], [0.14, -4e-3], [0.03, -0.012], [-0.08, -4e-3], [-0.165, 0.03], [-0.213, 0.1], [-0.243, 0.2], [-0.272, 0.32], [-0.293, 0.41], [-0.305, 0.45]].map(([z, y]) => new T2.Vector3(0, y, z)), false, "centripetal");
var WIDE = 0.255;
var THICK = 55e-4;
var LIP = 0.017;
var HOLE = { a: 0.135, along: 0.115, across: 0.135 };
function sheet(a, x, out, up) {
  const t = clamp((a + 1) / 2), p = spine.getPointAt(t), lean = mix(1.62, 0.42, t * t * (3 - 2 * t));
  const lift = (0.012 + 0.128 * exp(-(((a - 0.02) / 0.62) ** 2))) * (x / WIDE) ** 2;
  up.set(0, sin(lean), cos(lean));
  return out.copy(p).setX(x * (1 - 0.07 * (x / WIDE) ** 2)).addScaledVector(up, lift);
}
var power = (v, n) => sign(v) * abs(v) ** (2 / n);
var rimAt = (turn, out) => {
  const a = power(cos(turn), 2.25);
  return out.set(a, WIDE * power(sin(turn), 2.25) * (1 - 0.1 * a - 0.05 * a * a), 0);
};
var holeAt = (turn, out) => out.set(HOLE.a + HOLE.along * power(cos(turn), 2.5), HOLE.across * power(sin(turn), 2.5), 0);
function rings(rows, sides, around) {
  const position = rows.flat().flatMap((p) => p.toArray()), index = [], n = rows.length;
  for (let k = 0; k < (around ? n : n - 1); k++) for (let i = 0; i < sides; i++) {
    const a = k * sides + i, b = k * sides + (i + 1) % sides, c = (k + 1) % n * sides + i, d = (k + 1) % n * sides + (i + 1) % sides;
    index.push(a, c, b, b, c, d);
  }
  const g = new T2.BufferGeometry().setAttribute("position", new T2.Float32BufferAttribute(position, 3)).setIndex(index);
  g.computeVertexNormals();
  return g;
}
function shell(low) {
  const sides = low ? 28 : 96, across = low ? 7 : 22, lip = low ? 3 : 8, turns = Array.from({ length: sides }, (_, i) => -2 * PI * i / sides);
  const inner = new T2.Vector3(), rim = new T2.Vector3(), up = new T2.Vector3(), next = new T2.Vector3(), other = new T2.Vector3(), rows = [];
  const spot = (turn, k, off) => {
    holeAt(turn, inner);
    rimAt(turn, rim);
    const p = sheet(mix(inner.x, rim.x, k), mix(inner.y, rim.y, k), new T2.Vector3(), up);
    const a = mix(inner.x, rim.x, k), x = mix(inner.y, rim.y, k), e = 4e-3;
    const [u, v] = [a > 0 ? [-e, 0] : [e, 0], x > 0 ? [0, -e] : [0, e]].map(([da, dx]) => sheet(a + da, x + dx, new T2.Vector3(), other).sub(p));
    next.crossVectors(u, v).normalize();
    if (next.dot(up) < 0) next.negate();
    return { p: p.clone().addScaledVector(next, off), n: next.clone() };
  };
  const ease = (k) => 1 - (1 - k) ** 1.25;
  for (let j = 0; j <= across; j++) rows.push(turns.map((turn) => spot(turn, ease(j / across), 0).p));
  const ends = turns.map((turn) => {
    const { p, n } = spot(turn, 1, 0), o = p.clone().sub(spot(turn, 0.96, 0).p);
    return { p, n, o: o.addScaledVector(n, -o.dot(n)).normalize() };
  });
  for (let j = 1; j <= lip; j++) {
    const f = j / lip * 2.5;
    rows.push(ends.map(({ p, n, o }) => p.clone().addScaledVector(o, LIP * sin(f)).addScaledVector(n, LIP * 1.15 * (cos(f) - 1))));
  }
  for (let j = across; j >= 0; j--) rows.push(turns.map((turn) => spot(turn, ease(j / across) * (j === across ? 0.985 : 1), -THICK).p));
  if (!low) rows.push(turns.map((turn) => {
    const { p, n } = spot(turn, 0, 0);
    return p.clone().addScaledVector(p.clone().sub(spot(turn, 0.04, 0).p).normalize(), 2e-3).addScaledVector(n, -THICK / 2);
  }));
  return rings(rows, sides, true);
}
var SEAMS = [-1, 1].flatMap((s) => [[s * 0.03, s * 0.055, 0.1, 0.74], [s * 0.085, s * 0.13, 0.22, 0.86]]);
function felt(low) {
  const n = low ? 128 : 384, random = noise(3170), fine = lattice(64, noise(71)), data = new Uint8Array(4 * n * n).fill(255);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const v = y / n, u = x / n - 0.5;
    let seam = 0;
    for (const [back, front, from, to] of SEAMS) {
      const t = (v - from) / (to - from), at = mix(back, front, t ** 1.4) / 0.44;
      if (t > 0 && t < 1) seam = Math.max(seam, exp(-(((u - at) * n / (low ? 1 : 2.1)) ** 2)) * Math.min(1, 8 * t, 8 * (1 - t)));
    }
    const wool = fine(x / n * 5.1, y / n * 5.1) - 0.5, i = y * n + x;
    data.fill(Math.round(255 * (0.9 + 0.09 * wool - 0.24 * seam + 0.07 * (random() - 0.5))), 4 * i, 4 * i + 3);
  }
  for (let k = 0; k < 1500; k++) {
    let x = random() * n, y = random() * n;
    const way = random() * 2 * PI, dark = (low ? 0.35 : 1) * (0.35 + 0.45 * random());
    for (let s = 0, long = (0.4 + random()) * n / 110; s < long; s++) {
      const i = 4 * ((Math.floor(y) + n) % n * n + (Math.floor(x) + n) % n);
      for (let c = 0; c < 3; c++) data[i + c] *= 1 - dark * 0.8;
      x += cos(way);
      y += sin(way);
    }
  }
  return Object.assign(new T2.DataTexture(data, n, n), { magFilter: T2.LinearFilter, minFilter: T2.LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true, colorSpace: T2.SRGBColorSpace });
}
function pad(low) {
  const sides = low ? 24 : 72, up = new T2.Vector3(), rows = [], uv = [], place = (turn, k) => {
    const c = cos(turn), s = sin(turn), a = -0.475 + 0.455 * power(c, 2.3) * k;
    return [a, (0.205 - 0.042 * (1 + (a + 0.475) / 0.455) / 1) * power(s, 2.3) * k * 1.02];
  };
  const thick = 0.018, steps = low ? [[0, 1], [0.5, 1], [0.9, 0.96], [1, 0.6], [1, 0]] : [[0, 1], [0.2, 1], [0.4, 1], [0.6, 1], [0.78, 0.995], [0.9, 0.97], [0.96, 0.88], [0.99, 0.72], [1, 0.5], [0.995, 0.2], [0.98, 0]];
  for (const [k, h] of steps) {
    const row = [];
    for (let i = sides - 1; i >= 0; i--) {
      const [a, x] = place(2 * PI * i / sides, k);
      row.push(sheet(a, x, new T2.Vector3(), up).addScaledVector(up, 15e-4 + thick * h));
      uv.push(0.5 + x / 0.44, clamp(0.5 - (a + 0.475) / 0.94));
    }
    rows.push(row);
  }
  const g = rings(rows, sides, false);
  return g.setAttribute("uv", new T2.Float32BufferAttribute(uv, 2));
}
function deskChair(options = {}) {
  const { seatHeight = 0.45, colour = "white", base = "match", cushion = "lightGrey", detail = "high" } = options;
  if (!inside(seatHeight, 0.45, 0.56)) throw RangeError("Check seat height");
  if (!Object.hasOwn(SHELL, colour) || !(base === "match" || Object.hasOwn(SHELL, base)) || !(cushion === "none" || Object.hasOwn(PAD, cushion)) || !["low", "high"].includes(detail)) throw RangeError("Check finish");
  const low = detail === "low", root = new T2.Group();
  root.name = "DeskChair";
  const foot = new T2.Group(), seat = new T2.Group();
  foot.name = "Base";
  seat.name = "Seat";
  root.add(foot, seat);
  const plastic = finish("Shell", SHELL[colour], 0.5), metal = finish("Frame", SHELL[base === "match" ? colour : base], 0.4), dark = finish("Piston", 1513498, 0.35, 0.4);
  const turned = (points, sides) => new T2.LatheGeometry(points.map((p) => new T2.Vector2(...p)), sides ?? (low ? 12 : 32));
  const fixed = batch(foot, low), moving = batch(seat, low);
  fixed.add(metal, turned([[0, 0.068], [0.034, 0.068], [0.04, 0.074], [0.041, 0.112], [0.037, 0.126], [0.028, 0.134], [0.0255, 0.138], [0.0255, 0.318], [0.0235, 0.32], [0.015, 0.32]]));
  fixed.add(dark, turned([[0.0135, 0.31], [0.0135, seatHeight - 0.035]]));
  for (let i = 0; i < 5; i++) {
    const way = PI / 2 + i * 2 * PI / 5, aim = (g) => g.rotateY(way), reach = 0.3;
    const arm = fixed.box(metal, 0.03, 0.036, reach - 0.025, 0, 0, 0, 5e-3), p = arm.attributes.position;
    for (let k = 0; k < p.count; k++) {
      const t = (p.getZ(k) + (reach - 0.025) / 2) / (reach - 0.025);
      p.setXYZ(k, p.getX(k) * mix(1, 0.84, t), p.getY(k) * mix(1, 0.84, t) + mix(0.1, 0.083, t), p.getZ(k) + (reach + 0.025) / 2);
    }
    arm.computeVertexNormals();
    aim(arm);
    const spin = [0.5, -0.9, 2.1, 0.2, -2.3][i], castor = (g) => aim(g.rotateY(spin).translate(0, 0, reach - 0.012));
    fixed.add(metal, aim(new T2.CylinderGeometry(6e-3, 6e-3, 0.03, 8).translate(0, 0.058, reach - 0.012)));
    for (const s of [-1, 1]) {
      const wheel = turned([[0, -95e-4], [0.021, -95e-4], [0.0245, -6e-3], [0.0245, 6e-3], [0.021, 95e-4], [0, 95e-4]], low ? 12 : 28).rotateZ(PI / 2);
      fixed.add(metal, castor(wheel.translate(s * 0.0125, 0.0245, -0.012)));
    }
    const hood = new T2.CylinderGeometry(0.0275, 0.0275, 0.046, low ? 8 : 20, 1, false, -0.35 * PI, 1.05 * PI).rotateZ(PI / 2);
    fixed.add(metal, castor(hood.translate(0, 0.0255, -0.012)));
  }
  moving.add(plastic, shell(low));
  moving.add(metal, turned([[0, -0.045], [0.022, -0.045], [0.03, -0.04], [0.085, -0.03], [0.09, -0.024], [0.09, -0.0165], [0, -0.0165]]));
  moving.rod(metal, 35e-4, [-0.05, -0.035, 0], [-0.15, -0.043, -0.02]);
  moving.rod(metal, 65e-4, [-0.148, -0.043, -0.0196], [-0.215, -0.05, -0.033]);
  if (cushion !== "none") moving.add(finish("Felt", PAD[cushion], 0.96, 0, { map: felt(low) }), pad(low));
  moving.join();
  fixed.join();
  seat.position.y = seatHeight;
  const sits = seatHeight - 0.0115 + (cushion === "none" ? 0 : 0.0195), seats = [{ seat: [0, sits, 0.01] }], footprint = { x0: -0.335, x1: 0.335, z0: -0.335, z1: 0.335 };
  root.userData = { seats, footprint };
  return { root, seat, seats, footprint };
}
export {
  deskChair,
  deskChairColours,
  deskChairPads
};
