# Kottelampans färg mellan Windowsstarter (#2591)

OLW-B-W11, RTX 3080, signerade Shippingklienter från de publicerade manifesten: 0.2.14 (innehåll 16, källa
`a5980d93`, före #2482) och 0.2.15 (innehåll 17, källa `a417cd3d`, med #2482:s `c046daf2`). Alla filer
kontrollerades mot manifestets SHA-256. Varje start körde på ett eget privat Win32-skrivbord (`GameShot.cs`, `run.sh`)
med `-LundenNoStartMenu -NoSound -windowed -ResX=1280 -ResY=720`, egen tom `-UserDir`, en sparfil med platsen
`[250, 820, 95,85]` cm och blicken yaw 97°, pitch −4° (samma vy som #2482), och grafiknivån som `sg.*` = 0, 2 eller 3
i `GameUserSettings.ini`. Fönstret fångades efter 35 s. Dag och kväll sattes med världsklockans ankarfil
(`-LundenPlayersBridge`, pausad tid 21 juni kl. 14 respektive 22); 0.2.14 saknar den klockan, så den kördes bara i
verklig tid (natt 01.10). Utsnittet är lampans ruta `(250,235)–(420,375)` i fönsterbilden.

## Orsak

Webben ritar samma bladgeometri två gånger: koppar på utsidan (`FrontSide`) och vit insida (`BackSide`,
`src/lights.js#silviaPendant`). glTF har ingen BackSide, så före #2482 exporterades insidan med samma vindning på
exakt samma ytor. Två lika djupa ytor tävlade om varje pixel. Med D3D12 (Nanite) avgjordes det av ritordningen, som
skiftar mellan starter: ibland vann den vita insidan, ibland kopparn. D3D11 ritar meshens reservgeometri i fast
ordning och blev alltid brun. Grafiknivån påverkade inte utfallet. #2482 (`c046daf2`) vände insidans trianglar och
normaler i exporten (`silviaBackFaces`), så insidan syns bara inifrån skärmen. Ingen ny ändring behövdes här.

## Resultat

Start a mot start b, samma version, nivå och RHI (andel pixlar med skillnad > 24/255, medelabsolut skillnad):

| Version, tid | D3D11 nivå 0/2/3 | D3D12 nivå 0/2/3 |
| --- | --- | --- |
| 0.2.14, natt | 0 % / 0 % / 0 % (0,49 / 0,39 / 0,45) | **0,36 % / 0,35 % / 0,23 % (3,97 / 3,66 / 2,20)** |
| 0.2.15, natt | 0 % / 0 % / 0 % (0,62 / 0,58 / 0,51) | 0 % / 0 % / 0 % (0,59 / 0,60 / 0,56) |
| 0.2.15, kl. 14 | 0,05 % / 0,01 % / 0 % (1,20 / 1,19 / 0,82) | 0,05 % / 0,03 % / 0,03 % (1,34 / 1,16 / 0,96) |

I 0.2.14 med D3D12 blev bladen grå-vita i fyra av sex starter och bruna i två; D3D11 var alltid brunt. I 0.2.15 var
lampan kopparfärgad i alla 28 starter (natt, dag och kväll, båda RHI och alla tre nivåer).

Mot webbens låsta dagbild från #2482 (`web-living-room-day.jpg`, samma vy och klockslag) gav kopparpixlarnas linjära
luminans 0,99–1,04 av webbens på nivå 0 och 2 och 0,90–0,96 på nivå 3. Skillnaden mellan nivåerna är densamma i
båda starterna och följer nivåns skuggor, inte någon färgväxling. Kvällsbilderna är inte jämförbara med webbens tända
kvällsbild, eftersom ingen lampa tändes i provet.

![Före: 0.2.14, natt](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/40ee9466e2e07eb173b06a0325d85dee03b4d9d3/docs/verification/2591/before/night-0.2.14-starts.jpg)

![Efter: 0.2.15, natt](night-0.2.15-starts.jpg)

![Efter: 0.2.15, kl. 14](day-0.2.15-starts.jpg)

![Webben och Unreal kl. 14](web-vs-unreal-day.jpg)

![Lampan, webben och Unreal kl. 14](web-vs-unreal-lamp-day.png)

[Startprov](GameShot.cs) · [Körskript](run.sh) · [Jämförelse mellan starter](ab.py) · [Jämförelse med webben](webcmp.py)

## Samma fel på annat ställe

Kökets tre kopparpendlar (`src/lights.js#copperPendants`, `kopparlamporna`) ritar också insidan som en kopia av
kopparskalet med `BackSide`. Exporten vänder bara Silvias insida, så samma krock finns där. Det stämmer med de vita
prickarna i #2758.
