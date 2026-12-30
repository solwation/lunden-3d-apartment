# Vintermodellen i Foundry 0.20.2

Kontroll före och efter [#3453](https://github.com/solwation/lunden-3d-apartment/issues/3453)
i Lunden på basen `eac021eaa`. Granskade [0.20.1](https://github.com/solwation/realism-foundry-3d/releases/tag/v0.20.1)
och [0.20.2](https://github.com/solwation/realism-foundry-3d/releases/tag/v0.20.2).
Endast `winter` av de sex installerade modulerna hade nyare version i utgåvans
`models.json`. Node 24.18.1 med taggens `tools/sync.js` verifierade hela värdkopian
före och efter importen. `check` gav först 3 och sedan 0.

| Foundry | Git-revision | Vinterpaket | gzip −9 |
| --- | --- | ---: | ---: |
| 0.20.0 | `faa14ef28dd5228658428580ff09b4c1a2b2e5d4` | 45 875 byte | 13 472 byte |
| 0.20.2 | `f8cbad9f9c22a0a7915f7b22fd0eb7a497e49fcf` | 46 207 byte | 13 609 byte |

## Källor och användning

Foundry har flyttat gemensam geometri för band, gruppering och fästen
från `winter.js` till `decor.js`. [Proveniensen för #43 och #44](https://github.com/solwation/realism-foundry-3d/blob/v0.20.2/PROVENANCE.md)
anger projektens egna källor och tillstånd för MIT-distribution av de valda delarna.
MIT-licensen och instruktionen i AGENTS är oförändrade. `cloth.js` godtar nu en
frivillig förflyttning i meter. Granen har inga rörliga tygpaneler. Kransens
rosett har två fästen i kontrollprovet. Inga sommarrecept togs med.

De 16 övriga låsta filerna är byteidentiska, även `winter-tree.js`, `timber.js`,
ljuskällorna, materialkoden, loftsängen, muggen, flaskan och figurkoden.
Lundens lokala val av frö, detaljgrad, position, ljus och datum i
[granbygget](../../../src/xmastree.js) och [julreglerna](../../../src/christmas.js)
behölls. Vid återgång kan värdprojektets uppdateringscommit återställas i sin helhet.

## Mätning

Med Three r170 fick den serialiserade granen, inklusive filtmatta och material,
samma SHA-256 efter ersättning av slumpmässiga objekt-id:n i ordning.
`bf170c1cb17990b078b9cb489f90257f8a43466b7a283f6fba2ef86b36bfbe49`.
Samma [datorvy](../3448/desktop-room.png), [telefonvy](../3448/phone-room.png)
och [närbild](../3448/desktop-foot.png) gäller. Inga nya bilder togs.

Ljusprovet gav identiskt resultat före och efter med 109 ljus,
släckt, halv och full styrka samt två tidpunkter med minskad rörelse.
Ljusvärdenas SHA-256 var `8376d131f423f7dd27bb3d78638ab060f00f3f57c3112b938a682375d789f5bb`.
Punktljuset står på 1,20 m med styrka 0,9 och räckvidd 4 m. Granen står
på x 0,82 och z 8,45 m, vriden −135°. Höjden är 2,754 m och golvytan 84 × 84 cm.

Alla 55 modellprov och 23 kompletterande exportprov i Node gick igenom, inklusive barrens sammanslagning och mattans
och bandens ytstruktur i [Windows-exporten](../../../tools/unreal-engine/export-instances.js).
Säsongsreglerna matchade den befintliga kompletta Windows-exporten över
366 dagar. I hörnet ersätter granen fåtöljen, boken, golvlampan, pallen och brickbordet
1 december–6 januari. Vinterpaketets källhash ändras vid nästa export.
Inget nytt Windowsbygge, editorprov eller ny världsexport gjordes.

## Omprov

Använd Three r170, Node 24 och `EXPORT` för en komplett världsexport.

```sh
for target in winter mug loft-bed; do bash tools/build-$target.sh --check || exit 1; done
node docs/verification/3448/patch.mjs
node docs/verification/3450/lights.mjs
node --test --test-concurrency=1 tools/{xmastree,bottlegeometry,mug,avatarbuild,avatarfootik,avatarbody}test.mjs
THREE_DIR="$PWD/node_modules/three" node --test tools/unreal-engine/tests/{contract-sources.test,test_source_ambient,basic-export,standard-tiles.test}.mjs
node tools/unreal-engine/tests/season-rule.test.mjs --export "$EXPORT"
```

[Webbprovet](../../../tools/christmastest.html) i Chromium klarade 42 av 42
kontroller. Som i [#3450](../3450/README.md) kördes det med `?test=lazy` i tre
delar (35 + 4 + 3). Högsta minnesanvändning var 3 197 MiB av 3 500 MiB.
Det omfattade lampknappen, avbruten flytt, datumgränser, tidigare placerings-id
och återläsning över vardagsrumsmattan i december och oktober.

[Det separata sparprovet](save.cjs) kör de två första laddningarna i
`christmastest.html` två gånger i nya webbläsarkontexter utan nätverk.
Den första körningen läser vinterpaketet från `eac021eaa` för de två flyttarna.
Den andra använder det nya paketet från start. Båda laddar om i december
med 0.20.2 och kontrollerar att granen står kvar på mattan med bordet och
fruktskålen dolda. Jämförelsen gäller hela strängen `lunden.furniture.layout`
efter flyttarna. Kör i en klon med basrevisionen och Playwright Chromium.

```sh
bash tools/browsertest.sh node docs/verification/3453/save.cjs
```

Resultatet var byteidentiskt, revision 2 med enbart
`f-xmastree-0-0.82-8.45-0-0`, vid x 3,64 och z 10,56 m.
Båda omladdningarna gick igenom. Minnestoppen var 2 424 MiB.
