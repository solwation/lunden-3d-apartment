# Foundrys hela figur på spelarna · #3440

Foundry v0.23.0 (`dc3e2b9ca`), modulen `people`. Slås på med `?figur=foundry`. Utan flaggan ritas den lokala figuren som förut och
`foundry-people.js` hämtas inte. Det kontrollerar spelprovet. [Så fungerar den](../../development/interactions.md#foundrys-gemensamma-figur-3440).

| | Före | Efter |
| --- | --- | --- |
| Medspelare, dator | ![före](before/desktop-player.jpg) | ![efter](figur-desktop-player.jpg) |
| Hallspegeln, dator | ![före](before/desktop-mirror.jpg) | ![efter](figur-desktop-mirror.jpg) |
| Medspelare, telefonstorlek | ![före](before/phone-player.jpg) | ![efter](figur-phone-player.jpg) |
| Hallspegeln, telefonstorlek | ![före](before/phone-mirror.jpg) | ![efter](figur-phone-mirror.jpg) |
| Redigeraren | ![före](before/editor.jpg) | ![efter](figur-editor.jpg) |

Poserna i [översikten](figur-poser.jpg), rad 1 och 3 lokal, rad 2 och 4 Foundry: stå, kjolklänning, jacka och skägg, barn, gå, springa, hålla,
huka, sitta (vuxen, barn), telefon, simma, dansa och Spindelmannen (alltid lokal).

## Mått

| | Trianglar | Ritanrop |
| --- | ---: | ---: |
| Medspelare i vardagsrummet, dator, före | 23 050 | 5 |
| samma, efter | 8 737 | 2 |
| Medspelare, telefonläge, före | 15 010 | 5 |
| samma, efter | 8 737 | 2 |
| Egen spegelbild på dator, man i t-shirt, före | 19 706 | 5 |
| samma, efter (full detalj) | 42 107 | 14 |

- Hämtning: `src/foundry-people.js` är 2,9 MB, 1,9 MB med gzip, första gången någon figur behöver den.
- Bygge i Node på en belastad dator: 1,0–1,4 s per figur i 160–213 steg. Målet är 5 ms per steg, det längsta uppmätta var 53 ms.
- Att följa skelettet kostar cirka 0,2 ms per figur och bildruta. En kjol kostar cirka 4 ms per läggning. Därför läggs andras kjolar om högst 20 gånger i sekunden.

## Luckor i v0.23.0

Ett utseende med någon av dem behåller den lokala figuren. Av 5 000 nya spelares utseenden klarar 7 % alla val. Vanligast är ögonbrynens höjd (80 %),
långärmad t-shirt (50 %) och stickad mössa (25 %).

- Plagg: långärmad t-shirt, linne, luvtröja, kappa, shorts, vida byxor, kängor, sandaler, strumpor till kjol, tvåfärgad tröja.
- Huvudbonader: stickad mössa, keps framåt och bakåt, hatt utan fjäder.
- Ansikte och hår: smink, ögonbrynens höjd, halsens längd, hårlängd, helskägg utan mustasch.
- Barn: smycken, hörlurar och lågskor, samt tonåringar över 160 cm.

Tre av åtta ögonfärger får Foundrys närmaste.

## Fel som syns

- **Barnets mun.** Det mörka bakom läpparna sticker ut vid båda mungiporna i alla åldrar. Det syns även i Foundrys figur utan Lundens kod: ![barnets mungipor](foundry-barn-mun.jpg)
- Låg detalj: hud syns vid kragen när en arm är framåt eller uppåt (solwation/realism-foundry-3d#180), och ansiktet är grövre än dagens på nära håll.
- Telefonen i handen skyms delvis av fingrarna.

## Prov

`tools/avatarhuman3440.test.mjs` 8 av 8: händernas avstånd till spelets läge högst 3 cm stående och hållande, 5 cm sittande; sulorna inom 2 cm
från golvet stående, för 100–200 cm. 118 befintliga figurprov, `avatar-{contract,parts,looks}.mjs --check`, `haircut3470browser` och
`avatareditor3424browser` utan flaggan. Chromium med SwiftShader. Bildfrekvens på Surface och en riktig telefon är inte provade i hela spelet. [Bil, cykel, säng och kram](../3515/README.md) har egna bilder, ledmått och tider i en avgränsad scen.
