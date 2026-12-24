# #3210: the BIO reactions on the gamepad

Unreal (PIE with RHI, OLW-B-W11, fixed 20 fps), from `test_player_react.py`:

- `unreal-react-pad-hint.jpg`: coming into the BIO with the pad used last, the HUD line names the buttons.
- `unreal-react-pad-cry.jpg` / `-laugh.jpg` / `-scream.jpg`: our own reaction through the reaction camera after a
  left stick click, Y and a right stick click.

The web has no gamepad; compare the poses with the first slice's `../web-react-camera-cry.jpg`, `-laugh.jpg` and
`-scream.jpg` (the same camera, but a test page without the room).

Passed: the whole of `test_player_react.py`, including the new `pad_reactions` (one `rx` packet per button and the
pose on both our figures) and `pad_hint`. A physical gamepad was not tested (injected pad keys).
