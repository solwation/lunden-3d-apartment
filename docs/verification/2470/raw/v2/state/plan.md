# #2470 v2: prepared fixed A/B/A plus filter and published-helper controls

No native start yet. Root retains integration/publication and gives separate native go. Candidate SHA-256 **a977dd82187d11b58c7367852bb3cfcbffbaac15b852f7dddc26eacad61beca0**. Wrapper SHA **a7d4e7ff46151e5550921bb638b2ec24dc421f033b7220d7e748a32bb59ba866**; fixture SHA **930b3c1bb316d4375b6fbcb568e499dd82241b026583aa948c8da61d5f5fb219**. All private runner/display/profile/PNG-reader/helper files are separately pinned in native-candidate.json.

Product/world source remains frozen a04d9cdefd9ca370f8314a712ffed885f82189c4 in the same isolated codex-2470-frozen project. No product, shared runner, authored asset, generated material or cache changes. The first run measured 574.03 seconds; it was not a 900-second attempt. Its 22 manifest-listed files, original candidate and images are unchanged and reverified before v2 launch. New fixture/wrapper/candidate/output live only under `2470/followup-v2`; the staged native test has a separate name and is removed only when its hash matches.

Same closed cage and camera as v1: eye[-983,465,-146] cm, aim[-1018,330,-193], FOV86, fixed sky 2026-11-15 14:00. No menu, HUD, material or camera change. Initial actual live viewport is recorded, including whether it matches 842×430. A different initial size is a reported cross-run limitation and does not alone stop the otherwise useful controlled series. All five shots require that same initial live viewport remain constant; embedded PIE is never resized. A clean baseline at a different rect gives no fix acceptance.

Exactly these five original PNGs, with 12 settling frames before each, maximum one editor invocation:

1. Ordinary native `shot`, configured ScreenPercentage 75 and UpscaleQuality 3.
2. Ordinary native `shot`, ScreenPercentage 100 and Quality 3.
3. Ordinary native `shot`, restored 75 and Quality 3.
4. One ordinary native `shot`, 75 and Quality 1, to distinguish configured scale from the upscale filter. No assumption that Q1 fixes the symptom.
5. Restore both original configured values with readbacks, then call the published byte-exact `viewport_capture.request(game,target,pc,size=(640,360))` and `verify` from the same camera. Helper source commit 60e339aec36286ecdcebfcecff74db8eba2419dc; SHA 1588f8782e3e4398ceac083092e51132661c065c70a61a266ebd18aba6c6fc74. The helper imports from this private pinned file, not from a modified frozen product source.

There is no conditional trigger gate. The existing pixel-reader trigger is supplementary metadata explicitly marked not acceptance. Full original images and row/channel metrics determine whether a visible edge persists. A/B/A reversal and Q1 comparison test mechanisms; neither automatically establishes a renderer fix or current-main acceptance. The helper redraw is reported separately from ongoing live frames.

Each control change/restoration logs command, request, actual readback, success and viewport. Both original controls are attempted in finally even when one setter fails, then PIE/save cleanup runs independently. A focused fault-injection preparation check confirmed the second restore setter still executes after a first-setter exception, while preserving failure and per-setter flags. Source headers from exact UE5.8.4 confirm the string CVar getter and actual attach-parent API are exposed. String getter exceptions remain explicit with no invented empty fallback. Extra numeric CVar records say **getter succeeded; existence/support not independently verified; missing CVar may return zero**. Required control readbacks still must match nonzero commanded values.

Additional recorded values: sg.PostProcessQuality, dynamic-resolution operation/test percentage, secondary percentage, min/max rendering resolution, highres delay, scene/post color format and HighRes AdditionalCmds. No internal resolution fraction or texture extent is claimed from these configured values.

Runtime binding now resolves the actual tagged imported cage-part actor, requires its actual attach parent to be the selected interaction hinge, enumerates real StaticMeshComponents and records loaded mesh/material-slot/base-material paths. At least one complete mesh/material binding is mandatory. Generated packages' loaded paths are resolved to on-disk assets and matched to the frozen full inventory SHA values. Static strings are not used as runtime proof.

The wrapper diff against reviewed v1 is `wrapper-v1-to-v2.diff` (83 lines): isolated state/test names, original-evidence checks and 900-second timeout. The private native runner itself remains byte-identical SHA d1e17da39076a105d49a3ece5baacfc50776d050c24bd251d0f3803c67e5ea89. All reviewed guards remain: exact authored set 258; exact Generated+Import set 5315 and every hash; before/after flags/counts; candidate SHA in outer; fresh Windows native PID/name/exe list and memory; fresh WSL native/slot/memory; PC-wide slot through editor-descendant/X11/staged-fixture/afterguard cleanup. Private authenticated Xvfb 1920×1200, TCP disabled and no user's desktop/Wayland/focus/global input.

Expected warm cost **4–7 minutes**, hard native timeout **900 seconds**, latent timeout 780 seconds, maximum 3 shaderworkers. First run compiled 1325 shaders for 360.59 seconds; exact same world/shader inputs now have DDC entries, but cache hits are not guaranteed and Q1 may compile a small different postprocess permutation. No extra startup/cook/import/full suite is proposed. If the deadline is reached, retain raw partial evidence and exit/städning results; do not rerun or extend automatically.

After Root's separate go, outer command:

```
python3 /home/devcontainers/.local/state/lunden-codex-20261130/2470/followup-v2/run-cage-probe-v2.py --execute-after-root-go
```

Working directory `/home/devcontainers/wt/codex-2470-frozen`. Native EXE remains `/mnt/d/UnrealEngine/5.8.4/Engine/Binaries/Linux/UnrealEditor-Cmd`; project and render arguments match v1, with automation filter `Editor.Python.Lunden.test_cage_edge_probe_v2`, output under followup-v2/probe-images and timeout 900. Fresh queues/issue ownership are rechecked before actual start. No native has been started for v2.

The filter control is motivated by the measured Q3 despite the Linux profile selecting sg.PostProcessQuality 0, whose exact UE5.8.4 BaseScalability path selects Q1. Why the group and sub-CVar differ is unproven. No explicit Linux-profile fix is proposed before the controlled image outcome.
