# Kattrumpor, dödade spelare och hela kycklingar i Unreal

Statistikmenyn i Windows har nu även webbens rader "Kattrumpor sedda", "Hela kycklingar stekta" och
"Dödade spelare".

- **Kattrumpor sedda** räknas som på webben: svansen uppe, katten sedd bakifrån inom 3,5 m och 55°, på
  skärmen och utan något emellan, en gång per svanslyft. Ger poäng som på webben.
- **Dödade spelare** räknar en bekräftad träff som tar motspelarens sista liv.
- **Hela kycklingar stekta** visar räknaren `cooked`. Webben räknar den inte längre (bara gamla sparfiler
  har ett värde), så raden står på 0 i Unreal. Värdet 2 i bilden är inlagt av provet.

Spelprovet `test_stats` (PIE, renderat utan fönster) gick igenom med 71 av 71 kontroller efter att
checkouten synkats mot main, även fritörsteget (#3294: nivån var inaktuell). `test_score` gick igenom.
Katten, träffarna och kycklingvärdet ställs upp av provet; ett skott mellan två riktiga spelare provades inte.

- [Resultat i JSON](unreal-result-rumpor.json)
- [De övre raderna efter omstart](unreal-statistik-rumpor.png)
- [De nedre raderna efter omstart](unreal-statistik-kyckling-spelare.png)
