# #3116: taken rest spots are skipped and the HUD says "Upptaget" (Unreal)

UE 5.8, checkout at f3db126192/e5d651afe8 plus the change, synced from the CI export `unreal-export-96cc4d9d446322b4`.

- `test_rest_pieces` (`-WithRhi`, LUNDEN_REST_PIECES_OK): the armchair's only spot taken with `BPC_LundenRest.SetTaken`:
  `PickSpot` -1, `PickBlocked` 4 (the armchair), `RestPrompt` ("Upptaget", Resting false, Blocked true), the HUD's use
  prompt "Upptaget" for the keyboard and the pad, E does not sit down; freed again, the ordinary words come back
  (hidden as a simple action, #3154). The seat, bed and resting cases of #2363/#2829 pass unchanged.
- `test_santa_life` (`-WithRhi`, private bridge with `santa-2710-fixture`, LUNDEN_SANTA_LIFE_OK): while Santa sits only his
  seat is in `TakenSpots` (`[1]`) and the sofa is not blocked (`PickBlocked` -1, no prompt); asleep all four sofa spots
  are taken, `PickSpot` -1, `PickBlocked` 3 and `RestPrompt` ("Upptaget", false, true), E does not sit; after a restart
  still all four, and free again when he leaves.
- `test_santa` (LUNDEN_SANTA_TEST_OK): E on him greets and does not sit down on the sofa behind him.

![Looking at the armchair with its spot taken (the HUD text is not part of viewport captures)](armchair-taken.png)
