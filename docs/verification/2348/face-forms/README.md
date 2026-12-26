# Näsans form och ansiktets form efter kön i Unreal (#2348)

Windows, Unreal 5.8, dolt (`-RenderOffScreen`). Webbens bilder kommer från `avatar-looks.html` (`capture-avatar-looks.cjs`),
Unreals från `tests/capture_avatar_looks.py`. `CODE:face` 0,55 m framför och 1,6 m upp; `CODE:side` (nytt) huvudet i
profil: på webben 0,55 m åt sidan på 1,6 m höjd, i Unreal 0,7 m från huvudbenet och 7 cm framför det, eftersom figurens
vilopose lutar huvudet framåt. Bakgrund, ljus och huvudets vridning skiljer sig som i [face/](../face/README.md).

| Kod | Vad | Webb | Unreal |
|---|---|---|---|
| `012340100` | rak näsa, man | `web-012340100-side.png` | `unreal-012340100-side.png` |
| `012340100n14` | böjd näsa | `web-012340100n14-side.png` | `unreal-012340100n14-side.png` |
| `012340100n24` | uppnäsa | `web-012340100n24-side.png` | `unreal-012340100n24-side.png` |
| `012340100n34` | bred näsa | `web-012340100n34-side.png` | `unreal-012340100n34-side.png` |
| `310231011177` | kvinna i profil | `web-310231011177-side.png` | `unreal-310231011177-side.png` |
| `012340100` | man framifrån | `web-012340100-face.png` | `unreal-012340100-face.png` |
| `310231011177` | kvinna framifrån | `web-310231011177-face.png` | `unreal-310231011177-face.png` |
| `310231011177n34` | kvinna, bred näsa | `web-310231011177n34-face.png` | `unreal-310231011177n34-face.png` |

Kontroller:

- `avatar-parts.mjs --check`: 103 bitar; huvudets hud (bit 102) har `nose_convex`, `nose_upturned`, `nose_broad`,
  `gender_m` och `gender_f`, läpparna, skägget och ögonbrynen (bitarna 011–013, 017–020, 031–034) könets två.
  `avatar-looks.mjs --check`: 4 000 slumpade utseenden, 16 prov och 194 400 menyval (48 val, nytt: Näsans form).
  `graph-literals.test.mjs` 2/2.
- `test_avatar_looks`: alla prov och `shapeCases`, med fyra nya för näsformerna och könet, får webbens morfvikter
  (inom 1e-4); bitarna bär de morfer exporten skrev. `test_avatar_choices`: 48 val med menyns knapp. Båda gick igenom
  i en körning av `run-tests.ps1`.
