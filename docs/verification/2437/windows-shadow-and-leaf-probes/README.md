# Entrégräsets solskugga och gårdens trädkronor i Windows

Provet använder den sparade kartan i `a0264445` och de låsta kamerorna för entré A och gården vid klart väder den 21 juni 2026 kl. 14.00. Bilderna är från UE 5.8.4, D3D12/SM6, med virtuella skuggkartor och provverktygets ordinarie konventionella mesh-LOD:er. Baslinjerna matchar [de redan publicerade helbilderna](https://github.com/solwation/lunden-3d-apartment/tree/84da338a3e5d525300e4750a38647a24500c39fe/docs/verification/2428/windows-saved-material) byte för byte. [Låst gräsutsnitt](../contract.json), [låsta kronutsnitt](../crown-contract.json) och [avläsningar och mätningar](measurements.json).

| Provläge | Entrégräs R/G/B mot webben | Kronmättnad vänster/mitten/höger mot webben |
| --- | --- | --- |
| Ordinarie karta | 0,5855 / 0,7318 / 0,5207 | 1,2260 / 1,1362 / 1,3216 |
| Fyra byggnadsskuggor tillfälligt av | **1,0553 / 1,0724 / 1,0565** | 1,2181 / 1,1355 / 1,3223 |
| Bladens baksidor med webbens radialnormal | — | 1,2072 / 1,0758 / 1,2390 |
| Återställd karta | 0,5855 / 0,7318 / 0,5207 | 1,2229 / 1,1355 / 1,3223 |
| Gränser | 0,90–1,10 | 0,85–1,15 |

De fyra delarna från #2438 hittades via den sparade exportens `unrealArchitectureShadow` och `castShadow`. Provet sänkte enbart deras `Cast Shadow` från på till av och återställde sedan värdena. Solen behöll 20 lux vid båda lägen. Övriga komponenters skuggflaggor verifierades före och efter. Bänkens och pollarens egna skuggor syns även när byggnadsskuggan är av. Entrébilden blev pixelidentisk när flaggorna återställdes. Gårdsbilden varierade mellan bild 24 och 120 efter ändringen. Variationen vid återställda flaggor var störst i vänster kronas mättnad, cirka 0,0031 i kvoten.

Bladprovet använde webbens regel att baksidan behåller framsidans radialnormal på det laddade `M_LundenFoliage`. Kompileringen och återkopplingen av normalingången kontrollerades. Vänster och höger krona ligger fortfarande utanför intervallet. Båda proven kördes endast i minnet. Motorn, körskriptet och yttre processen avslutade 0/0/0 för båda, 5 551 paket och exportindata var byteidentiska och 259 författade paket var oförändrade och skrivskyddade.

Entrégräsets grundfärgsprov gav ungefär 85,49/133,68/58,74 sRGB i Unreal mot 87,49/135,57/60,24 på webben. Med ordinarie byggnadsskugga hade den låsta gräsrutan samma RGB-värden innan och efter att solen släcktes separat. [Grundfärg och solprov från #2428](https://github.com/solwation/lunden-3d-apartment/blob/84da338a3e5d525300e4750a38647a24500c39fe/docs/verification/2428/windows-saved-material/diagnostics.md).

#2437 är öppet. Den avsiktliga byggnadsskuggan från #2438 finns kvar. Proven levererar mätningar och bilder för det fortsatta arbetet.

![Entré A med webbens skuggkastare i Windowsprovet](entrance-a-web-casters.png)

![Gården med webbens skuggkastare i Windowsprovet](courtyard-web-casters.png)

![Gården med webbens normalregel på bladens baksidor i Windowsprovet](courtyard-front-normal.png)
