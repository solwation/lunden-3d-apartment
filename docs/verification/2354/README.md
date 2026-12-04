# Vardagsrummets TV i Unreal

Sikta på TV:n i L1007 och tryck **E** för att slå på eller av den. Med TV:n på och skärmen i blickfånget växlar mushjulet mellan **färgvirvlar** och **rymdresa**. Pausmenyn äger hjulet när den är öppen. Om en plats i inventariet är fylld behåller inventariet hjulet även när spelarens aktiva plats är tom.

TV:n använder det importerade 121,8 × 70,3 cm stora bildplanet på materialplats 0. Avstängt läge återställer exakt samma matta standby-material som patio-byggaren sparade. De två lokala, tysta programmen bygger vidare på webbens färgvirvlar och rymdresa med samma kanalindex och bildkadens på 12 bilder per sekund. Rymdresans stjärnor har samma radiella rörelse med en GPU-anpassad stjärnfördelning. [Webbens program](../../../src/screens.js) · [Unreal-byggaren](../../../tools/unreal-engine/python/build_lounge_tv.py)

## Verifiering

Källrevisionen `9ec76c46` kördes med Unreal 5.8.4 CL 58902052 på Windows. Den isolerade Windowskopian använde den officiella exporten från `c00bbabf`. Exportkontrollen verifierade 22 filer, 10 042 unika ID:n och 363 källor mot TV-kandidaten. Det ordinarie TV-bygget och en separat nyöppning kontrollerade skärmens bindningar, det sparade Nanite-stödet och kartans hårda paketeringsberoenden. Den ordinarie kompositionskontrollen verifierade 19 strömmade nivåer på `L_Lunden`. [Pakethashar](packages.json)

Dold och tyst D3D12 på `L_Lunden` med en isolerad syntetisk profil gav 15 godkända spelkontroller. E hölls nere över 25 bildrutor och bytte läge en gång. Ett nytt E efter släpp återställde standby-materialet. Båda hjulriktningarna gick runt programmen. Hjul utanför skärmen och i den riktiga pausmenyn lämnade den valda kanalen orörd. Testet tog upp en riktig frukt med E, valde en tom plats med F2 och bekräftade att hjulet tog fram frukten via inventariet medan TV:ns kanal stod kvar. Automation passerade med en orelaterad HTTP-timeout för `generate_204` och noll testfel. [Spelresultat](result.json)

Fem originalbilder togs med samma kamera i dagsljus. Inuti den fasta skärmytan ändrades 100 % av pixlarna vid start, 70,2 % mellan bildrutorna i färgvirvlar och 98,7 % vid byte till rymdresa vid trösklarna i bildkontrollen. Vid återställning till standby låg alla pixlar inom tröskeln på 20 RGB-steg från den första standbybilden. Alla bildfiler är 960 × 600 och samtliga PNG-delars CRC stämmer. [Pixelmätning](screen-pixels.json) · [Bildhashar och CRC](images.json)

![TV:n i standby](standby.png)
![Färgvirvlar på TV:n](fargvirvlar.png)
![Färgvirvlar vid en senare bildruta](fargvirvlar-later.png)
![Rymdresa på TV:n](rymdresa.png)
![TV:n tillbaka i standby](standby-restored.png)

## Fortsättning i originalprojektet

- Hemmets övriga TV-apparater och kanaler, fjärrkontroll, brus, Ambilight och filmväljare återstår. [TV-modellen och fjärrkontrollen](../../../src/tvmedia.js)
- Webbens Worker-kontrakt för av/på och kanal i rum `lounge` passerade 11/11 lokala tester. Det delade läget mellan en webbspelare och en Windowsspelare återstår, inklusive kontrollägare, rumsnärvaro och återanslutning. Den gemensamma medietransporten samordnas med BIO-ärendet. [#2257](https://github.com/solwation/lunden-3d-apartment/issues/2257) · [#2678](https://github.com/solwation/lunden-3d-apartment/issues/2678)
- Musiksystemen omfattar de licensierade musik- och radiokanalerna med Sonos-högtalare per rum, tvådelad DJ-styrning med gemensamt tidsläge och smarta skärmar med gemensam kontroll. [Sonos](../../../src/sonos.js) · [DJ-tillstånd](../../../src/djstate.js) · [Smarta skärmar](../../../src/computerhub.js) · [Musikkrediter](../../../music/CREDITS.md)
