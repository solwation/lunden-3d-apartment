# Röstval i spegeln

Kör med Node 24, projektets Three.js och Chromium. Låt en lokal HTTP-server visa roten.

```sh
node --test tools/avatarvoice.test.mjs tools/olofnametest.mjs cloudflare/accounts.test.mjs
node tools/voice3588browser.cjs http://127.0.0.1:8588 /tmp/voice-views
```

Spegeln och ljudet körs med sidans riktiga gränssnitt. Testet ersätter starten av spelvärlden med en liten scen och använder en lokal kopia av Three.js. Datorvyn är 1280 × 800 och telefonvyn är emulerad i 390 × 844. Bilderna visar valet Stamgästen med tonhöjd −3 halvtoner och rum 10 procent.

- [Dator](dator.png)
- [Telefon](telefon.png)

I båda vyerna hämtades inga MP3-filer före provlyssning. En två sekunder lång hälsning spelades upp. Återställ, ångra och stäng följt av att öppna igen behöll avsett val. Testet läste sedan den andra spelarens kod, startade en skål i rummet och mätte att munrörelsen följde ljudet. Med ljudet av syntes nästa hälsning i pratbubblan utan ytterligare hämtning.

Kontoöverföring mellan två klienter och serverns validering av utseendekoden testas separat i Node. Webbläsarprovet använder en simulerad medspelare i samma flik. Det är ingen provkörning med två fysiska enheter.

## Smarta högtalare

[Manus](../../../data/voices/nest.json) för 90 lokala klipp, 2 189 496 byte tillsammans. Rösten är samma svenska KBLab-röst som Foundrys sv-host. [Modellkort för NST](https://huggingface.co/rhasspy/piper-voices/blob/main/sv/sv_SE/nst/medium/MODEL_CARD) och [Foundrys källredovisning](https://github.com/solwation/realism-foundry-3d/blob/v0.42.0/PROVENANCE.md) anger CC0. Spelets svenska texter, inga personinspelningar. Modellen och verktygen följer inte med spelet.

Använd [Piper 2023.11.14-2](https://github.com/rhasspy/piper/releases/tag/2023.11.14-2), sv_SE-nst-medium, FFmpeg och Foundrys verktyg vid v0.42.0. [Mätprotokollet](../../../tools/nest-recordings.json) innehåller recept, modellens och konfigurationens kontrollsummor samt text, filstorlek, nivå, topp och SHA-256 per klipp. Texten anges som SHA-256 i protokollet och står i klartext i manuset. Kör Foundrys `tools/voice.sh --batch` med manus, lokal modell och en ny utdatakatalog. Klippen mättes ett och ett. För hour-17 och hour-20 låg nivån för lågt. För de två användes samma Piper-inställningar och sedan förkompression enligt `preprocess` före verktygets WAV-ingång. Ny syntes kan variera.

```sh
node --test tools/nestvoice.test.mjs
node tools/nestvoice3588browser.cjs http://127.0.0.1:8588
node tools/unreal-engine/nest-contract.mjs --check
```

Kontrollen omfattar alla minuter på dygnet och sju väderlägen. Chromium spelade två delar vardera som sammanhängande svar för kvart över fem på eftermiddagen och snö i Lund. Ett skämt avbröts. Nästa fråga med ljudet av hämtade inget klipp. Samma talade fraser gäller i både kök, hall och vardagsrum. Okända svar, bland annat det dagliga datumet, kan fortfarande läsas med webbläsarens röst.

## Gemensam uppdatering till v0.42.1

Trädbilderna jämför spelets SiteTrees för juli med samma ljus och kameror. Körsbärsträdet är sju meter högt, med frö 1 och samma kronbredd, vridning och lutning i båda fallen. Det är en avgränsad provscen i Chromium. Den breda kameran står elva meter bort och närbilden tas på 1,1 meters avstånd. Barken är något ljusare och mindre röd. Trädets placering är densamma. Båda bilderna av respektive vy har 5 486 trianglar inklusive marken.

| Vy | v0.42.0 | v0.42.1 |
| --- | --- | --- |
| Helbild | [Före](tree420-640.jpg) | [Efter](tree421-640.jpg) |
| Bark | [Före](tree420-390.jpg) | [Efter](tree421-390.jpg) |

Trädens radie vid 90:e percentilen och deras ytterkant håller måtten för alla sex sorterna enligt `tools/treeformtest.mjs`. Även `tools/squirrelclimbtest.mjs` gick igenom. Materialprovet kontrollerade kopplingarna och kompilerade fem kodblock för bladverket och tre för trädlöven med glslangValidator 16.2.0.

Med v0.42.1 ingår 75 Foundry-inspelningar. På dator och emulerad telefon spelade två täta skadesignaler med samma avatar upp en enda inspelning av ”aj”. Den andra klienten får samma röstval med spelarens utseende. Testet av nätformatet använder den riktiga servervalideringen.

Återstående begränsningar är barnröster och saknade repliker i Foundry, egna inspelningar för spelets samtal och tomten samt samtidig provning med Windowsklienten. Automatiskt röstval för vuxna väljer bland två röster i taget efter kön och ålder. Ett manuellt val har företräde. För spelarnamn finns en kortare replik utan namnet även i reservuppläsningen.

## Lokal spelomgång

I den fulla webbscenen i Chromium med nätspel avstängt öppnades spegeln, sv-f2 valdes, provlyssnades och sparades. Inga MP3-filer hade hämtats när spelet blev redo. Kodad och avkodad i figurens vanliga format gav rösten sv-f2. Spelet hittade tre högtalare. Klockan 13.00 sa högtalaren ”Klockan är ett på eftermiddagen.” Under hela provet hämtades bara sv-f2-hi.mp3, minute-0.mp3 och hour-13.mp3. Kontots verkliga nätlagring ändrades inte.

Webbpaketet från `tools/stamp.sh` innehöll samma 165 MP3-filer som källträdet. Varje fil jämfördes byte för byte. Spelprovet mätte anrop, längd och faktisk start och avslutning i Web Audio. Alla repliker har inte bedömts på gehör.

Nyårsprovet i samma vyer kontrollerade att båda nyårsskålarna går vidare till uppläsning med hela meningen. En vanlig inspelad skål skulle annars tappa orden ”Gott nytt år!”.

## Underlag till Windows

`node tools/unreal-engine/avatar-person.mjs` och `node tools/unreal-engine/avatar-person-pieces.mjs` räknade om kropparna och 159 delar. Båda filerna jämfördes byte för byte med underlagen för v0.42.0 efter byte av versionsfält i jämförelseströmmen. Bara versionsnumret skiljer. Proven för `avatar-looks`, `nest-contract` och `export-landing` gick igenom med `--check`. Spelet har inte körts i Windows här.
