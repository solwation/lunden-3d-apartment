# #2623: putting things down outdoors in Unreal, turned with R or RB, with the ghost

Design: [Unreal docs, putting down outdoors, the turn and the ghost](../../development/unreal.md) (`hand_place.py`).
Unreal Editor 5.8.4, Windows (OLW-B-W11), Play In Editor on `L_Lunden`, full `sync-import.ps1` of this revision's export, the hand rebuilt on top of #2827's and #2814's hand changes.

## Checks

| Check | Result |
|---|---|
| `node tools/unreal-engine/check-export.mjs --dir <the new export>` | current: 24 files, 10165 nodes; `interaction.carry.outdoor` (minUp 0.8192, tolerance 15 cm, waterClearance 3 cm, `WALK`, 557 river samples) passes the schema |
| `build_hand.py`, then `--check` | `LUNDEN_HAND_OK` (the build logs BPC_LundenRest's compile errors while the hand's functions are briefly gone; the rebuilt hand compiles them away); `M_LundenPlaceGhost` written, 32 ghost parts |
| `test_place` (`-WithRhi`) | 20 of 20 steps, [result](place-result.json): at all four places a spot with the ghost (all 17 mesh components of the remote), the turn by R (patio 1, grass 3) and RB (gravel 2, road 1), E puts the remote exactly at the ghost's pose and the turn starts at 0 again; `IsWet` true in the channel and under the water, false 8 cm above it and beside the channel; no place and no ghost looking towards the river; E keeps the remote there |
| `test_hand`, `test_storage` (`-WithRhi`) | 22 of 22 ([result](hand-result.json)) and 44 of 44 ([result](storage-result.json), #2814's stores in the same hand) |

## Web and Unreal, the same places

The web reference (`web-place.json`) was taken with the same script logic: the remote held, the look 1.2 m ahead at the
feet, the first yaw (from the planned one in 15° steps) that offers a place, R pressed as often as in `test_place`.

| Place | Web spot (m) and yaw before / after the turns | Unreal spot (cm) and yaw before / after |
|---|---|---|
| patio (the patio table, a top) | 3.05, 0.76, 15.80; 180° / −135° (1 R) | 305, 1580, 76.1; 180° / 135° (1 R) |
| grass (the paving south of the patio) | 1.70, 0.006, 19.00; 90° / 225° (3 R) | 170, 1900, 0.7; −90° / 135° (3 R) |
| courtyard gravel (the sandbox) | −24.10, 0.13, 24.60; −90° / 0° (2 R) | −2400, 2470, 14.0; 90° / 0° (2 RB) |
| road (START) | 3.30, 0.012, −10.90; 180° / −135° (1 R) | 330, −1090, 1.3; 180° / 135° (1 RB) |

Unreal's yaw is three's negated (x east, y south, z up), so every turn matches. The spots are the same grid point
except the sandbox, one 10 cm grid step apart (the view ray meets the sand a few cm differently).

## Pictures

- [`web-vs-unreal.jpg`](web-vs-unreal.jpg): per place (patio, grass, courtyard gravel, START road) the web's ghost after
  the turns, Unreal's ghost, then both after E.
- [`web2623.cjs`](web2623.cjs): the web reference (`tools/browsertest.sh node web2623.cjs <repo> <url> <out>`).
