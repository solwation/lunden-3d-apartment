# #2341: pieces off the cooked chicken

Windows UE 5.8 PIE, viewport crops: `cooked-whole.png`, `leg-in-hand.png` (the bird is without that leg),
`limbs-gone.png` and `body-bit-in-hand.png`.

`test_chicken_pieces` (`-WithRhi`) passed: a raw bird is taken whole; E on a leg of the cooked bird breaks it off and two
bites eat it; a piece sent home whole goes back; the body gives bits only once both legs and wings are off; the eaten
pieces are kept over a PIE restart; the last bit brings a new raw bird. `test_inventory` passed with the rebuilt hand.
Not tested: an installed build, the pieces in a pocket or put down and kept over a restart, the chicken task's renewal,
the gamepad, the shared room.
