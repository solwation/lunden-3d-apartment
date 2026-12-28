# Unreal parity checks for #3097

## Windows appearance in web clients

On 28 December 2026, the production launcher and a local instance of the room server relayed synthetic Windows game frames for Klara to two Chromium clients. Both pages drew their ordinary `Ghosts` avatars after movement, an away event and reconnection. The fixture supplied profile `120310101175u1`. The avatar on both pages had the decoded skin, top, trousers, shoes, hair and height. In the views below Klara wears a red top. Removing just her body changed 11,843 pixels inside her projected torso on desktop and 11,624 in the touch viewport.

| Desktop viewport | Touch viewport |
| --- | --- |
| ![Klara in a red top on the right](peer-desktop.png) | ![Klara in a red top on the left](peer-touch.png) |

`LauncherAndWebPeerExchangeMovementAndResumeOneIdentityOnLocalWorker` passed both the socket-only check and the desktop plus touch capture (`LUNDEN_TEST_BROWSER_PEERS=1`, `LUNDEN_TEST_UE_CAPTURE`). This verifies that a chosen Windows appearance reaches the web and that the browser draws it. The original #2773 picture used a different session and did not record its selected appearance. The Windows input for these two captures came from the stock launcher's game-frame fixture.
