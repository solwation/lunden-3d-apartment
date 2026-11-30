# World lighting controls on the composed map

Stock Unreal Editor 5.8 on Windows D3D12/SM6 captured ten fixed camera and time combinations with six variants each. The same persistent SceneCapture recorded frame 24 and frame 192 of each shot, for 120 images at 640 × 360. The native process and the runner returned 0. The isolated production map was from `ea071ffcc6458f2d77b6500f7547918eb6075144`, with all 14 import zones verified at `3ad6a9999c2cb59b653d6b54fdc367fea07f1cb1`. All 5,559 expected files and the 259 authored read-only packages were byte-identical after the run. There were no material overrides, neutral railing replacements, or new authored settings.

We varied one input at a time against the ordinary composed map. We set SkyLight intensity to zero, set the independent Ambient cubemap blend to zero, removed the window daylight blendable, or selected None as the SceneCapture reflection or diffuse GI method. All remaining lens, solar, lamp, weather, and render settings held across matched views. Both post-process method overrides were verified with blend weight 1. Captures used the offscreen harness's standard in-memory Nanite fallback and CSM, with ray tracing off. The window daylight pass stays active in the cubemap-off control and normally subtracts a diffuse estimate of that cube before applying its own window term. This makes the control a combined consequence of removing that input while the dependent window pass still runs.

| Linear luminance relative to the web | Ordinary | SkyLight off | Cubemap off | Window pass off | Reflection method None | GI method None |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Living room, day | .982 | .982 | .186 | .965 | .982 | .955 |
| Living room, rug | .846 | .849 | .032 | .836 | .848 | .839 |
| Living room, evening | 1.283 | 1.284 | .872 | 1.138 | 1.283 | .956 |
| START, clear sky | .987 | .987 | .955 | .987 | .987 | .981 |
| START, rain sky | .989 | .989 | .965 | .989 | .989 | .989 |
| START, clear night sky | .988 | .988 | .981 | .988 | .988 | .987 |
| Patio, summer | 1.128 | 1.127 | .400 | 1.113 | 1.128 | 1.011 |
| Patio, Christmas | 1.054 | 1.054 | .365 | 1.027 | 1.054 | .993 |

The earlier .8–1.25 luminance interval applies to the locked room and sky measurements. The stock evening frame already sits above it at this revision and resolution. The unchanged mask and reference allow a direct paired comparison between the trials. The patio entries are whole-frame readings, with the original #2386 references. They do not measure #2386's local sun/shade contrast.

Turning the cubemap off produced much larger whole-frame changes than changing SkyLight or the Lumen reflection method separately. SkyLight zero and reflection method None each changed the 192-frame palm and bridge images by less than .2 RGB8 units per channel on average. Setting GI to None gave a much bigger change, though on the ordinary materials the palm still exceeds the RGB gate (1.153/1.077/1.232) and the hedge falls outside the colour gate (R/B .548, saturation .709). Cubemap zero changes the hedge to 1.189/.988 and heavily darkens the palm and surrounding scene. Raw bridge values are descriptive without a neutral railing pair. The separate [neutral-pair bridge exam](../lumen-bridge/README.md) still gives the normalized result.

The environmental acceptance criteria need a way to keep the diffuse light while addressing its view-dependent contribution. This is diagnostic only and #2424 stays open. Actual production does not change.

The score uses the established #2366 masks and saved references for the rooms and START, #2386 saved patio references, and the locked current 640 × 360 references used in the [window/rug](../windows-source-draw/README.md), [exterior](../windows-exterior-draw/README.md), and [bridge](../direct-sun-parity/README.md) trials for the exterior objects. Reference hashes and per-crop channel values are in [score.json](score.json). [Camera and render values](capture.json), [light settings before and after each change](readbacks.json), and [PNG stream receipts](image-streams.json) accompany the selected whole images.
