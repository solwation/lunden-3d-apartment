# Uteplatsens direkta solskuggor i sparad Windows-karta

Unreal Engine 5.8.4, D3D12/SM6 och den sparade kartan från `33d1b7f0865af3f5e50fca901bdc12f2f1c61d05`. Webbens färska decemberbild kördes från `f338dae7828efa81cd058aa01932b029d9625419`. Juniprovet med parasollet fullt öppet är från `b9e0830c3f1e6ce2dd84e6481bbaa622b4bfba89`. En granskad diff mellan dem visar samma webbkod och bildresurser för vyn. Webben använder PCFSoft och en skuggkarta på 4 096 × 4 096. Den direkta solskuggans ljusbortfall mäts som medelvärdet av skillnaden i linjär luminans när samma sol tillfälligt slutar kasta skuggor.

Kameran står vid [230, 1610, 162] cm med yaw −82°, pitch 12° och horisontell bildvinkel 104,5048675537°. Klart väder, inga tända armaturer och kl. 14 lokal tid den 24 december och 21 juni 2026. Godkänd kvot mot webbens fasta mask ligger mellan 0,80 och 1,20 för vardera tegelutsnittet. De två utsnitten har 527 och 2 094 maskpixlar i december och 51 och 66 i juni. Decembermaskens tredje utsnitt på 46 pixlar finns som diagnostik. Helbilderna visar hela kameravyn. Webbens bild på 1 440 × 810 skalades proportionellt till 640 × 360 för monteringen.

| Tillfällig inställning i bildprovet | December ovanför dörr | December mellan dörrar | Juni ovanför dörr | Juni mellan dörrar |
| --- | ---: | ---: | ---: | ---: |
| Virtuell skuggkarta, uppvärmd | 0,734 | 1,058 | 2,915 | 1,883 |
| Virtuell skuggkarta med cache av efter första vyn | 0,734 | 1,058 | 2,915 | 1,883 |
| Virtuell skuggkarta med LOD-bias −3 | 0,721 | 1,057 | 2,908 | 1,809 |
| Virtuell skuggkarta med LOD-bias 0 | 0,660 | 1,034 | 2,111 | 1,855 |
| Virtuell skuggkarta med LOD-bias 2 | 0,332 | 0,844 | 0,419 | 0,858 |
| Virtuell skuggkarta med dither 8 | 0,605 | 1,015 | 1,970 | 1,545 |
| Virtuell skuggkarta med solens skivvinkel 0° | 0,950 | 1,095 | 2,851 | 1,891 |
| Virtuell skuggkarta, LOD-bias 1,2, dither 0 och solens skivvinkel 0° | 1,005 | 1,028 | 1,502 | 1,495 |
| Virtuell skuggkarta, LOD-bias 1,2, dither 1,25 och solens skivvinkel 0° | 0,805 | 0,967 | 0,984 | 1,314 |
| Virtuell skuggkarta, LOD-bias 1,2, dither 1,75 och solens skivvinkel 0° | 0,722 | 0,929 | 0,847 | 1,195 |
| Kaskadskuggkarta, sparad inställning | 0,915 | 1,112 | 0,435 | 1,615 |
| Kaskadskuggkarta, 4 096 och första kaskaden ca 4 m | 1,006 | 1,134 | 1,492 | 1,829 |
| Kaskadskuggkarta, 4 096 och första kaskaden ca 8 m | 0,835 | 1,083 | 0,100 | 1,437 |

De första virtuella skuggorna gav ett reproducerbart annat utfall än uppföljningsbilderna. December först gav 1,086/1,092 och juni först gav 3,276/2,012. Båda första bilderna gav samma kvot efter 24 och 192 bildfångster. När juni kördes före december blev december 0,734/1,058, samma som efter återställning. Att slå av cachen efter den första bilden gav samma pixlar som standarden efter återställning. Den observationen avgränsar provet till vad som faktiskt hände efter att första vyn hade renderats.

Skillnaden finns både i skuggans utbredning och i den oskuggade tegelytans ljusnivå. I den oskuggade Windowsbilden var förhållandet till webbens ljus 1,23/1,16 i december och 1,34/1,24 i juni. För det övre juniutsnittet påvisar virtuella kartor 105 pixlar med minst 0,005 i absolut och 5 % i relativ ljusförlust i hela det definierade området. Motsvarande webbantal är 37 och 31 pixlar sammanfaller. Kaskadskuggkartorna ger 360 pixlar som uppfyller trösklarna och 18 sammanfaller med webben.

Det ordinarie bildfångststeget använder tillfälligt de konventionella mesharnas geometri. Renderprofilen återställs och kartan sparas aldrig. Decemberdelprovet avbröts när Unreal vägrade ett felaktigt namn på dither-reglaget. De redovisade decembermätningarna använder reglage med verifierad återläsning. Serien på 35 vyer använde därefter det riktningsspecifika reglaget med faktiskt standardvärde 2 och landade med nollkoder. 5 551 sparade filer har identiska SHA-256 och 259 författade paket behåller sina exakta Git LFS-byte och sin skrivskyddsstatus.

Det separata spellägesprovet laddade samma karta med Nanite och virtuella skuggor valda. Den första dolda körningen fick kamerahanterarens position [0, 0, 0] trots begärd uteplatskamera. Vid omprov utan startmenyn stod spellägets klocka kvar på 0 medan testets editorbilder fortsatte. De två försöken gav därför inga jämförbara bilder från spelets bildruta. Fasaderna med Nanite kvar i vanlig bildfångst följs i [#2547](https://github.com/solwation/lunden-3d-apartment/issues/2547).

Dither 1,25 gav godkänt i båda decemberutsnitten och ovanför dörren i juni, där det nedre juniutsnittet fortfarande låg 31,4 % över webben. Dither 1,75 klarade juni, med 27,8 % för svag skugga ovanför dörren i december. Nästa mätning behöver en spelbild med korrekt Nanite-fasad i båda årstiderna. Det arbetet hör till [#2547](https://github.com/solwation/lunden-3d-apartment/issues/2547). [#2423](https://github.com/solwation/lunden-3d-apartment/issues/2423) har kvar kontrastmålet.
