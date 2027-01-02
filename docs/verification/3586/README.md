# Hängträd och buskar från Foundry (#3586, första delen)

Hängbjörkarna och pilen vid broarna, undervegetationen i parken och buskraden längs trottoaren kommer nu från Realism Foundry 3D.

![Före till vänster, efter till höger](before-after.jpg)

Före till vänster och efter till höger, i juli klockan 13: västerut från bron, under hängbjörkarna och buskraden vid parkeringen.

![Juni, oktober och januari](seasons.jpg)

Raderna är juni, oktober och januari. Kornellen blommar i juni och har röda kvistar på vintern, hasseln blir gul på hösten och berberishäcken är rödbrun hela sommaren.

## Kontroller

- `node --test tools/treeformtest.mjs tools/lodtest.mjs tools/sitewindtest.mjs tools/leafgrazetest.mjs tools/leafrgbtest.mjs tools/seasoncrowntest.mjs`
- `tools/foliagetest.html` och `tools/riverparktest.html` i Chromium.
- Spelet startat som dator och telefon, med månadsbyten.
- Växtlighetens Unreal-export i webbläsare: 574 träd, samma som förut. `vegetation-look.test.mjs` och `vegetation_material_test.py` går igenom.
- `tools/perfcount.html` som dator och telefon: siffrorna står i [prestandadokumentet](../../development/performance.md#the-sites-grown-trees-3585).
  Telefonen klarar sin gräns. Datorn låg redan över gränsen för trianglar och texturer och gör det fortfarande.

Inte provat: en riktig telefon, och Unreal på Windows (raden i #3466).

## Kvar i #3586

Gårdens planteringar, klätterväxterna på pergolan, trädraderna vid världens kant, häckarna, vassen och krukväxterna.
