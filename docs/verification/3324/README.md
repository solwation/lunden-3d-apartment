# Figurernas proportioner och Olofs porträtt (#3324)

## Webben

[Framifrån](final-front.png) och [på håll](final-quarter.png) visar samma tre figurer som före ändringen.
Huvudet är 6 procent smalare och 4 procent kortare. Käken är smalare, halsen lite längre och axlarna
sluttar mer mot ärmarna. Ögonhöjden och kroppens spelmått är kvar. Från vänster har figurerna
17 694, 19 602 och 18 186 trianglar i båda versionerna.

Bilderna kommer från `tools/verify-avatar-head.html` i Chromium med samma kamera och ljus.

```js
H.setLooks([H.looks[0], {...H.looks[1], glasses:1, facial:1, hat:1}, H.looks[2]]);
H.draw('front', false, .57);
H.draw('quarter', true, 1.30);
```

[Porträtten framifrån](portrait-desktop-front.png) och [på håll](portrait-desktop-quarter.png)
visar Nils, Olof i januari och Olofsson i juli. [Lågminnesläget](portrait-phone-front.png)
är Chromium med `?lowmem`. Ingen fysisk mobil ingick i provet.
[Föraren](driver-close.png) sitter i bilen med Lundens kropp och rörelser.

Porträttet är ett undantag från den vanliga figurens triangelantal. När huvudet byts ut
återstår 10 802 trianglar i Olofs kropp och utrustning. Porträttet tillför 22 304 trianglar
på dator och 6 609 i lågminnesläget. Det hämtas första gången figuren ritas.
Originalprojektet använder ägarens Olof-modell från Untappdbolaget. Se
[modellens ursprung](../../../models/ATTRIBUTION.md#olofs-porträtt).

Prova med `tools/browsertest.sh node tools/olofportrait3324browser.cjs http://127.0.0.1:8324`
mot en lokal server från projektroten. Testet jämför två figurer med samma kläder och olika ansikten,
provar blinkning, blick, mun, träffyta och dräktbyte och räknar hämtningar av modellen.

## Unreal för Windows

[Föraren i bilen](unreal-driver.png) kommer från `test_olof.py` på den vanliga kartan
`L_Lunden` i juni. Händerna och huvudet låg på samma punkter som i webbprovet vid rak ratt.
`test_session_start_look.py` körde två spelsessioner och 14 kontroller. Spegeln visade Olofs
porträtt för wOLOFsson. Testet kontrollerade båda materialen, morfmålen för tal, leende,
blinkning och blick i två riktningar, kod i nätverksramen, byte till ett annat utseende och sparfil.
Ólof fick det sparade utseendet. Testerna kördes i editorn med `-WithRhi`.

[Närbild](unreal-winter.png) och [solglasögon](unreal-summer.png) använder
`tools/unreal-engine/tests/capture_avatar_looks.py` på en separat testnivå.
Koderna är `011000103186c1u10q40s9:face` och `011000103186c1u10g4q40s9:face`.
För bilderna placerades kameran 82 cm framför figuren, 170 cm över golvet.
Solens styrka var 4 och ett extra riktat ljus med styrka 2,5 lyste från andra sidan utan att kasta skuggor.
