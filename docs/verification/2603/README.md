# Campus i Unreal (#2603)

Bilderna visar samma kameror den 21 juni 2026 kl. 14:00 i [skolgården](campus-schoolyard.jpg), på [campusparkeringen](campus-parking.jpg) och vid [fotbollsplanen](campus-football.jpg). Webben visas till vänster och den komponerade Unreal-kartan till höger. Provet kördes med Unreal Engine 5.8.4 på Windows, projektets ordinarie belysning och Nanite avstängt i minnet för fångsten. Bildbevis och testresultat finns också i [ärendet](https://github.com/solwation/lunden-3d-apartment/issues/2603#issuecomment-7403742190).

Samma värd och Chromium exporterade grundrevisionen `b50339a3` och campuskällan `6318dc51`. Samtliga 14 tidigare GLB-filer var byteidentiska. `check-export` godkände 16 filer och 9 460 unika nod-ID:n. Den slutliga campus-GLB:n och filen som importerades i Windows hade samma SHA-256 `3e2eabef7c0b543b58a9c7acfce858076e7a7755f2d96e3f8912d1cbdf6d1236`.

I Windows godkändes importen och kartans komposition. PIE-provet kontrollerade fyra inlästa nivåer, två tilldelade material och alla 11 kollisionsboxar i den nya zonen. Den ordinarie spelaren gick med W från Freinet in på Sankt Thomas skolgård. Samtliga fyra kontrollpunkter passerade. Största höjdskillnaden vid fötterna mot webbens terräng var 3,39 cm.

Återstående bildskillnader följs i [#2630](https://github.com/solwation/lunden-3d-apartment/issues/2630) (planlinjer och målnät), [#2631](https://github.com/solwation/lunden-3d-apartment/issues/2631) (dis), [#2437](https://github.com/solwation/lunden-3d-apartment/issues/2437) (gräs och träd) och [#2362](https://github.com/solwation/lunden-3d-apartment/issues/2362) (glas och reflektioner). Bollspel ligger i [#2351](https://github.com/solwation/lunden-3d-apartment/issues/2351).
