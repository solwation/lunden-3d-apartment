# Rita med kritor vid skrivbordet och det delade skrivbordspappret i Unreal (#2854)

Skrivbordets ritläge från webben (`src/drawing.js`, `main.js` beginDraw/endDraw) finns nu i `BPC_LundenDrawings`
(`drawing_hand.py`, panelen `WBP_LundenDrawPanel` i `drawing_panel.py`), och skrivbordspappret delas genom launcherns
bro (`/paper` i `cloudflare/worker.js`).

## Vad spelaren kan göra

- E vid skrivbordet i Sovrum 3: vyn glider på 0,5 s till 30 cm över pappret, rakt ner med norr uppåt; musen är fri och
  panelen visar de nio kritorna, "Sudda allt", "Ta teckningen (T)" och "Klar (E)". 1–9 väljer krita, Esc avslutar.
- Vänster musknapp ritar kritprickar som webbens `stroke()` (var 1,5 bildpunkt fyra spridda halvgenomskinliga prickar).
- När läget lämnas skickas pappret som webbens `PUT /paper`, en JPEG 840 × 594 (kvalitet 85), alltid under 300 KiB.
- "Ta teckningen" lägger arket i handen och ett nytt ark på bordet; nya tejpade teckningar skickas som JPEG (kvalitet 90).
- E vid skrivbordet med ett ark i handen lägger det på bordet igen som delat papper. En nedtagen teckning kastas först
  för alla, eller sätts tillbaka där den satt om bordet redan har en teckning (webbens `putBack`).
- Ett nyare papper från webben läggs på skrivbordet när ritläget är av och handen tom (webbens `pullPaper`).

## Prov

- `dotnet test unreal/Launcher.Tests --filter FullyQualifiedName~DrawingCloudTests` (WSL, .NET 10): 3 av 3 godkända,
  med den nya `paper`-raden i ögonblicksbilden och spelets JPEG-indata.
- `build_drawings.py` i en varm Windows-utcheckning (UE 5.8.4): godkänt, inga Blueprint-fel.
- `test_drawings.py` i PIE på `L_Lunden` (D3D12) mot launcherns riktiga `DrawingBridge` och en isolerad
  `cloudflare/dev.mjs` på loopback: godkänt (endast äldre varningar). Smart App Control på bygg-datorn stoppar den
  osignerade testsammansättningen, så bron kördes från WSL med en tillfällig xunit-fixtur och editorn startades direkt
  med `-LundenDrawingsBridge=`. Alla tidigare faser (tejpa, flytta, ta bort, regler, kyl- och frysdörrar, omstart) går
  nu via ritläget. Skrivbordsfasen: webbens papper når bordet, vy/panel/markör i ritläget, ett riktigt musdrag
  (pekaren över bildpunkt 760,250 gav 760,8,250,0) ritar, panelens krita 1 och "Sudda allt", "Klar" skickar en JPEG
  840 × 594 på 34 071 byte, T och E lägger tillbaka arket som papper. [Resultat](pie-result.json)
- Webbläsaren (`tools/drawingpaper2854browser.cjs` via `tools/browsertest.sh`, ny profil) hämtade samma papper från
  Workern: 32 030 kritbildpunkter, röda och blå streck på rätt ställen. [Resultat](web-paper-readback.json)

## Bilder

1. Ritläget i Unreal med panelen (hela editorvyn).
   ![Ritläget med panelen](native-drawing-panel.png)
2. Samma ark rakt ovanifrån: huset i blått, ansiktet i rött, ritat med kritprickar.
   ![Ritläget ovanifrån](native-drawing-mode.png)
3. Ett ark ritat i ritläget och tejpat på väggen.
   ![Tejpad teckning](native-taped-drawing.png)
4. Webben i en ny webbläsare läser pappret som Unreal lade tillbaka och visar det i sitt eget ritläge.
   ![Webben läser Unreals papper](web-reads-native-paper.png)

## Avvikelser och kvar

- Kritprickarna blandas i linjärt ljus (sRGB-renderingsmål), webbens canvas i sRGB: överlappande prickar blir något
  ljusare. Panelens rutor är fyrkantiga och små i 1280 × 720 och E-uppmaningen syns under ritläget (rad i #3097).
- Inte portat: kritans skrapljud (`sfx.crayon`) och ett lokalt sparat skrivbordsark utan launcher.
- Handkontrollen kan inte rita (inte heller på webben); X avslutar.

Slutkommentar: https://github.com/solwation/lunden-3d-apartment/issues/2854#issuecomment-7748135161
