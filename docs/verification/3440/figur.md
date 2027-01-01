# Foundrys hela figur på spelarna · #3440

## Kläder, smink och ungdomar med v0.29.0

Vida byxor, kängor, sandaler, strumpor, smink och ungdomar upp till 185 cm ritas nu av Foundrys figur. Nytt i redigeraren: mustaschens form,
förkläde, väst utan kavaj, västens rygg och slag samt kavajslagens färg. Rad 1 och 3 är den lokala figuren, rad 2 och 4 Foundrys.

![Dator: de två första i full detalj, resten i mellannivån](nya-plagg-dator.jpg)

![Telefonens låga nivå](nya-plagg-telefon.jpg)

![Förkläde i redigeraren på dator och telefon](nya-plagg-redigeraren.jpg)

Trianglar per figur på dator: 20 000–23 000 för den lokala, 24 000–31 000 i mellannivån (ett ritanrop för personen). På telefon 6 700–12 300.
Kvar på den lokala figuren: ungdomar över 185 cm.

### Olofs porträtt på Foundrys kropp

![Rad 1 och 3 före, rad 2 och 4 efter: 155 cm, solglasögon, sidan, bakifrån, 200 cm, linne och sittande](portratt-dator.jpg)

![Telefonnivån, med keps](portratt-telefon.jpg)

På dator 32 800 trianglar och 5 ritanrop före, 31 600–37 500 och 13–16 efter. På telefon 17 100 före, 11 000–12 600 efter. Kepsen släpper
igenom lite av frisyren vid sidan, som före.

## Standard sedan v0.26.0

Foundrys figur ritas nu för alla utseenden den klarar. `?figur=lokal` ger den tidigare figuren. Av 5 000 slumpade spelare klarar alla sig utan
luckor, mot 7 % med v0.23.0.

![Nya plagg och huvudbonader](standard-plagg.jpg)

Rad 1 och 3 visar den lokala figuren, rad 2 och 4 Foundrys: luvtröja, linne, långärmat, tvåfärgat, shorts, kepsar, mössa, hatt och hörlurar. De två
första är i full detalj.

![Kappa, hårlängd och barnens smycken i låg detalj](standard-kappa.jpg)

![Medspelare och spegel i spelet](standard-spelet.jpg)

Lokal och Foundry på dator, sedan i telefonstorlek.

![Poser i låg detalj](standard-poser.jpg)

![Redigeraren](standard-redigeraren.jpg)

![Kramen, lokal till vänster och Foundry till höger](standard-kram.jpg)

- Medspelare i vardagsrummet på dator: 23 050 trianglar och 5 ritanrop blev 8 495 och 2. Ungefär 2,6 MB bildminne per figur.
- `src/foundry-people.js` är 1,1 MB med gzip och hämtas när den första figuren ska ritas. Tills figuren är byggd syns ingen alls.
- Hörlurar på öronen läggs runt halsen när man har något på huvudet.
- I kramen står Foundrys figurer 6 cm längre isär och når lika mycket längre (`HUG.person`), så att ansikten och händer går fritt.
- Händerna i bilen och knäna i sängen följs i #3519. Bildtakt på riktig telefon och Surface är inte provad.

Prov: `avatarhuman3440.test.mjs` 10 av 10, `avatarhuman3440browser.cjs` och `avatarhuman3440game.cjs` (dator, telefonstorlek, redigerare) i Chromium med SwiftShader.

## Första delen, bakom flagga (v0.23.0)

Foundry v0.23.0 (`dc3e2b9ca`), modulen `people`. Slogs på med `?figur=foundry`. Utan flaggan ritades den lokala figuren som förut och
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
