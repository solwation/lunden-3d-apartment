# Linux 0.3.4 release verification (#2534)

Stable Linux **0.3.4 / content 24** was promoted on 2026-11-30 at 16:12:09 UTC
by the [protected publication gate](https://github.com/solwation/lunden-3d-apartment/actions/runs/46458760098).
All eight manifest/signature files at the ordinary public latest addresses were
then verified byte for byte against the exact signed Linux and Windows pairs.

The published game is frozen to green main revision
`a04d9cdefd9ca370f8314a712ffed885f82189c4`, with game version 0.3.4 and
content version 24. It includes the three completed #2332 changes that followed
the previous Linux candidate: separate shower jets, four animated mixer levers,
and transparent animated streams with splash rings.

The [unchanged-input receipt](unchanged-launcher-ui-inputs.json) confirms that
the official Linux launcher remains 0.3.3 from
`331c3c1a205aa79bf058a657d550735e436ddc34`. Its source and build inputs are
unchanged. The manifest generator must reuse its immutable app-v0.3.3 URL;
the minimum launcher remains 0.3.0. Game and launcher provenance are separate.

## Previously accepted update baseline

The [baseline clone](accepted-baseline-clone.json) is a separate copy of the
actual 0.3.3 installation accepted by
the production RunInstalled callback and then restarted with updater HTTP denied
in [#2527](../2527/README.md). Both version trees and existing UserData were
copied, including the real settings and SaveGames files. No confirmation was
reseeded, settings overwritten, game started or payload downloaded during this
baseline preparation.

The signed official 0.3.3 test manifest matches the installed active manifest.
Production VerifyInstalled checked every installed file; the
[baseline inspection](baseline-result.json)
passed in 34.67 seconds with outer exit 0 and no HTTP requests. The existing
SaveGames marker is deliberately still named `release-2527-preserve.sav`, so
the next update must preserve the same bytes across another real version change.
This marker establishes byte preservation, not that it is a valid loaded game save.

## Channel coordination

Windows #2533 has delivered 0.2.5/content 7 in global latest app-v0.2.5.
The [channel-baseline receipt](latest-channel-baselines.json) records all four
Windows manifest/signature files downloaded and verified
with the official P256 public key for carrying into this candidate. Its four
Linux manifest/signature files are byte-identical to the delivered 0.3.3 pairs.
The other platform's current signed pairs must be fetched again before promotion.

The [release-tool input comparison](release-tool-input-reuse.json) confirms nine
unchanged generator, verifier, release and workflow inputs against #2527. Their
existing regression results are reused. The new archive and actual signed
manifests still require the normal current-data checks and installed update proof.

## Completed source and native verification

The exact green candidate CI is
[46448396205](https://github.com/solwation/lunden-3d-apartment/actions/runs/46448396205).
The current export artifact is 15391205450 from export run 46442575345,
59,988,267 bytes, SHA-256
`a5294da9d5e3e861159a968e8700bebec3b3bd5d2e231e9d1c07d7b8648f7b6c`.
The normal freshness check validates 15 files, 9,446 uniquely zoned nodes and
327 sources against the frozen candidate. Artifact provenance records export
source `9be237228f1bef79ce4c199abeef73439fae9c5a`; it does not assert that
the export source and candidate commit are identical.

The [canonical summary](canonical-summary.json),
[step receipt](canonical-sync-result.json) and
[native runner receipt](canonical-sync-runner.json) passed all 18 normal steps
in 1,096.58 seconds, within the initial 1,200-second bound. Native, runner and
outer exit codes were all 0, with no logged errors. All 14 zones were imported;
every derived builder, post-build lighting check, compose check, import check,
new complete sync stamp and final release gate passed. All 258 authored packages
remained byte-identical and mode 444, with the frozen checkout clean afterward.
The [executed sync harness](canonical-sync.py) preserves the exact step order.
This used NullRHI and does not establish rendered appearance or audible sound.

The grouped native UI/water run passed both tests in 215.63 seconds, with
[native/runner](native-ui-water-runner.json) and
[outer](native-ui-water-outer.json) exit codes all 0 and no logged errors.
The [fresh resource gate](native-ui-water-preflight.json) preceded the single
editor invocation; [its wrapper](run-native-ui-water.py) removed only its exact
temporary fixture copies, then verified source cleanliness and all 258 protected
authored files afterward. The [exact Unreal Saved UI result](ui-result.json)
records the K map shortcut, settings
save/restart, current/older-launcher visitor states, compass and 5.753 m measurement.
The earlier checkpoint held the [log-extracted representation](ui-result.log-extracted.json).
Both are retained with their [provenance](ui-result-provenance.json): the final
Saved result additionally records a later measuring-prompt state and metadata;
every earlier logged value agrees. No test was rerun to obtain these records.
The [raw Automation report](native-automation-index.json) records both tests as
Success, with two HTTP timeout warnings in the water test for
`https://www.google.com/generate_204` and zero errors. Those warnings remain
part of the result; this is not an assertion that all external networking worked.
The [water result](water-result.json) verified two spray meshes, four animated
levers, six stream/splash pairs and six spatial looping audio bindings. All six
sources produced exactly true/false change events and relative change counts
0/1/1/2 for off/on/repeated-on/off. NullRHI/-nosound cannot establish visible
animation or audible sound. The
[focused water fixture](test_release_water.py) retains current canonical water
assertions verbatim, recorded in its [provenance](water-fixture-provenance.json),
and adds exact six-source transition/event checks.

The [normal Shipping plan](release-plan.log) passed its current import gate.
Root authorized one ordinary Shipping cook with an initial 3,600-second limit,
after its [fresh resource check](root-pre-cook-resources.json) and the worker's
[launch preflight](pre-cook-resources.json) found no competing native processes
or occupied slots, approximately 28 GiB WSL available and no swap. Diagnostic
NullRHI/software-renderer/low graphics flags are absent from the product command.

The [Shipping result](shipping-cook-result.json),
[outer observation](shipping-cook-outer.json) and
[postflight](cook-postflight.json) passed with UAT/outer exit 0 and no logged
errors; the [raw BuildCookRun log](shipping-BuildCookRun.log) is retained.
BuildCookRun took 292.46 seconds; the cook editor took 182.65 seconds,
processed all 5,880 packages and compiled 72 shaders. The completed
[build info](build-info-linux-x64.json) binds the archive to frozen source a04,
the current import and the unchanged stock Epic 5.8.4 Shipping runtime hash.
The [archive inventory](archive-files.json) records 16 files and 850,627,422
bytes before the normal release scanner excludes build/staging metadata.
All 258 authored files remained byte-identical/mode 444 and the source stayed clean.
The [exact TessellationTable staging retry](tessellation-mode-workaround.json)
temporarily changed only that vendor file after an actual copy failure; DrvFS
reported mode 777 for the requested 755. Original mode 555 was restored, and
vendor, stage and archive bytes all have the same original SHA-256. The same
UAT attempt completed successfully; there was no cook restart.

The [manifest draft review](manifest-draft-review.json) records three new blobs
totalling 482,667,079 bytes and ten reused mappings totalling 366,712,952 bytes.
The 13 installed game mappings total 849,380,031 bytes. Test/stable payloads are
identical and the launcher is reused from its unchanged official 0.3.3 URL.
The [exact generator arguments](manifest-draft-inputs.json) keep game and launcher
source commits separate. The [fresh Windows recheck](windows-pre-upload-recheck.json)
verified the carried 0.2.5 pairs again before upload.
The [draft upload receipt](draft-upload-result.json) records the actual asset
IDs, sizes and matching server SHA-256 digests on separate draft app-v0.3.4.
No new launcher binary was uploaded; the signed manifests reference the unchanged
official 0.3.3 binary in its original immutable release.

## Actual signed installed update

Protected [test signing run 46456531549](https://github.com/solwation/lunden-3d-apartment/actions/runs/46456531549)
passed. The [official signature verification](test-signature-verification.json)
checks the exact test manifest and 64-byte P256 signature; its SHA-256 is
`eabb9a4ea4c8e121ec0b9016f6ef78aea1eaca9d1cebd74ba56ae9ef3dafc4d9`.
The separate app-v0.3.4 tag resolves to the frozen game source a04. The test
candidate was published without changing global latest app-v0.2.5.
Both official-key Linux launchers 0.3.0 and 0.3.3 accepted that same signed
manifest in [isolated CLI dry-runs](old-new-cli-dry-run.json), exit 0, without
starting a game or downloading payloads.

The [production updater result](update-proof/candidate-result.json) and
[outer observation](update-proof/candidate-outer.json) passed in 184.74 seconds.
Actual Apply downloaded the three changed blobs, 482,667,079 bytes, from the
signed candidate. All pre-existing SaveGames files and settings remained
byte-identical across Apply. Production VerifyInstalled checked every installed
file. RunInstalled then started the actual installed stock Shipping executable
through the capture callback, accepted 0.3.4/content24 and retained the actual
previous 0.3.3/content23 directory. The existing named save marker remained
byte-identical after runtime; this is not a claim that the marker is a valid
loaded SaveGame or that the full gameplay route was exercised.

The [exact launch specification](update-proof/candidate-capture/execution.json)
and [capture outcome](update-proof/candidate-capture/outcome.json) bind the real
stock runtime hash, child PID/window and private authenticated Xvfb display.
Root inspected the [original candidate image](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2534/update-proof/candidate-capture/shipping-window.png):
actual courtyard and Swedish welcome menu, 640×360, not a loading/checkerboard
or uniform frame. The process stayed alive for 30.43 seconds after its own
window appeared, accepted WM_DELETE and exited 0. Its private X server and
slot were released normally. No connection to the user's visible desktop was used.
The stored graphics profile's SHA-256 remained unchanged through runtime.

This diagnostic uses software Vulkan/SM5, low stored graphics and -nosound;
it cannot establish ordinary GPU/Windows performance, audible water, visible
water animation or full gameplay. The harness invokes production
Apply/VerifyInstalled/RunInstalled with a capture callback; it does not run the
complete Program.Main PlayerBridge startup path.

The [C# harness](update-proof/Program.cs), [capture helper](update-proof/capture-installed.py),
[private display helper](update-proof/virtual_display.py),
[process supervisor](update-proof/run-phase.py), [project](update-proof/Harness.csproj)
and [configuration](update-proof/config.json) retain the executed sources.
Host-specific absolute paths require configuration on another machine; they
are recorded execution provenance. The imported X11 window helper is unchanged
from the [previous published helper](../2527/update-proof/window-helper-imported.py).

## Offline restart and reviewed images

The [actual offline restart](update-proof/offline-result.json) and its
[outer observation](update-proof/offline-outer.json) passed in 68.51 seconds,
exit 0. The same production updater handler denied every HTTP request and
recorded zero requests. The already confirmed 0.3.4 installation started again,
with previous 0.3.3 retained and the existing marker and graphics profile unchanged.
This is updater-HTTP denial, not an OS-wide firewall or a claim that every game
network request is blocked.

Root inspected the [original offline image](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2534/update-proof/offline-capture/shipping-window.png),
which again shows the actual courtyard and Swedish welcome menu. Its
[capture receipt](update-proof/offline-capture/outcome.json) records the exact
child PID/window, 640×360 pixels, 30.48 seconds alive after the window appeared,
own-window WM_DELETE and game exit 0. Both game processes, their private Xvfb
servers, auth files and owned slots were released normally. The
[independent image/cleanup review](result-image-review.json) binds both image
hashes and the explicit rendering limits.
The [proof-source provenance](update-harness-provenance.json) records the
executed harness hashes and the separately preserved official 0.3.3 launcher DLL.

## Stable publication

Protected [stable signing run 46458229339](https://github.com/solwation/lunden-3d-apartment/actions/runs/46458229339)
passed. The [stable signature and fresh channel comparison](stable-signature-and-carry-verification.json)
verified the official signature and exact payload identity to the accepted test
candidate, with stable manifest SHA-256
`4b3627c0edcf19482d692e3e444d96c9257375f835b4a856f14dfd75fe5dca75`.
The actual four candidate Windows manifest/signature assets match freshly
downloaded and signature-verified latest Windows 0.2.5/content7 files exactly.

The [official release proof](official-release-proof.json) records all 13 assets,
the successful anonymous four-channel/payload verification and the separate
identity/inventory recheck that promoted app-v0.3.4 at 16:12:09 UTC. The
[post-promotion public verification](public-latest-verification.json) fetched all
eight ordinary latest/download manifest/signature files with HTTP 200 and exact
byte/SHA matches. Latest remained the same release throughout that fetch.
No manual bypass of the protected promotion workflow was used.

The [two result images were embedded on #2534](https://github.com/solwation/lunden-3d-apartment/issues/2534#issuecomment-7284199410)
before issue closure, pinned to image commit
`f9641d4dc56a6c0346fecc45d8beea3b31140708`. Their
[public URL verification](image-url-verification.json) records HTTP 200 and exact
SHA-256/byte counts before the image comment was posted.
The independent full interaction test's covering-tag assumption remains tracked
in [#2532](https://github.com/solwation/lunden-3d-apartment/issues/2532);
a focused water test does not establish that the full interaction suite passed.

This is the original project's Linux Unreal distribution. The public downstream
has no corresponding Unreal distribution to transfer.
