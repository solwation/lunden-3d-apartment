# Sol, måne och dalgångsdimma i Unreal

Kameran står öster om START på samma plats som i [webbprovet för #2772](../2772/README.md), med ögat 1,62 m över gatan. Bilderna kommer från spelvyn i `L_Lunden` på Windows, Unreal Engine 5.8.4. Varje originalbild är 1 014 × 550 pixlar. Bildparen visar hela rutan.

![Samma gata före och efter, klar junidag och tät dimma](street.jpg)

Vid kl. 14 den 21 juni var molnigheten 0 i klarväder och 0,6 i tät dimma. På asfalten nära kameran sjönk medelljuset i dimma från 118,34 till 99,81 på skalan 0–255. I klart väder gav båda körningarna 126,54. Mätningen använder samma 9 120 pixlar i de fyra originalbilderna, från 42 till 57 procent av bildens bredd och från 84 till 95 procent av dess höjd. RGB-kanalerna i den sparade bilden viktades med 0,2126, 0,7152 och 0,0722.

## Huvudljuset

I det tidigare paketet hade den fysiska solen, atmosfärens sol, månen och det spekulära fyllnadsljuset alla prioritet 0. Mitt på dagen hade båda solarna 20 lux, i dimman 8,232 lux. UE väljer en riktad ljuskälla för bland annat framåtrenderade genomskinliga ytor, vatten och volymdimma.

Det nya paketet gav den skuggkastande solen högst prioritet i samtliga daglägen. På natten fick den skuggkastande månen högst prioritet, även när dess styrka var 0. Den 30 juni kl. 01 gav den 1,538 lux. När provet växlade tillbaka till dag tog solen över igen. [Före](before.json) och [efter](after.json).

Den orange varningstexten finns i UE-editorns renderingsmodul. I motorkällan `LightGridInjection.cpp` ligger själva meddelandet under `WITH_EDITOR`. En sökning på den första meningen i ASCII och UTF-16LE träffade `UnrealEditor-Renderer.dll` och gav noll träffar i den installerade stabila versionens `UnrealGame-Win64-Shipping.exe` (0.2.30, innehåll 32). Spelprovet av den nya Blueprint-filen gjordes i editorns spelvärld.

## Dimhöjd

Trösklarna kommer från webbens `VALLEY_MIST.fog.near`, `SKYLAYER.top` och `SKYLAYER.fade`. På marken får den täta dimman börja 6 m från ögat. Vid hög flygning tonar dimmans extra täthet och färg ut. Samma vädervärde ligger kvar när kameran återvänder till marken.

| Kamerahöjd | Vädrets Mist | Dimmans start | Uppmätt täthet |
| --- | ---: | ---: | ---: |
| 1,62 m | 1 | 600 cm | 0,2000 |
| 190 m | 1 | 600 cm | 0,2000 |
| 205 m | 1 | 300 cm | 0,0626 |
| 220 m | 1 | 0 cm | 0,0196 |

![Tät dimma vid gatan och över molndäcket samt två nätter med olika månhöjd](height-night.jpg)

För att upprepa spelprovet, kopiera `tools/unreal-engine/tests/test_forward_lighting.py` till projektets `Content/Python` och kör `run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_forward_lighting`. Flaggan `-ExtraArgs -LundenLightBaseline` registrerar den äldre himlens ljus utan att kräva en ensam vinnare. Värden och originalbilder sparas under `Saved/ForwardLighting3095`.

## Återstående arbete

Den höga kamerans del av #2772 är verifierad. Dimslöjorna längs Höje å och den simulerade kalendern för markens vätehistorik återstår i samma checklistpunkt. #2770 om vardagsrummets runda spegel har redan ett [bildbevis från #2904](../2904/round.jpg). #2536 om pixelstrukturen i spegelbilder kräver en egen jämförelse.
