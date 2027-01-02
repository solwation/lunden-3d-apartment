# Mjuka skuggor under möblerna (#3095, rad #2771)

`web-off-on.jpg`: webbens vardagsrum med kontaktskuggorna avstängda (vänster) och på (höger). Unreal har saknat dem helt, eftersom
rummen körs utan global belysning. Båda bilderna är från webben. Inget är byggt eller sett i Unreal.

Exporten av L1007 och uteplatsen ger 56 möbler med 61 skuggor i 48 storlekar. Dekalens kod ger samma mörkning av den visade
färgen som webbens överlägg, räknat i `tools/unreal-engine/tests/test_contact_shadows.py`.

Att titta efter i bygget: soffans skugga ska ha samma bredd och längd som soffan, och följa med när den flyttas eller läggs i
förrådet. I december ska fåtöljens skugga vara borta och granens synas.
