# Source pane composition on a moving patio door

Two poses in the same frozen June daylight, browser Three.js r170 and
offscreen Unreal Editor 5.8.4 D3D12 SM6 on Windows. The closed browser image
is byte-identical to the locked JPEG. The Web control runs the actual
`SwingDoor.toggle()` and `update()`, then temporarily clears the single
glass mesh to measure which pixels it influenced. Native applies its authored
`OpenLocation` and `OpenRotation` to the actual attached door. The ray boxes
follow eight native component transforms. They retain the actual exported
glass bounds and the existing opaque and foreground depth tests.

| Geometry measurement | Closed | Open |
| --- | --- | --- |
| Web source rays at the closed door, 25 rays | 25 | 0 |
| Web changed pixels in the locked door rectangle with pane opacity zero | 3,826 | 0 |
| Native green pane mask in that same rectangle | 3,825 | 0 |
| Native green pane mask inside the open door's Web bounds | 392 | 6,232 |

The Windows mask covers all eight appropriate panes. The 392 closed-pose
pixels at the left are a baseline within the broader open Web bounding box.
The door centre moves from (1.45665, 1.06350, 12.69860) to
(0.95470, 1.06350, 13.20055) metres in source coordinates. Native turns the
actual pane normal by 90°. The non-mask closed capture repeats the locks with
Y/S ratios of 1.04258/0.85164 (door), 0.98566/1.03949 (lower) and
0.94166/1.08953 (upper). All 5,526 guarded files are byte-identical.

The capture uses the same temporary source-order shader and floor/ceiling
textures as [the source composition proof](../surface-composition/README.md).
Its ray volumes are rebuilt from the actual transform for each diagnostic
frame. The captures exercise editor poses with frozen lighting. They provide
coverage and colour evidence for a future live material pass.
