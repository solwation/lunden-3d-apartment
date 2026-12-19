# #3035: the diver's stroke, sounds, shake and drowning in Unreal

`tools/unreal-engine/tests/test_dive_effects.py` (`-WithRhi -WithSound -FixedFps 20`: the silent mixer, recorded from the main
submix), on the stock L_Lunden; `result.json` has every check (all passed) and the measurements.

- `unreal-under.png`: on the bed's limit under the water (the meter, the view under the surface). Muffled: the share of the
  recording over 2 kHz was 0.58 at the surface and 0.18 under the water.
- `unreal-warning.png`: the warning: the red meter, the dark edge, the view rolled (up to 0.85° here, the web's 0.02 rad x
  1.5 at most) and the eye shaking (0.69 cm); five heartbeats in three seconds.
- `unreal-woke.png`: after drowning: the death's blackout, then the wake point on land with the web's notice.

Also checked: one stroke at the surface (level, 173 cm/s at its first frame of the web's 180 fading), none inside the
pause and the next after it; a stroke up from the bed with Ctrl held rose 58 cm in 0.4 s (kickDepth's fixture: 54 cm); the
bubbles' burst going under; the gasp surfacing with little air; the muffling and the roll gone at the surface.
