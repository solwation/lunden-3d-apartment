# Kafébordet utanför köksfönstret i L1007

[Ärende #3412](https://github.com/solwation/lunden-3d-apartment/issues/3412) gäller Unreal.
Webben hade redan bordet och stolarna. Före rättningen slutade lägenhetens
exportzon vid fasaden. Entrén tog bara emot gatan, marken och basketlinjerna.
Spelaren kunde gå genom platsen med **Möbler och prylar** på.

![Entrén i Windows före ändringen](before.png)

| Möbler och prylar | Webb | Windows, Unreal Editor |
| --- | --- | --- |
| På | ![På i webben](web-on.png) | ![På i Windows](on.png) |
| Av | ![Av i webben](web-off.png) | ![Av i Windows](off.png) |
| På igen | ![På igen i webben](web-restored.png) | ![På igen i Windows](restored.png) |

Kameran står vid x 385, y −235 cm och ser mot bordets mitt på 55 cm höjd.
Ögat är 162 cm över marken. Gångbanan i Windows ligger 0,85 cm över nollplanet.
Vertikal bildvinkel 72° på webben motsvarar horisontell bildvinkel 104,5° i 16∶9.

## Gång, sittplatser och bord

Varje gångprov börjar på y −190 cm med blicken rakt mot huset.
[Windows före](before.json) släpper W när spelaren kommit förbi y −36 cm.
Spelaren hann till −27,26, −27,33 respektive −27,46 cm.
[Webb](web.json) och [Windows efter](result.json) anger varje prov från vänster till höger.

| Stopp i cm längs y | Vänster stol, x 328 | Bord, x 385 | Höger stol, x 442 |
| --- | ---: | ---: | ---: |
| Webb, på | −73 | −85 | −73 |
| Windows, på | −73,12 | −85,14 | −73,13 |
| Webb, av | −22 | −22 | −22 |
| Windows, av | −27,23 | −27,21 | −27,24 |
| Webb, på igen | −73 | −85 | −73 |
| Windows, på igen | −73,12 | −85,13 | −73,14 |

I Windows hålls W i 1,8 sekunder efter ändringen. Stoppen vid möblerna skiljer
högst 1,4 mm från webben. När möblerna döljs passerar spelaren samtliga tre
framkanter. Vid fasaden kommer webbspelaren cirka 5 cm längre fram.
Möblerna står på samma ställen i bilderna. I Windows är metallen ljusare och
skuggan under gruppen svagare ([#3095](https://github.com/solwation/lunden-3d-apartment/issues/3095)). Fönstrets bakgrund skiljer sig också i bland
annat kylskåpets dekorationer ([#3096](https://github.com/solwation/lunden-3d-apartment/issues/3096)).

Båda stolarna prövas från y −130 cm med sikte på sitsen 45 cm över marken.
Samma punkt används för en upptagen stol. Spelaren sätter sig, tittar ut mot gatan
och reser sig. Ögonen hamnar i båda spelen på y −29 och höjd 117 cm,
rakt över respektive stols mittlinje. Dolda stolar ger inget svar på sikte
eller försök att sätta sig. [Vänster stol](chair-328.png) och [höger stol](chair-442.png).

Från x 385, y −140 cm riktas blicken mot bordets mitt på 71 cm höjd.
Fjärrkontrollen hamnar på x 385, y −35, höjd 71 cm i båda spelen. Windows
lyfter modellen 1 mm över ytan. När möblerna stängs av ger bordet (yta 1)
ingen träff. Köksbänken (yta 21) träffas fortfarande vid x 525, y 190, höjd
93 cm. Samma villkor gäller övriga lösa bord. Totalt följer 21 hårda och tre
mjuka ytor möbelvalet medan elva fasta ytor behålls.
[Placering](placed-on.png) och [ny placering efter påslag](placed-restored.png).

## Export och omprov

- Kör `tools/unreal-engine/export-world.mjs --zones l1007-entre` via
  `tools/browsertest.sh node` i två arbetskopior, på `81f50c80d` och efter ändringen.
  Ge dem var sin katalog med `--out`. Kör sedan
  `node tools/unreal-engine/tests/check-cafe-export.mjs FÖRE EFTER`.
  [Jämförelsen](geometry.json) verifierar de fyra tidigare modellernas transformeringar,
  attribut, index och material. Tre modeller tillkommer, en gång vardera.
  Bordets gångyta är 60 × 60 cm, stolarna 42 × 48 cm vardera.
- Kör full export med `BROWSERTEST_MEM=8G` och uppdatera
  `furniture-visibility.json` med `--furniture-only --out tools/unreal-engine`.
  Importera `l1007-entre` från den fulla exporten. Importören behöver även
  lägenhetens ljusdata. Använd projektets [byggordning](../../development/unreal.md#local-furniture-switch-3409).
- Kör `tools/browsertest.sh node tools/unreal-engine/tests/cafe-entrance.cjs KATALOG`
  för webben och `run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_aborg`
  med provskriptet i projektets `Content/Python`. På kartan före ändringen används även
  `-ExtraArgs "-LundenAborgBefore"`. Provet använder en tillfällig sparprofil.
  Resultatet finns i `Saved/Cafe3412`.
- Kör även `run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_furniture_visibility`
  för [omstart med sparat av och återställning i redigeringsläge](restart.json).
  Alla tre var dolda utan kollision vid omstart och återfick sitt ursprungliga
  tillstånd vid möblering. Provet hittade alla 271 rötter och alla 73 gånghinder.
  Ingen av de 2 751 kontrollerade aktörerna var fortfarande aktiv i avläget.
  Resultatet finns i `Saved/Furniture3409`.

## Kontroller och avgränsning

Proven kördes i en befintlig Windowsvärld med UE 5.8 och ny import av
`l1007-entre` på basen `81f50c80d`. Den fullständiga exporten krävde
6 619 MiB. Entréns GLB fick samma SHA-256 `ef18cc8d0780…` vid zonexport,
full export och zonexport efter justering av siktpunkterna. Importen gav 12 aktörer
och 16 resurser. Inga gemensamma material skrevs om. Kontrollen av basketplanen
(`court-markings.test.mjs`) hittade samtliga 272 trianglar för linjerna,
0,8 cm över asfalten. `ground.collision` är oförändrad.

- Alla 161 tidigare sittplatser behåller sina data. De två nya platserna
  får nummer 161 och 162 räknat från noll. Siktmålet ligger på sitsen
  och ögonen på 117 cm. Testvärlden fick de nya raderna från exporten och
  två extra värden för sittställningen i `restLegsUp`. Hela `spawn` i Windows
  matchade därefter en oberoende full export med den senaste asfalten
  (`be0771f5f` tillsammans med `ebea7411c`). De 32 hårda och tre
  mjuka placeringsytorna har samma index och mått som tidigare.
- Med kontrollflaggan `--check` godkändes importen, handen, menyn,
  spelaren, uppresningen och
  figurens 123 resurser efter `build_avatar_looks.py --choices-only`.
  Den tillfälliga omkompileringen av anropande Blueprint-grafer i byggsteget
  följdes av fristående kontroll i ny editor.
- 55 Node-prov, 38 lokala Linuxprov med testmotor, en importkontroll av
  byggskripten och tio prov av sparisolering godkändes.
  Linuxklienten och nyinstallerat paket har inte körts. Webbens lokala
  export varnade för ett saknat koreanskt typsnitt till affischerna.
  Entrén har inga affischer.
