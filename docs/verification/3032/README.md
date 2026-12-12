# Färre cyklar i ställen

Cyklarna står i två yttre ställ vid Hus L, i ett ställ på innergården och i fem delar av garagets cykelparkering. Varje plats har två cyklar. Ställen och deras passager har samma mått som före ändringen.

Originalets fulla webbscen i Chromium, med sommarljus och placerad kamera. Revision `c025977c5`.

| Cykelparkering | Cyklar |
| --- | ---: |
| Två ställ vid Hus L | 4 |
| Innergården | 2 |
| Garagets fem cykelplatser | 10 |

![Två cyklar i vart och ett av Hus L:s yttre cykelställ](hus-l.png)

![Två cyklar på innergården](innergarden.png)

![Två cyklar i det yttre västra cykelrummet](garaget.png)

Webbläsarprovet `tools/bicycletest.cjs --small` körde alla fyra cyklarna vid Hus L genom påstigning, styrning, avstigning och omladdning. Det kontrollerade att de andra cyklarna stod kvar under varje körning. Det provet använder webbens modeller och spelarstyrning i en avgränsad scen.

[Ärende #3032](https://github.com/solwation/lunden-3d-apartment/issues/3032) följer också omimport och provkörning i Unreal.
