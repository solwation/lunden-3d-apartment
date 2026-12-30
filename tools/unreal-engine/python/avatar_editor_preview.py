"""#3425: the mirror editor's isolated figure, orthographic camera and turn controls (src/avatarpreview.js).

Only the studio figure gets extra tick permissions during pause. CaptureOnly identifies the real player in SelfAvatar,
so as in build_board_portraits we instead make the preview's primitives individually visible only to captures.
The camera sees only this actor, and never uses the world's exposure or time-of-day lighting.
"""
import unreal as u

import collection_ids
import player_parts as pp

MATERIAL = "/Game/Lunden/Avatar/Looks/M_LundenEditorStudio"
FUNCTIONS = ("ClosePreview", "TurnPreview", "InitPreview", "DressPreview", "PreviewSide", "UpdatePreview",
             "PreviewInput", "FitPreview", "PreviewGoal", "DrawPreview", "TickPreview",
             "OnMouseButtonDown", "OnMouseMove", "OnMouseButtonUp", "OnAnalogValueChanged")
UMG = "/Script/UMG."
SLATE = UMG + "SlateBlueprintLibrary:"
CAPTURE = "/Script/Engine.SceneCaptureComponent"
LAYERS = (("Albedo", "SCS_BaseColor", "RTF_RGBA8_SRGB"), ("Facing", "SCS_Normal", "RTF_RGBA16f"))
# Two sweeps of the same view supply base colour and signed world normal. In this shot +X faces the camera,
# -Y is screen right and +Z is up. Hemisphere + key from src/avatarpreview.js, Lambertian diffuse in linear light.
# The editor background is #263747. Empty pixels have no base colour and the cleared G-buffer's default normal.
STUDIO = """
if (dot(Albedo, Albedo) < 1e-8 && Facing.x <= 0.0) return float3(.01938, .03820, .06301);
float3 N = Facing * rsqrt(max(dot(Facing, Facing), 1e-6));
float3 hemi = lerp(float3(.254, .212, .168), 1.0, N.z * .5 + .5);
float3 key = float3(1, .888, .745) * saturate(dot(N, normalize(float3(3, -2, 4))));
return Albedo * (1.6 * hemi + 2.2 * key) / 3.14159265;
"""


def studio_material():
    mel = u.MaterialEditingLibrary
    if pp.ASSETS.does_asset_exist(MATERIAL):
        mat = pp.ASSETS.load_asset(MATERIAL)
        collection_ids.clear_graph(mat)
    else:
        folder, name = MATERIAL.rsplit("/", 1)
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_UI)
    light = mel.create_material_expression(mat, u.MaterialExpressionCustom, -300, 0)
    light.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    light.set_editor_property("code", STUDIO)
    inputs = []
    for name, _, _ in LAYERS:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        inputs.append(pin)
    light.set_editor_property("inputs", inputs)
    for i, (name, _, _) in enumerate(LAYERS):
        tex = mel.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -750, i * 320)
        tex.set_editor_property("parameter_name", name)
        tex.set_editor_property("texture", pp.ASSETS.load_asset("/Engine/EngineResources/DefaultTexture"))
        if not mel.connect_material_expressions(tex, "RGB", light, name):
            raise RuntimeError("Could not bind " + name)
    if not mel.connect_material_property(light, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not light the preview")
    mel.recompile_material(mat)
    if not pp.ASSETS.save_asset(MATERIAL, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + MATERIAL)


def variables():
    import build_avatar_looks as b
    ref = pp.BP.get_object_reference_type
    result = {"PreviewAvatar": ref(u.load_class(None, b.AVATAR_CLASS)), "PreviewView": pp.STRING,
              "PreviewFrame": pp.VEC, "PreviewFrom": pp.VEC, "PreviewFrames": pp.INT,
              "PreviewAge": pp.REAL, "PreviewRetry": pp.REAL,
              "PreviewDrag": pp.BOOL, "PreviewStick": pp.REAL, "PreviewYaw": pp.REAL,
              "PreviewSavedYaw": pp.REAL, "PreviewX": pp.REAL, "PreviewGlide": pp.REAL,
              "PreviewRatio": pp.REAL, "PreviewWidth": pp.INT, "PreviewHeight": pp.INT}
    for name, _, _ in LAYERS:
        result[name + "Lens"] = ref(u.SceneCaptureComponent2D.static_class())
        result[name + "Target"] = ref(u.TextureRenderTarget2D.static_class())
    return result


def mul(g, a, b):
    return g.op("Multiply_DoubleDouble", A=a, B=b)


def sub(g, a, b):
    return g.op("Subtract_DoubleDouble", A=a, B=b)


def add(g, a, b):
    return g.op("Add_DoubleDouble", A=a, B=b)


def div(g, a, b):
    return g.op("Divide_DoubleDouble", A=a, B=b)


def eq(g, a, b):
    return g.pure("KismetStringLibrary:EqualEqual_StrStr", A=a, B=b)


def axis(g, vec, key):
    return g.op("BreakVector", result=key, InVec=vec)


def lifecycle(bp, b, me, seeded):
    g, _ = pp.function(bp, "ClosePreview")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("PreviewAvatar")))
    g.run("Actor:K2_DestroyActor", g.get("PreviewAvatar"))
    for name, _, _ in LAYERS:
        g.run("KismetRenderingLibrary:ReleaseRenderTarget2D", TextureRenderTarget=g.get(name + "Target"))
        for suffix in ("Lens", "Target"):
            g.step(g.at(g.g.add_set_member_variable_node(name + suffix)))
    g.step(g.at(g.g.add_set_member_variable_node("PreviewAvatar")))

    g, p = pp.function(bp, "TurnPreview", [("Degrees", pp.REAL)])
    g.set("PreviewYaw", g.op("NormalizeAxis", Angle=p["Degrees"]))
    g.run(UMG + "Slider:SetValue", g.get("TurnSlider"), InValue=add(g, .5, div(g, g.get("PreviewYaw"), 360)))
    # Face the lens at zero despite the mannequin's twelve-degree idle turn.
    # Positive rotation moves the nose to screen right (-Y in this camera).
    g.run("Actor:K2_SetActorRotation", g.get("PreviewAvatar"), bTeleportPhysics=True,
          NewRotation=g.op("MakeRotator", Yaw=sub(g, -12, g.get("PreviewYaw"))))
    g.set("PreviewFrames", 2)

    g, _ = pp.function(bp, "InitPreview")
    g.run(me + "ClosePreview")
    spawn = g.named(next(str(n) for n in g.g.list_available_nodes([]) if str(n).replace(" ", "").lower().endswith("spawnactorfromclass")))
    pp.feed(spawn, "Class", b.AVATAR_CLASS)
    pp.feed(spawn, "SpawnTransform", g.op("MakeTransform", Location="0,0,50000", Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(spawn)
    g.set("PreviewAvatar", pp.out(spawn, "ReturnValue"))
    actor = g.get("PreviewAvatar")
    # defaultAvatarLook uses the eighth draw for the unnamed build. Override only the
    # preview's fallback, so k and legacy d still win and saved codes stay byte-identical.
    name = g.pure(b.SAVE_LIB + ":GetPlayerName", result="PlayerName")
    seed = g.op("SelectString", A="anon", B=name, bPickA=eq(g, name, ""))
    h = g.pure(b.SAVE_LIB + ":LookNameHash", result="Hash", Seed=seed)
    for _ in range(7):
        h = g.pure(b.SAVE_LIB + ":NextLookSeed", result="Next", Seed=h)
    index = g.op("Conv_Int64ToInt", InInt=g.op("Percent_Int64Int64", A=h, B=len(seeded)))
    step = seeded[0]
    for i, value in enumerate(seeded[1:], 1):
        step = g.op("SelectInt", A=value, B=step, bPickA=g.op("EqualEqual_IntInt", A=index, B=i))
    g.set("BuildMid", step, b.COMPONENT_CLASS, g.get("Look", b.AVATAR_CLASS, actor))
    g.run("Actor:SetActorEnableCollision", actor, bNewActorEnableCollision=False)
    g.run("Actor:SetTickableWhenPaused", actor, bTickableWhenPaused=True)
    g.run(UMG + "Widget:SetVisibility", g.get("EditorPreview"), InVisibility="Visible")
    g.run(UMG + "Image:SetBrushFromMaterial", g.get("EditorPreview"), Material=MATERIAL + "." + MATERIAL.rsplit("/", 1)[1])
    mid = g.pure(UMG + "Image:GetDynamicMaterial", g.get("EditorPreview"))
    for name, source, fmt in LAYERS:
        target = g.pure("KismetRenderingLibrary:CreateRenderTarget2D", Width=64, Height=64, Format=fmt)
        g.set(name + "Target", target)
        g.run("MaterialInstanceDynamic:SetTextureParameterValue", mid, ParameterName=name, Value=g.get(name + "Target"))
        part = g.pure("Actor:AddComponentByClass", actor, Class=CAPTURE + "2D", bManualAttachment=True,
                      RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
        lens = g.cast(part, ["CastToActor"], u.Actor.static_class(), u.SceneCaptureComponent2D.static_class())
        g.set(name + "Lens", lens)
        g.set("bCaptureEveryFrame", False, CAPTURE, lens)
        g.set("bCaptureOnMovement", False, CAPTURE, lens)
        g.set("PrimitiveRenderMode", "PRM_UseShowOnlyList", CAPTURE, lens)
        g.set("CaptureSource", source, CAPTURE, lens)
        g.set("ProjectionType", "Orthographic", CAPTURE + "2D", lens)
        g.set("TextureTarget", g.get(name + "Target"), CAPTURE + "2D", lens)
    g.set("PreviewView", "body")
    g.set("PreviewGlide", 1.0)
    g.set("PreviewFrame", "0,0,0")
    g.set("PreviewWidth", 0)
    g.set("PreviewHeight", 0)
    g.set("PreviewDrag", False)
    g.set("PreviewStick", 0.0)
    g.run(me + "TurnPreview", Degrees=0)

    g, p = pp.function(bp, "DressPreview", [("Code", pp.STRING)])
    actor = g.get("PreviewAvatar")
    look = g.get("Look", b.AVATAR_CLASS, actor)
    changed = g.pure("KismetStringLibrary:NotEqual_StrStr", A=p["Code"], B=g.get("LookCode", b.COMPONENT_CLASS, look))
    ready = g.pure("KismetSystemLibrary:IsValid", Object=g.get("Figure", b.COMPONENT_CLASS, look))
    g.branch(g.op("BooleanOR", A=changed, B=g.op("Not_PreBool", A=ready)))
    # wornLook(look, true) always shows a selected coat. Ignore weather, gaze and idle expressions in this still.
    g.set("LifeFrozen", True, b.COMPONENT_CLASS, look)
    g.set("OuterWorn", True, b.COMPONENT_CLASS, look)
    # The paused mirror's accessory refit in ApplyLook. Don't opt into automatic player-name reload in TickFigure.
    g.set("IsSelfMirror", True, b.COMPONENT_CLASS, look)
    g.run(b.COMPONENT_CLASS + ":ApplyLook", look, Code=p["Code"])
    g.set("IsSelfMirror", False, b.COMPONENT_CLASS, look)
    part, _, done = g.loop(g.pure("Actor:K2_GetComponentsByClass", actor, ComponentClass="/Script/Engine.ActorComponent"))
    g.run("ActorComponent:SetTickableWhenPaused", part, bTickableWhenPaused=True)
    g = g.fork(done, 450)
    part, _, done = g.loop(g.pure("Actor:K2_GetComponentsByClass", actor, ComponentClass="/Script/Engine.PrimitiveComponent"))
    prim = g.cast(part, ["CastToPrimitiveComponent"], u.PrimitiveComponent.static_class())
    g.run("PrimitiveComponent:SetVisibleInSceneCaptureOnly", prim, bValue=True)
    g = g.fork(done, 900)
    for name, _, _ in LAYERS:
        lens = g.get(name + "Lens")
        g.run("SceneCaptureComponent:ClearShowOnlyComponents", lens)
        g.run("SceneCaptureComponent:ShowOnlyActorComponents", lens, InActor=g.get("PreviewAvatar"), bIncludeFromChildActors=True)
    g.set("PreviewAge", 0.0)
    g.set("PreviewRetry", .1)
    g.set("PreviewFrames", 5)  # let the retargeter and newly pooled meshes settle, then stop rendering


def focus(bp, b, me, views):
    g, p = pp.function(bp, "PreviewSide", [("Key", pp.STRING)], [("Side", pp.STRING)])
    look = g.get("Look", b.AVATAR_CLASS, g.get("PreviewAvatar"))
    # src/customizer.js focusOn: metal finds the first worn item, in this order.
    for i, key in enumerate(("ring", "watch", "bracelet")):
        val = g.pure(b.COMPONENT_CLASS + ":ChoiceValue", look, result="Value", Choice=key)
        match = g.op("BooleanOR", A=eq(g, p["Key"], "metal"), B=eq(g, p["Key"], key))
        skip = g.branch(g.op("BooleanAND", A=match, B=g.op("Greater_IntInt", A=val, B=0)))
        left = g.op("LessEqual_IntInt", A=val, B=5 if key == "ring" else 3)
        g.ret(Side=g.op("SelectString", A="handL", B="handR", bPickA=left))
        g = g.fork(skip, (i + 1) * 400)
    g.ret(Side=g.get("PreviewView"))

    def side_yaw(g, view):
        angle = 0.0
        for key, spec in views.items():
            if "yaw" in spec:
                angle = g.op("SelectFloat", A=spec["yaw"], B=angle, bPickA=eq(g, view, key))
        return angle

    g, p = pp.function(bp, "UpdatePreview", [("View", pp.STRING), ("Key", pp.STRING)])
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("PreviewAvatar")))
    player = g.pure(me + "SelfAvatar", result="Avatar")
    code = g.get("LookCode", b.COMPONENT_CLASS, g.get("Look", b.AVATAR_CLASS, player))
    g.run(me + "DressPreview", Code=code)
    hand = g.pure(me + "PreviewSide", Key=p["Key"], result="Side")
    view = g.op("SelectString", A=hand, B=p["View"], bPickA=eq(g, p["View"], "hand"))
    old = g.get("PreviewView")
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=view, B=old))
    was, side = side_yaw(g, old), side_yaw(g, view)
    yaw = g.get("PreviewYaw")
    from_hand = g.op("NotEqual_DoubleDouble", A=was, B=0)
    to_hand = g.op("NotEqual_DoubleDouble", A=side, B=0)
    g.set("PreviewSavedYaw", g.op("SelectFloat", A=g.get("PreviewSavedYaw"), B=yaw, bPickA=from_hand))
    # Preserve a deliberate turn made while inspecting a hand (src/customizer.js setView).
    restore = g.op("BooleanAND", A=from_hand, B=g.op("Less_DoubleDouble", A=g.op("Abs", A=sub(g, yaw, was)), B=.001))
    back = g.op("SelectFloat", A=g.get("PreviewSavedYaw"), B=yaw, bPickA=restore)
    g.run(me + "TurnPreview", Degrees=g.op("SelectFloat", A=side, B=back, bPickA=to_hand))
    g.set("PreviewView", view)
    g.set("PreviewFrom", g.get("PreviewFrame"))
    first = g.op("LessEqual_DoubleDouble", A=axis(g, g.get("PreviewFrame"), "Z"), B=0)
    g.set("PreviewGlide", g.op("SelectFloat", A=1.0, B=0.0, bPickA=first))


def geometry(g):
    return g.pure(UMG + "Widget:GetCachedGeometry", g.get("EditorPreview"))


def turn_input(bp, me, config):
    g, p = pp.function(bp, "PreviewInput", [("Delta", pp.REAL), ("Drag", pp.REAL), ("Stick", pp.REAL)])
    # Same response as build_gamepad.py. The drag is in fractions of the picture width.
    stick = p["Stick"]
    amount = g.op("FClamp", Value=div(g, sub(g, g.op("Abs", A=stick), .2), .8), Min=0, Max=1)
    rate = mul(g, mul(g, amount, amount), mul(g, g.op("SignOfFloat", A=stick), 160))
    pad = mul(g, rate, p["Delta"])
    drag = mul(g, p["Drag"], 360 * config["turn"])
    slider = mul(g, sub(g, g.pure(UMG + "Slider:GetValue", g.get("TurnSlider")), .5), 360)
    desired = add(g, slider, add(g, drag, pad))
    g.branch(g.op("Greater_DoubleDouble", A=g.op("Abs", A=sub(g, desired, g.get("PreviewYaw"))), B=.0001))
    g.run(me + "TurnPreview", Degrees=desired)

    # The pause menu uses UIOnly, so the PlayerController won't receive pointer or analogue events.
    pp.BP.compile_blueprint(bp)
    reply = UMG + "WidgetBlueprintLibrary:"
    inputs = "KismetInputLibrary:"

    def override(name):
        editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, name))
        entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
        return pp.Graph(editor, pp.out(entry, "then"), bp), entry

    def filter_event(g, test):
        other = g.fork(g.branch(test), 500)
        other.ret(ReturnValue=other.pure(reply + "Unhandled"))

    g, entry = override("OnAnalogValueChanged")
    event = pp.out(entry, "InAnalogInputEvent")
    key = g.pure(inputs + "GetKey", Input=event)
    filter_event(g, g.pure(inputs + "EqualEqual_KeyKey", A=key, B="Gamepad_RightX"))
    g.set("PreviewStick", g.pure(inputs + "GetAnalogValue", Input=event))
    g.ret(ReturnValue=g.pure(reply + "Handled"))

    for name in ("OnMouseButtonDown", "OnMouseMove", "OnMouseButtonUp"):
        g, entry = override(name)
        event = pp.out(entry, "MouseEvent")
        down = name == "OnMouseButtonDown"
        over = g.pure(UMG + "Widget:IsHovered", g.get("EditorPreview")) if down else g.get("PreviewDrag")
        if name == "OnMouseMove":
            active = g.pure(UMG + "Widget:HasMouseCapture")
        else:
            button = g.pure(inputs + "PointerEvent_GetEffectingButton", Input=event)
            active = g.pure(inputs + "EqualEqual_KeyKey", A=button, B="LeftMouseButton")
        filter_event(g, g.op("BooleanAND", A=over, B=active))
        geom = geometry(g)
        cursor = g.pure(SLATE + "AbsoluteToLocal", Geometry=geom,
                        AbsoluteCoordinate=g.pure(inputs + "PointerEvent_GetScreenSpacePosition", Input=event))
        width = g.op("BreakVector2D", result="X", InVec=g.pure(SLATE + "GetLocalSize", Geometry=geom))
        x = div(g, g.op("BreakVector2D", result="X", InVec=cursor), g.op("FMax", A=1.0, B=width))
        if not down:
            g.run(me + "PreviewInput", Delta=0.0, Drag=sub(g, x, g.get("PreviewX")), Stick=0.0)
        g.set("PreviewX", x)
        handled = g.pure(reply + "Handled")
        if name != "OnMouseMove":
            g.set("PreviewDrag", down)
            handled = g.pure(reply + ("CaptureMouse" if down else "ReleaseMouseCapture"), Reply=handled)
        g.ret(ReturnValue=handled)


def fit(bp, config):
    g, _ = pp.function(bp, "FitPreview")
    size = g.pure(SLATE + "GetAbsoluteSize", Geometry=geometry(g))
    w = g.op("BreakVector2D", result="X", InVec=size)
    h = g.op("BreakVector2D", result="Y", InVec=size)
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("FMin", A=w, B=h), B=1))
    # Slate absolute pixels already include display scaling. Oversample small previews for edges on the G-buffer.
    scale = g.op("FMin", A=config["maxRatio"], B=g.op("Sqrt", A=div(g, config["maxPixels"], mul(g, w, h))))
    width = g.op("Max", A=1, B=g.op("FTrunc", A=mul(g, w, scale)))
    height = g.op("Max", A=1, B=g.op("FTrunc", A=mul(g, h, scale)))
    g.branch(g.op("BooleanOR", A=g.op("NotEqual_IntInt", A=width, B=g.get("PreviewWidth")),
                  B=g.op("NotEqual_IntInt", A=height, B=g.get("PreviewHeight"))))
    g.set("PreviewWidth", width)
    g.set("PreviewHeight", height)
    g.set("PreviewRatio", div(g, w, h))
    for name, _, _ in LAYERS:
        g.run("KismetRenderingLibrary:ResizeRenderTarget2D", TextureRenderTarget=g.get(name + "Target"),
              Width=g.get("PreviewWidth"), Height=g.get("PreviewHeight"))
    g.set("PreviewFrames", 5)


def camera(bp, b, me, config):
    # PreviewFrame = (world lateral offset, height above feet, orthographic width), all in cm.
    g, _ = pp.function(bp, "PreviewGoal", [], [("Goal", pp.VEC)])
    for i, (name, spec) in enumerate(config["views"].items()):
        skip = g.branch(eq(g, g.get("PreviewView"), name))
        width = g.op("FMax", A=spec["w"] * 100, B=mul(g, g.get("PreviewRatio"), spec["h"] * 100))
        if "bone" in spec:
            actor = g.get("PreviewAvatar")
            look = g.get("Look", b.AVATAR_CLASS, actor)
            figure = g.get("Figure", b.COMPONENT_CLASS, look)
            bone = g.pure("SceneComponent:GetSocketLocation", figure, InSocketName=spec["bone"])
            offset = g.op("Subtract_VectorVector", A=bone, B=g.pure("Actor:K2_GetActorLocation", actor))
            k = axis(g, g.get("FigureScale", b.COMPONENT_CLASS, look), "Z")
            if spec["bone"] == "head":
                k = mul(g, k, g.get("HeadScale", b.COMPONENT_CLASS, look))
            high = add(g, axis(g, offset, "Z"), mul(g, spec["up"] * 100, k))
            goal = g.op("MakeVector", X=axis(g, offset, "Y"), Y=high, Z=mul(g, width, k))
        else:
            # The UE retargeted stance puts the soles lower in the full-length shot.
            goal = g.op("MakeVector", X=0, Y=spec["y"] * 100 - (6 if name == "body" else 0), Z=width)
        g.ret(Goal=goal)
        g = g.fork(skip, (i + 1) * 500)
    g.ret(Goal=g.get("PreviewFrame"))

    g, p = pp.function(bp, "DrawPreview", [("Delta", pp.REAL)])
    g.branch(g.op("Greater_IntInt", A=g.get("PreviewWidth"), B=0))
    pending = g.op("Greater_IntInt", A=g.get("PreviewFrames"), B=0)
    moving = g.op("Less_DoubleDouble", A=g.get("PreviewGlide"), B=1)
    g.branch(g.op("BooleanOR", A=pending, B=moving))
    g.set("PreviewFrames", g.op("Max", A=0, B=g.op("Subtract_IntInt", A=g.get("PreviewFrames"), B=1)))
    # Smoothstep from the last displayed framing to the live bone, even if a second view interrupts a glide.
    step = mul(g, p["Delta"], 1000 / config["glide"])
    g.set("PreviewGlide", g.op("FMin", A=1, B=add(g, g.get("PreviewGlide"), step)))
    t = g.get("PreviewGlide")
    blend = mul(g, mul(g, t, t), sub(g, 3, mul(g, 2, t)))
    g.set("PreviewFrame", g.op("VLerp", A=g.get("PreviewFrom"), B=g.pure(me + "PreviewGoal", result="Goal"), Alpha=blend))
    frame = g.get("PreviewFrame")
    where = g.op("Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation", g.get("PreviewAvatar")),
                 B=g.op("MakeVector", X=400, Y=axis(g, frame, "X"), Z=axis(g, frame, "Y")))
    for name, _, _ in LAYERS:
        lens = g.get(name + "Lens")
        g.set("OrthoWidth", axis(g, frame, "Z"), CAPTURE + "2D", lens)
        g.run("SceneComponent:K2_SetWorldLocationAndRotation", lens, NewLocation=where,
              NewRotation=g.op("MakeRotator", Yaw=180), bTeleport=True)
        g.run("SceneCaptureComponent2D:CaptureScene", lens)

    g, p = pp.function(bp, "TickPreview", [("Delta", pp.REAL)])
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("PreviewAvatar")))
    g.run(me + "FitPreview")
    g.run(me + "PreviewInput", Delta=p["Delta"], Drag=0, Stick=g.get("PreviewStick"))
    g.set("PreviewStick", 0.0)
    g.run(me + "DrawPreview", Delta=p["Delta"])
    # Cold meshes can still be using the grey fallback after the initial frames.
    # Refresh the still at 0.1, 0.2, ... 6.4 seconds, even in a paused world.
    retry = g.get("PreviewRetry")
    g.branch(g.op("Less_DoubleDouble", A=retry, B=7.0))
    g.set("PreviewAge", add(g, g.get("PreviewAge"), p["Delta"]))
    g.branch(g.op("LessEqual_DoubleDouble", A=retry, B=g.get("PreviewAge")))
    g.set("PreviewRetry", mul(g, retry, 2.0))
    g.set("PreviewFrames", 1)


def build(wbp, data):
    import build_avatar_looks as b
    config = data["editor"]
    me = b.MENU_CLASS + ":"
    studio_material()
    lifecycle(wbp, b, me, data["choiceRule"]["buildSeeded"])
    focus(wbp, b, me, config["views"])
    turn_input(wbp, me, config)
    fit(wbp, config)
    camera(wbp, b, me, config)
    pp.BP.compile_blueprint(wbp)
