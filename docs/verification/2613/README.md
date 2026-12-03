# #2613: one thing in the hand in Unreal

Unreal Editor 5.8.4, Windows (OLW-B-W11), Play In Editor on `L_Lunden`, export of this revision (full `sync-import.ps1`).
`test_hand` (`hand-result.json`) presses E: takes the TV remote off the coffee table and the basketball from its holder,
holds each at the web's camera-space pose (offset 36/17/−19 and 50/17/−17 cm, also after turning the view), refuses the ball
while the remote is held, puts each home exactly, puts them on the floor of each level on the 10 cm grid at floor + rest lift,
the remote on the table at 48.5 cm (top 48.4 + 0.1), and takes them again. `test_interaction`, `test_ui`, `test_player` and
`test_gamepad` pass after the import.

`web-vs-unreal.jpg`: left the web (headless Chromium), right Unreal (scene capture, sky at 13:00), same eye and target.
Rows: the remote held, the remote put down at 3.70, 10.60, the basketball held. `remote-on-table-zoom.jpg`: web at 3.70, 10.60
(under the book), web at 4.00, 10.55, Unreal at 3.70, 10.60. Differences filed as issues (see #2613).
