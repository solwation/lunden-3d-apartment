# #2818: the gamepad plays football, boule, fishing, the lounge TV and the blocks game (Unreal)

Run 2026-12-06 on OLW-B-W11, Unreal 5.8.4, Windows clone at `fb6dcb3c` plus this commit. The test is
`tools/unreal-engine/tests/test_gamepad_features.py`, PIE on `L_Lunden` in a hidden editor with RHI
(`-RenderOffScreen -ResX=1280 -ResY=720`, Automation `Editor.Python.Lunden.test_gamepad_features`), result
`LUNDEN_GAMEPAD_FEATURES_OK`; the read states and texts are in `result.json`. The images are the PIE viewport
(`Shot showui`, cropped). The orange text is the editor's PIE warning about multiple directional lights, not part of
the game.

Bindings (`tools/unreal-engine/python/pad_input.py`): X for E, RT for the left and LT for the right mouse button, A for
the space bar, the left stick for the arrow keys, D-pad down for a wheel notch. They do not collide with the existing
pad bindings (X use/rest, A/B stand up, A jump, B crouch, LB run, Start menu, D-pad up map, D-pad right measuring, RT
measuring point); X and RT keep their shared meaning, as E and the left button do on the keyboard.

| Feature | Pad | Proven (result.json) |
|---|---|---|
| Lounge TV | X power, D-pad down programme | held X on, D-pad down programme 2, again programme 1, X off |
| Lime blocks | X open/leave, A play/drop, left stick move/turn | X opened, A started, stick left -1 column, right back, up turned, A dropped one piece, X left; help "A · spela / Spaken · flytta och vrid / X · lämna" |
| Boule | X throw/collect | board "X kasta lillen" with the pad, "E kasta lillen" after a key, X threw the jack |
| Fishing | X rod/reel/catch, RT cast | X took the rod ("kasta med X"), RT cast, "X Veva in" / "E Veva in" after a key, X reeled in |
| Football | X take/release, RT kick, LT pass | X took the ball, hint "X Släpp · RT Sparka · LT Passa" / "E Släpp · Vänsterklick Sparka · Högerklick Passa", LT pass 690 cm/s, RT kick 1290 cm/s |

Keys go in with the console's `Input.+key`, which repeats "just pressed" on every held frame: X is tapped for one frame
where it acts through a just-pressed read or the controller's `UseDoor`, and held (then its `UseDoor` timer cleared)
where the feature reads it as held (TV, fishing). The device switch uses the unbound D-pad left and Left Shift.

Other checks, one fresh session: `build_lounge_tv.py`, `build_football.py`, `build_river_fishing.py`,
`build_clubhouse_blocks.py` and `build_gamepad.py --check`, and `build_site.py` unchanged (exit 0).

Not changed: the torch's left click (in `BPC_LundenHand`, held by #2619 at the time) and furniture editing's typed chat
commands. The furniture notices name no keys, and selecting and placing furniture goes through `UseDoor`, so X does it.
Untested: a real pad, a packaged client.
