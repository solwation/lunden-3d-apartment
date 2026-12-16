# #2921 — the cats' coat strands and sheen in Unreal (src/catfur.js)

Close-ups of the same cat in the web and Unreal, camera and sun in the cat's own frame (camera 1.1 m to the side,
0.3 m up, 0.75 m ahead of the body; sun toward side 0.45, up 0.75, front 0.5). Each cat with the fur step and with the
strand/sheen strength at 0 (the coat as before #2921).

- Web: `tools/unreal-engine/tests/cat-fur-web.cjs` (production `createCatPuppet` with its `catfur.js` shader, no rigged
  model, as the export uses) → `*-web.png`, [web.json](web.json).
- Unreal: `tools/unreal-engine/tests/capture_cat_fur.py` (the imported skeletal mesh in its reference pose on a temporary
  lit level, SceneCapture, off screen) → `*-unreal.png`, [unreal.json](unreal.json). The rig's lie of the coat came out as
  `FurDir` (0, -1, -0.55) in mesh space for every rig (front +Y), i.e. the web's `dir` [0, -0.55, -1].

| Cat | Web | Unreal |
|---|---|---|
| Tiger (maine coon, brunrandig), fur | ![](maine-coon-brunrandig-fur-web.png) | ![](utekatt-tiger-fur-unreal.png) |
| Tiger, plain | ![](maine-coon-brunrandig-plain-web.png) | ![](utekatt-tiger-plain-unreal.png) |
| Sphynx (naken), fur | ![](sphynx-naken-fur-web.png) | ![](innekatt-sphynx-naken-fur-unreal.png) |
| Sphynx, plain | ![](sphynx-naken-plain-web.png) | ![](innekatt-sphynx-naken-plain-unreal.png) |

Luminance of fur minus plain (0–255) over the pixels that changed:

| Cat | Web: share, mean, sd | Unreal: share, mean, sd |
|---|---|---|
| Tiger | 14.7 %, +9.3, 10.9 | 18.5 %, +7.6, 13.6 |
| Sphynx (`naked` 0.25) | 4.3 %, +2.3, 2.1 | 4.2 %, +1.3, 1.3 |
| Snöboll (norsk skogkatt, vit; pictures not kept) | 14.2 %, +4.3, 5.3 | 13.8 %, +1.3, 1.5 |

Both renderers brighten the sunlit side by the sheen and modulate it by the strand noise; the sphynx gets about a quarter.
Remaining differences: Unreal's sheen goes into the base colour, so a white coat clips at 1 (Snöboll gains less than on
the web) and ambient light lifts it a little in shade; Unreal's single-pixel extremes (±100+) are capture-to-capture
anti-aliasing, not the fur. The strand noise runs in the rig's bind-pose space, not each part's own frame, so the clumps lie
the same way but are not the same clumps as on the web. The pose differs (the export's reference pose vs the web
puppet's rest pose).

Checks: `import_world.py --check` over all 30 cat zones (Kanel, the eleven outdoor cats, the 18 indoor breed/coat models):
every coat slot's `FurStrands`/`FurGloss`/`FurTail` and `FurDir` match the export's `fur` rows and the master carries the
fur step with `CAT_LIFE.fur` as defaults (zone fingerprints); the master compiles for SM6 (the captures above).
`tests/cat_fur_check.py` checks the same on the PIE figures in `test_courtyard_cat`, `test_outdoor_cats` and
`test_indoor_cats`, but these have **not run yet**: in the build checkout (moved from 901b9191 to this revision with only
the cat zones imported) PIE never got the player and the cats (both tests timed out waiting, before any cat code, with
`SW_LundenDishesScrub` missing from the generated assets), so they need a full `sync-import.ps1` first.
