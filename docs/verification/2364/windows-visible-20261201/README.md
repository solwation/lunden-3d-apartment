# Installed Windows visible check, 2026-12-01 (#2364)

This is a **partial acceptance result**, not a completed #2364 or a product change.
The signed stable Windows 0.2.8/content 10 payload is from
`e3570246e766afb610b0f5cedffa60d0699effd9` (Unreal 5.8.4). The official P256 manifest,
all 23 file sizes/SHA-256 and Epic Games Inc. Authenticode identity were checked before
launch. The existing installer/update/offline receipts for this exact release remain
in [#2567](https://github.com/solwation/lunden-3d-apartment/issues/2567) and are not
rerun or represented as a new update test here.

The user approved one visible test period of at most ten minutes in BoosterAI.
The first game started08:32:29.927UTC and the last closed 08:42:01.175UTC
(571.248seconds across the whole period). Every process used a separate prepared
installation and private userdata. Only process-owned HWNDs were captured or sent
messages; no global keyboard/mouse events or desktop images were used.

## Observed behavior

On OLW-WIN10, Windows 11 Pro 10.0.26300, Intel UHD 630 driver 31.0.101.2141, the actual
Shipping client reached the Swedish welcome menu. Targeted mouse messages selected
buttons and Enter activated them. The real settings screen changed the minimap from
off to on and the master volume from 100% to 50%. Play entered the world, two one-second
W keypresses moved the view, and K hid the minimap without changing its saved setting.
A real 2506-byte GVAS save remained after close; the whitelisted stored values are
`hud.map=true`, `audio.master=0.5`, and the saved map/location are recorded in
[save-after-close.json](save-after-close.json). Its raw player identity is not published.

The three full 2560×1440 PNG files are untouched captures, checked for CRCs and exact
IEND/EOF. [Image identity](images.json) binds them to the capture filenames and hashes.
They show the changed settings, entered game with map, and movement with map hidden.
All three showed8 FPS. This is a displayed observation during a concurrent separate
Linux import, not an isolated frame-time benchmark. The settings label was960×600;
the actual borderless HWND was2560×1440 and resolution quality 50. The default RHI was
selected by the client; its actual backend was not independently read.

## Negative results and shutdown

Attempt 1 encountered our own 2200×1600 capture guard after the game resized its
window to2560×1440. It closed with native 0; the harness failed. Attempt 2 had a capture
queued before an HWND existed and the harness stopped its own process (native −1).
Both original receipts and harness sources are retained, not rewritten as successes.

Attempt 3 produced the images and accepted the input, but its terminal tool returned
**143**. Its original receipt remained incomplete and is preserved as such; no sender
or causal explanation for the signal is proven. The terminal status does not establish
a game crash. A separate command reidentified PID 19352 by its exact executable and
start time, held its process object, sent CloseMainWindow and waited. It observed
**native exit0** at 08:42:01.175UTC. The later check found the game PID absent and no
own probe script. See [independent-close.json](attempt3/independent-close.json) and
[aftercheck.json](attempt3/aftercheck.json). The stale own slot was released only after
that check. [#2473](https://github.com/solwation/lunden-3d-apartment/issues/2473)
tracks the independent terminal/supervision problem.

## Remaining acceptance

A real interactive restart reading this save, audible output, and a broader representative
route are not established by this milestone. Earlier exact-release updater/offline
proof is reusable, but does not replace these missing gameplay observations. The physical
output sound and ordinary hardware performance are not inferred from a UI value or
an enabled audio command line. The issue stays open. No additional visible start is
authorized by the expired ten-minute period.

This is original-only Unreal verification: no public downstream code transfer,
player changelog, web behavior change or separate web-to-Unreal port is applicable.
Preparation/start/menu/walk/shutdown took place 08:21–08:45UTC with Root plus a separate
worker on #2458; the two initial retries corrected concrete private harness defects.
