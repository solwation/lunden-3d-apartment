# Greeting another player and the greeter's wave in Unreal (#2672)

Windows Unreal Engine 5.8.4-58902052, D3D12 (`run-tests.ps1 -WithRhi`), Play in Editor on `L_Lunden`, built from
branch `issue-2672` (web source revision `d9728cd9` plus this change). The web reference is the same branch's
`tools/unreal-engine/avatar-gaze-weather.html?mode=wave` (Chrome on Windows), captured with
`capture-avatar-gaze-weather.cjs … wave`; the Unreal picture is `capture_avatar_gaze_weather.py`'s `wave` shot. Both show
the look code `012340100177` 1.0 s into `GHOSTS.wave`.

`test_social_greet.py` passed ([result](unreal-test-result.json)):

- Three players arrive through the production receiver (`BPC_LundenNetworkPeers.ApplyPeers`) with the player's own
  look code: standing, seated (pose 1) and lying (pose 2); each plays its wire pose with that look code.
- An incoming greeting (the launcher's shared row `g`, sender, to, phrase 0) makes only the greeter wave: its right
  hand reaches the web's `armTarget.up` target (0.4 cm off) above its head, it smiles and talks, the chat shows
  "Avatarprov: Hej Anonym!", and the wave ends after 2.5 s.
- E aimed at the standing figure (the keyboard press through `BPC_LundenHand.TryUse`) writes
  `shared\tg\tp-stand\t<phrase>` for the launcher and our own line ("Anonym: Tjena Avatarprov!") in the chat.

`dotnet test unreal/Launcher.Tests --filter Greeting` passed: the launcher sends only plain phrases (`HUG.phrase` 14
and `KISS.phrase` 15 are refused) and forwards another player's plain greeting. Over a local Worker room
(`cloudflare/dev.mjs`) the launcher's game greets a web client and a web client greets the game.

| Web | Unreal |
|---|---|
| ![](web-wave.png) | ![](unreal-wave.png) |

Known differences: the Unreal hand stays bent in its rest angle towards the head, where the web's hand is turned with
the palm forward; the arm, elbow and hand height match. The framing, sky and ground differ as in
[#2671](../2671/README.md), and the skin is paler there too.
