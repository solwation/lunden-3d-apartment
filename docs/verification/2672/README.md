# Greeting, talking to and hugging another player in Unreal (#2672)

## Greeting and the wave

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

The Unreal wave picture is retaken with the second slice: the web rig's component space faces +Y (the first slice put
the wave's 12 cm forward offset and elbow pole behind the shoulder), so the hand is now in front of the head as on the web.

Known differences: the Unreal hand stays bent in its rest angle towards the head, where the web's hand is turned with
the palm forward; the arm, elbow and hand height match. The framing, sky and ground differ as in
[#2671](../2671/README.md), and the skin is paler there too.

## The player menu, conversations and the hug

Same engine and checkout, branch `issue-2672b` (web source revision `70534429` plus this change).

`test_player_menu.py` passed ([result](unreal-menu-test-result.json)), at the web's start spot outdoors, with the
keyboard's own presses (Input.+key):

- four players through `ApplyPeers` with the player's look code: two standing, seated (pose 1), lying (pose 2);
- the view on a player within reach shows "1  Prata med Avatarprov  ◀ E / 2  Krama Avatarprov" and the hint; E opens
  the talk page (hälsa på, konversera, tillbaka), 2 the conversation page (flörta, kallprata, skämta, säg hejdå,
  tillbaka), 3 writes `shared\tcv\tp-near\tjoke` and the rows wait ("vänta på bekräftelse");
- the room's receipt puts our line in the chat; their line to us goes to the chat and their mouth (0.94) and adds
  "svara", which after `CONVERSATION.everyMs` writes `shared\tcv\tp-near\treply\tp-near:1`;
- Backspace back to the main page, 2 (krama) writes `shared\tg\tp-near\t14`; the room's receipt (twice: shown once)
  says "Anonym: Kram på dig, Avatarprov!"; the hugged figure's hands reach `HUG.hands` in its own frame (L 36.4 / 13.1 /
  137.6 cm forward / left / up against the web's 36 / 13 / 136, R 33.4 / −13.1 / 113.3 against 33 / −13 / 112), it steps
  38.0 cm in (wanted 38.0), bows 14.3°, and stands where it stood after `HUG.duration`;
- two other players hug: face to face, `HUG.gap` (34 cm) apart.

`test_social_greet.py` passed again with the menu (E opens "prata med", E again greets). `dotnet test
unreal/Launcher.Tests` passed (114, 7 skipped), including the hug and conversation rows and a hug, a conversation line
and its reply both ways through a local Worker room (`cloudflare/dev.mjs`).

| | |
|---|---|
| The menu under the crosshair | ![](unreal-menu-main.png) |
| The conversation page | ![](unreal-menu-conversation.png) |
| Two players hugging in the courtyard | ![](unreal-hug-players.png) |

| Web | Unreal |
|---|---|
| ![](web-hug.png) | ![](unreal-hug.png) |

The hug pair is `avatar-gaze-weather.html?mode=hug` and `capture_avatar_gaze_weather.py`'s `hug` shot: two figures
whose feet were 1.2 m apart, 1.0 s into the hug. The menu has no web picture: the web's list needs a second connected
player; its words come from the same source (`avatar-social.json`).

Known differences: the Unreal figures' heads touch where the web's heads stay a little apart (the web rig's head bows
less with the same `HUG.head`); the menu pictures show the editor's own light warning (this checkout has no imported
lighting level); "Samtalet kunde inte bekräftas" in the hug picture is the test's reply that never got a receipt.
