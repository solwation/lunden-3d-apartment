# #2848: the fridge's doors, alarm and steel in Unreal

- `test_cold_food.py` (PIE, Windows, RHI) checks the doors' sounds (`SW_LundenFridgeOpen` / `SW_LundenFridgeClose`), the alarm
  (FRIDGE_ALARM from `src/config.js`, beeps every `every` s, quiet when shut) and the red LED's flash.
- `steel-metallic.jpg`: the fridge doors at 14:00 on 21 June with the steel's metallic as exported (0.45), 0 and 1. Lighter
  at 0, darker at 1: the dark tone comes from Lumen's weak indoor reflections, not the material's values (moved to #3095).
