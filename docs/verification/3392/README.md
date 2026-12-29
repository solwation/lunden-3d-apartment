# Windows 0.2.31 med startprogram 0.2.17 (#3392)

[Windows 0.2.31](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.31) blev stabil 29 december 2026.
[Befordringssteget](https://github.com/solwation/lunden-3d-apartment/actions/runs/52485740673) slutfördes kl. 08.56.55 UTC
och jobbet kl. 08.56.58 UTC. Därefter verifierades att GitHubs senaste utgåva var `app-v0.2.31` och att
[alla åtta manifest och signaturer](manifests.sha256) var byteidentiska med de kontrollerade filerna.
`stable-download.mjs --write` hämtade den namngivna installationsfilen anonymt, kontrollerade storlek och SHA-256
mot det stabila manifestet och uppdaterade länken i README och webbmenyn.

## Bygge på solwation-w11

- Windows 0.2.30 byggdes från `d94a3a37da7cd4b644f5a97d4f68141c07c80281` och blev stabil 25 december 2026 kl. 07.43 UTC.
  Efter uppehållet fick den separata utgåvekopian revision `00461523756053229de693478a93a369a9cc689c` med gröna
  [Pages](https://github.com/solwation/lunden-3d-apartment/actions/runs/52455453828) och
  [Unreal-export](https://github.com/solwation/lunden-3d-apartment/actions/runs/52455453840).
- `check-export.mjs` godkände [exporten från f7d79187](https://github.com/solwation/lunden-3d-apartment/actions/runs/52366739907).
  Dess källhash var identisk med kandidatens. Exporten omfattar 104 filer, 13 995 noder och 581 källor.
- Den selektiva synken missade en delad klocka (#3402). `sync-import.ps1 -AllBuilders -ExportFrom` tog 1 timme och
  48 minuter. Efter omkompileringen godkändes [alla 47 kontroller](check-batch.json), inklusive jetpack och frukt,
  följt av importgrinden.
- Första paketeringen gav slutkod 0 men loggen visade tolv saknade beroenden. Via `run-python.ps1` anropades
  `build_tasks.mark_textures`, `tasks_audio.build`, `dishes_audio.build`, `pony_voice.material` och
  `saber_burn.smoke_material` med samma indata som i byggskripten. Alla tolv genererade paket kunde därefter läsas
  in från disk. Inga versionerade filer ändrades.
- Startprogrammet hade ändrats i `c9d9e13df`. [Windowsproven](https://github.com/solwation/lunden-3d-apartment/actions/runs/52190654486)
  gick igenom vid omkörning efter ett nekat skrivförsök i TodoBridge. [Signeringen](https://github.com/solwation/lunden-3d-apartment/actions/runs/52457245342)
  kördes från `v0.2.17` på samma revision som spelet. `Lunden.exe` och installationsfilen var identiska, 74 440 984 byte,
  med giltig tidsstämplad Authenticode-signatur från Svep Design Center AB ([bygguppgifter](launcher-build.json)).
- En ny full paketering med `release.ps1 -Version 0.2.31 -Content 33 -SyncImport` tog 3 minuter och 18 sekunder och
  gav slutkod 0 med [verifierat Epic-program](build-info.json). Loggen innehöll inga varningar, fel eller saknade paket.
  [Alla tolv tidigare saknade filer](regenerated-packages.txt) ingick i förteckningen för `pakchunk10`.

## Manifest och signering

- `make-manifest.mjs` utgick från respektive signerat 0.2.30-manifest och krävde startprogram 0.2.17. Test och
  stabil skiljer sig bara i kanal. Uppladdningsplanerna var lika med 31 nya filer på 617 000 944 byte. För
  `pakchunk1` återanvänds både `.ucas` och `.utoc` från 0.2.30. De båda Linuxparen fördes över byte för byte från
  samma utgåva med `carry-release-manifests.mjs`.
- Från taggen `v0.2.17` signerades manifesten för [test](https://github.com/solwation/lunden-3d-apartment/actions/runs/52482684474)
  och [stabil](https://github.com/solwation/lunden-3d-apartment/actions/runs/52483237213) i tur och ordning. SHA-256
  stämde för utkastets alla 41 filer. Utgåvan publicerades först på egen versionslänk med 0.2.30 kvar som senaste.
- `verify-published.mjs` kontrollerade signaturer och nedladdningar för båda Windowskanalerna. Varje kontroll
  omfattade 54 objekt och 1 016 919 703 byte.

## Installationsprov

- Testinstallationen utgick från 0.2.30 med innehåll 32. Startprogrammet uppdaterade sig självt till 0.2.17.
  Den installerade programfilen var byteidentisk med signerade `Lunden.exe` med giltig tidsstämplad Authenticode-signatur.
  Alla 31 filer i planen hämtades, sammanlagt 617 000 944 byte.
- Shipping-spelet i den nya katalogen öppnade välkomstmenyn. Efter normal stängning via fönstret var 0.2.31 med
  innehåll 33 aktivt och 0.2.30 föregående version. Den aktiva manifesthashen matchade det signerade testmanifestet
  och `pending` var `false`.
- I ett separat spelprov med den installerade klienten bekräftade dirigenten att spelvärlden och gränssnittet
  visades, att spelaren gick 1,52 meter och att spelet skrev sparfiler.
- Torrkörningen med signerade 0.2.17 mot den stabila installationen gav samma hämtningsmängd och slutkod 0.
  Den stabila installationen lämnades kvar på 0.2.30. Full uppdatering av den installationen ingick inte i provet.

![Välkomstmenyn i testinstallationen, utsnitt utan topplistan](trial-menu.png)

## Avgränsning

I den låsta revisionen finns minikartan kvar. Borttagningen (#3400), de senare ändringarna av figurer, gränssnitt
och ljud i #3097 och arbetet med huvuden och ansikten i #3324, #3401 och #3399 hör till senare utgåvor.
