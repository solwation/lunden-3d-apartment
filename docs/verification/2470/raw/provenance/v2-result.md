# #2470 v2: scale dependence established, all tested alternatives remain defective

One fixed candidate a977dd82187d11b58c7367852bb3cfcbffbaac15b852f7dddc26eacad61beca0; frozen a04 world. Native start 17:18:18 UTC, outer completion 17:22:52, runner duration 272.2 seconds. Native/runner/outer 0, five original PNG size/trace checks pass, all twelve CVar control/restore records pass. These are execution checks, **not visual acceptance**.

All ordinary frames use the same actual 842×430 viewport/camera, inferred scene rect [39,803)×[0,430). The helper renders the same camera at native 640×360 without resizing the continuous viewport. Exact raw files, metadata, all-row/four-edge analysis, candidate and logs are preserved under followup-v2 and its result-manifest.json.

| Control | Magenta count in final six scene rows | Final six right columns | Visible conclusion |
| --- | ---: | ---: | --- |
| A75/Q3 |86|0|bottom defect, byte-identical to v1 baseline|
| B100/Q3 |0|4|bottom clean, right edge defective|
| restored A75/Q3 |76|0|bottom defect returns|
| A75/Q1 |18|0|bottom defect reduced, persists|
| published helper640 at original75/Q3 |74|35|bottom/right defects, also cyan channel anomalies|

Counts use min(R,B)−G>40 on unmodified pixels. They describe these boundaries, not an automatic artifact classifier. At B100 x802,y95–98 RGB=(219,0,227); adjacent x801=(219,223,227). Thus 100% does not fully eliminate the channel-edge defect. The complete A/B/A shows a configured-scale dependence of the bottom symptom, without identifying the faulty shader/readback stage. Neither Q1 nor current helper640 is a fix.

Loaded runtime binding now resolves the actual tagged part actor and its real interaction-hinge parent, mesh, slot material and base material, all Generated package SHA values matching the frozen inventory. No visible HUD/menu obscures the camera. Reported values include configured75/Q3/AA1, sg.PostProcessQuality0, min/max0, secondary0, dynamic operation/test0, HighRes delay4, scene-color format4, post color format0 and empty AdditionalCmds. Getter success does not independently prove CVar existence, and no internal resolution fraction is claimed.

All 258 authored packages and exact 5,315 cache files pass before/after guards. All 22 v1 evidence files remain byte-identical. Own wrapper/editor/Xvfb PIDs are absent, no Linux native/editor/shader process remains, PC slots are empty, private Xauthority/file directory and staged test are removed, tracked/index state clean.

Separately authorized #2473 observation briefly traced only the outer wrapper during 17:19:26.86–17:20:32.17 UTC; it was stopped for an observer-method issue. No editor/shaders were traced, no target/group signals or candidate edits were made. Ptrace pauses can affect wrapper timing and are a separate limitation. The v2 native execution itself ended 0/0/0.
