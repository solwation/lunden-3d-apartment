# Unreal appearance choices

Windows Unreal Engine 5.8.4-58902052, D3D12 Play in Editor on `L_Lunden`. Web reference `39ea048e` with the same avatar sources as the tested checkout `e7338066`. The [test result](result.json) records 25 menu choices exercised with 65 button actions. The selected look was saved, included in the presence frame, and applied with the same parts, colours and scale to the player body, mirror avatar and synthetic peer.

![Utseende menu during the D3D12 test](look-menu.png)

The hall reflection itself was black in hidden PIE (#2948). The test inspected the mirror avatar's state directly. The `Invalid Lod 0` warning was reproduced for the full-beard shell assets 011 and 013. Every triangle in both source GLBs has zero area. Asset 013 reported zero LOD0 vertices and sections in Unreal, while the moustache reference had 119 vertices and one section. The web uses a shader for the dense beard. The full beard can be selected and saved in Unreal, but its dense surface still needs an Unreal material or renderable mesh.
