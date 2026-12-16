# #2878: a door from the shared room does not count in the statistics

Source: the commit that adds this file (`tools/unreal-engine/tests/test_stats.py`; no Blueprint or builder change).

No picture: nothing visible changes. The filter in `build_stats.py` (the listener skips a change while
`BPC_LundenSharedRoom.ApplyingDoors` is set) worked as built; no test seam was needed. Instead of setting the flag
from Python (UE 5.8.4 cannot), the test joins a shared room through the players bridge's real file exchange
(`ConfigureBridge -LundenPlayersBridge=<temp dir>`, `peers.csv` as `test_network_shared` writes it), so the door is
moved by the production path `ReadPeers` → `ReadRoomHeader` → `ApplyDoorState` (the other player's doing).

Checks (UE 5.8.4, Windows checkout `C:\LundenBuilds\opus-20261206-2635`, -nullrhi, no window):

- `node tools/unreal-engine/stats-contract.mjs --check`: pass (`40 medals, 11 rows`).
- `run-python.ps1 tools/unreal-engine/python/build_stats.py --check`: pass
  (`LUNDEN_STATS_OK 40 medals … 55972ad0a12c7cb5`).
- `run-tests.ps1 -Filter Editor.Python.Lunden.test_stats`: passed, 0 problems, 34 checks
  ([result](test_stats-result.json), `sharedRoom`):
  - the room's snapshot (revision 1, open `w3` = `door_l0_x215_z525`) opens that door while A is joined: doors stays 0,
    `ApplyingDoors` is cleared afterwards and nothing is echoed back as `shared dr`; the next revision closes it;
  - A's own `ToggleDoor` of `door_l0_x85_z305` in the room counts 1 and sends `shared dr w2 1`;
  - the room's answer (revision 3 with `w2` open) and its 2 s re-apply timer add nothing;
  - after leaving the room the existing checks are unchanged (doors 2, lights 1, fridge 1, cabinets 1, B's 500 …).

Found on the way: a static room fixture that does not list A's own door is re-applied every 2 s
(`ApplyDoorState` timer) and closes it, so a later own re-opening counted (correctly). The test therefore answers in
the same frame as the real room does.

Pre-existing flake, not from this change: `walking counts metres` failed in 2 of 4 runs here and also in one run of
`main`'s unchanged `test_stats.py` (10869b033: walked 2.93 m, counted 1.70 m). A tick that moves the pawn more than
`teleport` (0.5 m) is dropped, so an editor hitch during the 150 walking frames loses metres (#2876's check).
