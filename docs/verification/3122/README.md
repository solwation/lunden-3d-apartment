# Unreals meny med webbens utseende (#3122)

Vänster halva är webben (Chrome), höger halva Unreal, båda i 1280×720. Inställningsbilden i Unreal har en provlista bakom sig.

- `start.jpg`, `pause.jpg`, `settings.jpg`, `instructions.jpg`: samma sida i webben och Unreal.
- `views.jpg`: vyerna som menyn öppnar (Utseende, Byt spelare, Topplistor, Statistik, Vardagsuppdrag, Djurbok, Återställ, Felanmälan).
- `dialogs.png`: Byt spelare och Återställ hemmet, webben till vänster i varje par. Den högra är inte en bild från Unreal, utan byggarens
  widgetträd ritat som webbsida med spelets typsnitt (`tests/widget_html.py`); figuren ritas först i spelet.
- `boards.png`: Topplistor på samma sätt (Totalpoäng och en lista i gruppen Först), med påhittade namn. Ansiktena ritas först i spelet, och den
  egna raden blir blå och fet där som i webben.
- `tasks.png`: Vardagsuppdrag på samma sätt, med webben till vänster i samma typsnitt (Comic Neue). Strecket över avklarade delar ritas först i spelet.
- `report.png`: Felanmälan på samma sätt, med en vald skärmbild (här en enkel bild i två färger), och under den inloggningen, som webben har i sin chatt.
- `bestiary.png`: Djurpärmen på samma sätt, med webben till vänster och påhittad samling: översikten, ett uppslag, dess nedre del och ett legendariskt kort. Webben har
  65 djur mot 64, för mätfilen som trädet byggdes av är äldre än igelkotten. I spelet står bilderna stilla, där webben vrider modellen och låter folien skimra.
- `stats.png`: Statistik och Medaljer på samma sätt, med webben till vänster och samma räknare på båda sidor.
- `start-1920.jpg`: det okokade spelet (`-game`) i 1920×1080.

Bilderna tas om med `tools/unreal-engine/tests/menu-web.cjs` och `tools/unreal-engine/tests/capture_menu.py`.
