# Spelarnas ansikten i webben (#3398)

Alla spelare använder nu [grundhuvudet](../3396/) och [huddetaljerna](../3397/) utan
provparametern `?heads`. Olof har sitt eget porträtt. Det gäller även i spegeln och
vid återställning om namnet innehåller ”Olof” (#3401). Windows följer i #3399.
Den publika promenaden har inga spelarfigurer.

## Tolv personer

Tolv reproducerbara pseudonymer från provet i `tools/avatarheads3398.cjs` ger alla
val via samma namnregel som för nya spelare. Inga enskilda drag är handplockade.

![Tolv namngenererade figurer](players.png)

## Inpassning

Vi provade [barens metod](https://github.com/solwation/untappdbolaget/blob/a37565aea9a5388d0638641841a003a692da4a83/scripts/build-fitted-heads.ts)
med förskjutningskartor. Den används här direkt på den färdiga huvudformen.
Två kartor om 96 × 96 provpunkter mäter avstånd från huvudets mitt för hår och
djup framifrån för skägg. Öron, mun, hjässa och tinningar ger fästpunkter för
tillbehören. Lockarnas insidor syns bakom käken. Glasögonens höjd följer halsen
även på Olof.

Raderna visar smalt, medelbrett och brett huvud. Provet varierar även ålder och
kroppsbyggnad. Kartorna täcker varje modell med ett urval av kombinationer.
De täcker inte varje möjlig kombination av reglage, kläder och rörelser.

![Fem frisyrer](hair.png)
![Skägg, mustascher och stubb](beard.png)
![Fyra huvudbonader](hats.png)
![Glasögon, solglasögon och örhängen](glasses.png)
![Hörlurar på huvudet och halsen, hatt, huva och spindeldräkt](extras.png)
![Olofs fyra glasögonmodeller framifrån, snett framifrån och i profil](olof.png)

Den gamla huvudytan finns kvar för träffprov, dräkt och som reserv under laddning
eller om modellen saknas. Ett separat index döljer ytan när porträttet är aktivt.
För just huvudets hörn kan `armPump` bära de anpassade positionerna utan att
överskrida gränsen på 16 attribut. Kroppens positioner och träffytor är orörda.

## Spegel och porträtt

![Ansiktsval i spegeln](mirror.png)
![Olof efter ändringar i spegeln](edited-desktop.png)
![Olof efter återställning på smal skärm](reset-phone.png)
![Små och stora porträtt](cards.png)

Ansikte 0 bevarar äldre sparade drag. Nya spelare får ett av åtta val samt
individuella drag. Taggen `w27` betyder ansikte 2 och huvudbredd 7. Äldre
klienter hoppar då över breddtaggen och använder medelbredd. Först om tillägget
skulle överskrida rummets 60 tecken packas även grupper av reglage och tillbehör.
En äldre klient kan då sakna dessa detaljer. Två nya klienter får samma värden.

Efter omladdning i ett nytt dokument packade en andra klient med ett annat
spelar-id upp `422131110c2k7w27g2q40d2s4`. Både kod och renderad PNG blev
identiska. Det här provar kodningen och bilden lokalt utan nätverkstrafik till rummet.

![Pixelidentiskt resultat](clients.png)

## Mätning

Åtta figurer med kort hår, 640 × 216 pixlar, fyra uppvärmningsbilder och 16 mätningar
per läge. Tiden inkluderar avläsning av en pixel med WebGL. Chromium använde
SwiftShader i WSL, vilket mäter mjukvarurendering. Lågminnesläget `?lowmem`
kördes på samma dator. [Mätvärden och hämtade filer](result.json).

| Läge | Median per bild | Trianglar totalt | Trianglar per huvud | Ritanrop |
|---|---:|---:|---:|---:|
| Dator | 1 140,9 ms | 145 968 | 9 368 | 32 |
| Lågminne | 821,65 ms | 117 872 | 5 856 | 32 |

## Upprepa

Kör mot en lokal webbserver från projektroten. Spegelprovet använder hela spelet.
De övriga bildproven använder spelets figur och material i en avgränsad scen.

```sh
node --test --test-concurrency=1 tools/avatar*test.mjs tools/olof*test.mjs
python3 tools/modelpackagingtest.py /tmp/models-3398
origin=http://127.0.0.1:8398
tools/browsertest.sh node tools/avatarheads3398.cjs "$origin" /tmp/heads-3398
tools/browsertest.sh node tools/oloface3401browser.cjs "$origin" /tmp/heads-3398
tools/browsertest.sh node tools/olofportrait3324browser.cjs "$origin" /tmp/olof-3398
tools/browsertest.sh node tools/avatarheads3396.cjs "$origin" /tmp/expressions-3398 quick
```

498 figurprov gick igenom, inklusive ögonhöjd, träffytor, långa hårtoppar, 81 par
av ansikte och huvudbredd samt 64 namn. Paketprovet hittade alla 16 modellerna.
Webbläsarproven kontrollerade även blick, blinkning, tal, leende, puss,
lutning, huvudträff och återgång efter dräkten. Spegelprovet läste tillbaka det
valda ansiktet från lokalt sparad kod.

## Underlag för #3399

Ändrad fördelning av raderna i långt hår ändrar kontrollsumman för
`SKM_LundenLookPiece_092` och den uppmätta höjden inklusive hår för nio exempel.
Den valda kroppslängden är densamma. `node tools/unreal-engine/avatar-parts.mjs`
uppdaterade listan inför ombyggnaden av själva Unreal-paketen i #3399.
