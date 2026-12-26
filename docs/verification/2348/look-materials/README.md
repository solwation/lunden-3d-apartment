# Tröjans mönster, metaller och klara glas i Unreal (#2348)

Windows, Unreal 5.8, dolt. Webbens bilder kommer från `avatar-looks.html` (`capture-avatar-looks.cjs`), Unreals från
`tests/capture_avatar_looks.py` (`-WithRhi -FixedFps 20`). Helfigur: 4,2 m framför, 0,95 m upp; `CODE:face` 0,55 m
framför och 1,6 m upp; `CODE:hands` (nytt) 0,9 m framför och 0,85 m upp, 600 × 800. Bakgrund, ljus, armarnas hållning
och huvudets vridning skiljer sig som i [face/](../face/README.md) och [skin/](../skin/README.md).

| Kod | Vad | Webb | Unreal |
|---|---|---|---|
| `310231011177m18` | randig | `web-310231011177m18.png` | `unreal-310231011177m18.png` |
| `032340100m36` | rutig, gul, långa ärmar | `web-032340100m36.png` | `unreal-032340100m36.png` |
| `052340100m36` | rutig, mörk tröja | `web-052340100m36.png` | `unreal-052340100m36.png` |
| `410231011177m54` | melerad | `web-410231011177m54.png` | `unreal-410231011177m54.png` |
| `310231111177m72` | tvåfärgad, långa ärmar | `web-310231111177m72.png` | `unreal-310231111177m72.png` |
| `012340100g1` | runda glasögon, klara glas | `web-012340100g1-face.png` | `unreal-012340100g1-face.png` |
| `310231011177g2` | fyrkantiga glasögon, klara glas | `web-310231011177g2-face.png` | `unreal-310231011177g2-face.png` |
| `012340100g22` | fyrkantiga glasögon och ringar i öronen | `web-012340100g22-face.png` | `unreal-012340100g22-face.png` |
| `310231011177i4z44` | ring, armband, klocka i guld | `web-310231011177i4z44-hands.png` | `unreal-310231011177i4z44-hands.png` |
| `310231011177i4z46` | samma i koppar | `web-310231011177i4z46-hands.png` | `unreal-310231011177i4z46-hands.png` |
| `310231011177i4z47` | samma i svart titan | `web-310231011177i4z47-hands.png` | `unreal-310231011177i4z47-hands.png` |

Kontroller:

- `avatar-parts.mjs --check`: 103 bitar (de två bågbitarna har nu glasen som en andra sektion), mönstrets formler som
  `avatar_life.py` skriver dem mot webbens `patternAt` i 4 000 punkter och `altOf`. `avatar-looks.mjs --check`: 4 000
  slumpade utseenden, 16 prov och 192 000 menyval (47 val, nya: Mönster och Metall). `graph-literals.test.mjs` 2/2.
- Ett editorpass med `-WithRhi -FixedFps 20`: `test_avatar_looks` (16 koder, 16 figurer, 5 nya fall med webbens mönster
  och metall i `ClothMetal`, Metallic kopplad, glasens sektion på de två bågbitarna och `M_LundenLookLens` på den i spel),
  `test_avatar_choices` (47 val med menyns knapp) och bildtagningen gick igenom. Händernas närbilder togs i ett eget pass.

Avvikelser: glasen är en upplyst genomskinlig hinna med Unreals egna speglingar och glans i stället för webbens målade
rum (#2952); i solljus ligger den ljusare över ett skuggat öga än på webben. Webbens svaga självlysande glans på metallen
(`AVATAR_RING.shine`) är utelämnad, eftersom Unreal speglar omgivningen. Armarna hänger bredare i Unreal, så klockan på
vänster handled hamnar i bildkanten i händernas närbilder.
