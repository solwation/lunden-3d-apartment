# #2694: spelkatalog, originaltitlar och tillåtna spelkassetter

Unreal-bilderna (rummet och skärmens egen duk) är tagna av `tools/unreal-engine/tests/test_lime_catalogue.py` (vanlig PIE med `-WithRhi` på L_Lunden,
framför datorn Lime i klubbhusets spelrum). Webbilderna är webbens egen `drawMeteors` (`src/arcadeview.js`) i Limes
dukstorlek 512 × 299, ritade med Chrome (`web-capture-serve.mjs` serverar sidan). Spelbilden visar samma seedade omgång
som kontraktets fixtur efter 120 steg.

| Webb | Unreal, skärmens duk | Unreal, i rummet | Vad bilden visar |
|---|---|---|---|
| ![](web-meteoriter-start.png) | ![](unreal-screen-meteoriter-start.png) | ![](unreal-lime-meteoriter-start.png) | 3 väljer Meteoriter: startkortet med Topplista (profilens egna omgångar). |
| ![](web-meteoriter-playing.png) | ![](unreal-screen-meteoriter-playing.png) | ![](unreal-lime-meteoriter-playing.png) | En omgång pågår: meteoriter, skott, poäng och våg med liv. I Unreal har skeppet just träffats (två liv kvar) och väntar på att mitten blir fri; webbilden är kontraktets seedade omgång. |
| – | ![](unreal-screen-klossar-after-switch.png) | ![](unreal-lime-klossar-after-switch.png) | 2 byter till Klossar: Meteoriter-omgången avslutas och sparas, Klossar spelar. |
| – | ![](unreal-screen-meteoriter-reopened.png) | ![](unreal-lime-meteoriter-reopened.png) | Ny spelsession, samma profil: E och 3 visar den sparade omgången i Topplista. |

Skillnader som syns: webbens kort centrerar texten och visar spelarens porträtt i listan; Unreal vänsterställer texten
och listar bara poängen (det är alltid profilens egna omgångar). Unreals skärm är ett riktigt föremål i rummet med
rummets ljus.

## Kontroller

- `node tools/unreal-engine/game-catalogue.mjs --check` och `node --test tools/unreal-engine/tests/game-catalogue.test.mjs`
  (4/4): katalogen är aktuell mot webbkoden. Varje app har rättigheter och ett beslut med skäl. Varje kassett har
  licens, licenstext, källa och ROM-summa. Kandidaterna utan tydliga rättigheter står i #2238:s urvalsprotokoll.
- `test_lime_catalogue.py`, `LUNDEN_LIME_CATALOGUE_OK`:
  - kontraktets seedade Meteoriter-omgång körs steg för steg i Blueprint: alla 159 prov stämmer med webben, genom
    träffar, återuppståndelse och våg 2 fram till game over i steg 4788 (skeppets läge högst 5·10⁻⁷ fel);
  - E öppnar Lime, 3 väljer Meteoriter, mellanslag startar, hållna tangenter svänger och skjuter, poängen stiger;
  - 2 byter till Klossar: omgången avslutas och sparas i profilen (`SG_LundenArcade`), Klossar startar;
  - en ny spelsession för samma profil läser tillbaka omgångarna.

## Rättigheter

| App | I Unreal | Skäl |
|---|---|---|
| Startsida | portad | eget |
| YouTube | inte ett spel | tredjepartsinnehåll, inget levereras (filmvalet är #3016) |
| Ormstriden | senare | egen kod, men behöver rummets arena (`cloudflare/snake.js`) |
| Klossar | portad (#2353) | egen kod |
| Meteoriter | portad här | egen kod (`src/meteors.js`, `src/arcadeview.js`) |
| NES | senare | behöver en inbyggd emulator och egen licensgranskning; jsnes 1.2.1 är Apache-2.0 |

Kassetterna (alla senare med NES): Fånga ljuset (eget, MIT), Thwaite (GPL-3.0-or-later), LAN Master och Lawn Mower
(Shiru, public domain).

## Regression

- `test_computers_shared` (#2691, rummets app- och strömknappar 1, 2 och 0) passerar.
- `test_clubhouse_blocks` fallerar på samma tidskänsliga steg som #2693 beskrev: ett 0,075 s långt tryck på vänsterpil
  hinner inte samplas när andra editorer kör samtidigt. Kontrollen ändras inte av #2694.
