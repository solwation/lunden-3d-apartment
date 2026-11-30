# Linux 0.3.3 release verification (#2527)

## Status: candidate preparation, not a published release

The game and optional current Linux launcher are frozen to main revision
`331c3c1a205aa79bf058a657d550735e436ddc34`. Later main changes, including
the ongoing interaction work in #2332, are outside this candidate.
The intended versions are game 0.3.3, content 23 and launcher 0.3.3.
The minimum launcher stays 0.3.0: installed launchers continue ordinary game
updates, while the older bridge omits the online count until the user downloads
the optional current Linux launcher.

## Completed source and import checks

The [source-bound results](source-verification.json) cover 15 existing release,
import/manifest, compass and presence checks. Eleven focused launcher
PlayerBridge/PlayerRoomBudget tests also passed on the same frozen sources.
The Unreal export CI is green at the exact candidate:
[run 46427429441](https://github.com/solwation/lunden-3d-apartment/actions/runs/46427429441).

The reused export artifact 15322814332 has SHA-256
`aa376e72e314629e49229ec5af9f298be264e5e8c3d8cfe8e693bcd7e90875c0`
and 59,895,052 bytes. The normal current-export check validates all 12 files,
9,427 uniquely zoned nodes and 325 sources against this candidate.
Its original source commit is `be0408397e4f92f68e51e1b9ad57bad3f9f20cb8`;
this is validated source reuse, not an assertion that artifact provenance
and candidate commit are the same.

The [canonical continuation](canonical-summary.json) passed all 18 steps,
including every normal derived builder, the post-build Lighting check, compose
check, import check, newly written complete sync stamp and final release gate.
Native, runner and outer exit codes were all 0 in 314.21 seconds, without
logged errors. All 258 authored packages remained byte-identical and read-only.
The successful continuation reused all eleven zones from the completed import.
Its predecessor reached the fixed 1,200-second deadline during exterior
collision rebuilding, returned native 124 and outer 1, and remains a failed
attempt. The same source, export, generated results and warm cache were then
continued with a bounded 3,600-second budget; no gate was bypassed.
Earlier setup failures and the separate Zen-port conflict (#2528) are retained
in the private execution records.

These were NullRHI checks. They establish asset/import state, not rendered
appearance, actual audio output or ordinary GPU/Windows performance.

## Launcher and updater preparation

The [launcher build record](launcher-build-linux.json) identifies the real
self-contained Linux 0.3.3 binary and official public-key fingerprint.
Only the public key was used locally. Protected GitHub signing remains required.

The [baseline installation](baseline-result.json) used the production updater
and the official P256-signed Linux 0.3.2/content22 test manifest. All fourteen
file mappings (848,899,108 bytes) downloaded and passed VerifyInstalled; a
marker outside the version tree survived. The harness explicitly confirmed
this baseline to seed a previously accepted installation. It did not start
the baseline game, and this result is not a game-start confirmation.

The next candidate phase must seed a marker in the actual UserData SaveGames
directory and normal diagnostic graphics settings before Apply, check both
after Apply, then start the real installed Shipping binary through the
production RunInstalled boundary. A separate restart denies all updater HTTP.
Its scope is updater-network denial, not an OS-wide firewall.

Planned own-process captures use software Vulkan, SM5, a 640x360 window and
normal persisted low graphics settings, with sound disabled for the diagnostic
client. They cannot prove ordinary GPU/Windows appearance, audible water or
full multiplayer. Native UI/interactions and launcher bridge checks provide
separate functional evidence. The RunInstalled capture harness does not run
the complete Program.Main PlayerBridge startup path.

The first combined native run passed test_ui, including the K shortcut and
settings restart, but failed test_interaction when a window-covering tag matched
multiple actors. That run returned native 255 and outer 1. It is retained as a
failed combined run; water/audio assertions beyond that point were not reached.
The focused follow-up passed native, runner and outer codes 0 in167.91seconds,
with no logged errors: all six water sources passed off/on/repeated-on/off,
ChangeCount0/1/1/2 and exactly true/false change events. Their spatial looping
SW_LundenTap/Shower bindings match the exported outlets. Under -nosound,
is_playing was false throughout, so no audible output is claimed.
The [retained inventory and water result](covering-water-diagnostic-result.json)
and [executed fixture](test_release_water_diagnostic.py) record the full scope.
Twelve original-panel tags intentionally also match BP_WallAOClothDepth_C helpers;
there are no duplicate real panel meshes or doubled streamed levels. The older
full test assumes every shared panel tag selects exactly one actor. That separate
test defect is tracked in [#2532](https://github.com/solwation/lunden-3d-apartment/issues/2532)
without changing this frozen candidate. The native command/revision is bound by
the [runner receipt](covering-water-diagnostic-runner.json), with the external
process observation retained [separately](covering-water-diagnostic-outer-observation.json).

The [normal release plan](release-plan.log) passed on the clean locked source.
Root authorized one Shipping cook with a 3,600-second initial bound, ordinary
product settings and warm cook caches. The [pre-cook resource check](pre-cook-resources.json)
found no competing engine/game processes,28.1GiB WSL available and no swap.
The slot/memory gate runs again at launch; only one heavy native job may run.

Pending: Shipping cook result, official signed candidate,
real installed update/start/save-marker preservation/restart, image review,
stable promotion and final publication receipts. This document does not
claim those steps passed.

This original-only Unreal release has no public web downstream transfer.
