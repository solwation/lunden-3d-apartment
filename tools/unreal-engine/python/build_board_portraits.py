"""#2836: the players' portraits in Topplistor (WBP_LundenBoards), as the web's top lists (src/playerportraits.js).

The web draws each row's look code once with the look editor's 2D preview into a bounded cache (48 codes) and shows a
head-and-shoulders crop with round corners, or a neutral silhouette when the row has no valid code. Here:

  UI/Boards/BP_LundenPortraits     one actor, made on first use far under the map: a BP_LundenAvatar wears each new code
                                   (BPC_LundenLook.ApplyLook) and a SceneCaptureComponent2D (base colour only, the
                                   figure and a flat backdrop alone) takes its head and shoulders into a small render
                                   target, one code at a time, cached per code (at most PORTRAIT_CACHE). `Figure(Code)` is
                                   the whole figure for the start menu (menu_portraits.py). It ticks while
                                   the game is paused (the menu pauses it) and removes the figure when the queue is empty.
  UI/Boards/M_LundenPortraitUI     the row's picture: the render target, or the web's silhouette, in a rounded square.
  UI/Boards/M_LundenPortraitBack   the backdrop's colour.

The launcher's string table carries the codes (BoardsBridge.cs, BoardLists.cs; a dash is the silhouette). `rig_function` and
`draw` put the pictures in a view: Topplistor (build_boards.py), the start menu (menu_portraits.py), Byt spelare
(build_players.py). Those builders run after this one.

    run-python.ps1 tools/unreal-engine/python/build_board_portraits.py [--check]

Deviation: the web's portrait is its 2D editor drawing; Unreal shows its own 3D figure for the same code, unlit (base
colour), so the colours, hair, face and accessories match the figure players see in the game.
"""
import hashlib
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
from build_drawings import ensure_asset, save  # noqa: E402
from build_network_peers import local_value  # noqa: E402
from drawing_hand import typed_literals  # noqa: E402

FOLDER = "/Game/Lunden/UI/Boards"
RIG = FOLDER + "/BP_LundenPortraits"
RIG_CLASS = pp.class_path(RIG)
UI_MATERIAL = FOLDER + "/M_LundenPortraitUI"
BACK_MATERIAL = FOLDER + "/M_LundenPortraitBack"
AVATAR = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C"
LOOK = "/Game/Lunden/Avatar/Looks/BPC_LundenLook.BPC_LundenLook_C"
UMG = "/Script/UMG."
SYS = "KismetSystemLibrary:"
MAPS = "BlueprintMapLibrary:"
ARR = "KismetArrayLibrary:"
TAG = "Lunden.BoardPortraits"
PORTRAIT_CACHE = 48  # src/playerportraits.js THUMB_CACHE
PORTRAIT_PX = 128  # render target side; mips make the 22 px picture smooth (Unreal only)
PORTRAIT_FOV = 10.0  # degrees: a long lens, almost flat as the web's 2D drawing (Unreal only)
PORTRAIT_WIDTH = 50.0  # cm across the picture at the head for HeadScale 1 (*guess*: the web's crop, head and a little shoulder)
PORTRAIT_LIFT = 8.0  # cm the picture's centre sits above the head bone (*guess*, as the web's crop centre)
PORTRAIT_FACING = 1.0  # the figure looks along the avatar's forward vector
PORTRAIT_WAIT = 4  # frames between ApplyLook and the capture, so the pieces have their pose (Unreal only)
FULL = "full "  # the whole figure's key in the cache and the queue: this and the code (Unreal only)
FULL_PX = 256
FULL_HEIGHT, FULL_CENTRE = 235.0, 105.0  # cm: src/avatarpreview.js draw(): the same frame for everyone, so a child looks small
RETAKE_SECONDS = 3.0  # *guess*: the second take of each portrait (Unreal only)
BACK_GAP = 60.0  # cm behind the head
RIG_AT = "(X=0,Y=0,Z=-60000)"  # far under the map, where nothing else is (Unreal only)
# src/playerportraits.js: the silhouette's colours and the preview's background (src/customizer.js drawAvatarPreview's
# gradient #1a2632 → #2c3e50 seen through the crop, y 10–110 of 280: its middle, #22313f)
SILHOUETTE_BACK, SILHOUETTE_FIGURE, PORTRAIT_BACK = "#3a4a5c", "#8a9bb0", "#22313f"


def linear(hex_colour):
    def channel(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(channel(int(hex_colour[i:i + 2], 16)) for i in (1, 3, 5))


def hlsl(rgb):
    return "float3(" + ", ".join(f"{c:.6f}" for c in rgb) + ")"


# Materials -------------------------------------------------------------------------------------------------------------

def new_material(path):
    mel = u.MaterialEditingLibrary
    if pp.ASSETS.does_asset_exist(path):
        m = pp.ASSETS.load_asset(path)
        mel.delete_all_material_expressions(m)
        return m
    folder, name = path.rsplit("/", 1)
    return u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())


def custom(m, code, inputs, x, y, kind=u.CustomMaterialOutputType.CMOT_FLOAT1):
    node = u.MaterialEditingLibrary.create_material_expression(m, u.MaterialExpressionCustom, x, y)
    node.set_editor_property("output_type", kind)
    node.set_editor_property("code", code)
    pins = []
    for name in inputs:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    return node


def ui_material():
    """The row's picture: Portrait (the render target) or, with Silhouette 1, the web's neutral silhouette
    (drawPortraitThumb: a #3a4a5c square, a #8a9bb0 head circle and shoulders), clipped to a square with round corners
    (radius 0.2 of the side). Slate takes the linear colour to the screen. Width and Radius (of the height) are for the
    start menu's narrow picture of the whole figure: the middle of the square picture."""
    mel = u.MaterialEditingLibrary
    m = new_material(UI_MATERIAL)
    m.set_editor_property("material_domain", u.MaterialDomain.MD_UI)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    colour = custom(m, (
        "float aa = max(fwidth(UV.x), 1e-4);\n"
        "float head = saturate((0.2 - length(UV - float2(0.5, 0.4))) / aa + 0.5);\n"
        "float2 q = (UV - float2(0.5, 1.02)) / float2(0.36, 0.34);\n"
        "float body = saturate((1.0 - length(q)) * 0.34 / aa + 0.5);\n"
        f"float3 sil = lerp({hlsl(linear(SILHOUETTE_BACK))}, {hlsl(linear(SILHOUETTE_FIGURE))}, max(head, body));\n"
        "return lerp(Pic, sil, saturate(Sil));"), ("UV", "Pic", "Sil"), -400, 0, u.CustomMaterialOutputType.CMOT_FLOAT3)
    shape = custom(m, (
        "float2 q = abs(UV - 0.5) * float2(Width, 1.0) - 0.5 * float2(Width, 1.0) + Radius;\n"
        "float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - Radius;\n"
        "float aa = max(fwidth(d), 1e-4);\n"
        "return saturate(0.5 - d / aa);"), ("UV", "Width", "Radius"), -400, 300)
    middle = custom(m, "return float2((UV.x - 0.5) * Width + 0.5, UV.y);", ("UV", "Width"), -1100, 250, u.CustomMaterialOutputType.CMOT_FLOAT2)
    size = {}
    for i, (name, value) in enumerate((("Width", 1.0), ("Radius", 0.2))):
        size[name] = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -1400, 400 + 150 * i)
        size[name].set_editor_property("parameter_name", name)
        size[name].set_editor_property("default_value", value)
    uv = mel.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -900, 100)
    tex = mel.create_material_expression(m, u.MaterialExpressionTextureSampleParameter2D, -900, 250)
    tex.set_editor_property("parameter_name", "Portrait")
    tex.set_editor_property("texture", u.load_asset("/Engine/EngineResources/Black") or u.load_asset("/Engine/EngineResources/DefaultTexture"))
    tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    sil = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -900, 500)
    sil.set_editor_property("parameter_name", "Silhouette")
    sil.set_editor_property("default_value", 1.0)
    mel.connect_material_expressions(uv, "", colour, "UV")
    mel.connect_material_expressions(tex, "RGB", colour, "Pic")
    mel.connect_material_expressions(sil, "", colour, "Sil")
    mel.connect_material_expressions(uv, "", shape, "UV")
    mel.connect_material_expressions(size["Width"], "", shape, "Width")
    mel.connect_material_expressions(size["Radius"], "", shape, "Radius")
    mel.connect_material_expressions(uv, "", middle, "UV")
    mel.connect_material_expressions(size["Width"], "", middle, "Width")
    mel.connect_material_expressions(middle, "", tex, "UVs")
    mel.connect_material_property(colour, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(shape, "", u.MaterialProperty.MP_OPACITY)
    mel.recompile_material(m)
    save(m)
    return m


def back_material():
    """The backdrop: a flat base colour, two-sided (the capture reads base colour only)."""
    mel = u.MaterialEditingLibrary
    m = new_material(BACK_MATERIAL)
    m.set_editor_property("two_sided", True)
    c = mel.create_material_expression(m, u.MaterialExpressionConstant3Vector, -400, 0)
    c.set_editor_property("constant", u.LinearColor(*linear(PORTRAIT_BACK), 1))
    mel.connect_material_property(c, "", u.MaterialProperty.MP_BASE_COLOR)
    mel.recompile_material(m)
    save(m)
    return m


# The portrait rig ------------------------------------------------------------------------------------------------------

def subobject(bp, name, cls, parent_name=None):
    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = subs.k2_gather_subobject_data_for_blueprint(bp)
    by_name = {str(lib.get_variable_name(subs.k2_find_subobject_data_from_handle(h))): h for h in handles}
    handle = by_name.get(name)
    if handle is None:
        parent = by_name.get(parent_name) if parent_name else by_name.get("DefaultSceneRoot", handles[0])
        handle, reason = subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls, blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not subs.rename_subobject(handle, u.Text(name)):
            raise RuntimeError(f"Could not add {name} to {bp.get_name()}: {reason}")
    return lib.get_object(subs.k2_find_subobject_data_from_handle(handle))


def rig_components(bp, back):
    lens = subobject(bp, "Lens", u.SceneCaptureComponent2D)
    for key, value in {"capture_every_frame": False, "capture_on_movement": False,
                       "capture_source": u.SceneCaptureSource.SCS_BASE_COLOR, "fov_angle": PORTRAIT_FOV,
                       "primitive_render_mode": u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST}.items():
        lens.set_editor_property(key, value)
    plane = subobject(bp, "Back", u.StaticMeshComponent, "Lens")
    plane.set_editor_property("static_mesh", u.load_asset("/Engine/BasicShapes/Plane"))
    plane.set_editor_property("override_materials", [back])
    plane.set_editor_property("cast_shadow", False)
    plane.set_editor_property("visible_in_scene_capture_only", True)
    plane.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    plane.set_editor_property("relative_rotation", u.Rotator(pitch=90, yaw=0, roll=0))  # the plane's normal towards the lens


RIG_FUNCTIONS = ("Figure", "Portrait", "Make", "Prepare", "Shoot", "Step")


def whole(g, key):
    return g.pure("KismetStringLibrary:StartsWith", SourceString=key, InPrefix=FULL)


def rig():
    """BP_LundenPortraits: Portrait(Code) -> Target, the code's render target (made and queued when new); Tick takes one
    queued code at a time: spawn the figure, ApplyLook, PORTRAIT_WAIT frames, capture."""
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", u.Actor)
    bp = ensure_asset(RIG, u.Blueprint, factory)
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    editor.remove_nodes(list(editor.list_all_nodes()))
    for name in RIG_FUNCTIONS:
        if pp.BP.find_graph(bp, name):
            pp.BP.remove_function_graph(bp, name)
    rig_components(bp, pp.ASSETS.load_asset(BACK_MATERIAL))
    target_type = pp.BP.get_object_reference_type(u.TextureRenderTarget2D.static_class())
    avatar_cls = u.load_class(None, AVATAR)
    pp.variables(bp, {"Cache": pp.BP.get_map_type(pp.STRING, target_type), "Queue": pp.array(pp.STRING), "List": pp.STRING,  # (List: Topplistor's choice, build_boards.py)
                     
                      "Avatar": pp.BP.get_object_reference_type(avatar_cls), "Stage": pp.INT, "Frames": pp.INT,
                      "Retakes": pp.array(pp.STRING), "RetakeAt": pp.REAL, "Second": pp.BOOL})
    me = RIG_CLASS + ":"

    g, p = pp.function(bp, "Make", [("Code", pp.STRING)], [("Target", target_type)])
    clear = "(R=%f,G=%f,B=%f,A=1.0)" % linear(PORTRAIT_BACK)
    px = g.op("SelectInt", A=FULL_PX, B=PORTRAIT_PX, bPickA=whole(g, p["Code"]))
    target = g.pure("KismetRenderingLibrary:CreateRenderTarget2D", Width=px, Height=px,
                    Format="RTF_RGBA8_SRGB", ClearColor=clear, bAutoGenerateMipMaps=True)
    made = local_value(g, "Made", target_type, target)
    g.run(MAPS + "Map_Add", TargetMap=g.get("Cache"), Key=p["Code"], Value=made)
    g.run(ARR + "Array_Add", TargetArray=g.get("Queue"), NewItem=p["Code"])
    g.ret(Target=made)

    g, p = pp.function(bp, "Portrait", [("Code", pp.STRING)], [("Target", target_type)])
    find = g.node_of(MAPS + "Map_Find", TargetMap=g.get("Cache"), Key=p["Code"])
    new = g.fork(g.branch(pp.out(find, "ReturnValue")), 400)
    g.ret(Target=pp.out(find, "Value"))
    keep = new.fork(new.branch(new.op("GreaterEqual_IntInt", A=new.pure(MAPS + "Map_Length", TargetMap=new.get("Cache")),
                                                                  B=PORTRAIT_CACHE)), 800)
    new.run(MAPS + "Map_Clear", TargetMap=new.get("Cache"))  # (the web drops the oldest; a full cache starts again here)
    new.run(ARR + "Array_Clear", TargetArray=new.get("Queue"))
    new.ret(Target=new.pure(me + "Make", Code=p["Code"], result="Target"))
    keep.ret(Target=keep.pure(me + "Make", Code=p["Code"], result="Target"))

    g, p = pp.function(bp, "Figure", [("Code", pp.STRING)], [("Target", target_type)])
    g.ret(Target=g.pure(me + "Portrait", result="Target", Code=g.pure("KismetStringLibrary:Concat_StrStr", A=FULL, B=p["Code"])))

    # Prepare(): every part of the figure ticks while paused and is seen by scene captures only
    g, _ = pp.function(bp, "Prepare")
    avatar = g.get("Avatar")
    parts = g.pure("Actor:K2_GetComponentsByClass", target=avatar, ComponentClass="/Script/Engine.ActorComponent")
    part, _, done = g.loop(parts)
    g.run("ActorComponent:SetTickableWhenPaused", target=part, bTickableWhenPaused=True)
    g = g.fork(done, 400)
    shapes = g.pure("Actor:K2_GetComponentsByClass", target=g.get("Avatar"), ComponentClass="/Script/Engine.PrimitiveComponent")
    shape, _, _ = g.loop(shapes)
    prim = g.cast(shape, ["CastToPrimitiveComponent"], u.PrimitiveComponent.static_class())
    g.run("PrimitiveComponent:SetVisibleInSceneCaptureOnly", target=prim, bValue=True)

    # Shoot(): the lens in front of the head (or the whole figure), the backdrop behind it, capture into the queued code's target
    g, _ = pp.function(bp, "Shoot")
    look = g.get("Look", AVATAR, g.get("Avatar"))
    figure = g.get("Figure", LOOK, look)
    head = g.pure("SceneComponent:GetSocketLocation", target=figure, InSocketName="head")
    grown = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("FigureScale", LOOK, look))
    size = g.op("Multiply_DoubleDouble", A=g.get("HeadScale", LOOK, look), B=pp.out(grown, "Z"))
    full = whole(g, g.item(g.get("Queue"), 0))
    width = g.op("SelectFloat", A=FULL_HEIGHT, B=g.op("Multiply_DoubleDouble", A=size, B=PORTRAIT_WIDTH), bPickA=full)
    distance = local_value(g, "Distance", pp.REAL, g.op("Multiply_DoubleDouble", A=width, B=1 / (2 * math.tan(math.radians(PORTRAIT_FOV / 2)))))
    centre = g.op("Add_VectorVector", A=head, B=g.op("MakeVector", X=0, Y=0, Z=g.op("Multiply_DoubleDouble", A=size, B=PORTRAIT_LIFT)))
    feet = g.pure("Actor:K2_GetActorLocation", target=g.get("Avatar"))
    centre = g.op("SelectVector", A=g.op("Add_VectorVector", A=feet, B=g.op("MakeVector", X=0, Y=0, Z=FULL_CENTRE)), B=centre, bPickA=full)
    forward = g.op("Multiply_VectorFloat", A=g.pure("Actor:GetActorForwardVector", target=g.get("Avatar")), B=PORTRAIT_FACING)
    eye = g.op("Add_VectorVector", A=centre, B=g.op("Multiply_VectorFloat", A=forward, B=distance))
    lens = g.get("Lens")
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", target=lens, NewLocation=eye,
          NewRotation=g.op("FindLookAtRotation", Start=eye, Target=centre))
    behind = g.op("Add_VectorVector", A=g.op("MakeVector", X=distance, Y=0, Z=0), B=g.op("MakeVector", X=BACK_GAP, Y=0, Z=0))
    g.run("SceneComponent:K2_SetRelativeLocation", target=g.get("Back"), NewLocation=behind)
    far = g.op("VSize", A=behind)
    side = g.op("Multiply_DoubleDouble", A=far, B=2 * math.tan(math.radians(PORTRAIT_FOV / 2)) * 1.5 / 100.0)
    g.run("SceneComponent:SetRelativeScale3D", target=g.get("Back"), NewScale3D=g.op("MakeVector", X=side, Y=side, Z=side))
    find = g.node_of(MAPS + "Map_Find", TargetMap=g.get("Cache"), Key=g.item(g.get("Queue"), 0))
    g.branch(pp.out(find, "ReturnValue"))
    g.set("TextureTarget", pp.out(find, "Value"), "/Script/Engine.SceneCaptureComponent2D", g.get("Lens"))
    g.run("SceneCaptureComponent:ClearShowOnlyComponents", target=g.get("Lens"))
    g.run("SceneCaptureComponent:ShowOnlyActorComponents", target=g.get("Lens"), InActor=g.get("Avatar"), bIncludeFromChildActors=True)
    g.run("SceneCaptureComponent:ShowOnlyComponent", target=g.get("Lens"), InComponent=g.get("Back"))
    g.run("SceneCaptureComponent2D:CaptureScene", target=g.get("Lens"))

    # Step(): one state change a frame
    g, _ = pp.function(bp, "Step")
    idle = g.fork(g.branch(g.op("Greater_IntInt", A=g.pure(ARR + "Array_Length", TargetArray=g.get("Queue")), B=0)), 600)
    # a second take of every portrait RETAKE_SECONDS later (a material still compiling or a PSO not yet ready on the
    # first take draws a stand-in; Unreal only)
    waiting = idle.fork(idle.branch(idle.op("Greater_IntInt", A=idle.pure(ARR + "Array_Length", TargetArray=idle.get("Retakes")), B=0)), 900)
    late = idle.fork(idle.branch(idle.op("GreaterEqual_DoubleDouble", A=idle.pure("GameplayStatics:GetRealTimeSeconds"), B=idle.get("RetakeAt"))), 1200)
    del late  # (not yet: wait with the figure)
    idle.set("Queue", idle.get("Retakes"))
    idle.run(ARR + "Array_Clear", TargetArray=idle.get("Retakes"))
    idle.set("Second", True)
    idle = waiting
    idle.set("Second", False)
    idle.branch(idle.pure(SYS + "IsValid", Object=idle.get("Avatar")))
    idle.run("Actor:K2_DestroyActor", target=idle.get("Avatar"))
    idle.step(idle.at(idle.g.add_set_member_variable_node("Avatar")))  # (nothing linked: None)
    missing = g.fork(g.branch(g.pure(SYS + "IsValid", Object=g.get("Avatar"))), 1000)
    spawn_name = next(str(n) for n in missing.g.list_available_nodes([]) if str(n).replace(" ", "").lower().endswith("spawnactorfromclass"))
    spawn = missing.named(spawn_name)
    pp.feed(spawn, "Class", AVATAR)
    pp.feed(spawn, "SpawnTransform", missing.op("MakeTransform", Location=missing.pure("Actor:K2_GetActorLocation"), Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    missing.step(spawn)
    missing.set("Avatar", pp.out(spawn, "ReturnValue"))
    missing.run("Actor:SetActorEnableCollision", target=missing.get("Avatar"), bNewActorEnableCollision=False)
    missing.run(me + "Prepare")
    missing.set("Stage", 0)
    first = g.fork(g.branch(g.op("NotEqual_IntInt", A=g.get("Stage"), B=0)), 1400)
    first.run(LOOK + ":ApplyLook", target=first.get("Look", AVATAR, first.get("Avatar")), 
              Code=first.pure("KismetStringLibrary:Replace", SourceString=first.item(first.get("Queue"), 0), From=FULL, To=""))
    first.run(me + "Prepare")
    first.set("Frames", 0)
    first.set("Stage", 1)
    g.set("Frames", g.op("Add_IntInt", A=g.get("Frames"), B=1))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Frames"), B=PORTRAIT_WAIT))
    g.run(me + "Shoot")
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    retake = g.fork(pp.out(seq, "then_1"), 1800)
    g.branch(g.op("Not_PreBool", A=g.get("Second")))
    g.run(ARR + "Array_AddUnique", TargetArray=g.get("Retakes"), NewItem=g.item(g.get("Queue"), 0))
    g.set("RetakeAt", g.op("Add_DoubleDouble", A=g.pure("GameplayStatics:GetRealTimeSeconds"), B=RETAKE_SECONDS))
    g = retake
    g.run(ARR + "Array_Remove", TargetArray=g.get("Queue"), IndexToRemove=0)
    g.set("Stage", 0)

    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run("Actor:SetTickableWhenPaused", bTickableWhenPaused=True)
    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    g.run(me + "Step")
    pp.compiled(bp)
    save(bp)
    return bp


# In a view -----------------------------------------------------------------------------------------------------------

def visibility(g, widget, shown):
    """SetVisibility(SelfHitTestInvisible) when `shown`, else Collapsed; continues after both (as build_ui.py)."""
    otherwise = g.branch(shown)
    g.run(UMG + "Widget:SetVisibility", target=widget, InVisibility="SelfHitTestInvisible")
    side = g.fork(otherwise, g.y + 400)
    side.x -= 300
    side.run(UMG + "Widget:SetVisibility", target=widget, InVisibility="Collapsed")
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    pp.link(side.exec, pp.inp(seq, "execute"))


def rig_function(bp, name="Rig"):
    """`name`() -> Rig: the one BP_LundenPortraits, spawned far under the map on first use"""
    rig_cls = u.load_class(None, RIG_CLASS)
    rig_ref = pp.BP.get_object_reference_type(rig_cls)
    g, _ = pp.function(bp, name, [], [("Rig", rig_ref)])
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=RIG_CLASS)
    none = g.fork(g.branch(g.pure(SYS + "IsValid", Object=found)), 400)
    g.ret(Rig=g.cast(found, ["CastToActor"], u.Actor.static_class(), rig_cls))
    spawn_name = next(str(n) for n in none.g.list_available_nodes([]) if str(n).replace(" ", "").lower().endswith("spawnactorfromclass"))
    spawn = none.named(spawn_name)
    pp.feed(spawn, "Class", RIG_CLASS)
    pp.feed(spawn, "SpawnTransform", none.op("MakeTransform", Location=RIG_AT, Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    none.step(spawn)
    none.ret(Rig=pp.out(spawn, "ReturnValue"))


def draw(g, image, code, rig_path, method="Portrait", **size):
    """`image` shows `code`'s picture (M_LundenPortraitUI): "-" is the silhouette, else the rig's `method`(Code). Ends the
    chain for a silhouette; `size` sets the material's Width and Radius."""
    mid = local_value(g, "Mid", pp.BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class()),
                      g.pure(UMG + "Image:GetDynamicMaterial", target=image))
    blank = g.pure("KismetStringLibrary:EqualEqual_StrStr", A=code, B="-")
    for name, value in size.items():
        g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=mid, ParameterName=name, Value=value)
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=mid, ParameterName="Silhouette",
          Value=g.pure("KismetMathLibrary:SelectFloat", A=1.0, B=0.0, bPickA=blank))
    g.branch(g.pure("KismetMathLibrary:Not_PreBool", A=blank))
    picture = g.pure(RIG_CLASS + ":" + method, target=g.pure(rig_path, result="Rig"), Code=code, result="Target")
    g.run("MaterialInstanceDynamic:SetTextureParameterValue", target=mid, ParameterName="Portrait", Value=picture)


def main(argv):
    want = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if "--check" in argv:
        for path in (RIG, UI_MATERIAL, BACK_MATERIAL):
            if not pp.ASSETS.does_asset_exist(path):
                raise RuntimeError(path + " is missing: run build_board_portraits.py")
        stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(RIG), TAG)
        if stored != want:
            raise RuntimeError(f"{RIG} is not built from this script (stored {stored[:16]}, want {want[:16]})")
        u.log("LUNDEN_BOARD_PORTRAITS_OK check")
        return
    pp.Graph.op = typed_literals(pp.Graph.op)  # a promotable operator drops number literals (drawing_hand.py)
    ui_material()
    back_material()
    bp = rig()
    pp.ASSETS.set_metadata_tag(bp, TAG, want)
    save(bp)
    u.log("LUNDEN_BOARD_PORTRAITS_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
