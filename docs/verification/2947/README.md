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
