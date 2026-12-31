# The window lamp's smoky glass (#3096, #2593), checkpoint

Web and Unreal Play In Editor, 15 June in Unreal and 21 June on the web, 14:00 and 22:00. Unreal camera
(400, 1150, 115) cm, yaw 55, pitch -18; the web camera is in `web.json`. The project is an older warm checkout.

- 14:00: the glass is smoky in both. The core inside is brighter in Unreal.
- 22:00: the glass is amber in Unreal and grey-brown on the web, and the core is brighter.

No material has been changed. Not tested, likely cause: the lamp's own point light lights the glass
(`std_3a3834_r12_m10_a65_ds`, forward translucency) from inside. Next: capture with that light off, and
test the order in which the glass and the core are blended (compare `rack_glass.py`, #2574).
