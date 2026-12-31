# Duschstrålar i L1007

Takduschen på entréplanet och handduschen på övre planet använder vardera 36 separata strålar från webbens geometri. Importen lägger en genomskinlig mesh vid varje duschhuvud. Högsta och lägsta punkt mättes i spelkartan. Strålarna når respektive golvnivå inom 0,04 cm och saknar kollision och skuggkastning.

Proven kördes med Unreal Engine 5.8.4, CL 58902052, på Windows och den sammansatta spelkartan `L_Lunden`. Spelrevisionen var `13a744c3` med webbexport från `17cd8620`. D3D12-provet tryckte E på varje duschreglage, sparade bilden med påslaget vatten och stängde av duschen med nästa tryck. Båda duscharna startade avstängda och reglagen påverkade endast sin egen dusch. Det ordinarie interaktionsprovet registrerade 609 tillståndshändelser från 312 interaktörer, lika många som deras sammanlagda ändringsräknare. Unreal Editors anslutningskontroll rapporterade en timeout under det provet. Bildprovet gick klart utan varningar. [Tillstånd och meshkontroller](dusch-interaction-result.json) · [Kameror och bildtillstånd](dusch-capture.json)

Webb och Unreal använder samma kameraposition, siktriktning och bildförhållande för respektive våtrum, med tänt rumsljus den 21 juni 2026 kl. 22.00. Webbens stråltextur rör sig. Unreal visar den importerade texturen i ett fast läge. Stänk, golvbrunnar och kranvred följs i #2332.

![Takduschen på entréplanet med vattnet av och på i webb och Unreal](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2332/dusch-takdusch.jpg)

![Handduschen på övre planet med vattnet av och på i webb och Unreal](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2332/dusch-handdusch.jpg)
