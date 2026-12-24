# #3240: the AK-47's shot and the wands' magic break coffee cups

`test_nerf_cups` (`-WithRhi`) passed: from 4.25 m, `BP_LundenRifle.Shoot` and `BP_LundenNerf.Wave` each break a standing
cup (hidden, no collision, 10 shards, 2 points = `Breaker.points` with factor 1) with no bullet hole or stars after it.
Numbers: [result.json](result.json). The test calls `Shoot` / `Wave` directly; the click that reaches them is covered by
`test_rifle` / `test_wands` (not rerun).

- `web-rifle-before.png` / `web-rifle-shattered.png`: the web (`marks.hit` with `rifle`), the same spot and camera.
- `unreal-rifle-before.png` / `unreal-rifle-shattered.png`: after the rifle shot.
- `unreal-wand-before.png` / `unreal-wand-shattered.png`: after the wand (the rifle's splash still lies there).

Differences: the white shards are hard to see on the pale paving in Unreal while they show on the web (as noted in the
first slice; polish, #3096). The other differences (player figure, grass, light and the target's shadow) are not from
this change.
