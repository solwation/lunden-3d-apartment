"""#3232: the jetpack's smoke, the orange glow at the bottom of the view and where the pack was left, on BP_LundenJetpack
(src/jetpack.js Jetpack.update: puffs, #jet-glow; saveState / loadState), built by build_jetpack.py:

- Smoke(Delta): while it thrusts, a puff out of each nozzle every 0.035 s (SMOKE = 60 in a ring), as one instance of the
  component `Smoke` (one draw call): its place, and as custom data its first velocity (sideways 0.6 m/s, down 2.5 ... 4 m/s
  and half the fall), its birth and its life of 1 ... 1.6 s. The web moves each puff every frame (v *= 1 - 2.5 dt, + 0.6
  m/s2 up); M_LundenJetpackSmoke has the same motion in closed form at the component's clock (custom primitive data 0),
  turns the puff to the view and draws puffTexture at the web's grey and opacity. The game writes only the new puffs and
  the clock. The smoke is lit by the scene and glows SMOKE_GLOW of the web's unlit grey (coffee_steam.py's way): lit
  translucency alone left it dark grey against the sunlit courtyard, where the web's is a light grey;
- the glow is in WBP_LundenJetpackHeat (SetGlow): the web's radial gradient over the bottom 22 % at 0.85 x k;
- SaveJetpack / LoadJetpack: `l1007.jetpack.*` in the player's save (KitchenValues): on the hook, on the back, or on the
  ground with its place (cm) and yaw, written when it changes and read once when the game starts."""
import math

import unreal as u

import player_parts as pp
import river_fishing_input as inputs
from build_network_peers import local_value

FOLDER = "/Game/Lunden/Generated/Jetpack"
MATERIAL = FOLDER + "/M_LundenJetpackSmoke"
GLOW = FOLDER + "/M_LundenJetpackGlow"
PLANE = "/Engine/BasicShapes/Plane"
COUNT = 60
TINY = 0.001     # the instances' own size: the material lays the quad out
SIZE = 90 * math.tan(math.radians(72 / 2))  # PointsMaterial size 0.9 as drawn at PLAYER.fov 72 (coffee_steam.py), cm
GLOW_SHARE, GLOW_HIGH = .85, .22
SMOKE_GLOW = 0.6  # *guess*, as coffee_steam.STEAM_GLOW
FUNCTIONS = ("Smoke", "SaveJetpack", "LoadJetpack")
VARIABLES = {"SmokeT": pp.REAL, "NextPuff": pp.REAL, "PuffI": pp.INT, "Puffs": pp.INT, "SmokeUntil": pp.REAL,
             "SavedState": pp.INT, "Loaded": pp.BOOL}
ISM = "InstancedStaticMeshComponent:"
MAP = "BlueprintMapLibrary:"
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
SAVE_MAP, KEY = "KitchenValues", "l1007.jetpack."
WEB = ("const SMOKE = 60;", "size: 0.9, map: puffTexture(), vertexColors: true, transparent: true, depthWrite: false",
       "this.nextPuff = 0.035;", "q.p.set(s * 0.105, -0.25, 0.13).applyMatrix4(this.flames.matrixWorld);",
       "q.v.set((Math.random() - 0.5) * 0.6, -2.5 - Math.random() * 1.5 + Math.min(0, p.vy) * 0.5, (Math.random() - 0.5) * 0.6);",
       "q.t = 0; q.life = 1 + Math.random() * 0.6;", "q.v.multiplyScalar(Math.max(0, 1 - 2.5 * dt)); q.v.y += 0.6 * dt;",
       "const a = q.t / q.life, gy = 0.55 + 0.25 * a;", "ca.setXYZW(i, gy, gy, gy, 0.5 * (1 - a) * Math.min(1, q.t * 10));",
       "gr.addColorStop(0.5, 'rgba(255,255,255,.45)')", "glow.style.opacity = this.seen ? 0 : (this.k * 0.85).toFixed(2);")
WEB_CSS = ("height: 22vh;", "radial-gradient(ellipse 60% 100% at 50% 100%, rgba(255, 150, 40, .55), rgba(255, 80, 20, .18) 55%, transparent 80%)")

MOVE = """float t = Now - Birth;
if (t < 0 || t >= Life) return float3(0, 0, 0);
float gone = (1 - exp(-2.5 * t)) / 2.5;
float3 v = float3(VX, VY, VZ);
float3 p = float3(v.x * gone, v.y * gone, (v.z - 24) * gone + 24 * t);
return p + ((UV.x - 0.5) * ResolvedView.ViewRight + (0.5 - UV.y) * ResolvedView.ViewUp) * %.4f;""" % SIZE
ALPHA = """float t = Now - Birth;
if (t < 0 || t >= Life) return 0;
float r = saturate(length(UV - 0.5) * 2);
float soft = r < 0.5 ? lerp(1, 0.45, r * 2) : lerp(0.45, 0, r * 2 - 1);
return soft * 0.5 * (1 - t / Life) * min(1, t * 10);"""
GREY = "return 0.55 + 0.25 * saturate((Now - Birth) / Life);"
GRADIENT = """float r = length(float2((UV.x - 0.5) / 0.6, 1 - UV.y));
float4 a = float4(255, 150, 40, 0) / 255 * 0.55 + float4(0, 0, 0, 0.55);
float4 b = float4(255, 80, 20, 0) / 255 * 0.18 + float4(0, 0, 0, 0.18);
float4 c = r < 0.55 ? lerp(a, b, r / 0.55) : lerp(b, float4(0, 0, 0, 0), saturate((r - 0.55) / 0.25));
return float4(pow(c.rgb / max(c.a, 1e-4), 2.2), c.a);"""


def check_web(repo):
    text, page = ((repo / f).read_text(encoding="utf-8") for f in ("src/jetpack.js", "index.html"))
    main = (repo / "src/main.js").read_text(encoding="utf-8")
    from build_jetpack import CHEAT, SIGN_FRAME, SIGN_GULL
    web_on = CHEAT["on"].replace("Mellanslag ger", "Mellanslag eller pil upp ger")
    gone = [t for t in (*[CHEAT[k] for k in ("worn", "out", "roofed")], web_on) if f"'{t}'" not in main]
    gone += [line for line in WEB + (SIGN_FRAME, SIGN_GULL) if line not in text]
    gone += [line for line in ("p.y = waterYAt(p.x, p.z) - WALK.waterDepth + 0.02; this.vy = 1; this.swim = null;",)
             if line not in (repo / "src/player.js").read_text(encoding="utf-8")]
    gone += [line for line in ("waterDepth: 0.15,",) if line not in (repo / "src/config.js").read_text(encoding="utf-8")] + [line for line in WEB_CSS if line not in page]
    if gone:
        raise RuntimeError("the web's jetpack smoke or glow changed: update jetpack_smoke.py: " + " | ".join(gone))


def materials(fresh_material, save, stamp, current):
    from river_fish import custom, expr, primitive
    mel, kinds = u.MaterialEditingLibrary, u.CustomMaterialOutputType
    if not current(MATERIAL, stamp):
        m = fresh_material(MATERIAL)
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
        m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("used_with_instanced_static_meshes", True)
        m.set_editor_property("max_world_position_offset_displacement", 300.0)
        pins = {"UV": (expr(m, u.MaterialExpressionTextureCoordinate, -1200, -100, coordinate_index=0), ""),
                "Now": (primitive(m, "Now", 0, -1200, 0), "")}
        for i, name in enumerate(("VX", "VY", "VZ", "Birth", "Life")):
            pins[name] = (expr(m, u.MaterialExpressionPerInstanceCustomData, -1200, 100 + 90 * i, data_index=i, const_default_value=0.0), "")
        clock = {k: pins[k] for k in ("Now", "Birth", "Life")}
        nodes = ((custom(m, "Lunden jetpack puff's way", MOVE, pins, -600, 0, kinds.CMOT_FLOAT3), u.MaterialProperty.MP_WORLD_POSITION_OFFSET),
                 (custom(m, "Lunden jetpack puff's opacity", ALPHA, {"UV": pins["UV"], **clock}, -600, 300, kinds.CMOT_FLOAT1), u.MaterialProperty.MP_OPACITY),
                 (custom(m, "Lunden jetpack puff's grey", GREY, clock, -600, 500, kinds.CMOT_FLOAT1), u.MaterialProperty.MP_BASE_COLOR),
                 (expr(m, u.MaterialExpressionConstant, -600, 650, r=1.0), u.MaterialProperty.MP_ROUGHNESS))
        import river_material
        grey = nodes[2][0]
        glow = expr(m, u.MaterialExpressionMultiply, -300, 800, const_b=SMOKE_GLOW * river_material.display_gain())
        if not mel.connect_material_expressions(grey, "", glow, "A"):
            raise RuntimeError("Cannot wire the smoke's glow")
        nodes = (*nodes, (glow, u.MaterialProperty.MP_EMISSIVE_COLOR))
        for node, prop in nodes:
            if not mel.connect_material_property(node, "", prop):
                raise RuntimeError(f"Cannot wire {prop} of {MATERIAL}")
        mel.recompile_material(m)
        save(m, stamp)
    if not current(GLOW, stamp):
        m = fresh_material(GLOW)
        m.set_editor_property("material_domain", u.MaterialDomain.MD_UI)
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        uv = expr(m, u.MaterialExpressionTextureCoordinate, -900, 0, coordinate_index=0)
        node = custom(m, "Lunden #jet-glow", GRADIENT, {"UV": (uv, "")}, -600, 0, kinds.CMOT_FLOAT4)
        for channels, prop in (("rgb", u.MaterialProperty.MP_EMISSIVE_COLOR), ("a", u.MaterialProperty.MP_OPACITY)):
            part = expr(m, u.MaterialExpressionComponentMask, -300, 0 if channels == "rgb" else 200, r="r" in channels, g="g" in channels,
                        b="b" in channels, a="a" in channels)
            if not mel.connect_material_expressions(node, "", part, "") or not mel.connect_material_property(part, "", prop):
                raise RuntimeError(f"Cannot wire {prop} of {GLOW}")
        mel.recompile_material(m)
        save(m, stamp)
    return u.EditorAssetLibrary.load_asset(MATERIAL), u.EditorAssetLibrary.load_asset(GLOW)


def glow_widget(bp, lookup, add):
    """The glow behind the heat bar in WBP_LundenJetpackHeat (called before its functions are built)."""
    if not lookup(bp, "GlowImage"):
        box = add(bp, u.InvalidationBox, "Glow", "Root")
        box.set_editor_property("can_cache", False)
        add(bp, u.Image, "GlowImage", "Glow")
    slot = lookup(bp, "Glow").get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 1 - GLOW_HIGH), maximum=u.Vector2D(1, 1)))
    slot.set_offsets(u.Margin(0, 0, 0, 0))
    image = lookup(bp, "GlowImage")
    brush = image.get_editor_property("brush")
    brush.set_editor_property("resource_object", u.EditorAssetLibrary.load_asset(GLOW))
    image.set_editor_property("brush", brush)
    lookup(bp, "Glow").set_editor_property("render_opacity", 0.0)


def glow_graph(bp):
    g, p = pp.function(bp, "SetGlow", [("K", pp.REAL)])
    g.run("/Script/UMG.Widget:SetRenderOpacity", g.get("Glow"), InOpacity=g.op("Multiply_DoubleDouble", A=p["K"], B=GLOW_SHARE))


def component(bp, material):
    """The smoke's instances (`Puff`), all unborn."""
    sub, lib = u.get_engine_subsystem(u.SubobjectDataSubsystem), u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    names = {str(lib.get_variable_name(sub.k2_find_subobject_data_from_handle(h))): h for h in handles}
    handle = names.get("Puff")
    if handle is None:
        handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=names.get("DefaultSceneRoot", handles[0]), new_class=u.InstancedStaticMeshComponent, blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text("Puff")):
            raise RuntimeError(f"Could not add the smoke: {reason}")
    ism = lib.get_object(sub.k2_find_subobject_data_from_handle(handle))
    ism.set_editor_property("static_mesh", u.EditorAssetLibrary.load_asset(PLANE))
    ism.set_editor_property("num_custom_data_floats", 5)
    ism.set_editor_property("cast_shadow", False)
    ism.set_collision_profile_name("NoCollision")
    ism.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    ism.set_editor_property("can_character_step_up_on", u.CanBeCharacterBase.ECB_NO)
    ism.set_editor_property("can_ever_affect_navigation", False)
    ism.set_material(0, material)


def _f(g, op, a, b):
    return g.op(op + "_DoubleDouble", A=a, B=b)


def _random(g, lo, hi):
    return g.op("RandomFloatInRange", Min=lo, Max=hi)


def build(bp, me, worn, ground, on_back):
    """`on_back(g)`: worn and thrusting."""
    # Smoke(Delta)
    g, p = pp.function(bp, "Smoke", [("Delta", pp.REAL)])
    burning = local_value(g, "Burning", pp.BOOL, on_back(g))
    g.branch(g.op("BooleanOR", A=burning, B=_f(g, "Less", g.get("SmokeT"), g.get("SmokeUntil"))))
    fresh = g.fork(g.branch(g.op("Less_IntInt", A=g.pure(ISM + "GetInstanceCount", g.get("Puff")), B=COUNT)), 700)
    first = g  # the ring, once: at the pack, unborn (with no collision: a puff under the feet held the take-off back)
    first.run("PrimitiveComponent:SetCollisionEnabled", first.get("Puff"), NewType="NoCollision")
    n, _ = first.count(1, COUNT)
    first.run(ISM + "AddInstance", first.get("Puff"), InstanceTransform=first.op(
        "MakeTransform", Location=inputs.location(first, first.get("Me")), Scale=first.op("MakeVector", X=TINY, Y=TINY, Z=TINY)), bWorldSpace=True)
    g = fresh
    g.set("SmokeT", _f(g, "Add", g.get("SmokeT"), p["Delta"]))
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", g.get("Puff"), DataIndex=0, Value=g.get("SmokeT"))
    g.set("NextPuff", _f(g, "Subtract", g.get("NextPuff"), p["Delta"]))
    g.branch(g.op("BooleanAND", A=burning, B=_f(g, "LessEqual", g.get("NextPuff"), 0.0)))
    g.set("NextPuff", .035)
    g.set("SmokeUntil", _f(g, "Add", g.get("SmokeT"), 1.7))
    i, _ = g.count(0, 1)
    side = g.op("SelectFloat", A=-10.5, B=10.5, bPickA=g.op("EqualEqual_IntInt", A=i, B=0))
    g.set("PuffI", g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.get("PuffI"), B=1), B=COUNT))
    g.set("Puffs", g.op("Add_IntInt", A=g.get("Puffs"), B=1))
    nozzle = g.op("TransformLocation", T=g.pure("Actor:GetTransform", g.get("Flames")), Location=g.op("MakeVector", X=side, Y=13.0, Z=-25.0))
    g.run(ISM + "UpdateInstanceTransform", g.get("Puff"), InstanceIndex=g.get("PuffI"), NewInstanceTransform=g.op(
        "MakeTransform", Location=nozzle, Scale=g.op("MakeVector", X=TINY, Y=TINY, Z=TINY)), bWorldSpace=True, bMarkRenderStateDirty=False, bTeleport=True)
    falling = _f(g, "Multiply", g.op("FMin", A=0.0, B=g.get("Vy")), .5)
    data = (_random(g, -30.0, 30.0), _random(g, -30.0, 30.0), _f(g, "Add", _random(g, -400.0, -250.0), falling), g.get("SmokeT"), _random(g, 1.0, 1.6))
    for k, value in enumerate(data):
        g.run(ISM + "SetCustomDataValue", g.get("Puff"), InstanceIndex=g.get("PuffI"), CustomDataIndex=k, CustomDataValue=value,
              bMarkRenderStateDirty=k == len(data) - 1)

    # SaveJetpack(): saveState, when the state changed (its place is fixed while it stands on the ground)
    g, _ = pp.function(bp, "SaveJetpack")
    g.branch(g.op("BooleanAND", A=g.get("Loaded"), B=g.op("NotEqual_IntInt", A=g.get("State"), B=g.get("SavedState"))))
    g.set("SavedState", g.get("State"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    keep = local_value(g, "Keep", pp.BP.get_object_reference_type(u.load_class(None, SAVE)), saved)
    spot = [pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("Spot")), k) for k in "XYZ"]
    for name, value in (("state", g.op("Conv_IntToDouble", InInt=g.get("State"))), *zip("xyz", spot), ("yaw", g.get("SpotYaw"))):
        g.run(MAP + "Map_Add", TargetMap=g.get(SAVE_MAP, SAVE, keep), Key=KEY + name, Value=value)
    g.run(LIBRARY + ":WriteSave", Save=keep)

    # LoadJetpack(): loadState, once
    g, _ = pp.function(bp, "LoadJetpack")
    g.branch(g.op("Not_PreBool", A=g.get("Loaded")))
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    keep = local_value(g, "Keep", pp.BP.get_object_reference_type(u.load_class(None, SAVE)), saved)
    g.set("Loaded", True)
    held = lambda g, name: pp.out(g.node_of(MAP + "Map_Find", TargetMap=g.get(SAVE_MAP, SAVE, keep), Key=KEY + name), "Value")  # noqa: E731
    state = local_value(g, "Kept", pp.INT, g.op("Round", A=held(g, "state")))
    g.set("SavedState", state)
    g.branch(g.op("EqualEqual_IntInt", A=g.get("State"), B=0))  # (not when it is already off its hook: a test or the first press)
    other = g.branch(g.op("EqualEqual_IntInt", A=state, B=ground))
    g.set("Spot", g.op("MakeVector", X=held(g, "x"), Y=held(g, "y"), Z=held(g, "z")))
    g.set("SpotYaw", held(g, "yaw"))
    g.set("State", ground)
    g.run(me + "Place", At=g.get("Spot"), Yaw=g.get("SpotYaw"))
    h = g.fork(other, 900)
    h.branch(h.op("EqualEqual_IntInt", A=state, B=worn))
    h.run(me + "PutOn")
