# The boule lectern's "Ny omgång" and "Nytt parti" in Unreal (#2680)

Windows Unreal Engine 5.8.4-58902052, D3D12 (`run-tests.ps1 -WithRhi`), Play in Editor on `L_Lunden` with the SiteWorld
rebuilt by `build_site.py`, branch `issue-2680` (web source revision `b16fbd15` plus this change). The web pictures are
the real app (`capture-boule-lectern.cjs`, Chrome on Windows) in the same three states, seen from where a player reads
the board ([states](web-lectern-states.json)).

`test_boule_lectern.py` passed ([result](unreal-test-result.json)), every press the keyboard's own E:

- a whole end from the throwing circle with the web's throws: 3-0, E collects, round 2;
- the jack and a boule in round 2, and while that boule is still in the air "Ny omgång" at the lectern: nothing busy or
  flying, every ball hidden (also a second later), 3-0 and round 2 kept, Lag 1 throws the jack again, as the web's
  `restartMene` does (`boule-contract.json` `lectern.cases`);
- the jack and a boule at rest, "Ny omgång": the court clears, 3-0 and round 2 kept; then "Nytt parti": 0-0, round 1;
- a won game (13-0): "Ny omgång" changes nothing, "Nytt parti" starts again;
- E on the board above the buttons does nothing; E from the throwing circle still throws the jack.

`node tools/unreal-engine/boule-contract.mjs --check` passes, and `build_site.py` reports the SiteWorld unchanged
after the rebuild.

| | Web | Unreal |
|---|---|---|
| Round 2 at 3-0, jack and a boule out | ![](web-lectern-balls-out.png) | ![](unreal-lectern-balls-out.png) |
| After "Ny omgång" | ![](web-lectern-new-round.png) | ![](unreal-lectern-new-round.png) |
| After "Nytt parti" | ![](web-lectern-new-game.png) | ![](unreal-lectern-new-game.png) |

Known differences: the Unreal board is plain text (#2350's port: no team columns, ball dots, gold frame or message
line), and its buttons are a darker green than the web canvas's #3d5a45 (lit surface against the web's unlit canvas).
The web picture shows the HUD; the Unreal shot is taken without it.
