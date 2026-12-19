# #2956: hugging the indoor cat, the petting look, the ring and the words in Unreal

`tests/test_cat_carry.py` (PIE with RHI, OLW-B-W11, clone L2671-1209, export of e9f24dad + this change, the 37 indoor cat
zones re-imported with the four care clips; automation passed; `unreal-cat-care-result.json`), with the ordinary E key and a
real left click:

- **Petted:** the Pet clip (13) plays; the palm strokes it (#2823).
- **In the arms:** the Held clip (14): the front paws over the arm, looking up, eyes open (`held-unreal.jpg`).
- **The hug (a click):** `Hugs` 1, the Hug clip (15) with the eyes shut, a new carried purr, nine of the 14 hearts visible
  0.3 s in, the figure squeezed (relative scale 1.031, 0.897, 0.984 at hug time 0.27) (`hug-unreal.jpg`); after
  `hug.seconds` it is Held again at scale 1.
- **The table:** aimed at a table the ring is hidden (`AimOn` −1) and BPC_LundenTasks said "Katten får inte vara på
  bordet"; E there refuses it and says the words again (the viewport capture does not include the HUD badge).
- **The sofa:** aimed at the sofa the ring lies on its seat (44.5 cm, the seat at 44) inside the sofa's box; in the view
  it is under the carried cat, as on the web (the same `MIELE.held` pose). E puts the cat down there.
- **The floor:** put down on the floor it plays Stand (16), up on its feet (`stand-unreal.jpg`), then walks off.
- **A rare breed:** a white Persian petted has all 28 stars round it (`rare-stars-unreal.jpg`); when the pat ends they go.

`tests/test_cat_carry.py` now pins the kitten draw off for its scene cat (a forced figure still became a kitten at
`KITTEN.chance` since #2937) and checks that the hand's own view reaches the table it picks (an open cupboard's use box
stopped the view ray at the first vantage).

Not pictured: the web side (no new web behaviour). The documented differences are in
[unreal.md](../../development/unreal.md#indoor-cat-2344-2655-2937-2956).
