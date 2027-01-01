"""#3233: the Spider-Man suit on another player (src/ghosts.js `this.avatar.setSuit(sp)`, src/avatar.js setSuit).

The web shares only `sp` in the player's state; the launcher gives the game one "sp" row per shown figure (id, 1 / 0,
unreal/Launcher/PlayerRoom.cs). The web keeps the figure's geometry and changes its material: blue all over, red head,
hands, knees and feet, the printed atlas (spidersuit.js topTexture: tools/unreal-engine/spider-top.png) on the torso and
its mask band on the head's front; every part that is not clothing, head or neck (hair, eyes, brows, glasses, hats,
jewellery) collapses. Here:

  * M_LundenPeerSuit (masked, beside BP_LundenPeer) draws that from what the pieces carry (avatar-parts.mjs): the vertex
    colour's r / g (torso / red), UV2.y (facePart and the head's role) and the bind position (UV0.y, UV3). The mapping is
    avatar-parts.json "suit". Not carried: the clothing's WPO (breathing, mouth) of M_LundenLook;
  * #3233: the web's flattened nose (noseVertexGLSL: under uSuit the nose's sliders and form are off and its height goes
    back into the face): while on, the morph suit_nose (avatar-parts.mjs) at 1 and the nose's slider and form morphs at 0;
    once off, the look's ShapeLook puts its own back;
  * BP_LundenPeer ShowSuit(On) and SuitStep() (every tick): while on, the figure's pieces wear the suit's material (the
    look puts its own back whenever it dresses anew: weather's outerwear, a changed appearance); once off, its own again;
  * BPC_LundenNetworkPeers ReadSuit (build_network_peers.py).
"""
import json
from pathlib import Path

import unreal as u

import player_parts as pp
import tracked_assets

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
PARTS_FILE = REPO / "tools/unreal-engine/avatar-parts.json"
PNG = REPO / "tools/unreal-engine/spider-top.png"
FOLDER = "/Game/Lunden/Network"
TEXTURE, MATERIAL = FOLDER + "/T_LundenPeerSpiderTop", FOLDER + "/M_LundenPeerSuit"
TAG = "Lunden.PeerSuit"
VARIABLES = {"SuitOn": pp.BOOL, "Suited": pp.BOOL,
             "SuitMaterial": pp.BP.get_object_reference_type(u.MaterialInterface.static_class())}
FUNCTIONS = ("ShowSuit", "WearPieces", "SuitStep")
A, S = "KismetArrayLibrary:", "KismetStringLibrary:"

# One sample for both parts of the atlas: the role is constant per triangle, so the uv never jumps inside one.
COLOUR = """float m = floor(UV2.y + 0.001);
float headRole = floor(m / 512.0);
float torso = step(0.5, VC.r);
float2 uvT = float2(UV3.x / {width} + 0.5, 1.0 - (UV3.y - {torsoY}) / {torsoTop} * (1.0 - {mask}));
float2 uvH = float2((UV3.x - {minX}) / {sizeX}, {mask} - (UV3.y - {minY}) / {sizeY} * {mask});
float3 print = Texture2DSample(Top, TopSampler, saturate(torso > 0.5 ? uvT : uvH)).rgb;
if (torso > 0.5) return print;
if (headRole > 0.5) return UV0.y > {front} ? print : float3({red});
return VC.g > 0.5 ? float3({red}) : float3({blue});"""
# src/avatar.js faceShape under uSuit: a part (facePart above 0, not a finger) other than the head and the neck collapses
MASK = """float m = floor(UV2.y + 0.001);
float part = m - 256.0 * floor(m / 256.0);
return (part > 0.5 && part < 99.5 && abs(part - 1.0) > 0.5 && abs(part - 2.0) > 0.5) ? 0.0 : 1.0;"""


NOSE_MORPH = "suit_nose"


def nose_morphs():
    """#3233: (morph, weight) while the suit is on: suit_nose 1, the nose's sliders (face_nose_*) and forms 0."""
    shape = json.loads(PARTS_FILE.read_text(encoding="utf-8"))["shape"]
    sliders = [m["name"] for m in shape["face"]["morphs"] if m["name"].startswith("face_nose")]
    forms = [m["name"] for m in shape["forms"]["nose"]["morphs"]]
    if len(sliders) != 2 or not forms:
        raise RuntimeError("avatar-parts.json: the nose's morphs changed")
    return [(NOSE_MORPH, 1.0)] + [(name, 0.0) for name in sliders + forms]


def spec():
    return json.loads(PARTS_FILE.read_text(encoding="utf-8"))["suit"]


def stamp_bytes():
    return Path(__file__).read_bytes() + json.dumps(spec(), sort_keys=True).encode() + PNG.read_bytes()


def linear(hex_value):
    def channel(i):
        c = int(hex_value[i:i + 2], 16) / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return ", ".join(f"{channel(i):.6f}" for i in (1, 3, 5))


def texture():
    assets = u.EditorAssetLibrary
    tex = assets.load_asset(TEXTURE) if assets.does_asset_exist(TEXTURE) else None
    if tex is not None and tracked_assets.locked_out(TEXTURE):
        return tex
    task = u.AssetImportTask()
    task.filename = str(PNG)
    task.destination_path = FOLDER
    task.destination_name = TEXTURE.rsplit("/", 1)[1]
    task.automated = True
    task.replace_existing = True
    task.save = False
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = assets.load_asset(TEXTURE)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError("Expected the imported " + TEXTURE)
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    if not assets.save_loaded_asset(tex, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + TEXTURE)
    return tex


def material():
    assets, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    mat = assets.load_asset(MATERIAL) if assets.does_asset_exist(MATERIAL) else None
    if mat is not None and tracked_assets.locked_out(MATERIAL):
        return mat
    tex = texture()
    if mat is None:
        folder, name = MATERIAL.rsplit("/", 1)
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    else:
        mel.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_morph_targets", True)  # #3233: the core piece's morphs (the build, the face, suit_nose)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    s = spec()
    values = {"width": s["torsoWidth"], "torsoY": s["torsoY"], "torsoTop": s["torsoTop"], "mask": s["mask"],
              "minX": s["headMin"][0], "minY": s["headMin"][1], "sizeX": s["headSize"][0], "sizeY": s["headSize"][1],
              "front": s["headFront"], "red": linear(s["red"]), "blue": linear(s["blue"])}

    def node(cls, y, **props):
        made = mel.create_material_expression(mat, cls, -700, y)
        for key, value in props.items():
            made.set_editor_property(key, value)
        return made

    uvs = {i: node(u.MaterialExpressionTextureCoordinate, i * 80, coordinate_index=i) for i in (0, 2, 3)}
    vc = node(u.MaterialExpressionVertexColor, 340)
    top = node(u.MaterialExpressionTextureObject, 440, texture=tex)

    def custom(code, kind, inputs, y):
        made = mel.create_material_expression(mat, u.MaterialExpressionCustom, -350, y)
        made.set_editor_property("code", code)
        made.set_editor_property("output_type", kind)
        pins = []
        for name in inputs:
            pin = u.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        made.set_editor_property("inputs", pins)
        return made

    def wire(source, output, target, name):
        if not mel.connect_material_expressions(source, output, target, name):
            raise RuntimeError(f"Could not wire {name} in {MATERIAL}")

    colour = custom(COLOUR.format(**values), u.CustomMaterialOutputType.CMOT_FLOAT3, ("UV0", "UV2", "UV3", "VC", "Top"), 0)
    for i in (0, 2, 3):
        wire(uvs[i], "", colour, f"UV{i}")
    wire(vc, "", colour, "VC")
    wire(top, "", colour, "Top")
    opacity = custom(MASK, u.CustomMaterialOutputType.CMOT_FLOAT1, ("UV2",), 400)
    wire(uvs[2], "", opacity, "UV2")
    rough = node(u.MaterialExpressionConstant, 600, r=float(s["roughness"]))
    for source, prop in ((colour, u.MaterialProperty.MP_BASE_COLOR), (opacity, u.MaterialProperty.MP_OPACITY_MASK),
                         (rough, u.MaterialProperty.MP_ROUGHNESS)):
        if not mel.connect_material_property(source, "", prop):
            raise RuntimeError("Could not wire " + MATERIAL)
    mel.recompile_material(mat)
    if not assets.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + MATERIAL)
    return mat


def defaults(cdo):
    cdo.set_editor_property("SuitMaterial", material())


def install(bp, peer_path, rig, rig_path, look_path, child_actor):
    pp.variables(bp, VARIABLES)
    g, p = pp.function(bp, "ShowSuit", [("On", pp.BOOL)])
    g.set("SuitOn", p["On"])

    # WearPieces(Material): the material on the figure's core and pieces
    g, p = pp.function(bp, "WearPieces", [("Material", VARIABLES["SuitMaterial"])])
    if rig:
        avatar = child_actor(g, rig)
        clothing = g.get("Look", pp.class_path(rig_path), avatar)
        g.run("PrimitiveComponent:SetMaterial", g.get("Figure", pp.class_path(look_path), clothing), ElementIndex=0, Material=p["Material"])
        piece, _, done = g.loop(g.get("PieceComps", pp.class_path(look_path), clothing))
        g.run("PrimitiveComponent:SetMaterial", piece, ElementIndex=0, Material=p["Material"])
        # #3482: the grown hair keeps its own material and goes away under the suit, as the web's head does
        g.exec = done
        own = g.op("EqualEqual_ObjectObject", A=p["Material"], B=g.get("Mat", pp.class_path(look_path), clothing))
        hair, _, _ = g.loop(g.get("HairComps", pp.class_path(look_path), clothing))
        g.run("PrimitiveComponent:SetMaterial", hair, ElementIndex=0, Material=g.get("HairMat", pp.class_path(look_path), clothing))
        g.run("SceneComponent:SetVisibility", hair, bNewVisibility=own, bPropagateToChildren=False)

    # SuitStep(): the suit's material while on; the look's own once after
    g, _ = pp.function(bp, "SuitStep")
    if not rig:
        return
    g.branch(g.op("BooleanOR", A=g.get("SuitOn"), B=g.get("Suited")))
    # #3530: the suit's pattern lies on the earlier figure, so Foundry's person gives way to it while the suit is on
    turned = g.branch(g.op("NotEqual_BoolBool", A=g.get("SuitOn"), B=g.get("Suited")))
    clothing = g.get("Look", pp.class_path(rig_path), child_actor(g, rig))
    g.set("PersonOff", g.get("SuitOn"), pp.class_path(look_path), clothing)
    g.run(pp.class_path(look_path) + ":ApplyLook", clothing, Code=g.get("LookCode", pp.class_path(look_path), clothing))
    suited = g.set("Suited", g.get("SuitOn"))
    pp.link(turned, pp.inp(suited, "execute"))
    off = g.branch(g.get("SuitOn"))
    own = pp.class_path(peer_path) + ":WearPieces"
    g.run(own, Material=g.get("SuitMaterial"))
    for name, value in nose_morphs():
        avatar = child_actor(g, rig)
        figure = g.get("Figure", pp.class_path(look_path), g.get("Look", pp.class_path(rig_path), avatar))
        g.run("SkeletalMeshComponent:SetMorphTarget", figure, MorphTargetName=name, Value=value, bRemoveZeroWeight=False)
    plain = g.fork(off, 400)
    avatar = child_actor(plain, rig)
    clothing = plain.get("Look", pp.class_path(rig_path), avatar)
    plain.branch(plain.op("Less_IntInt", A=plain.get("PersonFigure", pp.class_path(look_path), clothing), B=0))  # (ApplyLook has dressed the person)
    plain.run(own, Material=plain.get("Mat", pp.class_path(look_path), clothing))
    plain.run("SkeletalMeshComponent:SetMorphTarget", plain.get("Figure", pp.class_path(look_path), clothing),
              MorphTargetName=NOSE_MORPH, Value=0.0, bRemoveZeroWeight=False)
    plain.run(pp.class_path(look_path) + ":ShapeLook", clothing)
