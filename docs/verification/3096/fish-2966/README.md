# Fiskarna från parkvägen, #2966 i #3096

I [Windowskörningen för #2664](../../2664/unreal-result.json) träffade
siktprovet terrängen vid stimmet och gäddan. Provet hoppade över båda
parkvyerna innan det tog bilder. De två sparade Unrealbilderna visar i stället
strandkanten och gång- och cykelbron. Det gick därför inte att avgöra av dem
om en gående kunde se fiskarna från parkvägen.

## Var kamerorna hamnade

[Exporten](../../../../tools/unreal-engine/river-fish-day.mjs) utgick från
dalens mark under träbron och lade till 1,60 m. Där finns även ett brodäck och
två ramper av jord. Ögonen hamnade **under gångytan**. De gamla höjderna är
återskapade med `footpathViews` vid `8ce867745`, sommar, start 0 och omlopp
3 200 s. Tider och ögon för strandkanten och gång- och cykelbron stämmer
med de två sparade kamerorna. För de överhoppade vyerna finns bara antal
träffar och objektens namn sparade från Unreal.

| Motiv och klocka i omloppet | x, z på webben i m | Gammalt öga y | Gångyta y | Nytt öga y |
|---|---|---:|---:|---:|
| Abborrar 0, 3 och 10 vid 395 s | −131,05, 199,16 | −4,0771 | −3,0000 | −1,4000 |
| Gädda 2 vid 1 295 s | −123,50, 212,7575 | −4,0705 | −3,1130 | −1,5130 |
| Gäddans reservläge | −122,34, 214,1525 | −4,0695 | −3,3389 | −1,7389 |

[Siktprovet](../../../../tools/unreal-engine/river-fish-paths.mjs) använder
både dalens och rampernas trianglar i `site-terrain`. Strålen slutar precis
som i PIE 25 cm ovanför kamerans mål, alltså 10 cm ovanför vattenytan.
Alla tre gamla strålarna träffar enbart baksidor i `parkRampFill`.
Webbens gräsmaterial visar bara framsidorna. Unreals
[markkollision](../../../../tools/unreal-engine/python/build_site.py) är
dubbelsidig. Det förklarar hur fiskar kunde synas på webben inifrån en ramp
samtidigt som en siktkontroll kunde stoppa kameran i Unreal.

Fiskprovet räknar nu med brodäcket och ramperna vid val av ögonhöjd och
med rampgräset när det prövar fri sikt. Från rätt höjd går alla tre strålar
fria från marken. För gäddan vid 1 295 s ligger själva trädäcket i vägen.
Det är en naturlig skymning. Exporten söker vidare i samma omlopp och
utesluter även strålar genom däckets 22 cm tjocka kant. Det gav två möjliga
ögon för stimmet och tre för gäddan i [kontrollen](views.json).
Varken fiskarnas rörelser, vattnet eller terrängen ändras.

## Bildprov

Kameran står kvar på samma x och z och riktas mot samma mål. Chromium kör
spelet med 30° horisontellt synfält, 960 × 600, juli och klart väder.
[Provet](../../../../tools/unreal-engine/tests/river-fish-paths.cjs) tar två
bilder utan spelsteg emellan. Bara de angivna fiskarnas instanser döljs i
den andra. Pixelantalet avser mer än 6 stegs skillnad i någon RGB-kanal,
samma mått som i PIE. Strandkanten är en positiv kontroll.

| Motiv | [Under gångytan](original-web.json) | [Från gångytan](web.json) |
|---|---:|---:|
| Abborrstim | 85 | 106 |
| Gädda | 497 | 0 |
| Samma stim från strandkanten | – | 2 828 |

Från samma plats på vägen som i gäddans första vy väljer exporten nu
310 s. [De valda vyerna](selected-web.json) visar abborrstimmet vid
395 s och gäddan vid 310 s. Vid omkörningen med dessa två exportkameror
ändrades 108 respektive 2 076 pixlar.

## Upprepa

Kör med Node 24, Three r170, Playwright och en lokal server från
projektroten. Här används port 8397. Sätt `THREE_DIR` till den lokala
Three-katalogen för att slippa CDN.

```sh
out=$(mktemp -d)
node tools/unreal-engine/river-fish-day-test.mjs
node tools/unreal-engine/river-fish-paths.mjs "$out/views.json"
for mode in original corrected selected; do
  bash tools/browsertest.sh node tools/unreal-engine/tests/river-fish-paths.cjs \
    http://127.0.0.1:8397 "$out/views.json" "$out/$mode" "--$mode"
done
```

Windowskontrollen återstår i #3466. Kör ny export, synka med
`sync-import.ps1` och kör `run-tests.ps1 -Filter Editor.Python.Lunden.test_river_fish -WithRhi`.
Kontrollera att vyerna 1 och 3 får bilder och `fishPixels` i stället för enbart
`blocked`, och granska strandkanten och gång- och cykelbron igen. PIE väljer
den fria kameran med flest ändrade pixlar, så jämför dess `eyeCm` med
[ögonlistan](views.json) före bildjämförelsen.
