# #3125: keyboard and pad focus in the menu's views

The uncooked game (`UnrealEditor.exe … L_Lunden -game`, Unreal 5.8.4, OLW-B-W11, 2026-12-15) on a private desktop with real key messages
(`packaged-furniture/KeyShot.cs`):

| Keys | Result |
|---|---|
| Esc, Up, Enter in the name field, Tab | the focus stays in the field, then goes to Byt spelare |
| Enter, Down, "Nils", Enter, Down, Down × 3 | the name stays, Enter keeps the field ([picture](players-name.jpg)), the focus stops at Klar ([picture](players-stays.jpg)) |
| Esc | back on Byt spelare ([picture](players-back.jpg)); Down goes to Utseende ([picture](down-to-look.jpg)) |
| Utseende | opens, the focus moves in it, Esc goes back to its button |
| Inställningar, Återställ hemmet | opens on Avbryt, arrows move between the two ([picture](reset.jpg)); Enter on Avbryt and Esc both go back to its button |
| Felanmälan without the launcher | has a Stäng button ([picture](report-offline.jpg)); Enter and Esc close it (before: no way out) |

`tests/test_menu_keys.py` checks the first focus and the way back for all eight views in PIE. Also passed: `test_ui`, `test_players`, `test_reset`.

Not tested: a physical pad (B takes the same branch as Esc), and Felanmälan after a login: `test_report` needs the real admin code, which
this computer does not have. Its opening and the refused login passed.
