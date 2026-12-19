# #2946 verification: the Windows game follows the web's shared squirrels

Unreal pictures from `tools/unreal-engine/tests/test_squirrel_share.py` (PIE in `L_Lunden`, RHI). The test plays the launcher:
it feeds `BPC_LundenSharedRoom` packets with the `sq` row `unreal/Launcher/SharedSquirrels.cs` writes for a web leader's
snapshot. No web half: the web side is checked through a private local Worker instead (below).

| Picture | What it shows |
|---|---|
| `1-followed-run.jpg` | "Den stora" leaves its baked day and runs on the court where the web leader puts it (run clip at rate 1.5, yaw 90°) |
| `2-followed-sitting-up.jpg` | The same squirrel 1 m on after the glide, sitting up as in the leader's scan (roll −30.1°, idle clip) |

## Checks

| Check | Result |
|---|---|
| `dotnet test unreal/Launcher.Tests --filter "FullyQualifiedName~Squirrel"` | 3/3: the looks' scale and speed and the wire states against `src/config.js` / `src/squirrelsync.js`; the pose against the export's formulas; on/off, yield, backoff, follow timeout and welcome; a local `cloudflare/dev.mjs` with a web leader (`tests/squirrel-web-client.mjs`, the web's own `SquirrelSync`): a late Windows join, a silent Windows leader yielding to a later web player, a reconnection, the leader leaving |
| `test_squirrel_share.py` | 11/11 (`unreal-result.json`): jump to the leader's pose, the clip and rate, the yaw, an animal without a pose keeps its day, the glide, the roll, TellNear's nearest distance, back to the baked day, again, out of the room |
| `test_squirrels.py` | passed: the baked day is unchanged |
