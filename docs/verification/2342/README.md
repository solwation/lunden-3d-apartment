# #2342 Vattning i L1007 på Windows

Windows 11, Unreal Engine 5.8.4 (58902052), D3D12 och RTX 3080. Testet kördes den 4 december 2026 kl. 10.46–10.47 UTC i den ordinarie spelarkartan med en separat syntetisk profil. Editorfönstret renderades dolt och ljudet var av. Provkoden finns i [test_watering.py](../../../tools/unreal-engine/tests/test_watering.py). [Automationresultatet](result.json) har 19 godkända kontroller. Editorn avslutade med kod 0. Automation registrerade en varning från bakgrundsproben `https://www.google.com/generate_204` (HTTP-timeout).

Ordinarie E tog vattenkannan, öppnade den vanliga kökskranen, fyllde från 0 till 1 000 ml och stängde kranen. En riktig E-vattning gav den torra zamiakallan 120 ml och lämnade den andra växten torr. Upprepad vattning av samma redan våta planta drog ingen ny dos. Profilen hade kaffevatten 0,25 före vattningen. Vattningen behöll värdet i den faktiska SaveGame-filen. Kaffets ordinarie fyll-, överförings- och sparfunktioner skrev därefter 1,0 till samma profil. Diskläsning och ny PIE visade samma 880 ml, samma blöta jord och kaffets nya värde.

Alla tre bilder är från samma kamera. Före vattning var medelljusheten 56,1264 på 252 pixlar av jordytan. Efter vattning var den 37,4826. Bilden efter omstart har samma PNG-hash som den nyvattnade. [RGB-mätning och bildhashar](soil-pixels.json).

| Torr jord | Nyvattnad jord | Efter omstart |
| --- | --- | --- |
| ![Torr jord](soil-before.png) | ![Nyvattnad jord](soil-after.png) | ![Våt jord efter omstart](soil-after-restart.png) |

Vid spelprovet användes den komponerade originalkartan och den avgränsade webbläsarexporten av L1007 över basrevision `89eec1c935ec60a32089c0fdbdcc8951d59d987a`. Exportens källhash var `eb06d81f9364c7799bcb4c4a1e5456aa7a52539383a687f09630cc607f151706` och L1007-GLB hade SHA-256 `395cfe7b8484e3e3596381bac2b7b98de7b754bf39f3e1006d875cec83d463c1`. I den avgränsade kontrollen matchade 2 652 tidigare L1007-noder geometri, transform och materialidentitet. Tre noder för kannan tillkom. Fem separata GLB för kaffe, duschar, kranreglage, tappvatten och avskärmningar matchade föregående godkända avgränsade export byte för byte. Den lokala provmiljön använde denna exports L1007-mätningar tillsammans med tidigare komplett metadata utanför den avgränsade zonen. [SHA-256 för samtliga sex byggda och provade paket](authored-packages.sha256).

Huvudärendet omfattar även samarbete med webbklienten, övriga plantor och hemvårdsflödena för disk, tvätt, städning, sängar, post, avfall, hygien, förbrukningsvaror och hall.

## Group acceptance on main 4f0e22a1f (2026-12-12)

Source `main` 4f0e22a1f; Unreal import from the CI export artifact `unreal-export-b5420c2595948670` (run 48977135181 of
8c367b2cb, `check-export.mjs` current for 4f0e22a1f: 73 files, 12131 nodes, 466 sources) through a full `sync-import.ps1`.
Unreal 5.8.4 editor, PIE on `L_Lunden` with D3D12 rendering (`run-tests.ps1 -WithRhi`), OLW-B-W11; no packaged build.

| Part | Check | Result |
|---|---|---|
| Watering, every L1007 plant, shared | `test_watering.py` (PIE, real E, save and restart without network) | 31/31 |
| Dishes by hand with saved cleanliness | `test_dishes.py` (PIE, real E, restart) | 15/15 |
| Bed made after a rest (daily goal), shared | `test_bedcare.py` (PIE, real E, map restart) | 13/13 |
| Hand washing and towel | `test_handwash.py` (PIE, real E) | 13/13 |
| Watering and beds with a web player | `dotnet test unreal/Launcher.Tests` `WebAndWindowsShareTheWateredPlantsThroughTheLocalWorker`, `WebAndWindowsShareTheBedsThroughTheLocalWorker` (private `cloudflare/dev.mjs` on loopback, the web's own `LifeParts`) | 2/2 |

Web side from the same revision (offline, local server): `docs/verification/2650/web-shots.cjs`,
`tools/unreal-engine/tests/dishes-web.cjs` (`DISHES_WEB_OK`), `docs/verification/2652/web-shots.cjs` with the PIE camera.

- `acceptance-watering.jpg`: the cactus watered on the web, and in Unreal after the restart with the shared list; the zamia's wet soil after the restart.
- `acceptance-dishes.jpg`: the top plate dirty and washed, web then Unreal (the web script's camera is wider and lower).
- `acceptance-beds.jpg`: the double bed rumpled after a rest and made again with E, web and Unreal.
- `acceptance-handwash.jpg`: Unreal, hands washed at the basin tap and dried on the towel.
- `acceptance-*-result.json`: the four PIE results; `acceptance-dishes-web-summary.json`: the web half of the dishes.

Not yet in Unreal, so the group's single cycle (dishes, laundry, cleaning, post and rubbish in one session) cannot be
shown: laundry #2891, dishwasher #2892, crumbs, dust and vacuuming #2900, wiping worktops #2901, jacket and shoes #2899,
the mailbox hatch #2897, the rubbish bag #2898 (and the rest: #2893, #2894, #2908, #2910, #2914).
