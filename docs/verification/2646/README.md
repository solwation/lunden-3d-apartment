# #2646: the day's chores shared between a Windows player and a web player

Unreal 5.8.4 on OLW-B-W11 at main `6caaac2e` plus this change. The web's rules are #1976 (`src/choresync.js`, room
`cloudflare/chores.js`, `main.js` `ghosts.onChores`, `TasksManager.completeGoal(task, goal, by)`). Every Worker used
here is a private `cloudflare/dev.mjs` on a loopback port, never production; the players are synthetic profiles
("Klara" on Windows, "Åsa" on the web). No packaged Windows build was made.

## What was ported

- **Launcher** (`unreal/Launcher/SharedRoom.cs`): the game may send `shared\tch\thi\t<key>` and
  `shared\tch\tg\t<key>\t<day>\t<task>\t<goal>`, which leave as the web's `{t:'ch', k:'hi'|'g', u, d, i, g}` (goals at
  least 250 ms apart: the room drops one within 0.8 × `CHORE_SYNC.every`). The room's `L` list and each `g` become
  `ch <welcomes>` and `cg <rev> <day> <task> <goal> <mine> <name>` rows of the Shared table (a goal noted once, at most
  600, cleared at each welcome).
- **Game** (`build_tasks.py`, `BPC_LundenTasks`): `Register` is `completeGoal`. Our own goal (`CompleteGoal`, the bed
  care, the dishes, the rest) is told to the room; another player's goal (`CompleteShared`) counts for our same task
  and is kept in the record's `Shared`. When the last goal falls into place we are paid only if one goal was our own;
  done wholly by others the task is done for nothing (0 points, not counted, and that day's bonus is not paid). The
  helper key (`lunden.helperKey`) is made once per profile (`HelperKey`). A new connection (`ch`) makes the game say
  `hi` and re-send today's own goals; rows of another day are skipped.

## Checks

- `build_tasks.py` (rebuilt: `LUNDEN_TASKS_OK 7 tasks 4 signals beds 4 ddd95c3b54a70129`), then `build_tasks.py --check`,
  `build_bedcare.py --check`, `build_dishes.py --check`, `build_player.py --check`: all exit 0.
- `node tools/unreal-engine/tasks-contract.mjs --check`: 7 tasks, 4 ported goals, 10 waiting (the contract now also
  checks the four web lines of the shared rules it follows).
- `dotnet test unreal/Launcher.Tests`: 107 passed, 5 skipped. Among them `SharedChoresUseTheWebProtocol` (the wire) and
  `WebAndWindowsShareTheChoresThroughTheLocalWorker`: the launcher and a web player
  (`tools/unreal-engine/tests/chores-web-client.mjs`, which runs the web's own `choresync.js`, `completeGoal` and
  `onChores`, read from their source) do "Bädda efter vilan" in a local Worker: Åsa's rest reaches Windows as
  `cg … makeBed rest 0 Åsa`; the Windows bed finishes Åsa's task, paid once (+15, own `rest`, helper `Klara`); the same
  goals again reach nobody and pay nothing; Åsa's reconnect gets the list `bed:0:Klara`, `rest:1:` and is not paid
  again; a new Windows connection re-sends its bed and gets `bed 1`, `rest 0 Åsa`.
- `tests/test_chores.py` (PIE on `L_Lunden` with rendering, slots isolated): 18/18 checks
  ([unreal-chores-result.json](unreal-chores-result.json)). A real rest (E) registers and tells `makeBed.rest`; Åsa's bed
  row finishes the task, paid once (+15, statistics +1); repeated rows, a third player's same goal and a real E on the
  rumpled bed pay and tell nothing; a reconnect sends `hi` and the rest only; a task done by Bo alone is done for 0 and
  blocks the day's bonus; the record and key survive a restart; another day's rows are skipped.
- The opt-in live test `WindowsGameAndWebShareTheChoresLive` (`LUNDEN_TEST_UE_EDITOR`, `LUNDEN_TEST_CHORES_LIVE=1`): the real
  game in PIE on `L_Lunden` (`test_chores_live.py`, profile "Klara") and the web player ("Åsa") through the launcher's
  PlayerBridge and one local Worker ([live-run.txt](live-run.txt)). Every step passed: Klara's real rest (E) reached Åsa as
  `{k:'g', g:'rest', n:'Klara'}`; Åsa's bed paid Åsa once (+15) and finished Klara's task once (+15, `Shared`
  `makeBed.bed`); Klara's real E on the rumpled bed and Åsa's repeated bed goal changed and told nothing; Åsa's reconnect
  got `rest:0:Klara`, `bed:1:` and was not paid again; after a restart of PIE the game said `hi`, re-sent its rest, read
  the room's list (`SeenRev` 3) and its record was unchanged, with the same helper key.
  The run was made with `-nullrhi`, and the automation run ended with exit 255: under `-nullrhi`, L_Lunden's canvas monitors
  (`BP_LundenLime`, `BP_LundenLift`: `BeginDrawCanvasToRenderTarget` gives no canvas) log Blueprint runtime errors that
  fail any automation test in that map. `LiveNetworkEditor` now starts this script with `-RenderOffScreen`. A clean rerun
  with rendering was not possible before handing over, because the editor slot was taken by other work.

![The Windows tasks window: after the rest, after Åsa made the bed, and with a task done by others](unreal-tasks-window.jpg)

Left: after a real rest, "Vila i en säng" is ticked. Middle: after Åsa's bed, "Bädda efter vilan · +15 Utfört" (the
list scrolls; its second goal is ticked below). Right: "Diska efter dig · +0 Utfört", done by Bo alone for nothing.

## Visible differences (web vs Windows)

- No badge "<namn> hjälpte till med ett uppdrag" or "… blev klart av de andra – inga poäng den här gången": the Windows
  game has no badge line yet (new follow-up).
- The window's look (no ☐/☑/✓ or emoji, a small window whose list scrolls, no cards): #2889. The note in the cup
  cabinet, the hints button, hidden tasks and the done badge and sound: #2888.
- Pictures are editor screenshots of PIE (the menu behind the window is the pause menu the window opens from).
