#!/usr/bin/env node
// #3467: draw a Custom node's HLSL as a picture on a computer without Unreal.
//
//   node tools/unreal-engine/shader-picture.mjs FILE out.png [--name CONSTANT] [--size 384x216] [--type float3|float4|float]
//        [--set Name=1,2,3 ...] [--shown] [--sheet Name=0,1,2]
//
// FILE is an .hlsl file (a Custom node's body, structs first) or a .py builder with --name naming its string constant.
// UV (0-1, y down as in a material on an imported plane: --flip-v turns it) varies over the picture; every other input gets
// its value from --set. --sheet draws one column per value of an input. The result is taken as linear light and stored as sRGB;
// --shown first applies the locked exposure and the Neutral curve, so an emissive colour looks as in the game.
// HLSL -> SPIR-V (glslangValidator, glslang-tools) -> GLSL (spirv-cross) -> WebGL2 in headless Chromium (Playwright).
// It shows the shader alone: no lights, textures, TSR or bloom, and Unreal's own functions are not available.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

export const GAIN = 2 ** 2.55; // river_material.display_gain(): build_lighting.EXPOSURE_BIAS

function constant(file, name) {
  const code = 'import ast,sys\nk={}\nfor n in ast.parse(open(sys.argv[1],encoding="utf-8").read()).body:\n'
    + ' if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name):\n'
    + '  try: k[n.targets[0].id]=eval(compile(ast.Expression(n.value),"c","eval"),{"__builtins__":{}},dict(k))\n  except Exception: pass\n'
    + 'sys.stdout.write(k[sys.argv[2]])';
  return execFileSync('python3', ['-c', code, file, name], { encoding: 'utf8' });
}

/** A node's helper structs as plain functions and globals: [helpers, body]. glslang does not convert arguments (0xff0000 to uint)
 * for a struct's own functions; Unreal's compiler does. Works while each struct has one instance, as the builders write them. */
export function flatten(code) {
  let helpers = '', at;
  while ((at = /\bstruct\s+(\w+)\s*\{/.exec(code))) {
    let depth = 1, end = at.index + at[0].length;
    const from = end;
    for (; depth; end++) { if (end >= code.length) throw new Error(`struct ${at[1]} is not closed`); depth += { '{': 1, '}': -1 }[code[end]] ?? 0; }
    let inside = code.slice(from, end - 1), level = 0;
    inside = inside.split('\n').map(line => { // only the struct's own variables become globals
      const field = level === 0 && /^\s*(?!static|return)[\w]+\s+[^()]*;\s*(\/\/.*)?$/.test(line);
      for (const c of line) level += { '{': 1, '}': -1 }[c] ?? 0;
      return field ? line.replace(/^\s*/, '$&static ') : line;
    }).join('\n');
    // what comes before the struct is its constants when nothing but `static const` and the like is there, otherwise the node's own code
    const before = code.slice(0, at.index), own = before.replace(/\/\/.*|static const[^;]*;|#.*/g, '').trim();
    helpers += (own ? '' : before) + inside;
    code = (own ? before : '') + code.slice(end).replace(/^\s*;/, '');
    const made = [...code.matchAll(new RegExp(`\\b${at[1]}\\s+(\\w+)\\s*;`, 'g'))];
    if (made.length !== 1) throw new Error(`struct ${at[1]} has ${made.length} instances; only one can be drawn`);
    code = code.replace(made[0][0], '').replace(new RegExp(`\\b${made[0][1]}\\.`, 'g'), '');
  }
  return [helpers, code];
}

/** The node's code as a WebGL2 fragment shader. `inputs` = { Name: number | number[] }; UV comes from the picture. */
export function toGLSL(code, inputs = {}, { type = 'float3', shown = false, flipV = false } = {}) {
  const [structs, main] = flatten(code);
  const list = Object.entries(inputs).map(([n, v]) => [n, [v].flat()]);
  const width = n => n === 1 ? 'float' : `float${n}`;
  const args = [`float2 UV`, ...list.map(([n, v]) => `${width(v.length)} ${n}`)].join(', ');
  const values = [flipV ? 'float2(uv.x, 1.0 - uv.y)' : 'uv', ...list.map(([n, v]) => v.length === 1 ? `float(${v[0]})` : `${width(v.length)}(${v})`)].join(', ');
  const rgb = { float: 'n.xxx', float3: 'n', float4: 'n.rgb' }[type];
  const hlsl = `${structs}\n${type} node(${args})\n{\n${main}\n}
float3 neutral(float3 c) { float x = min(c.r, min(c.g, c.b)), o = x < .08 ? x - 6.25 * x * x : .04; c -= o;
  float p = max(c.r, max(c.g, c.b)); if (p < .76) return c; float d = .24, n = 1.0 - d * d / (p + d - .76); c *= n / p;
  return lerp(c, n, 1.0 - 1.0 / (.15 * (p - n) + 1.0)); }
float4 main(float2 uv : TEXCOORD0) : SV_Target
{
  ${type} n = node(${values}); float3 c = ${rgb};
  ${shown ? `c = neutral(max(c, 0.0) / ${GAIN});` : ''}
  c = saturate(c);
  return float4(lerp(c * 12.92, 1.055 * pow(max(c, .0031308), 1.0 / 2.4) - .055, step(.0031308, c)), 1.0);
}`;
  const dir = mkdtempSync(join(tmpdir(), 'shader-'));
  try {
    writeFileSync(join(dir, 'a.hlsl'), hlsl);
    try { execFileSync('glslangValidator', ['-D', '-S', 'frag', '-e', 'main', '-V', '-o', join(dir, 'a.spv'), join(dir, 'a.hlsl')], { encoding: 'utf8' }); }
    catch (e) { throw new Error(`the HLSL does not compile:\n${e.stdout}`); }
    return execFileSync('spirv-cross', [join(dir, 'a.spv'), '--es', '--version', '300'], { encoding: 'utf8' });
  } finally { rmSync(dir, { recursive: true, force: true }); }
}

/** Draws GLSL fragment shaders side by side in `page`; returns the PNG as a Buffer. */
export async function draw(page, shaders, w, h) {
  const url = await page.evaluate(({ shaders, w, h }) => {
    const sheet = Object.assign(document.createElement('canvas'), { width: w * shaders.length, height: h }), out = sheet.getContext('2d');
    shaders.forEach((fragment, i) => {
      const canvas = Object.assign(document.createElement('canvas'), { width: w, height: h });
      const gl = canvas.getContext('webgl2', { preserveDrawingBuffer: true, antialias: false });
      const varying = /in (?:highp |mediump )?vec2 (\w+);/.exec(fragment)?.[1] ?? 'uv';
      const vertex = `#version 300 es\nout vec2 ${varying};\nvoid main(){ vec2 p = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0; ${varying} = vec2(p.x, 1.0 - p.y); gl_Position = vec4(p * 2.0 - 1.0, 0, 1); }`;
      const program = gl.createProgram();
      for (const [kind, text] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment.replaceAll('mediump', 'highp')]]) {
        const s = gl.createShader(kind); gl.shaderSource(s, text); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
        gl.attachShader(program, s);
      }
      gl.linkProgram(program); if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
      gl.useProgram(program); gl.drawArrays(gl.TRIANGLES, 0, 3);
      out.drawImage(canvas, i * w, 0);
    });
    return sheet.toDataURL('image/png');
  }, { shaders, w, h });
  return Buffer.from(url.split(',')[1], 'base64');
}

export async function browser() {
  const require = createRequire(import.meta.url);
  return require('playwright').chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
}

if (process.argv[1]?.endsWith('shader-picture.mjs')) {
  const [file, png, ...rest] = process.argv.slice(2), inputs = {}, opt = { type: 'float3' };
  let name, size = [384, 216], sheet;
  const value = s => { const [k, v] = s.split('='); return [k, v.split(',').map(Number)]; };
  while (rest.length) {
    const a = rest.shift();
    if (a === '--name') name = rest.shift();
    else if (a === '--size') size = rest.shift().split('x').map(Number);
    else if (a === '--type') opt.type = rest.shift();
    else if (a === '--set') { const [k, v] = value(rest.shift()); inputs[k] = v; }
    else if (a === '--sheet') sheet = value(rest.shift());
    else if (a === '--shown') opt.shown = true;
    else if (a === '--flip-v') opt.flipV = true;
    else throw new Error(`Unknown option ${a}`);
  }
  if (!png) throw new Error('Usage: shader-picture.mjs FILE out.png [--name CONSTANT] [--set Name=value] ...');
  const code = file.endsWith('.py') ? constant(file, name) : readFileSync(file, 'utf8').replaceAll('\r\n', '\n');
  const shaders = (sheet ? sheet[1] : [null]).map(v => toGLSL(code, sheet ? { ...inputs, [sheet[0]]: [v] } : inputs, opt));
  const b = await browser();
  try { writeFileSync(png, await draw(await b.newPage(), shaders, ...size)); } finally { await b.close(); }
}
