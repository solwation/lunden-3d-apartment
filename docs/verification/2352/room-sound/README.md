# #2352: the clubhouse sounds indoors in the Unreal version

Before this change the export left the web's playroom out of the step surface data, so in the clubhouse and its BIO
`BPC_LundenStepSurface` fell through to the ground raster: grass, outdoors (read from the export and the Blueprint's
lookup, not run). Now the export has a box for it with the web's answer (`src/stepsurface.js`: wood, indoor).

- `test_clubhouse.py` (rendered PIE on L_Lunden): in the hall and the BIO the feet are on wood, indoors, the ambient
  sound is indoors and the reverb zone is `soft`; back in the courtyard it is outdoors again (`result.json`). The whole
  walk through the rooms and out passes; its route now goes round the DJ counter.
- `test_player_world.py` (rendered PIE): the new control point `clubhouse floor (hall)` and the other ten match the web.
- The new export differs from the previous one only in `spawn.surface` within `spawn` (one added box).
- Not listened to by a person; the sound itself follows from the values above.

![The hall](unreal-hall.png)

![The BIO](unreal-bio.png)
