#!/usr/bin/env node
// #3096: draw a Custom node's HLSL on a floor through a player's eye, beside the web's own colour map on the same floor, and measure
// how dark their joints are. For shaders in metre UVs (M_LundenTiled's paving, tiles, brick), without Unreal.
//
//   PLAYWRIGHT_MODULE=... node tools/unreal-engine/shader-floor.mjs INSTANCE out.png --web 'src/patio.js#pavingTexture' [--eye 1.62]
//        [--pitch -30] [--yaw 0] [--size 1280x720] [--fov 70] [--tile 1] [--options JSON] [--old REVISION]
//
// INSTANCE is a name in material-map.json under M_LundenTiled (MI_LundenExposedPatioPaving). --web names the module and the function
// that returns the web's map (or something with a .map), --options a JSON object to call it with; --tile is the metres of floor per UV unit; --old adds a picture of the shader at an earlier revision.
// The table splits the floor into bands by distance. `ink` is how much darker the band's mean is than the middle
// of its slabs, divided by the web's: 1 means joints that take as much light as the web's. Speckle in the slabs cancels out.
// It shows the base colour alone: no light, TSR, snow, rain or leaves.
import { execFileSync } from 'node:child_process';
import { createServer } from 'node:http';
import { readFileSync, writeFileSync } from 'node:fs';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import { browser, toGLSL } from './shader-picture.mjs';

const ROOT = fileURLToPath(new URL('../../', import.meta.url));
const MAP = 'tools/unreal-engine/material-map.json', BUILDER = 'tools/unreal-engine/python/build_materials.py';

/** M_LundenTiled's face and joint code and its defaults, from the builder's text (no Unreal, nothing imported). */
export function tiled(source) {
  const code = `import ast,json,sys
k={}
for n in ast.parse(sys.stdin.read()).body:
    if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name):
        try: k[n.targets[0].id]=eval(compile(ast.Expression(n.value),"c","eval"),{"__builtins__":{}},dict(k))
        except Exception: pass
print(json.dumps([k["TILED_GRID"]+k["BRICK_FILTER"]+k["TILED_FINISH"].replace(k["TILED_FACE"],k["TILED_FACE"]+k.get("TILED_HSL","")+k.get("TILED_SEAM","")),k["TILED_SCALARS"],k["TILED_VECTORS"]]))`;
  const [hlsl, scalars, vectors] = JSON.parse(execFileSync('python3', ['-c', code], { input: source, encoding: 'utf8' }));
  return { hlsl, defaults: { ...scalars, ...vectors } };
}

const linear = (hex) => [1, 3, 5].map((i) => { const v = parseInt(hex.slice(i, i + 2), 16) / 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
export function inputs({ defaults }, params) {
  const out = {};
  for (const [name, value] of Object.entries(defaults)) {
    const v = params[name] ?? value;
    out[name] = typeof v === 'string' ? linear(v) : Array.isArray(v) ? [...v, 0, 0].slice(0, 3) : v;
  }
  return out;
}

function serve() {
  const types = { '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.html': 'text/html', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp' };
  const server = createServer((req, res) => {
    const path = normalize(decodeURIComponent(new URL(req.url, 'http://x').pathname));
    if (path === '/floor.html') { res.setHeader('content-type', 'text/html'); return res.end('<script type="importmap">{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>'); }
    try { const body = readFileSync(join(ROOT, path)); res.setHeader('content-type', types[extname(path)] ?? 'application/octet-stream'); res.end(body); } catch { res.statusCode = 404; res.end(); }
  });
  return new Promise((done) => server.listen(0, '127.0.0.1', () => done(server)));
}

/** Pictures of the floor: the web's map, then each fragment shader. [{ png, bands: [{ from, to, ink, face }] }] */
export async function floors(shaders, { web, eye = 1.62, pitch = -30, yaw = 0, width = 1280, height = 720, fov = 70, tile = 1, step, options }) {
  const server = await serve(), b = await browser();
  try {
    const page = await b.newPage();
    await page.goto(`http://127.0.0.1:${server.address().port}/floor.html`);
    return await page.evaluate(async (o) => {
      const T = await import('three'), [file, fn] = o.web.split('#'), made = (await import(`/${file}`))[fn](...(o.options ? [o.options] : [])), map = made.isTexture ? made : made.map;
      map.colorSpace = T.SRGBColorSpace;
      const r = new T.WebGLRenderer({ preserveDrawingBuffer: true }); r.setSize(o.width, o.height, false);
      const camera = new T.PerspectiveCamera(o.fov, o.width / o.height, 0.05, 200), scene = new T.Scene();
      camera.position.set(0.13, o.eye, 0.07); camera.rotation.set(o.pitch * Math.PI / 180, o.yaw * Math.PI / 180, 0, 'YXZ');
      const g = new T.PlaneGeometry(120, 120).rotateX(-Math.PI / 2), uv = g.attributes.uv, p = g.attributes.position;
      for (let i = 0; i < uv.count; i++) uv.setXY(i, p.getX(i) / o.tile, p.getZ(i) / o.tile);
      const floor = new T.Mesh(g); scene.add(floor);
      const lin = Float64Array.from({ length: 256 }, (_, i) => { const v = i / 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; });
      const off = (v, step) => Math.abs(v / step - Math.round(v / step)); // 0 on a joint, .5 in the middle
      const one = (material) => {
        floor.material = material; r.render(scene, camera);
        const gl = r.getContext(), px = new Uint8Array(o.width * o.height * 4); gl.readPixels(0, 0, o.width, o.height, gl.RGBA, gl.UNSIGNED_BYTE, px);
        const bands = [];
        for (const [from, to] of [[1, 2], [2, 3], [3, 5], [5, 8], [8, 14]]) {
          const ray = new T.Raycaster(), at = new T.Vector2(); let all = 0, n = 0, slab = 0, m = 0;
          for (let y = 0; y < o.height; y++) for (let x = o.width * .25; x < o.width * .75; x++) {
            ray.setFromCamera(at.set((x + .5) / o.width * 2 - 1, (y + .5) / o.height * 2 - 1), camera);
            const d = ray.ray.direction; if (d.y >= 0) break;
            const k = -o.eye / d.y, away = k * Math.hypot(d.x, d.z); if (away < from || away >= to) continue;
            const i = (y * o.width + x) * 4, Y = .2126 * lin[px[i]] + .7152 * lin[px[i + 1]] + .0722 * lin[px[i + 2]];
            const u = (camera.position.x + k * d.x) / o.tile, v = (camera.position.z + k * d.z) / o.tile;
            all += Y; n++;
            if (off(u, o.step[0]) > .3 && off(v, o.step[1]) > .3) { slab += Y; m++; }
          }
          if (m > 500) bands.push({ from, to, face: slab / m, ink: 1 - all / n / (slab / m) });
        }
        return { png: r.domElement.toDataURL().split(',')[1], bands };
      };
      const out = [one(new T.MeshBasicMaterial({ map, toneMapped: false }))];
      for (const s of o.shaders) {
        const varying = /in (?:highp |mediump )?vec2 (\w+);/.exec(s)[1];
        out.push(one(new T.RawShaderMaterial({ glslVersion: T.GLSL3, fragmentShader: s.replace(/^#version.*\n/, '').replaceAll('mediump', 'highp').replace(new RegExp(`\\b${varying}\\b`, 'g'), 'floorUV'),
          vertexShader: `in vec3 position; in vec2 uv; uniform mat4 modelViewMatrix, projectionMatrix; out highp vec2 floorUV; void main(){ floorUV = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }` })));
        const d = r.info.programs.at(-1).diagnostics; if (d && !d.runnable) throw new Error(`the shader does not draw: ${JSON.stringify(d)}`);
      }
      return out;
    }, { shaders, web, eye, pitch, yaw, width, height, fov, tile, step, options });
  } finally { await b.close(); server.close(); }
}

export const shaderOf = (name, source, params) => { const t = tiled(source); return toGLSL(t.hlsl, inputs(t, params), { type: 'float4' }); };

if (process.argv[1]?.endsWith('shader-floor.mjs')) {
  const [name, png, ...rest] = process.argv.slice(2), o = {}; let old;
  while (rest.length) {
    const a = rest.shift(), v = rest.shift();
    if (a === '--web') o.web = v; else if (a === '--options') o.options = JSON.parse(v); else if (a === '--old') old = v; else if (a === '--size') [o.width, o.height] = v.split('x').map(Number);
    else if (['--eye', '--pitch', '--yaw', '--fov', '--tile'].includes(a)) o[a.slice(2)] = Number(v); else throw new Error(`Unknown option ${a}`);
  }
  if (!o.web) throw new Error("Usage: shader-floor.mjs INSTANCE out.png --web 'src/file.js#function' [options]");
  const git = (path) => execFileSync('git', ['show', `${old}:${path}`], { cwd: ROOT, encoding: 'utf8', maxBuffer: 1 << 26 });
  const params = (text) => { const e = Object.entries(JSON.parse(text).materials).find(([k]) => k.endsWith(`/${name}`)); if (!e) throw new Error(`No ${name} in material-map.json`); return e[1].params; };
  const { Size, Bond = 0 } = params(readFileSync(join(ROOT, MAP), 'utf8')); // every joint line of a bond, whichever row it starts on
  o.step = [Bond ? Size[0] * Bond : Size[0], Size[1]];
  const list = [['now', shaderOf(name, readFileSync(join(ROOT, BUILDER), 'utf8'), params(readFileSync(join(ROOT, MAP), 'utf8')))]];
  if (old) list.unshift([old, shaderOf(name, git(BUILDER), params(git(MAP)))]);
  const [web, ...mine] = await floors(list.map((x) => x[1]), o);
  writeFileSync(png.replace(/\.png$/, '-web.png'), Buffer.from(web.png, 'base64'));
  mine.forEach((m, i) => {
    writeFileSync(png.replace(/\.png$/, `-${list[i][0]}.png`), Buffer.from(m.png, 'base64'));
    console.log(`${list[i][0]}: ${m.bands.map((b, k) => `${b.from}-${b.to} m ink ${(b.ink / web.bands[k].ink).toFixed(2)} face ${(b.face / web.bands[k].face).toFixed(2)}`).join(' · ')}`);
  });
}
