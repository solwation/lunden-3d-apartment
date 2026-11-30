# Vintertegel med källstyrt omgivningsljus

Windows Unreal 5.8.4 körde det ordinarie `capture_lighting.py` med D3D12 SM6 i
en avskild arbetskopia. Kartans ljuskedja använder `BP_LundenSky` från
`10c50391` och tonemappern som verifierades tillsammans med den i #2388.
Den genererade kartan, exporten och övriga spelpaket kommer från samma
avskilda kartkopia. Den delade Windowsinstallationen användes enbart till den
dolda kommandletprocessen.

De låsta jämförelserna från #2398 återanvändes. Kameran är 640 × 360 med
ögonposition 230/1610/162 cm, yaw −82°, pitch 12° och horisontell vinkel
104,5048676°. Det var klart kl. 14 den 24 december respektive 21 juni 2026.
Vardagsrumslamporna var släckta. Den upprepade webbreferensen för juni var
byteidentisk. Decemberbilden skilde sig i filhash och gav samma avrundade
färg- och luminansvärden i båda låsta utsnitten. Den ursprungliga
referensen används i alla acceptansjämförelser.

| Ordinarie Windowsprov | Tegel R/B relativt webben | Karm R/B relativt webben |
| --- | ---: | ---: |
| December | **0,8659** | 1,0365 |
| Juni | 0,9116 | 0,9812 |

[Ordinarie utsnittskontroll](stock-crop-stats.json) använder projektets
`crop-stats.cjs`. Processen avslutades med 0 och alla 14 bilder sparades.
SHA-256 matchade för samtliga 5 536 skyddade filer före och efter, inklusive
kartpaket och export. `check-sun.mjs` gav 0,0000° i båda datumen och match
för alla sex RGB-kanaler från den verkliga Sun-komponenten.

I första vinterprovet gav hela kubkartan av 2,3055 gånger webbens R/B på
teglet och 1,5896 på karmen. Att stänga av den infångade SkyLight separat
ändrade färgkvoten på teglet med mindre än 0,001. Direkt solglans av gav
0,8926, medan plan tegelgrovhet gav 0,8974. Webbläsarens avstängda
tegelrelief ändrade vinterteglets R/B med mindre än 0,001. Webbläsarens
[Bildmetadata](browser-capture.json) visar en riktad sol, en separat fyllnad,
ett hemisfärljus och ett platt omgivningsljus. Tegelmaterialet hade ingen
miljökarta.

Ett andra Windowsprov gav tegel 1,0618 i december och 1,0290 i juni när
den inbyggda kubkartan stängdes av och källans diffusa Lambertbidrag
lades till på just tegelmaterialet. Direkt solljus och befintlig ytfärg
behölls. Karmen saknade då ersättningsljuset och överskred sitt band.
Ett separat nollprov för tegelmaterialets Fresnelreflektans klarade
december men överskred bandet i juni. Den andra körningen sparade 12
bilder och Windowsloggarna avslutades normalt. Yttre verktygsstatus var
143. Den behandlas därför som diagnostik. Alla paket matchade även efter
det provet.

De ordinarie vinterbilderna i första provet har det utfällda parasollet
som det frysta bildverktyget lämnar kvar. Det är dokumenterat i #2543.
Svalare palmblad, skuggmönstret och fogarnas utbredning följs i #2389,
#2423 och #2428. Dynorna följs i #2540.

![Ordinarie Windowsvy i december](winter-stock.png)

![Ordinarie Windowsvy i juni](summer-stock.png)

![December med hela kubkartan avstängd](winter-cubemap-off.png)

## Prov med bindning till rätt karmkomponenter

[Raycast i exporterad geometri](crop-geometry.json) hittade tegelmeshen i
alla 45 provstrålar och två karmmeshar i de 30 karmingångarna. Samma tre
materialbindningar [lästes tillbaka i Unreal](source-diffuse-bindings.json).
I denna körning ersattes kubkartan i provmaterialen med källans platta
omgivnings- och hemisfärljus. Omgivningsbidraget beräknades med samma
Lambertfunktion som #2424, basfärg och slutlig världsnormal samt
källexponeringen från exporten. Endast de tre identifierade bindningarna
fick ersättningsljus. De andra ytorna mörknar när kubkartan kopplas bort.

| Källans diffusa omgivningsljus | Tegel R/B relativt webben | Karm R/B relativt webben |
| --- | ---: | ---: |
| December | 1,0611 | 1,0803 |
| Juni | 1,0289 | 0,9934 |

Samtliga fyra utsnitt ligger i intervallet 0,90–1,10 i
[ordinarie färgmätning](source-diffuse-crop-stats.json). Windowsmotorn,
Windowskörhöljet och yttre kommandot gav 0. [Filkontrollen](postflight.json) bekräftar att samtliga 5 536 skyddade filer matchade även efter detta prov. Den tillfälliga anropningen
av det befintliga parasollmålet gav hopfällt, utfällt och åter hopfällt i
[säsongssekvensen](parasol-poses.json). Efter att kubkarta och bindningar
återställdes låg vinterteglet åter på cirka 0,866.

#2398 behöver det gemensamma omgivningsljusbytet i #2424 för att behålla
resultatet på en komplett belyst karta. Därefter kan samma fyra utsnitt
kontrolleras med ordinarie sparade tillgångar. Kandidatbilderna nedan är
avgränsad diagnostik. Arbetet gäller originalets Unreal-version.

![Ordinarie december med rätt parasolläge](winter-stock-folded.png)

![December med källans ljus på tegel och karm](winter-source-diffuse.png)

![Juni med källans ljus på tegel och karm](summer-source-diffuse.png)

![December med det ordinarie ljuset återställt](winter-stock-return.png)
