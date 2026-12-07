# #2849: the fridge and freezer doors do not shut over a pulled-out drawer in Unreal

`test_storage` (real E presses in PIE, `-RenderOffScreen`) on the export of this revision, after `sync-import.ps1`
rebuilt `BP_LundenSwingDoor` and `build_ui.py` rebuilt the HUD: 50/50 checks (`storage-result.json`), the 44 earlier
storage checks unchanged plus six for #2849.

- `fridge-refused.jpg`: the crisper drawer is out (cucumber in it); aimed at the open fridge door the use prompt says
  "Skjut in lådorna först" and E leaves the door open. With the drawer pushed in, E shuts the door ("E · Använd").
- `freezer-refused.jpg`: the same for the freezer door with its top drawer out.

The yellow line about competing directional lights is the editor's PIE message, not part of the game.
