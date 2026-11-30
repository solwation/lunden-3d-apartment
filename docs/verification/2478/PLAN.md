# #2478: one matched, bounded native comparison (prepared, not started)

Implementation owner: linux_release. Integration/publication owner: Root.
Claim: https://github.com/solwation/lunden-3d-apartment/issues/2478#issuecomment-7286784288
No native execution before Root's explicit go and release of #2491's editor.

## Diagnosis and scope

The public capture_lighting, capture_exterior, capture_vegetation and capture_entrances entrypoints disable every enabled Generated StaticMesh's Nanite settings in memory and apply the changes, irrespective of the Linux SM5 profile. This is separate from their map load, ordinary lighting and render calls. The historical #2394 run reports 3,508 such changes, 197 static-mesh wait records spanning 100.713 seconds, and native duration 450.07 seconds. Its directory timestamp to Python start is 229.765 seconds, not a direct kernel startup measurement. Exact historical map/preparation boundaries are absent. Outer 143 is a separate unexplained observation, not a native failure attribution.

Installed 5.8.4 archive source, RenderUtils.cpp DoesPlatformSupportNanite lines 1274–1295 and UseNanite lines 1478–1482, rejects Nanite when the project switch and r.Nanite are zero. That alone proves neither the fallback's geometry nor the picture. EngineTypes.h lines 3222–3230 and 3347–3359 distinguish AUTO, PercentTriangles and RelativeError, and expose the actual fallback target, percent, error and generation mode. Full Epic source stays private; only source path/function/line/SHA provenance may be published.

The hypothesis is that this exact disabled-Nanite Linux profile can render the saved full fallback without rebuilding all meshes. There is no product/helper patch yet. The first comparison keeps the original preparation as its B control. #2470's successful cage views without the loop are supporting context only: not #2394's four-camera acceptance, fallback inventory or a benchmark.

## Source and camera contract

Helper/runner source is clean main 4a5d05b6c5c2b748a683483812b063397b29c300. The current committed Linux AA0 low profile is byte-pinned; no product, Windows, global settings or engine change. The protected world is /home/devcontainers/wt/codex-2470-frozen, source a04d9cdefd9ca370f8314a712ffed885f82189c4. Its 258 authored files and 5,315 Generated/Import files have existing complete manifests. This historical cache is not asserted fresh for current main. Use it only for this matched mechanism comparison, not new current-world/release acceptance.

Both phases call the same current public screenshot_level.render_view used by the historical private #2394 verifier: native SceneCapture2D, SCS_FINAL_COLOR_LDR, RGBA8 gamma 2.2, SeparateTranslucency enabled, lumen=False and its ordinary four capture_scene settle calls. This is not PIE or a viewport screenshot. The runner's ResX/ResY window hints and possible screenshotCheck=no-screenshots are not image acceptance.

Two actual historical cameras are fixed in capture-contract.json: fruit-bowl at (332,935,162) cm, yaw 90/pitch -38, and start at (287.5,-1200,162) cm, yaw 90/pitch 8; horizontal FOV 104.50486755371094, native 640×360. Date 2026-06-21, hour 14, UseClock=false, TimeScale=0, Rain/Snow/Wet and both cloud offsets zero. Existing MapLight/game_bias and seasonal visibility rules supply lighting/exposure, settle furnishing lights and recapture the sky. The actual camera, weather, date/hour and exposure are read back for each shot. No newly invented lighting rig or post-resize.

## One process, measured phases

1. Runner startup to Python (monotonic measurement), then explicit map-load and ordinary-scene-lighting phases. Require full loaded-level composition, actual map light ownership, r.Nanite=0, r.Nanite.ProjectEnabled=0 and AA=0.
2. A: ordinary map/load/render path, two original PNGs, zero SetNaniteSettings calls. No list_assets/load_asset loop or broad mesh preload before these pictures.
3. Only after A: broad saved mesh inventory. Read every Generated StaticMesh's enabled flag, fallback_target, fallback_percent_triangles, fallback_relative_error, generate_fallback, positive LOD0 counts, bounds and material slots. Every enabled Nanite mesh must have target PERCENT_TRIANGLES and percent exactly 1.0. Missing fields, AUTO/reduced fallback, or empty LOD0 are a contract failure, retaining partial records and pictures. No silent skip or repair.
4. Record loaded scene StaticMeshComponent paths, meshes, transforms and material assignments. B: apply the existing legacy Nanite-off rebuild to all inventory meshes that were enabled, assert disabled readback/count, then the identical two original camera renders. Geometry phase compares all LOD0 vertex/triangle counts, bounds and material slots plus scene assignments exactly.
5. Discard the in-memory map, never save it. Rehash complete source/helper/manifest inputs and authored/cache packages, including authored read-only mode. Keep original PNGs and every partial/error receipt.
6. Offline analyze-images.py validates all PNG chunk CRCs and IEND, exact dimensions and hashes, then requires exact decoded RGBA equality per camera. Any pixel or geometry mismatch remains failed; there is no post-hoc tolerance. Root also inspects all four originals. Native 0 alone is insufficient.

Geometry scope is LOD0 counts/bounds/material slots, scene mesh/transform/material assignments and exact package bytes. It is not a vertex-position or invisible global GPU geometry readback. A/B phase timings are matched warm single-process observations. Inventory intentionally warms B preparation, so no cold-start speedup or comparison to the historical full duration will be claimed. Historical shadow/material/profile inputs also differ; only this same-run A/B is controlled.

## Command, resources and stop rules

Start only with serial editor availability; no other Linux/Windows native process or PC slot. Fresh WSL available ≥18 GiB, swap used 0, Windows ≥10 GiB; verify this 16-CPU host. Acquire one PC slot across private display, editor, final guards and display cleanup. Current runner gets shader reservation 13 (maximum three shader workers), warm /mnt/d/LundenLinux/release-2527-20261130 cache. No cold import/cook.

Exactly one launch from the private directory:

```text
/usr/bin/python3 /home/devcontainers/.local/state/lunden-codex-20261130/2478/supervise.py --execute-after-root-go
```

It starts exactly the owned run-comparison.py. That calls the current runner with:

```text
--engine-root /mnt/d/UnrealEngine/5.8.4
--data-dir /mnt/d/LundenLinux/release-2527-20261130
--owner "olw-win10-codex-20261130 #2478 matched Nanite comparison"
--render --allow-cpu-device --shader-reserved-threads 13 --timeout 900
python /home/devcontainers/.local/state/lunden-codex-20261130/2478/compare_nanite.py
/home/devcontainers/.local/state/lunden-codex-20261130/2478/capture-contract.json
/home/devcontainers/.local/state/lunden-codex-20261130/2478/images
```

Private authenticated Xvfb plus RenderOffscreen. No user WSLg/Wayland display; -nolisten tcp. The existing proven helper stops its own Xvfb and removes only its auth directory. Cancellation handlers span the entire wrapper lifetime, including setup/guards/cleanup; the current runner owns editor shutdown. No staged source or fixture copies in the protected project.

At 600 seconds the supervisor records progress/resources. If no original PNG is complete, it sends SIGTERM only to its own unreaped Python wrapper, whose runner cleans its own editor; no blind cold restart. At 900 seconds wall time from wrapper launch, stop the same way even if progressing. There is at most 30 seconds cleanup grace (930 total), including a final two-second WNOHANG poll after KILL. No blocking waitid or waitpid is used. If the own child remains unreaped, preserve outstandingUnreaped=true, exact wrapper identity and owned run/editor/slot recovery metadata; do not claim cleanup. The runner's 900-second native timeout is additionally bounded by this outer wall budget. A 10-second WSL health sample cancels for actual memory pressure (available below 6 GiB or swap use). Native phase progression and actual shader worker count will also be inspected during the run. Own deliberate cancellation is reported separately from spontaneous 143. No new process tracing/attach.

Raw waitid/waitpid distinguish a normal wrapper exit code from signal termination. Runner/native result and command are retained separately; no inference that tracer/outer 0 proves native/image success. The wrapper publishes its exact run/result/command and owned slot as soon as the runner writes its pre-launch receipt. The supervisor records only direct children of its own unreaped wrapper, preserving their PID/startTicks/exe/argv, and marks an exact native-command match. This allows Root recovery even if the wrapper is killed. Shared services are never supervisor signal targets. Any wrapper KILL forces cleanupConfirmed=false, even if process exit follows. Hard cleanup failure preserves exact outstanding owned identities for Root; no unrelated process/group signals.

Offline image verification after native exit, without editor:

```text
/usr/bin/python3 /home/devcontainers/.local/state/lunden-codex-20261130/2478/analyze-images.py
```

## Predeclared sufficient checks

- Cheap API/source/AST and immutable-input review (prepared-files.json). No synthetic engine test or full regression suite before the mechanism is known.
- One native matched A/B, four originals plus actual fallback/geometry/phase measurements, byte/read-lock/postflight guards and all exit codes.
- Offline original-integrity/exact-pixel comparison and Root image review. Only after results choose whether a narrowly scoped Linux capture preparation policy is justified; no Windows/general skip change on hypothesis.

No Fixes/closure or performance claim before these results. Relevant original-only Unreal tool work has no public app/gameplay/material port.
