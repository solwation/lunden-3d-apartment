# Häckens färg och omgivningsljus i Windows

Provet använder de låsta kamerorna, utsnitten och kraven i
[originalkontraktet](../measurement-contract.json). Windows Unreal 5.8.4
körde stock D3D12 SM6 med Lumen från den avskilda kartkopia som verifierades i
#2398. Båda kamerorna var kl. 14 den 21 juni 2026, klart väder och släckta
brukarlampor. Första körningen avbröts på ett felaktigt Python-egenskapsnamn
efter ordinarie häckbilden. Den korrigerade körningen gav sju bilder och
slutkod 0 i motorn, det dolda Windowskörhöljet och det yttre kommandot.
SHA-256 matchade för alla 5 536 skyddade filer efter Windowsprovet.

| Låst häckutsnitt | R/B relativt webben | Mättnad relativt webben | Linjär luminans relativt webben |
| --- | ---: | ---: | ---: |
| Ordinarie Unreal | 0,530 | 0,684 | 1,127 |
| Ordinarie Unreal med webbens riktade fyllnad | 0,514 | 0,660 | 1,230 |
| Hela den inbyggda kubkartan av | 0,959 | 0,933 | 0,364 |
| Källans diffusa omgivningsljus | 0,952 | 0,980 | 0,862 |
| Källans diffusa ljus med riktad fyllnad | 0,840 | 0,934 | 0,954 |
| Återställd | 0,529 | 0,685 | 1,122 |

[Projektets ordinarie färgmätning](crop-stats.json) och de
[oavrundade beräkningarna](comparison.json) använder den frysta webbreferensen.
Entréskylten gav 1,231 gånger webbens luminans i den separata ordinarie
kontrollbilden, inom 0,8–1,25.

Det diffusa provet återanvände Lambertfunktionen i #2424 med källexponering
och det verkliga materialets basfärg och världsnormal. Femton aktiva
materialslotar bands till tillfälliga kopior av den riktiga importerade
materialkedjan. Solljusets färg, styrka och riktning behölls. Separat
fyllnad använde källans RGB och riktning samt 2,333 lux från den befintliga
omräkningen 20 Unreal-lux per 3 källenheter. Den ökade häckens luminans
men sänkte R/B till strax under gränsen. [Ljus- och materialavläsning](material-bindings.json).

Kontrollbilderna i webbläsaren började och slutade med byteidentisk häck.
Den tillfälligt tomma shaderhooken tog bort både häckens klungor och
stjälkar samt kopplad lampwash med släckta lampor. Häckens R/B steg cirka
1,1 % mot den körningens egen ordinarie PNG. Bumpen separat ändrade här
inte slutsatsen. Den lilla källskillnaden i samma webbläsarprov förklarar
ingen av den stora förändringen mellan ordinarie Unreal och källans
diffusa omgivningsljus. [Webbmetadata](browser-capture.json).

Vid granskning av hela bilden blir huset, träden och gårdens skuggor
för mörka när kubkartan stängs av och bara häcken får ersättningsljus.
Det behöver hanteras i ett gemensamt ljusbyte i #2424 innan #2411 kan
verifieras på en sparad och komplett belyst karta. Ogiltig
helbild är en begränsning i den riktade diagnostiken. Kvarstående skillnader
i tegel och gårdsvegetation följs också i #2428 och #2437. Förändringen
avser Unreal-originalet.

![Ordinarie Windowsbild](patio-stock.png)

![Källans diffusa omgivningsljus på häcken](patio-source-diffuse.png)

![Samma häckprov med källans riktade fyllnad](patio-source-diffuse-fill.png)

![Ordinarie entréskylt](entrance-a.png)
