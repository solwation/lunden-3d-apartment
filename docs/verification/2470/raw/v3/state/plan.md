# #2470 v3: private AA0 startup candidate and one warm reversal proof

Prepared, **no native go or launch yet**. Root owns go, integration and publication. Candidate SHA **ecb0183c86f98e8ea3024a6d7aa1e2ccfa13c124a3e0d7b2505585b9a1c3951f**. Wrapper SHA **24d007c7d0c5bf983dc6e718e3002743d3280387f795c69066da7c3ea5de2875**; fixture SHA **982f1bd2cef028adb54c58a2b01829a73d31c300b640ad00c37a1f5e6cb084ad**; private profile SHA **916d0f4ad7f099233dad8ef054dfa647bdac097df663e464ad7b024a5cde0536**.

No product/shared runner/material/asset changes. Frozen a04 world/cache and original camera remain. The private profile differs from v2 by **one line only**, recorded in profile-only.diff:

```diff
-r.AntiAliasingMethod=1
+r.AntiAliasingMethod=0
```

ScreenPercentage remains 75 and UpscaleQuality remains the observed 3; v3 never sets those via console. It requires their actual values at startup and before every image. A profile candidate without AA may produce more ordinary geometry aliasing; this is an opt-in Linux development profile experiment, not a Windows fidelity change.

## Exact-source findings, still no FXAA-cause claim

All cited files come from the same UE5.8.4 CL58902052 installer; engine-source/source-manifest.json pins members/CRC/SHA.

- `PostProcessing.cpp:818,1641–1648` enables the FXAA pass when the selected AA method is AAM_FXAA. `SceneView.cpp:1159–1205` selects the method and can disable it via actual show flags; no r.PostProcessAAQuality gate appears in this checked active path.
- `PostProcessAA.cpp:10–20,55–58` uses r.FXAA.Quality clamped 0–5. Quality 0 is **Console**, not disabled. Exact BaseScalability.ini:52–55 maps AntiAliasingQuality 0 to r.FXAA.Quality 0. Therefore sg.AntiAliasingQuality 0 is not proof that the FXAA pass is absent. The requested legacy r.PostProcessAAQuality value is added as getter metadata, alongside r.FXAA.Quality, with explicit missing-CVar/zero ambiguity.
- `FXAAShader.usf:13–35` maps presets to console/PC implementations. It does not itself define FXAA_GREEN_AS_LUMA. `Fxaa3_11.ush:236–255` defaults that macro to0; Epic's active zero branch at710–716 computes RGB dot-product luma. The alternate green-only branch exists at722 but the source default is not green-as-luma. No preprocessed runtime shader was dumped, so this is exact source/default evidence, not a claim to have observed every compiled define.
- `PostProcessAA.cpp:81–95` creates a bilinear clamp sampler and screen-pass transforms. `FXAAShader.usf:80–85` passes Input_UVViewportBilinearMin/Max into the FXAA texture wrapper. SM5 sample/gather macros at Fxaa3_11.ush:687–700 clamp the base UV. For offset operations, integer offset is applied by SampleLevel/Gather **after** the base UV clamp. That is a concrete edge-sampling distinction worth testing, not proof of an out-of-bounds fetch or missing clamp.
- `UnrealClient.cpp:2642–2652` creates a non-HDR dummy viewport with PF_A2B10G10R10, HDR otherwise GRHIHDRDisplayOutputFormat. `SceneViewport.cpp:2391–2397` selects the live target format from r.DefaultBackBufferPixelFormat unless HDR overrides it. These paths can differ; their actual RHI formats have not been measured. Add the configured backbuffer-format getter rather than assert equality. `SceneTexturesConfig.cpp:100–129` maps scene-color-format 4 to PF_FloatRGBA; scene color is not the same object as the final viewport target. HighRes optionally changes formats only when explicitly force128-bit, which defaults false.

The green-channel zeros motivate checking whether enabling the AA pass is necessary for the defect. Clean AA0, defective forcedAA1, and clean restoredAA0 would establish a method-dependent behavioral result for this profile/camera/device. They would not by themselves prove a specific shader clamp, luma macro or Vulkan driver defect.

## Four original images in one startup

Same fixed closed cage, camera eye[-983,465,-146], aim[-1018,330,-193], FOV86, constrained aspect, fixed sky 2026-11-15 14:00, same authored/game mode/materials. The actual initial continuous viewport is recorded and remains fixed;842×430 is expected from v2 but a different initial size is reported as a cross-run limit, never resized. No startup menu/HUD or material changes.

1. **AA0 from candidate startup configuration**, ordinary native shot before any AA console setter. The fixture reads its own native `/proc/self/cmdline` to identify the actual -DefEngineIni file, requires the pinned private profile is included, requires exactly one r.AntiAliasingMethod line set to 0, hashes the real INI and reads actual AA0. Startup ScreenPercentage 75/Q3 must also hold. The first shot rechecks all three configured values.
2. Force only AA1, read back, settle 12 frames and ordinary shot. ScreenPercentage 75/Q3 must remain unchanged.
3. Restore only original AA0, read back, settle 12 frames and ordinary shot.
4. Same original candidate values, published byte-exact viewport_capture helper at 640×360, with its verify call. Same live camera, no SceneCapture/resampling. Restore AA0 again in finally even on failure; normal PIE/save cleanup runs independently. All changes/restores and configured metadata are logged.

Maximum **four PNG originals**, no binary trigger gate. The private PNG reader now records **all four inferred scene boundaries**, six rows/columns each, including magenta/green deviations, individual zero-channel counts and exact example coordinates. This implementation was compared against the independently computed Pillow four-edge reports for all five v2 originals with exact count agreement. Metrics remain diagnostic, not a universal artifact classifier; all four originals receive full-frame visual review. The first startup image and restoredAA0/helper images must be truly free of the known boundary channel defect before calling this a solution candidate.

Actual tagged cage-part actor, true attach parent, mesh, every material slot and loaded base-material path are required and SHA-bound to the frozen Generated inventory, as in successful v2. Relevant numeric/string getter metadata retains explicit existence/support ambiguity. No internal resolution fraction, render texture extent or actual GPU format is invented.

## Preservation, wrapper and bounded cost

The 22 v1 evidence files and 34 v2 result-manifest files are reverified byte-exact before start; the v2 result manifest itself is pinned in the new candidate. Neither attempt is overwritten. New files/results are only in followup-v3. `wrapper-v2-to-v3.diff` contains 64 lines: distinct state/test names, an additional v2-evidence guard and hard timeout 600. The private native runner remains byte-identical to the reviewed/tested runner, as do display/helper files. Existing authored 258/exact cache 5315 SHA/set guards, before/after flags/counts, Windows/Linux native PID/name/exe and memory/slot checks, signal handling and outermost slot-through-cleanup remain.

One private authenticated Xvfb 1920×1200 + RenderOffscreen editor. No other native job or user desktop/global input. Expected **3–5 minutes**, hard native **600 seconds**, latent **480 seconds**, at most 3 shaderworkers. V2 took 272.2 seconds including startup and five shots; this four-image same-world run reuses that warmed shader data. AA0 may select different postprocess permutations, so warm hits are not guaranteed, but 600 seconds leaves over five additional minutes beyond v2's measured duration. No extension or automatic rerun if insufficient; retain the bounded negative result. No further hydration/cook/import is needed.

After Root's separate native go:

```
python3 /home/devcontainers/.local/state/lunden-codex-20261130/2470/followup-v3/run-cage-probe-v3.py --execute-after-root-go
```

Native working directory remains codex-2470-frozen; same engine/project/data-directory arguments and private render configuration, automation filter Editor.Python.Lunden.test_cage_edge_probe_v3. Fresh issue/queue ownership and built-in PC gates run immediately before launch. No native start has occurred for v3.
