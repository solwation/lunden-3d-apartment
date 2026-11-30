# #2478: blocked Nanite comparison, no optimization accepted

One actual Unreal invocation stopped at a pre-existing light-count guard before any image, fallback inventory or Nanite mutation. This is a **red diagnostic checkpoint**, not a fix, successful image comparison, performance improvement or integration-ready handoff. [#2478](https://github.com/solwation/lunden-3d-apartment/issues/2478) returns to backlog pending [#2542](https://github.com/solwation/lunden-3d-apartment/issues/2542), the independently recorded light-count regression. Implementation: `linux_release`; integration/publication: Root, session `olw-win10-codex-20261130`.

## Source and bounded plan

The clean helper/runner source was `4a5d05b6c5c2b748a683483812b063397b29c300`. The protected world was historical `a04d9cdefd9ca370f8314a712ffed885f82189c4`, with 258 authored packages and 5,315 Generated/Import files. This is **not** a current-main canonical-import freshness claim. The current committed AA0 Linux profile was unchanged. [The exact contract](capture-contract.json), [prepared plan](PLAN.md) and [185-input manifest](native-attempt-1/prepared-files.json) bind the selected source, world and private scripts. The prepared plan is preserved as it existed before execution; the outcome below supersedes its “not started” status.

The intended single-process A/B used the existing public `screenshot_level.render_view` SceneCapture path and two historical #2394 cameras (fruit bowl and start), each at native 640×360. It would render A before any broad mesh preload, then inventory saved full fallback settings/LOD0 counts/bounds/materials, apply the legacy all-Generated rebuild, and render B at the same cameras/sky/exposure. Exact original PNG integrity and decoded RGBA equality were required, without tolerance or resizing. Those phases were **not reached**. This was not a PIE viewport screenshot test or original #2394 four-camera acceptance.

The [source/log diagnosis](source-log-diagnosis.json) records 197 historical static-mesh wait rows spanning 100.713 seconds and 3,508 historical changes. The span is not the full preparation time; no speedup is inferred. [Installed 5.8.4 source provenance](engine-source-provenance.json) identifies archive members, functions/lines and hashes. `DoesPlatformSupportNanite`/`UseNanite` rejecting disabled Nanite is necessary context, not proof of equal fallback geometry. No full Epic source is included.

## Two distinct attempts

The [first preflight attempt](preflight-attempt-1/supervisor-result.json) ended after 0.503 seconds, with **zero editor starts**. Authored bytes matched, but all 258 source files had mode 0644 while the new guard required read-only files. Its [six raw files](preflight-attempt-1/raw-manifest.json) are byte-preserved; the failed attempt was never rewritten as green.

Root then authorized exactly those manifest-bound files to change 0644→0444. Every file had `nlink=1`; SHA-256 was checked before and after. [Original paths/modes/hashes/link counts](authored-mode-before.json) and [after receipt](authored-mode-after.json) preserve the change and allow later restoration. No Generated/Import/engine file or directory mode was changed. [The corrected guard](corrected-preflight-guard.json) passed for 258 read-only authored files, 5,315 cache files and all 185 inputs; both tracked checkouts were clean. Final prepared-manifest SHA-256: `74af30095d578a54f205378c847405414f904b76a605f762dfef90187dd84a3e`.

The **only actual editor invocation** began under a new Root go at 18:13:06.446 UTC on 2026-11-30. [Fresh gates](native-attempt-1/native-start-gate.json): WSL 27.820 GiB available, swap 0, Windows 22,885,984 KiB free, no existing native process or PC slot. The 16-CPU host reserved 13 shader threads; the log selected three local compilation workers. Private authenticated Xvfb and `-RenderOffscreen` isolated it from the user's desktop. [Exact supervisor/wrapper/editor identities and command](native-attempt-1/native-start-identities.json) bind run `20261130T181310834016-1274377`.

The supervisor's 600-second no-image gate, 900-second wall stop and finite 30-second cleanup grace were unchanged. No deadline or resource cancellation occurred. No retry, extension, new signal trace, global settings change, product-material change or disabled assertion followed the native failure.

## Actual result and diagnosis

[Native phase receipt](native-attempt-1/images/comparison-result.json): runner start to Python **266.00 s**, map load **16.55 s**, ordinary lighting **0.40 s** before failure. Native duration **308.12 s**; whole supervised attempt **314.74 s**. These measured boundaries include other startup work and do not establish a Nanite preparation cost.

```text
L_Lunden has unexpected lighting:
directional: 3, sky: 1
owners: Lunden Sky.Sun, Lunden Sky.Moon,
        Lunden Sky.SunAtmosphere, Lunden Sky.SkyLight
extra components: []
```

The current `capture_light.count_lights` maximum of two directional lights dates to `2ec7c8c43`. `d60dc374d` (#2398) added the intentional `SunAtmosphere` component, with positive solar intensity but no surface diffuse/specular/GI/reflection/shadow contribution. The fixture called this existing guard before `rig.use(day)`. The ordinary `check_capture_light.py` calls `use` first, but source `UpdateSky` still assigns both Sun and SunAtmosphere the same solar intensity. That post-use statement is source diagnosis, **not a second native reproduction**. The old #2394 private verifier did not call this count helper. [#2542](https://github.com/solwation/lunden-3d-apartment/issues/2542) requires correct component-role/owner validation and continued rejection of foreign lights; merely increasing a generic maximum is not the proposed acceptance.

| Result | Actual value |
| --- | --- |
| Native process | 255; Python light-count error |
| Runner / wrapper / supervisor | 1 / 1 / 1 |
| Raw wrapper wait | normal exit 1; waitpid status 256; no signal |
| Timeout / deliberate cancellation | false / none |
| Original PNG / SetNaniteSettings calls | 0 / 0 |
| Fallback / geometry / pixel acceptance | not reached / not reached / failed with zero images |

[Runner result](native-attempt-1/runner-result.json), [raw editor log](native-attempt-1/runner-editor.log), [raw console](native-attempt-1/native-console.log) and [outer wait/cleanup receipt](native-attempt-1/supervisor-result.json) remain distinct. `screenshotCheck=no-screenshots` is not approved image evidence. The reviewed [offline analysis](native-attempt-1/image-comparison.json) also returned 1 with `nativeComparisonCompleted=false`, no images and no pairs.

## Cleanup and limits

[Before/after guards](native-attempt-1/native-outer.json) passed: all 185 inputs, all 258 authored bytes/read locks, and all 5,315 cache bytes remained unchanged during the native run. The map was discarded in memory. Private Xvfb/auth were removed, the slot released, and no outstanding unreaped process was reported. [Independent final cleanup](native-final-cleanup.json) verified supervisor, wrapper, editor, Xvfb, TraceServer and owner-managed Zen all absent, with no slots. No shared service was manually signalled.

The [native archive manifest](native-attempt-1/raw-manifest.json) binds 16 raw files, 757,957 bytes, SHA-256 `19a2ea197dfdf973ff7887ca2e236e6f54fec5d57fbf7fea50b96769dfe789fa`. Raw files are copied byte-for-byte; absolute historical paths inside receipts identify the original run. A local `.gitattributes` applies only to these raw logs, preserving their CRLF/trailing spaces instead of normalizing evidence. The [publication artifact manifest](artifact-manifest.json) binds this complete checkpoint except itself.

No Nanite skip/rebuild policy was implemented or verified. No pictures exist to publish or inspect. Resolve #2542 under its own claim, then reassess #2478 with the preserved source/cache and a newly reviewed bounded plan. No extra camera suite, cold restart or speculative optimization is authorized by this checkpoint. This original-only Unreal development-tool diagnosis needs no public-app transfer.
