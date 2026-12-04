# Fryslappens ändringshistorik i L1007

Sikta på lappen med den röda magneten på frysen och tryck **E**. Läs och rulla med mushjul, pil upp/ned, W/S eller Page Up/Page Down. **Stäng** och **Escape** återger spelstyrningen. Första gången får man den läsbara historiken. En rad som har publicerats sedan tidigare besök får **Nytt** under det besöket. Startappen använder senast hämtade historik vid offline-start. Utan en sådan kopia läser spelet den installerade historiken.

## Underlag

Den officiella originalexporten från `8f711e65a2451e13217dbbf706b255661ef3d318` användes för ordinarie import och separat omöppning av L1007 i UE 5.8.4 CL 58902052. Samtliga 23 GLB-filer var byteidentiska med originalartefakten. L1007:s GLB hade SHA-256 `93dcdc89276bc3502fcc459651b83b06935ca126cd3069ad6a16bfd00b45d478`. Importen sparade 2604 filer och kontrollerade 2661 aktörer och 54 kollisionsboxar. Alla 295 versionshanterade paket hade samma publicerade SHA-256 före och efter den riktade byggkedjan.

Den efterföljande privata ombyggnaden av den ordinarie interaktionsnivån läste bara ett schema-validerat tillägg från produktionsexportören. Lappankaret är `[438, 484.24, 142]` cm och bredden 16 cm. Dörrar, gardiner, skåpsljus, matta, altanglas, kaffe, TV och ficklampa följde de ordinarie byggstegen. Omöppningen kontrollerade samma alltid laddade nivå samt de hårda paketeringsreferenserna hela vägen från nivån till lappens Widget och strängtabell. [Unreal-exporten vid revisionen](https://github.com/solwation/lunden-3d-apartment/actions/runs/47367573702)

Webbens riktiga publicerade data hade 1 830 rader med exakt samma ID, text, datum, grupper och ärenden som revisionen samt webbens publiceringsstämplar. Datafilens SHA-256 är `c7772b8d96ba845cb804b8e43bbca2327585ee7b603baf3ddbab299c0e297376`. Riktig .NET-startappskod läste samma data via lokal HTTP-fixture och producerade två CSV-filer från tre profilerade besök. Webbens vanliga sortering, gruppering och markering jämfördes för samtliga 300 visade rader. Följande besök visade `Nytt` för den nytillkomna ficklampsraden och den efterföljande offlinestarten markerade den som läst. Fyra separata .NET-prov kontrollerade bland annat en sen publicering och en gruppreferens efter råindex 200 samt att en svensk UTF-8-källa nära 1 MiB kan läsas från dess större serialiserade cache.

## Windowsprovet

Det ljudlösa dolda D3D12-provet på ordinarie `L_Lunden` använde produktgrafen i `a3eb6640` och proverna i `4a3135ef`. Stock Visibility träffade den fysiska lappen. Vanlig E öppnade den installerade historiken och de tre första raderna matchade källan. Den publicerade CSV:n blev tillgänglig medan lappen var öppen och uppdaterade den med `Nytt`. Rullningen fungerade och den ordinarie Stäng-knappen återgav input. W flyttade spelaren 18,217 cm före en ny vanlig E som öppnade samma historik och behöll `Nytt` under besöket. Efter PIE-återstart visade samma lapp cachen med `Senast hämtade ändringar` och den lästa raden utan märkning. W flyttade sedan spelaren 13,510 cm. Automation och editor avslutade med kod 0. Den enda automationsvarningen var att editorns orelaterade bakgrundsanrop `generate_204` tog över tre sekunder. [Spelresultat](result.json)

Den fysiska spelbilden använder `HighResShot`. Panelbilderna använder stock `shot showui`, visar ramarna från den dolda editorn och återges som orörda 1280 × 720-original. Alla fyra bilder passerade kontroll av PNG-CRC och dekomprimerade bilddata. [Bildhashar och dimensioner](images.json)

![Fryslappen med röd magnet i vanliga L1007](freezer-note.png)

| Installerad historik | Publicerad ändring med Nytt | Offlineåterbesök |
| --- | --- | --- |
| ![Installerad historik utan nedladdad fil](installed-offline.png) | ![Ny publicerad ficklampsrad är märkt Nytt](published-new.png) | ![Samma lästa ficklampsrad från offlinecache](offline-repeat.png) |

## Paketering

Det här verifierar fryslappen före paketering med separata kvitton från startappen och det ordinarie spelet. Den publicerade startappen 0.2.2 byggdes från `a5980d93` före `-LundenNewsBridge`. Ett nytt spelbygge med lappen kan ändå visa den installerade historiken när det startas med 0.2.2 eller direkt. Levande historik, markeringen Nytt och cache från tidigare hämtningar använder den nya signerade startappen. Den hittills publicerade spelversionen 0.2.14 föregår fryslappens implementation. [Signerad startapp 0.2.2](https://github.com/solwation/lunden-3d-apartment/actions/runs/47324325128)

Vid nästa samlade Windows-utgivning ska den skyddade [bygg- och signeringskedjan](../../../.github/workflows/release.yml) köras från en ny startappstagg som innehåller denna skiva. Nästa lediga tagg vid kontrollen var `v0.2.3`. Artefakten `signed-launcher-v0.2.3-<försök>` ska i så fall innehålla `Lunden.exe`, den identiska installeraren `Kv-Lunden-Unreal-L1007-Setup-0.2.3-win-x64.exe`, `SHA256SUMS` och `launcher-build.json`. För automatisk övergång från 0.2.2 måste de nya Windows-manifesten kräva den färdiga signerade versionen i `app.minLauncher` och referera dess verifierade bytes. Kör samma spelväg från testkanalen, sedan stabil kanal, före promotion. [Ordinarie manifest- och kontrollsteg](../../../tools/unreal-engine/manifests.md)

Aktuella ärendelappar, välkomst- och hjälpinformation samt eventuell placering på en animerad fryslucka återstår i [#2361](https://github.com/solwation/lunden-3d-apartment/issues/2361).
