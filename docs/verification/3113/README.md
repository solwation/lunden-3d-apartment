# #3113: no dismount through the courtyard ramp's railing (Unreal)

`tests/test_bicycles.py` (`-WithRhi -FixedFps 20`, UE 5.8, checkout at 12ece8fefb plus the fix; LUNDEN_BICYCLES_PIE_OK).
Yard bike `yard-bicycle-1` on the ramp by Hus L's east gable, heading down it (south to north in Unreal, -Y).
At each foot point `TryStand` with each `BICYCLE.stand` distance east (beyond the railing) was refused and the rider
stayed; in the ramp's middle (x 1255) E also kept the rider on the bike (no side and no saved place).

| x | y | feet z | east 90 / 120 / 150 cm | E keeps rider on |
|---|---|---|---|---|
| 1255 | 1330 | -78.54 | refused / refused / refused | True |
| 1255 | 1292 | -81.17 | refused / refused / refused | True |
| 1255 | 1250 | -84.08 | refused / refused / refused | True |
| 1255 | 1210 | -86.85 | refused / refused / refused | True |
| 1255 | 1170 | -89.62 | refused / refused / refused | True |
| 1300 | 1339 | -77.92 | refused / refused / refused | (west side is open ramp) |
| 1300 | 1270 | -82.69 | refused / refused / refused | (west side is open ramp) |
| 1300 | 1190 | -88.23 | refused / refused / refused | (west side is open ramp) |

![The rider kept on the bike at the ramp's foot, looking at the railing](ramp-foot-refused.png)
