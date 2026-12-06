# #2652: rest, rumpled bed and bed making in the Windows game

Unreal 5.8.4 on OLW-B-W11, Play In Editor on `L_Lunden` with rendering (`-RenderOffScreen`), every Lunden slot moved
aside first. Web: `web-shots.cjs` against a local server of the same web revision, with the camera of the Unreal
pictures (`unreal-bedcare-result.json` `camera`, Unreal's 48° horizontal view = the web's 31.1° vertical view).
No packaged Windows build was made.

## What was ported

- `export-bedcare.js` runs the web's own `BedCare` in the export and writes `interaction.bedCare`: six care units
  (the double bed, the daybed, the four bunk berths) with the web's ids, and each unit's duvet rumpled by the web's own
  `preview(1)`. `build_bedcare.py` makes one rumpled mesh per duvet node and `BPC_LundenBedCare`.
- Lying down in a bed (ordinary E) rumples it: the made duvet is hidden and the rumpled one shown.
- E on a rumpled bed (empty hand) makes it after `BED_CARE.seconds` (1.4 s) instead of lying down, and calls
  `BPC_LundenTasks.CompleteGoal('makeBed', 'bed')`. `tasks-contract.mjs` moves `makeBed.bed` from `waiting` to
  `signals`: "Bädda efter vilan" is the first daily task done with ordinary input alone.
- The rumpled list is saved per profile and shared as the web's `LifeParts` `beds` part through the launcher
  (`SharedRoom`: `bed` row and `{t:'lx', k:'beds', d}`), with the same rules as the watering part (#2650).

## Checks

- `node tools/unreal-engine/check-export.mjs` on the full export of the pushed sources: current, 25 files, 10180 nodes,
  403 sources, at main `0cc745e5` with this change, both on the export directory and on the clone's imported
  `unreal/Lunden/Import`. The bed care block is byte-identical between the exports before and after rebasing on
  #2642/#2653/#2651.
- `node tools/unreal-engine/tasks-contract.mjs --check`: 7 tasks, 4 ported goals (with #2651's two), 10 waiting.
- `build_tasks.py --check`, `build_bedcare.py --check`, `build_player.py --check`: passed after the last rebuild on
  `0cc745e5`. (`build_player.py` itself exits 1 when it rebuilds `BPC_LundenStepSurface`/`BPC_LundenRest`: their callers
  log transient compile errors meanwhile, the #2867 family; the build and its `--check` pass.)
- `dotnet test unreal/Launcher.Tests`: 104 passed, 5 skipped (all launcher tests), among them
  `SharedBedsUseTheWebPartProtocol` and `WebAndWindowsShareTheBedsThroughTheLocalWorker` (a private
  `cloudflare/dev.mjs` on loopback, the web player from `tests/watering-web-client.mjs ... beds` with the web's own
  `LifeParts`: late Windows connection, a Windows change heard on the web, a web reconnection, a web change heard by
  the launcher). Never the production KV.
- `test_bedcare.py`: 13/13 in PIE (`unreal-bedcare-result.json`): real E rest rumples the double bed and registers
  `makeBed.rest`; real E on it makes it (no rest), registers `makeBed.bed` and finishes makeBed; lying again rumples it;
  a map restart keeps it rumpled; injected `bed` rows: the room's word replaces ours and keeps a foreign id, an
  unchanged word is not answered, a change is told as the whole list, a room without a word is told ours.
- `test_tasks.py`: 18/18 in PIE (`unreal-tasks-result.json`), now with real E bed making instead of `CompleteGoal`
  for `makeBed.bed`, and the repeat day paying 3 after a real rest and a real making.

## Pictures (same camera)

- `made-web-unreal.jpg`: the double bed made, web left, Unreal right.
- `rumpled-web-unreal.jpg`: after a rest, web left (the web's `apply(false)`), Unreal right (after a real E rest).
- `unreal-made-again.jpg`: Unreal after the real E bed making.

## Visible differences

- The web's right-hand bedroom wall is peach, Unreal's is white (also in the made pair, not caused by this change).
- The web pictures show the "Skanna för mobil" card, a web-only overlay.
- The duvet changes at the end of the 1.4 s in Unreal; the web's preview smooths it gradually.
- Not ported (deviations): the action's touch menu and its refusal texts, the `städa` cheat's bed making, linen
  choices on the rumpled overlay (it copies the node's current material).
