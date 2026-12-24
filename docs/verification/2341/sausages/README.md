# Korv på ugnsplåten och i airfryern (#2341)

Spelprovet `tools/unreal-engine/tests/test_sausage_appliances.py` kördes på `L_Lunden` i Unreal Editor 5.8.4 med D3D12
och `-RenderOffscreen`, på kod byggd från `df6e7e4ad` med den här ändringen. 22/22 kontroller passerade
([resultat](result.json)): korv ur paketet till plåten i den öppna ugnen (två platser, en tredje avvisas), den tredje i
fritösens korg, fiskpinnen avvisas där, ugnen och fritösen tillagar var för sig, omstart mitt i tillagningen, grillade
korvar tas med tom hand och en äts.

Samma bygge passerade `test_sausages` (grill och panna, 30/30) och `test_oven` (65/65).

[Rå korv på plåten](sausages-raw-on-tray.png) · [Grillad korv på plåten](sausages-grilled-on-tray.png) ·
[Rå korv i korgen](sausage-raw-in-basket.png) · [Grillad korv i korgen](sausage-grilled-in-basket.png)

Inte provat: paketerad Windows-version. Fräsljud och rök i korgen är inte portade.
