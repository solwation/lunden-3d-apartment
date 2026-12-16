# #2874: the hob's sounds, the glow's fade and the crack and bite timings in Unreal (first slice)

What the hob chain of #2642 left out, first slice: the web's `sfx.click`, `sfx.hobHum`, `sfx.sizzle` and `sfx.chew`,
the glow that fades in and out over about a second, and the crack (0.65 s) and the bite (0.5 s) that take their time.
How it works: [unreal.md](../../development/unreal.md#hob-frying-pan-and-egg-2642).

## Checks

- `build_hob.py` in a fresh Windows checkout after a full `sync-import.ps1 -ExportFrom` (own export of `978f41b2`; the
  export sources did not change, so `check-export.mjs` inside the sync reports it current), then `build_hob.py --check`:
  `LUNDEN_HOB_CHECK_OK`. `build_hand.py` was not touched.
- `test_hob` (PIE on `L_Lunden`, `-WithRhi -WithSound`, real E presses, a temporary save profile): 36 of 37 checks
  pass, see [result.json](result.json). Every new #2874 check passes: the glow is part-way (0.46) 0.35 s after
  switching on and full after a second; the hob carries `SW_LundenHobClick`, `SW_LundenHobHum` (looping),
  `SW_LundenHobSizzle` and `SW_LundenHobChew`; switching on clicks and starts a playing hum voice; the egg stays in the
  hand while the crack runs (0.36 s in), then clicks at the pan; it sizzled 6 times in 4.6 s of frying; a power cut fades
  the glow (0.36 after 0.5 s) and stops the hum; the bite is under way 0.4 s in with the chew at the half-way point and
  ends with the egg still in the hand; the last bites eat it up.
- The last check, the dirty pan refused by its drawer (#2642), fails: the view ray aimed at the pan's slot hits another
  drawer's E box (`int_ladan_l0_x521_z371_3 use`). The same kind of failure stops `test_hob` from `origin/main` (main's
  `build_hob.py` and test) earlier, at the carton put down on the worktop, where the view ray goes through the worktop
  to the E boxes of the two drawers below (`int_ladan_l0_x521_z446`, `_2`). The test switches those two boxes off for
  that step (marked in the test); the drawer boxes are a separate bug.

The baked sounds (`hob_audio.bake`, drawn with a small throwaway script), on a dB scale (72 dB), each row to its own
peak, 0.1 s ticks over 0.8 s: the click, the sizzle and the chew (orange), and the first 0.8 s of the 2 s hum loop (blue).

![The baked hob sounds](hob-sounds-baked.png)

Not checked by ear: the test reads which sounds the hob carries, counts the one-shots and checks the hum's voice, not
what a listener hears. The glow ring lies under the pan on the front zone (as on the web), so the fade does not show in
a picture; the test checks its level (`GlowK`).
