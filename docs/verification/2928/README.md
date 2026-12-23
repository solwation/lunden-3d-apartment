# #2928: the outdoor cats' visitor layer, varied days and snow days in Unreal

`tests/test_outdoor_cats.py` (PIE with RHI, OLW-B-W11, clone L2671-1209, export from 9b785a84 + this change):

- **Baked scenes** (#2654/#2926): all five scenes on variant 0, 0.0 cm from the baked pose, butterfly as before.
- **Varied days:** Greta at 46886 s on variants 0, 1 and 2 of the summer day: 8040 / 8343 / 8420 keys, at
  (-2500, 6100), (-2100, 4800), (-2000, 3400) cm with Wash / Sleep / Look.
- **Snow day:** with snow lying Greta is in except in her 22 snow windows of variant 0; in the window 180–660 s she is out
  on the spring day's pose (0.0 cm off), at an hour between windows she is in again.
- **Seek:** Sotis (social 0.95) at rest at 21658 s, the visitor standing 5.2 m away on a clear way: `route → seek → notice`,
  stopped 130 cm from the visitor, facing them (`visitor-seek-unreal.jpg`). The visitor walks 9 m off:
  `notice → home → route`, back on the baked pose (0.0 cm).
- **Flee:** Snöboll (shy 0.95) at rest at 21848 s, the visitor arriving 3 m away: `route → flee → notice`, 225 cm further
  away before the visitor had stood still for 4 s (`visitor-flee-unreal.jpg`, the cat running off).

The run's automation result was *failed* only because of `BP_LundenMicrowave`'s runtime errors in the composed world
(#3184), not one of this test's checks (`LUNDEN_OUTDOOR_CATS_PIE_OK`).

## Becoming the ordinary cat and following (second slice)

`tests/test_outdoor_cats.py` (PIE with RHI, OLW-B-W11, clone L2675-1209, export of d3537d00 + this change; automation
passed):

- **Take:** Sotis walks up (`route → seek`) and, noticing the visitor 134 cm away (within `take`, 3.2 m), becomes the
  ordinary cat in the same frame (`bound`): `BP_LundenIndoorCat` shows figure 3 (huskatt, svart, grown) where Sotis stood,
  named Sotis, outdoors; the outdoor cat is hidden (`visitor-take-unreal.jpg`).
- **Carry:** `Pet` then `PickUp`: Sotis in the arms in the courtyard, still bound (`visitor-carry-unreal.jpg`); put down
  outdoors where it was taken, it stays bound while the visitor is near.
- **Follow:** the visitor stands 9 m off (past `release`): the outdoor cat takes over there (`bound → follow`), is 238 cm
  closer to the visitor 3 s later, then goes home. With the visitor moved off its way it walked home; this run's way home
  ended `away` (lost, as the web's `lost`) and it was back on its baked pose 0.0 cm off after 30 s.
- **Flee:** Snöboll as before (`route → flee → notice`, 252 cm further away).

## Fish, the found badge and the hunt (third slice)

`tests/test_outdoor_cats.py` (PIE with RHI, OLW-B-W11, clone L2675-1209, export of 2509cf9b + this change; automation
passed, all earlier checks as before):

- **Found and the hunt:** Sotis seen up close on its way to the visitor counts in "Hitta alla utekatter" (`HuntMask` 1:
  bit 0 of the round, `Sightings` ≥ 1); taken, it shows the found badge once ("Katt hittad", `FoundBadges` 1). The badges
  are HUD text: no picture.
- **Fish:** a catch kept by `BP_LundenRiverFishing` (as one landed, `Keep`) is put down with the hand 2.5 m from Findus
  resting at 22990 s; the visitor stands 8 m off. Findus meows, hesitates 1.62 s (its foodWait), walks there
  (`route → food → eat`), stops 26 cm from the fish and eats it with the Eat clip: the fish at 0.76 of its size 0.6 s
  in, 4 chews, then the catch is gone (unused, hidden), `Fed` 1, and Findus goes home (`visitor-fish-unreal.jpg`, a 2x
  crop of the test picture).

## Nuzzling and chattering at birds (fifth slice)

`tests/test_outdoor_cats.py` (PIE with RHI, UE 5.8, OLW-B-W11, clone L2675-1209 at f5fca86a4 + this change, the local
export already imported; automation passed, all earlier steps as before):

- **Nuzzle:** Findus rests at 22990.5 s; Smulan (the only other cat of its area) is held resting 2.6 m from it, and the
  visitor stands still 6.3 m off, looking at both (both seen, beyond take). Within one scan both go `route → social`, walk
  99 and 104 cm to meet and stand nose to nose with the Sniff clip: the nose bones 5.65 cm apart (5.88 cm at the burst;
  the test allows 8 cm), the kiss's hearts live at heart scale 2.5. Then both go `home → route`, back on their days 0.0 cm
  off, with 148 s of the 150 s cooldown left (`nuzzle-unreal.jpg`, a 4x crop of the test picture).
- **Chatter:** Tiger rests at 22225 s; one of the site's sparrows (its loop paused) is set 2.5 m up, 3 m from it, and the
  visitor stands 7 m off. Tiger goes `route → chatter`, sits turned to the bird (0.0° off) with the Look clip and chatters
  3 bursts in 3 s; the bird moved 5 m away ends it (`home → route`, chatterCool set). The bird is not in the test's
  picture: no image.

## Hunting squirrels and birds (last slice)

`tests/test_outdoor_cats.py` (PIE with RHI, UE 5.8, OLW-B-W11, clone L2675-1209 at fbc909dd7 + this change, the local
export already imported; automation passed, all earlier steps as before; `LUNDEN_OUTDOOR_CATS_ONLY=prey` runs only these):

- **Squirrel:** Tiger sits in the look after a baked stalk (its Creep and Pounce keys, 28288 s; `Stalking` set from them).
  A squirrel of the site (Den smala, its day paused) is set on the ground 3.8 m off on a clear way; the visitor stands 8 m
  away. Tiger goes `route → prey`, creeps up with the Creep clip (9.58 s at the web's 0.22 m/s) and crouches (the Creep clip
  held still) 182.1 cm from it (the web's 1.8 m; the test allows ±15 cm), watches it for 25.2 s (the web's 25 s), then goes
  `home → route`, back on its day 0.0 cm off (`prey-squirrel-unreal.jpg`, a 2x crop of the test picture).
- **Bird:** one of the site's small birds (a crow of the courtyard flock, its flock's loop set to sit at the same spot) on
  the ground: Tiger creeps to 233.7 cm (the web's `stop` 2.3 m), crouches 0.74 s (the web's `wait` 1.1 s, here 1.24 s on the
  frame steps, counts from `stop` + 0.12 m, while it still creeps the last centimetres), leaps 180 cm (`leapLen`, the Pounce clip from its hop), the
  flock flies off (one flush; the bird 176 cm up 1.6 s later), Tiger looks after it and goes `home → route` with 36 s of
  `huntCool` left, 0.0 cm off its day. The nuzzle picture now shows only the pair.
- **The grey sitting cat by the nuzzle (earlier slice):** it was the ordinary cat (`BP_LundenIndoorCat`'s norsk skogkatt
  grå figure) Findus became within `take` of the visitor while walking home after the fish; the test then turned the
  visitor layer off with Findus bound, so nothing gave the ordinary cat back. A test cleanup fault, not a game fault: every
  step now ends through `leave()`, which releases a bound cat first, and the nuzzle step fails if an ordinary cat figure is
  left within 6 m. The nuzzle step also set `NzChance` 1.0 as "certain", but the chance is
  `chance` × (0.6 + 0.4 × social), 0.68 for Findus and Smulan: one full run missed it; the test now sets 2.0.
