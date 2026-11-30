# #2476 · Separate translucency in the verification camera

The production camera enables the SeparateTranslucency show flag in
`tools/unreal-engine/python/screenshot_level.py` since
`f752db71bf5f43beae9b5f51b188d83577bcad28`. The paired capture ran at
`d9c2f67b2f6ba30c9de4f3cd9b23db8d8d14aa0d`, with the same render
function on both images and only that flag set to false for the control.

- Windows Unreal 5.8.4, RTX 3080, D3D12, offscreen commandlet, native exit 0.
- Composed L_Lunden with 16 loaded levels; #2394 basketball camera,
  640 × 360, June 21 at 14:00. Both captures used the same conventional
  shadow settings, FXAA, and Lumen disabled. `r.SeparateTranslucency` was 1.
- The six curtain instances inherit their effective Translucent blend mode
  from `MI_Default_Blend_DS` and the After DOF pass from `M_Default`.
  `capture.json` records the chain read from the loaded scene.
- With the flag off, the curtain at left has a brown wash. With the flag
  on, the curtain has its dark purple appearance. In the fixed crop
  x=62–89, y=70–149 (zero-based), mean decoded RGB changed from
  (96.13, 70.13, 21.13) to (9.13, 1.89, 16.29).
  Whole-frame mean absolute channel difference was 11.917/255.
- Variation around the translucency and window-light edges is part of
  the same compositing comparison. This test covers the verification
  camera. Gameplay and full Windows-versus-web lighting parity are
  outside the capture; see #2459 and #2394.

The control image is retained in the pinned issue comment when it is
pruned from the current branch.
