# Linux 0.3.3 release verification (#2527)

## Published stable result (2026-11-30)

The game and optional current Linux launcher are frozen to main revision
`331c3c1a205aa79bf058a657d550735e436ddc34`. Later main changes, including
the ongoing interaction work in #2332, are outside this candidate.
The built versions are game 0.3.3, content 23 and launcher 0.3.3.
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

Before the candidate phase, the harness was strengthened to seed a marker in the actual UserData SaveGames
directory and normal diagnostic graphics settings before Apply, check both
after Apply, then start the real installed Shipping binary through the
production RunInstalled boundary. A separate restart denies all updater HTTP.
Its scope is updater-network denial, not an OS-wide firewall.

Planned own-process captures use an authenticated private Xvfb display, with no
connection to the visible WSLg desktop. The actual private-display capability
check passed; its transient auth file uses ext4 mode 0600 in a 0700 directory and
is removed after server exit. Captures use software Vulkan, SM5, a 640x360 window and
normal persisted low graphics settings, with sound disabled for the diagnostic
client. They cannot prove ordinary GPU/Windows appearance, audible water or
full multiplayer. Native UI/interactions and launcher bridge checks provide
separate functional evidence. The RunInstalled capture harness does not run
the complete Program.Main PlayerBridge startup path.

The first combined native run passed test_ui, including the K shortcut and
settings restart, but failed test_interaction when a window-covering tag matched
multiple actors. That run returned native 255 and outer 1. It is retained as a
failed combined run; water/audio assertions beyond that point were not reached.
The focused follow-up passed native, runner and outer codes 0 in 167.91 seconds,
with no logged errors: all six water sources passed off/on/repeated-on/off,
ChangeCount 0/1/1/2 and exactly true/false change events. Their spatial looping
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

The actual [Shipping result](shipping-result.json) passed with UAT/outer 0 and
no logged errors: all 5855 packages cooked; BuildCookRun took 325.52 seconds.
The [postflight](shipping-postflight.json) binds every archive file and all 258
unchanged/read-only authored files to source 331c3c1a. The
[build-info](build-info-linux-x64.json) records the exact imported source and
the archive runtime match to the installed Epic 5.8.4 Shipping ELF.
The known DrvFS TessellationTable staging retry was recovered within the same
UAT run by temporarily permitting writes to that exact supplier file; original
mode 555 and byte hash were restored. The
[transaction receipt](tessellation-permission-retry.json) records the actual
DrvFS mode 777 after the 755 request, and matching source/stage/archive bytes.
No package or cook success was fabricated.

## Actual signed installed update and offline restart

Protected [test signing run 46442875186](https://github.com/solwation/lunden-3d-apartment/actions/runs/46442875186)
passed. The exact manifest bytes and 64-byte official P256 signature were fetched
and [verified locally](test-signature-verification.json). The candidate tag
`app-v0.3.3` resolves to the locked source 331c3c1a. It was published non-latest;
global latest stayed Windows app-v0.2.4 during candidate testing. Final promotion is recorded below.
Both real official-key launchers 0.3.0 and 0.3.3 accepted this same signed
manifest in [isolated dry-runs](old-new-cli-dry-run.json), exit 0, without
downloading game payloads or starting a game in those dry-runs.

The [real candidate update](update-proof/candidate-result.json) and
[outer receipt](update-proof/candidate-outer.json) passed in 187.32 seconds.
It updated the already installed official 0.3.2/content22 baseline to 0.3.3/content23,
downloaded exactly the three changed payloads (482,266,451 bytes), retained the
previous installation and passed VerifyInstalled. Marker files in both
install/Saved and the actual UserData/Saved/SaveGames survived byte-for-byte;
the normal diagnostic GameUserSettings seeded BEFORE Apply also survived Apply
byte-for-byte. The marker is deliberately not called a loaded valid SaveGame;
separate native UI tests cover actual in-game settings save/restart.

The production RunInstalled boundary started the actual installed Shipping
binary with its real entry point and UserDir; the diagnostic capture added only
software Vulkan/SM5, low normal GUS, 640x360 window, unattended and nosound flags.
It rendered the courtyard and Swedish welcome menu on a private authenticated
Xvfb display, stayed alive 30.46 seconds after its own window appeared, accepted
WM_DELETE and exited0. Only that exact child's drawable was captured.
The [capture receipt](update-proof/candidate-outcome.json) binds its binary,
arguments, private display and raw image. Root inspected the original PNG:

![Actual installed Linux 0.3.3 after signed update, private 640x360 drawable](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2527/update-proof/candidate-shipping-window.png)

The [offline restart](update-proof/offline-result.json) and
[outer receipt](update-proof/offline-outer.json) passed in 68.20 seconds with
ZERO updater HTTP requests; its HttpMessageHandler rejects every request.
It reused the same installed candidate, UserData, save marker and persisted
graphics profile, again rendered the real welcome scene and closed with
game/outer 0. The confirmed active version stayed 0.3.3/content23 with 0.3.2 retained
as Previous. Root also inspected this original image:

![Same installed Linux 0.3.3 restarted with updater HTTP denied](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2527/update-proof/offline-shipping-window.png)

The [image/profile review](installed-image-review.json) records the limits.
This is not an OS-wide network firewall, online room/player-count integration,
audible-water proof, ordinary GPU/Windows parity or full gameplay acceptance.
The observed 8 FPS is a software-renderer observation only. No desktop screenshot
or visible user-desktop game window was used. All owned game/Xvfb processes and
slots closed normally; no forced cleanup was needed.

Raw private harness sources are retained under update-proof for audit. Their
absolute paths identify the executed host and must be configured for a different
host. The preserved source DLL hash is 0b28334e; this came from the 0.3.3 release
build before the later test build replaced that checkout's output DLL with
default-version metadata. [Provenance](harness-provenance.json) binds the intended
DLL, source blobs, published launcher SHA and imported window helper. The old
helper was imported for X11/settings only; its historical standalone main was
not executed.

## Official stable publication

[app-v0.3.3](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.3.3)
is now the official global latest release. The protected
[promotion run 46445770290](https://github.com/solwation/lunden-3d-apartment/actions/runs/46445770290)
passed the anonymous complete-channel size/hash/signature check and the separate
release-identity recheck before promotion; the promote job completed
2026-11-30 at 15:04:27 UTC. It verified every declared payload across both
Windows/Linux stable/test channels. Root reused that gate instead of downloading
the complete union again. The [official release record](official-release-proof.json)
identifies the release ID, exact source, fourteen assets and workflow jobs.

Protected [stable signing run 46444773033](https://github.com/solwation/lunden-3d-apartment/actions/runs/46444773033)
also passed. The [stable/carry proof](stable-signature-and-carry-verification.json)
verifies its official P256 signature and identical test/stable payloads except
channel. Immediately before promotion, the unchanged Windows 0.2.4/content6
stable/test manifests and signatures were freshly fetched from the real latest
and compared byte-for-byte with the pairs carried into this release.

After promotion, all eight small manifest/signature files were fetched from
the actual public /releases/latest/download endpoints and compared with the
expected exact bytes: [public latest check](public-latest-verification.json).
Linux is 0.3.3/content23; Windows remains 0.2.4/content6. The
[revision-pinned result-image URLs](image-url-verification.json) returned
HTTPS 200 with exact original SHA-256 and were embedded in
[issue comment 7282282857](https://github.com/solwation/lunden-3d-apartment/issues/2527#issuecomment-7282282857)
before the closing commit.

The minimum Linux launcher stays 0.3.0; launcher 0.3.3 is an optional official
download for the new visitor row. No private signing key was used locally.
The candidate and offline checks above, their limits and the retained red
full interaction test remain part of this delivery; stable publication does
not expand those claims.

This original-only Unreal release has no public web downstream transfer.
