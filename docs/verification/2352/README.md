# Klubbhuset och BIO i Windows

[#2352](https://github.com/solwation/lunden-3d-apartment/issues/2352)

Den ordinarie spelaren använder E vid lekstugedörren på gården. I klubbhuset går spelaren med W genom hallen och BIO-passagen, vidare in mellan stolsraderna och tillbaka till utgångsdörren. E landar spelaren framför samma lekstuga. Båda portalerna går att använda igen. [Spelprovets mätvärden](result.json) innehåller tio gångpunkter och samtliga landningar. Provet kontrollerar också att den vanliga E-strålen träffar rätt portal och att dörrens träffyta vid varje användning ligger kvar inom 1 mm från ankaret. Ankaren är (−2 885, 2 368, 95) cm vid lekstugan och (−150 000, −149 500, 135) cm vid klubbhusutgången. De fyra landningarna hade 0,0 cm horisontellt fel. Fötterna landade 2,15 cm över det invändiga nivåplanet och 1,15 cm över gårdens referensplan.

![Lekstugans ordinarie ingång](lekstugan-entrance.png)
![Sätesrader i BIO](bio-seating.png)
![Den tomma bioduken sedd från gången](bio-from-the-aisle.png)
![Klubbhusets utgång](clubhouse-exit.png)

Originalbilder i 1280 × 720 från den ordinarie PIE-spelkameran med Windows Unreal 5.8.4 och RTX 3080. Testet kördes med `-RenderOffscreen -D3D12 -Unattended -NoSplash -NoSound`. Samtliga bildrader och PNG-kontrollsummor validerades. Den statiska salongen har förenklade sitsar och den sparade Windows-bilden visar lila/blå stolar och en mörk, tom duk. [Bildfilernas hashar](pngs.json)

Den genererade klubbhusbyggnaden, separat återöppning av interaktionsnivån och separat världsklockekontroll avslutades med kod 0. Den sparade och spelade nivån innehöll en världsklocka, Kanel, två klubbhusportaler och åtta biosäten. Alla 291 incheckade Unreal-paket i den isolerade maskinmiljön stämde mot sina officiella SHA-256-värden på baskällan `fba1172f`. Den genererade interaktionsnivån finns redan i den ordinarie kartans alltid laddade nivålista.

15 riktade Node-tester passerade för källmått, schema, listverk och biljardtjänsten. Gårdens begränsade Chromium-export och dess exportkontroll passerade. Nativeprovet behöll den oförändrade fullständiga officiella gårds-GLB:n och läste klubbhusets mätdata från den begränsade exporten. Mellan full och begränsad gårds-GLB var 85 geometriaccessorer, alla meshdefinitioner och 24 nodtransformer identiska. Bouletavlans metadata och texturbild varierade. Kanel-GLB:n och kattens mätdata var identiska. [Exportjämförelsens hashar](export-scope.json)

Den byggda delen omfattar portalrutten, hallens väggar, skyltar och en statisk biosalong med förenklad inredning. Inredningen i övriga klubbrum, fysiska lamp- och möbelinteraktioner, filmval med sökning och affischer samt gemensam uppspelning med delad kontroll, senare anslutning och hantering av otillgängliga filmer kvarstår i #2352. Biljardspelet hör till [#2350](https://github.com/solwation/lunden-3d-apartment/issues/2350). Körningen verifierade den ordinarie spelvägen i editorn. Full synk med framtida officiell export och signerad paketering ingår i en senare utgåva.
