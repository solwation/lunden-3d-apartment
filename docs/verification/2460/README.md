# Emissive intensity in Unreal (#2460)

Source: UE 5.8.4 CL 58902052, Windows, D3D12/SM6, PIE at 1440x810. The before images (issue comment, pinned to `5e525513`) show the imported state of 2026-12-01 (base
`08001ff1`), `unreal-*` the candidate. `web-*` is the web client with the same cameras, clear weather, 21 June.

- Import: 14 zones re-imported at importer 11, 25 emissive keys checked in L1007 and 1 on the patio
  (`LUNDEN_IMPORT_EMISSIVE`). `build_lighting.py --check` passed in its own process.
- `test_emissive` (real PIE on `L_Lunden`) passed: [result](test-emissive-result.json). It covers the exact shade slots,
  on, off, fade, power cut, a late geometry identifier, and that unrelated slots keep their emission. BESTA's veneer doors
  carry the cabinet wash's own instance of the same material, which the test accepts only when its emission is unchanged.
- Parameter readback: the beer's EmissiveFactor went from 0.1441 to 0.2110 (the web's 0.25 times the display gain). Lamp
  shades in the list went from 1.0 to 0.2343 at their exported daytime state. See [capture.json](capture.json).
- Symfonisk's lit core at 22:00 went from dark to lit. Known remaining differences have their own issues.

Not measured: the published client (next Windows release) and other clock times.
