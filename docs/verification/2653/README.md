# #2653: hand washing and drying in the Windows game

Part of #2653 (post, avfall, hygien). This slice ports `src/handwash.js` (#437) as `BPC_LundenHandWash`
(`tools/unreal-engine/python/build_handwash.py`, the hand hook `handwash_hand.py`). The mailbox flap and binoculars are
#2897 and the rubbish bags #2898. Emptying the vacuum cleaner belongs with vacuuming (#2652).

## Checks

- `tests/test_handwash.py` (PIE on `L_Lunden`, normal E presses through the production hand and controller, RHI):
  13/13, `result.json`. These are its checks:
  - at a shut basin tap E turns it on and washes nothing
  - at the running tap E with a free hand washes and the tap keeps running
  - both hands rub in the view
  - the wash takes `HANDWASH.wash`
  - after it the hands are wet for `wetFor` and the statistics count `handwash`
  - the rubbing hands are hidden again
  - the wet look is on
  - just washed, E turns the tap off and starts no new wash
  - wet hands dry by themselves
  - E on a towel with wet hands dries them
  - dried: dry, the wet look is off and `handdry` is counted
  - dry hands at a towel do nothing
  - the showers are not wash taps
- `build_handwash.py` refuses to build when `HANDWASH`, `src/hand.js` SKIN or the just-washed rule changes.
- The export sources (`tools/unreal-engine/sources.mjs`) are untouched: no new export, so `check-export.mjs` is not needed.

## Pictures

The same eye in both versions: `web-shots.cjs` reads the Unreal camera from `result.json`. The web pictures were taken
with the web's own `handWash.wash` / `handWash.dry`.

| | Web | Unreal |
|---|---|---|
| Washing at the laundry room's basin tap, 0.9 s in | `web-wash.png` | `unreal-wash.png` |
| Drying on the bathroom towel, 0.6 s in | `web-dry.png` | `unreal-dry.png` |

## Not ported (visible differences)

- The kitchen towel on the oven handle (it is not exported).
- The towel's swing while drying.
- The water drops on wet hands.
- The wash and towel-rub sounds.
- The tap's choice menu (E runs its marked row).
- The Statistik row "Tvättat händerna".
- The rubbing hands. On the web, two arms come up from below with sleeves, and the hands clasp each other. Unreal shows
  two copies of the hand mesh with curl 0.14, the right one and a mirrored left one, palms up and circling. There are
  no arms, sleeves or cuffs, and their offset from the contact point is a guess.

Other differences in the pairs, outside this issue, are filed:
- The basin taps are chrome/steel on the web and black in Unreal (#2902).
- The laundry room's worktop is speckled grey on the web and flat white in Unreal (#2903).
- The bathroom mirror reflects the room on the web and is blank in Unreal (#2904, related to #2770).

The QR panel ("Skanna för mobil") is part of the web UI only.
