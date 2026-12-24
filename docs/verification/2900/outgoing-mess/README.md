# Smulor på bänken och automatiskt damm från Windows till det delade rummet (#2900)

Spelprov 2026-12-24: Windows (PIE, D3D12, `-RenderOffScreen`) med startappens filbrygga och webbspelet (headless Chromium) i samma rum på en lokal Worker (`node cloudflare/dev.mjs`). Ingen produktionstjänst användes.

1. **Bänksmula.** Windows lägger skärbrädan på bänken, tar brödpåsen och klickar på brädan (vanliga E och klick). Webbläsaren får raden `["crumb", 0, 5.479, 0.93, 2.446, "worktop", null, 0.2, 1.268]`: yta `worktop`, våning 0, mängd 0,2 (webbens `per.cut`), 93 cm upp. Windows speglar tillbaka den som yta 1.
2. **Webbläsaren först i rummet.** Windows dammtimer gick 8 s med 0,5 s mellan dammkornen. Inget damm i rummet och ingen dammrad till webbläsaren.
3. **Windows först i rummet.** Webbläsaren får `["dust", 1, 2.3, 3.25, 4.7, "floor", "Sovrum 3", 0.35, 1.634]`: ett golvdamm på våning 1 i Sovrum 3 med mängd 0,35.

Vem som är först avgörs av rummets slumpade spelar-id. Provet återansluter webbläsaren tills ordningen är den önskade.

| | Windows | Webben |
|---|---|---|
| Bänksmula | ![Windows](windows-smula.png) | ![Webben](web-smula.png) |
| Damm, samma plats och kameraläge | ![Windows](windows-damm.png) | ![Webben](web-damm.png) |

Synliga skillnader som inte hör till delningen:

- **Dammet syns knappt eller inte alls i Windows-bilden.** Fläcken ritas (`provresultat.json`, `draw`: synlig, 1,8 cm över golvet), men det genomskinliga materialet `M_LundenMessDust` är mycket svagare än webbens tuss. Materialet är oförändrat här. Samma sak syns i `../unreal-dust-floor.png`.
- Smulorna är ljusare i Windows än på webben.
- Webbilden saknar skärbrädan och brödskivan, som Windows-spelaren flyttat och skurit.

Övrigt: `SharedMessTests` och hela startappens testprojekt gav 253 godkända, 5 överhoppade och 1 fel. Felet är det lokala, ospårade hållartestet för dammsugarprovet, som kräver en miljövariabel. Unreals samlade körning slutar med exit 255 av kända skäl utanför `BP_LundenMess`. Spelprovets markörer `LUNDEN_2900_WINDOWS_OUTGOING_OK` och `LUNDEN_2900_BROWSER_OUTGOING_OK` nåddes.
