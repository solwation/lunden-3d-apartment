# Kjolen och klänningen svänger ut med nederkantens fjäder (#2348)

Windows, Unreal 5.8.4, dolt och utan ljud, fast steg på 20 bilder/s (`run-tests.ps1 -WithRhi -FixedFps 20`),
`tests/test_peer_skirt.py` vid ån i stilla luft, med den andra spelaren genom den riktiga mottagaren. Looken är
`avatar-looks.json` "brows, skirt and makeup" (`310231011177v6p273`, A-kjol). Webbsidan:
`avatar-held.html?key=skirt-rest` och `key=skirt-turn` (`capture-avatar-held.cjs`), samma snabba vändning som
`sway-turn` (0,6 rad på 0,15 s, sedan stopp), tagen när nederkantens fjäder slår som mest.

- `web-held-skirt-rest.png` / `unreal-skirt-rest.png`: kjolen bakifrån, i vila.
- `web-held-skirt-turn.png` / `unreal-skirt-turn.png`: kjolen vid nederkantens största utslag efter vändningen. Unreal
  har webbens fjäderläge (12 mm åt figurens vänster) satt på den frysta figuren. På båda svänger kjolens nedre del ut
  åt samma håll (bildens vänster), och den andra sidan står still.
- `unreal-skirt-turn-mirrored.png`: samma utslag åt andra hållet. Kjolen svänger ut åt höger.

`test_peer_skirt` klarade 3/3 delkontroller:

- `the_web_hem_swing_flares_the_skirt`: 3734 bildpunkter ändras mot 10 i brus.
- `only_outwards_on_one_side`: 3734 på den ena sidan mot 45 på den andra, eftersom kjolen bara går utåt.
- `the_mirrored_swing_flares_the_other_side`: 4236 mot 792 på den spegelvända sidan.

I samma editorsession klarade `test_peer_sway` 6/6. Tröjans nederkant har kvar markeringen 1, och 1496 bildpunkter
ändras mot 211 i brus. `test_self_hit` klarade 11/11.

Avvikelser (dokumenterade i `unreal.md`):

- Utslaget läggs längs överkroppens axlar efter skinningen. Webben lägger det i bindposen före höfterna och låren.
  Stående blir det samma sak.
- Draperingen på ett böjt lår, där kjolen ligger i knät när figuren sitter (`uClothHip`), är inte överförd.

Skillnader i bilderna: webbens bild är tagen i en ljus studio med dis, Unreals vid ån i sol. Därför ser kjolen
gråblå ut på webben och marinblå i Unreal. Det är samma byxfärg i olika ljus, inte ett fel i kjolen.
