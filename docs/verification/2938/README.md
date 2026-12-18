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

## Purring, small motions and the hurt cat

`tests/test_indoor_cats.py` (PIE with RHI, OLW-B-W11, clone L2675-1209, export of 32859c46 + this change, the 37 indoor
cat zones re-imported with the five new clips; automation passed), `life_checks` on the fish test's floor spot:

- **Purring:** a pat purrs once (a second pat while it purrs does not start another, `PurrCount`), taken up it purrs (kind
  2, a 2D sound) and is renewed after `MIELE.carryPurr`, put down the purr stops; after the fish finger it purrs (kind 1).
- **Tail up:** after a sit longer than `CAT_LIFE.stretch.after` the raised tail starts with the Stretch clip, then StandTail
  with a 116° turn on the spot; lowered, it sits again.
- **Sitting:** a washing cycle after the first is the flank (WashFlank, `FlankShare` 1 in the test); a 'wrap' block plays
  Wrap. Waking plays Stretch (the scene checks).
- **Walking off tail up:** WalkTail (`TailLeave` 1 in the test).
- **Hurt:** one of build_nerf.py's darts moved through the cat's middle in one frame: `Hurts` 1, running at 132 cm/s
  (`CAT_LEAVE.speed` × `CAT_HURT.speed`), no pat meanwhile, gone, no cat behind the door while `AwayFor` > 0, one again
  after it.

`small-motions-unreal.jpg` (crops round the cat): the stretch, the tail up, the flank wash; the tail round the paws, walking
off tail up, the hurt cat running.

The test also stopped pinning a grown cat only by its figure: `reset()` sets `KittenChance` 0 (#3191: about one run in
four got a kitten in a pinned scene), reads the meow count before the door opens, and waits on conditions after the
teleports instead of fixed short waits.
