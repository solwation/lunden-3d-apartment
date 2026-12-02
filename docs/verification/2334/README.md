# #2334: gamepad in Unreal

Unreal Editor 5.8.4, Windows (OLW-B-W11), Play In Editor on `L_Lunden`. `test_gamepad` injects pad keys
(`gamepad-result.json`): left stick full 160 cm/s (as W), 0.6 stick 53 cm/s, 0.15 dead, LB 480 cm/s; right stick turns
about 63 degrees and tilts about 44 in 0.4 s and is dead at 0.1; A jumps, B crouches, X opens the front door once, Start opens the pause menu,
and W still walks afterwards. `test_ui`, `test_player` and `test_player_world` pass. `test_power` passes its game checks
but its audio recording needs an audio device, so it reports failure on this PC without sound. `controls-page.jpg` is the
Kontroller page (editor window).

Not tested: a physical pad, pad navigation and slider changes in the menus (Slate needs a focused window), a packaged build.
