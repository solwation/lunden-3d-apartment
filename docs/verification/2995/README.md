# #2995: the kiss, our own body in an embrace, letting go early (Unreal)

`tools/unreal-engine/tests/test_player_kiss.py` (PIE with RHI on L_Lunden, OLW-B-W11, UE 5.8.4), last run passed all 15 checks:

- `unreal-menu-kiss.jpg`: the player "Olof" looks at "Sarah": the menu offers "Pussa Sarah" (Anna's menu has no kiss row).
- `unreal-kiss-players.jpg` and `unreal-kiss-hearts.jpg` (a 2x crop): Sarah and "Olof B" kiss, seen from the side; the
  pink hearts rise above them.
- `unreal-kiss-first-person.jpg`: our own kiss with Sarah, seen from our eye (the hearts have risen out of the view).
- Checks: the kiss packet `shared\tg\tp-sarah\t15`; Sarah's pose at contact (lean 29.7 degrees = `KISS.lean` x reach,
  head forward, step 9.6 cm, no arms, the kiss cue); `BP_LundenKissHearts` spawned and live at z 153.3 cm = the feet's
  midpoint + the shorter figure's height scale (1.0 against Sarah's 1.011) x `mouthHeight`; one `love`, no chat line; our
  mirror image and first-person body kissing; the kiss lets go after `KISS.duration`; a non-pair receipt ignored; our own
  hug (mirror 38 cm, body 48 cm stepped in); a hug ended by walking off and by a drawn blaster; the armed menu reasons;
  the kiss between two other players (both facing, both at the kiss cue, no `love` for us).
- Not ported, in #3207: the pouting mouth, the taller partner's hips sinking, and the bowed look of the pose.
