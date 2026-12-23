# #2947 verification: squirrels frightened up a trunk in Unreal

Unreal pictures from `tools/unreal-engine/tests/test_squirrel_scare.py` (PIE in `L_Lunden`, RHI), for Vitsvansen at
06:48, on the longest ground stretch of its baked loop. The test picks the longest stretch outside the south group (see
the `before/` picture and the bug it is filed under).

| Picture | What it shows |
|---|---|
| `1-fleeing.jpg` | The player stepped right up to it: it flees over the park bridge towards the foot of one of its own baked trunks (run clip at its speed) |
| `2-up-the-trunk.jpg` | It climbs that trunk on the baked climb's own keys, before clinging in the crown for its calm time |
| `before/rodpalsen-climbs-air.jpg` | Rödpälsen (south group) up one of its baked climbs: no trunk stands there in Unreal (also its baked day; filed as a bug) |

## Checks

| Check | Result |
|---|---|
| `test_squirrel_scare.py` | 9/9 (`unreal-result.json`): a still player 3 m off does nothing; a touch frightens it; it runs to the trunk's foot and climbs; a trunk stands there; it clings at the top; it climbs down head first; it is back on its baked day (0 cm); a launched (running) player within its shy reach frightens it again; the bestiary counts `squirrel:Vitsvansen\|scare` 2. Passed 5 of 6 runs. The one failure (no fright at the touch) did not come back; the test now logs the reason if it does |
| `test_squirrel_share.py`, `test_squirrels.py` | passed (the following and the baked day are unchanged) |
| `trunks` in `unreal-result.json` | how many of each squirrel's baked climbs have something solid at the foot: Gårdsekorren 0/9, Tofsen 0/12, Rödpälsen 0/5 (the others 36/37 to 22/22) |
| `site.squirrels.scare` | validated with `measurements.schema.json`; the schema refuses a missing or unknown field |

## Feeding (the lure and the take)

`feed/3-squirrel-at-the-hand.jpg` (from `tools/unreal-engine/tests/test_squirrel_feed.py`, PIE in `L_Lunden`, RHI):
Parkekorren at 06:14 has crept up to the crouched player's hand (the player hidden; the room's hazelnut in the hand at the
top edge) and is about to take the nut.

| Check | Result |
|---|---|
| `test_squirrel_feed.py` | 9/9 (`feed/unreal-result.json`): standing still 4 m off with a nut lures nothing; crouched and still it leaves its day; getting up before it arrives ends the lure (it had come 1.2 m, then fled up a trunk); it goes back to its baked day; crouched again it stops 16 cm from the hand point; it sends `shared sq f 0 2 <animal>` and runs off up a trunk; the room's `sq-fed` empties the hand; Feeds, squirrelFeeds and the bestiary's `squirrel:Parkekorren\|feed` count 1; the same answer again counts nothing |
| `test_squirrel_scare.py` | 9/9 again with the feed layer installed |
| `dotnet test unreal/Launcher.Tests --filter "FullyQualifiedName~SharedSquirrels&FullyQualifiedName!~ThroughTheLocalWorker"` | 6/6, with `SharedSquirrelsSoloLeaderFeedsItsOwnHeldNut` (the launcher's `f`: only as the leader, only for the nut in the hand, completed by the room's `F`) |
| `site.squirrels.scare.lure` | the export's new rows (and an export without them) validate with `measurements.schema.json`; the local import was patched with `scareRows()` for the run and restored afterwards (the next export brings the rows) |

## The carried nut (`sq-carry`)

`carry/nut-in-mouth-and-paws.jpg` (from `tools/unreal-engine/tests/test_squirrel_share.py`, PIE in `L_Lunden`, RHI): Den
stora follows an injected web-leader row. Left: running with `sq-carry 0 mouth`, the acorn lying along the body at the
mouth (the web's 2.6 × nut size × the look's 1.25 scale). Right: eating (eat clip, sitting up) with `sq-carry 0 paws`, the
nut between the paw joints at 0.7 × the size.

| Check | Result |
|---|---|
| `test_squirrel_share.py` | 16/16: the nut in the mouth 21.4 cm ahead of the haunch and 11.3 cm over the rig root in the figure's unscaled frame, 5.6 cm from the head joint; another squirrel carries nothing; eating, the nut 1.0 cm ahead and 1.2 cm over the paw joints' midpoint at 0.7 ×; gone without the row; the earlier follow checks unchanged |
| `test_squirrel_feed.py` | 10/10, with the fed squirrel running off with the nut in its mouth (mode 1 in phase 1) |
| `test_stats.py` | passed, with "Matade ekorrar   2" after "Klappade hästar" among the counted rows |
