# Unreal parity checks for #3097

[Vinkning, axlar i vila och kram](gestures/README.md) jämför Windows med webbens figur vid samma tidpunkt.

## Windows appearance in web clients

On 28 December 2026, the production launcher and a local instance of the room server relayed synthetic Windows game frames for Klara to two Chromium clients. Both pages drew their ordinary `Ghosts` avatars after movement, an away event and reconnection. The fixture supplied profile `120310101175u1`. The avatar on both pages had the decoded skin, top, trousers, shoes, hair and height. In the views below Klara wears a red top. Removing just her body changed 11,843 pixels inside her projected torso on desktop and 11,624 in the touch viewport.

| Desktop viewport | Touch viewport |
| --- | --- |
| ![Klara in a red top on the right](peer-desktop.png) | ![Klara in a red top on the left](peer-touch.png) |

`LauncherAndWebPeerExchangeMovementAndResumeOneIdentityOnLocalWorker` passed both the socket-only check and the desktop plus touch capture (`LUNDEN_TEST_BROWSER_PEERS=1`, `LUNDEN_TEST_UE_CAPTURE`). This verifies that a chosen Windows appearance reaches the web and that the browser draws it. The original #2773 picture used a different session and did not record its selected appearance. The Windows input for these two captures came from the stock launcher's game-frame fixture.

## Outdoor gym

On 28 December 2026, `Editor.Python.Lunden.test_gym_pose` passed in normal Windows Unreal 5.8.4 PIE on the composed map with the RHI and a fixed 20 fps. A player with a saved height of 200 cm raised the log 38.04 cm at effort 0.979, matching the web formula (34 cm × effort × 200/175). The solo player and a network observer each used the lifter's profile height. A second player taking precedence and a player leaving the gym were also exercised. The rest component recorded one rustle on entry and one on exit, each at the expected eye position to within 0.01 cm.

The earlier observation of a seated remote player came from a test sending the standing pose for the bench. The web and Windows room send lying pose 2 for bench presses. With this packet, Unreal drew the remote avatar with the head 67.4 cm behind the hips and the foot 95.0 cm ahead of the hips and 3.1 cm lower. This check also ran the room's `GymUsesTheWebPoseAndClearsWhenMissing` test.

| A remote player pressing the log | The player's own raised log |
| --- | --- |
| ![A purple-shirted player lies along the exercise bench](gym-remote-press.png) | ![The raised log viewed from the bench](gym-own-press.png) |

[PIE measurements](gym-result.json) · [Earlier fixture picture](../3011/press-log-remote-unreal.jpg).

## Watering-can prompt

An additional check focused the kitchen rack while holding the existing empty watering can in a fresh Chromium session. The desktop game with pointer lock offered the rack action and kept the simple action banner hidden. On the touch interface, the visible action button read “Lägga den tomma vattenkannan i kannans plats”. In the earlier Windows PIE test, pressing E at the rack returned the can to its home with its remaining water. The web desktop reference therefore requires no visible “kannans plats” prompt. This check covers the watering-can part of the combined #3348, #3239 and #2894 report. [Desktop and touch observations](watering-web.json) · [Windows return-to-rack check](../2894/README.md).

## Clubhouse billiards

In the same Windows PIE session, `Editor.Python.Lunden.test_billiards` passed. The test entered the clubhouse through its normal E interaction, took a cue, played free play and a complete scripted 8-ball round, checked the five web physics fixtures and started a new round. Free play showed its single total. In 8-ball the two equally wide columns showed each player's name, group and score. Every row fit within its available width. The score text is still dim under the clubhouse lights in this first picture.

![Two player columns on the wall board after the eighth ball was sunk](billiards-eight.png)

The refusal badge in the same game now has the dark rounded background and white text from #3055. The current native vertical position differs from the web's 16 px top inset. The earlier badge report for #2350 therefore still applies to position. [Actual HUD](billiards-hud.png) · [PIE results](billiards-result.json) · [Web scoreboard](../2350/acceptance/web-billiards-end.png).
