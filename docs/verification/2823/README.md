# #2823: the hand's motions and the avatar's look on it in Unreal

Unreal Editor 5.8.4, Windows (solwation-w11), Play In Editor on `L_Lunden`, real `Input.+key E` presses. Design:
[Unreal docs](../../development/unreal.md) (`hand-contract.mjs`, `hand_motion.py`, `hand_look.py`, `hand_arm.py`).

## Checks

| Check | Result |
|---|---|
| `node --test tools/unreal-engine/tests/hand-contract.test.mjs` | 8 of 8 |
| `test_hand_motions` (`-WithRhi`) | 17 of 17 steps, [result](result.json) |
| `test_hand`, `test_handwash` (`-WithRhi`) | both pass |

## Pictures

Web left, Unreal right, the same eye, direction and 72° vertical field of view, 13:00 in June. The web half is
`web-shots.cjs`; its measured hand poses are in [web-shots.json](web-shots.json).

- [`look-dark-red-ring.jpg`](look-dark-red-ring.jpg), [`look-bare-watch-bracelet.jpg`](look-bare-watch-bracelet.jpg): two look codes on the
  hand that holds the remote (dark skin; light skin, short sleeves, silver bracelet and sport watch).
- [`reach.jpg`](reach.jpg): E on the laundry tap, the hand on its way out, the ring on its finger.
- [`wash.jpg`](wash.jpg): both hands under the tap, sleeves, cuffs and the left watch.
- [`pet.jpg`](pet.jpg), [`hug.jpg`](hug.jpg): the palm on the cat and both arms round it.
- [`bike.jpg`](bike.jpg): both hands on the grips. The grips are 25.19 cm to each side in both clients. The ride camera is
  not the same: Unreal keeps the standing eye (164 cm), the web sits at 125 cm (#3097). The drops are left from the wash.

## Found on the way

The hand, cuff and sleeve had been drawn inside out since #2619 (two triangle corners swapped): flat, too dark and with a
hole at the cuff. They now use three's corner order.

The remaining differences are rows in the collectors: the laundry room's darker light (#3095), the washing machine's
display, the paving's slab size and the paler curtains (#3096), the ride camera (#3097).
