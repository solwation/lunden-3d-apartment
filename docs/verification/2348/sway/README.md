# Håret och tröjans nederkant svänger av figurens egen rörelse (#2348)

Windows, Unreal 5.8.4, dolt och utan ljud, fast steg på 20 bilder/s (`run-tests.ps1 -WithRhi -FixedFps 20`),
`tests/test_peer_sway.py` vid ån i stilla luft, med den andra spelaren genom den riktiga mottagaren. Webbsidan:
`avatar-held.html?key=sway-rest` och `key=sway-turn` (`capture-avatar-held.cjs`).

- `web-held-sway-rest.png` / `unreal-sway-rest.png`: långt hår bakifrån, stilla.
- `web-held-sway-turn.png` / `unreal-sway-turn.png`: håret och nederkanten vid sitt största utslag strax efter en snabb
  vändning (webbens 0,6 rad på 0,15 s, sedan stopp). Unreal-bilden har webbens fjäderlägen (hår 17 mm, nederkant 10 mm
  åt figurens vänster) satta på den frysta figuren, så att bara svängen skiljer bilderna åt. På båda flyttar sig hårets
  nedre del och tröjans nederkant åt samma håll, några få bildpunkter.

`test_peer_sway` klarade 6/6 delkontroller:

- `standing_still_the_springs_rest`: stilla under 1,2 mm (andning och viloställning).
- `a_quick_turn_swings_the_hair_and_the_hem_sideways`, `a_walk_that_stops_swings_them`, `a_jump_lifts_the_hair`:
  en vändning på 50°, en gång i 1,5 m/s med tvärstopp och ett hopp på 3 m/s svänger fjädrarna, alltid inom väggarna
  (`AVATAR_SWAY` min/max). De här rörelserna är tvära och når väggarna (hår 35 mm, nederkant 25 mm), som på webben
  för lika tvära rörelser.
- `and_they_settle_again`: efteråt åter under 1,3 mm.
- `the_web_swing_moves_hair_and_hem_in_the_picture`: 1267 bildpunkter ändras mot 201 i brus.

Avvikelse: fjädern stegas exakt (den dämpade svängningens slutna form över bildrutan) i stället för webbens fasta
1/120 s-delsteg, och väggarna läggs på en gång per bildruta.
