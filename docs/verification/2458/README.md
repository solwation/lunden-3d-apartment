# #2458 — current Hus C plinth colour

The current source after the shared diffuse-lighting change in #2424 shows the west plinth in the web's reddish-brown/red colour family. The earlier muted-brown difference is absent in the whole originals below. Its hue and saturation differences are smaller than the adjacent brick control's; the remaining general brightness/contrast difference also affects that brick. The independent conductor reviewed both originals and found no material fit justified. **This delivery changes no product material, colour, exposure or lighting.** It does not claim complete pixel-colour identity.

The issue's exact acceptance is the same view with the web's colour within the brick's margin, supported by a test or measurement, plus checking the equivalent A/B producers. The original colour complaint is satisfied by the current pair, measurements and independent whole-frame review. Publishing the pinned images before issue closure remains the integrator's step.

## Source and material

Source `738d0520`, official export from `e3570246`, SourceHash `15691d36341068ffae43b4bda0c8b6fb4523fc5968a9f8a5f12e6bf1c737cee0`. [Provenance](provenance.json), [actual material parameters](material.json), [source/equivalent audit](source.json).

[The source producer](../../../src/surroundings.js) builds the terrain-driven skirts with `#6e3326`, roughness 0.95 and metalness 0, without a colour map or vertex colours. The GLB key is `std_6e3326_r95_m0`. Its actual imported Interchange instance has linear BaseColorFactor `[0.15592646599, 0.03310476616, 0.01938236132, 1]`, roughness 0.949999988 and metalness 0: the source values to float precision. Its parent chain remains `MI_Default_Opaque` → `M_Default`.

`shadeMoss` modifies fragments on north faces. The target's west normal makes its north mask zero (`smoothstep(0.25,0.75,0)`), so that detail does not change this target. Actual source terrain inspection gives A/B base/lowest ground −3 and no skirt; C base 0/lowest ground −2.7388034188034194 has the skirt. Hus L uses a separate exterior producer outside `SITE.blocks`. There is no matching A/B skirt to invent a screenshot for.

The relevant intervening production change is `82c9fa35` (#2424): the shared diffuse GBuffer pass replaced ambient-cube/SkyLight environment reflection. The material itself still matches its source. This current result supports the existing shared correction; no historical A/B isolation was performed to prove an exclusive cause for the old image.

## Same-view measurement

Both whole originals are actual 640×360 PNGs, not resampled 1440px frames. The conductor approved this lower software-rendering cost while keeping the same FOV, quality profiles, date 2026-06-21,14:00, clear and lamps off. Web: Ultra/quality 4, SwiftShader, vertical FOV 72. Native: UE5.8.4 Linux Vulkan SM5/llvmpipe/linux-low, horizontal FOV 104.50486755371094. The issue's native eye is `[-8000,3000,-66]`cm; the web's exact eye converts to z−66.2cm. This 0.2 cm original pose rounding is retained and documented.

The three [ROI bounds](rois.json) were frozen from the 1440px web reference, normalized, rounded to the nearest 640px pixel and confirmed on the whole 640px web before any native image existed or was viewed. No ROI, colour, exposure or acceptance tolerance was fitted. [All raw statistics and methods](measurements.json).

| Frozen ROI | Native − web Lab hue | HSV saturation change¹ | Native − web L* | ΔE76 of mean Lab | Native/web linear luminance |
| --- | ---: | ---: | ---: | ---: | ---: |
| Plinth centre | +0.762° | −2.42% | +2.966 |4.535|1.278|
| Plinth left | +0.867° | −2.44% | +3.361 |5.327|1.310|
| Brick control | +2.054° | −6.78% | +3.338 |3.470|1.254|

¹HSV saturation of each ROI's mean sRGB. These numbers describe the differences; no new numerical interval is introduced. Hue/saturation residuals are smaller on the plinth than on the brick. The plinth remains lighter and has higher Lab chroma than the web, and its total ΔE76 is greater than the brick's. That limitation is retained rather than claiming complete colour parity. [Independent whole-frame review](proof/whole-review.json).

## Actual native checks and limits

The complete canonical sync ran with **NullRHI**, the supported existing-facade rebuild path documented for [#2504](../../development/unreal.md). All builders and final lighting/compose/import/sync-stamp/release checks passed: 15 export files,9446 nodes,328 sources and14 current zones. Actual native 0, runner 0, no timeout/signal/error, cleanup confirmed; 223.72 s including supervision. [Canonical result](proof/canonical-sync.json), [official runner](proof/nullrhi-runner.json), [independent supervisor](proof/nullrhi-supervisor.json).

A separate render process invoked the production `capture_vegetation.py` → `screenshot_level.render_view` → `png_export` path synchronously. Its Linux override selected the existing `lumen=False` argument;3578 Nanite settings changed only in memory. All 5560 saved Content packages were read-only during capture and retained their exact bytes and original modes afterward; all 259 authored packages stayed exact/read-only. Source/import gates passed before and after. Actual native 0, runner 0 and complete cleanup in 363.51 s. [Capture manifest](capture.json), [read-only result](proof/readonly-capture.json), [official runner](proof/render-runner.json), [supervisor](proof/render-supervisor.json), [independent final guards](proof/final-guards.json).

The official runner records `screenshots:[]` / `no-screenshots`: its inventory recognizes the viewport helper's `Tracing Screenshot` messages, while this SceneCapture path emits `LUNDEN_SCREENSHOT`. That inventory is not used as image-presence proof. The actual original exists: 640×360 RGBA, 294782 bytes, SHA-256 `3ca3cb6ebd07f9ed189c18765a8f6775867e42293c0d6ce5ea34d5efcbfbb7d3`, all PNG chunk CRCs valid. The timestamped production log and one-camera capture manifest agree. [Actual PNG proof](proof/actual-png.json).

This is Linux CPU SM5 evidence, with no Lumen/Nanite/VSM runtime or Windows SM6/Shipping parity claim. The browser wrapper reported no systemd user scope, so its requested 6 GiB memory ceiling was not enforced. The private virtual display never used the user's desktop. No owned native/runner/Xvfb/HTTP process, PC slot or Zen guard remains. This Unreal-only verification has no public-web transfer or new player changelog entry.

## Earlier negative attempts

The first combined import/render lost its outer supervisor near 600 s: only outer 143 is known; runner/native exits remain unknown. The actual native-start observation and owned-process recovery are retained, including the invocation's stale `nativeStarted:false` field, which does not mean no editor ran. [Invocation](proof/negative-outer-invocation.json), [actual start](proof/negative-outer-native-start.json), [incomplete official result](proof/negative-outer-runner.json), [recovery](proof/negative-outer-recovery.json), [final state](proof/negative-outer-status.json).

The improved detached combined RHI attempt survived 600 s, then hit the already documented #2504 existing-glow-mesh rebuild assertion on `SM_doorLampPools`. That unsupported combined plan was a verification mistake. Cancellation 143 is not the crash's native wait code, which was not retained. The raw receipt's field named `officialNativeReturnCode` is corrected by the explicit interpretation note. [Incomplete canonical result](proof/negative-rhi-canonical.json), [official result](proof/negative-rhi-runner.json), [supervisor](proof/negative-rhi-supervisor.json), [cancellation](proof/negative-rhi-cancel.json), [interpretation](proof/negative-rhi-interpretation.json).

One NullRHI CLI setup was rejected before native launch because `--shader-reserved-threads` is render-only: runner 2/native None. Removing only that argument produced the successful supported run above. [Rejected setup](proof/negative-null-cli-supervisor.json), [its input hashes](proof/negative-null-cli-inputs.json), [successful NullRHI inputs](proof/nullrhi-inputs.json), [read-only render inputs](proof/render-inputs.json), [pinned source inputs](proof/source-inputs.json). The original negative logs remain in the session state; no success or signal sender is inferred for the original outer 143.

## Whole originals

| Current web original | Current Unreal original |
| --- | --- |
| ![Web Hus C west plinth, 640×360](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2458/web-box-wall-west.png) | ![Unreal Hus C west plinth, 640×360](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2458/unreal-box-wall-west.png) |
