// #3428. Offline baseline and post-migration check. Serve the host with three@0.170.0 in node_modules.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const kit = require('./testkit.cjs');
const [url, out] = process.argv.slice(2);

async function measure() {
  const B = await import('/src/avatarbuild.js');
  const gl = document.createElement('canvas').getContext('webgl2');
  const program = gl.createProgram();
  function attach(type, source) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, '#version 300 es\n' + source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(shader));
    gl.attachShader(program, shader);
  }
  attach(gl.VERTEX_SHADER, `
    #define USE_SKINNING
    ${B.BUILD_DECL}
    uniform vec3 point;
    uniform vec4 skinIndex, skinWeight;
    out vec3 result;
    void main() {
      vec3 transformed = point;
      ${B.buildGLSL()}
      result = transformed;
      gl_Position = vec4(result, 1.);
    }`);
  attach(gl.FRAGMENT_SHADER, 'precision highp float; out vec4 color; void main(){color=vec4(0.);}');
  gl.transformFeedbackVaryings(program, ['result'], gl.INTERLEAVED_ATTRIBS);
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  const buffer = gl.createBuffer(), target = gl.TRANSFORM_FEEDBACK_BUFFER;
  gl.bindBufferBase(target, 0, buffer);
  gl.bufferData(target, 12, gl.STREAM_READ);
  gl.enable(gl.RASTERIZER_DISCARD);
  const location = name => gl.getUniformLocation(program, name);
  const rows = [];
  for (const gender of [0, 1]) for (const bodyBuild of [0, 4, 8]) {
    const u = B.buildUniforms(), shape = B.applyBodyShape(u, { gender, bodyBuild });
    for (const [key, uniform] of Object.entries(u)) gl.uniform4fv(location(key), uniform.value);
    for (const [region, x, y, z, bone] of [
      ['waist', .15, 1.15, .12, 1], ['chest', .17, 1.35, .1, 1], ['arm', .24, 1.25, .02, 3],
      ['thigh', .14, .72, .07, 9], ['head', .1, 1.66, .05, 2], ['neck', .09, 1.41, .02, 2],
    ]) {
      let cpu = 0, gpu = 0, error = 0;
      for (const side of [-1, 1]) {
        const p = [side*x, y, z], ids = [bone, 0, 0, 0], weights = [1, 0, 0, 0];
        const delta = B.bodyOffset(p, B.classWeights(ids, weights, y), shape);
        gl.uniform3fv(location('point'), p);
        gl.uniform4fv(location('skinIndex'), ids);
        gl.uniform4fv(location('skinWeight'), weights);
        gl.beginTransformFeedback(gl.POINTS);
        gl.drawArrays(gl.POINTS, 0, 1);
        gl.endTransformFeedback();
        const result = new Float32Array(3);
        gl.getBufferSubData(target, 0, result);
        error = Math.max(error, ...p.map((v, i) => Math.abs(v + delta[i] - result[i])));
        cpu += side * (p[0] + delta[0]); gpu += side * result[0];
      }
      rows.push({ gender, bodyBuild, region, cpu, gpu, error });
    }
  }
  if (gl.getError() !== gl.NO_ERROR) throw Error('WebGL readback failed');
  return rows;
}

async function views() {
  const T = await import('three');
  const { Avatar, loadRiggedAvatarModel } = await import('/src/avatar.js');
  const { avatarLook } = await import('/src/config.js');
  await loadRiggedAvatarModel();
  const r = new T.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  r.setSize(840, 560);
  const shots = { gaps: [] };
  for (const name of ['build', 'step', 'ramp']) {
    const scene = new T.Scene();
    scene.background = new T.Color(0xe4edf3);
    const sun = new T.DirectionalLight(0xfff6ed, 2);
    sun.position.set(1, 4, 5);
    scene.add(sun, new T.HemisphereLight(0xffffff, 0x8795a7, 2));
    const build = name === 'build', step = name === 'step';
    const ground = (x, z) => build ? 0 : step ? (x > 0 ? .18 : 0) : .2*z;
    const h = build ? 1.02 : .37;
    const camera = new T.OrthographicCamera(-1.5*h, 1.5*h, h, -h, .01, 20);
    const centre = build ? .94 : step ? .29 : .19;
    camera.position.set(build ? 0 : step ? -1.6 : 4, centre + .9, step || build ? 4 : 1);
    camera.lookAt(0, centre, 0);
    for (const side of [-1, 1]) {
      const block = new T.Mesh(new T.BoxGeometry(2, .3, 3), new T.MeshStandardMaterial({ color: 0xbb9a75 }));
      block.position.set(side, ground(side, 0) - .15, 0);
      if (name === 'ramp') {
        block.rotation.x = -Math.atan(.2);
        block.position.y = -.15 / Math.cos(block.rotation.x);
      }
      scene.add(block);
    }
    for (const bodyBuild of build ? [0, 4, 8] : [4]) {
      const av = new Avatar({ ...avatarLook('baseline-3428'), bodyBuild, tall: 1, gender: 0, hat: 0 });
      window.resetPoseSeed();
      av.noIdle = true;
      av.object.rotation.y = 0;
      const x = (bodyBuild - 4) * .2;
      av.object.position.set(x, 0, 0);
      scene.add(av.object);
      for (let i = 0; i < 120; i++) av.update(1/60, { speed: 0, groundSpeed: 0,
        motionFrame: [x, 0, 0], groundEnabled: true, ground, floorY: 0, gaitDir: [0, 1] });
      av.object.updateMatrixWorld(true);
      if (!build) for (const foot of [av.bones.footL, av.bones.footR]) {
        for (const z of [-.084, .194]) {
          const sole = new T.Vector3(0, -.05, z).applyMatrix4(foot.matrixWorld);
          const gap = sole.y - ground(sole.x, sole.z);
          if (!Number.isFinite(gap) || Math.abs(gap) > .03) throw Error(name + ' sole gap ' + gap);
          shots.gaps.push({ name, z, gap });
        }
      }
    }
    r.render(scene, camera);
    shots[name] = r.domElement.toDataURL('image/png').split(',')[1];
  }
  return shots;
}

// Use the real mirror renderer without a second copy of the whole world.
// Move the root along a synthetic ramp and sample both feet during stance.
async function mirror() {
  const { AvatarPreview } = await import('/src/avatarpreview.js');
  const { avatarLook } = await import('/src/config.js');
  const { loadRiggedAvatarModel } = await import('/src/avatar.js');
  await loadRiggedAvatarModel();
  const canvas = document.createElement('canvas'), preview = new AvatarPreview(canvas);
  const look = { ...avatarLook('baseline-3428'), gender: 1, tall: 1, hat: 0 };
  const draws = [];
  for (const bodyBuild of [0, 8]) {
    window.resetPoseSeed();
    preview.draw({ ...look, bodyBuild });
    draws.push(preview.avatar.bodyShape.x[1]);
  }
  const image = canvas.toDataURL('image/png').split(',')[1];
  const av = preview.avatar, seen = [0, 0], ground = (x, z) => .2 * z;
  let error = 0;
  for (let i = 0; i < 180; i++) {
    const z = i * .015, y = ground(0, z);
    av.object.position.set(0, y, z);
    av.update(1/60, { speed: .9, groundSpeed: .9, motionFrame: [0, z, 0],
      groundEnabled: true, ground, floorY: y, gaitDir: [0, 1] });
    for (let side = 0; side < 2; side++) if (i > 90 && av.gaitInfo.contact[side]) {
      seen[side]++;
      error = Math.max(error, Math.abs(av.footIK.pitch[side] - Math.atan(.2)));
    }
  }
  preview.dispose();
  return { draws, seen, error, image };
}

(async () => {
  const browser = await kit.launch(), errors = [];
  try {
    for (const phone of [false, true]) {
      const page = await browser.newPage(phone ? {
        viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2,
      } : {});
      page.on('pageerror', e => errors.push(e.message));
      page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
      await page.route('**/*', route => {
        const u = new URL(route.request().url());
        if (u.origin !== url) { errors.push('external request'); return route.abort(); }
        if (u.pathname !== '/baseline') return route.continue();
        return route.fulfill({ contentType: 'text/html', body: '<link rel="icon" href="data:,"><script type="importmap">{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>' });
      });
      // A repeatable blink and hand pose keep unrelated motion out of pixel comparisons.
      await page.addInitScript(() => {
        let seed;
        window.resetPoseSeed = () => { seed = 3428; };
        window.resetPoseSeed();
        Math.random = () => ((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296);
      });
      await page.goto(url + '/baseline');
      fs.mkdirSync(out, { recursive: true });
      const { draws, seen, error, image } = await page.evaluate(mirror);
      console.log(phone ? 'phone' : 'desktop', { draws, seen, error });
      assert(draws[1] > draws[0] && seen.every(n => n > 10) && error < 1e-6);
      fs.writeFileSync(out + (phone ? '/mirror-phone.png' : '/mirror.png'), Buffer.from(image, 'base64'));
      assert.deepEqual(errors, []);
      if (phone) break;
      const data = await page.evaluate(measure);
      fs.writeFileSync(out + '/width.json', JSON.stringify(data, null, 2) + '\n');
      const max = Math.max(...data.map(row => Math.abs(row.gpu - row.cpu)));
      console.log('Widths', data.length, 'max difference (m)', max);
      assert(max < 1e-6 && data.every(row => row.error < 1e-6));
      const { gaps, ...images } = await page.evaluate(views);
      console.log(gaps);
      fs.writeFileSync(out + '/gaps.json', JSON.stringify(gaps, null, 2) + '\n');
      for (const [name, png] of Object.entries(images)) fs.writeFileSync(out + '/' + name + '.png', Buffer.from(png, 'base64'));
      assert.deepEqual(errors, []);
      await page.close();
    }
  } finally { await browser.close(); }
})().catch(err => { console.error(err); process.exitCode = 1; });
