# Elcentralen i L1007 (#2531)

EL/C-luckan öppnas med E. Ett nytt tryck mot säkringarna startar surr och flimmer. Efter 2,6 sekunder hörs en smäll, en gnista lyser upp hallen och lamporna slocknar. Håll E eller vänster musknapp mot säkringarna i sammanlagt 30 sekunder. Reparationen pausar när du tittar bort eller släpper knappen. En nyladdad karta börjar med ström.

## Webb, 30 november 2026

Det aktuella originalet från `f22011f8` kördes i Chromium vid kl. 22 med klart väder. Tangenttrycken för E gick genom spelets vanliga inmatning. Säkringarna startade flimret med E. Utslaget gav strömvärde 0, en gniststyrka på 0,954 och släckta dioder. Vid 3,0825 sekunders reparation frös framstegen när spelaren tittade bort. De stod kvar när knappen släpptes och återupptogs därefter. Vid full reparation och efter en ny kartladdning var strömvärdet 1.

- [Hall när luckan öppnats](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2531/web-powered.png)
- [Gnista vid avbrottet](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2531/web-spark.png)
- [Hall under avbrottet](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2531/web-outage.png)
- [Mätning i webbspelet](web-power.json)

## Windows, 30 november 2026

Unreal Engine 5.8.4, D3D12 och GeForce RTX 3080. Spelets ordinarie `L_Lunden` provades i en separat process efter den fulla importen av 14 zoner. Provet använder spelkontrollerns E och vänster musknapp. Bildfilerna kommer från spelkamerans position med Lumen, kl. 22. Kameran klipper bort spelarens närmaste delar enbart för de sparade bilderna.

| Steg | Mätning |
| --- | --- |
| Luckan stängd och sedan öppnad med E | Träffytan är aktiv först med luckan öppen. Säkringsreglagets träffyta ligger kvar efter trycket. |
| Flimmer och slutlig gnista | Flimmer syns i strömvärdet. Gnistan tänds efter 2,607 s. |
| Avbrott och nödljus | Hallampan går från 6,72 cd till 0 cd med brytaren kvar i på-läget. Dioderna slocknar. Trappan genom portikdörren går från 131,874 till 22,242 i bildens luminansvärde 0–255. |
| Släpp, sikta bort och fortsätt | Framsteget står kvar på 3,001 s. Musknappen fortsätter till 3,994 s och därefter hela vägen till återställning. |
| Återställd ström och omladdad karta | Dioderna och hallampan återgår, med lampan på 6,72 cd. Efter ett nytt avbrott börjar omladdad karta med strömvärde 1 och reparationsvärde 0. |

- [Öppen lucka](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2531/unreal-powered.png) · [Gnista](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2531/unreal-spark.png) · [Avbrott](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2531/unreal-outage.png) · [Reparation](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2531/unreal-repairing.png) · [Återställt](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2531/unreal-repaired.png)
- [Portik före avbrottet](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2531/unreal-stair-powered.png) · [Portik med nödljus](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2531/unreal-stair-outage.png) · [Pixelmätningar](unreal-stair-pixels.json)
- [Ljud från Unreal-mixern](unreal-fuse-audio.wav) · [Ljudmätning](unreal-audio.json). Den sparade stereofilen använder de två frontkanalerna med ursprunglig nivå. Surr och smäll följs av återställningsljudet.
- [Tillstånd i spelet](unreal-power.json) · [Automationsrapport](unreal-automation.json)

Testprocessen avslutades med kod 0. Automation redovisar ett godkänt prov utan testfel. WASAPI växlade till omsampling från 48 kHz till enheten på 96 kHz och en orelaterad kontroll av nätverksstatus fick timeout. Ljudfilerna kommer från motorns 48 kHz-mixer.

Tidigare körningar visade att ordinarie rumslampor hoppade över strömvärdet och att den första användningen flyttade säkringarnas träffyta. Den slutliga körningen provar båda korrigeringarna och kör bara elcentralstestet.

Den separata ljuskontrollen läste först fem föräldralösa materialuttryck utan parameterkollektion från det ombyggda uteplatsglasets tonemapper. Shaderkoden och de fem texturkopplingarna matchade redan exporten. Efter att tonemappern började använda den befintliga fullständiga grafrensningen godkände en ny Unreal-process den sparade materialgrafen och 28 ljusfunktioner för trapphusen. Nästa ordinarie import återanvände de sparade ljuspaketen.

Det breda interaktionstestet hittade först 313 aktörer där inventeringen förväntade 312. När exporten innehåller elcentralen verifierar testet nu även dess unika aktörstag. Omprovet godkände alla 313, med 629 publicerade tillståndshändelser och inga avvikelser. [Interaktionsrapport](unreal-interactions.json)
