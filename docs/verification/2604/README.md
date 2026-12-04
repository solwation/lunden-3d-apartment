# Outdoor seating in Unreal (#2604)

Windows Unreal Engine 5.8.4, Play In Editor on the composed `L_Lunden` map. The scene uses the production lighting at 14:00 on 15 June 2026 with clear weather for the captures.

The full export contains 125 outdoor seat spots and 34 existing indoor and L1007 patio spots. All 125 outdoor anchors match the visible seat geometry in their exported mesh within 4 cm of the web seat height. The 14 existing GLBs and all 13 previously accepted campus meshes retained their geometry. The campus zone gained the school swing seats and chains in their neutral pose.

| Seat tested with E | Web eye height in world coordinates | Unreal eye position error | Return to standing error |
| --- | ---: | ---: | ---: |
| Courtyard park bench | 118.00 cm | 0.00 cm | 0.00 cm |
| Courtyard swing | 115.00 cm | 0.00 cm | 0.00 cm |
| Sankt Lars bus shelter | 114.94 cm | 0.00 cm | 0.00 cm |
| School-wall bus shelter | 117.00 cm | 0.00 cm | 0.00 cm |
| Football spectator bench | 438.67 cm | 0.00 cm | 0.00 cm |

The second E press returned the player to walking in all five cases. Traces hit the courtyard swing frame, the south bus shelter glass wall and the school-wall shelter's back wall. See the [native test result](outdoor-rest-result.json).

| Seat | View before pressing E | Seated view |
| --- | --- | --- |
| Courtyard park bench | [Approach](courtyard-bench-approach.png) | [Seated](courtyard-bench-seated.png) |
| Courtyard swing | [Approach](courtyard-swing-approach.png) | [Seated](courtyard-swing-seated.png) |
| Sankt Lars bus shelter | [Approach](south-bus-bench-approach.png) | [Seated](south-bus-bench-seated.png) |

The publication passed [GitHub Pages](https://github.com/solwation/lunden-3d-apartment/actions/runs/47285375036) and [Unreal export](https://github.com/solwation/lunden-3d-apartment/actions/runs/47285375149). The [completion comment](https://github.com/solwation/lunden-3d-apartment/issues/2604#issuecomment-7404117790) embeds all six views from that revision.
