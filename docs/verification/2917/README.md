# #2917: one use press reaches the hand once (Unreal)

Windows Unreal 5.8.4 on OLW-B-W11, PIE on `L_Lunden`, hidden (`-RenderOffScreen`), keys injected with the console's
`Input.+key`. No meaningful picture: this is an input change, so the evidence is the test results below.

## Change

- `build_pilot_doors.py use_function`: the controller's `UseDoor` (E, and the pad's X through `BPC_LundenGamepad`'s
  1 ms timer) is the one use dispatcher: the furniture editor, then `BPC_LundenHand.TryUse` (its Used ends the press),
  then the door the view trace hits, else `BPC_LundenRest.Use()`. `UseClick` (the left mouse when the flashlight does
  not take it) is the same without the rest. `HandUses` counts the `TryUse` calls.
- `rest_use.py` (called by `build_player.py` after `player_parts.build_rest`): `Rest.Use()` no longer calls `TryUse`, and
  Rest's Tick no longer reads E (Space and Ctrl still stand up). It is a module of its own because eleven builders hash
  `player_parts.py` into their specs.
- `build_gamepad.py`: X no longer calls `Rest.Use` itself.
- `build_player.py`: builds the controller after `BPC_LundenRest` (its `UseDoor` calls `Rest.Use`). The player spec
  now includes `rest_use.py` and `build_pilot_doors.py`.

The order follows `src/main.js`'s E: something in focus first, then `standUp`. While resting, E first lets the hand use
something in reach, then stands up.

## Checks

| Check | Result |
| --- | --- |
| `build_gamepad.py --check`, `build_player.py --check`, `build_rest_exit.py --check`, `build_hand.py --check` | exit 0 (after the rebase onto `17947bdf`) |
| `build_player.py` rebuild | exit 0, no Blueprint compile errors (Rest no longer depends on `TryUse`) |
| `test_use_once` (new) | all 12 steps pass: E/X/mouse each give exactly 1 `TryUse` (remote taken/put back, ceiling, sofa sit/stand with E and X, the mouse does not sit, a full hand sits/stands), and `Rest.Use` alone takes nothing and gives 0 `TryUse` ([use-once-result.json](use-once-result.json)) |
| `test_hob` (one E at a shut tap with the dirty pan only turns the tap on; the next E washes) | passes with the export from `c8aa1806`. With the export from `b24f272a` it fails at the drawer step on main too (stale `BP_LundenHob`, #2918) |
| `test_hand`, `test_dishes`, `test_handwash`, `test_place`, `test_storage`, `test_bedcare`, `test_flashlight`, `test_gamepad_play`, `test_rest_pieces` | pass (current export from `b24f272a`) |
| `test_power` | the steps pass (`LUNDEN_POWER_GAME_OK`); the run is marked failed by the audio mixer's "Output recording" errors under `-nosound` |
| `test_rest_exit` | fails, and fails on main too (#2929) |

After the rebase onto `37da8255` (#2647), the PIE logs show `Accessed None ... Hub` in `BP_LundenFurnitureLayout.TryFurniture`
on every E press. The use-once steps still pass, but the runs are marked failed. The furniture receiver from #2647 fails
inside its own `TryFurniture`, and this clone's `Generated/` world is older than #2647. Not caused by #2917.

`heldConsoleE`: E held for 0.12 s through the console reaches `UseDoor` 6 times (the console reports a held key as
pressed on every frame). A real key press reaches it once. So the hand's REPEAT and #2647's `USE_REPEAT` (0.25 s) in
`UseFurniture` still absorb the injected repeats and stay.

#2867: `build_hand.py` can no longer break `BPC_LundenRest`, because Rest no longer calls the hand. The hand was not
rebuilt here (its spec is unchanged), so the exit code itself was not observed.
