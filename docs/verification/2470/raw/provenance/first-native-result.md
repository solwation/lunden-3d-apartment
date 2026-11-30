# #2470 first native diagnostic: artifact reproduced, cause still open

One authorized invocation, fixed candidate bd43554f05079d00d281d8e5d6f256d1fc1380122cdf3e4641eecf5528b62d92. Frozen product/world source a04d9cde, exact preserved Generated/Import and authored inputs. Native start 16:54:15 UTC, completion 17:03:57, runner duration 574.03 seconds. Native/runner/outer exit 0; screenshot trace/PNG-size check passed; no Python/material compilation errors. **These are execution checks, not visual acceptance.**

Original files are intact and listed with SHA/size in `first-attempt-manifest.json`. Detailed raw result is `probe-images/probe-result.json`; complete rows/columns and anomalous pixel values are in `native-pixel-report.json`.

| Unmodified original | Size | SHA-256 | Measured view behavior |
| --- | --- | --- | --- |
| cage-baseline.png |842×430|dc8eccd94208a34dfd3c74038b3f3f77e4d824bde6eff95e524767105c325fd9|ordinary live viewport, visibly magenta bottom edge|
| cage-highres-1526x910.png |1526×910|35cf4d7c182847cddc132724446f5c2f6571643795c8e47762defd14e6ed5b95|native dummy-viewport redraw, clean measured bottom edge|

Both retain the same camera eye[-983,465,-146], aim[-1018,330,-193], FOV86 and constrained aspect1.777778, closed cage, fixed 2026-11-15 14:00 sky. Actual continuous viewport remained842×430 before/after both. Configured ScreenPercentage75, UpscaleQuality3, AA1. No visible startup menu or HUD obscures the cage or edge in either image. The a04 garage materials are different from the original 19f source; no original-material identity or current-main freshness is asserted.

The baseline's inferred nonblack bounds are [39,803)×[0,430), with39 wholly black columns on each side and no wholly black horizontal row. Thus the new artifact is at the bottom of the scene/render target, not at the old image's internal horizontal letterbox. At x97: y426 RGB(122,123,120), y427(121,0,120); x129: y426(126,126,123), y427(126,0,124). These are abrupt green-channel drops while red/blue continue their surrounding floor values. Rows427/428 each contain21 pixels with |G−(R+B)/2|>40; row429 contains44. Row429 channel-jump counts>40 are R9/G42/B21. This is positive channel-edge artifact evidence in the same authored camera view, not a full non-reproduction.

The predeclared trigger required both at least32 green-deviation pixels and at least32 excess green row-jumps relative to either red or blue on one of the last six scene rows. The last row meets the first condition(44) but not the second(42−max(9,21)=21). Consequently trigger=false and the conditional100%-control was correctly skipped according to the locked candidate. **The trigger was too narrow and missed a visibly defective baseline.** It must not be reinterpreted as clean-image acceptance or silently changed in the preserved first attempt.

HighRes has inferred bounds [0,1526)×[26,884), matching26 black rows at top/bottom. Rows878–883 have zero G0, zero G255, and zero green deviation>40; the last scene row's R/G/B jump counts are13/12/16. This is a clean new native render at that output size, not proof that ongoing live PIE rendering or the original1526×910 ordinary capture is fixed. No crop, scale, retouch or material mask was applied.

All 258 authored packages and the exact 5,315-file Generated+Import set passed before/after byte checks. Authored tracked git/index remains clean. `native-cleanup-verification.json` confirms wrapper/editor/three shaderworkers/private Xvfb PIDs absent, PC slots empty, private auth file/directory absent and staged fixture removed. Existing shared DDC/Zen lifetime is separate.

The supposedly warm render still compiled 1,325 shaders, with 1,325/1,325 jobs completed, 226 DDC hits of 2,173 queries, 6 material-cache hits, and 360.59 seconds with shader work in flight. This explains most of the574.03-second cost; world cache reuse did not imply fully warm render shaders. No cook/import/rebuild was performed.

Separately authorized #2473 instrumentation attached only to wrapper PID 3957620, without `-f`, editor tracing, target signals or candidate changes. Ptrace can briefly pause the wrapper at syscalls, so the wall time is an instrumented observation. The worker's raw trace identified the wrapper's planned SIGTERM to its own Xvfb PID 3958747 during cleanup and wrapper exit 0; that instrumentation's separate supervisor result belongs to #2473 and is not a #2470 product failure or reproduction of a143 outer exit here.
