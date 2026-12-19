# #2998: two real game clients greet, talk and hug (Unreal)

`PlayerBridgeTests.TwoGameClientsGreetTalkAndHugThroughTheLocalWorker` (OLW-B-W11, UE 5.8.4, Windows `dotnet`, revision
`0fcb1240` plus this change) passed in 9 min 28 s:

```text
set LUNDEN_TEST_UE_EDITOR=C:\Users\olw\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe
set LUNDEN_TEST_SOCIAL_LIVE=1
set LUNDEN_TEST_SOCIAL_LIVE_OUT=<empty folder>
dotnet test unreal\Launcher.Tests --filter FullyQualifiedName~TwoGameClients
```

One loopback `cloudflare/dev.mjs`, two launcher `PlayerBridge`s and two editors running `tests/test_social_live.py` in PIE
on `L_Lunden` (with RHI, off screen): Anna (role `a`) at the start spot and Bertil (role `b`) 1.1 m ahead of her. Each
game's figures, chat lines and receipts came only through its own bridge and the room. The two sides' checks are in
`a-result.json` and `b-result.json`:

- both saw the other's figure 110 cm away, with its look code and name;
- Anna: E on Bertil opened "hälsa på / konversera / tillbaka", the greeting ("Anna: Tjenare!") stood in her chat; Bertil:
  Anna's figure waved and talked (mouth 0.61), her greeting stood once in his chat, and the wave ended after 2.3 s;
- Anna's "skämta" came back as the room's receipt in both chats and moved her mouth for Bertil; Bertil's menu offered
  "svara", and his reply reached both chats and moved his mouth for Anna;
- Anna's "krama": on both sides the other's figure embraced (HugAmount 1.0, 72 cm from us, the web's
  (1.1 − `HUG.gap`) / 2 step in), "Anna: Kram på dig, Bertil!" stood once in both chats, and both figures were back in
  place (0.0 cm) after `HUG.duration`.

Pictures (the editor viewport, cropped):

- `unreal-b-greeted.jpg`: Bertil's game, Anna's figure waves, her greeting in the chat;
- `unreal-b-joke.jpg`: Bertil's game, Anna's joke in the chat;
- `unreal-a-reply.jpg`: Anna's game, Bertil's reply in the chat, the conversation page;
- `unreal-a-hug.jpg` and `unreal-b-hug.jpg`: the hug, seen from each side.

The red and yellow lines are the editor's on-screen messages: the video memory of three editors sharing one GPU, and the
competing directional lights (#2754, collected in #3095). The "0 p" above each head is the bottom of the other player's
name tag with the web's public score (#2720), seen from 1.1 m. The first run failed on a wall-clock wait for the wave's end
at about 10 fps (now measured in game time); a second run ran out of commit memory while both editors loaded `L_Lunden`
at once, so the second editor now starts once the first plays.
