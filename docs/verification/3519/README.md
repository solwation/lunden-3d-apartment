# Spelarfigurens leder räknas ut av Foundry (#3519)

Spelet bestämmer som förut var höfter, händer och fötter är. Foundrys `followPose`
([guide](https://github.com/solwation/realism-foundry-3d/blob/main/RECIPES.md#follow-a-hosts-own-pose))
räknar ut resten. Tidigare gjorde `Follower` i `src/avatarhuman.js` det.

![Överst före, underst efter. Från vänster bil, bil med jacka, cykel, säng och hukande](poser.jpg)

- I bilen låg händerna nedsjunkna i låren. Nu vilar de på tyget, även på en kjol ([bild](kjol.jpg)).
- I sängen satt bäckenet upprätt medan ryggen låg. Nu ligger det med.
- På cykeln stannar händerna på styret. Armarna når det inte helt: 2,5 cm saknas, mot 7 cm före.

## Mätning

[`avatarposes3515.cjs`](../../../tools/avatarposes3515.cjs), medspelare på dator, 1 januari 2027.

| Pose | Tom hand flyttad från spelets läge | Knäts höjd mot den lokala figuren |
| --- | ---: | ---: |
| Bil | 5,5 cm | 5,4 cm |
| Cykel | håller i styret | 7,1 cm |
| Säng | 4,6 cm | 6,0 cm (före 8,1 cm) |
| Kram | håller om, exakt | 5,4 cm |

Foten på en trappkant avgörs av Foundrys `solveFeet` med `edge: 'ankle'`.

Foundry v0.29.8 har funktionen, och samma mätning med den ger samma värden. Revan i en kort ärm när överarmen vrids
([bild](sleeve.jpg)) är rättad i [solwation/realism-foundry-3d#315](https://github.com/solwation/realism-foundry-3d/issues/315).
