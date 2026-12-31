# Linux live PIE screenshot dimensions (#2469)

The Linux development runner now distinguishes its editor window-size hint from
an explicitly requested native screenshot size. `viewport_capture.request()` uses
`HighResShot WIDTHxHEIGHT` only when the opt-in runner supplies its process-local
size. Unreal redraws the same live PIE viewport client at that size; no SceneCapture
or saved-image scaling is used. The ordinary Windows `shot` command is retained.
The two existing door/sign capture fixtures use this helper and check the original
PNG IHDR. `--render-size` defaults to 640x360.

The runner independently checks new or changed original PNGs associated with native
screenshot traces. A full native path binds exactly; a basename must identify one
file. A mismatch retains the original file and native exit code, records the path,
expected/actual/trace dimensions and SHA256, and makes the runner fail. Old PNGs
cannot validate the current invocation. Functional render tests without screenshots
record `no-screenshots`, which is distinct from a passed image check.

## Native result

One bounded 600-second invocation completed in **401.54 seconds** using Epic Linux
5.8.4 CL58902052, CPU Vulkan, the Linux development profile, reserve 13 (three shader
workers) and a 30-second CPU Automation wait. An authenticated private Xvfb plus
`-RenderOffscreen` kept the editor off the user's desktop. The project started on
`/Engine/Maps/Entry`; the fixture created an unsaved engine-only blank map containing
two cubes, a camera, a PlayerStart and the normal DefaultPawn. It entered a real
`/Temp/UEDPIE_0_Untitled_1.Untitled` GameWorld and used its player controller/camera.
No world export, canonical rebuild, Lunden materials or full apartment were needed.

| Original native PNG | Requested | PNG IHDR / native trace | SHA256 |
| --- | --- | --- | --- |
| [640x360](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2469/native-640x360.png) | 640x360 | 640x360 | `c55dea761ece5cac444f22fbaff6decff35d56c9c308544aa82a837ce4a357b4` |
| [320x200](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2469/native-320x200.png) | 320x200 | 320x200 | `ba0d674629416a370fa2eb56a0ba74dbf31bd0aaa18dd4041b7683d5c33090c0` |

![Original native PIE screenshot, 640x360](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2469/native-640x360.png)

![Original native PIE screenshot, 320x200](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2469/native-320x200.png)

Both originals were visually inspected: the two intentionally unlit cubes and the
DefaultPawn sphere are visible. The running PIE viewport was **705x464** before and
after both captures. This proves explicit native image dimensions, not a resized
ongoing editor viewport or reduced ongoing PIE CPU cost. Camera aspect was
1.7777780294 with aspect constraint enabled. ScreenPercentage was 75, Upscale.Quality
3 and AntiAliasingMethod 1. These are diagnostic settings, not product defaults or
full internal-render-resolution proof. There is no #2470 colour/readback fix claim.

Native exit **0**, runner exit **0**, outer tool/wrapper exit **0**; Automation
`Success`; `screenshotCheck: passed` and no screenshot errors. The engine emitted
the default screenshot trace twice, producing three runner records for **two unique
original PNGs**. The raw receipt is retained unchanged; this is not three images.
The first 640x360 request at 16:41:00.493 reached its first trace at 16:41:55.314
(**54.821 seconds**). The door/sign helpers therefore allow 90 seconds for the
Linux native-redraw path; Windows keeps its existing 30 seconds. This wait-only
adjustment followed the native run. All render/request/helper code used by the
native fixture remains byte-identical; no new native run was necessary.

The editor's initial AssetRegistry scan logged **258** `PACKAGE_FILE_TAG` errors
for unused, unhydrated project LFS pointers. These are present in the raw log and
are not claimed to be a clean full-project asset check. The actual engine-only
Automation test had no test errors or warnings. This tool fix does not require
hydrating or composing the full apartment. All native processes and slots were
released, the exact staged fixture was removed, and private Xvfb/auth resources
were cleaned. Postflight WSL memory was 27.956 GiB available with no swap use.

## Provenance and checks

The native run used source **base** `50771900f58d75a979199b2206edfba9b25a1d69`
plus the uncommitted candidate recorded in [candidate-provenance.json](candidate-provenance.json).
Its exact file hashes include the runner, helper, fixture, callers, unit tests and
documentation; a tracked-diff hash is also retained. The outer receipt binds the
native provenance SHA256. The subsequent wait-only change and final file hashes
are separately recorded in [integration-provenance.json](integration-provenance.json),
without rewriting the native-tested provenance.

The exact installer archive retained privately at
`/mnt/d/UnrealDownloads/Linux_Unreal_Engine_5.8.4.zip` supplied the primary source
inspection. Member CRC32, member size and extracted SHA256 are recorded in the
provenance. No full 39.8 GB archive rehash or public redistribution of Epic source
was performed. Relevant functions in that exact archive:

- `Engine/Source/Editor/LevelEditor/Private/LevelEditorSubsystem.cpp:265`,
  `EditorRequestBeginPlay`: explicitly binds `DestinationSlateViewport` to the
  active editor viewport. Floating-window settings cannot resize that path.
- `Engine/Source/Editor/UnrealEd/Private/PlayLevel.cpp:3100`,
  `CreateInnerProcessPIEGameInstance`: reuses that Slate viewport.
- `Engine/Source/Runtime/Engine/Private/UnrealClient.cpp:1624`,
  `FViewport::HighResScreenshot`: creates a native dummy render viewport at the
  requested dimensions and draws it using the same live viewport client/world.
- `Engine/Source/Runtime/Engine/Private/GameViewportClient.cpp:2270`,
  screenshot processing: handles the rendered pixels and native trace.

`python3 -m unittest discover -s tools/unreal-engine/tests -p test_linux_runner.py`
passed **23 tests** before native and again after the wait adjustment (2.468 s).
Coverage includes a zero-native-exit 1526x910 mismatch, unchanged old PNGs, rewritten
PNG evidence, colliding basenames, exact native paths, explicit per-capture sizes,
retained Windows command, and original-byte preservation. `git diff --check` passed.

Raw evidence: [native-runner.json](native-runner.json),
[native-outer.json](native-outer.json), [probe-result.json](probe-result.json),
[automation-index.json](automation-index.json), [postflight.json](postflight.json),
[editor.log](editor.log), [native-console.log](native-console.log), effective
[LowEngine.ini](LowEngine.ini), both unit logs and the private wrapper copy.
The run directory was
`/mnt/d/LundenLinux/release-2527-20261130/runs/20261130T163516877713-3592679`.

Unreal-only development tooling: no player changelog, public downstream transfer,
Windows-standard change, product material change, Shipping cook or release is needed.
Root owns final integration, publication, pinned HTTPS image comment and issue closure.

## Publication and final integration

Root integrated the reviewed change on current main; all six implementation/test
file hashes match the integration provenance. An independent upstream seasonal-capture
guidance change in `docs/development/unreal.md` was preserved outside this feature's
section, so that documentation file's whole-file hash differs. No render code changed.
See [Root review](root-integration-review.json).

Both original images were pushed in `60e339aec36286ecdcebfcecff74db8eba2419dc`,
anonymously fetched over HTTPS with exact byte/SHA256 matches
([receipts](published-images.json)), and embedded in
[issue comment 7285232588](https://github.com/solwation/lunden-3d-apartment/issues/2469#issuecomment-7285232588)
before the closing commit.
