"""#2956: the indoor cat's hug, the stars round a petted rare cat, the ring where a carried cat goes down and the words when it
may not (BP_LundenIndoorCat, build_indoor_cats.py; the hand's side is cat_hand.py).

- A click (the pad's RT) with the cat in the arms hugs it (src/miele.js MieleHeld.onUse, its "Krama"): pulled in `pullCm` and
  squashed by `squash` in the first `squeeze` of the hug (tick: sin(pi t / squeeze)), a carried purr, the Hug clip (the held pose
  with the eyes shut, export-indoor-cats.js CARE_CLIPS) for the hug's `seconds` (hugTime x 2.5, cat.hugging), and src/pingping.js
  Hearts(scene, 14) from its head: the ponies' Burst / StepHearts (paddock_ponies.py) at the hug's own size and the ponies'
  pink heart material. A click within `cooldown` (hugTime x 0.7) of the last does nothing (Holdable's cooldown).
- Petted, a rare breed (BREEDS `rare`) has src/cat.js STARS round it (updateStars): each rises in a slow spiral (`cycle` s, 16
  to 24 cm out, 12 to 62 cm up) and twinkles, eased in and out with the pat; StaticMeshActors on the engine plane with a
  generated star material (buildStars' starTexture: a five-pointed star with a glow, additive), turned to the camera; the
  web's brightness is their size.
- Carried, the hand's tick asks AimRing what E would do (ChooseDown, which PutDownAim also uses): the web's faint white ring
  (src/main.js placeGhost: RingGeometry 0.035 to 0.05 m, opacity 0.45) lies where the cat would go down, and when the view
  is on a table the words "Katten får inte vara på bordet" (Kattungen, Miele) stand by the crosshair (src/main.js blockedText;
  build_ui.py RestPrompt reads AimOn and RefusalText, #3097); E on the table only clicks.
"""
import hashlib

import unreal as u

import player_parts as pp
import river_material

MEL, ASSETS = u.MaterialEditingLibrary, u.EditorAssetLibrary
FOLDER = "/Game/Lunden/Generated/IndoorCats"
STAR = FOLDER + "/M_LundenCatStar"
RING = FOLDER + "/M_LundenCatRing"
PLANE = "/Engine/BasicShapes/Plane.Plane"  # 100 x 100 cm, facing +Z
TAG = "Lunden.CatCareMaterial"
STAR_RGB = (1.0, 0.8, 0.3)  # src/cat.js buildStars: the first (gold) of the four tints
STAR_GAIN = 1.6  # #2956 *guess*: the web adds the stars untonemapped; this brightness reads by day and by lamp light
STAR_CODE = """float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float a = atan2(p.x, -p.y);
float edge = 0.22 + 0.34 * pow(abs(cos(2.5 * a)), 3.0);
float glow = 0.9 * saturate(1.0 - r / 0.35) + 0.25 * saturate(1.0 - r);
return (r < edge ? 1.0 : 0.0) + glow * (r < 1.0 ? 1.0 : 0.0);"""
RING_INNER = 0.035 / 0.05  # src/main.js placeGhost's RingGeometry(0.035, 0.05): inner over outer radius
RING_OPACITY = 0.45
RING_CODE = f"""float r = length(UV - 0.5) * 2.0;
return (r >= {RING_INNER:.4f} && r <= 1.0) ? 1.0 : 0.0;"""
RING_CM = 10.0  # the ring's outer diameter (0.05 m radius)
HEAD_UP = 25.0  # cm: #2956 *guess*: the held cat's head above its origin (x its size), where the hearts start
R, I, B, S, V = pp.REAL, pp.INT, pp.BOOL, pp.STRING, pp.VEC
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
SOUND = pp.BP.get_object_reference_type(u.SoundBase.static_class())
CLICK = "/Game/Lunden/Nerf/Audio/SW_LundenNerfClick"  # sfx.click (build_nerf.py, built first: cat_weapons.py needs its class)
AIM = [("Eye", V), ("Ahead", V), ("Reach", R), ("Outdoor", B), ("OutdoorFound", B), ("OutdoorSpot", V)]
VARIABLES = {
    # the export's hug, stars and refusal rows
    "HugPullCm": R, "HugSquash": R, "HugSeconds": R, "HugSqueeze": R, "HugCooldown": R, "StarCm": R, "StarCycle": R,
    "RefuseCat": S, "RefuseKitten": S, "RefuseMiele": S, "RefuseTail": S, "FigureRare": pp.array(B),
    # the hug and its hearts (paddock_ponies.py Burst / StepHearts' variables)
    "HugT": R, "Hugs": I, "LastHug": R, "Squeeze": R, "HugK": R, "HugPull": R, "HugLift": R, "Hearts": pp.array(ACTOR), "HeartDir": pp.array(V),
    "HeartFrom": pp.array(V), "HeartVel": pp.array(V), "HeartDelay": pp.array(R), "HeartPhase": pp.array(R), "HeartStart": R,
    "HeartLife": R, "HeartStagger": R, "HeartCm": R, "HeartScale": R, "HeartsLive": B, "HeartNow": R, "HeartFade": R, "HeartT": R,
    "HeartWobble": R, "HeartOut": R, "HeartDrift": R, "HeartBursts": I,
    # the stars
    "Stars": pp.array(ACTOR), "StarAngle": pp.array(R), "StarPhase": pp.array(R), "StarsOn": B, "PetPhase": R, "StarK": R,
    "StarLife": R, "StarA": R, "StarR": R, "StarSize": R, "StarShown": I,
    # the aim: AimOn -1 a table (refused), 0 nowhere, 1 a bed or a sofa, 2 the floor, 3 the ground outdoors
    "Ring": ACTOR, "AimOn": I, "AimSpot": V, "RingShown": B, "ClipAt": R, "RefuseSound": SOUND,
}
FUNCTIONS = ("SwapClip", "RefusalText", "ChooseDown", "PutDownAim", "AimRing", "HideRing", "Hug", "HugStep", "Burst",
             "StepHearts", "StepStars")


def _material(path, code, build):
    """A generated material from `code` (a Custom node on the plane's UVs), rebuilt only when its stamp changes."""
    stamp = hashlib.sha256((code + repr(build.__defaults__)).encode()).hexdigest()
    mat = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if mat and ASSETS.get_metadata_tag(mat, TAG) == stamp:
        return mat
    if not mat:
        folder, name = path.rsplit("/", 1)
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Could not create " + path)
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    uv = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -700, 200)
    custom = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -500, 200)
    pin = u.CustomInput()
    pin.set_editor_property("input_name", "UV")
    custom.set_editor_property("inputs", [pin])
    custom.set_editor_property("code", code)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    if not MEL.connect_material_expressions(uv, "", custom, "UV"):
        raise RuntimeError("Could not wire " + path)
    build(mat, custom)
    errors = list(MEL.recompile_material(mat) or [])
    if errors:
        raise RuntimeError(f"Could not compile {path}: {errors}")
    ASSETS.set_metadata_tag(mat, TAG, stamp)
    if not ASSETS.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return mat


def star_material():
    """M_LundenCatStar: additive, unlit gold star with its glow (buildStars: AdditiveBlending, toneMapped false)."""
    def build(mat, shape, rgb=STAR_RGB, gain=STAR_GAIN):
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
        k = river_material.display_gain() * gain
        colour = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -500, 0)
        colour.set_editor_property("constant", u.LinearColor(*(c * k for c in rgb), 1.0))
        times = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -250, 100)
        if not (MEL.connect_material_expressions(colour, "", times, "A") and MEL.connect_material_expressions(shape, "", times, "B")
                and MEL.connect_material_property(times, "", u.MaterialProperty.MP_EMISSIVE_COLOR)):
            raise RuntimeError("Could not wire " + STAR)
    return _material(STAR, STAR_CODE, build)


def ring_material():
    """M_LundenCatRing: translucent, unlit white at placeGhost's opacity, at the game's locked exposure (as M_LundenPlaceGhost)."""
    def build(mat, shape, opacity=RING_OPACITY):
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        k = river_material.display_gain()
        white = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -500, 0)
        white.set_editor_property("constant", u.LinearColor(k, k, k, 1.0))
        alpha = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -500, 350)
        alpha.set_editor_property("r", opacity)
        times = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -250, 250)
        if not (MEL.connect_material_property(white, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
                and MEL.connect_material_expressions(alpha, "", times, "A") and MEL.connect_material_expressions(shape, "", times, "B")
                and MEL.connect_material_property(times, "", u.MaterialProperty.MP_OPACITY)):
            raise RuntimeError("Could not wire " + RING)
    return _material(RING, RING_CODE, build)


def _plane_actor(spawner, at, label, tag, material, scale):
    a = spawner.spawn_actor_from_class(u.StaticMeshActor, at, u.Rotator())
    a.set_actor_label(label)
    a.tags = [u.Name(tag)]
    c = a.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(ASSETS.load_asset(PLANE))
    c.set_material(0, material)
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_editor_property("cast_shadow", False)
    a.set_actor_scale3d(u.Vector(scale, scale, scale))
    a.set_actor_hidden_in_game(True)
    return a


def place(spawner, home, spec, heart_material):
    """The level's hearts, stars and ring (tagged `indoor-cat-care:*`, replaced with the cat's other actors) and the controller's
    values from the export's hug, stars and refusal rows."""
    import math
    hug, stars, words = spec.get("hug"), spec.get("stars"), spec.get("refusal")
    if not hug or not stars or not words or spec["clipNames"][-4:] != ["Pet", "Held", "Hug", "Stand"]:
        raise RuntimeError("measurements.json interaction.indoorCats lacks the hug, stars, refusal or care clips: re-export with this commit (#2956)")
    click = ASSETS.load_asset(CLICK) if ASSETS.does_asset_exist(CLICK) else None
    if not click:
        raise RuntimeError("Build the Nerf blasters (build_nerf.py) first: a table refusing the cat plays their click (#3097)")
    hearts = [_plane_actor(spawner, home, f"Indoor cat heart {i}", "indoor-cat-care:heart", heart_material, .001)
              for i in range(int(hug["hearts"]))]
    star = star_material()
    shown = [_plane_actor(spawner, home, f"Indoor cat star {i}", "indoor-cat-care:star", star, .001) for i in range(int(stars["count"]))]
    ring = _plane_actor(spawner, home, "Indoor cat ring", "indoor-cat-care:ring", ring_material(), RING_CM / 100)
    n = len(hearts)
    return {
        "HugPullCm": float(hug["pullCm"]), "HugSquash": float(hug["squash"]), "HugSeconds": float(hug["seconds"]),
        "HugSqueeze": float(hug["squeeze"]), "HugCooldown": float(hug["cooldown"]), "HugT": 1.0, "LastHug": -100.0,
        "StarCm": float(stars["sizeCm"]), "StarCycle": float(stars["cycle"]),
        "RefuseCat": words["cat"], "RefuseKitten": words["kitten"], "RefuseMiele": words["miele"], "RefuseTail": words["tail"],
        "FigureRare": [bool(c.get("rare")) and not c.get("miele") for c in spec["cats"]],  # (src/cat.js updatePetting: breed.rare)
        "Hearts": hearts, "HeartDir": [u.Vector(math.sin(i * 2.39996), math.cos(i * 2.39996), 0) for i in range(n)],
        "HeartFrom": [u.Vector() for _ in range(n)], "HeartVel": [u.Vector() for _ in range(n)],
        "HeartLife": float(hug["heartLife"]), "HeartStagger": float(hug["heartStagger"]),
        "HeartDelay": [i * float(hug["heartStagger"]) for i in range(n)], "HeartPhase": [float(i) for i in range(n)],
        "HeartCm": float(hug["heartCm"]), "HeartScale": 1.0, "HeartsLive": False,
        "Stars": shown, "StarAngle": [i * 2.39996 for i in range(len(shown))], "StarPhase": [i / len(shown) for i in range(len(shown))],
        "Ring": ring, "AimOn": 0, "RefuseSound": click,
    }


def _both(g, *conditions):
    result = conditions[0]
    for c in conditions[1:]:
        result = g.op("BooleanAND", A=result, B=c)
    return result


def _split(g, vector):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=vector)
    return [pp.out(node, k) for k in "XYZ"]


def _inside(g, value, low, high):
    return g.op("InRange_FloatFloat", Value=value, Min=low, Max=high, InclusiveMin=True, InclusiveMax=True)


def _figure(g):
    return g.item(g.get("FigureActors"), g.get("Figure"))


def build_early(bp, me):
    """SwapClip, RefusalText, HideRing and the hearts' Burst / StepHearts (after PlayClip and Say; before PutDown calls HideRing)."""
    import paddock_ponies

    # SwapClip(Index): another clip at the same time in it (the Held and Hug clips are one motion, eyes open or shut)
    g, p = pp.function(bp, "SwapClip", [("Index", I)])
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Figure"), B=0))
    comp = g.item(g.get("Figures"), g.get("Figure"))
    g.set("ClipAt", g.pure("SkeletalMeshComponent:GetPosition", target=comp))
    g.run(me + "PlayClip", Index=p["Index"])
    g.run("SkeletalMeshComponent:SetPosition", target=g.item(g.get("Figures"), g.get("Figure")), InPos=g.get("ClipAt"), bFireNotifies=False)

    # RefusalText -> Text: src/main.js blockedText (Miele, Kattungen or Katten)
    g, _ = pp.function(bp, "RefusalText", outputs=[("Text", S)], pure=True)
    who = g.op("SelectString", A=g.get("RefuseKitten"), B=g.get("RefuseCat"), bPickA=g.get("IsKitten"))
    who = g.op("SelectString", A=g.get("RefuseMiele"), B=who, bPickA=g.get("IsMiele"))
    g.ret(Text=g.pure("KismetStringLibrary:Concat_StrStr", A=who, B=g.get("RefuseTail")))

    # HideRing: the ring goes (the cat put down, hidden, or no longer carried)
    g, _ = pp.function(bp, "HideRing")
    g.branch(g.get("RingShown"))
    g.set("RingShown", False)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Ring")))
    g.run("Actor:SetActorHiddenInGame", target=g.get("Ring"), bNewHidden=True)

    # the hearts (src/pingping.js Hearts at the hug's size)
    paddock_ponies.burst(bp)
    paddock_ponies.step_hearts(bp)


def build(bp, me, held, hug_clip):
    """ChooseDown, PutDownAim, AimRing, Hug, HugStep and StepStars (after PutDown, Purr and build_early; before Step)."""
    # ChooseDown(aim): src/main.js place for a `softOnly` thing (#2656's PutDownAim, now without acting): the nearest top under
    # the view; a bed or a sofa takes the cat, a table or a worktop refuses it; else the floor indoors, else the ground outdoors
    g, p = pp.function(bp, "ChooseDown", AIM)
    g.set("AimOn", 0)
    g.branch(g.get("Carried"))
    g.set("SoftAlong", -1.0)
    _, _, az = _split(g, p["Ahead"])
    _, _, ez = _split(g, p["Eye"])
    down = g.branch(g.op("Less_DoubleDouble", A=az, B=-0.001))
    low, index, done = g.loop(g.get("SoftMin"))
    x0, y0, z = _split(g, low)
    x1, y1, _ = _split(g, g.item(g.get("SoftMax"), index))
    g.set("SoftTry", g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=z, B=ez), B=az))  # (a variable, as FindSpot's Along)
    along = g.get("SoftTry")
    point = g.op("Add_VectorVector", A=p["Eye"], B=g.op("Multiply_VectorFloat", A=p["Ahead"], B=along))
    px, py, _ = _split(g, point)
    nearer = g.op("BooleanOR", A=g.op("Less_DoubleDouble", A=g.get("SoftAlong"), B=0.0), B=g.op("Less_DoubleDouble", A=along, B=g.get("SoftAlong")))
    g.branch(_both(g, _inside(g, along, 0.0, g.op("FMin", A=p["Reach"], B=g.get("Limit"))), _inside(g, px, x0, x1), _inside(g, py, y0, y1), nearer))
    g.set("SoftAlong", along)
    g.set("SoftSpot", g.op("MakeVector", X=px, Y=py, Z=z))
    d = g.fork(done, 700)
    top = d.get("TopAlong")
    soft = d.get("SoftAlong")
    has_soft = d.op("GreaterEqual_DoubleDouble", A=soft, B=0.0)
    hard_first = _both(d, d.op("GreaterEqual_DoubleDouble", A=top, B=0.0),
                       d.op("BooleanOR", A=d.op("Not_PreBool", A=has_soft), B=d.op("Less_DoubleDouble", A=top, B=soft)))
    not_table = d.branch(d.op("Not_PreBool", A=hard_first))
    on_soft = d.branch(has_soft)
    d.set("AimOn", 1)
    d.set("AimSpot", d.get("SoftSpot"))
    refuse = d.fork(not_table, 1000)
    refuse.set("AimOn", -1)
    f = d.fork(on_soft, 1200)
    no_floor = f.branch(f.op("GreaterEqual_DoubleDouble", A=f.get("FloorAlong"), B=0.0))
    f.set("AimOn", 2)
    f.set("AimSpot", f.get("FloorSpot"))
    for chain in (f.fork(no_floor, 1400), g.fork(down, 1600)):  # no floor, or looking up: the ground outdoors only
        chain.branch(_both(chain, p["Outdoor"], p["OutdoorFound"]))
        chain.set("AimOn", 3)
        chain.set("AimSpot", p["OutdoorSpot"])

    # PutDownAim(aim): E with the cat in the arms (cat_hand.py): down where ChooseDown says, or refused with the web's words
    g, p = pp.function(bp, "PutDownAim", AIM)
    g.run(me + "ChooseDown", **{name: p[name] for name, _ in AIM})
    g.set("PlaceOn", g.get("AimOn"))
    refused = g.branch(g.op("NotEqual_IntInt", A=g.get("AimOn"), B=-1))
    g.branch(g.op("Greater_IntInt", A=g.get("AimOn"), B=0))
    g.run(me + "PutDown", Location=g.get("AimSpot"), OnSoft=g.op("EqualEqual_IntInt", A=g.get("AimOn"), B=1),
          Outside=g.op("EqualEqual_IntInt", A=g.get("AimOn"), B=3))
    r = g.fork(refused, 600)
    r.set("Refusals", r.op("Add_IntInt", A=r.get("Refusals"), B=1))
    r.run("GameplayStatics:PlaySoundAtLocation", Sound=r.get("RefuseSound"), Location=p["Eye"])  # (src/main.js use: a blocked target clicks)

    # AimRing(aim): every tick while carried (cat_hand.py): the ring where E would put it down. At a table the words stand by
    # the crosshair while it is aimed at (#3097: build_ui.py RestPrompt reads AimOn and RefusalText), as the web's focus label
    g, p = pp.function(bp, "AimRing", AIM)
    g.run(me + "ChooseDown", **{name: p[name] for name, _ in AIM})
    g.set("RingShown", g.op("Greater_IntInt", A=g.get("AimOn"), B=0))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Ring")))
    g.run("Actor:SetActorHiddenInGame", target=g.get("Ring"), bNewHidden=g.op("Not_PreBool", A=g.get("RingShown")))
    g.run("Actor:K2_SetActorLocation", target=g.get("Ring"),
          NewLocation=g.op("Add_VectorVector", A=g.get("AimSpot"), B=g.op("MakeVector", X=0.0, Y=0.0, Z=0.5)), bSweep=False, bTeleport=True)

    # Hug -> Used: src/miele.js MieleHeld.onUse (a click / RT with the cat in the arms)
    g, _ = pp.function(bp, "Hug", outputs=[("Used", B)])
    loose = g.branch(g.get("Carried"))
    now = g.pure("GameplayStatics:GetTimeSeconds")
    early = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("LastHug")), B=g.get("HugCooldown")))
    g.set("LastHug", g.pure("GameplayStatics:GetTimeSeconds"))
    g.set("HugT", 0.0)
    g.set("Hugs", g.op("Add_IntInt", A=g.get("Hugs"), B=1))
    # #2876: main.js miele.onHug: Miele's hugs have a counter of their own, another cat's is a pat
    g.run(me + "CountStat", Key=g.op("SelectString", A="mieleHugs", B="petted", bPickA=g.get("IsMiele")), Amount=1)
    g.run(me + "CountStat", Key="kittenPets", Amount=g.op("SelectInt", A=1, B=0, bPickA=g.get("IsKitten")))
    g.run(me + "PhotoOnce")  # main.js: pet and hug share cat.photoOnce()
    g.run(me + "Purr", Kind=2)  # MieleHeld.purr: a new carried purr, renewed from here
    g.set("PurrT", g.get("PurrCarry"))
    g.run(me + "SwapClip", Index=hug_clip)
    g.set("HeartBursts", g.op("Add_IntInt", A=g.get("HeartBursts"), B=1))
    head = g.op("Multiply_DoubleDouble", A=g.item(g.get("FigureSize"), g.get("Figure")), B=HEAD_UP)
    g.run(me + "Burst", At=g.op("Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=_figure(g)),
                                B=g.op("MakeVector", X=0.0, Y=0.0, Z=head)))
    g.ret(Used=True)
    g.fork(early, 500).ret(Used=True)  # (the click is the cat's)
    g.fork(loose, 600).ret(Used=False)

    # HugStep(Dt): MieleHeld.update / tick while it is in the arms: the hug's time, the squeeze, the eyes open again after it
    g, p = pp.function(bp, "HugStep", [("Dt", R)])
    g.branch(g.op("Less_DoubleDouble", A=g.get("HugT"), B=1.0))
    g.set("HugT", g.op("FMin", A=1.0, B=g.op("Add_DoubleDouble", A=g.get("HugT"), B=g.op("Divide_DoubleDouble", A=p["Dt"], B=g.get("HugSeconds")))))
    first = g.op("Less_DoubleDouble", A=g.get("HugT"), B=g.get("HugSqueeze"))
    wave = g.op("Sin", A=g.op("MultiplyByPi", Value=g.op("Divide_DoubleDouble", A=g.get("HugT"), B=g.get("HugSqueeze"))))
    g.set("Squeeze", g.op("SelectFloat", A=wave, B=0.0, bPickA=first))
    # (each through a variable before the vector maths, paddock_ponies.py Burst's note)
    g.set("HugK", g.op("Multiply_DoubleDouble", A=g.get("Squeeze"), B=g.get("HugSquash")))
    g.set("HugPull", g.op("Multiply_DoubleDouble", A=g.get("Squeeze"), B=g.op("Multiply_DoubleDouble", A=g.get("HugPullCm"), B=-1.0)))
    g.set("HugLift", g.op("Multiply_DoubleDouble", A=g.get("Squeeze"), B=1.5))  # (MieleHeld.tick: 0.015 m up)
    g.run("Actor:K2_SetActorRelativeLocation", target=_figure(g),
          NewRelativeLocation=g.op("Add_VectorVector", A=g.get("HeldCm"), B=g.op("MakeVector", X=g.get("HugPull"), Y=0.0, Z=g.get("HugLift"))),
          bSweep=False, bTeleport=True)
    # three's x across, y up, z along the nose: Unreal's X, Z and Y on the figure (Interchange's +Y nose)
    g.run("Actor:SetActorRelativeScale3D", target=_figure(g),
          NewRelativeScale=g.op("MakeVector", X=g.op("Add_DoubleDouble", A=1.0, B=g.op("Multiply_DoubleDouble", A=g.get("HugK"), B=0.3)),
                                Y=g.op("Subtract_DoubleDouble", A=1.0, B=g.get("HugK")),
                                Z=g.op("Subtract_DoubleDouble", A=1.0, B=g.op("Multiply_DoubleDouble", A=g.get("HugK"), B=0.15))))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("HugT"), B=1.0))
    g.run(me + "SwapClip", Index=held)

    # StepStars(Dt): src/cat.js updateStars while a rare cat is petted
    g, p = pp.function(bp, "StepStars", [("Dt", R)])
    off = g.branch(_both(g, g.get("Visible"), g.op("Greater_DoubleDouble", A=g.get("PetT"), B=0.0),
                         g.op("GreaterEqual_IntInt", A=g.get("Figure"), B=0)))
    g.branch(g.item(g.get("FigureRare"), g.get("Figure")))
    g.set("PetPhase", g.op("Add_DoubleDouble", A=g.get("PetPhase"), B=p["Dt"]))
    g.set("StarK", g.op("Multiply_DoubleDouble", A=g.op("FMin", A=1.0, B=g.op("Divide_DoubleDouble", A=g.get("PetPhase"), B=0.4)),
                        B=g.op("FMin", A=1.0, B=g.op("Divide_DoubleDouble", A=g.get("PetT"), B=0.4))))
    g.set("StarsOn", True)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    base = g.pure("Actor:K2_GetActorLocation", target=_figure(g))
    star, index, _ = g.loop(g.get("Stars"))
    phase = g.op("Add_DoubleDouble", A=g.op("Divide_DoubleDouble", A=g.get("PetPhase"), B=g.get("StarCycle")), B=g.item(g.get("StarPhase"), index))
    g.set("StarLife", g.op("Fraction", A=phase))
    life = g.get("StarLife")
    g.set("StarA", g.op("Add_DoubleDouble", A=g.item(g.get("StarAngle"), index), B=g.op("Multiply_DoubleDouble", A=life, B=1.8)))
    g.set("StarR", g.op("Add_DoubleDouble", A=16.0, B=g.op("Multiply_DoubleDouble", A=life, B=8.0)))
    twinkle = g.op("Add_DoubleDouble", A=0.7, B=g.op("Multiply_DoubleDouble", A=0.3, B=g.op("Sin", A=g.op("Add_DoubleDouble",
                   A=g.op("Multiply_DoubleDouble", A=g.get("PetPhase"), B=9.0), B=g.op("Conv_IntToDouble", InInt=index)))))
    bright = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.get("StarK"), B=g.op("Sin", A=g.op("MultiplyByPi", Value=life))), B=twinkle)
    g.set("StarSize", g.op("FMax", A=g.op("Multiply_DoubleDouble", A=g.op("FMax", A=bright, B=0.0), B=g.op("Divide_DoubleDouble", A=g.get("StarCm"), B=100.0)), B=0.001))
    at = g.op("Add_VectorVector", A=base, B=g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=g.op("Sin", A=g.get("StarA")), B=g.get("StarR")),
                                                Y=g.op("Multiply_DoubleDouble", A=g.op("Cos", A=g.get("StarA")), B=g.get("StarR")),
                                                Z=g.op("Add_DoubleDouble", A=12.0, B=g.op("Multiply_DoubleDouble", A=g.get("StarLife"), B=50.0))))
    g.run("Actor:SetActorHiddenInGame", target=star, bNewHidden=False)
    g.run("Actor:K2_SetActorLocationAndRotation", target=star, NewLocation=at,
          NewRotation=g.op("MakeRotFromZ", Z=g.op("Subtract_VectorVector", A=eye, B=at)), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorScale3D", target=star, NewScale3D=g.op("MakeVector", X=g.get("StarSize"), Y=g.get("StarSize"), Z=g.get("StarSize")))
    h = g.fork(off, 900)  # not petted (or not rare): the stars go once
    h.set("PetPhase", 0.0)
    h.branch(h.get("StarsOn"))
    h.set("StarsOn", False)
    star, _, _ = h.loop(h.get("Stars"))
    h.run("Actor:SetActorHiddenInGame", target=star, bNewHidden=True)
