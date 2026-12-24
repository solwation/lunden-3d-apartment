# #2348: en stillastående avatars viloläge i Windows-versionen

Provat 2026-12-24 i Unreal Engine 5.8.4 (D3D12, dolt fönster), gren `w11/2348-next` på `6c557f50e`.

| Gest | Webben | Unreal |
|---|---|---|
| Armarna i kors | ![](web-idle-cross.png) | ![](unreal-idle-cross.png) |
| Händerna i fickorna | ![](web-idle-pockets.png) | ![](unreal-idle-pockets.png) |
| Sträcker på sig | ![](web-idle-stretch.png) | ![](unreal-idle-stretch.png) |

`unreal-pie-peer-cross.png` är en fjärrspelare i L1007 (vanliga mottagaren, `L_Lunden` i PIE, redigerarens fönster;
felraden i vyn gäller harpunens sedan tidigare trasiga blueprint).

`test_avatar_idle` gick igenom alla sina kontroller: höften flyttas 3 cm i sidled medan fötterna rör sig under 0,4 cm,
huvudet tittar åt sidan när ingen står nära (inte när någon gör det), en gest börjar av sig själv efter webbens väntetid,
händerna når webbens mål inom 0,4 cm, en hållen sak stoppar armgesten, sittande vilar inte på det sättet, och både
spegelfiguren och förstapersonskroppen vilar. Körningen räknas ändå som fel av testmotorn på grund av två kända fel
utanför ändringen (harpunens blueprint och ugnens `TrayFriesBox`).

`test_avatar_selfbody` stannar vid ”E did not leave the sitting spot”, likadant med och utan ändringens tillgångar.

Inte provat: två riktiga spelklienter mot varandra.
