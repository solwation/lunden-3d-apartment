# Fisk och hajfena i en annan spelares hand (#2355)

Bas: `2524872f6` med den här delen. Windows, Unreal 5.8.4, dolt (`-RenderOffScreen`) och utan ljud.

- `test_held_fish.py` (`run-tests.ps1 -WithRhi`): 7/7. En fångad fisk (`river_fishing_kept_0`) i vår hand skickas som
  `fish` och en hajfena (`river_fishing_fin_0`) som `sharkfin`; nedlagd är raden tom igen. Uppspelade `i`-rader genom
  `BPC_LundenNetworkPeers.ApplyPeers` visar `SM_LundenHeld_fish` / `SM_LundenHeld_sharkfin` vid den andra spelarens
  högra hand (på webbens plats, under 0,1 cm fel), och en tom rad tar bort saken.
- `dotnet test unreal/Launcher.Tests --filter "FullyQualifiedName~FishAndFin|FullyQualifiedName~HeldUsesTheWebField|FullyQualifiedName~FlashlightsAreSeen"`
  (Linux, kopia av checkouten): 4/4, med två rundturer genom den lokala Workern: en webbspelare (webbens egen
  `heldCategory`) med fisk, fena, fickan, fisk, nedlagd syns i spelets `i`-rader, och spelets fisk, fena, tom hand, fena
  syns för webbspelaren enligt webbens `Ghost.push`.

Bilderna `web-held-*` kommer ur `avatar-held.html` (neutral studio), `unreal-peer-*` ur spelprovet vid ån. Samma
utseendekod, olika bakgrund, ljus och kameravinkel.

| | Webben | Unreal |
|---|---|---|
| Fisk | ![](web-held-fish.png) | ![](unreal-peer-fish.png) |
| Hajfena | ![](web-held-sharkfin.png) | ![](unreal-peer-sharkfin.png) |

Inte provat: två riktiga spelklienter samtidigt och ett paketerat bygge.
