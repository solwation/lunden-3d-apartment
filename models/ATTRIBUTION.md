# 3D Model Attributions

The Windows package's notices quote this file. After editing it (or `music/CREDITS.md`,
the font licences or `data/elevation.json`) run `node tools/unreal-engine/notices.mjs`
and commit `unreal/Lunden/THIRD_PARTY_NOTICES.md` with the change (#3442, #3458).

These are project-authored exports unless a row states otherwise. The original
migration issue numbers describe provenance, not a general rendering, loading or
memory improvement. Current consumers may retain procedural fallbacks and apply
their own materials/poses. Raw GLB mesh counts and file bytes are not submitted
draw counts, total GPU memory or hardware frame-rate measurements. The earlier cat
performance recommendation is superseded by
[the source-bound correction](../docs/development/rigged-cat-evaluation.md).

- `cat-rigged.glb` (#1918 surfaces on the #1910 recipe, replacing #1892/#1894): Project-authored neutral articulated Mesh hierarchy exported from the established `src/cat.js` recipe by `tools/buildcatglb.mjs` (56,324 bytes). The legacy filename is retained; this is not the former Peiffer Innovations SkinnedMesh. Loading substitutes only matching immutable geometry buffers; original per-breed/kitten transforms, coat/eye materials and washing/walking/petting/eating/held/climbing poses remain authoritative. No personal Miele image/map or visitor hand is embedded. Authored tapered skull/torso, curved ears and recessed eyes share immutable buffers; chest/blaze use vertex colour on continuous surfaces. Current scoped fixture submits 22 cat mesh calls/2,672 triangles with open eyes, 20/2,512 closed; historical #1910 was 24/10,008 open. Generic GLB contains no personal coat map. No hardware frame-rate or total GPU-memory claim is made.
- `squirrel-rigged.glb` (#1920 surfaces on the #1908 restoration): Project-authored neutral squirrel exported from the shared `src/squirrels.js` recipe by `tools/buildsquirrelglb.mjs` (147,840 bytes). A continuous tapered trunk/head and closed, curved plume with shallow fur flow replace the older overlapping spheres/locks. The established 25 bones, seven tail joints and five clips (`idle`, `run`, `flick`, `climb`, `eat`) remain authoritative. Runtime near/far surfaces preserve all ten palettes, widths, scales and pale tail tips, using vertex colours without a fur texture. Current submitted cost is one draw and 3,062/1,228 triangles per near/far squirrel; historical #1908 was already one draw, 3,382/1,396 triangles and 229,824 asset bytes. No three-to-one draw-call or hardware frame-rate improvement is claimed. Retained fallback/morph buffers and the separately loaded neutral resource are accounted for in `docs/verification/1920/README.md`.
- `duck-rigged.glb` (#1896, corrected #1909, refined #1921): Project-authored mallard surface exported by `tools/buildduckglb.mjs`, currently 60,324 bytes. Central DUCK_SURFACE profiles provide tapered head/bill, continuous breast/neck overlap, folded wings, low tail and webbed feet, with restrained sex-specific vertex plumage. Live GLB, missing-asset fallback and collection use the same surface recipe: one material/draw and 1,312 triangles per bird. Existing 14 bones, 5 clips and exact neutral bill contact remain. No texture or personal image. Historical #1909 live forms were 960/896 male/female triangles; old fallback was 640. See `docs/verification/1921/README.md` for raw/retained costs and measurement limits.
- `avatar-rigged.glb` (#1899, corrected #1907, refined #1916): Project-authored neutral avatar exported from `src/avatar.js`'s shared per-look recipe, with Olof's correctly bound 15-bone armature and 6 standalone inspection clips (`idle`, `walk`, `run`, `crouch`, `wave`, `sit`). The current continuous limb/head/garment surfaces preserve the supported appearances, private vertex-color palette and gameplay IK, with one SkinnedMesh and no replacement texture atlas. The current asset is 2,044,944 bytes (the #1907 correction was 1,813,152 bytes); no loading, memory or frame-rate improvement is claimed. See `docs/verification/1916/README.md` for bounded runtime costs and verification limits.
- `pony-rigged.glb` (#1897, corrected #1906, refined #1919): Project-authored pony loft exported by `tools/buildponyglb.mjs`, currently 140,088 bytes. Rounded/interpolated torso, neck/head/muzzle, flush eyes/nostrils and tapered mane/tail surfaces retain the existing 22-bone armature, inverse binds, 5 clips (`idle`, `walk`, `graze`, `watch`, `pet`) and per-animal coat/star atlas. Authored normals are preserved across UV palette boundaries. One material/draw and 2,652 triangles per pony; two actual consumers share 120,632 bytes of native attribute/index views (historical #1906: 1,080 triangles and 52,856 bytes). Retained procedural fallback geometry and GLB download bytes are separate costs; no hardware frame-rate or total GPU-memory saving is claimed. No personal photo is embedded. See `docs/verification/1919/README.md` for comparable views and limits.
- `car-megane.glb` & `car-parked.glb` (#1898): Project-authored vehicle exports consumed by `src/carmodel.js`: Renault Mégane E-Tech with four opening door pivots, rotating wheels and the existing cabin/materials, plus parked-car geometry for the existing four instanced material groups in `streetlife.js`. Procedural fallback paths remain. Whole-model and actual-consumer review in [#1905](../docs/verification/1905/README.md) found no demonstrated shape regression; it does not establish a rendering, startup or memory improvement from the format change.
- `bicycle.glb` (#1901, frame corrected #1912): Project-authored Swedish city bicycle with a continuous low step-through frame, mudguards, carrier, spokes, pedals and tyres in near/far LODs. `src/streetlife.js` supplies the loaded geometry or its procedural fallback to bicycle consumers, including the rideable proxy. [#1912](../docs/verification/1912/README.md) records the corrected frame and actual placements; no measured startup, memory or frame-rate saving is claimed.
- `fish-generic.glb` (#1922 surfaces on #1911): Project-authored neutral roach surface exported by `tools/buildfishglb.mjs --fish-only` (44,576 bytes), with the established five-bone rig and two inspection clips (`swim`, `idle`). The runtime uses one instanced object with six authored species targets from `fishsurface.js`, packed position/oct-normal attributes, one material and the existing room clock; no per-fish skinning or mixers are used. Matching neutral position/index views are shared; missing/older assets retain the complete six-species source path. The live batch is 411 triangles per filled instance and retains the existing two transparent DoubleSide passes (822 submitted triangles per filled fish); historical #1911 was 433 and two passes. Caught/binder surfaces use one draw and 743/743/743/847/879/743 triangles, with cached vertex colours and no new texture. The generic remote held-category proxy uses the same recipe at 161 triangles/one draw with a separate 5,754-byte cache and the exact legacy hand envelope. Asset size, retained geometry, measured timing and limitations: `docs/verification/1922/README.md`. No hardware FPS or load-time gain is claimed.
- `shark.glb` (#1902/#1911, surfaces #1926): Project-authored shark body/curved dorsal profile exported with `tools/buildfishglb.mjs --shark-only`, 125,736 bytes. The landed and binder body intentionally lacks the removed first dorsal; `Shark_whole` is a separate intact inspection alternative. Shared source provides head/gills/swept fins/asymmetric tail, 852 triangles for the carcass and 66 for world/held fin, one draw each. The 660-triangle skeleton is unchanged. Swimming keeps five actual shark passes (including the two transparent wake passes); its existing dark shape shares flattened body buffers. Remote held-category fin uses the same profile in a separate 1,836-byte cache and unchanged legacy envelope. No new texture/light/per-frame geometry or protocol is introduced. Alternative GLB meshes are not simultaneous draw costs; retained views, file bytes and bounded timings are separate in `docs/verification/1926/README.md`. No hardware FPS or startup-speed gain is claimed. Original-only gameplay content.
- `santa.glb` (#1903, refined #1923): Project-authored original-only Christmas guest, exported by `tools/buildfiguresglb.mjs --santa-only` from the shared `src/santasurface.js` / `SANTA.surface` recipe; 612,804 bytes. Profiled jaw/nose/coat, separate fingers/thumbs, restrained beard/cloth vertex shading and continuous bent trouser surfaces retain the original seated/sleeping alternatives, arm pivots, blush ranges and tumbler. The actual seated GLB consumer submits 6 mesh passes / 4,932 triangles; sleep adds the existing separate text sprite and hides the glass. Missing-asset and late-load fallback use the same authored surfaces. No external model, image, texture, new light or simulation is introduced. Historical #1903 GLB size was 572,944 bytes; raw alternatives are not simultaneous live draws. See `docs/verification/1923/README.md` for retained costs and measurement limits.
- `pingping.glb` (#1903, sewn surface #1927): Project-authored original-only cushion, following the retained `docs/pingping-pingvinkudde.jpg` product reference. `src/pingpingsurface.js` / `PINGPING.surface` now share the rounded body, shallow panel/stuffing gathers, original face expression, flippers and feet between export and loaded/missing/late runtime paths. `tools/buildpingpingglb.cjs` exports the intended face atlas and one shared 256px short-pile normal map through browser canvas; 519,856 bytes versus the historical 152,308-byte geometry/white-face export. Full visible model remains four calls / 4,168 triangles / 147,888 native geometry bytes. Embedded PNGs increase transfer size; no loading-time, total-memory or hardware-FPS improvement is claimed. No photo is embedded, no external asset/licence, fur layer, cloth simulation or light is added. See `docs/verification/1927/README.md` for exact cache/texture, fallback, collection and held/hug accounting.

### Olofs porträtt

`olof-portrait-desktop.glb` och `olof-portrait-phone.glb` använder Olofs figur från Untappdbolagets bar med ägarens tillstånd. Den anpassade modellen, de målade detaljerna, ansiktsrörelserna och den bearbetade hudtexturen kommer från Untappdbolaget vid `e57b847c7d1ca51a0e27b324b35154901ca63d88`. Grundmeshen är MakeHumans hm08 (CC0 1.0). Exportören finns i `tools/build-olof-portrait.mjs`.

### Gemensamma avatarhuvuden

`avatar-head-desktop.bin` och `avatar-head-phone.bin` (#3396) bygger på
[MakeHumans data vid a8bc2d54ff0ac92e78ff71431b1023eda42bf482](https://github.com/makehumancommunity/makehuman/tree/a8bc2d54ff0ac92e78ff71431b1023eda42bf482/makehuman/data).
Grundformen hm08 i `3dobjs/base.obj`, formerna i `targets/macrodetails/` och
`targets/head/head-fat-{incr,decr}.target` är CC0 1.0 enligt
[licensen, avsnitt C](https://github.com/makehumancommunity/makehuman/blob/a8bc2d54ff0ac92e78ff71431b1023eda42bf482/LICENSE.md).
Bygget läser datafilerna direkt. Ingen programkod från MakeHuman eller personmodell från baren ingår.
Sedan #3440 läser och blandar [Foundrys human.ts](../src/realism-foundry-3d/human.ts)
grundformen och målformerna och delar ytorna i trianglar. Koden är
[MIT-licensierad](../src/realism-foundry-3d/LICENSE). [Leveransprovet](../docs/verification/3440/README.md)
visar vilka delar som används i bygget. Sedan [#3450](../docs/verification/3450/README.md)
hanterar `humanBuilder` också målformernas sökvägar, vikter och cache i minnet.
Lunden väljer proportionerna och läser de låsta filerna.
Metoden att klippa ut huvudet och använda ögonens hjälppunkter bygger på Untappdbolagets
`scripts/lib/people-build.ts` och `scripts/build-fitted-heads.ts` vid `a37565aea9a5388d0638641841a003a692da4a83`.

Kör från projektroten med Node 24.18.1 på Linux. Mobilens förenkling använder meshoptimizer 1.1.1.

```sh
npm install --prefix /tmp/lunden-heads --no-save meshoptimizer@1.1.1
export NODE_PATH=/tmp/lunden-heads/node_modules
node tools/build-avatar-heads.mjs
NO_NETWORK=1 node tools/build-avatar-heads.mjs --check
```

Bygget hämtar saknade filer från den låsta versionen och sparar dem under
`$XDG_CACHE_HOME/untappdbolaget/makehuman/<commit>` (normalt i `~/.cache`).
`HM_DATA` kan peka direkt på en lokal kopia av `makehuman/data`. `--check` jämför filerna utan att skriva över dem.

### Huddetaljer på avatarhuvuden

`textures/avatar-skin-{desktop,phone}.webp` (#3397) innehåller lokal ljushetskontrast
från åtta MakeHuman-bilder. Varje motsvarande rad i [paket 01](https://static.makehumancommunity.org/assets/assetpacks/skins01.html)
och [paket 02](https://static.makehumancommunity.org/assets/assetpacks/skins02.html)
har kontrollerats separat. Bygget kräver att namn, skapare, nod och CC0 fortfarande
stämmer och verifierar arkivets SHA-256 innan någon bild packas upp.

| Paket | Nod | Skapare | Bildkälla i paketet | Licens |
|---|---:|---|---|---|
| 01 | 1578 | OnlyTheGhosts | onlytheghosts_young_eurasian_female | CC0 |
| 01 | 1133 | MargaretToigo | toigo_light_skin_female_bronze | CC0 |
| 01 | 1579 | OnlyTheGhosts | onlytheghosts_middle_aged_eurasian_female | CC0 |
| 01 | 1580 | OnlyTheGhosts | onlytheghosts_old_eurasian_female | CC0 |
| 02 | 1136 | MargaretToigo | toigo_light_skin_male_bronze | CC0 |
| 02 | 850 | Mindfront | mindfront_aksel_skin | CC0 |
| 02 | 526 | Mindfront | mindfront_skin_male_african_middleage | CC0 |
| 02 | 1581 | OnlyTheGhosts | onlytheghosts_old_eurasian_male | CC0 |

Källarkiven publiceras som zip-filer. [Byggskriptet](../tools/build-avatar-skin.mjs)
anger exakta PNG-filer och låser följande utgåvor.

- [skins01_cc0.zip](https://files.makehumancommunity.org/asset_packs/skins01/skins01_cc0.zip) `7495ab99287053bd19ff1636114e64b608994d9f7437fea6cc75ea387f96dba9`
- [skins02_cc0.zip](https://files.makehumancommunity.org/asset_packs/skins02/skins02_cc0.zip) `1613f1ef3afca53094511d26620ed7cf1d2dedc29ed3d384d60bdebe250698ae`

Metoden att skilja detalj från grundton är inspirerad av Untappdbolagets
`scripts/build-bar-faces.ts` vid `a37565aea9a5388d0638641841a003a692da4a83`.
Bygget läser UV-koordinater ur samma hm08-version som ovan, projicerar på
grundhuvudet och sparar förhållandet till en lokalt utjämnad gråbild.
Hårfästen tonas bort och endast gemensam kontrast från ansiktets två sidor
används för Aksel, som har påmålade skador. Inga källbilder följer med spelet.

Kör som ovan med curl och Python 3 (zipfile). Licenssidorna och paketen
sparas under `~/.cache/lunden/skins` eller i `HM_SKINS`.

```sh
npm install --prefix /tmp/lunden-heads --no-save meshoptimizer@1.1.1 sharp@0.33.5
export NODE_PATH=/tmp/lunden-heads/node_modules
node tools/build-avatar-heads.mjs --skin
NO_NETWORK=1 node tools/build-avatar-heads.mjs --skin --check
```
