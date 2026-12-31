# Verona patio cushions (#3096, #2540)

The striped object is the second outdoor cushion, not a throw. The only folded
throw in [the patio builder](../../../../src/patio.js) is inside the cushion
box. The four decorative cushions form one seasonal mesh. The plain seat and
back pads use a separate unpatterned material, sRGB `#d8ccb0`, roughness 0.95.

## Material path

[The four definitions](../../../../src/config.js) and
[the atlas generator](../../../../src/cushions.js) agree with the first
primitive of `furn_veronasofa_l0_x462_z1309__1` in the clean CI export
`f066c6e40`. SHA-256 of `l1007-uteplats.glb` is
`9a8cb5658a60fdacd13d43a6d3463dcf85f187df4d1bc896b1d3163eb4bceb47`.
Group the 1,976 float triples in COLOR_0 by colour, convert linear RGB to
sRGB, and inspect the matching TEXCOORD_0 pairs. Each group has 494 vertices.

| From left in the fixed view | sRGB | U range | Column (zero based) |
| --- | --- | --- | --- |
| Terracotta | #b35a3c | 0.6700–0.8300 | 4 |
| Striped | #f2ede2 | 0.8367–0.9967 | 5 |
| Sage | #8ea488 | 0.6700–0.8300 | 4 |
| Ochre | #c9952f | 0.6700–0.8300 | 4 |

Material `std_ffffff_r96_m0_vc_tex_taffc6785c0` references the six-column
1536 × 256 colour atlas on UV0, with white base factor, roughness 0.96,
metalness 0, clamp-to-edge and linear magnification with trilinear minification
(glTF 9729, 9987). The web also uses a bump canvas. This primitive has no
normal texture. The non-power-of-two atlas makes mip generation relevant.
The [importer](../../../../tools/unreal-engine/python/import_world.py) now
requires mip levels (#2498), a change made after the original comparison.

## Original images

In [the original glass experiment](../../2388/geometry-composition-windows/live-lighting/README.md)
the pale area *between* the stripes measured 0.784 on the web versus 0.810 in
Windows at 14:00, then 0.801 versus 0.422 at 18:00. The terracotta cushion's
upper patch also darkened disproportionately at 18:00. The ochre sample stayed
near 0.142 versus 0.169 at both hours. Thus one constant darkening of the whole
atlas does not explain the observations. These 640 × 360 references use JPEG
on the web and PNG on Windows. Do not infer the texture filter from fine
contrast in that mixed-format pair alone.

## Result, Windows 0.2.33

Fixed cameras, 21 June, clear, lamps off (`windows.json`, `web.json`). Linear luminance Y from
`python measure.py web-*.png windows-*.png`, all fields in `measured.json`. Windows / web in the close-up:

| Field | 14:00 | 18:00 |
| --- | --- | --- |
| Terracotta, upper | 1.32 | 0.61 |
| Terracotta, lower (shade at 14:00) | 1.55 | 0.64 |
| Striped, pale cloth | 1.10 | 0.66 |
| Striped, dark band | 1.69 | 0.51 |
| Sage | 1.34 | 1.68 |
| Ochre (shade at both hours) | 1.45 | 1.45 |
| Plain seat, left | 1.37 | 0.79 |

The colours, the stripes and the weave are the same in both versions. No material change is needed.

- **18:00.** The whole sofa is in shade in Windows, while the sun reaches its left half on the web.
  `sun-ray.mjs` follows the sun direction of `src/daycycle.js` (plan azimuth 212.02°, elevation 28.78°)
  from three points at the cushions. All three hit the neighbouring building
  (`mesh_l0_xm3059_z3497_y600` in `kvarteret.glb`, `src/surroundings.js`) after about 21 m. That mesh has
  `castShadow: false` on the web and `unrealArchitectureShadow: true` in the export. The Unreal shade
  is physically right and stays (#2952).
- **14:00.** The cushions and the plain seat, which has another material, are brighter by similar factors, most
  in the shade. This is the patio's shade level, #2579 in #3095, not the cushion material.

Other differences in the pictures: shade level (#2579) and the parasol (#2764).

## The pictures are not the game in two ways

- **Fence.** The boards look like soft waves in `windows-*.png`. The game (Play In Editor, same camera) shows the
  joints. Texture streaming follows the editor's view, not the scene capture, so the 256 x 512 canvas stayed at a
  coarse mip. `capture_streamed.py` now sets `r.Streaming.FullyLoadUsedTextures 1`, and
  `windows-detail-14-full-textures.png` (same shot, newer project) has sharp joints. The cushion atlas was sharp already.
- **Lamp glass in the window.** It is clear in the scene capture and smoky in Play In Editor, as on the web. Check
  #2593 in the game view before changing the material.
