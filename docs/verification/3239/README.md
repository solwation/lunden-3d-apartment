# #3239: tomtens levande figur i Unreal

Tomtens andning, blickar, vinkning, klunkar och rodnad, sömnens lutning och nickar, samt pratbubblan över huvudet
(`src/santa.js`, `src/santalife.js`, `src/greet.js`), portade till Unreal (`santa_life.py`, `build_santa.py`,
`export-santa.js`). Kört på OLW-B-W11 2026-12-27 mot `/Game/Lunden/Maps/L_Lunden`, export från CI
(`unreal-export-ab8ca655e2de502a`, 3c69926d9) med zonen `santa` från den lokala exporten av den här ändringen.

Varje bild: webben till vänster, Unreal till höger, samma kamerapunkt som `tests/test_santa.py` (`SOFA`, `GREET`).

| Bild | Visar |
|---|---|
| `pair3239-sitting.jpg` | 15:30, mellan två klunkar: huvudet vänt mot tv:n, glaset i knät |
| `pair3239-sip.jpg` | mitt i en klunk: högerarmen för glaset till munnen |
| `pair3239-greeting.jpg` | 0,6 s in i en hälsning: vänsterarmen vinkar, huvudet mot besökaren, orden i en vit bubbla |
| `pair3239-sleeping.jpg` | 18:00: lutad bakåt i soffhörnet, huvudet hänger mot nästa nick, glaset undanlagt |

Webbens bilder: `santa-motion-web.cjs` (siffror i `web-santa-motion.json`). Unreal: `tests/test_santa_motion.py`
(`-WithRhi -FixedFps 20`, dolt), `unreal-result.json`: 11/11 kontroller gröna:

- andningen följer webbens `breathing(t)` vid samma T (största avvikelse 0), inom vila + amplitud;
- huvudet mot tv:n: yaw −0,079 / pitch 0,118 mot webbens formel −0,129 / 0,116 på samma punkt i torsons ram (inom driften 0,05);
- en klunk: armen till −2,34 rad, glaset 43 cm upp, klunken räknas en gång, kinderna ett steg rödare (`Blush` = webbens lerp);
- hälsningen: vänsterarmen −2,35 rad och vinkar, huvudet mot besökaren (yaw 0,019 mot 0), bubblan 42 cm över huvudet med "HO HO HO"/"God jul", borta efter hälsningen;
- sovande: torson −0,285 / −0,17 rad (webben −0,3 ± 0,015 / −0,17), huvudet sjunker 0,34 → 0,54 och rycker upp, glaset gömt;
- omstart sovande: kvällens klunkar finns kvar (`l1007.santa.sips`).

Dessutom gröna med den nya figuren: `test_santa.py` (`-FixedFps 20`, 36 kontroller, besökets alla tider, hälsning,
gåva, tv-lås, omstarter) och `test_santa_life.py` (`-WithSound`, 13 kontroller, soffan, skrattet, gåvorna över omstart).

Medvetna skillnader: webbens bubbla tonar ut sina sista 0,4 s, spelets försvinner när hälsningen är slut; bubblan är ett
kort i världen (som Olofs), inte en skärmbubbla. Ljusnivån i rummet skiljer sig som i tidigare jämförelser (#3095).
