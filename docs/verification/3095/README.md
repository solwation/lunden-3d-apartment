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

## Hajens kölvatten vid Höje å

Vi låste hajen i dess simläge den 31 maj 2027 och ändrade bara himlens klockslag och materialet på det V-formade kölvattnet. Klockan 03.17 var dagsljusvärdet 0. Den nya opaciteten var då 0,15, samma nattvärde som för fiskarnas ringar. Dämpningen av själva V-formen är ett avsiktligt avsteg från webben för att undvika självlysande skum på mörkt vatten.

| Före 03.17 | Efter 03.17 |
|---|---|
| ![Tidigare nattljus](night-before.png) | ![Dämpat nattljus](night-after.png) |

Vi jämförde båda med [samma ögonblick utan kölvatten](night-hidden.png). I de 2 420 pixlar där den gamla V-formen höjde bildens ljusvärde med mer än 10 steg var den genomsnittliga ökningen 56,10 steg före och 9,76 efter. Här används samma RGB-vikter och 0–255-skala som i gatuprovet.

[Klockan 12 syns kölvattnet](day-after.png) vid fullt dagsljus, med beräknad opacitet 1. Den äldre V-formen syntes inte vid det första materialbytet i middagsprovet, så det går inte att jämföra dagsbildernas ljusstyrka. [Kamerans läge, uppmätt dagsljus och beräknad opacitet](wake.json).

För att upprepa provet, spara det gamla materialet som en kopia i `/Game/Lunden/Generated/Verification3095/M_WakeBefore` före import av `river-fish`. Kör zonens `--check` i en ny editorprocess och lägg `tools/unreal-engine/tests/test_river_wake_light.py` i projektets `Content/Python`. Kör `run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_river_wake_light -ExtraArgs -LundenWakeBefore`. Kontrollera visuellt att V-formen syns i de referensbilder som används. Bilder och värden hamnar i `Saved/RiverWake3095`. Testet passerade med två varningar om nätverkstimeout. Den separata importkontrollen bekräftade att materialet läser dagsljus från vädersystemet.

## Hisslamporna

Hus L och hus A provades med de låsta kamerorna från [#2597](../2597/views.json), klockan 14. Webbläsaren körde `capture-web.cjs` och den vanliga Unreal-kartan körde `test_lift_panels` med grafik. Den 28 december 15.17 UTC var den senaste fulla importen klar. En separat editorprocess läste sedan PowerCut 0,0232 ur båda materialpaketen. Alla sex spelvyer passerade. Vid strömavbrottet stod hissarna stilla vid planet och indikatorerna slocknade.

Vi mätte samma rektangel inne på taklampan i de ursprungliga bilderna på 1280 × 720, x 666–689 och y 268–281. Medelvärdet av den visade RGB-bildens Rec.709-luminans (0–255) var 25,57 på webben och 23,93 i Unreal för hus L. För hus A var värdena 23,64 och 23,93. Kvoterna 0,936 och 1,012 ligger inom #2777:s intervall 0,90–1,10. [Bildpar](lifts.jpg) · [Mätvärden](lift-tones.json)

## Speglarnas skärpa och bildkostnad

[#3137:s före- och efterbilder](../3137/README.md) visar skärpeskillnaden från samma kameraposition. Vi provade också den aktuella hallspegeln NISSEDAL och runda LINDBYN på en meters avstånd, grafikläge Medel och spelvy 1014 × 550. Båda använde hela vyn och återgick till 1014 × 550 när provet tillfälligt satte bilden till 64 × 64.

I en profilerad bildruta för varje synlig spegel tog grafikpasset 10,08 ms för NISSEDAL och 6,12 ms för LINDBYN. Vi vände sedan spelkameran 180 grader och lät spegelkontrollern fortsätta köra. Båda gångerna var spegelvalet −1 vid mätningens början och slut, och det profilerade grafikpasset saknades. Bildkostnaderna är stickprov i PIE. [Bilder](mirrors.jpg) · [Kamera och bildfrekvens](mirror-views.json) · [GPU-profiler](mirror-gpu.json)

## Återstående arbete

Den höga kamerans del av #2772 är verifierad. Dimslöjorna längs Höje å och den simulerade kalendern för markens vätehistorik återstår i samma checklistpunkt. #2770 om vardagsrummets runda spegel har redan ett [bildbevis från #2904](../2904/round.jpg).
