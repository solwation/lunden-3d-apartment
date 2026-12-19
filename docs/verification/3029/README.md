# #3029: sitting on the roof picnic's cushions, eating and drinking in Unreal

`tools/unreal-engine/tests/test_picnic.py` (`-WithRhi`, fixed 20 fps), on L_Lunden with the launcher's rows fed through the
players bridge (`result.json`: every check passed).

- `unreal-picnic-seated.png`: seated on the room's cushion (seat 1; the eye at the contract's seated eye), the line under
  the board says what E does; E there eats and keeps the player seated.
- `unreal-picnic-sip.png`: a sip's answer lifts the held glass to the mouth and tips it (21 cm up, 63° at the top; the
  web's Glass.tick), with the gulp.

Checked as well: the sit request for the cushion nearest the view, the timed bite (0.8 s) and its chew, a take and a put
while seated, E with nothing to use getting up with `stand`, both cushions taken ("Upptaget", nothing asked), and a seat
the room gives back (taken again) and takes away (stands up without a request).
