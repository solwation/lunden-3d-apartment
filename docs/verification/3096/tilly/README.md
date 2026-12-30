# Ändpanelen vid Tillys skrivbord · #3096, #2486

[Ursprungsprovet](../../2486/README.md) låste fyra fält i samma kamera.
[Siktmaskerna i #2732](../../2732/README.md) tog bort läckande lampljus
genom väggarna. Den här kontrollen isolerar det kvarvarande bidraget
från fönsterljuset som följs i #3095, rad #2733.

## Resultat · 30 december 2026

**Ändpanelen är fortfarande för ljus.** Bevara trämaterialet och följ upp
fönstrets fyllnadsljus i #3095 innan #2486 kan godkännas. Skivan och klaffen
ligger redan nära webbens luminans med exakt samma material. Om man mörkar
hela materialet för att justera gaveln blir de andra ytorna för mörka.

[Webb](../../2486/web.jpg) · [Windows](upper-floor-evening.png) ·
[Windows utan fyllnadsljus, endast kontroll](no-fill.png) ·
[Mätningar inklusive återställning](measurements.json)

| Fält | Y webb | Y Windows | Y utan fyllnadsljus | Y Windows / webb | Linjärt R / G / B, Windows relativt webb |
| --- | ---: | ---: | ---: | ---: | --- |
| Ändpanel | 0,01006 | 0,01726 | 0,00155 | 1,716 | 1,607 / 1,762 / 2,781 |
| Skiva | 0,03627 | 0,03771 | 0,01726 | 1,040 | 0,944 / 1,086 / 1,808 |
| Klaff | 0,02874 | 0,03017 | 0,01250 | 1,050 | 0,982 / 1,082 / 1,676 |
| Kontrollvägg | 0,21634 | 0,18284 | 0,07525 | 0,845 | 0,778 / 0,861 / 0,966 |

I de tre exponeringarna följde `WindowAmbientFill` serien
0,15501858 → 0 → 0,15501858. Ändpanelen föll till 15,4 % av
webbens luminans. När ljuset återkom blev medelvärdena för varje färgkanal
i samtliga fält identiska med första bilden. Det visar att fyllnadsljuset
står för mer än hela överskottet på gaveln. Kontrollväggen är redan för mörk
och faller till 34,8 % av webben med samma ingrepp. En gemensam sänkning
av fyllnadsljuset skulle göra den skillnaden större. Alla tre färgkanalerna på
gaveln ligger utanför intervallet 0,90–1,10 i #2733. Den blå kvoten är känslig
eftersom webbens blå nivå i detta fält bara är 0,00114.

I bakgrunden syns också skillnader i taklampans kant och ljuskägla (#3085),
väggar, spegel, affischer, säng, stol, golv, textilier och fönster med utsikt.
Bilderna visar kvällsljuset. De mäter inte den direkta solfläcken i #2949.

## Underlag

[Scenen](reference.json) använder kameran `upper-floor` i
`unreal/Lunden/Tests/views.json`. Ögat är i [1.75, 4.87, 7.95] m,
yaw 170°, pitch −3° och vertikal bildvinkel 72°. I Windows motsvarar
det [175, 795, 487] cm, yaw 100°, pitch −3° och horisontell bildvinkel
104,504864°. Klart väder, 21 juni 2026 kl. 22.00, alla lampor tända,
1440 × 810. Mätfälten följer [#2486](../../2486/measurements.json).
Multiplicera de fyra gränserna med 2,25 och avrunda till närmaste pixel,
halva uppåt. Ta med vänster och övre kant, uteslut höger och nedre.
Avkoda sRGB till linjärt RGB och beräkna medelvärdet av
Y = 0,2126 R + 0,7152 G + 0,0722 B. Samma beräkning på [den äldre
Windowsbilden](../../2486/all.png) gav åter Y = 0,034815 (17 667 pixlar).

I L1007-exporten från `f066c6e40` är `furn_tillydesk_l1_x239_z943__7`
(ändpanel och skiva) och `__1` (klaffen) båda material 367,
`std_cfb48d_r60_m0_tex_t4d21ff1a04`. Färgfaktorn är
[0,62396039, 0,45641102, 0,26635560], grovheten 0,60 och metallhalten 0.
Båda har UV0 med skala [1, 3] och saknar vertexfärg. PNG-bilden i
bufferView 8873 har SHA-256
`2ff1b795da4f0322c73e2d3ca14b0a7a2f6165b5b08c299879beef5f4346128b`,
samma bytes som i [texturkontrollen](../../2486/source-texture.json).
Källorna till möbeln, träådringen och dess mått är oförändrade mellan
denna export och `df0dd8a2d`.

I Windows UE 5.8.4 lästes materialplats 0 på båda synliga
`StaticMeshActor` via `static_mesh_component.get_material(0)`.
Båda delade ovanstående `MaterialInstanceConstant` i alla tre bilderna.
`MaterialEditingLibrary` gav basfärgen [0,623960, 0,456411, 0,266356],
`BaseColorTexture_OffsetScale` [0, 0, 1, 3], metallhalt 0, grovlek 0,60000002
och `T_canvas_t4d21ff1a04` med sRGB aktivt. Den första avläsningen avbröts
på möbelflyttens förhandsvisning. Vid omprov kontrollerades materialtypen
för att utesluta dess två kopior med `M_LundenFurniturePreview`.

Den varma Windowskartan använde `Level_l1007_interaction`. Vi läste
materialen i den laddade världen oberoende av källkartans ålder (#3456).
I alla bilder var `Daylight` 0,12452149, `WindowSkyStrength` 0,24129020,
`WindowSunStrength` 0,14864217, exponeringskompensation −2,462862
och molntäcke 0. Alla lampor fick TurnOn. Editorn räknade 61 synliga lampor
efter säsongsurval. Uppstartsloggen hade två `Condition failed` innan motorn
initialiserades. Bildprovet avslutades med `LUNDEN_STREAMED_CAPTURE_OK`,
noll Pythonfel och returkod 0. Inga spelmaterial eller kartor ändrades.

## Kontrollerad webbreferens

[Webbens originalbild](../../2486/web.jpg), mätvärden och texturkontroll i
#2486 passerade `sha256sum -c SHA256SUMS`. Mellan den webbrevisionen
(`506a74d03`) och `df0dd8a2d` är `src/tillydesk.js`, `src/berdi.js`,
`src/woodgrain.js`, `src/lights.js` och `src/windowlight.js` oförändrade.
Tabellen använder den fasta referensen. Vi avbröt ett kompletterande
Chromiumprov före avläsningen när ledigt Windowsminne sjönk till 2,5 %.

## Upprepa

1. Servera projektroten lokalt med `python3 -m http.server 8396 --bind 127.0.0.1`.
   Kör följande från roten med Chromium och Playwright.

   ```sh
   LUNDEN_CAPTURE_SHOTS=docs/verification/3096/tilly/reference.json \
   THREE_DIR="$PWD/node_modules/three" bash tools/browsertest.sh node \
     tools/unreal-engine/tests/capture-web-lighting.cjs http://127.0.0.1:8396 /tmp/tilly-web
   ```

2. Kör `tools/unreal-engine/capture-streamed.ps1` med `reference.json`,
   en tom utdatakatalog och `--shadows=virtual`. Ordinarie Nanite, spelets
   exponering och den strömmade kartan L_Lunden används. Det är en bild
   från editorn. Ingen karta sparas.
3. För orsakstestet, duplicera första posten i `shots` två gånger i en
   provkopia av scenen. Ge kopiorna namnen `no-fill` och `restored`.
   I en tillfällig kopia av `tests/capture_lighting.py`, direkt efter
   `update_sky_for_capture(world, sky)`, lägg in följande rader i bildloopen.

   ```python
   if name == "no-fill":
       u.MaterialLibrary.set_scalar_parameter_value(world, weather_collection, "WindowAmbientFill", 0.0)
   ```

   Använd `u.MaterialLibrary.get_scalar_parameter_value` för att avläsa
   parametern efter varje växling. Nästa himmelsuppdatering återställer värdet.
