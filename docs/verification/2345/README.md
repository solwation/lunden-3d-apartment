# Gräsänder vid Höje å i Windows

Fyra gräsänder använder webbens könsspecifika färger, skelett och klipp för vila, gång och simning. Två honor och två hanar behåller de par som webbens `DuckFlock` skapar. Unreal spelar upp samplad rörelse från `DuckFlock` och webbens renderade terränghöjd. Ändpunkterna förbinds med en vändning och färd tillbaka längs samma sträcka. Flocken finns i den befintliga genererade nivån för ådalens markkollision och laddas i den ordinarie spelkartan.

## Windowsprov

Play-in-Editor kördes i `L_Lunden` med Unreal Engine 5.8.4 och `-RenderOffscreen -D3D12 -nosound`. En isolerad testsparning användes. Provet kontrollerade att alla fyra änder laddades, att varje par och dräkt stämde samt att den nativa rörelsen och animationen fortsatte. En hona gick 34,20 cm i första mätintervallet och simmade 44,64 cm i det andra. Animationsklippen var i rörelse under båda intervallen. Skelettets riktning från stjärt till huvud följde färdriktningen med skalärprodukten 1,000. Den simmande modellens rot låg 12,57 cm under det provtagna vattenplanet, inom 0,57 cm från det nominella djupet vid provpunkten. [Mätvärden och kameralägen](native-play.json).

## Bilder från samma möte

Alla bilder är 960 × 600 pixlar från den 15 juni kl. 13.00. Webbprovet placerade originalappens hona på samma punkt med samma kamera och fas från det nativa gång- eller simklippet. Övriga fåglar kan ha annan fas. I Windowsbilden av strandgången syns spelarens avatar bakom andparet och skymmer en del av hanen. [Webbprovets kameralägen](web-pair.json).

| | Webb | Windows |
|---|---|---|
| Strandgång | ![En gräsandshona går på stranden i webbversionen](mallard-waddle-web.png) | ![En gräsandshona går på stranden i Windows](mallard-waddle-unreal.png) |
| Simning | ![En gräsandshona simmar i webbversionen](mallard-swim-web.png) | ![En gräsandshona simmar i Windows](mallard-swim-unreal.png) |

I samma provruta för honans orange näbb överlappade de färgmarkerade pixlarna med 87,5 % vid strandgång och 76,3 % vid simning, mätt som snittet delat med unionen av pixlarna. Webbens gräs har mer mättad grön färg, och lövskuggorna och vattenreflexerna framträder tydligare i webbilderna.

## Import och kontroll av befintligt innehåll

`check-export.mjs` accepterade exporten från `13552c227ed0719c2c7ba6328d1519973b7c5d16` med 4 filer, 690 ID:n och 357 källor. `omgivning.glb` har samma SHA-256 `9d0deb4a7a336181c412ddeeb1622ebf640abe992436a879f703446e03fd998b` som i de officiella exporterna för `66d60ca9` och `a5980d93`. Båda nya riggarna har 14 ben, tre klipp och exakt samma positioner, normaler, vertexfärger, hudvikter, benindex och trianglar som den respektive webbmodellen.

Den privata testkopian kombinerade hela den officiella `a5980d93`-scenen med de två nya GLB-filerna och `site.riverDucks` från den avgränsade exporten. `import_world.py --zones omgivning` och en separat `--check` accepterade de 193 befintliga omgivningspaketen samt åtta nya paket per dräkt. Releaseverktygets ordinarie zonkontroll läste och verifierade samma 209 filer utifrån den officiella helscenens materialprofiler. `build_site.py` byggde och stämplade kollisionsnivån med flocken. `compose_world.py --check` bekräftade den ordinarie kartans komposition. Samtliga 286 handbyggda paket, inklusive `L_Lunden.umap`, behöll sina ursprungliga SHA-256-hashar. Hela releasebygget använder en full export och ordinarie synk.

Webbens befintliga prov för ankrörelse, räckvidd och rigg gav 8 godkända test. Matning, nattbeteende, fler rörelser, spår i vattnet, återanslutning och övrigt smådjursliv följs upp i [#2345](https://github.com/solwation/lunden-3d-apartment/issues/2345).
