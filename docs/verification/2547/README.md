# #2547 verification: Nanite triangles in the hidden Windows capture

UE 5.8.4, D3D12/SM6, Windows clone at `0c28eb19` with the saved map of the `33883427` export (copied from a finished
clone of the same `main`). Every picture: 640 × 360, horizontal FOV 104.5048675537°, clear weather, 14:00, the game's
locked exposure, `r.Nanite=1`, `r.Nanite.ProjectEnabled=1`, `r.Shadow.Virtual.Enable=1` (read back in each run,
[before](before-capture.json), [after](after-capture.json)). Cameras: [scene.json](scene.json).

## Cause

A commandlet (`UnrealEditor-Cmd -run=pythonscript`) never ticks the engine, so Nanite streams no page beyond each
mesh's coarse root pages. The patio's door and window reveals then become large bright triangles, and small Nanite
meshes lose their shape or vanish (Hus A's benches and bollard, Hus C's portik).

| Probe (patio, Nanite kept, VSM) | Result |
|---|---|
| commandlet, `render_view` as the capture does it | triangles, both seasons |
| commandlet, 120 further captures, each followed by a GPU readback and 20 ms (5.4 s) | the same triangles in every snapshot (frames 1, 5, 15, 40, 120) |
| commandlet, Nanite off in memory (the old way) | straight openings |
| ticking hidden editor (`UnrealEditor.exe -RenderOffScreen`), Nanite kept | triangles during the first frames, straight openings once the pages have streamed |
| the same editor, `render_view` after the streaming | straight openings, Nanite kept |

The saved meshes, their Nanite build and fallback settings, normals and winding are therefore not the cause. The same
assets render correctly as soon as the engine ticks. A packaged game ticks every frame, so it is not affected beyond
the ordinary first frames of streaming. A new packaged build was not run.

## Fix

`tools/unreal-engine/capture-streamed.ps1` runs `tests/capture_streamed.py` in a hidden, ticking editor. Each camera,
with its shot's seasonal actors and sun, renders once per engine frame until three successive 30-frame samples change
less than 0.3 RGB8 (at least 240 frames). Then `capture_lighting.py --nanite=keep --shadows=virtual` captures in the
same editor. `capture_lighting.py` itself keeps switching Nanite off by default. [streaming.json](streaming.json): the
winter patio settled after 270 frames (19.2 s, one jump of 18.6 RGB8 at frame 150), the others after 240.

## Pictures

Top left the broken mode, top right the fix. Bottom left the ordinary per-frame rendering (the parasol is not snapped
there), bottom right the old Nanite-off capture.

![Patio 24 December](patio-winter.png)

![Patio 21 June](patio-summer.png)

Hus A's walk (#2457 camera) and Hus C's entrance (#2455 camera), 16 November 2026 at 14:00:

![Hus A and Hus C](houses-a-c.png)

## Houses

Checked: Hus L (patio, both seasons), Hus A (walk, benches, bollard and windows), Hus C (entrance portik). Hus B was
not captured separately; it uses the same saved Nanite meshes and the same capture path, so the cause is shared.
Collision and the #2298 railings are unchanged: no asset, import or fallback setting changed.
