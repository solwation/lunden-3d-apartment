// #3425: tools/browsertest.sh node tools/unreal-engine/tests/avatar-editor.cjs
// Run the actual customizer's section builders without a server, game, profile or 3D context.
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const kit = require('../../testkit.cjs');
const { editor, choices } = require('../avatar-looks.json');
const root = path.resolve(__dirname, '../../..');

(async () => {
  const browser = await kit.launch();
  try {
    const page = await browser.newPage();
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.origin !== 'http://localhost') return route.abort();
      if (url.pathname === '/') return route.fulfill({ contentType: 'text/html', body: '<!doctype html><meta charset="utf-8"><script type="importmap">{"imports":{"three":"/three/three.module.js","three/addons/":"/addons/"}}</script>' });
      if (url.pathname.startsWith("/three/")) return route.fulfill({ path: path.join(root, "node_modules/three/build", url.pathname.slice(7)) });
      if (url.pathname.startsWith("/addons/")) return route.fulfill({ path: path.join(root, "node_modules/three/examples/jsm", url.pathname.slice(8)) });
      // AvatarPreview imports the shared body and foot solvers through Avatar.
      const solver = /^\/src\/realism-foundry-3d\/(body-shape|foot-contact|hair|patches)\.js$/.test(url.pathname);
      if (!solver && !/^\/src\/[\w-]+\.js$/.test(url.pathname)) return route.abort();
      return route.fulfill({ path: path.join(root, url.pathname) });
    });
    await page.goto('http://localhost/');
    const web = await page.evaluate(async html => {
      const dialog = new DOMParser().parseFromString(html, 'text/html').getElementById('avatar-customizer');
      document.body.append(dialog);
      const { setupAvatarCustomizer } = await import('/src/customizer.js');
      setupAvatarCustomizer({});
      const { AVATAR_EDITOR } = await import('/src/config.js');
      const ids = { 'avatar-height': 'height', 'avatar-build': 'bodyBuild', 'avatar-age': 'age', 'avatar-grey': 'grey', 'avatar-skin-seed': 'skinSeed', 'avatar-faces': 'face' };
      const categories = [...dialog.querySelectorAll('[data-category]')].map(tab => {
        const key = tab.dataset.category, fields = new Map();
        const panel = document.getElementById(tab.getAttribute('aria-controls'));
        for (const el of panel.querySelectorAll('[data-type],input[type=range],#avatar-skin-seed,#avatar-faces')) {
          const key = el.dataset.type ?? el.dataset.shape ?? ids[el.id];
          if (el.tagName === 'SELECT' && fields.has(key)) continue; // one shared metal choice
          if (!fields.has(key)) fields.set(key, { key });
          const f = fields.get(key);
          if (el.type === 'range') Object.assign(f, { kind: 'slider', min: +el.min, max: +el.max, step: +el.step });
          else if (el.tagName === 'SELECT') Object.assign(f, { kind: 'select', values: [...el.options].map(o => +o.value) });
          else if (key === 'face' || key === 'skinSeed') f.kind = key === 'face' ? 'face' : 'next';
          else {
            (f.values ??= []).push(+el.dataset.index);
            const rgb = el.style.backgroundColor.match(/\d+/g);
            if (rgb || key === 'brows') {
              f.kind = 'colors';
              (f.colors ??= []).push(rgb ? '#' + rgb.map(c => (+c).toString(16).padStart(2, '0')).join('') : null);
            } else f.kind = 'buttons';
          }
        }
        return { key, title: tab.textContent, fields: [...fields.values()] };
      });
      return { categories, config: AVATAR_EDITOR };
    }, fs.readFileSync(path.join(root, 'index.html'), 'utf8'));
    // #3470: the web shows every hairstyle as a button of its own; Unreal offers the style digits' own and keeps the others.
    const hair = web.categories.find(c => c.key === 'hair').fields, cuts = hair.shift(), style = hair[0];
    assert.equal(cuts.key, 'haircut'); assert.equal(style.key, 'style');
    style.values = [...cuts.values.filter(v => v % 10 === 0).map(v => v / 10), ...style.values].sort();
    // The goatee and the beard's own colour are kept in Unreal but not offered until its figures grow Foundry's beards (#3482).
    const whiskers = web.categories.find(c => c.key === 'hair').fields, facial = whiskers.find(f => f.key === 'facial');
    facial.values = facial.values.filter(v => v !== 6); whiskers.splice(whiskers.findIndex(f => f.key === 'beard'), 1);
    const { categories, ...config } = editor;
    assert.deepEqual(config, web.config);
    assert.deepEqual(categories.map(({ key, title, fields }) => ({ key, title,
      fields: fields.map(({ title, heading, when, view, ...field }) => {
        if (['buttons', 'colors', 'select'].includes(field.kind)) field.values = choices.find(c => c.key === field.key).values.map(v => field.key === 'brows' && v.value === 9 ? -1 : v.value); // (#3469: 9 is the code's "like the hair", the page's button -1)
        return field;
      }),
    })), web.categories);
    console.log('PASS avatar editor:', categories.length, 'tabs,', choices.length, 'controls,', Object.keys(config.views).length, 'views');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
