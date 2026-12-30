# Muggen och loftsängen i Foundry 0.22.1 (#3455)

Från v0.20.2 (`f8cbad9f9`) till [v0.22.1](https://github.com/solwation/realism-foundry-3d/releases/tag/v0.22.1) (`87adb1cce`).
Ändrade filer: `bedding.js`, `loft-bed.js` och `mug.js`. Licensen är oförändrad.

- Muggen har fått `mugCavity` och `cavityRadius`, som ger insidans profil. Spelet använder dem inte än.
- Loftsängen har fått valen `duvetCover` och `pillowcase`. Standard är samma tyger som förut. Spelet har inget val för dem än.

Geometri, formändring, placering, färger och texturer jämfördes mellan den gamla och den nya byggda filen:
24 sängar (hög och låg detalj, bäddad och obäddad, tre datorval, med och utan lampa) och två muggar. Alla var identiska.
Windowsunderlaget `tools/unreal-engine/loft-bed.json` behöver därför ingen ny version, vilket `loft-bed.mjs --check` bekräftar.

`loft-bed.jpg` och `mug.jpg` visar tidigare körningar till vänster (#3451 och #3429) och den här till höger.
Webbproven därifrån kördes i Chrome på Windows med grafikkort i stället för SwiftShader. Skrivbordsmuggens mönster slumpas.
