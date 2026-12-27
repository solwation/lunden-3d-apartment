# #3240: the AK-47, the wands and the lightsaber break glasses, bottles and the coffee jug

`test_nerf_bottles` (`-WithRhi -FixedFps 20`) passed on the courtyard spot 1.5 m in front of the Nerf target and at the
Moccamaster. Numbers: [result.json](result.json).

- **AK-47 → glass:** BESTÅ's first wine glass, with wine, from 4.3 m: `GlassShattered` +1, 14 glass shards, the wine
  splashes, 2 range points (`BREAK.weapons.rifle` 1), no bullet hole.
- **Dart → whisky bottle:** nothing breaks (`BREAK.kinds.whisky` is not `light`).
- **Wand → whisky bottle:** from 4.3 m: `ThingShattered` +1, 18 glass shards, the whisky splashes, 2 points, no stars; the
  bottle is hidden at its BESTÅ home at once (0.0 cm), its grab box without collision.
- **Lightsaber line → jug:** `ShotCup` with `ShotSaber` (as `saber_burn.py` `BurnCheck`): the jug with coffee in it breaks,
  the coffee splashes on the Moccamaster's plate, 1 point (`BREAK.saberBonus`), hidden at home.
- **Back:** with `GlassBack` shortened to 3 s (`BREAK.back` is 45 s) the bottle and the jug show again at home, takeable.

`test_nerf_cups`, `test_nerf_glasses` and `test_saber` (`-WithRhi -FixedFps 20`) still pass with the shared `ShotCup` path.

Images (the Unreal test's cameras carried over to the web, 13:00):

- `unreal-bottle-before.png` / `unreal-bottle-shattered.png`: the whisky bottle before and 0.1 s after the wand.
- `unreal-jug-before.png` / `unreal-jug-shattered.png`: the jug on the Moccamaster before and 0.25 s after the blade's line.
- `web-bottle-*.png` / `web-jug-*.png`: the web, `Breaker.smash` with `'wand'` / `'saber'` at the same places.

Differences: the shards barely show in Unreal (the crystal glasses' translucent material on small boxes, also for the
bottles' green glass), while the web's tetrahedra show clearly (polish, #3096). The other differences (light, shades, the
player figure, the web's darker indoor exposure) do not come from this change.

Completion comment with the image pairs: [#3240](https://github.com/solwation/lunden-3d-apartment/issues/3240#issuecomment-8121220191).
