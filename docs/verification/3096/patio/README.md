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
