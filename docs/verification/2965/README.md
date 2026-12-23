# #2965 — the weekly shark in Höje å (Unreal)

`tests/test_river_shark.py` (PIE, `-WithRhi`, L_Lunden), pictures 640 × 400:

- `unreal-shark-fin-winter.jpg` — 2026-11-13 10:26 (window 1, 700 s in), from the water ahead of the shark: the fin with its
  base under the surface, the body under the water (the fish's under-water material), the wake's V and two rings.
- `unreal-shark-fin-summer.jpg` — 2027-05-31 12:37 (window 30, 150 s in, summer time), the same view.
- `unreal-shark-skeleton.jpg` — the launcher's `rf-landed … bones` row: the skeleton (shark.glb `Shark_skeleton`) on the bank.

Checks (all passed): the fin within 5 cm of the web's `sharkAt` (measured 0.23–0.26 cm) in two winter instants and one
summer instant, base under and tip over the water line, the water surface over the bed at the fin, the body under the
water, the heading within the fin's sway, wake and a ring shown; no shark three hours before the window; with an injected
caught row the carcass at the landing pose and no swimming shark, then the skeleton, then neither once the row is gone.
`node tools/unreal-engine/river-shark-test.mjs`: the Blueprint's arithmetic on the exported numbers against `sharkAt` in
every seventh of the 522 windows (300 instants, worst 0.34 cm, 0.083°).

## The bite and the rod (`test_river_shark.py` sections 4–5)

- `unreal-shark-bite.jpg` — 2036-01-15 09:38 (window 480, 218.5 s in), the shark passing the local swim reach by the road
  bridge: the fin at the swimmer's head (the player's figure shown) at the moment of the bite, its rings and wake.
- `unreal-shark-landed.jpg` — the same window after the rod's catch: the carcass at the landing pose the station sent
  (`shared rf sc …`), drawn from the injected `rf-landed` row, beside the angler on the snowy bank.

Checks (all passed, UE 5.8.4, `-WithRhi`): the controller at the fin on the water line in that window; a swimmer 6.2 m away
not bitten; at the fin (9–13 cm in three runs) bitten once, the death's blackout started, still one bite a second later in the water, woken on
land with the bite cleared; a float at the shark gets the shark's bite (`Hooked` −1, weight 4.0 = `SHARK.bite`); the strike
sends `shared rf sc 3372.25 11349.58 -549.97 82.95` (the landing 160.0 cm from the feet, away from the river, on the
ground) and waits in Phase FISH; the room's `ok` with its `rf-landed` row lands it (rod down, `SharkLanded` 1, the carcass at
the pose within 0.01 cm, no swimming shark); a slip asks nothing; the room's `no` lands nothing. `test_river_fish` and
`test_river_fishing` unchanged green.

## The attacking shark and the bestiary card (`test_river_shark.py` section 6, section 5's last check)

- `unreal-shark-attack.jpg` — noon two days before a window (no weekly shark), the web's `&shark=attack` rates: the
  attacking shark's fin a few metres from the swimmer (the player's figure hidden), seen from just behind them.

Checks (all passed, UE 5.8.4, `-WithRhi`): under automation `AttackOn` starts false; switched on, a shark surfaces 1.97 s
into the swim (`calm` 2 s) 20.0 m up or down the river; 1.5 s later it is 15.8 m off at 2.5 m/s, its fin through the water
surface over open water (the bed 1.35 m under it); within 1.25 m it bites (the weekly shark's bite, the death's cover) and
sinks with the pause 4.0 s (`again` of the test rates; 120 s otherwise); the woken swimmer back in the water during a pause
gets no shark, one after it; a swimmer ashore makes it give up after 5.8 s (`linger` 6 s, counted from the station's own
leaving). The bestiary: the rod's landed shark records `fish:shark` (`FoundIds`); the watch list has `fish:shark` for both
sharks' fins and the book's `Visible` sees the attacking one.
