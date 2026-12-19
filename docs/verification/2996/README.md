# #2996: the BIO reactions (Unreal)

`tools/unreal-engine/tests/test_player_react.py` (PIE with RHI on L_Lunden, OLW-B-W11, UE 5.8.4) passed all 10 checks:

- `unreal-react-players.jpg` (and `unreal-react-players-crop.jpg`): in the BIO, Sarah cries (head bowed, hands up at the
  face), Anna laughs (head back, hands at the belly) and "Olof B" screams (hands up beside the head), from the room's
  rows `rx <id> <k>`; their lines are in the chat.
- Checks: in the BIO with the hint "Gråta (Y) · Skratta (U) · Skrika (I)"; U writes `shared\trx\t1`, shows "Olof: Hahaha!"
  and makes our mirror image and first-person body laugh (the cue, lean and head of `src/reactpose.js`, both hands, the
  open mouth); I within `REACT.every` s sends nothing; the three players' poses and hand heights; everything back after
  `REACT.duration`; outside the BIO Y sends nothing.
- `dotnet test unreal/Launcher.Tests --filter "Reaction|Kiss|Greeting"` passed 5/5, among them a reaction both ways
  between the launcher and a web player through a local Worker room (`cloudflare/dev.mjs` on loopback).
- Not ported, in #3210: the third-person reaction camera, the hips' shake, the touch and gamepad buttons, the voice.
