# #2752: draught in the L1007 curtains (Unreal)

Sovrum 1's drawn curtain (`curtain0`, `f-curtain-bedroom1`) seen from the side, window `window_l1_x385_z7` closed and
open, 15 November 2026 at 14:00 (`tools/unreal-engine/tests/curtain-wind-views.json`).

| | Closed window | Open window |
|---|---|---|
| Web (`&wind=0.5,10`, strength 0.65) | ![](web-stangt.jpg) | ![](web-oppet.jpg) |
| Windows (game wind 2.9 m/s, strength 0.48) | ![](unreal-stangt.png) | ![](unreal-oppet.png) |

`unreal-oppet-tidigare.png` is the open window 1.6 s earlier. The hem offset at the two marked rail positions
(x 3.3 and 4.4 m) from the web's `curtainSway` at the frame's game time, wind and openness (`unreal-result.json`
`shots`): closed 0 / 0 cm at both moments (a still curtain), open 8.9 / 6.2 cm at t = 7.7 s and 12.5 / 14.5 cm at
t = 9.3 s. The clock is game time, so the phase differs from the web picture.

Checks (`unreal-result.json`):
- `tests/curtain_wind_check.py`: the Python mirror matches the web's `curtainSway` in 48 cases (worst 6e-14 m) and
  `curtain-wind-params.json` is current;
- `tests/test_curtain_wind.py` (PIE, Windows D3D12, `-RenderOffScreen`): six controllers, every panel (rest and
  alternate, 24) on `M_LundenCurtainWind` with its rail, drop and room direction; all closed: every openness 0; opening
  Sovrum 1's window eases only its curtain (0.64 after a part of the 0.625 s sash time, then 1) and closing it returns
  it to 0;
- `tests/test_window_coverings.py`: every covering's box at the middle sample within 1 cm (the panels' bounds scale
  divided out); its E-input steps fail on the kitchen blind independently of this change (see the issue);
- `build_curtains.py` twice: the second run changes nothing (`LUNDEN_CURTAIN_WIND ... changed=False`).
