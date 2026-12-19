# #2995: the kiss, our own body in an embrace, letting go early (Unreal)

`tools/unreal-engine/tests/test_player_kiss.py` (PIE with RHI on L_Lunden, OLW-B-W11, UE 5.8.4), last run:

- `unreal-menu-kiss.jpg`: the player "Olof" looks at "Sarah": the menu offers "Pussa Sarah" (Anna's menu has no kiss row).
- Passing in the same run: the kiss packet `shared\tg\tp-sarah\t15`, Sarah's kiss pose at contact (lean 29.7 degrees =
  `KISS.lean` x reach, head 36 cm forward of 10 before, step 9.6 cm, no arms, the kiss cue), our mirror image and
  first-person body kissing, one `love`, no chat line; in the run before: the non-pair receipt ignored, our own hug
  (mirror 38 cm and first-person body 48 cm stepped in, as wanted), a hug ended by walking off and by a drawn blaster,
  the armed menu reasons.
- Failing: the hearts (`BP_LundenKissHearts` is never spawned at contact); the kiss between two other players and its
  picture were not reached in the last run.
