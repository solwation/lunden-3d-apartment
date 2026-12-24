"""#2713: the flashlight in another player's hand (src/ghostprops.js flashlight, src/ghosts.js carryPose).

The web shares only what is held, `hi` (src/heldcategory.js, main.js `hi: player.riding ? '' : heldCategory(heldItem())`):
'flashlight' while the lamp is in the hand, nothing when it is pocketed or put back. There is no on/off state on the wire,
so the web draws every holder's lamp with its pale lit lens (0xfff3c4). The launcher gives the game one "i" row per figure
(unreal/Launcher/PlayerRoom.cs PeerHeld); BP_LundenPeer:

  * ShowHeld(Key), from the receiver's ReadHeld: shows the lamp while Key is "flashlight": the web ghost's three parts (a
    dark body 3.8 cm across and 13 cm long, a grey head 4.5 cm long, the lit lens 5.2 cm across) and a real spot light
    with the local lamp's beam (measurements interaction.flashlight: candelas, range, cone, tint). Unreal may be better
    than the web (docs/development/unreal.md): the web lights nothing from another player's lamp, Unreal shows the cone
    the lit lens implies. The remote beam casts shadows, so another player's lamp does not light rooms through walls.
  * TorchStep(), every tick after FishingStep: the lamp sits in the figure's right hand, the same hand point as the
    remote fishing rod (peer_fishing.HAND_CM), and points where the player looks: the body's yaw and the look pitch
    (carryPose tilts a torch with the gaze pitch).

#2715: the same for a weapon, the web's `h` (the launcher's "i" row "nerf"): ShowHeld("nerf") shows the ghost's blaster
(src/ghostprops.js nerf: blasterModel(TOYS.nerf.models[0] 'pistol', colours[0], accents[0]) held at TOYS.nerf.grip) as five
boxes and tubes in its colours: the orange body, the white side panels, the dark grip, the grey barrel and the orange muzzle;
TorchStep holds it out where the web's aimPose puts a long weapon's right hand (AIM_CM) and tilts it with the gaze pitch.
Simplified from the web's extruded outline.

#3079: the other weapons the same way (ShowHeld "wand", "saber", "bow", "rifle", "ball"): each a few boxes, tubes and a sphere
in the ghost prop's colours (src/ghostprops.js: wandModel in TOYS.wands.colors[0] with its star, the saber's hilt and its lit
blade 0x7fe3ff, the bow upright with its string, the AK-47's dark body, wooden stock and magazine, the orange ball), held out at
AIM_CM like the blaster. Simplified from the web's models. SwingProp() starts the ghost's saber cut (src/ghosts.js swing,
SWING s): TorchStep sweeps the saber across the body (0.45 m and a turn, sin of the cut) as the web's hand target does.

#2348 (peer_held.py): the figure's arm now takes the web's carry pose and the lamp follows its wrist; weapons still
hang from a hanging arm (the web's aimPose is not ported).
"""

import json
from pathlib import Path

import unreal as u

import tracked_assets
import player_parts as pp
from peer_fishing import HAND_CM

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
MEASUREMENTS = PROJECT / "Import/measurements.json"
PEER = "/Game/Lunden/Network/BP_LundenPeer"
MATERIAL = "/Game/Lunden/Network/M_LundenPeerTorch"
VARIABLES = {"Holding": pp.STRING, "SwingT": pp.REAL, "SwingStamp": pp.REAL}
FUNCTIONS = ("ShowHeld", "TorchStep", "SwingProp")
# #3079: the weapons another player can hold (the launcher's PeerHeld.Weapons: COMBAT.weapons but the suit's web)
ARMED = ("nerf", "wand", "saber", "bow", "rifle", "ball")
SPHERE = "/Engine/BasicShapes/Sphere"  # 100 cm across, centred
SWING = 0.35  # s, src/ghosts.js SWING (the saber's cut)
SWING_CM, SWING_YAW = 45.0, 50.0  # the hand's sweep across (ghosts.js hands.R.at[0] += 0.45 sw) and the blade's turn with it (*guess*)
# #3079: the other weapons held out at AIM_CM (name, shape, ahead, up, (length, width, height) cm, colour, glow); src/ghostprops.js
WEAPONS = {
    "wand": (("WandStick", "tube", 14.0, 0.0, (28.0, 1.2, 1.2), 0xff7ad0, 0.0), ("WandStar", "sphere", 29.0, 0.0, (4.5, 4.5, 4.5), 0xffe066, 0.6)),
    "saber": (("SaberHilt", "tube", 2.0, 0.0, (30.0, 3.6, 3.6), 0x3a3d42, 0.0),
              ("SaberBlade", "tube", 62.0, 0.0, (90.0, 3.2, 3.2), 0x7fe3ff, 3.0)),
    "bow": (("BowLimb", "box", 6.0, 0.0, (2.5, 2.5, 118.0), 0x7a4a24, 0.0), ("BowString", "box", -2.0, 0.0, (0.4, 0.4, 116.0), 0xe8e2d0, 0.0),
            ("BowGrip", "box", 6.0, 0.0, (3.5, 3.5, 12.0), 0x2f2a26, 0.0)),
    "rifle": (("RifleBody", "box", 14.0, 2.0, (42.0, 5.0, 8.0), 0x2b2c2e, 0.0), ("RifleStock", "box", -16.0, 0.0, (24.0, 4.0, 9.0), 0x8b4a22, 0.0),
              ("RifleGuard", "box", 28.0, 1.0, (16.0, 5.4, 6.0), 0x8b4a22, 0.0), ("RifleMag", "box", 16.0, -8.0, (5.0, 3.0, 15.0), 0x2b2c2e, 0.0),
              ("RifleBarrel", "tube", 46.0, 3.0, (24.0, 2.0, 2.0), 0x2b2c2e, 0.0)),
    "ball": (("BallSphere", "sphere", 8.0, 0.0, (24.0, 24.0, 24.0), 0xd8641e, 0.0),),
}
CYLINDER = "/Engine/BasicShapes/Cylinder"  # 100 cm across and tall, centred, along +Z
# src/ghostprops.js flashlight: [radius, length, forward offset of the centre, colour, glow] in centimetres; the prop is
# 2 cm above the hand and points along -z (Unreal: +X)
PARTS = (("TorchBody", 1.9, 13.0, 10.0, 0x2a2d31, 0.0), ("TorchHead", 2.55, 4.5, 18.5, 0x8a8f94, 0.0),
         ("TorchLens", 2.6, 0.4, 21.0, 0xfff3c4, 1.0))
UP_CM = 2.0
CUBE = "/Engine/BasicShapes/Cube"  # 100 cm, centred
# #2715: the pistol blaster of src/toys.js blasterModel, about its grip (cm: ahead, up; size: length, width, height; colour)
BLASTER = (("BlasterBody", "box", 9.0, 9.2, (25.0, 4.2, 6.4), 0xff7a1a), ("BlasterSide", "box", 14.3, 9.3, (12.5, 4.6, 4.2), 0xf2f2f2),
           ("BlasterGrip", "box", 0.0, 0.0, (3.0, 4.8, 7.5), 0x2f3338), ("BlasterBarrel", "tube", 22.8, 9.2, (4.5, 2.6, 2.6), 0x2f3338),
           ("BlasterMuzzle", "tube", 25.6, 9.2, (1.8, 3.2, 3.2), 0xff7a1a))
# where the web holds a long weapon (src/config.js AVATAR_AIM.kinds.long, byWeapon.nerf): the right hand y0 1.36 m up, reach
# 0.34 m + 0.06 ahead, x 0.1 m to the right; the Unreal figure's arm still hangs (the aim pose is not ported), the blaster is
# held out there all the same, as the web shows it
AIM_CM = (40.0, 10.0, 136.0)


def spec():
    """measurements interaction.flashlight (the local lamp's beam), or the web's TOYS.flashlight when the export lacks it."""
    try:
        return json.loads(MEASUREMENTS.read_text(encoding="utf-8"))["interaction"]["flashlight"]
    except (OSError, KeyError, ValueError):
        return {"intensityCd": 9, "rangeCm": 1400, "outerDeg": 24.06, "innerDeg": 13.24, "tint": 0xfff0d6}


def linear(hex_value):
    def channel(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return u.LinearColor(channel(hex_value >> 16), channel((hex_value >> 8) & 255), channel(hex_value & 255), 1.0)


def material():
    """A lit colour with an optional glow, the parts set their own Color and Glow (tracked beside BP_LundenPeer)."""
    assets, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    mat = assets.load_asset(MATERIAL) if assets.does_asset_exist(MATERIAL) else None
    if mat is not None and tracked_assets.locked_out(MATERIAL):
        return mat  # (committed, without its LFS lock: used as it is)
    if mat is None:
        folder, name = MATERIAL.rsplit("/", 1)
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    else:
        mel.delete_all_material_expressions(mat)
    color = mel.create_material_expression(mat, u.MaterialExpressionVectorParameter, -500, 0)
    color.set_editor_property("parameter_name", "Color")
    color.set_editor_property("default_value", u.LinearColor(0.02, 0.02, 0.02, 1))
    glow = mel.create_material_expression(mat, u.MaterialExpressionScalarParameter, -500, 250)
    glow.set_editor_property("parameter_name", "Glow")
    glow.set_editor_property("default_value", 0.0)
    times = mel.create_material_expression(mat, u.MaterialExpressionMultiply, -250, 200)
    mel.connect_material_expressions(color, "", times, "A")
    mel.connect_material_expressions(glow, "", times, "B")
    rough = mel.create_material_expression(mat, u.MaterialExpressionConstant, -250, 400)
    rough.set_editor_property("r", 0.4)
    metal = mel.create_material_expression(mat, u.MaterialExpressionConstant, -250, 500)
    metal.set_editor_property("r", 0.5)
    mel.connect_material_property(color, "", u.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(times, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(metal, "", u.MaterialProperty.MP_METALLIC)
    mel.recompile_material(mat)
    if not assets.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + MATERIAL)
    return mat


def components(component, parent_of):
    """The lamp under the figure's root: hidden, no collision; the parts and the beam are children of Torch."""
    torch = component("Torch", u.SceneComponent)
    torch.set_editor_property("visible", False)
    torch.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    torch.set_editor_property("relative_location", u.Vector(*HAND_CM))
    mat, mesh = material(), u.EditorAssetLibrary.load_asset(CYLINDER)
    for name, radius, length, ahead, _, _ in PARTS:
        part = component(name, u.StaticMeshComponent, parent_of("Torch"))
        part.set_editor_property("static_mesh", mesh)
        part.set_material(0, mat)
        part.set_editor_property("visible", False)
        part.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        part.set_editor_property("cast_shadow", False)  # (it would shade its own beam)
        part.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        part.set_editor_property("relative_location", u.Vector(ahead, 0, UP_CM))
        part.set_editor_property("relative_rotation", u.Rotator(roll=0.0, pitch=-90.0, yaw=0.0))  # the cylinder's +Z ahead
        part.set_editor_property("relative_scale3d", u.Vector(2 * radius / 100, 2 * radius / 100, length / 100))
    data = spec()
    beam = component("TorchBeam", u.SpotLightComponent, parent_of("Torch"))
    beam.set_editor_properties({"mobility": u.ComponentMobility.MOVABLE, "intensity_units": u.LightUnits.CANDELAS,
                                "intensity": float(data["intensityCd"]), "attenuation_radius": float(data["rangeCm"]),
                                "inner_cone_angle": float(data["innerDeg"]), "outer_cone_angle": float(data["outerDeg"]),
                                "cast_shadows": True, "use_inverse_squared_falloff": True,
                                "light_color": u.Color(r=data["tint"] >> 16, g=(data["tint"] >> 8) & 255, b=data["tint"] & 255, a=255)})
    beam.set_editor_property("relative_location", u.Vector(21.5, 0, UP_CM))
    beam.set_visibility(False)
    blaster = component("Blaster", u.SceneComponent)
    blaster.set_editor_property("visible", False)
    blaster.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    blaster.set_editor_property("relative_location", u.Vector(*AIM_CM))
    cube = u.EditorAssetLibrary.load_asset(CUBE)
    for name, shape, ahead, up, (length, width, height), _ in BLASTER:
        part = component(name, u.StaticMeshComponent, parent_of("Blaster"))
        part.set_editor_property("static_mesh", cube if shape == "box" else mesh)
        part.set_material(0, mat)
        part.set_editor_property("visible", False)
        part.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        part.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        part.set_editor_property("relative_location", u.Vector(ahead, 0, up))
        if shape == "box":
            part.set_editor_property("relative_scale3d", u.Vector(length / 100, width / 100, height / 100))
        else:  # the cylinder's +Z ahead
            part.set_editor_property("relative_rotation", u.Rotator(roll=0.0, pitch=-90.0, yaw=0.0))
            part.set_editor_property("relative_scale3d", u.Vector(width / 100, height / 100, length / 100))
    sphere = u.EditorAssetLibrary.load_asset(SPHERE)
    for key, parts in WEAPONS.items():  # #3079: the other weapons, one scene each, held where the blaster is
        holder = component(key.capitalize(), u.SceneComponent)
        holder.set_editor_property("visible", False)
        holder.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        holder.set_editor_property("relative_location", u.Vector(*AIM_CM))
        for name, shape, ahead, up, (length, width, height), _, _ in parts:
            part = component(name, u.StaticMeshComponent, parent_of(key.capitalize()))
            part.set_editor_property("static_mesh", {"box": cube, "tube": mesh, "sphere": sphere}[shape])
            part.set_material(0, mat)
            part.set_editor_property("visible", False)
            part.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            part.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
            part.set_editor_property("relative_location", u.Vector(ahead, 0, up))
            if shape == "tube":  # (the cylinder's +Z ahead)
                part.set_editor_property("relative_rotation", u.Rotator(roll=0.0, pitch=-90.0, yaw=0.0))
                part.set_editor_property("relative_scale3d", u.Vector(width / 100, height / 100, length / 100))
            else:
                part.set_editor_property("relative_scale3d", u.Vector(length / 100, width / 100, height / 100))


def install(bp):
    pp.variables(bp, VARIABLES)
    g, p = pp.function(bp, "ShowHeld", [("Key", pp.STRING)])
    g.branch(g.op("Not_PreBool", A=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=p["Key"], B=g.get("Holding"))))
    g.set("Holding", p["Key"])
    g.run(pp.class_path(PEER) + ":PickHeld", Key=p["Key"])  # #2348: peer_held.py
    g.run(pp.class_path(PEER) + ":HoldArms", On=g.op("Not_PreBool", A=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=p["Key"], B="")))  # #2348
    shown = g.pure("KismetStringLibrary:EqualEqual_StrStr", A=p["Key"], B="flashlight")
    for name, _, _, _, colour, glow in PARTS:
        part = g.get(name)
        c = linear(colour)
        g.run("MeshComponent:SetVectorParameterValueOnMaterials", part, ParameterName="Color",
              ParameterValue=g.op("MakeVector", X=c.r, Y=c.g, Z=c.b))
        g.run("MeshComponent:SetScalarParameterValueOnMaterials", part, ParameterName="Glow", ParameterValue=glow)
    g.run("SceneComponent:SetVisibility", g.get("Torch"), bNewVisibility=shown, bPropagateToChildren=True)
    for name, _, _, _, _, colour in BLASTER:
        c = linear(colour)
        g.run("MeshComponent:SetVectorParameterValueOnMaterials", g.get(name), ParameterName="Color",
              ParameterValue=g.op("MakeVector", X=c.r, Y=c.g, Z=c.b))
    g.run("SceneComponent:SetVisibility", g.get("Blaster"), bNewVisibility=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=p["Key"], B="nerf"),
          bPropagateToChildren=True)
    for key, parts in WEAPONS.items():  # #3079
        for name, _, _, _, _, colour, glow in parts:
            c = linear(colour)
            g.run("MeshComponent:SetVectorParameterValueOnMaterials", g.get(name), ParameterName="Color",
                  ParameterValue=g.op("MakeVector", X=c.r, Y=c.g, Z=c.b))
            g.run("MeshComponent:SetScalarParameterValueOnMaterials", g.get(name), ParameterName="Glow", ParameterValue=glow)
        g.run("SceneComponent:SetVisibility", g.get(key.capitalize()), bNewVisibility=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=p["Key"], B=key),
              bPropagateToChildren=True)

    # SwingProp(): src/ghosts.js swing (another player's saber cut, from BP_LundenNerf's remote 'saber' shot)
    g, _ = pp.function(bp, "SwingProp")
    g.set("SwingT", SWING)
    g.set("SwingStamp", g.pure("GameplayStatics:GetTimeSeconds"))

    g, _ = pp.function(bp, "TorchStep")
    g.branch(g.op("Not_PreBool", A=g.pure("KismetStringLibrary:IsEmpty", InString=g.get("Holding"))))
    figure = g.get("Figure")
    figure_yaw = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("SceneComponent:K2_GetComponentRotation", figure)), "Yaw")
    aim = g.op("MakeRotator", Pitch=g.get("ViewPitch"), Yaw=figure_yaw)
    hand = g.op("TransformLocation", T=g.pure("SceneComponent:K2_GetComponentToWorld", figure),
                Location=g.op("MakeVector", X=HAND_CM[0], Y=HAND_CM[1], Z=HAND_CM[2]))
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", g.get("Torch"), NewLocation=hand, NewRotation=aim, bSweep=False, bTeleport=True)
    held_out = g.op("TransformLocation", T=g.pure("SceneComponent:K2_GetComponentToWorld", figure),
                    Location=g.op("MakeVector", X=AIM_CM[0], Y=AIM_CM[1], Z=AIM_CM[2]))
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", g.get("Blaster"), NewLocation=held_out, NewRotation=aim, bSweep=False, bTeleport=True)
    for key in WEAPONS:
        if key == "saber":
            continue
        g.run("SceneComponent:K2_SetWorldLocationAndRotation", g.get(key.capitalize()), NewLocation=held_out, NewRotation=aim, bSweep=False, bTeleport=True)
    # #3079: the saber, swept across during a cut (sw = sin((1 - SwingT / SWING) pi), SwingT counting down from SwingProp)
    left = g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=SWING, B=g.op("Subtract_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("SwingStamp"))))
    left = g.op("SelectFloat", A=left, B=0.0, bPickA=g.op("Greater_DoubleDouble", A=g.get("SwingT"), B=0.0))
    sw = g.op("Sin", A=g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=1.0, B=g.op("Divide_DoubleDouble", A=left, B=SWING)), B=3.141592653589793))
    sw = g.op("SelectFloat", A=sw, B=0.0, bPickA=g.op("Greater_DoubleDouble", A=left, B=0.0))
    cut = g.op("TransformLocation", T=g.pure("SceneComponent:K2_GetComponentToWorld", figure),
               Location=g.op("MakeVector", X=AIM_CM[0], Y=g.op("Subtract_DoubleDouble", A=AIM_CM[1], B=g.op("Multiply_DoubleDouble", A=sw, B=SWING_CM)),
                             Z=g.op("Add_DoubleDouble", A=AIM_CM[2], B=g.op("Multiply_DoubleDouble", A=sw, B=10.0))))
    turned = g.op("MakeRotator", Pitch=g.get("ViewPitch"), Yaw=g.op("Subtract_DoubleDouble", A=figure_yaw, B=g.op("Multiply_DoubleDouble", A=sw, B=SWING_YAW)))
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", g.get("Saber"), NewLocation=cut, NewRotation=turned, bSweep=False, bTeleport=True)
    g.set("SwingT", left)
