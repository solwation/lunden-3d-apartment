# #2663 verification: the squirrels' climbing day in Unreal

Unreal 5.8.4, a full `sync-import.ps1 -ExportFrom` of this revision's export, then `tests/test_squirrels.py` in PIE on
`L_Lunden` with RHI: `Result={Success}` (`unreal-result.json`).

## Keys: the loop (#2952)

The whole web day at the web's fidelity was ~170 000 keys per squirrel (99 MB in `measurements.json`; Node ran out of
memory). `loopDay` keeps the drey, the morning and the evening and repeats one stretch of each squirrel's own day that
starts and ends at the same spot and holds climbs. The squirrel block is now 5.1 MB.

| Squirrel | Whole day keys | Keys in Unreal | Loop |
| --- | --- | --- | --- |
| Den stora | 175 448 | 7 121 | 15.3 min |
| Vitsvansen | 187 299 | 9 685 | 20.2 min |
| Den smala | 163 087 | 20 665 | 29.4 min |
| Parkekorren | 182 751 | 17 239 | 20.2 min |
| Gårdsekorren | 177 315 | 6 386 | 16.0 min |
| Tofsen | 159 101 | 3 359 | 15.5 min |
| Klockan | 164 137 | 9 053 | 28.6 min |
| Rödpälsen | 158 553 | 3 438 | 16.7 min |
| Svartsvansen | 169 205 | 4 418 | 19.8 min |
| Ljusbuken | 182 506 | 6 191 | 20.3 min |

## PIE checks

- All ten squirrels carry their own look's rig and day keys (at most 25 000 each).
- Den smala runs over the ground, climbs the trunk nose up and ends 480.1 cm higher in the crown,
  each joined mid-behaviour at the baked place (0.0 cm off), clip and clip time.
- The same climb one loop later (`2b-climbing-next-loop`, hour 7.8652 against 7.3746) is on the same trunk at the same height.
- All ten are hidden in the drey at 03:00; lying snow (`BP_LundenRealWeather` `ForceCover`) hides a squirrel by day.

## Web comparison

`tests/squirrels-web.cjs` puts the real app's squirrel at the pose Unreal played (the export's key at the scene's
`dayClock`, back through `HAUNCH` and `webRotationYToUnrealYaw`), poses it with `Squirrels.pose` and renders the
canvas from Unreal's eye. Re-baking the day inside the app did not reproduce the export's day (the squirrel ended up
~60 m away), so the script no longer does that.

| Unreal | Web |
| --- | --- |
| ![On the ground, Unreal](unreal-1-ground.png) | ![On the ground, web](web-1-ground.png) |
| ![Climbing nose up, Unreal](unreal-2-climbing.png) | ![Climbing nose up, web](web-2-climbing.png) |
| ![On a limb in the crown, Unreal](unreal-3-in-the-crown.png) | ![On a limb in the crown, web](web-3-in-the-crown.png) |

Visible differences: the bark has Unreal's patterned texture; the web's grass blades and shadow tone differ (existing
lighting issues); the web squirrel's run pose differs slightly because the web drives the tail and paws procedurally
(`squirrellife.js`, #2954). Sharing with web players is #2946, nuts and the
scare #2947, the birds #2945.
