# Surface materials per exported zone (#2362)

Part 1 of [#2362](https://github.com/solwation/lunden-3d-apartment/issues/2362): what the web export of
`90bac7150` draws and how the Unreal import treats it. Read from the export and the code only; no editor, browser or
picture comparison was run, so "covered" means a treatment exists, not that it looks like the web.

Regenerate the table with

```
python3 -I tools/unreal-engine/material-inventory.py <export dir> [--keys]
```

Scope: the 12 level zones (not the fixture, the animals, the vehicles or L1007's separate prop zones). A surface is one
glTF primitive drawn by one node, so instanced foliage counts once per node. Families are assigned from the export's
surface class, map name, material key and the rule's target, in that order; a surface gets one family only, so e.g. brick
paving counts as brick and wood with a picture from the GLB may count as `textured (other)`. Treatment: `rule` is a
hand-made material of [material-map.json](../../tools/unreal-engine/material-map.json); `override` is Interchange's
instance changed by `instanceOverrides`; `GLB texture` and `flat factors` are Interchange's instance with or without
the web's picture; `map missing` means the web has a colour map that neither the GLB nor a rule carries (a derived
builder may still replace it). Vertex colours, the season, weather, mirror, facade and river builders act after this.
The sizes, dimensions and tiles that the web and material-map.json mark as *guess* or `assumption` stay marked there.

## Table

Cells: material keys / triangles.

| Zone | Family | rule | override | GLB texture | flat factors | map missing | Hand-made materials |
| --- | --- | --- | --- | --- | --- | --- | --- |
| l1007 | water |  |  |  | 1 / 768 |  |  |
| l1007 | wood | 1 / 24 |  |  |  |  | ParquetEkChalk |
| l1007 | mirror |  | 1 / 95 | 2 / 251 |  | 1 / 96 |  |
| l1007 | glass/translucent | 1 / 156 | 3 / 22152 | 9 / 9028 | 43 / 34700 |  | WindowGlass |
| l1007 | metal | 2 / 14372 |  | 6 / 1332 | 88 / 112890 |  | CopperWire, RailPaint |
| l1007 | tile | 1 / 444 |  |  |  |  | TileHallFloor, TileSplash, TileWall, TileWetFloor |
| l1007 | unlit sign/lamp |  |  | 2 / 6 | 12 / 8744 |  |  |
| l1007 | emissive |  |  | 1 / 80 | 18 / 11024 | 1 / 2 |  |
| l1007 | textured (other) |  |  | 103 / 105432 | 4 / 62576 |  |  |
| l1007 | vertex-coloured (other) |  |  |  | 21 / 133691 |  |  |
| l1007 | plain | 5 / 9722 |  |  | 349 / 501849 |  | CeilingPaint, DoorPaint, FramePaint, RiserPaint, WallPaint |
| l1007-uteplats | paving/asphalt | 1 / 2 |  |  |  |  | ExposedPatioPaving |
| l1007-uteplats | glass/translucent |  | 2 / 400 |  |  |  |  |
| l1007-uteplats | metal |  |  |  | 4 / 33428 |  |  |
| l1007-uteplats | tile | 1 / 72 |  |  |  |  | ScreenWall |
| l1007-uteplats | unlit sign/lamp |  |  |  | 1 / 6560 |  |  |
| l1007-uteplats | textured (other) |  |  | 2 / 3448 | 2 / 2904 |  |  |
| l1007-uteplats | vertex-coloured (other) |  |  |  | 2 / 12660 |  |  |
| l1007-uteplats | plain |  |  |  | 17 / 26748 |  |  |
| l1007-entre | grass | 1 / 7 |  |  |  |  | GrassTerrain |
| l1007-entre | paving/asphalt | 2 / 36 |  |  |  |  | Asphalt, SitePaving |
| l1007-entre | plain |  |  |  | 1 / 91 |  |  |
| hus-l | solar |  |  |  |  | 1 / 144 |  |
| hus-l | roof felt/tile | 1 / 24 |  |  |  |  | RoofFeltHusL |
| hus-l | brick | 1 / 1430 | 1 / 120 |  |  |  | FacadeBrick |
| hus-l | render |  |  |  |  | 1 / 5338 |  |
| hus-l | paving/asphalt | 1 / 260 |  |  |  |  | ExposedPatioPaving, PatioPaving |
| hus-l | wood |  |  | 1 / 68 |  |  |  |
| hus-l | mirror |  |  |  | 1 / 48 |  |  |
| hus-l | glass/translucent | 2 / 288 | 1 / 12 |  | 5 / 1604 |  | StairwellGlass, WindowGlass |
| hus-l | metal | 1 / 18740 | 3 / 17776 | 2 / 24 | 14 / 42128 |  | RailPaint |
| hus-l | tile | 1 / 1380 |  |  |  |  | ScreenWall, StandardTileSplash, StandardTileWall, StandardTileWetFloor |
| hus-l | unlit sign/lamp | 2 / 5664 |  | 9 / 42 | 8 / 1900 |  | StairwellLight |
| hus-l | emissive |  |  |  | 1 / 6804 |  |  |
| hus-l | textured (other) |  |  | 1 / 2632 |  |  |  |
| hus-l | vertex-coloured (other) |  |  |  | 3 / 56577 |  |  |
| hus-l | plain | 5 / 35440 |  |  | 28 / 46092 |  | CeilingPaint, DoorPaint, FramePaint, RiserPaint, WallPaint |
| kvarteret | roof felt/tile | 1 / 198 |  |  |  |  | RoofFeltAHus |
| kvarteret | brick | 2 / 1059 |  |  |  |  | BrickHistoric, FacadeBrickAHus |
| kvarteret | render |  |  |  |  | 1 / 28452 |  |
| kvarteret | paving/asphalt |  |  |  | 1 / 6 |  |  |
| kvarteret | glass/translucent | 2 / 2496 |  | 1 / 182 | 1 / 84 |  | SiteGlass, StairwellGlass |
| kvarteret | metal |  | 3 / 4168 |  | 16 / 108540 |  |  |
| kvarteret | unlit sign/lamp | 2 / 33092 |  | 47 / 17844 | 30 / 101684 |  | StairwellLight |
| kvarteret | textured (other) |  | 1 / 10 | 1 / 792 |  | 1 / 60 |  |
| kvarteret | vertex-coloured (other) |  |  |  | 1 / 576 |  |  |
| kvarteret | plain |  |  |  | 8 / 19052 |  |  |
| gard | gravel | 1 / 6 | 1 / 6346 |  |  |  | GravelCourtyard |
| gard | grass | 1 / 2457 |  |  |  |  | GrassLawn, GrassTerrain |
| gard | brick | 2 / 60 |  |  |  |  | CourtBrickPaving, ExposedPatioPaving |
| gard | paving/asphalt | 2 / 45 |  |  |  |  | Asphalt, SitePaving |
| gard | wood |  | 2 / 13576 |  |  |  |  |
| gard | metal |  | 2 / 7976 | 1 / 8 | 1 / 4024 |  |  |
| gard | unlit sign/lamp |  |  | 1 / 2 | 1 / 816 |  |  |
| gard | vertex-coloured (other) |  |  |  | 1 / 100 |  |  |
| gard | plain |  |  |  | 2 / 624 |  |  |
| omgivning | water | 1 / 1245 |  |  |  |  | RiverFlow |
| omgivning | gravel | 1 / 2216 |  |  |  |  | GravelPark |
| omgivning | grass | 2 / 104546 |  |  |  |  | GrassLawn, GrassStreet, GrassTerrain |
| omgivning | roof seam | 1 / 6 |  |  |  |  | RoofSeam |
| omgivning | brick | 1 / 54 |  |  |  |  | BrickHistoric, ExposedPatioPaving, VillaFacade |
| omgivning | paving/asphalt | 7 / 32468 | 3 / 6008 |  | 2 / 186 |  | Asphalt, AsphaltPatch, Cobbles, SitePaving, StreetKerb, StreetPaving |
| omgivning | wood |  | 1 / 228 |  | 1 / 384 |  |  |
| omgivning | glass/translucent |  |  |  | 2 / 18 |  |  |
| omgivning | metal |  | 11 / 233636 | 1 / 16 | 10 / 52576 |  |  |
| omgivning | textured (other) |  |  |  | 1 / 288 | 3 / 128 |  |
| omgivning | plain | 1 / 60 |  |  | 10 / 5033 |  | StreetZebra |
| vegetation | textured (other) |  |  | 3 / 138950 |  | 3 / 199992 |  |
| vegetation | plain |  |  |  | 2 / 5492 |  |  |
| fond | grass | 1 / 1795 |  |  |  |  | GrassLawn |
| fond | roof felt/tile | 7 / 10422 |  |  |  |  | BackdropCampusRoof, BackdropEastRoof, BackdropHepCatRoof, BackdropKarpRoof, BackdropNorthRoof, BackdropSouthRoof, BackdropWestRoof |
| fond | brick | 3 / 4809 |  |  |  |  | BackdropCampusBrick, BackdropHepCat, BackdropHistoricBrick, BackdropKarpBrick |
| fond | paving/asphalt |  | 1 / 94136 |  |  |  |  |
| fond | metal |  |  |  | 1 / 5254 |  |  |
| fond | unlit sign/lamp |  |  | 1 / 2 | 1 / 16 |  |  |
| fond | vertex-coloured (other) | 1 / 18263 | 1 / 3569 |  | 3 / 74202 |  | RiverEdge |
| fond | plain |  |  |  | 1 / 48 |  |  |
| campus | vertex-coloured (other) |  |  |  | 2 / 1256 |  |  |
| campus | plain |  | 1 / 608 |  |  |  |  |
| paddock | unlit sign/lamp |  |  |  | 1 / 576 |  |  |
| paddock | emissive |  |  |  | 1 / 2786 |  |  |
| paddock | vertex-coloured (other) |  |  |  | 2 / 9118 |  |  |
| utegym | gravel |  |  | 1 / 492 |  |  |  |
| utegym | wood |  |  | 1 / 300 |  |  |  |
| utegym | textured (other) |  |  | 1 / 1076 |  |  |  |
| utegym | vertex-coloured (other) |  |  |  | 1 / 2456 |  |  |
| utegym | plain |  |  |  | 1 / 80 |  |  |

Two `map missing` rows are handled after the import: the `vegetation` leaf cards (`build_vegetation.py` samples the
source atlas) and the lit mirror glass `std_ffffff_r30_m10_e262626_tex` in `l1007` (`mirror_glass.py`). The others
are listed under "Already an open line or issue" or "Missing treatment".

## Covered

A treatment exists and was delivered by an earlier issue (not re-photographed here):

- Walls, ceilings, doors, trims, parquet and tiles in L1007 and the visited flats (#2282, #2442).
- Brick, roof felt, paving, asphalt, cobbles, grass and gravel rules, inside and outside (#2318, #2308, #2433, #2457).
- Vertex colours and unlit signs (#2321, #2424, #2435); furnishing pictures in the GLB (#2289).
- Backdrop facades and roofs, hedges and foliage leaf cards (#2323, #2325, #2281).
- Window, stairwell, site and portico glass (#2454, #2455, #2459); mirrors, including the flats' (#2904, #3110).
- Höje å water and its sun glitter (#2325 and the first part of #2362, `d09bc260e`).
- Snow, frost and wet surfaces (#2783, #2784, #2792, #2798).

## Already an open line or issue

- Solar panels without their cell grid: line `#2788` in [#3096](https://github.com/solwation/lunden-3d-apartment/issues/3096).
  The cause is visible here: `solar-cell-colour` is a `map missing` surface in `hus-l`.
- The sign by the park path is blank: line `#3244` in #3096 (one of the signs under "Missing treatment").
- Miele display without its picture (`std_ffffff_r20_m0_effffff_tex`): line `#2582` in #3096.
- Comments on #2362 itself: stair wood, entrance bench grain, palm trunk bark (bump maps are not exported: tree trunks
  in `vegetation` too), campus window glass, L1004/L1201 taps, sinks and windows. Their current state was not checked.
- River tree shadows [#2718](https://github.com/solwation/lunden-3d-apartment/issues/2718); round living-room mirror
  `#2770`, puddle cover `#2797`, steel room reflections and the black neighbour roof's stripes (rows in
  [#3095](https://github.com/solwation/lunden-3d-apartment/issues/3095) and #3096).

## Uncertain: needs a web and Unreal picture

Ranked. Positions are web coordinates (x east, z south, y up, metres), derived from mesh bounds and not tried.

| # | Zone and object | Question | Eye (x, y, z), view |
| --- | --- | --- | --- |
| 1 | `hus-l` upper white render; `kvarteret` A-C slabs and sills | is Unreal whiter than the web (see below) | (-14, 1.7, -14), south and up, day |
| 2 | `omgivning` standing-seam roof (6 triangles) | do the seams and dull metal read | (-35, 1.7, 75), west and up |
| 3 | `utegym` gravel, timber, padding, steel | textured and vertex-coloured Interchange surfaces, no earlier pair known | (-128, 1.7, 33), west |
| 4 | `gard` gravel and boule court | grain and relief close up | (-18, 1.7, 24), west, 25 degrees down |
| 5 | `kvarteret` A-C light metal sheet and slatted rails | flat metal without the web's environment reflection | (-30, 1.7, 5), south, low sun |
| 6 | `omgivning` concrete bridge | the web's bump relief is not exported | (40, -1.5, 130), west |

## Missing treatment

1. **White render is probably too bright** (`std_ffffff_r99_m0_vc_tex_ds` 28,452 triangles in `kvarteret`,
   `std_fffffe_r110_m0_vc_tex` 5,338 in `hus-l`). `renderMaterial` (`src/rendersurface.js`) divides the colour by the
   grain map's linear mean (about 0.81), and the export drops the map and clamps the colour to 1. The web therefore draws
   about `frameColor` / `HUS_L.render` (linear about 0.87, 0.86, 0.80) and Unreal about white. Fix:
   in `tools/unreal-engine/export-scene.js`, for a `render-albedo` material, write `m.color` times `renderAlbedoMean()`
   (the grain itself is only a few percent). Line `#2779` in #3096 (a light, striped Hus L surface) may be related; not checked. The keys then change, so update the matching `instanceOverrides`,
   `wetKinds` and `start_night.py` entries. Picture 1 confirms it first.
2. **Road signs have no picture** (`omgivning`: bus stop sign, `street-bus-stop-sign`, `streetSignBlades` and other
   sign faces, `std_ffffff_r50_m0_tex`, `r55_m5`, `r60_m0`; 128 triangles). Fix: mark those materials in
   `src/surroundings.js` / `src/street.js` (`m.userData.exportMap = true`) and let `export-scene.js` take `tex` for
   them as it does for furnishings and unlit labels.
3. **Solar panel cells** (line `#2788`). Fix: add `solar-cell-colour` to `directMap` in `export-scene.js`; the existing
   UVs are kept by the export. The roughness map can stay a constant.
4. **Garage door panels lose their ribs** (`kvarteret`, `std_ffffff_r55_m25_tex`, `src/garage.js` `ribTexture`, five
   panels). Fix: the same `exportMap` mark as for the signs.
