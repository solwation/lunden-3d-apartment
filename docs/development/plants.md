# Plants and pots

Read [CLAUDE.md](../../CLAUDE.md) first for shared workflow rules. Paths in code spans and module maps are relative to the repository root.

Related: [furniture](furniture.md), [graphics](graphics.md), [environment](environment.md).

Entrance wind bounds (#1460): after the final template compression,
`entranceplants.js` invalidates the old windBounds marker and reuses `windShadow`. On desktop the entrance plants fade into one still merged copy beyond 14 – 18 m (#1967, `ENTRANCE_PLANTS.lod`; see [performance](performance.md#distance-lod-with-dithered-crossfade-1958)); their pot/soil/leaf materials are the entrance's own dither-patched clones of the shared planter materials, so the patio planters are untouched.
All four foliage geometries regain the full local XZ shader-clamp margin
`sqrt(2) * .06` metres, independent of compression; repeated setup is idempotent.
Positions, attributes, seeds, programs, materials, physical footprints and proxy
bounds remain unchanged. Production's later `scene.traverse(windShadow)` assigns
the original clones' depth shader as before. This builder belongs to Hus L;
A/B/C have no corresponding entrance-plant group. See [performance](performance.md).

## Module and test map

```text
src/plantwind.js       shared GPU foliage sway (#518): plantWind height/phase/stiffness attributes survive material merges;
                       shared time/power uniforms and matching custom sun-depth shader. Existing plant builders select
                       foliage materials explicitly, leaving pots/soil/decor unchanged. Sill home/own models retain their
                       five/two foliage batches and rebuild wind/shadows after moving or watering.
tools/plantwindtest.html real opening/weather transitions, all plant families, actual WebGL foliage/pot pixel checks,
                       focus brightness compatibility, movement/return and no per-frame vertex uploads.
src/plantpots.js       shared rounded brushed-copper pot geometry/material (#491, #517)
src/foliage.js         leaf-card crowns and branching trunks for the site's trees, shrubs, courtyard plantings/vines and the far
                       southern woodland (#679, FOLIAGE): `lobeGeometry(level)` (core + alpha-tested cards, radial normals, AO
                       vertex colours), `leafMaterial()` (one shared, two-sided, `leafAtlas()` 512 / 256 px), `trunkGeometry()`,
                       `barkMaterial('bark' | 'birch')`; instancing and seasons.js unchanged
src/sitetrees.js       the site's broadleaf trees as grown by Realism Foundry 3D (#3585): placing, month, levels, sorting, wind, shader steps
src/treegrow.js        growing one species, without three.js: one mesh of wood and leaves, limbs only, the pictures
src/treeworker.js      module worker that grows them beside the page
src/treeform.js        which species stands where (`treeSpecies`), one tree's own size, lean and seeds (`treeStand`), and `trunkLayout` /
                       `farTrunkLayout` for the weeping trees and the edge rows that still have lobes (#2131, #3586)
tools/treeformtest.mjs node test: species mix, sizes, limbs that follow the drawn wood, levels, months
src/lod.js             shared distance LOD with a dithered crossfade (#1958): `InstanceLod`, `patchDitherLod`, `lodDepthMaterial`; the
                       site's trees (surroundings.js `trees()`) are its first user, see "Distance LOD of the site's trees" below
tools/lodtest.mjs      node test (#1958): fade/zone/membership math, dither complementarity, buffer packing, seasons interplay
tools/foliagetest.html headless test (#679): every crown batch on the shared leaf material, atlas size, triangles per lobe (≤ the
                       old 80), soft normals, cut-out shadows, branching barked trunks, January bare / July back, leafy pixels
                       (`?lowmem` for the phone profile)
src/entranceplants.js  shared plant templates and door-relative entrance placement on ground and loftgång (#498)
src/boxwood.js         merged evergreen entrance hedge and winter snow caps (#496); shared cached 256 px leaf atlas
src/patiohedge.js      rounded, tapered patio hedge geometry/material (#680), shared by world.js/exterior.js
src/hedgeform.js       shared clipped-hedge form (#1143): dented subdivided body, darker/pinched foot, tone vertex colours, stem shader
src/hedgeclump.js      hedge leaf clumps (#2094): fragment Worley clumps/crevices + normal relief, JS mirror for tests
src/sillplants.js      flower pots on every inner window board (SILL_PLANTS, #136): five merged meshes, a loose item;
                       `userData.pots` / `rebuild(away)` / `potModel` let one pot be lifted out of the merge (#185).
                       #290: big lush plants (`leafShape` leaves; pelargon, orchid, violet, cactus, ivy, basil, monstera,
                       pothos, fern, olive), squeezed short of the blind's pack (`sill.blind`, `clear`) and the reveal;
                       ivy / pothos trail over the board's edge (`trail`; lying flat round the pot once taken)
src/plants.js          SillPot (#185): each window-board pot is a Holdable; its own model is invisible at home, shows (and
                       the merged meshes are rebuilt without it) once taken; the side-table flower and the kitchen shelf's
                       vase / pot plant are plain Things (kind 'plant'); window boards are put-down surfaces too
src/plantpieces.js     #3492: each of these plants as a piece of Möblera om (interactions.md)
tools/planttest.html   headless test: lift pot plants (window board → table, side table → window board, the shelf; the face pot to the
                       dining table and back on its shelf, #343), F home; #559 explicitly excludes café flower removed in #490/436fb82,
                       selects actual upper shelf plant, verifies real interaction targets and reports missing fixtures instead of hanging
```

## Recent implementation notes

Krukväxternas blommor och blad (#985): `src/furniture.js` (`flower`, `pinkFlower`) och fönsterväxterna i `src/sillplants.js` (`pelargon`, `orchid`, `cactus`, `violet`) använder naturtrogna kronblad, blomcentra och bladkurvor i stället för förenklade ellipsoider och icosahedron-blobs:
- `flower` / `pinkFlower` i `src/furniture.js`: två lager välvda blad med mittveck och naturlig hängprofil (via återanvänd `leafShape`), böjda stjälkar med calyx, kupade kronblad (`flowerPetal`) och ståndarcentrum i gult (`heartMat`), med bevarad `windPlant` och `mergeStatic`.
- Fönsterblommor i `src/sillplants.js`: pelargoner med individuella florets och pedicels i umbeldome, orkidéer med 3 foderblad, 2 breda kronblad och kontrastfärgad läpp (labellum), Saintpaulia med 5 sammetslika kronblad och gula dubbelknappar (anthers), samt kaktusblommor med stjärnformiga kronbladslager och ståndarkärna.
- Bevarar batchning, 0 extra draw calls, vattenpåverkan (`tintPot`) och växtsvaj.

Living-room palm (#491): original id/position retained; geometry dimensions scale by 0.8, pot by 0.8 × 0.95 (Ø 30.4 × 34.2 cm, extra reduction is a visual choice). Shared rounded brushed-copper pot: src/plantpots.js. Scaling is baked into geometry, so saved furniture transforms cannot undo the size change.

ZZ plant (#495, resized #517): src/zzplant.js builds 15 tapered curved stems with eight paired glossy oval leaves and a terminal leaf each, using docs/references/garderobsblomma-2026-10-08.jpg for the silhouette. Assumed overall height now 126 cm, exactly twice #495; shared copper pot radius 15.2 cm/height 34.2 cm, also doubled. Smooth 16×8 leaf surfaces retain individual green variations, varied lengths/angles and a fine central/lateral vein bump. Floor corner x .37/z 11.4 and stable movable id are retained. Wall bounds bunch foliage clear of the west wall/BESTÅ/palm; wallExcludedMaterials preserves the round pot/soil dimensions instead of deforming them. Four material draws, ordinary shared layouts/restore. Parameters live in FURNITURE. tools/zzplanttest.html checks dimensions, actual round pot bounds, leaf variation, shared copper, mesh budget, cabinet clearance, movement/cancel/shared save/reload/restore; walktest verifies the patio route.

Entrance boxwood hedge (#496, corrected scope): src/boxwood.js replaces SITE.life.strip low faceted clumps in the existing entrance beds x -46..-10.6/-8.5..5.8, z -3.5..-2.9 (center -3.2), built by streetlife.js. The separate parking hedge SITE.shrubs at z -16.3 is restored exactly to its original round instanced seasonal crowns in surroundings.js. Assumed entrance hedge reaches 58 cm above ground (50 cm body on 8 cm soil), 44 cm deep with 4.5 cm rounded corners. Door-derived gaps include 35 cm extra clearance either side of actual leaf openings; existing portik gap and bed extents remain. All runs merge to two draws: evergreen textured bodies and winter snow caps. Matching collision segments now block foliage but leave entrance routes clear; each carries the hedge's top (y 0.58, a fifth number, streetlife.js) so a jump clears it (#636, player.js `clears`). No patio hedge change. tools/boxwoodtest.html distinguishes both locations, checks our passage via real geometry, seasonal parking shrubs/evergreen entrance boxwood and snow; walktest verifies entrance/traversal routes. Verified views in docs/validation/issue-496/entrance.png (camera 1.3/1.7/-5.1) and restored-parking.png (-4/1.4/-13.6) show both distinct strips.

Entréväxter (#498): `src/entranceplants.js`, byggd av `exterior.js`, placerar 11 krukväxter på markplanet och 11 på loftgången vid de åtta lägenhetsentréerna på varje nivå. `ENTRANCE_PLANTS` samlar visuella antaganden om antal, artval, krukmått och bladproportioner. Uteplatsens `planter` stöder valfria `pot`/`foliageScale`; entréernas tre mallar delar geometri/material och använder vanlig DetailCuller. Blad hålls fria från fasad/dörrar och loftgångens yttre gångfält; krukkropp/stam har marksegment respektive höjdbegränsade takväggar. Golvhöjd från `groundY`/loftgången. Referens och webbläsarvyer: `docs/validation/issue-498/README.md`; `entranceplantstest` och `walktest` verifierar passage, höjder och kollisioner.


Plant care (#553, part of #396): `src/watering.js` adds care targets to existing SillPot, plant Things and movable indoor palm/ZZ roots. Watered ids are saved in `x.watering`; no duplicate inventory of plants. Window soil vertex colours and original leaf/flower arrays change per pot and rebuild the same five material batches; own models receive the same transformation, including when moved or returned home. Other plants clone tagged soil materials once so a wet copper pot cannot darken its neighbor. The shelf face-pot eucalyptus is artificial and refuses water. `tools/wateringtest.html` covers actual touch fill/water, reservation/cancellation, exact dose, independent appearance, movement, reload and reset; `planttest` keeps existing lifting intact. All amounts, visual dryness and can dimensions are game assumptions in WATERING.

Plant wind (#518): `PlantWind` reads actual animation progress from apartment windows and the two `SwingDoor.exterior` leaves; cupboards, internal/portik doors and letter flaps do not drive wind. The largest open fraction gates every potted plant, including outside entrances, patio planters and artificial eucalyptus. Shared Weather.kind/rain/storm strengthens rain/snow/hail with smooth easing. Heights, frequencies, strength and a 6 cm maximum displacement per axis are visual/game assumptions in `PLANT_WIND`, not measured weather. Plant phase/stiffness and slow gusts vary; closed openings eventually give exactly zero movement. Pots, soil, saved positions, care state and interaction geometry remain unchanged. Shader bounds expand only the rendering sphere; footprints and geometry positions are unchanged. Per frame only two uniforms change, no extra meshes/material batches/lights; the zero-wind shader skips sine work. Original material hooks and interaction brightness delegate normally. [Validation](../validation/issue-518/README.md).

Patio fan palm (#524): only FURNITURE's `detailedPalm` planter uses the open 48-segment fibre-clay pot, curved fibrous trunk and 16 ×17 individually folded fan fingers. Dimensions/positions stay at the existing assumptions; small entrance palms retain the cheap template. PATIO.palmDetail centralizes visual assumptions. Four material meshes, two shared 128px bumps, 10,632 triangles, unchanged pot footprint; ordinary wind/shadow attributes retained. `tools/patiopalmtest.html` checks actual open soil, geometry/cost and wall clearance; [before/after and phone view](../validation/issue-524/README.md).

River park (#533): 90 assumed mature deciduous trees constrained to six aerial-derived canopy patches, 95 woody understory clumps and 190 low bank tussocks; sourced paths and a central grass glade remain clear. Reuses surroundings' instanced crowns/trunks and `registerTrees`; persistent angled branches distinguish bare mature trees from poles. Low waterside growth turns dry brown through `registerSeasonal`. All plant feet sample rendered terrain triangles. Counts/species/dimensions are visual assumptions in SITE.riverPark, not an individual-tree survey. [Evidence and seasons](../validation/issue-533/README.md).

ZZ plant regression (#561): `tools/zzplanttest.html` measures bounds and material draws across visible physical meshes, excluding hidden/ghost interaction targets introduced by watering. It retains the actual copper pot dimensions, every visible leaf/stem, cabinet clearance, movement, saved rotation/reload and original restoration.

Roof terraces (#605): `src/terracedecor.js` bakes patio.js `planter` palms / bananas / agaves (the shared cheap templates, cached per pot size and scale) plus its own olive, box/hydrangea, pot-flower, raised-bed and railing-box plants into one merged soft batch for all of Hus L's terraces; their plant-wind attributes survive the merge (`windGeometry` for the new ones, cloth gets zero sway). Foliage is squeezed towards the stem to stay clear of the screens and the set-back wall. See [environment](environment.md).

Patio hedges (#680): `patiohedge.js` reuses boxwood’s cached 256 px grayscale leaf atlas with a lighter green tint, broader leaf repeats and bump. `PATIO.hedge` marks the original 1.1 m height and new rounding, narrower foot and ±3 cm top waves as visual guesses. All L1007/neighbour runs join exterior’s existing hedge batch: one material/mesh, no added lights or draws. Plan extents and original rectangular collision segments remain unchanged; `registerSnow` still turns the material white, hides the colour map in winter and restores it in summer.

Measured with desktop `tools/perfcount.html` before/after #680 on the same scene: patio 109 → 108 calls, 512,661 → 514,965 triangles; overall peak 479 → 478 calls and 922,959 → 925,263 triangles. Texture estimate stays ~301 MB in 303 textures; both runs pass the budgets. These are render counts, not device frame-time measurements.

Leaf-card trees (#679): `src/foliage.js` replaces the flat-shaded icosahedron crowns of the site's trees and pavement shrubs (`surroundings.js` `trees`), the courtyard's plantings and pergola vines (`courtyard.js`, only the two geometry/material lines; the plantings batch is named `courtyard-shrubs`) and the far southern woodland (`southbackdrop.js`). Each lobe (radius 1, instance-scaled exactly as before) is a small lumpy core (a 20-triangle icosahedron with scattered normals and leaf-shaped holes in its texture) inside alpha-tested leaf-cluster cards on a shell, tilted off the tangent plane for a ragged outline; normals point out from the lobe centre (soft shading, no facets), vertex colours darken the underside and inside. Cards are single quads drawn two-sided: the shared material patches `normal_fragment_begin` so a card's back keeps the front's radial normal instead of three's flipped one. One `DataTexture` atlas (512 px desktop, 256 px phone: three leaf clusters + the core cell; a linear tint mask, transparent texels carry the leaf colour so mipmaps get no dark rims) and one white `MeshStandardMaterial` with `alphaTest` and `shadowSide: DoubleSide` — the depth material copies `map`/`alphaTest`, so the crowns cast lacy shadows. Triangles per lobe: tree 60 (phone 56), shrub 48 (phone 40), far 36 (phone 30) — below the old 80 per lobe; the trunks (tapered, open-ended, a leader and three branches into the crown, two of them forked; 64 px tileable bark, white birch bark with dark streaks) are 46 instead of 28. Instance colours and leaf cover are still set by `seasons.js` (`registerTrees`): winter shrinks the crowns to nothing and the branches carry the bare silhouette. Trees do not sway (plant wind is only for the potted plants by open windows, #518). All shapes, counts and colours are visual *guesses* in `FOLIAGE`. #1083: `surroundings.js` `fitCrown` narrows a site-tree lobe (width only; trunk spot and crown height unchanged) whose cards would reach within `FOLIAGE.wallClearance` (0.2 m, *guess*) of a `SITE.blocks` footprint it overlaps in height — the courtyard trees drawn 1.5–2 m from Hus A/B/C (e.g. [−21, 44.4], [−43.3, 44.4]) otherwise grew through the brick and windows (probe: 10 crowns, up to 1.6 m deep, since the leaf-card crowns of #679; Hus L had none). #1723: a far lobe has only 8 (phone 5) cards, so its opaque core showed as a faceted block in the crown from the south street; `FOLIAGE.coreScale.far` (0.62) shrinks the far core and `cardScale.far` (1.4) enlarges its cards (same triangles, same draws; affects `southbackdrop.js` woodland, big trees and #1682 edge trees, which share `lobeGeometry('far')`). Not done: species-specific leaf shapes (one atlas for all), a distance LOD (InstancedMesh draws every lobe at any range; the core and mipmapped cards keep far crowns solid), the roof terraces' `terracedecor.js` balls, the window-sill plants.

Darker, denser canopy (#1804): the Google 3D review set (docs/references/google-3d-2026-11-02) showed the canopy far darker, bluer and denser than the game's light yellow-green crowns. `SEASON.trees` (the one place every registered crown batch takes its colour from through `seasons.js`) has darker, bluer May–September values (summer ≈ hue 0.33, light 0.10–0.12; September no longer yellow-green); spring, autumn and winter months and the `seasons.js` formulas are unchanged (`tools/seasoncrowntest.mjs` still compares the formulas exactly). Size spread, no extra triangles: `SITE.south.treeHeight` / `treeRadius` 7–16 / 2.8–6.4 m (was 8–14 / 3–5, also used by the #1682 edge trees; still below `bigTrees.radius`) and `SITE.riverPark.treeScale` 1.2–2.6 (was 1.35–2.35); positions are unchanged. Density: `SITE.riverPark.infill` adds 36 smaller one-lobe trees in the gaps of six valley patches (`riverpark.js` `parkInfillSpots`, own seed, ≥ 4.5 m from every park tree), built last in `surroundings.js` `trees()` with their own random stream so every older tree and shrub is identical; desktop only (phones, `lowMemory`, get none). The south far-detail batch has no new instances (its ceiling has ~67 triangles of headroom after #1794). All values are *guess*, by eye. [Before/after](../verification/1804/README.md).

Shared hedge form (#1143): `hedgeform.js` `hedgeBody` builds both the patio hedges and the entrance boxwood runs as a subdivided box (`cell` grid, bottom face dropped), rounded at the edges, dented mostly inward by smooth world-space noise (`dent`, `HEDGE` in config.js, all *guess*), pinched and darkened at the foot and varied in tone through vertex colours; leaf UVs are unwrapped so the long edges have no seam. `hedgeMaterial` adds brown stem glimpses in the leaf atlas's dark gaps in the lower 40 % (only while the map is on, so winter snow stays plain). Same draws as before (patio batch 1, boxwood 2); hedge triangles 6 600 → 25 748 in the full scene (4 800 after the cell was coarsened in #1223/#1211, measured in #1972). Hus A/B/C have no hedges; the parking shrubs (SITE.shrubs) are round instanced crowns and unchanged. tools/boxwoodtest.html allows ±1.2 cm dent tolerance on the bed edge.

Hedge leaf clumps (#2094): `src/hedgeclump.js` adds a fragment-only 2D Worley field over each hedge's unwrapped leaf UV (`HEDGE_CLUMP` in config.js, all *guess*: 13 cm clumps on the entrance boxwood, 21 cm on the patio hedges), so the clipped faces read as packed rounded clumps: soft dark crevices between them (darker still in the lower 40 %, `hedgeLow`), lighter clump crowns and a little extra lift on upward faces, plus a matching normal relief through three's `perturbNormalArb`. The tone is divided by the field's mean (computed by the JS mirror at load) and fades back to the old tone at 16–34 m and once a clump spans under ~2 px, so far hedges keep their brightness without shimmer. `hedgeBody`'s fresher top now fades in with the face's slope (`HEDGE.topRise`) instead of a hard step at the rounded edge; positions, normals, UVs and index are unchanged. No new draws, textures, lights or per-frame work; program key `hedge-form-2094` (chained by lampwash). Patio hedges in winter lose the map and stay plain snow; the evergreen boxwood keeps its clumps under the snow caps. The hospital/school car-park hedges are vertex-coloured backdrop boxes (`schoolyard.js`) and are unchanged. Test: `tools/hedgeclumptest.mjs`; browser: `tools/hedgeclump2094browser.cjs`, [before/after](../verification/2094/README.md).


Edge-on leaf cards (#2133): up close a crown's leaf cards seen almost edge-on squeezed their leaves into long sweeping streaks (in still air too, e.g. docs/verification/2101/park-calm.jpg). Diagnosis in the game: the streaks stay unchanged with the atlas at anisotropy 16 and with mipmaps off, so texture filtering is not the cause; it is the cards' geometry. `makeLeafMaterial` (foliage.js) now inserts `LEAF_GRAZE_GLSL` before `alphatest_fragment`: the card's own plane normal from the screen derivatives of `vViewPosition` (the vertex normals are radial), `g` = |cos| to the view ray, alpha × smoothstep(`FOLIAGE.graze.cos`) so alphaTest drops the card below ~0.2; only within `FOLIAGE.graze.near` (18–30 m, at most the phone LOD start) and never on the opaque core (atlas cell 3). It is in every leaf colour material (shared, LOD near/far, wind; program key `foliage-leaves-v2`), not in the shadow depth materials, so shadows, wind, LOD and seasons are unchanged; fragment-only (native vertex compile). From 4 m about a fifth of a tree lobe's card triangles are cut (they were the streaks; the core and the face-on cards keep the crown full). No new draws, textures or uniforms. Test: `tools/leafgrazetest.mjs`; browser: `tools/leafgraze2133browser.cjs`, [before/after](../verification/2133/README.md).

## Distance LOD of the site's trees (#1958)

`src/lod.js` is the reusable helper (API in its header comment and in [performance.md](performance.md#distance-lod-with-dithered-crossfade-1958)).
Since #3585 this serves the weeping trees and other lobes only; the grown trees have their own levels (below).
Trees: every `tree-crowns|trunks|birches <cell>` InstancedMesh keeps its full geometry and gets a dither-LOD material variant
(`lodLeafMaterial`, `lodBarkMaterial`, foliage.js) plus a matching `customDepthMaterial`, so shadows fade like the trees. Two
extra InstancedMeshes, `tree-crowns far` (the existing 36-triangle `far` lobe, #1723's look) and `tree-trunks far` (a 4-sided stem and
the leader, 14 triangles instead of 46, untextured, one instance colour for bark and birch), hold the trees beyond
`FOLIAGE.lod.start`; `InstanceLod` repacks the buffers (near instances to the front of each cell mesh, `count` drawn) when the
camera moved `FOLIAGE.lod.step` m. The zone `FOLIAGE.lod.start..end` (46..54 m desktop, 30..38 m phones, *guess*) is where both levels
draw and the 4x4 Bayer pattern hands the pixels over. `seasons.js` indexes its seeds by instance index, so `InstanceLod` reorders the
seeds array together with the buffers and `applySeason` calls `crown.userData.lod.sync()` to refresh the far copy (colours, bare
winter). `&nolod` (surroundings.js) puts the zone at 1e6 m for A/B measurements; `lod.setRange(a, b)` does the same at run time.
Courtyard plantings, vines, the south woodland and the shared `leafMaterial()` are untouched (they never fade).

## Fixed entrance pots on phones (#1455)

`entranceplantbatch.js` groups only the rigid pot/soil children of the current twenty
L-house entrance records into six exact geometry/material batches. Leaves, their wind
shader/seed, placements, physical meshes and eight-sided collisions stay unchanged.
A/B/C use other builders and have no corresponding source group. The phone-only main
hook runs after Detail construction; desktop rendering is unchanged. Each color render
uses the existing per-source Detail masks and actual visibility, without a new distance
or occlusion rule. Empty batches are invisible. Original masks are restored in finally,
including nested renders and exceptions; source meshes keep answering physical rays.

The color proxies never cast shadows. During the real shadow pass, the original meshes
use their exact captured masks, original materials/cast flags and shadow-camera frusta.
No main-camera selection removes a caster, and no dynamic instance indices enter the
existing shadow tiles. Explicit mixed/all-layer warm draws retain their original policy;
prefilled native buffers let WarmUp compile/upload the instance variant behind its cover.
See [performance](performance.md) and [verification](verification.md) for measured limits.


## Fixed entrance foliage on phones (#1457)

The same narrow adapter opts into the existing26 foliage meshes of20 L-house
entrance plants: four extra geometry/material groups, ten including rigid pots/soil.
Default callers retain the six rigid groups. Materials, plantWind arrays/seeds and
original custom-depth references stay shared. The instanced shader derives phase
from `(modelMatrix * instanceMatrix)[3].xz` before local sway/rotation; the ordinary
mesh branch retains the original phase line. The actual pre-change phone World has
63 wind meshes and no wind instances; A/B/C have no corresponding entrance group.

Original meshes still cast all shadows and answer physical rays with their original
masks/bounds. Color proxies never cast; their own spheres contain full emitted
position boxes expanded by the known local ±PLANT_WIND.maxDisplacement in x/z, then
transformed by the stored instance matrices. They never trust or mutate the source
windBounds flag/sphere: compression has removed that old margin (#1460, separate).
The foliage comparison switch leaves rigid batching active and shows original leaves
when off; per-source near/distance/opaque eligibility and empty-group handling remain.


## Near-trunk bark surfaces (#2081)

`barksurface.js` / `BARK_SURFACE` add one cached linear64×128 RGBA8 map per bark
kind to the existing `barkMaterial`: R for shallow bump shading, G for absolute
roughness. `lodBarkMaterial` shares those textures; the far trunk and all depth
materials remain without these maps. `barkTexture`'s exact colour canvas, RNG stream,
UV/repeat, trunk/branch geometry, instancing, seasonal registration and LOD code stay
unchanged. Data rows are explicitly reversed to match the original canvas upload.

Ordinary bark's smooth furrows follow the old seed's painted vertical marks through a
private mark generator. Birch's independent, gentle height waves keep its dark lenticels
from becoming holes; those marks affect only the matte finish. All strengths/pattern
values are visual guesses. Height-channel span times bumpScale is about1.176mm for bark
and0.147mm for birch (shading only, no displacement); quantized roughness ranges about
.902–.988 and.839–.914 respectively. Mipmaps/filtering quiet the detail with distance.

The two packed maps cost **65,536 base bytes /87,384 bytes including mips** in total.
No geometry, draw, pass, light or per-frame upload is added; existing PBR fragment
sampling increases. The existing native-vertex compile classification remains valid
for site instance compaction. The distant southern woodland has its own plain cylinder
material and is outside this consumer. [Matched production-consumer views and scope](../verification/2081/README.md).


## Leaf atlas colour details (#2085)

`leafrgb.js` adds opaque local tone gradients and two or three pairs of quiet lateral
veins to the existing leaf atlas RGB. Core leaves receive gentler tone variation;
`rib=false` and destination-out core holes never acquire side veins. These are artistic
leaf details, not a measured species model. In ordinary near views the tone variation
is subtle; individual lateral veins are mainly readable close up.

Canvas antialiasing/composition cannot be assumed to preserve alpha byte for byte.
The small startup-only context adapter mirrors the original Canvas calls into a
second colour canvas, applying detail only there. At the existing final readback it
combines detailed RGB with the untouched original alpha before the original flip/
transparent-edge guard. This preserves every512/256alpha byte, core holes and the
fixed196/204/176transparent RGB. No random call or yield is added; the atlas cache,
geometry, materials, instances, seasons, bark and distance LOD remain unchanged.

The extra canvas and full-atlas readback add approximately2MiB at512²/512KiB at256²
of temporary RGBA pixel storage; the detail canvas is reduced to1×1after readback.
There is no per-leaf readback, new GPU texture, sampling, shader, draw, light, pass or
per-frame upload. Actual startup CPU increased in the scoped browser measurement;
[paired consumer views, full-alpha proof, timings and limits](../verification/2085/README.md)
record the cost rather than claiming a free change.

## Site wind sway (#2101)

`src/sitewind.js` makes the outdoor vegetation move in the vertex shader: the site's tree crowns and the shrubs in the same
lobe batches (both LOD levels, `lodLeafMaterial`), the courtyard perennials (`windLeafMaterial()`, its own depth material) and
the river park's reeds and bank tussocks (`siteWindBend` = m above the tuft's foot, mode `bend`). A lobe sways with its tree
(more at its top, scaled by its world height) and its outer cards flutter a little (not on phones); stalks bend by height².
Power 0…1 and direction come from the weather's wind (#2117: `weather.wind`, the real 10 m wind or the seeded draw of
`src/windsim.js`; `windPower(m/s)`; `siteWindPower` — cloud, rain, storm — only without one), both eased in `SiteWind.update`; per frame only three shared uniforms change. Colour and shadow depth use the same GLSL and
uniform objects, so shadows sway alike; the LOD dither, seasons, instancing and collision are untouched, and power 0 leaves
positions exactly as before. Every offset is clamped to `SITE_WIND.maxDisplacement`, registered as a bounded vertex edit
(`vertexcompile.js` `vertexCompileSlack`) that the tight frustum and site instance batch add to their boxes; the culling
spheres grow by the same amount. Still: the lobed trees' trunks, wall vines and the far edge rows (`leafMaterial()`), hedges, and the
potted plants (their own window-driven `PlantWind`, #518). `&wind=power[,seconds]` pins the wind (A/B frames). `siteWind` and
`siteWindOffset` (the shader's JS mirror) are exported for later consumers (#2110). Numbers are *guesses* in `SITE_WIND`.
`tools/sitewindtest.mjs`, `tools/sitewind2101browser.cjs`; [verification](../verification/2101/README.md).


## The site's trees from Realism Foundry 3D (#3585)

Maple, small-leaved lime, oak, birch, cherry and young maple are grown by Foundry's `tree` (parts `tree-parts`, `tree-shape`, `tree-paint`).
Here is only what the home decides. Everything tunable is in `SITE_TREES` (config.js); sizes and zones are *guesses*.

- **Where and how big.** `surroundings.js` `trees()` and `southbackdrop.js` place the trees exactly as before and hand each to
  `siteTrees.add`. `treeSpecies` draws the species from the position (`TREE_FORM.mix`; ordinary trees: maple / lime / oak, 18 % cherries;
  the park's big trees: oak / lime / maple; young street trees: young maple; birches stay birches). One grown tree per species is
  turned, leaned and scaled for every place. A crown near a house is made narrower (`squeeze`).
- **Growing.** `treeworker.js` grows them while the house is built; the page waits for the limbs (the squirrels climb them) and at
  most `wait` seconds for the month's leaves. Without module workers they are grown in the page, one job per task. A new month is grown
  first and put on when every species has it.
- **Levels.** `light` (two meshes per species: wood and leaves), `far` and `distant` (one mesh, the wood at uv -1 in its vertex colours),
  dithered into each other at `zones`. Each mesh holds only the trees in view that no house hides (`occluders`, `occlusion.js`
  `houseScreens`) and then those that only cast a shadow into the view. `sort` runs when the camera moves or turns.
  three uploads an instance buffer once per render-frame number, and the shadow pass has already taken the next one, so `main.js` counts
  `renderer.info.render.frame` up after the sort; without it near trees are drawn a frame late or not at all.
- **Months.** `months` gives the season each month wears; April and May put the cherries in blossom. `cover` is the share of the shuffled leaf
  cards that is drawn, `green` and `deep` move the colour through spring and summer. A tree's own colour is its instance colour.
  Bare twigs are leaf cards with a picture of twigs; far away they cover a share of the pixels.
- **Wind.** Mode `tree` in `sitewind.js`: nothing moves at the foot, the top and the outer limbs the most, wood and leaves alike.
- **For others.** `aoTrees` and `treeForms` list every tree as before. `treeLimbs(tree)` gives the trunk and main limbs in the world.
- **Not yet grown by Foundry (#3586):** the weeping birches and willow, the edge rows, shrubs and understory. They keep `foliage.js` lobes.
- **Unreal** gets one trunk and one crown per tree (`tools/unreal-engine/export-trees.js`), see [Unreal version](unreal.md).

Costs: [performance](performance.md#the-sites-grown-trees-3585). Pictures: [verification](../verification/3585/README.md). The older forms
of #2131 (lobes on a shared trunk) are in Git history.
