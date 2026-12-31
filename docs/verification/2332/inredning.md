# Samma vy av kökslådan och plisségardinen

L1007 i webb och i Windows med Unreal Engine 5.8.4, CL 58902052, D3D12. De båda klienterna använde samma kameraposition, siktriktning, synfält och klockslag. Bildprovet ställde respektive objekt i båda ändlägena. Det ordinarie spelprovet använde E på lådan och plisségardinen för att kontrollera rörelse och återställning. [Kameror och öppningslägen](inredning-capture.json)

Kökslådans pivot flyttades 41,6 cm i båda klienterna. Unreal har lådan och dess rörelse. Webbens bestick och övriga apparatspecifika beteenden följs i [köksportningen #2341](https://github.com/solwation/lunden-3d-apartment/issues/2341) och [vardagsportningen #2342](https://github.com/solwation/lunden-3d-apartment/issues/2342). Förvaringsljuden följs i [#2530](https://github.com/solwation/lunden-3d-apartment/issues/2530).

![Kökslådan stängd och utdragen i samma webb- och Windowsvyer](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2332/lada-webb-unreal.jpg)

Kökets plisségardin mätte 3,52 cm hopfälld och 176 cm utdragen. De importerade gränserna stämde med de måtten inom 1 cm. Steglös rörelse, ljud, luftdrag, ljustransmission och sparade lägen följs i [#2529](https://github.com/solwation/lunden-3d-apartment/issues/2529).

![Plisségardinen hopfälld och utdragen i samma webb- och Windowsvyer](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2332/plisse-webb-unreal.jpg)
