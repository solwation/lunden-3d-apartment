# #2674: shared state per Worker feature, day change and reconnection

Inventory of the player-visible shared state that the Worker room (`cloudflare/players.js`) and its HTTP stores hold,
with the Windows counterpart, the evidence for a day change and for a reconnection, and whether repeated events are
suppressed. It complements the module audit of G16 in
[#2365 inventory](../2365/inventory-2026-12-06.md#g16) (module → Windows counterpart), which stays as it was.
Game rules belong to the domain issues (#2342, #2343, #2350, #2351, #2352, #2353, #2354, #2660 and the others named
below). This file only records whether the shared state survives a day change and a reconnection.

- **Web and Worker revision:** `main` [6a434264](https://github.com/solwation/lunden-3d-apartment/commit/6a434264).
  No file under `src/`, `cloudflare/` or `unreal/Launcher/` changed between #2673's run (`e0962f79`) and this revision.
- **Windows build:** installed signed Lunden 0.2.17 (`app-v0.2.17`, source `8685f27f`, content 19, manifest
  `b3f85778…`, Authenticode verified by the launcher's own `SignerIdentity.Compiled`;
  [install-receipt.json](install-receipt.json), [extract.json](extract.json)). The live chores check used the editor
  build of the same `main` revision (see check 3).
- **Players:** synthetic profiles only, in private loopback `cloudflare/dev.mjs` rooms (never production).

## Day boundaries in the shared state

Two different "days" exist, on the web and on Windows alike:

- **The shared world time** (`tm`, `cloudflare/roomtime.js`, `src/timesync.js`; Windows `RoomClock.cs`,
  `build_world_clock.py`). It drives the sky, the lights, the seasons and the paddock. Crossing midnight is a change of
  world time only; no other shared state is keyed by it.
- **The local calendar day** (`TasksManager.localDay`; Windows `BPC_LundenTasks.Today`). It keys the daily tasks and
  the shared chore goals (`ch`, `d` = `YYYY-MM-DD`). The room keeps `CHORE_SYNC.days` days in memory; each client skips
  rows of another day. A world-time midnight therefore does not start a new task day, on either client. This is the
  web's own design, not a Windows gap.

No other shared Worker state carries a day. The life state (`lx`, `li`) expires after `LIFE_SYNC.keepDays` untouched
days of real time; the watered plants and made beds have no daily reset on the web either.

## Inventory

Status: **D** delivered on Windows, **D+O** partly delivered with an open issue, **O** not ported (owner issue),
**L** Later group without a Windows client, **–** not shared state.

### Room socket (`/players`)

| Feature | Worker key | Windows path | Status | Day change | Reconnection | Repeated events |
|---|---|---|---|---|---|---|
| Presence, movement, away | `w` `j` `s` `x` | `PlayerRoom.cs`, `BPC_LundenNetworkPeers`, `BP_LundenPeer` | D | – | [#2292](../2292/README.md); check 1, check 2 (`LauncherAndWebPeerExchangeMovementAndResumeOneIdentityOnLocalWorker`) | identity kept, no `x` on away (check 1) |
| Join and leave notices | welcome diff | `RoomNotices.cs`, `build_room_notices.py` | D | – | check 2 (`PlayerBridgePublishesOnlyPostWelcomePublicDisplayNames`) | only post-welcome names |
| Shared world time | `tm` | `RoomClock.cs`, `build_world_clock.py` | D | **check 1** (23:59:57 → 00:00:02) | **check 1** (Windows and mobile away and back on the same revision) | **check 1**: 4 sends for 4 changes, none on welcome |
| Sky, seasons and paddock driven by world time | via `tm` | `build_world_clock.py`, `test_season_world_clock.py`, `paddock_ponies.py` | D | check 1 (night sky after midnight); [#2660](../2660/README.md) (seasons) | [#2660](../2660/README.md) (paddock reconnect) | – |
| Chat and typing | `m` `k` `mx` | `SharedRoom.cs`, `WBP_LundenSharedChat` | D | – | [#2293](../2293/README.md); check 2 (`SharedChatDoorsAndFallUseTheSameLocalWorkerConnection`, `TypingSnapshotDropsFlagsOnMessageLeaveAndDisconnect`) | room rate rule (#2293) |
| Doors | `dr`, welcome `doors` | `BP_LundenSharedDoorListener` | D | – | [#2293](../2293/README.md) (new client gets the door in the welcome); check 2 | one state change per broadcast (#2293 PIE) |
| Lives and falls | `fall` `life` `hurt` | `SharedRoom.cs`, player life | D | – | [#2293](../2293/README.md); check 2 | one answer per fall id |
| Held and placed things | `th`, welcome `things` | `BPC_LundenSharedThings`, `ThingSpace.cs` | D+O (#2773, #2775, #2781) | – | [#2616](../2616/README.md); check 2 (`WebAndWindowsTakeTheSameThingThroughTheLocalWorker`: both reconnect) | stale rows ignored (`at`) |
| Held cat | `th` (cat ids) | `build_indoor_cats.py`, `HeldCatTests` | D | – | [#2656](../2656/README.md); check 2 (`HeldCatCrossesTheLocalWorkerBothWaysAndAfterReconnecting`) | – |
| Watered plants | `lx` (watering) | `build_watering.py`, `shared_room_life.py` | D | no daily reset (web too) | [#2650](../2650/README.md); check 2 (`WebAndWindowsShareTheWateredPlantsThroughTheLocalWorker`: both sides reconnect) | same word after reconnect |
| Made beds | `lx` (beds) | `build_bedcare.py`, `shared_room_life.py` | D | no daily reset (web too) | [#2652](../2652/README.md); check 2 (`WebAndWindowsShareTheBedsThroughTheLocalWorker`) | – |
| Shared chore goals | `ch` (`hi`, `g`, `L`) | `build_tasks.py`, `SharedRoom.cs` | D | local calendar day, rows of another day skipped ([#2646](../2646/README.md)) | **check 3** (real game in PIE and a web player; both reconnect) and check 2 | **check 3**: repeated goals pay and tell nothing |
| Life items, dishes, food | `li`, `consume` | – | O (#2342, #2341) | – | – | – |
| Crumbs and dust | `lm` | – | O (#2900) | – | – | – |
| Greeting, kiss, hug | `g` | – | O (#2672) | – | – | – |
| Toaster, bell, BIO reactions | `c` `snd` `rx` | – | O (#2341, #2357, #2352) | – | – | – |
| Conversation lines | `cv` | – | O (#2672, social gestures; no own child) | – | – | – |
| Pool table | `pool` | – | O (#2350) | – | – | – |
| Boule | `bl` | – | O (#2350) | – | – | – |
| Football | `ft` | local football only | O (#2351) | – | – | – |
| Music and DJ | `mus` | – | O (#2354, #2689, #2690) | – | – | – |
| Cinema and TVs | `cinema` | – | O (#2352, #2677) | – | – | – |
| Spectator screens | `scr` | – | O (#2353) | – | – | – |
| Snake | `snake` | – | O (#2353) | – | – | – |
| Paddock leader | `pk` | local ponies on world time | O (#2962) | – | – | – |
| Picnic | `pc` | – | O (#2700) | – | – | – |
| Shared catch | `df` | – | O (#2698) | – | – | – |
| Squirrels | `sq` | baked day | O (#2946) | – | – | – |
| River fish | `rf` | local fish | O (#2345) | – | – | – |
| Targets, shots, combat | `tg` `a` `f` | – | L (G18, #2356) | – | – | – |
| Graffiti | graffiti block | – | O (#2340, group parent; no own child) | – | – | – |

### HTTP stores

| Feature | Endpoint | Windows path | Status | Day change | Reconnection | Repeated events |
|---|---|---|---|---|---|---|
| Drawings | `/drawings` | `DrawingBridge.cs`, `DrawingCloud.cs` | D | – | [#2637](../2637/README.md) (`DrawingCloudTests`) | – |
| Boards and top lists | `/boards`, `/scores` | `BoardsBridge.cs` | D+O (#2343) | – | [#2343](../2343/README.md) | – |
| Furniture layout and fabrics | `/layout` | `FurnitureLayoutBridge.cs` | D | – | [#2647](../2647/README.md), [#2648](../2648/README.md) | – |
| Real weather | weather proxy | `WeatherBridge.cs` | D | follows the world time ([#2608](../2608/README.md)) | – | – |

## Checks

1. **Day change across midnight with three ordinary clients** (`tools/unreal-engine/tests/packaged-world-clock/run.sh`
   from #2673, unchanged, on ports 8774/8795/8796): installed signed Windows 0.2.17, a desktop Chromium and a Pixel 7
   touch profile in one local room behind the logging relay. Passed (`WORLD_CLOCK_2673_OK`,
   [world-clock-2674.json](world-clock-2674.json)):
   - shared pause at 2026-04-15 23:59:57 from the web: all three at 0 ms;
   - Windows (Esc menu) and mobile (pause overlay) away and back on revision 1: identities unchanged
     (`8b634126`, `5a223524`), 4 away closes (4100), no leave events, Windows kept its anchor and re-anchored the same
     revision on its new welcome, the mobile's silent welcome added no notice;
   - resume from the mobile clock panel past midnight: 2026-04-16 00:00:02.762, errors desktop −1 ms, mobile −19 ms,
     Windows −4 ms;
   - 13:30 typed and paused from the web panel: all three at 0 ms;
   - events once: 4 client `tm` sends for 4 changes, none on welcome. A duplicate `tm` frame injected by the relay
     was ignored by mobile and Windows; the sending web client re-applied it once (same state, no notice), the
     synthetic case #2673 recorded (the Worker never repeats a broadcast). No page errors.
2. **Reconnection per delivered activity through the real launcher and Worker** (`dotnet test unreal/Launcher.Tests`
   in WSL, filter `SharedRoom|SharedChores|SharedThings|SharedBeds|SharedWatering|RoomNotices|PlayerBridgeTests`):
   24 passed, 0 failed (the opt-in live test counted as a pass without running; it is check 3). Each live test runs the
   launcher's `PlayerBridge` against a fresh `cloudflare/dev.mjs` and a web client built from the web's own modules,
   drops and reopens connections, and asserts the room's welcome state and that repeated events reach nobody.
3. **Chores with the real Windows game and a web player** (`WindowsGameAndWebShareTheChoresLive`,
   `LUNDEN_TEST_CHORES_LIVE=1`, run with Windows `dotnet` in the Windows checkout of `6a434264` after a complete
   `sync-import.ps1`; PIE on `L_Lunden` with `-RenderOffScreen`): passed, 1/1, exit 0 in 2 min 48 s
   ([live-run.txt](live-run.txt)). This is the clean rendering rerun that #2646 could not make (it ran under
   `-nullrhi` and ended with exit 255). Klara's real rest (E) reached Åsa as `{k:'g', g:'rest', n:'Klara'}`; Åsa's
   bed paid Åsa once (+15) and finished Klara's task once (+15, `Shared` `makeBed.bed`); Klara's E on the rumpled bed
   and Åsa's repeated bed goal changed and told nothing; Åsa's reconnect got `rest:0:Klara`, `bed:1:` and was not paid
   again; after a PIE restart the game said `hi`, re-sent its rest and its record was unchanged with the same helper
   key.

![Windows 0.2.17 just after midnight on 16 April: night sky, lit windows, the two web players present](windows-after-midnight.jpg)
![Desktop web at the same instant](desktop-after-midnight.jpg)
![Mobile web at the same instant](mobile-after-midnight.jpg)

The web views stand at the House L façade and Windows in the courtyard, so the framing differs by design. The chat box
covering "Spelare online" in the Windows HUD is #2983.

## State gaps found

No new gap in the delivered activities: every D row has day-change evidence where a day applies, a reconnection
check and duplicate suppression. Already open state gaps in delivered rows: #2781 (shared things can lose the room's
rows about one's own things after a player switch) and #2773 (shared things live with browser, launcher and game at
once). The not-ported shared features are listed above with their owner issues; rows naming only a group parent have
no dedicated child issue yet.
