# #3048: New Year flutes to drink from, the toast, the fireworks' sounds and the mains gate in Unreal

Windows build: UE 5.8 editor PIE (`-WithRhi -WithSound`, the silent mixer, real time) on OLW-B-W11, stock
`/Game/Lunden/Maps/L_Lunden`, through the ordinary Sky clock with #2349's world-time anchor (`-LundenPlayersBridge=` with a
private directory and the `new-year-2709-fixture` marker). Web: the same revision, served locally, Chrome (D3D11).

## Pictures (web left, Unreal right; the same eye, view and time, 23:59:55 on 31 December)

| | Web | Unreal |
|---|---|---|
| The flute in the hand | ![](web-flute-held.jpg) | ![](unreal-flute-held.jpg) |
| The top of a sip (sipT 0.5) | ![](web-flute-sip.jpg) | ![](unreal-flute-sip.jpg) |
| The top of a toast (toastT 0.5), its line on the badge | ![](web-flute-toast.jpg) | ![](unreal-flute-toast.jpg) |

Unreal only:

| | Unreal |
|---|---|
| Put down on the coffee table (E) | ![](unreal-flute-put.jpg) |
| 04:00:05: the flutes at home gone, the one put down stays | ![](unreal-flute-after-four.jpg) |

Differences in the pictures: the web draws the arm and hand round the glass and its flute reads golden, while Unreal
draws no hand and its translucent glass and champagne are nearly black in the dark room (#3237). The web shows the toast's
line in a speech bubble; Unreal shows it on the badge line ("Gott nytt år!"). The web's prompt row is hidden in its
pictures; Unreal's shows "Klicka för att dricka · högerklick: skåla". The Unreal pictures are frozen in the middle of the
motion (global time dilation, SipT / ToastT set to 0.5); the web's are posed with the same values (`Glass.tick(0)`). The
web pictures come from `tools/unreal-engine/tests/newyear-glasses-web.cjs` at the poses in `unreal-result.json`
(`web-state.json`).

## Checks

- `node tools/unreal-engine/newyear-contract.mjs --check` and `node --test tools/unreal-engine/tests/newyear-contract.test.mjs`: 5/5.
- `build_new_year.py`: `LUNDEN_NEW_YEAR_OK`; `build_hand.py --check`: `LUNDEN_HAND_OK` (the hand is unchanged).
- `tests/test_new_year_glasses.py` (PIE `-WithRhi -WithSound`), `unreal-result.json`, 16/16:
  - **Mains:** with `PowerAvailable` 0 the countdown (23:59:55) switches no set on and does not engage; the mains back
    on during it switch all three on (one engagement).
  - **Flutes:** aimed at a flute, the claim marker is on and the prompt says "Tryck E för att ta champagneglaset"; E takes
    it; the prompt says "Klicka för att dricka · högerklick: skåla"; a click sips 0.15 (0.85 → 0.70) and lifts the glass
    (SipT 1); the right button toasts with "Gott nytt år!" (TOAST.newYear); six sips empty it and a seventh does
    nothing; E on the coffee table puts it down there (z 47 cm).
  - **Sounds:** over midnight 8 launches and 5 bursts queued 13 sounds and 11 had played at the check; the last one's
    gain 0.4530 matches `soundPos` for its 50.3 m (25 / (25 + 0.6 d), outdoors) and its delay 0.148 s matches d / 340.
  - **Recording (ambience class at 0):** before midnight the main submix had no data (nothing playing); during the show
    RMS 0.00166, peak 0.043; with the settings' Ljudeffekter at 0 (SC_LundenEffects through SM_LundenVolumes) RMS
    5e-8, while 28 bursts had gone off.
  - **After 04:00:** the three flutes at home are hidden, the one put down is still shown; taken again, its toast says
    "Skål!" (TOAST.lines).
- `tests/test_new_year.py` (PIE `-WithRhi`, `-FixedFps 20`): passed (the #2709 checks, the flutes now `Glasses`).

## Not covered

The room's toast and a second real client joining late (#3238), the hand round the flute and the dark glass (#3237).
There is no furniture toggle (F) in Unreal, so the web's furniture-hidden half of the gate has nothing to act on.
