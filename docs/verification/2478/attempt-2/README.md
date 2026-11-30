# #2478 attempt 2: bounded cancellation before the first image

The second actual editor invocation produced **zero PNGs** and was cancelled at its predeclared 600-second no-image gate. No fallback inventory, geometry comparison, legacy Nanite mutation or B image was reached. This is a failed image experiment and a diagnostic checkpoint, with no optimization accepted and no integration-ready claim. [#2478](https://github.com/solwation/lunden-3d-apartment/issues/2478) remains open. Implementation: `linux_release`; integration/publication: Root, session `olw-win10-codex-20261130`.

## Exact source and unchanged contract

The helper/runner/recorder source was clean `b20f794017bf68f7fd866572ed0cc7bb39cee275`. The protected world remained historical `a04d9cdefd9ca370f8314a712ffed885f82189c4`: 258 authored files at mode 0444 and 5,315 Generated/Import files. This is **not current-main canonical-import freshness**. [Prepared inputs](prepared-files.json) bind 198 files; manifest SHA-256 `9674d9ff2030006b4634c8b1e0d40944d01f338c1118231c2854b54195dbfe29`. The [preflight](preflight-guard.json) and independent [final guard](final-input-world-guard.json) passed every hash/read lock; both tracked checkouts stayed clean before documentation was added. [Previous-proof integrity](prior-proof-integrity.json) preserves the original 185-input manifest and both earlier raw archives unchanged. The [first failed experiment](../README.md) is not rewritten.

The reviewed [plan](PLAN.md) and [contract](capture-contract.json) still require two A originals before broad mesh loading, a saved full-fallback/LOD0/component inventory, legacy preparation, and two B originals at the same two #2394 cameras. The existing public `screenshot_level.render_view` SceneCapture path, fixed date/weather/exposure and native 640×360 PNGs were retained. Exact decoded RGBA equality, unchanged geometry and original PNG integrity were required, with no tolerance or resizing. This is not a PIE viewport test or the original four-camera #2394 acceptance. [Engine-source provenance](engine-source-provenance.json) and [StaticMesh API provenance](static-mesh-api-provenance.json) contain archive members/hashes/functions/lines only; no full Epic source is redistributed.

The corrected private wrapper lets canonical `main` acquire its real Zen guard **before** its real PC slot/memory gate. The slot decorator only logs recovery ownership. There is no extra acquisition or bypass. The official opt-in `record-command.py` surrounds the finite supervisor; [the exact launch argv](launch-command.json) preserves each status layer.

## One bounded invocation

[Fresh start gates](native-start-gate.json), 2026-11-30 18:52:38 UTC: WSL **27.779 GiB** available, swap **0**, Windows **21,293,920 KiB** free, no existing native process and no PC slot. The 16-CPU host reserved 13 shader threads; the native log selected **three** local compilation workers. Private authenticated Xvfb with TCP disabled and `-RenderOffscreen` kept the test off the user's desktop. [Exact identities and command](native-start-identities.json) bind recorder 2024891, supervisor 2024897, wrapper 2024898, editor 2026047 and run `20261130T185239308030-2024898`.

The supervisor started at **18:52:35.481837 UTC**. The first A render began at **18:54:53.277019 UTC**, after runner-to-Python **117.093 s**, map load **15.160 s**, ordinary lighting **0.344 s** and the pre-A guard hook **1.382 s**. The hook duration measures CPU calls/enqueue, **not all completed render-thread cost**. Ordinary sky recaptures were queued before A, but this run does not establish why the first render remained pending. No A wait is attributed to Nanite or to recapture work.

At **19:02:35.904950 UTC**, with no completed PNG, the supervisor sent SIGTERM only to its own wrapper, exactly as planned. WSL still had **22.417 GiB** available and swap 0. No memory-pressure cancellation or timeout extension occurred. The supervisor finished at **19:02:48.921719 UTC**, **613.440 s** after start, within its unchanged 900-second wall / 930-second final cleanup bounds. No wrapper KILL was needed. No retry, additional editor, image, signal trace or product change followed.

## Actual statuses, without normalization

| Layer | Recorded result |
| --- | --- |
| Canonical runner | `passed=false`, `completed=true`, `RunCancelled`, recorded exit 143 / signal 15; function return 143 |
| Private wrapper | **Normal exit 143**; waitid `CLD_EXITED`, waitpid raw **36608**, no terminating signal |
| Finite supervisor | **Normal exit 1**; recorder waitpid raw **256**, no terminating signal |
| Recorder | Completed receipt, intended exit **1**, no wrapper signal |
| Outermost tool | Actual reported exit **1** |
| PNG / legacy SetNaniteSettings calls | **0 / 0** |
| Fallback / geometry / pixel acceptance | **Not reached / not reached / failed with zero images** |

The editor's kernel raw wait is **not retained by the cancellation path**. The canonical runner's cancellation status 143 must not be presented as that missing raw wait or as proof of how the editor terminated. This was an intentional, recorded own-wrapper cancellation, not a spontaneous #2473 reproduction. [Runner result](runner-result.json), [raw editor log](runner-editor.log), [raw console](native-console.log), [private wrapper receipt](native-outer.json), [supervisor raw waits](supervisor-result.json), [recorder raw wait](recorder-result.json) and [actual tool completion](outer-tool-status.json) remain separate.

[Progress](images/progress.json) remains an incomplete first-A snapshot, with no images and no Nanite changes. `comparison-result.json` was never produced. The approved [offline analyzer](analyze-images.py) ran once and returned 1: [its result](image-comparison.json) records no images/pairs and the missing result-file error. `screenshotCheck=not-run` is not approved image evidence. There are no result images to embed or inspect, and this checkpoint does not close #2478.

## Partial lighting evidence and real recorder use

The unchanged [#2542 helper](guard_acceptance.py) completed its **pre-A portion**: actual map pre-use/day/evening role checks, two foreign-light rejection controls with exact owned-actor destruction, and restoration of the contractual day/weather settings. [Its receipt](images/guard-acceptance-2542.json) has `beforeACompleted=true`, but `afterBCompleted=false` and `completed=false`. Pilot loading/day/evening acceptance was **not reached**. This partial receipt cannot stand for the full #2542 acceptance; its owner assesses it separately.

[#2503](https://github.com/solwation/lunden-3d-apartment/issues/2503) gains [a source-bound actual recorder-use receipt](recorder-use-2503.json) from this already necessary invocation, without another claim or run. It preserves the supervisor's actual child exit 1/raw 256 and the distinction from the private wrapper's normal 143/raw 36608 and canonical cancellation. The recorder's own `callerToolExitCode=null` is retained; the separate tool receipt supplies 1. This closes a persistence gap in this observed failure chain, without identifying the historical unknown signal sender or claiming the native image job passed.

## Independent cleanup and preserved bytes

[Independent identity-bound postflight](native-final-cleanup.json), **19:06:48 UTC**, found all **nine** exact recorded PID/startTicks identities absent: recorder, supervisor, wrapper, editor, Xvfb, two TraceServer identities, `uba-orphankill` and owner-managed Zen. The exact auth file/directory, PC slot and Zen 8558 guard path were absent. This postflight only read those recorded identities/paths; it sent no signals and deleted nothing. Canonical and private receipts also confirm released ownership and no cleanup error or outstanding unreaped wrapper.

[The raw manifest](raw-manifest.json) binds **37 byte-exact files, 843,129 bytes**, including empty recorder console output. A scoped `.gitattributes` preserves raw `.log` bytes instead of normalizing line endings or whitespace. [The publication artifact manifest](artifact-manifest.json) binds this complete addition except itself. Original absolute paths identify the source run, not portable commands to rerun it.

No Nanite skip policy, fallback equivalence, geometry equivalence, visual equivalence or performance gain has been established. Any next experiment needs its own concrete diagnosis and reviewed budget; this checkpoint authorizes none. Documentation of this original-only Unreal development-tool experiment has no player changelog or public-app transfer.
