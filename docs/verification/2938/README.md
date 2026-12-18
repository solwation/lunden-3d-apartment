# #2938: the indoor cat's fish fingers and meowing in Unreal

`tests/test_indoor_cats.py` (PIE with RHI, OLW-B-W11, clone L2675-1209, export of 132c0a36 + this change, the 37 indoor
cat zones re-imported with the Eat clip; automation passed):

- **Meowing:** a huskatt behind the first scene's door, on the floor: it meows within the web's found wait (0.4 – 1.2 s,
  `MeowCount`).
- **Fish finger:** the hob's one fish finger laid on the floor 100 cm from the cat along the freest of 16 directions (a
  Visibility trace), the player beyond it: phases `idle → notice → walk → eat` (0, 1, 2, 3), the cat walked 82 cm to it, played the Eat clip, chewed 4 times (the hob's
  chew at 0.45), meowed while it went for it, and ate it a bite at a time (`BP_LundenOven.EatOven`): the finger is back
  in its pack (`FishOut` false), `FishEaten` 1 (`fish-eat-unreal.jpg`).
- The other indoor cat checks (#2655, #2656, #2937) passed with the new clip order (Walk, Look, Wash, Sleep, Eat; a
  kitten's games 5 – 7).

Two of the runs failed in the #2937 Miele check (a random floor spot not always seen from the doorway; #3190): the test now
puts her on the first scene's spot, which is photographed from the doorway, and passed.
