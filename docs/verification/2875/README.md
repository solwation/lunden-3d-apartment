# #2875 · Ånga över kaffekoppen och kaffedamm i filtret i Unreal

Webbens två kaffeeffekter finns nu i Windows-versionen. Nyhällt kaffe ångar i tre tunna, svajande slingor som vänder sig
mot kameran (`src/cups.js` `Steam`, `CUP_STEAM`). Ångan blir svagare när kaffet svalnar under 240 s och lutar bakåt när
koppen bärs. En skopa i filtret ger en kort puff kaffedamm som faller ner i korgen (`src/coffee.js` `addScoop`, 0,7 s).
Formerna räknas fram i materialens world position offset (`coffee_steam.py`). Ångan och dammet tar emot köksljuset
(#2952) och har dessutom en del av webbens oupplysta färg som emission. Annars syntes ångan inte i det mörka kvällsköket.

## PIE i Unreal 5.8.4, 15 december 2026

`test_coffee` (`-RenderOffScreen`, 1280 × 720, isolerad sparprofil) körs på `L_Lunden` efter `build_coffee.py`, med
exporten från CI-artefakten `unreal-export-9915040db2447244`. Resultat: 30 av 30 kontroller och `LUNDEN_COFFEE_PIE_OK`.
Detaljer finns i [tillståndet](unreal-result.json). Nya kontroller:

| Kontroll | Resultat |
| --- | --- |
| Skopan i filtret ger en dammpuff | `Puffs` 1, puffen synlig, ålder 0,58 s vid kontrollen |
| Puffen är borta efter 0,7 s | `PuffAge` −1, osynlig |
| Ingen ånga över tomma koppar | alla nivåer 0, ingen ångmesh synlig |
| Nyhällt kaffe ångar fullt | nivå 0,998 |
| Ångan svalnar med `CUP_STEAM.seconds` | 0,9984 → 0,9897 på 2,09 s (förväntat −0,0087) |
| Den återställda koppen ångar igen efter omstart | som webbens återställda innehåll |
| Ångan lutar bakåt när koppen bärs | 0,6 s bakåt (−107 cm i x): lutning +3,7 cm i x, högst 6 cm |

`python3 tools/unreal-engine/python/coffee_steam.py` kontrollerar hashen av de sex webbfunktioner som värdena är
avskrivna från.

## Bilder

| Unreal | Webben |
| --- | --- |
| ![Servering i Unreal](unreal-served-coffee.png) | ![Webbens nyhällda kopp](web-steam.png) |
| ![Ångan närmare (fov 30)](unreal-steam-close.png) | |
| ![Dammpuffen 0,18 s efter skopan (fov 30)](unreal-dust-puff.png) | ![Webbens dammpuff](web-dust-puff.png) |
| ![Koppen i handen under gång bakåt](unreal-steam-in-hand.png) | |

- **Servering** visar samma vy som [#2643:s servering](../2643/served.png). Ångan stiger över koppen på bänken, med kannan
  i handen.
- **Ångan närmare** är samma ögonblick genom ett smalare objektiv. Tre slingor stiger från kaffeytan, vidgas och svajar.
- **Dammpuffen** är fotograferad med spelet nästan stillastående (`slomo 0.01`) 0,18 s efter skopan. Bruna korn faller
  över filterkorgen.
- **I handen** bärs koppen bakåt från bänken. Ångan följer koppen.
- Webbens bilder kommer från [web-steam.cjs](web-steam.cjs) (köket kl. 21 med lamporna tända). De visar en kopp med
  `contents.set('coffee', 1)` på bänken och `addScoop()` på bryggaren. Kamerorna står ungefär där Unreal-testet står.

## Skillnader

- Unreals kök är mörkare än webbens i samma vy. Det gäller hela köket och redan i #2643 och är inte en ångfråga. Ångan
  syns i båda.
- Ångan tar emot köksljus och lyser med 60 % av webbens oupplysta vita (`STEAM_GLOW`, *gissning*). Det är en avsiktlig,
  dokumenterad avvikelse (#2952).
- Dammkornen är runda i Unreal och fyrkantiga punkter på webben.
- Mjölk i kaffekoppar finns inte i Unreal (#2641). Därför gäller inte webbens mjölkterm, som gör ångan svagare.
