# #3240: a Nerf dart breaks a living room glass

`test_nerf_glasses` (`-WithRhi -FixedFps 20`) passed: BESTÅ's first wine glass (`furn_living_glass_0`), with wine in
it, stood on the courtyard paving 1.5 m in front of the Nerf target; a dart from 4 m breaks it. Numbers:
[result.json](result.json).

- The glass goes: hidden, its grab box without collision, and back at its BESTÅ home at once (0.0 cm).
- 14 glass shards (none from the china pool) in the crystal glasses' own material fly out and all 14 lie down.
- The wine splashes under it (`Painted` +1), `shattered` +1, 3 range points (`Breaker.points(4 m, 'dart')`).
- The dart flies on at 0.3 of its speed (2999.9 → 900.0 cm/s).
- With `GlassBack` shortened to 3 s (`BREAK.back` is 45 s) the glass shows again at home, takeable, with 0 ml in it.

`test_nerf_cups` (`-WithRhi`) still passes after the shared break code was split out of `BreakCup` (cup, rifle and wand).

Images (the same spot, the Unreal shot's camera carried over to the web, 13:00, the web without snow):

- `web-glass-before.png` / `web-glass-shattered.png`: the web, `Breaker.smash(glass, mid, mid + 4 m, 'dart')`, 5 steps of 1/20 s.
- `unreal-glass-before.png` / `unreal-glass-shattered.png`: Unreal, 0.25 s after the break.

Differences: the glass shards barely show in Unreal (the crystal's own translucent material on 2 cm boxes), while
the web's whiter tetrahedra show clearly (polish, #3096). The web's standing glass is hard to see too. The other
differences (the player figure, grass and paving shades, the light, the camera's slightly wider field) do not come from
this change.
