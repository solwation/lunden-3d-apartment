"""#2348: the "Skriver…" bubble over our own mirror image while we type in the chat (src/ghosts.js mirrorTyping, #743).

The web draws one shared sprite atlas (src/mirrortyping.js: twelve phases of the three dots) over the mirror image's head
while the chat is open, a key came within CHAT.typingMs and the room is connected (src/chat.js ghosts.mirrorTyping).
tools/unreal-engine/export-mirror-typing.mjs bakes that atlas to mirror-typing/MirrorTyping.png and its layout, sprite size
and anchor to mirror-typing/mirror-typing.json.

  T_LundenMirrorTyping   the atlas (no mipmaps, clamped, as the web's CanvasTexture)
  M_LundenMirrorTyping   unlit translucent: the phase floor(frac(Time / period) x frames) picks the atlas cell (the web
                         moves the UV offset from performance.now() the same way)

BP_LundenMirror (build_avatar_looks.py) gets TypingStep(), every Update: a MaterialBillboardComponent seen only by scene
captures (the mirror), on the mirror figure's root at GHOSTS.tagY + (tall - 1) x 1.8 m (the figure's HeightScale), the
web sprite's GHOSTS.tagWidth x tagHeight, shown while WBP_LundenSharedChat.IsTyping (shared_chat_widget.py: set by a
key in the open chat, off when sent, closed, or when the room is gone) and its LastKey is at most CHAT.typingMs old.
"""
import hashlib
import json
from pathlib import Path

import unreal as u

import player_parts as pp

SPEC = Path(__file__).resolve().parents[1] / "mirror-typing"
FOLDER = "/Game/Lunden/Avatar/Looks"
TEXTURE = FOLDER + "/T_LundenMirrorTyping"
MATERIAL = FOLDER + "/M_LundenMirrorTyping"
FLAG = "Lunden.MirrorTyping"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
CHAT = "/Game/Lunden/Network/Shared/WBP_LundenSharedChat"
FUNCTIONS = ("TypingStep",)
VARIABLES = {"TypingBubble": pp.BP.get_object_reference_type(u.MaterialBillboardComponent.static_class()),
             "TypingShown": pp.BOOL}
ASSETS, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary


def spec():
    return json.loads((SPEC / "mirror-typing.json").read_text(encoding="utf-8"))


def stamp_bytes():
    return (Path(__file__).read_bytes().replace(b"\r\n", b"\n") + (SPEC / "mirror-typing.json").read_bytes().replace(b"\r\n", b"\n")
            + hashlib.sha256((SPEC / "MirrorTyping.png").read_bytes()).hexdigest().encode())


def texture():
    source = SPEC / "MirrorTyping.png"
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    asset = ASSETS.load_asset(TEXTURE) if ASSETS.does_asset_exist(TEXTURE) else None
    if isinstance(asset, u.Texture2D) and ASSETS.get_metadata_tag(asset, FLAG) == digest:
        return asset
    task = u.AssetImportTask()
    task.filename = str(source)
    task.destination_path = FOLDER
    task.destination_name = TEXTURE.rsplit("/", 1)[1]
    task.automated = True
    task.replace_existing = True
    task.save = False
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset = ASSETS.load_asset(TEXTURE)
    if not isinstance(asset, u.Texture2D):
        raise RuntimeError("Expected an imported Texture2D at " + TEXTURE)
    asset.set_editor_property("srgb", True)
    asset.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)  # (generateMipmaps = false)
    asset.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    for axis in ("address_x", "address_y"):
        asset.set_editor_property(axis, u.TextureAddress.TA_CLAMP)
    ASSETS.set_metadata_tag(asset, FLAG, digest)
    if not ASSETS.save_asset(TEXTURE, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + TEXTURE)
    return asset


def material():
    s = spec()
    atlas = texture()
    stamp = hashlib.sha256(stamp_bytes()).hexdigest()
    mat = ASSETS.load_asset(MATERIAL) if ASSETS.does_asset_exist(MATERIAL) else None
    if isinstance(mat, u.Material) and ASSETS.get_metadata_tag(mat, FLAG) == stamp:
        return mat
    if mat is None:
        folder, name = MATERIAL.rsplit("/", 1)
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    else:
        MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("two_sided", True)
    uv = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1000, 0)
    time = MEL.create_material_expression(mat, u.MaterialExpressionTime, -1000, 150)
    cell = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -760, 0)
    # src/ghosts.js mirrorTyping: frame = floor(now mod period / period x frames), column frame % columns, row frame / columns
    # (the canvas's top row first: Unreal's V runs down the picture as the canvas's y does)
    cell.set_editor_property("code", f"float f = min(floor(frac(T / {float(s['period'])}) * {int(s['frames'])}), {int(s['frames']) - 1});\n"
                                     f"float2 c = float2(fmod(f, {int(s['columns'])}), floor(f / {int(s['columns'])}));\n"
                                     f"return (saturate(UV) + c) / float2({int(s['columns'])}, {int(s['rows'])});")
    cell.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
    pins = []
    for name in ("UV", "T"):
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    cell.set_editor_property("inputs", pins)
    for source, name in ((uv, "UV"), (time, "T")):
        if not MEL.connect_material_expressions(source, "", cell, name):
            raise RuntimeError("Could not wire " + name + " in " + MATERIAL)
    sample = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -500, 0)
    sample.set_editor_property("parameter_name", "Atlas")
    sample.set_editor_property("texture", atlas)
    if not MEL.connect_material_expressions(cell, "", sample, "UVs"):
        raise RuntimeError("Could not wire the atlas UV in " + MATERIAL)
    if not (MEL.connect_material_property(sample, "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
            and MEL.connect_material_property(sample, "A", u.MaterialProperty.MP_OPACITY)):
        raise RuntimeError("Could not wire " + MATERIAL)
    MEL.recompile_material(mat)
    ASSETS.set_metadata_tag(mat, FLAG, stamp)
    if not ASSETS.save_asset(MATERIAL, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + MATERIAL)
    return mat


def install(bp, mirror_class, rig_path):
    """TypingStep() on BP_LundenMirror; its Update calls it."""
    s = spec()
    mat = material()
    pp.variables(bp, VARIABLES)
    me = mirror_class + ":"
    rig = pp.class_path(rig_path)
    valid = "KismetSystemLibrary:IsValid"
    bubble_cls = "/Script/Engine.MaterialBillboardComponent"

    g, _ = pp.function(bp, "TypingStep")
    g.branch(g.pure(valid, Object=g.get("Avatar")))
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    # (made once: the bubble, seen only by the mirror's capture)
    make = g.fork(pp.out(seq, "then_0"), g.y + 300)
    make.branch(make.op("Not_PreBool", A=make.pure(valid, Object=make.get("TypingBubble"))))
    added = make.node_of("Actor:AddComponentByClass", Class=bubble_cls, bManualAttachment=True,
                         RelativeTransform=make.op("MakeTransform", Scale="1,1,1"))
    comp = make.cast(pp.out(added, "ReturnValue"), ["CastToActorComponent"], u.ActorComponent.static_class(),
                     u.MaterialBillboardComponent.static_class())
    make.set("TypingBubble", comp)
    # (the quad spans BaseSizeY either side along the view's right and BaseSizeX along its up: MaterialBillboardComponent.cpp)
    make.run("MaterialBillboardComponent:AddElement", make.get("TypingBubble"), Material=mat.get_path_name(), bSizeIsInScreenSpace=False,
             BaseSizeX=float(s["height"]) * 50.0, BaseSizeY=float(s["width"]) * 50.0)
    make.run("PrimitiveComponent:SetVisibleInSceneCaptureOnly", make.get("TypingBubble"), bValue=True)
    make.run("PrimitiveComponent:SetCollisionEnabled", make.get("TypingBubble"), NewType="NoCollision")
    make.run("PrimitiveComponent:SetCastShadow", make.get("TypingBubble"), NewCastShadow=False)
    make.run("SceneComponent:SetVisibility", make.get("TypingBubble"), bNewVisibility=False)
    # on the figure's root (a new figure after a look change: moved over)
    root = lambda c: c.pure("Actor:K2_GetRootComponent", c.get("Avatar"))  # noqa: E731
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    a = g.fork(pp.out(seq, "then_0"), g.y + 600)
    a.branch(a.pure(valid, Object=a.get("TypingBubble")))
    a.branch(a.op("NotEqual_ObjectObject", A=a.pure("SceneComponent:GetAttachParent", a.get("TypingBubble")), B=root(a)))
    a.run("SceneComponent:K2_AttachToComponent", a.get("TypingBubble"), Parent=root(a), SocketName="None", LocationRule="KeepRelative",
          RotationRule="KeepRelative", ScaleRule="KeepRelative", bWeldSimulatedBodies=False)
    g = g.fork(pp.out(seq, "then_1"), g.y)
    # IsTyping of our chat (none without a room: hidden)
    g.set("TypingShown", False)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    t = g.fork(pp.out(seq, "then_0"), g.y + 900)
    chat_cls = u.load_class(None, pp.class_path(CHAT))
    shared_cls = u.load_class(None, pp.class_path(SHARED))
    if chat_cls and shared_cls:
        pawn = t.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
        found = t.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(SHARED))
        t.branch(t.pure(valid, Object=found))
        room = pp.cast_component(t, found, SHARED)
        widget = t.get("ChatWidget", pp.class_path(SHARED), room)
        t.branch(t.pure(valid, Object=widget))
        typed = t.cast(widget, ["CastToUserWidget"], u.UserWidget.static_class(), chat_cls)
        # (src/chat.js ghosts.mirrorTyping: and a key within CHAT.typingMs, whenever the widget's own timer turns it off)
        since = t.op("Subtract_DoubleDouble", A=t.pure("GameplayStatics:GetRealTimeSeconds"), B=t.get("LastKey", pp.class_path(CHAT), typed))
        t.set("TypingShown", t.op("BooleanAND", A=t.get("IsTyping", pp.class_path(CHAT), typed),
                                  B=t.op("LessEqual_DoubleDouble", A=since, B=float(s["deadline"]))))
    else:
        u.log_warning("mirror_typing: no shared chat yet (build_network_shared.py): the mirror's bubble stays hidden")
    g = g.fork(pp.out(seq, "then_1"), g.y)
    g.branch(g.pure(valid, Object=g.get("TypingBubble")))
    g.run("SceneComponent:SetVisibility", g.get("TypingBubble"), bNewVisibility=g.get("TypingShown"))
    # GHOSTS.tagY + (look.tall - 1) x 1.8 over the root (feet), in cm
    tall = g.get("HeightScale", rig, g.get("Avatar"))
    z = g.op("Multiply_DoubleDouble", A=g.op("Add_DoubleDouble", A=float(s["y"]),
                                              B=g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=tall, B=1.0), B=float(s["tallLift"]))), B=100.0)
    g.run("SceneComponent:K2_SetRelativeLocation", g.get("TypingBubble"), NewLocation=g.op("MakeVector", X=0.0, Y=0.0, Z=z),
          bSweep=False, bTeleport=True)
    return me
