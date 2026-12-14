# #2839: walls, doors and room send for positioned one-shots

Unreal 5.8.4 editor PIE on OLW-B-W11, muted device output, 2026-12-14; assets from `build_audio.py --component-only`.

## Parts

`tests/test_room_sound.py` compares `BPC_LundenAudio.SoundOcclusion` with the web's `occlusionFor` on the real web world
(`tests/room-sound-browser.cjs` writes `tools/unreal-engine/room-sound.json`): 14 listeners (every room label) and 81
cupboards and drawers.

| Doors | Same parts, gain and cut-off | Different |
|---|---|---|
| shut | 1134 of 1134 | 0 |
| open | 1133 of 1134 | 1: the bathroom's line to `int_skapet_l0_x520_z316` grazes the open leaf's edge (`door`, web `openDoor`) |

The test also opens a kitchen cupboard in play: one sound without loss in the kitchen, one `wall` (gain 0.355) from the laundry.

## Level and room tail

`tests/test_room_sound_render.py` records the opening sound of the laundry cupboard `int_skapet_l0_x57_z343` from the laundry
and from the hall through the shut door; `tests/room-sound-render-browser.cjs` renders `sfx.cupboard` at the same places and
`tests/peer-occlusion-compare.py` measures both ([comparison.json](comparison.json)). Median of three takes.

| Case | Parts | Windows dB | Web dB | Difference |
|---|---|---|---|---|
| Beside it | none | −63.5 | −63.0 | −0.5 |
| Through the shut door | door | −79.0 | −78.1 | −0.9 |
| Beside it, dry | none | −63.5 | −61.9 | −1.6 |

![Levels](levels.png)

The room tail (0.30–0.65 s over the first 0.75 s) lies below the 16-bit export's floor at the real level, so it was recorded
again with the sound 64 times louder and only its ratio is used: 0.0027 % in Windows, 0.0152 % on the web (−7.5 dB). The dry take
has none. Both tails are more than 38 dB under the sound itself. The behind-the-door tail is not resolved in Windows. The `RE_Lunden*`
effects were calibrated on footsteps (#2633); a cupboard's sound is brighter, which the plate reverb damps more.

```text
run-tests.ps1 -Filter Editor.Python.Lunden.test_room_sound
run-tests.ps1 -WithRhi -WithSound -Filter Editor.Python.Lunden.test_room_sound_render
tools/browsertest.sh node tools/unreal-engine/tests/room-sound-render-browser.cjs <base URL> Saved/room-sound/render-params.json <web dir>
python3 tools/unreal-engine/tests/peer-occlusion-compare.py Saved/room-sound <web dir> comparison.json
```
