# Håret under mössan och hatten i Unreal (#2348)

Windows, Unreal 5.8, dolt (`-RenderOffScreen`). Webbens bilder kommer från `avatar-looks.html` (`capture-avatar-looks.cjs`),
Unreals från `tests/capture_avatar_looks.py` (`CODE:face` och `CODE:side`, se [face-forms/](../face-forms/README.md)).
`unreal-before-*` är samma bild före ändringen (`9530a116f`), `unreal-*` efter.

| Kod | Vad | Webb | Unreal före | Unreal efter |
|---|---|---|---|---|
| `310231011177q3` | mössa, långt hår, framifrån | `web-310231011177q3-face.png` | `unreal-before-310231011177q3-face.png` | `unreal-310231011177q3-face.png` |
| `310231011177q3` | mössa, långt hår, profil | `web-310231011177q3-side.png` | `unreal-before-310231011177q3-side.png` | `unreal-310231011177q3-side.png` |
| `012340100q4` | hatt, kort hår, profil | `web-012340100q4-side.png` | `unreal-before-012340100q4-side.png` | `unreal-012340100q4-side.png` |
| `210231011177q1` | keps framåt | `web-210231011177q1-face.png` | `unreal-before-210231011177q1-face.png` | `unreal-210231011177q1-face.png` |
| `410231011177q4h8` | hatt, längsta håret, profil | `web-410231011177q4h8-side.png` | `unreal-before-410231011177q4h8-side.png` | `unreal-410231011177q4h8-side.png` |

Kontroller:

- `avatar-parts.mjs --check`: 103 bitar; de fem hårbitarna (091–095) har `hair_hat`. Exporten kontrollerar att
  instoppningen inte beror på hårlängden. `avatar-looks.mjs --check` och `graph-literals.test.mjs` 2/2.
- `test_avatar_looks`: alla prov och `shapeCases`, med tre nya med keps, mössa och hatt, får webbens morfvikter (inom 1e-4);
  bitarna bär exportens morfer. `test_avatar_choices` gick igenom i samma körning av `run-tests.ps1`.
