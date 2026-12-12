# The avatar material cooks again (#3100)

Windows Unreal Engine 5.8.4, OLW-B-W11. Cause: `M_LundenLook` read five UV sets (UV0–UV4), but a skeletal mesh keeps at
most four (`MAX_TEXCOORDS = 4`, `GpuSkinVertexFactory.ush`: "Too many texture coordinate sets defined on GPUSkin vertex
input. Max: 4"). In the shipping cook its shadermap either failed or never finished. Copies of the material without
the Color or Roughness node hung for more than 300 s, and the whole Windows cook for 0.2.19 (#3090) stopped. The fifth
set never reached the GPU either, so the talking jaw weight (UV4.y) was missing.

Fix: `avatar-parts.mjs` packs the same data into four sets: UV0 = (region, bind z), UV1 = (red, green; red is the
shade), UV2 = (blue, facePart/bare/headRole code + jaw weight / 2) and UV3 = (bind x, bind y). `avatar_life.py`
reads that layout, and `build_avatar_looks.py` re-imported the 103 pieces and rebuilt the material.

Checks:

- Single-material cook of `/Game/Lunden/Avatar/Looks/M_LundenLook` (`-cooksinglepackagenorefs -noshaderworker`, cold
  shadermap): SM6 and SM5 compiled, `Success - 0 error(s), 0 warning(s)`, 39 s in total. Before the fix it was still
  running after 15 min.
- Scratch copies with the new layout (full, without Color, Wpo only) cook in 26–57 s. The same copies with the old
  layout failed or hung.
- `test_social_greet` (#2672) passed.
- `test_avatar_gaze_weather` (#2671) passed every check except `pie.peer_gaze_and_talk` (peer mouth 0.000). That check
  fails in the same way with main's unchanged assets, so it is not caused by this change (#3106).
- `capture_avatar_gaze_weather.py` (GPU, D3D12) on main's assets (left) and the rebuilt assets (right):

| Talking / surprise | Hug (two players) |
|---|---|
| ![](compare-talk-surprise.png) | ![](compare-hug.png) |

The jaw now opens when talking and when surprised, as on the web (`docs/verification/2671/web-talk-surprise.png`). Elsewhere
the pictures differ only by frame noise (0.4–1.3 grey levels on average).
