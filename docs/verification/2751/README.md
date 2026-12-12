# #2751: the room's daylight follows its blinds and curtains (Unreal)

Paired web (top) and Windows Unreal (bottom) pictures, 15 November 2026 14:00, clear, lamps off, at 0, 0.5 and 1:

- `plisse-web-unreal.jpg`: Sovrum 3 (upper floor) with its blackout pleated blind `blind3`, camera at web (1.35, 1.0) looking south
  into the room (curtain open).
- `gardin-web-unreal.jpg`: Sovrum 1 with its printed curtain `curtain0`, camera at web (4.1, 1.0) looking south (blackout
  blind open).

`ratios.json`: mean linear luminance of the full frame (web JPEG, Unreal PNG), Unreal/web ratio, the room's `RoomDim`
(web `Blinds.update` dim 0 / 0.425 / 0.85 and 0 / 0.172 / 0.475 equal Unreal's), and each picture relative to the open
one: blackout blind 0.587 / 0.147 on the web and 0.587 / 0.156 in Unreal; curtain 0.829 / 0.518 and 0.828 / 0.520.
The five #2732 lamp views (22:00) keep CANDELA_PER_WEB 2.9 within 0.85 ... 1.15 of the web: 1.003, 0.858, 0.890, 1.154
(dusk, 1.148 before), 0.930; the open living room by day 1.037.

Checks: `tests/test_blind_light.py` (PIE: Sovrum 3 eases to 0.85 and the fill light drops to 0.15 of open, Sovrum 1 0.4753,
the hall 0, the kitchen's white blind's day glow, the drawn cover restored into the window material's covers after a
restart); `tests/blind-light.py` (the window pass from live covers equals the web's `windowPass` for 43 cover sets,
worst 1.7e-16); `check-lighting.py` and `tests/lighting-freshness.py` against the export.
