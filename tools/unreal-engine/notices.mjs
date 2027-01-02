// Third-party notices for the Windows (Unreal) package (#2245 point 8): node tools/unreal-engine/notices.mjs [--check]
// Writes unreal/Lunden/THIRD_PARTY_NOTICES.md from the web's own attribution files, so the two cannot drift:
// music/CREDITS.md (CC BY 4.0, verbatim), data/fonts/README.md + Kalam-OFL.txt (SIL OFL 1.1, verbatim), the
// terrain licence string in data/elevation.json (Copernicus DEM), Lantmäteriet's elevation points (CC BY 4.0, via
// kart-api.se; docs/references/elevation-hoje-a/) OpenStreetMap (ODbL) for the mapped site, Open-Meteo's weather data (CC BY 4.0, #2608), and the statement in
// models/ATTRIBUTION.md on the models (the figures' heads and skin detail are adapted from MakeHuman, CC0, #3410), and the owner's pictures in textures/ (#2289, PICTURES). --check exits 1 when the committed file is out of date.
// Packaging (#2248) copies the file next to the game executable. Add a section here for every new third-party source.
import fs from 'node:fs';
import path from 'node:path';
import { ROOT } from './sources.mjs';

const OUT = path.join(ROOT, 'unreal/Lunden/THIRD_PARTY_NOTICES.md');
const read = (p) => fs.readFileSync(path.join(ROOT, p), 'utf8').replace(/\r\n/g, '\n').trimEnd();
const demote = (md) => md.replace(/^(#{1,4}) /gm, '##$1 '); // embedded headings below this file's own

/** #2289: the picture files the furnishing materials carry (textures/; the export embeds each in the GLB it is used in).
 *  What each shows and where it comes from, from the comments at its use in src/config.js. Approved by the owner for
 *  the original's Windows version only; never for the public downstream copy. */
export const PICTURES = [
  ['angsgras-sovrum1.jpg', 'meadow-grass picture over the bed in Sovrum 1', 'the owner\'s photo docs/tavla-sovrum1-angsgras.jpg, straightened, reflections painted out (#284)'],
  ['eat-sleep-game-repeat-sovrum2.jpg', 'neon print "EAT SLEEP GAME REPEAT" in Sovrum 2', 'the owner\'s photo docs/tavla-sovrum2-eat-sleep-game-repeat.webp, cropped and straightened (#430)'],
  ['linjeteckning-sovrum1.jpg', 'framed line drawing over the chair in Sovrum 1', 'the motif traced off the owner\'s photo (docs/tavla-sovrum1-linjeteckning.png), laid on paper and mount (#404)'],
  ['matta-blommor-sovrum3.jpg', 'printed rug with a face among flowers in Sovrum 3', 'the owner\'s photo docs/matta-livia-blommor-133x185.jpg, straightened (#3528)'],
  ['miele.jpg', 'framed photo of Miele, the family\'s cat (window board, Övre plan)', 'the owner\'s photo docs/miele-foto-ram.jpg, cropped and straightened (#322)'],
  ['stair-pictures.jpg', 'the four framed pictures on the upstairs stair wall (fikus, akvarell, peace, solros)', 'the owner\'s photos docs/tavla-trappa-*.jpg, cropped and straightened (#220, #233)'],
  ['tavla-akvarell-schaslong.jpg', 'watercolour over the chaise in the living room', 'the owner\'s photo docs/tavla-akvarell-ansikte-foto.jpg, cropped and straightened (#133, #1095)'],
  ['tavla-guld-lila-vardagsrum.jpg', 'gold and purple painting by the TV in the living room', 'the owner\'s photo docs/tavla-guld-lila-40x30.jpg, straightened (#1094)'],
  ['tavla-svartvit-trappan.jpg', 'black and white canvas at the foot of the stair', 'the owner\'s photo docs/tavla-svartvit-trappan.jpg, straightened (#286)'],
  ['teckning-till-mamma.jpg', 'the framed home drawing "Till mamma" in the kitchen', 'a family home drawing, drawn 2 Oct 2026 (#618, #1099, #1883)'],
  ['the-gulag-sovrum2.jpg', 'poster "THE GULAG" in Sovrum 2', 'the owner\'s photo docs/tavla-sovrum2-the-gulag.jpg, cropped and straightened (#694)'],
];

/** #3410: pictures in textures/ that are no wall pictures: the figures' skin detail, credited with the heads (ATTRIBUTION.md). */
export const FIGURE_TEXTURES = ['avatar-skin-desktop.webp', 'avatar-skin-phone.webp'];

/** One `### heading` section of models/ATTRIBUTION.md, verbatim up to `end` (its build instructions are not notices). */
function attribution(heading, end) {
  const [, rest] = read('models/ATTRIBUTION.md').split(`### ${heading}\n`);
  if (!rest) throw new Error(`models/ATTRIBUTION.md has no section "${heading}" (update notices.mjs)`);
  const text = rest.split('\n### ')[0], at = end ? text.indexOf(end) : text.length;
  if (at < 0) throw new Error(`models/ATTRIBUTION.md, "${heading}", no longer says "${end}" (update notices.mjs)`);
  return text.slice(0, at).trim().replaceAll('](../', '](https://github.com/solwation/lunden-3d-apartment/blob/main/');
}

export function notices() {
  const pictureFiles = fs.readdirSync(path.join(ROOT, 'textures')).filter((f) => /\.(jpe?g|png|webp)$/i.test(f)).sort();
  const unlisted = pictureFiles.filter((f) => !FIGURE_TEXTURES.includes(f) && !PICTURES.some(([name]) => name === f));
  if (unlisted.length) throw new Error(`textures/ has pictures without a notice entry in PICTURES: ${unlisted.join(', ')}`);
  const elevation = JSON.parse(read('data/elevation.json'));
  const models = fs.readdirSync(path.join(ROOT, 'models')).filter((f) => f.endsWith('.glb')).sort();
  return `# Third-party notices — Lunden for Windows

GENERATED by \`tools/unreal-engine/notices.mjs\` from the web version's attribution files (#2245); do not edit by hand.
Ships with the Windows package (#2248). Repository: https://github.com/solwation/lunden-3d-apartment

## Music (Creative Commons Attribution 4.0)

Embedded verbatim from \`music/CREDITS.md\` (links in it are relative to the repository's \`music/\` folder).

${demote(read('music/CREDITS.md'))}

## Font: Kalam (SIL Open Font License 1.1)

${read('data/fonts/README.md')}

\`\`\`text
${read('data/fonts/Kalam-OFL.txt')}
\`\`\`

## Menu fonts: Selawik and Gelasio (SIL Open Font License 1.1)

The start and pause menu (#3122) is set in Selawik (https://github.com/microsoft/Selawik) and Gelasio
(https://github.com/SorkinType/Gelasio), unchanged.

\`\`\`text
${read('tools/unreal-engine/ui-art/fonts/Selawik-OFL.txt')}
\`\`\`

\`\`\`text
${read('tools/unreal-engine/ui-art/fonts/Gelasio-OFL.txt')}
\`\`\`

## Menu icons: Noto Emoji (SIL Open Font License 1.1)

The small pictures on the menu's buttons and on the daily task cards (the fishing rod and the light bulb) and those of the
statistics and the medals are from Noto Emoji (https://github.com/googlefonts/noto-emoji), unchanged but for size and, on a
medal that is not won yet, its colours.
Copyright 2013 Google LLC. Licensed under the repository's LICENSE file, below; its README names the Apache License 2.0
(https://www.apache.org/licenses/LICENSE-2.0) for the image files.

\`\`\`text
${read('tools/unreal-engine/ui-art/icons/LICENSE.txt')}
\`\`\`

## Symbol font: DejaVu Sans Bold (Bitstream Vera licence)

The check marks on the task note use DejaVu Sans Bold (https://dejavu-fonts.github.io/), unchanged (#3158). The heart over
other players' names (#3081) is drawn with a copy renamed "Lunden Heart", in which one character shows the heart's glyph.

\`\`\`text
${read('tools/unreal-engine/ui-art/fonts/DejaVu-LICENSE.txt').replace(/[ \t]+$/gm, '')}
\`\`\`

## Inventory icons: Twemoji (CC BY 4.0)

The pictures of the carried things in the inventory row (\`tools/unreal-engine/inventory-icons/\`) are from Twemoji
(https://github.com/jdecked/twemoji). Copyright Twitter, Inc. and other contributors. The graphics are licensed under CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/); some are drawn from Twemoji's SVG files at 72 x 72 pixels, the others are
its own PNG files, unchanged.

## Terrain: Copernicus DEM GLO-30

The ground levels (\`data/elevation.json\`, ${elevation.source}) are used under the Copernicus DEM licence:

> ${elevation.licence}

Contains modified Copernicus data.

## Elevation points: Lantmäteriet

River and road height checks (\`docs/references/elevation-hoje-a/\`) use Lantmäteriet's Markhöjdmodell (1 m grid,
RH 2000) via the kart-api.se point API: © Lantmäteriet, licensed under CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/).

## Map data: OpenStreetMap

Building footprints, roads, paths and other site geometry (\`SITE\` in \`src/config.js\`, snapshots in
\`docs/references/\`) are derived from OpenStreetMap data: © OpenStreetMap contributors, available under the Open
Database License (ODbL) 1.0 (https://www.openstreetmap.org/copyright).

## Weather data: Open-Meteo

The real weather (#2608: the launcher fetches the site's hourly weather for the game, as the web does, #674) is
weather data by Open-Meteo.com (https://open-meteo.com/), licensed under CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/); only the site's coordinates and the dates are sent.

## Pictures in the apartment (\`textures/\`)

The pictures on L1007's walls and the cat's photo frame are the apartment owner's own photographs of the family's
pictures, retouched for the game, and one family home drawing. They are included in this Windows version
with the owner's approval (#2289) and are not licensed for any other use; the artworks they show remain their
makers' work. Not part of the public web copy.

${PICTURES.map(([file, what, origin]) => `- \`textures/${file}\`: ${what}. Source: ${origin}.`).join('\n')}

## Figures' heads and skin: MakeHuman (CC0 1.0)

The players' heads, Olof's portrait and the skin detail in ${FIGURE_TEXTURES.map((f) => `\`textures/${f}\``).join(' and ')} are adapted from
MakeHuman's CC0 1.0 data (https://creativecommons.org/publicdomain/zero/1.0/). Verbatim from \`models/ATTRIBUTION.md\`:

#### Olofs porträtt

${attribution('Olofs porträtt')}

#### Gemensamma avatarhuvuden

${attribution('Gemensamma avatarhuvuden', 'Metoden att klippa ut huvudet')}

#### Huddetaljer på avatarhuvuden

${attribution('Huddetaljer på avatarhuvuden', 'Källarkiven publiceras')}

## 3D models

Apart from the figures' heads above, every model file (${models.filter((m) => !m.startsWith('olof-portrait')).map((m) => `\`${m}\``).join(', ')})
and all generated geometry are the project's own work, exported from its JavaScript recipes (\`models/ATTRIBUTION.md\`).
No other third-party model, texture pack, Fab/Marketplace or Starter Content asset is included.
`;
}

const text = notices();
if (process.argv.includes('--check')) {
  const ok = fs.existsSync(OUT) && fs.readFileSync(OUT, 'utf8').replace(/\r\n/g, '\n') === text;
  console.log(ok ? `${path.relative(ROOT, OUT)} is current` : `${path.relative(ROOT, OUT)} is OUT OF DATE: run node tools/unreal-engine/notices.mjs`);
  process.exit(ok ? 0 : 1);
}
fs.writeFileSync(OUT, text);
console.log(`wrote ${path.relative(ROOT, OUT)} (${text.length} chars)`);
