# #3237: the hand round the champagne flute, and the flute seen in the dark

Unreal 5.8.4, OLW-B-W11, `-WithRhi -WithSound`, the living room at 23:59:55 on New Year's Eve (the shared world clock of
`test_new_year_glasses`). `build_hand.py --reuse-art` and `build_new_year.py` rebuilt.

## Pictures (web left, from #3048; Unreal right, the same poses)

| Picture | What it shows |
|---|---|
| `pair-flute-held.jpg` | The flute in the hand: the fingers round the stem, the glass's rim and the golden champagne visible against the dark room. |
| `pair-flute-sip.jpg` | The top of a sip: the glass at the mouth with the hand on it. |
| `pair-flute-toast.jpg` | The top of the toast: the glass out and up, the arm with it. |

## Checks

- `test_new_year_glasses`: [result.json](result.json). `hand_round_flute`: the hand is shown in the carry pose (mode 3)
  and sits at the same place in the flute's frame when held, at the top of the sip and at the top of the toast (0.0 cm
  apart), and is gone once the flute is put down. take, sip, toast, emptied, put_down, the fireworks' sounds and
  after_four passed. `mains_back_tvs_on` and `aim_claims` failed because the power came back too late for the test's ten
  frames (#3376, not this change: the TVs were on and the take worked a moment later).
- `node tools/unreal-engine/newyear-contract.mjs --check`.

## Differences from the web

- The arm goes rigidly with the glass in a sip or a toast, so its shoulder moves; the web re-reaches from a fixed shoulder.
- The glass is lit by the room (#2952): fainter than the web's in the dark, with a brighter rim and golden champagne
  (collector #3096).
- The picnic's glass and bottle are still held without a hand (collector #3097).
