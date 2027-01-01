# #3470: frisyrer i figurredigeraren (och #3478)

Ritat i Chromium med programvaru-GPU (SwiftShader), med spelets egen `AvatarPreview`.

- `frisyrer.jpg`: alla 22 frisyrer och mössan, datorns täthet.
- `frisyrer-telefon.jpg`: tolv av dem med telefonens glesare hår (`?lowmem`).
- `hattar.jpg`: hår under hattar, hörlurar och glasögon.
- `editor-desktop.jpg`, `editor-mobil.jpg`: avsnittet Hår på 1280 × 800 och 360 × 740.
- `skagg.jpg`: skägg och bryn strå för strå på datorn, med bockskägg, egen skäggfärg och grått skägg. `skagg-editor-desktop.jpg`, `skagg-editor-mobil.jpg`: valen i editorn.
- `val-kavaj.jpg`, `val-partyhatt.jpg`, `val-ansikte.jpg`, `val-barn.jpg`, `val-telefon.jpg`: de 45 extra valen (#3440:s figur), ritade av
  `tools/avatarextras3470browser.cjs` på 1280 × 800 och 360 × 740. Barnet erbjuds bara det som Foundrys barn kan ha.

Prov: `tools/haircut3470.test.mjs` (kod, hår på alla frisyrer), `tools/haircut3470browser.cjs` (knappar, hårlängd, Rakat, mössa, Ångra
och att ingen bild målas utan Foundryhuvudet, #3478), `tools/avatareditor3424browser.cjs`, `avatarheads3396/3397/3398.test`,
`avataragetest`, `avatarcustomizertest`, `avatarbuildtest`, `tools/unreal-engine/avatar-looks.mjs --check`.

`tools/avatarextras3470.test.mjs`: koden tur och retur, äldre klienter, rummet och topplistorna, och att Foundry bygger varje val för vuxen och barn.

Inte provat: en riktig telefon, bildfrekvens på Surface och ett rum med många spelare. Inget är byggt i Unreal.
