# #3349: a swimmer startles a mallard (Unreal)

`unreal-swimmer-startles-mallard.png`: `test_river_ducks -WithRhi -FixedFps 20`, the focal female lifting off after the
player swam at her from upstream with the jump button's stroke (the pawn in the river, `MOVE_NONE`, no velocity).
`BP_LundenRiverDuck.Startle` now measures the pawn's displacement per tick (ducks.js `lastPlayer`).

Swim rush rows (both runs identical): plain stroke 35 cm in 0.35 s (no take-off), stroke + jump 79 cm in 0.35 s
(take-off), the second fast stroke inside the cooldown (no second take-off).
