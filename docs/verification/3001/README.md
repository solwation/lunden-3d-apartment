# The courtyard boule board as the web draws it, in Unreal (#3001)

Windows Unreal Engine 5.8.4-58902052, D3D12 (`run-tests.ps1 -WithRhi`), Play in Editor on `L_Lunden` with the SiteWorld
rebuilt by `build_site.py`. The web pictures are the real app (`tools/unreal-engine/capture-boule-lectern.cjs`, Chrome on
Windows) in the same three states ([states](web-lectern-states.json)); the Unreal pictures come from
`tests/test_boule_lectern.py` ([result](unreal-lectern-result.json)).

| | Web | Unreal |
|---|---|---|
| Round 2 at 3-0, Lag 2 to throw | ![](web-lectern-balls-out.jpg) | ![](unreal-lectern-balls-out.jpg) |
| After "Ny omgång" | ![](web-lectern-new-round.jpg) | ![](unreal-lectern-new-round.jpg) |
| After "Nytt parti" | ![](web-lectern-new-game.jpg) | ![](unreal-lectern-new-game.jpg) |

A scored round in Unreal (`tests/test_courtyard_boule.py`: 3-0, every dot a ring, "Omgång 1: Lag 1 får 3 poäng"):

![](unreal-scored-round.jpg)

Checks: `test_boule_lectern` and `test_courtyard_boule` pass. The latter now compares the headline, both teams'
points, the turn line, the message line and the dot rings at the scored round.

Intended differences: the turn line names the use key ("Tur: Lag 2 – E kasta klot", #2818). The board is lit paint
in the courtyard's light (#2952), not the web's unlit canvas, so its greens follow the shade. The sign font is not
bold. The web pictures show the HUD; the Unreal ones are taken without it.
