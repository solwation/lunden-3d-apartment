"""The Spider-Man suit (#3042; the web's src/spidersuit.js, #597 / #600 / #636, and player.js climb / swing / fling).

    run-python.ps1 tools/unreal-engine/python/build_spider_suit.py [--check]

Inputs: tools/unreal-engine/spider-contract.json (spider-contract.mjs: SPIDER in centimetres, the drawer, the words),
measurements.json interaction.storage (the suit's MALM drawer) and landing-params.json (FALL.hurt). Generated (under
/Game/Lunden/Generated/SpiderSuit): M_LundenSpiderCloth with its red and blue instances, M_LundenSpiderWeb (unlit,
see-through: the web's splat drawn from its UVs, or a plain strand) and BP_LundenSpiderSuit; in Level_l1007_interaction
(tag spidersuit:597) the folded suit in the second drawer of the MALM in Sovrum 2 (on the drawer's pivot), its E pick,
the strand and SPIDER.web.max splats, and the controller.

BP_LundenSpiderSuit follows the web:
  - E on the suit in the open drawer puts it on (SpiderSuit.putOn): the folded suit goes, Space jumps SPIDER.jump.
  - Outdoors (BPC_LundenStepSurface FeetInfo), walking or falling into a façade (W held toward it, or flung into it at
    more than 1 m/s) holds you on it when it goes on more than 2.2 m over the feet (the web's roofAhead > feet + minWall
    over a building, not a fence): climbStep's W S up and down at climb, A D sideways at side, hugging the wall round its
    bends, over the edge onto a roof within reach, standing again at its foot, Space letting go with a small push off.
  - A left click with empty hands outdoors shoots a strand at web.speed to what the view hits within web.range; a splat
    sticks there for web.life s (at most web.max); the strand pulls you to it (attach / swingStep: pull, gravity's share,
    the speed cap, the reel, the strand never longer; into another façade you hold on; at the anchor on its façade, else
    let go with a quarter of the speed; Space, web.swing.max s or no closer for stall s let go). Letting go keeps the
    speed (release): it slows at swing.fling per second in the air until the landing.
  - No fall hurts while it is on (fall.js: a soft landing): BP_LundenPlayer.FallFromZ is held within FALL.hurt.
Ends with LUNDEN_SPIDER_SUIT_OK.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import yard_bicycle_ride as r  # noqa: E402
from build_interaction import DOOR, LISTENER, KIND_BUTTON, attach, interactable, visibility_pick, yaw  # noqa: E402
from build_network_peers import string_eq  # noqa: E402
import build_network as net  # noqa: E402  #3233: our own `sp`
import spider_keep  # noqa: E402  #3233
import spider_top  # noqa: E402  #3233

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
CONTRACT = REPO / "tools/unreal-engine/spider-contract.json"
LANDING = REPO / "tools/unreal-engine/landing-params.json"
FOLDER = "/Game/Lunden/Generated/SpiderSuit"
BLUEPRINT = FOLDER + "/BP_LundenSpiderSuit"
ME = pp.class_path(BLUEPRINT) + ":"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
TAG = "spidersuit:597"
USE_ID = "spidersuit"
STAMP = "Lunden.SpiderSuit"
DRAWER = "furn_malm_l1_x505_z979__24"  # the second row of the MALM in Sovrum 2 (spider-contract.json drawer)
PLAYER = pp.class_path("/Game/Lunden/Player/BP_LundenPlayer")
STEP = "/Game/Lunden/Player/BPC_LundenStepSurface"
CHARACTER = "/Script/Engine.Character"
PAWN = "/Script/Engine.Pawn"
MOVE = "/Script/Engine.CharacterMovementComponent"
MATH = "KismetMathLibrary:"
SYS = "KismetSystemLibrary:"
ASSETS, BP, LOADER = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.EditorLoadingAndSavingUtils
MEL, TOOLS = u.MaterialEditingLibrary, u.AssetToolsHelpers.get_asset_tools()
TALL_CM = 220  # *guess*: the second probe's height over the feet (above fences and hedges; the web asks its roofs)
CHEST_CM = 90  # the first probe's height over the feet
GRIP_CM = 60  # *guess*: on the wall, the façade is also looked for this far above and below the body's middle
# src/main.js cheats.spiderman's answers; "on" without the web's touch button (there is none on Windows)
CHEAT = {"worn": "Spindelmannendräkten är redan på.",
         "on": "Spindelmannendräkten på. Gå in i en yttervägg utomhus för att klättra; klick skjuter nät."}
WEB_PATTERN = """float2 p = UV * 2 - 1; float r = length(p);
if (r > 1) return Solid;
float a = atan2(p.y, p.x), sp = 6.2831853 / 10;
float spoke = abs(frac(a / sp + 0.5) - 0.5) * sp * r;
float ring = abs(frac(r * 5 + 0.5) - 0.5) / 5;
float lines = max(spoke < 0.025 ? 1 : 0, (ring < 0.016 && r > 0.15) ? 1 : 0);
return max(Solid, lines * 0.95);"""


def n(g, operation, a, b):
    return r.number(g, operation, a, b)


def v(g, operation, a, b):
    return r.vector(g, operation, a, b)


def split(g, value):
    node = g.node_of(MATH + "BreakVector", InVec=value)
    return pp.out(node, "X"), pp.out(node, "Y"), pp.out(node, "Z")


def make(g, x, y, z):
    return g.op("MakeVector", X=x, Y=y, Z=z)


def dot(g, a, b):
    return g.op("Dot_VectorVector", A=a, B=b)


def flat(g, value):
    """(x, y, 0) normalised."""
    x, y, _ = split(g, value)
    return g.op("Normal", A=make(g, x, y, 0), Tolerance=1e-4)


def merge(g, other):
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    pp.link(other.exec, pp.inp(node, "execute"))


def asset(path, kind, factory):
    if ASSETS.does_asset_exist(path):
        return ASSETS.load_asset(path)
    folder, name = path.rsplit("/", 1)
    made = TOOLS.create_asset(name, folder, kind, factory)
    if not made:
        raise RuntimeError("Could not create " + path)
    return made


def materials(contract, digest):
    """M_LundenSpiderCloth (lit, Color) with the suit's red and blue; M_LundenSpiderWeb (unlit, see-through, Fade, Solid)."""
    cloth = asset(FOLDER + "/M_LundenSpiderCloth", u.Material, u.MaterialFactoryNew())
    if ASSETS.get_metadata_tag(cloth, STAMP) != digest:
        MEL.delete_all_material_expressions(cloth)
        colour = MEL.create_material_expression(cloth, u.MaterialExpressionVectorParameter, -400, 0)
        colour.set_editor_property("parameter_name", "Color")
        rough = MEL.create_material_expression(cloth, u.MaterialExpressionConstant, -400, 200)
        rough.set_editor_property("r", .75)
        if not (MEL.connect_material_property(colour, "", u.MaterialProperty.MP_BASE_COLOR)
                and MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)):
            raise RuntimeError("Could not wire the suit's cloth")
        MEL.recompile_material(cloth)
        ASSETS.set_metadata_tag(cloth, STAMP, digest)
        ASSETS.save_loaded_asset(cloth, only_if_is_dirty=False)
    made = {}
    for name, hex_value in (("Red", contract["colors"]["red"]), ("Blue", contract["colors"]["blue"])):
        mi = asset(f"{FOLDER}/MI_LundenSpider{name}", u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mi.set_editor_property("parent", cloth)
        rgb = [((hex_value >> s) & 255) / 255 for s in (16, 8, 0)]
        lin = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in rgb]
        MEL.set_material_instance_vector_parameter_value(mi, "Color", u.LinearColor(*lin, 1))
        ASSETS.save_loaded_asset(mi, only_if_is_dirty=False)
        made[name] = mi
    web = asset(FOLDER + "/M_LundenSpiderWeb", u.Material, u.MaterialFactoryNew())
    if ASSETS.get_metadata_tag(web, STAMP) != digest:
        MEL.delete_all_material_expressions(web)
        web.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
        web.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        web.set_editor_property("two_sided", True)
        uv = MEL.create_material_expression(web, u.MaterialExpressionTextureCoordinate, -1100, 0)
        solid = MEL.create_material_expression(web, u.MaterialExpressionScalarParameter, -1100, 200)
        solid.set_editor_property("parameter_name", "Solid")
        pattern = MEL.create_material_expression(web, u.MaterialExpressionCustom, -800, 0)
        pins = []
        for name in ("UV", "Solid"):
            pin = u.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        pattern.set_editor_property("inputs", pins)
        pattern.set_editor_property("code", WEB_PATTERN)
        pattern.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
        fade = MEL.create_material_expression(web, u.MaterialExpressionScalarParameter, -800, 250)
        fade.set_editor_property("parameter_name", "Fade")
        fade.set_editor_property("default_value", 1.0)
        times = MEL.create_material_expression(web, u.MaterialExpressionMultiply, -500, 100)
        white = MEL.create_material_expression(web, u.MaterialExpressionConstant3Vector, -500, -150)
        white.set_editor_property("constant", u.LinearColor(.89, .91, .93, 1))  # rgba(245,248,250) linear
        if not (MEL.connect_material_expressions(uv, "", pattern, "UV") and MEL.connect_material_expressions(solid, "", pattern, "Solid")
                and MEL.connect_material_expressions(pattern, "", times, "A") and MEL.connect_material_expressions(fade, "", times, "B")
                and MEL.connect_material_property(times, "", u.MaterialProperty.MP_OPACITY)
                and MEL.connect_material_property(white, "", u.MaterialProperty.MP_EMISSIVE_COLOR)):
            raise RuntimeError("Could not wire the web material")
        MEL.recompile_material(web)
        ASSETS.set_metadata_tag(web, STAMP, digest)
        ASSETS.save_loaded_asset(web, only_if_is_dirty=False)
    for name, solid_value in (("Splat", 0.0), ("Strand", 1.0)):
        mi = asset(f"{FOLDER}/MI_LundenSpiderWeb{name}", u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mi.set_editor_property("parent", web)
        MEL.set_material_instance_scalar_parameter_value(mi, "Solid", solid_value)
        MEL.set_material_instance_scalar_parameter_value(mi, "Fade", 0.9 if solid_value else 1.0)
        ASSETS.save_loaded_asset(mi, only_if_is_dirty=False)
        made[name] = mi
    return made


# the graphs ---------------------------------------------------------------------------------------------------------

def capsule(g):
    return g.get("CapsuleComponent", CHARACTER, g.get("Rider"))


def centre(g):
    return r.position(g)


def feet(g):
    return v(g, "Subtract", centre(g), r.vertical(g, g.get("Half")))


def trace(g, start, end):
    node = g.node_of(SYS + "LineTraceSingle", Start=start, End=end, **r.options(g))
    hit = g.node_of(MATH.replace("KismetMathLibrary:", "GameplayStatics:") + "BreakHitResult", Hit=pp.out(node, "OutHit"))
    return pp.out(node, "ReturnValue"), hit


def helpers(bp, C):
    """Outdoor() -> Out; Wall(From, Dir, Length) -> Hit, N (a horizontal-facing hit); Tall(Dir) -> Hit, N."""
    g, _ = pp.function(bp, "Outdoor", [], [("Out", pp.BOOL)])
    no = g.fork(g.branch(r.valid(g, g.get("Step"))), 400)
    no.ret(Out=False)
    info = g.node_of(pp.class_path(STEP) + ":FeetInfo", target=g.get("Step"))
    g.ret(Out=pp.out(info, "Outdoor"))

    g, p = pp.function(bp, "Wall", [("From", pp.VEC), ("Dir", pp.VEC), ("Length", pp.REAL)],
                       [("Hit", pp.BOOL), ("N", pp.VEC), ("Dist", pp.REAL)])
    ok, hit = trace(g, p["From"], v(g, "Add", p["From"], r.scale(g, p["Dir"], p["Length"])))
    normal = pp.out(hit, "ImpactNormal")
    _, _, nz = split(g, normal)
    upright = n(g, "Less", g.op("Abs", A=nz), 1 - C["swing"]["wallNormal"] + .0)
    g.ret(Hit=r.both(g, ok, upright), N=flat(g, normal), Dist=pp.out(hit, "Distance"))

    # a façade toward Dir: at chest height within the body's radius + probe, and still there TALL_CM over the feet
    g, p = pp.function(bp, "Tall", [("Dir", pp.VEC)], [("Hit", pp.BOOL), ("N", pp.VEC)])
    reach = n(g, "Add", g.get("Radius"), C["climb"]["probeCm"])
    low = g.run(ME + "Wall", From=v(g, "Add", feet(g), r.vertical(g, CHEST_CM)), Dir=p["Dir"], Length=reach)
    high = g.run(ME + "Wall", From=v(g, "Add", feet(g), r.vertical(g, TALL_CM)), Dir=p["Dir"], Length=n(g, "Add", reach, 15.0))
    facing = n(g, "Greater", g.op("Multiply_DoubleDouble", A=dot(g, p["Dir"], pp.out(low, "N")), B=-1.0), .5)
    g.ret(Hit=r.both(g, pp.out(low, "Hit"), pp.out(high, "Hit"), facing), N=pp.out(low, "N"))


def modes(bp, C):
    """Hold(On): the ride's way of taking the pawn (no walking input, Flying, still) or giving it back (Falling)."""
    g, p = pp.function(bp, "Hold", [("On", pp.BOOL)])
    give = g.fork(g.branch(p["On"]), 500)
    g.run("CharacterMovementComponent:SetMovementMode", g.get("Movement"), NewMovementMode="MOVE_Flying", NewCustomMode=0)
    g.run("MovementComponent:StopMovementImmediately", g.get("Movement"))
    g.branch(g.op("Not_PreBool", A=g.get("Ignoring")))
    g.set("Ignoring", True)
    g.run("Controller:SetIgnoreMoveInput", g.get("Controller"), bNewMoveInput=True)
    give.run("CharacterMovementComponent:SetMovementMode", give.get("Movement"), NewMovementMode="MOVE_Falling", NewCustomMode=0)
    give.branch(give.get("Ignoring"))
    give.set("Ignoring", False)
    give.run("Controller:SetIgnoreMoveInput", give.get("Controller"), bNewMoveInput=False)

    # Grab(N): onto a façade (player.js grab)
    g, p = pp.function(bp, "Grab", [("N", pp.VEC)])
    for name, value in (("Swinging", False), ("Flinging", False), ("Climbing", True), ("OnShot", False)):
        g.set(name, value)
    g.set("WallN", p["N"])
    g.set("Grabs", g.op("Add_IntInt", A=g.get("Grabs"), B=1))
    g.run(ME + "Hold", On=True)

    # Release(): off the strand, its speed carried on (player.js release, the fling)
    g, _ = pp.function(bp, "Release")
    g.branch(g.get("Swinging"))
    g.set("Swinging", False)
    g.set("OnShot", False)
    g.run(ME + "Hold", On=False)
    g.set("Velocity", g.get("V"), "/Script/Engine.MovementComponent", g.get("Movement"))
    g.set("Flinging", True)
    g.set("Flings", g.op("Add_IntInt", A=g.get("Flings"), B=1))

    # LetGo(): off the strand, off the wall with a small push, then an ordinary fall (player.js letGo)
    g, _ = pp.function(bp, "LetGo")
    g.run(ME + "Release")
    g.branch(g.get("Climbing"))
    g.set("Climbing", False)
    out = v(g, "Add", centre(g), r.scale(g, g.get("WallN"), C["climb"]["letGoCm"]))
    g.run("Actor:K2_SetActorLocation", g.get("Rider"), NewLocation=out, bSweep=True, bTeleport=True)
    g.run(ME + "Hold", On=False)
    g.set("Velocity", r.xyz((0, 0, 0)), "/Script/Engine.MovementComponent", g.get("Movement"))

    # Stand(): at the foot of the wall or on a roof: walking again
    g, _ = pp.function(bp, "Stand")
    g.set("Climbing", False)
    g.run(ME + "Hold", On=False)
    g.run("CharacterMovementComponent:SetMovementMode", g.get("Movement"), NewMovementMode="MOVE_Walking", NewCustomMode=0)


def climb(bp, C):
    """ClimbFrame(Delta, Space): player.js climbStep."""
    K = C["climb"]
    # Grip(Length) -> Hit, N, Dist: the nearest façade toward the wall (-WallN) at the body's middle and GRIP_CM above and
    # below it (the web's segments are the building's outline: a window's recess at one height is not the wall's end)
    g, p = pp.function(bp, "Grip", [("Length", pp.REAL)], [("Hit", pp.BOOL), ("N", pp.VEC), ("Dist", pp.REAL)])
    g.set("GripDist", 1e9)
    g.set("GripN", g.get("WallN"))
    for dz in (0.0, GRIP_CM, -GRIP_CM):
        from_ = v(g, "Add", centre(g), r.vertical(g, dz))
        probe = g.run(ME + "Wall", From=from_, Dir=r.scale(g, g.get("WallN"), -1.0), Length=p["Length"])
        g.set("GripTry", pp.out(probe, "Dist"))
        nearer = r.both(g, pp.out(probe, "Hit"), n(g, "Less", g.get("GripTry"), g.get("GripDist")))
        skip = g.fork(g.branch(nearer), g.y + 300)
        g.set("GripDist", g.get("GripTry"))
        g.set("GripN", pp.out(probe, "N"))
        merge(g, skip)
    g.ret(Hit=n(g, "Less", g.get("GripDist"), 1e8), N=g.get("GripN"), Dist=g.get("GripDist"))

    g, p = pp.function(bp, "ClimbFrame", [("Delta", pp.REAL), ("Space", pp.BOOL)])
    dt = p["Delta"]
    out = g.run(ME + "Outdoor")
    stay = g.fork(g.branch(r.both(g, g.op("Not_PreBool", A=p["Space"]), pp.out(out, "Out"))), 300)
    stay.run(ME + "LetGo")
    up = r.keys(g, ("W", "Up"), ("S", "Down"))
    g.set("Up", up)
    side = r.keys(g, ("D", "Right"), ("A", "Left"))
    nx, ny, _ = split(g, g.get("WallN"))
    right = make(g, ny, n(g, "Multiply", nx, -1.0), 0)
    g.set("Before", centre(g))
    # up and down as the web's climbStep: a window head, a sill or a frame a few cm proud of the façade does not stop the
    # body (no capsule sweep), only what is over or under its middle (a trace along the axis, a radius off the façade):
    # a slab or balcony overhead (the web's overhead cap) or the ground, where the feet then stand on it (groundAt)
    g.set("Rise", r.vertical(g, n(g, "Multiply", g.get("Up"), n(g, "Multiply", K["upCm"], dt))))
    g.set("RiseReach", r.vertical(g, n(g, "Multiply", g.get("Up"), n(g, "Add", n(g, "Multiply", K["upCm"], dt), g.get("Half")))))
    met, hit = trace(g, centre(g), v(g, "Add", centre(g), g.get("RiseReach")))
    stop = g.fork(g.branch(g.op("Not_PreBool", A=met)), g.y + 300)
    g.run("Actor:K2_SetActorLocation", g.get("Rider"), NewLocation=v(g, "Add", centre(g), g.get("Rise")), bSweep=False, bTeleport=True)
    stop.run("Actor:K2_SetActorLocation", stop.get("Rider"), bSweep=False, bTeleport=True,
             NewLocation=v(stop, "Subtract", pp.out(hit, "Location"), r.vertical(stop, n(stop, "Multiply", stop.get("Up"), stop.get("Half")))))
    merge(g, stop)
    # sideways as the web's pushOut against the building's outline: likewise only a wall or a pier sideways at the
    # body's middle stops it; the hug below then keeps the distance and a lost wall puts it back
    g.set("Side", r.scale(g, right, n(g, "Multiply", side, n(g, "Multiply", K["sideCm"], dt))))
    g.set("SideReach", r.scale(g, right, n(g, "Multiply", side, n(g, "Add", n(g, "Multiply", K["sideCm"], dt), g.get("Radius")))))
    blocked, _ = trace(g, centre(g), v(g, "Add", centre(g), g.get("SideReach")))
    stuck = g.fork(g.branch(g.op("Not_PreBool", A=blocked)), g.y + 300)
    g.run("Actor:K2_SetActorLocation", g.get("Rider"), NewLocation=v(g, "Add", centre(g), g.get("Side")), bSweep=False, bTeleport=True)
    merge(g, stuck)
    g.run("MovementComponent:StopMovementImmediately", g.get("Movement"))
    toward = r.scale(g, g.get("WallN"), -1.0)
    # over the edge: nothing of the wall at the hands' height (feet + reach), and a roof behind it within reach
    climbing = g.fork(g.branch(n(g, "Greater", g.get("Up"), 0)), g.y + 900)
    hands = g.run(ME + "Wall", From=v(g, "Add", feet(g), r.vertical(g, K["reachCm"])), Dir=toward,
                  Length=n(g, "Add", g.get("Radius"), K["probeCm"] + 10))
    no_top = g.fork(g.branch(g.op("Not_PreBool", A=pp.out(hands, "Hit"))), g.y + 600)
    inner = v(g, "Add", feet(g), r.scale(g, toward, n(g, "Add", g.get("Radius"), K["probeCm"] + K["overEdgeCm"])))
    ok, hit = trace(g, v(g, "Add", inner, r.vertical(g, K["reachCm"] + 5)), v(g, "Subtract", inner, r.vertical(g, K["mantleCm"])))
    _, _, nz = split(g, pp.out(hit, "ImpactNormal"))
    roof = g.fork(g.branch(r.both(g, ok, n(g, "Greater", nz, .7))), g.y + 300)
    top = v(g, "Add", pp.out(hit, "ImpactPoint"), r.vertical(g, n(g, "Add", g.get("Half"), 2.5)))
    g.run("Actor:K2_SetActorLocation", g.get("Rider"), NewLocation=top, bSweep=False, bTeleport=True)
    g.set("Mantles", g.op("Add_IntInt", A=g.get("Mantles"), B=1))
    g.run(ME + "Stand")
    g.ret()
    # hug the wall (round its bends); past its side: back, and with nothing left to hold: let go
    after = g.g.add_branch_node()  # (the three ways on join here)
    pp.feed(after, "Condition", True)
    g2 = pp.Graph(g.g, None, bp)
    g2.x, g2.y = g.x + 300, 0
    g2.step(after)
    for other in (climbing, no_top, roof):
        pp.link(other.exec, pp.inp(after, "execute"))
    g = g2
    reach = n(g, "Add", g.get("Radius"), K["probeCm"] + K["leanCm"])
    held = g.run(ME + "Grip", Length=reach)
    lost = g.fork(g.branch(pp.out(held, "Hit")), g.y + 700)
    # hug it: the body radius + 1 cm off the nearest of it, along the old normal; then its normal (round a bend)
    g.set("HugBy", r.scale(g, g.get("WallN"), n(g, "Subtract", pp.out(held, "Dist"), n(g, "Add", g.get("Radius"), 1.0))))
    g.run("Actor:K2_SetActorLocation", g.get("Rider"), NewLocation=v(g, "Subtract", centre(g), g.get("HugBy")), bSweep=False, bTeleport=True)
    g.set("WallN", pp.out(held, "N"))
    lost.run("Actor:K2_SetActorLocation", lost.get("Rider"), NewLocation=lost.get("Before"), bSweep=False, bTeleport=True)
    again = lost.run(ME + "Grip", Length=reach)
    gone = lost.fork(lost.branch(pp.out(again, "Hit")), lost.y + 300)
    gone.run(ME + "LetGo")
    merge(g, lost)
    # down at the foot of the wall: standing
    g.branch(n(g, "LessEqual", g.get("Up"), 0))
    ok, hit = trace(g, v(g, "Add", feet(g), r.vertical(g, 2.0)), v(g, "Subtract", feet(g), r.vertical(g, 4.0)))
    _, _, nz = split(g, pp.out(hit, "ImpactNormal"))
    g.branch(r.both(g, ok, n(g, "Greater", nz, .7)))
    g.run(ME + "Stand")


def swing(bp, C):
    """Attach(A, N) / SwingFrame(Delta, Space) / Arrive(): player.js attach, swingStep, arrive."""
    S = C["swing"]
    g, p = pp.function(bp, "Attach", [("A", pp.VEC), ("N", pp.VEC)])
    out = g.run(ME + "Outdoor")
    g.branch(pp.out(out, "Out"))
    nx, ny, _ = split(g, p["N"])
    wall = n(g, "Greater", g.op("VSize", A=make(g, nx, ny, 0)), S["wallNormal"])
    g.set("AnchorN", g.op("SelectVector", A=flat(g, p["N"]), B=r.xyz((0, 0, 0)), bPickA=wall))
    g.set("V", g.op("SelectVector", A=g.get("V"), B=g.get("Velocity", "/Script/Engine.MovementComponent", g.get("Movement")),
                    bPickA=g.get("Swinging")))
    g.set("Anchor", p["A"])
    g.set("Len", g.op("Vector_Distance", V1=g.get("Eye"), V2=p["A"]))
    for name, value in (("SwingT", 0.0), ("Best", 1e9), ("Stall", 0.0), ("Climbing", False), ("Flinging", False),
                        ("Swinging", True), ("OnShot", True)):
        g.set(name, value)
    g.set("Attaches", g.op("Add_IntInt", A=g.get("Attaches"), B=1))
    g.run(ME + "Hold", On=True)

    g, _ = pp.function(bp, "Arrive")
    ax, ay, _ = split(g, g.get("AnchorN"))
    on_wall = n(g, "Greater", g.op("VSize", A=make(g, ax, ay, 0)), .5)
    off = g.fork(g.branch(on_wall), 900)
    spot = v(g, "Add", g.get("Anchor"), r.scale(g, g.get("AnchorN"), n(g, "Add", g.get("Radius"), 1.0)))
    sx, sy, sz = split(g, spot)
    eye = g.get("BaseEyeHeight", PAWN, g.get("Rider"))
    g.set("Before", centre(g))
    g.run("Actor:K2_SetActorLocation", g.get("Rider"), NewLocation=make(g, sx, sy, n(g, "Subtract", sz, eye)), bSweep=False, bTeleport=True)
    tall = g.run(ME + "Tall", Dir=r.scale(g, g.get("AnchorN"), -1.0))
    back = g.fork(g.branch(pp.out(tall, "Hit")), g.y + 400)
    g.run(ME + "Grab", N=g.get("AnchorN"))
    g.ret()
    back.run("Actor:K2_SetActorLocation", back.get("Rider"), NewLocation=back.get("Before"), bSweep=False, bTeleport=True)
    merge(off, back)
    off.set("V", r.scale(off, off.get("V"), S["keepOnArrive"]))
    off.run(ME + "Release")

    g, p = pp.function(bp, "SwingFrame", [("Delta", pp.REAL), ("Space", pp.BOOL)])
    dt = p["Delta"]
    g.set("SwingT", n(g, "Add", g.get("SwingT"), dt))
    out = g.run(ME + "Outdoor")
    keep = r.both(g, g.op("Not_PreBool", A=p["Space"]), pp.out(out, "Out"), n(g, "LessEqual", g.get("SwingT"), S["max"]))
    stop = g.fork(g.branch(keep), 300)
    stop.run(ME + "Release")
    d = v(g, "Subtract", g.get("Anchor"), g.get("Eye"))
    g.set("Dist", g.op("VSize", A=d))
    there = g.fork(g.branch(n(g, "GreaterEqual", g.get("Dist"), S["arriveCm"])), 600)
    there.run(ME + "Arrive")
    closer = g.fork(g.branch(n(g, "GreaterEqual", g.get("Dist"), n(g, "Subtract", g.get("Best"), S["closerCm"]))), g.y + 300)
    closer.set("Best", closer.get("Dist"))
    closer.set("Stall", 0.0)
    g.set("Stall", n(g, "Add", g.get("Stall"), dt))
    merge(g, closer)
    stalled = g.fork(g.branch(n(g, "LessEqual", g.get("Stall"), S["stall"])), g.y + 300)
    stalled.run(ME + "Release")
    direction = g.op("Normal", A=v(g, "Subtract", g.get("Anchor"), g.get("Eye")), Tolerance=1e-4)
    pulled = v(g, "Add", g.get("V"), r.scale(g, direction, n(g, "Multiply", S["pullCm"], dt)))
    pulled = v(g, "Subtract", pulled, r.vertical(g, n(g, "Multiply", 980.0 * S["gravity"], dt)))
    g.set("V", g.op("ClampVectorSize", A=pulled, Min=0, Max=S["speedCm"]))
    g.set("Len", g.op("FMax", A=S["arriveCm"] * .5, B=n(g, "Subtract", g.op("FMin", A=g.get("Len"), B=g.get("Dist")), n(g, "Multiply", S["reelCm"], dt))))
    nxt = v(g, "Subtract", v(g, "Add", g.get("Eye"), r.scale(g, g.get("V"), dt)), g.get("Anchor"))
    g.set("Rope", g.op("Normal", A=nxt, Tolerance=1e-4))
    taut = n(g, "Greater", g.op("VSize", A=nxt), g.get("Len"))
    outward = dot(g, g.get("V"), g.get("Rope"))
    g.set("V", g.op("SelectVector", A=v(g, "Subtract", g.get("V"), r.scale(g, g.get("Rope"), outward)), B=g.get("V"),
                    bPickA=r.both(g, taut, n(g, "Greater", outward, 0))))
    moved = g.run("Actor:K2_SetActorLocation", g.get("Rider"), NewLocation=v(g, "Add", centre(g), r.scale(g, g.get("V"), dt)),
                  bSweep=True, bTeleport=False)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(moved, "SweepHitResult"))
    g.branch(pp.out(hit, "bBlockingHit"))
    normal = pp.out(hit, "ImpactNormal")
    hx, hy, hz = split(g, normal)
    g.set("HitN", normal)
    floor = g.fork(g.branch(n(g, "Less", g.op("Abs", A=hz), 1 - S["wallNormal"])), g.y + 900)
    wn = flat(g, g.get("HitN"))
    into = n(g, "Multiply", dot(g, g.get("V"), wn), -1.0)
    g.branch(n(g, "Greater", into, 0))
    own = n(g, "Greater", dot(g, g.get("AnchorN"), wn), S["ownWall"])
    tall = g.run(ME + "Tall", Dir=r.scale(g, wn, -1.0))
    push = g.fork(g.branch(r.both(g, g.op("Not_PreBool", A=own), pp.out(tall, "Hit"))), g.y + 400)
    g.run(ME + "Grab", N=wn)
    pwn = flat(push, push.get("HitN"))
    push.set("V", v(push, "Add", push.get("V"), r.scale(push, pwn, n(push, "Multiply", dot(push, push.get("V"), pwn), -1.0))))
    _, _, fz = split(floor, floor.get("HitN"))
    vx, vy, vz = split(floor, floor.get("V"))
    up = n(floor, "Greater", fz, 0)
    floor.set("V", make(floor, vx, vy, floor.op("SelectFloat", A=floor.op("FMax", A=vz, B=0), B=floor.op("FMin", A=vz, B=0), bPickA=up)))


def webs(bp, C, digest):
    """Shoot() / Stick(P, N) / WebFrame(Delta): spidersuit.js shoot, stick, update."""
    W = C["web"]
    g, _ = pp.function(bp, "Palm", [], [("At", pp.VEC)])
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    at = g.pure("PlayerCameraManager:GetCameraLocation", cam)
    rot = g.pure("PlayerCameraManager:GetCameraRotation", cam)
    x, y, z = W["palmCm"]  # the web's camera space: x right, y up, -z forward
    palm = v(g, "Add", at, r.scale(g, g.op("GetForwardVector", InRot=rot), -z))
    palm = v(g, "Add", palm, r.scale(g, g.op("GetRightVector", InRot=rot), x))
    palm = v(g, "Add", palm, r.scale(g, g.op("GetUpVector", InRot=rot), y))
    g.ret(At=palm)

    g, _ = pp.function(bp, "Shoot")
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    at = g.pure("PlayerCameraManager:GetCameraLocation", cam)
    ahead = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", cam))
    end = v(g, "Add", at, r.scale(g, ahead, W["rangeCm"]))
    ok, hit = trace(g, at, end)
    g.set("ShotHit", ok)
    g.set("ShotTo", g.op("SelectVector", A=pp.out(hit, "ImpactPoint"), B=end, bPickA=ok))
    normal = pp.out(hit, "ImpactNormal")
    facing = n(g, "Greater", dot(g, normal, ahead), 0)
    g.set("ShotN", g.op("SelectVector", A=r.scale(g, ahead, -1.0), B=g.op("SelectVector", A=r.scale(g, normal, -1.0), B=normal, bPickA=facing),
                        bPickA=g.op("Not_PreBool", A=ok)))
    palm = g.run(ME + "Palm")
    g.set("ShotFrom", pp.out(palm, "At"))
    g.set("ShotLen", g.op("Vector_Distance", V1=g.get("ShotFrom"), V2=g.get("ShotTo")))
    for name, value in (("Shot", True), ("ShotT", 0.0), ("Stuck", False)):
        g.set(name, value)
    g.set("Shots", g.op("Add_IntInt", A=g.get("Shots"), B=1))
    g.run("Actor:SetActorHiddenInGame", g.get("Strand"), bNewHidden=False)
    g.run("MeshComponent:SetScalarParameterValueOnMaterials",
          g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", g.get("Strand")), ParameterName="Fade", ParameterValue=.9)

    g, p = pp.function(bp, "Stick", [("P", pp.VEC), ("N", pp.VEC)])
    splat = g.item(g.get("Splats"), g.get("NextSplat"))
    g.set("Splat", splat)
    turn = g.op("ComposeRotators", A=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.op("RandomFloatInRange", Min=0, Max=180)),
                B=g.op("MakeRotFromZ", Z=p["N"]))
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Splat"), NewLocation=v(g, "Add", p["P"], p["N"]), NewRotation=turn,
          bSweep=False, bTeleport=True)
    size = n(g, "Multiply", W["sizeCm"] / 100, g.op("RandomFloatInRange", Min=.8, Max=1.2))
    g.run("Actor:SetActorScale3D", g.get("Splat"), NewScale3D=make(g, size, size, 1.0))
    g.run("Actor:SetActorHiddenInGame", g.get("Splat"), bNewHidden=False)
    g.run("MeshComponent:SetScalarParameterValueOnMaterials",
          g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", g.get("Splat")), ParameterName="Fade", ParameterValue=1.0)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("SplatAge"), Index=g.get("NextSplat"), Item=0.0, bSizeToFit=False)
    g.set("NextSplat", g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.get("NextSplat"), B=1), B=W["max"]))
    g.set("Sticks", g.op("Add_IntInt", A=g.get("Sticks"), B=1))

    g, p = pp.function(bp, "WebFrame", [("Delta", pp.REAL)])
    dt = p["Delta"]
    # the splats fade over their last splatFade s
    item, index, done = g.loop(g.get("Splats"))
    g.branch(n(g, "Less", g.item(g.get("SplatAge"), index), W["life"]))  # (a splat in use; a spare one is past its life)
    age = n(g, "Add", g.item(g.get("SplatAge"), index), dt)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("SplatAge"), Index=index, Item=age, bSizeToFit=False)
    left = n(g, "Subtract", W["life"], g.item(g.get("SplatAge"), index))
    g.run("MeshComponent:SetScalarParameterValueOnMaterials",
          g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", item), ParameterName="Fade",
          ParameterValue=g.op("FClamp", Value=n(g, "Divide", left, W["splatFade"]), Min=0, Max=1))
    g.branch(n(g, "LessEqual", left, 0))
    g.run("Actor:SetActorHiddenInGame", item, bNewHidden=True)
    g = g.fork(done, 1400)
    # the strand: out from the palm at web.speed, a splat where it hit (and the pull, outdoors), then it fades
    g.branch(g.get("Shot"))
    g.set("ShotT", n(g, "Add", g.get("ShotT"), dt))
    k = g.op("FMin", A=1.0, B=n(g, "Divide", n(g, "Multiply", g.get("ShotT"), W["speedCm"]), g.op("FMax", A=g.get("ShotLen"), B=1.0)))
    g.set("ShotK", k)
    palm = g.run(ME + "Palm")
    start = g.op("SelectVector", A=pp.out(palm, "At"), B=g.get("ShotFrom"), bPickA=g.get("Worn"))
    g.set("StrandFrom", start)
    g.set("StrandTo", g.op("VLerp", A=g.get("StrandFrom"), B=g.get("ShotTo"), Alpha=g.get("ShotK")))
    middle = r.scale(g, v(g, "Add", g.get("StrandFrom"), g.get("StrandTo")), .5)
    length = g.op("Vector_Distance", V1=g.get("StrandFrom"), V2=g.get("StrandTo"))
    look = g.op("FindLookAtRotation", Start=g.get("StrandFrom"), Target=g.get("StrandTo"))
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Strand"), NewLocation=middle, NewRotation=look, bSweep=False, bTeleport=True)
    g.run("Actor:SetActorScale3D", g.get("Strand"), NewScale3D=make(g, n(g, "Divide", length, 100.0), .012, .012))
    hold = g.fork(g.branch(r.both(g, n(g, "GreaterEqual", g.get("ShotK"), 1), g.op("Not_PreBool", A=g.get("Stuck")))), g.y + 500)
    g.set("Stuck", True)
    g.set("StuckAt", g.get("ShotT"))
    g.branch(g.get("ShotHit"))
    g.run(ME + "Stick", P=g.get("ShotTo"), N=g.get("ShotN"))
    g.branch(g.get("Worn"))
    g.run(ME + "Attach", A=g.get("ShotTo"), N=g.get("ShotN"))
    hold.branch(hold.get("Stuck"))
    taut = hold.fork(hold.branch(hold.op("Not_PreBool", A=r.both(hold, hold.get("Swinging"), hold.get("OnShot")))), hold.y + 300)
    taut.set("StuckAt", taut.get("ShotT"))
    f = n(hold, "Subtract", 1.0, n(hold, "Divide", n(hold, "Subtract", hold.get("ShotT"), hold.get("StuckAt")), W["fade"]))
    hold.set("StrandFade", f)
    hold.run("MeshComponent:SetScalarParameterValueOnMaterials",
             hold.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", hold.get("Strand")), ParameterName="Fade",
             ParameterValue=n(hold, "Multiply", .9, hold.op("FMax", A=hold.get("StrandFade"), B=0)))
    hold.branch(n(hold, "LessEqual", hold.get("StrandFade"), 0))
    hold.set("Shot", False)
    hold.run("Actor:SetActorHiddenInGame", hold.get("Strand"), bNewHidden=True)


def frame(bp, C, hurt_cm):
    """Wear() and SuitFrame(Delta): the order of player.js update (a strand, a wall, else walking with the grab, the fling
    and the soft landing) and main.js's click."""
    g, _ = pp.function(bp, "Wear")
    g.branch(g.op("Not_PreBool", A=g.get("Worn")))
    g.set("Controller", g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0))
    g.branch(r.valid(g, g.get("Controller")))
    pawn = g.pure("Controller:K2_GetPawn", g.get("Controller"))
    g.set("Rider", g.cast(pawn, ("CastToCharacter",), u.Character.static_class()))
    g.set("Movement", g.get("CharacterMovement", CHARACTER, g.get("Rider")))
    # (BP_LundenPlayer: its FallFromZ, which the landing measures)
    g.set("Player", g.cast(g.get("Rider"), ("CastToCharacter",), u.Character.static_class(), u.load_class(None, PLAYER)))
    g.set("Half", g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", capsule(g)))
    g.set("Radius", g.pure("CapsuleComponent:GetScaledCapsuleRadius", capsule(g)))
    hand_path = pp.class_path(pp.HAND)
    g.set("Hand", pp.cast_component(g, g.pure("Actor:GetComponentByClass", g.get("Rider"), ComponentClass=hand_path), pp.HAND))
    g.set("Step", pp.cast_component(g, g.pure("Actor:GetComponentByClass", g.get("Rider"), ComponentClass=pp.class_path(STEP)), STEP))
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("TraceIgnore"))
    for name in ("Rider", "Strand", "Pick"):
        g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("TraceIgnore"), NewItem=g.get(name))
    g.run("KismetArrayLibrary:Array_Append", TargetArray=g.get("TraceIgnore"), SourceArray=g.get("Splats"))
    riders = g.pure("Actor:GetAttachedActors", g.get("Rider"), result="OutActors", bResetArray=True, bRecursivelyIncludeAttachedActors=True)
    g.run("KismetArrayLibrary:Array_Append", TargetArray=g.get("TraceIgnore"), SourceArray=riders)
    g.set("StandJump", g.get("JumpZVelocity", MOVE, g.get("Movement")))
    g.set("JumpZVelocity", C["jumpCm"], MOVE, g.get("Movement"))
    g.set("Worn", True)
    g.set("Down", False)  # #3233
    g.set("WornAt", g.pure("GameplayStatics:GetTimeSeconds"))
    model, _, done = g.loop(g.get("Model"))
    g.run("Actor:SetActorHiddenInGame", model, bNewHidden=True)
    g = g.fork(done, 400)
    g.run("Actor:SetActorEnableCollision", g.get("Pick"), bNewActorEnableCollision=False)
    g.run("Actor:SetActorTickEnabled", bEnabled=True)

    g, p = pp.function(bp, "SuitFrame", [("Delta", pp.REAL)])
    dt = g.op("FClamp", Value=p["Delta"], Min=0, Max=.1)
    g.set("Dt", dt)
    g.run(ME + "WebFrame", Delta=g.get("Dt"))
    # (folded: its pick answers only in the open drawer, SpiderSuit.reachable)
    folded = g.fork(g.branch(g.get("Worn")), g.y + 300)
    folded.branch(r.valid(folded, folded.get("Drawer")))
    drawer = folded.cast(folded.get("Drawer"), ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(DOOR)))
    folded.run("Actor:SetActorEnableCollision", folded.get("Pick"),  # (#3233: laid down it answers where it lies)
               bNewActorEnableCollision=folded.op("BooleanOR", A=folded.get("TargetOpen", pp.class_path(DOOR), drawer), B=folded.get("Down")))
    g.branch(r.valid(g, g.get("Rider")))
    g.branch(r.valid(g, g.get("Controller")))
    g.set("Eye", v(g, "Add", centre(g), r.vertical(g, g.get("BaseEyeHeight", PAWN, g.get("Rider")))))
    pc = g.get("Controller")
    space = g.op("BooleanOR", A=g.pure("PlayerController:WasInputKeyJustPressed", pc, Key="SpaceBar"),
                 B=g.pure("PlayerController:WasInputKeyJustPressed", pc, Key="Gamepad_FaceButton_Bottom"))
    g.set("Space", space)
    # the click: a strand from empty hands (main.js: with nothing in focus); indoors too, where the splat sticks and Attach
    # (outdoors only) does not pull (#3233, spidersuit.js shoot / update)
    click = g.pure("PlayerController:WasInputKeyJustPressed", pc, Key="LeftMouseButton")
    empty = g.op("BooleanAND", A=g.op("Less_IntInt", A=g.get("Held", hand_path_of(), g.get("Hand")), B=0),
                 B=g.op("Not_PreBool", A=g.get("SheetHeld", hand_path_of(), g.get("Hand"))))  # #2340
    shoot = g.fork(g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=click, B=empty))), g.y + 300)
    shoot.run(ME + "Shoot")
    merge(g, shoot)
    swinging = g.fork(g.branch(g.op("Not_PreBool", A=g.get("Swinging"))), g.y + 400)
    swinging.run(ME + "SwingFrame", Delta=swinging.get("Dt"), Space=swinging.get("Space"))
    climbing = g.fork(g.branch(g.op("Not_PreBool", A=g.get("Climbing"))), g.y + 400)
    climbing.run(ME + "ClimbFrame", Delta=climbing.get("Dt"), Space=climbing.get("Space"))
    # walking or falling (another mode, a ride or a seat, owns the pawn otherwise)
    movement = g.get("Movement")
    walking = g.pure("NavMovementComponent:IsMovingOnGround", movement)
    falling = g.pure("NavMovementComponent:IsFalling", movement)
    g.branch(g.op("BooleanOR", A=walking, B=falling))
    g.set("Falling", falling)
    # the fling: the speed kept off a strand slows in the air until the landing
    landed = g.fork(g.branch(g.get("Falling")), g.y + 400)
    landed.set("Flinging", False)
    velocity = g.get("Velocity", "/Script/Engine.MovementComponent", movement)
    vx, vy, vz = split(g, velocity)
    k = g.op("FMax", A=0, B=n(g, "Subtract", 1.0, n(g, "Multiply", C["swing"]["fling"], g.get("Dt"))))
    g.set("Velocity", g.op("SelectVector", A=make(g, n(g, "Multiply", vx, k), n(g, "Multiply", vy, k), vz), B=velocity,
                           bPickA=g.get("Flinging")), "/Script/Engine.MovementComponent", g.get("Movement"))
    # no fall hurts (fall.js): the drop the landing will measure stays under FALL.hurt
    z = split(g, centre(g))[2]
    _, _, fall_vz = split(g, g.get("Velocity", "/Script/Engine.MovementComponent", g.get("Movement")))
    cap = n(g, "Subtract", n(g, "Add", z, hurt_cm - 1), n(g, "Multiply", g.op("Abs", A=fall_vz), .1))
    g.branch(r.valid(g, g.get("Player")))
    g.set("FallFromZ", g.op("FMin", A=g.get("FallFromZ", PLAYER, g.get("Player")), B=cap), PLAYER, g.get("Player"))
    merge(g, landed)
    # into a façade: walking into it with W, or flung into it
    out = g.run(ME + "Outdoor")
    g.branch(pp.out(out, "Out"))
    yaw = pp.out(g.node_of(MATH + "BreakRotator", InRot=g.pure("Controller:GetControlRotation", g.get("Controller"))), "Yaw")
    ahead = g.op("GetForwardVector", InRot=r.rotation(g, yaw))
    w = r.keys(g, ("W", "Up"), ("S", "Down"))
    vel = g.get("Velocity", "/Script/Engine.MovementComponent", g.get("Movement"))
    fx, fy, _ = split(g, vel)
    flung = r.both(g, g.get("Flinging"), n(g, "Greater", g.op("VSize", A=make(g, fx, fy, 0)), 100.0))
    g.set("GrabDir", g.op("SelectVector", A=flat(g, vel), B=ahead, bPickA=flung))
    g.branch(g.op("BooleanOR", A=n(g, "Greater", w, 0), B=flung))
    tall = g.run(ME + "Tall", Dir=g.get("GrabDir"))
    g.branch(pp.out(tall, "Hit"))
    g.run(ME + "Grab", N=pp.out(tall, "N"))


def hand_path_of():
    return pp.class_path(pp.HAND)


def cheat(bp):
    """Cheat() -> Answer: the chat's code (src/main.js cheats.spiderman; shared_commands.py runs it, #2837): the suit on,
    wherever it lies, also indoors."""
    g, _ = pp.function(bp, "Cheat", [], [("Answer", pp.STRING)])
    g.fork(g.branch(g.op("Not_PreBool", A=g.get("Worn"))), 300).ret(Answer=CHEAT["worn"])
    g.run(ME + "Wear")
    g.ret(Answer=CHEAT["on"])


def events(bp):
    BP.compile_blueprint(bp)
    event = "OnInteractableChanged"
    if event in [str(graph) for graph in BP.list_graph_names(bp)]:
        editor = pp.GRAPH.get_graph_editor_by_name(bp, event)
    else:
        editor = pp.GRAPH.get_graph_editor(BP.add_function_override(bp, event))
    entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    source = pp.out(entry, "Source")
    g.branch(string_eq(g, pp.out(entry, "Id"), USE_ID))
    g.branch(r.valid(g, source))
    g.branch(g.pure("Actor:ActorHasTag", source, Tag=TAG))
    # laid down (#3233): where it lies; else only in the open drawer (SpiderSuit.reachable)
    g.fork(g.branch(g.op("Not_PreBool", A=g.get("Down"))), g.y + 300).run(ME + "Wear")
    g.branch(r.valid(g, g.get("Drawer")))
    drawer = g.cast(g.get("Drawer"), ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(DOOR)))
    g.branch(g.get("TargetOpen", pp.class_path(DOOR), drawer))
    g.run(ME + "Wear")

    g = pp.events(bp)
    pp.event(g, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run("Actor:SetActorTickEnabled", bEnabled=True)
    tick = pp.event(g, bp, "Event Tick", "ReceiveTick", 540)
    g.run(ME + "LoadSuit")  # #3233
    g.run(ME + "SuitFrame", Delta=pp.out(tick, "DeltaSeconds"))
    g.run(ME + "TakeOffKey")
    g.run(ME + "KeepSuit")
    g.run(ME + "SendSuit")  # #3233
    g.run(ME + "FeedHand")  # #3233: the arms
    pp.event(g, bp, "Event EndPlay", "ReceiveEndPlay", 1060)
    g.branch(g.get("Worn"))
    g.branch(r.valid(g, g.get("Movement")))
    g.set("JumpZVelocity", g.get("StandJump"), MOVE, g.get("Movement"))


VARIABLES = {
    "Worn": pp.BOOL, "Climbing": pp.BOOL, "Swinging": pp.BOOL, "Flinging": pp.BOOL, "Falling": pp.BOOL, "Ignoring": pp.BOOL,
    "OnShot": pp.BOOL, "Space": pp.BOOL, "Shot": pp.BOOL, "ShotHit": pp.BOOL, "Stuck": pp.BOOL,
    "WallN": pp.VEC, "Anchor": pp.VEC, "AnchorN": pp.VEC, "V": pp.VEC, "Eye": pp.VEC, "Before": pp.VEC, "Rope": pp.VEC, "HitN": pp.VEC,
    "GrabDir": pp.VEC, "Side": pp.VEC, "SideReach": pp.VEC, "Rise": pp.VEC, "RiseReach": pp.VEC, "HugBy": pp.VEC, "GripN": pp.VEC,
    "GripDist": pp.REAL, "GripTry": pp.REAL, "ShotFrom": pp.VEC, "ShotTo": pp.VEC, "ShotN": pp.VEC, "StrandFrom": pp.VEC, "StrandTo": pp.VEC,
    "Len": pp.REAL, "Dist": pp.REAL, "SwingT": pp.REAL, "Best": pp.REAL, "Stall": pp.REAL, "Up": pp.REAL, "Dt": pp.REAL,
    "Half": pp.REAL, "Radius": pp.REAL, "StandJump": pp.REAL, "ShotT": pp.REAL, "ShotLen": pp.REAL, "ShotK": pp.REAL,
    "StuckAt": pp.REAL, "StrandFade": pp.REAL, "SplatAge": pp.array(pp.REAL), "NextSplat": pp.INT, "NextUseAt": pp.REAL,
    "Grabs": pp.INT, "Mantles": pp.INT, "Attaches": pp.INT, "Flings": pp.INT, "Shots": pp.INT, "Sticks": pp.INT,
}
EDITABLE = ("Worn", "Climbing", "Swinging", "Flinging", "WallN", "Anchor", "V", "Len", "SwingT", "Grabs", "Mantles", "Attaches",
            "Flings", "Shots", "Sticks", "Shot", "ShotTo", "ShotHit", "Model", "Pick", "Strand", "Splats", "Drawer", "SplatAge",
            "NextSplat", "UseId", "Radius", "Half", "FoldRoot", "Down", "DownAt", "TakeOffs", "State")


def send(bp):
    """SendSuit(): the web's `sp: suit.worn` (src/main.js), for the room: BPC_LundenNetwork.SuitOn, the frame's row 18, and
    (#3233) the suit's share of `am` in SuitAir, row 22."""
    g, _ = pp.function(bp, "SendSuit")
    who = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(r.valid(g, who))
    wire = net.component(g, who, net.COMPONENT)
    g.branch(r.valid(g, wire))
    g.set("SuitOn", g.get("Worn"), pp.class_path(net.COMPONENT), wire)
    # #3233: main.js `am`: 3 on a wall, 2 on a strand, 1 flung off one (until the landing), else 0
    air = g.op("SelectInt", A=1, B=0, bPickA=g.get("Flinging"))
    air = g.op("SelectInt", A=2, B=air, bPickA=g.get("Swinging"))
    air = g.op("SelectInt", A=3, B=air, bPickA=g.get("Climbing"))
    g.set("SuitAir", g.op("SelectInt", A=air, B=0, bPickA=g.get("Worn")), pp.class_path(net.COMPONENT), wire)


def feed_hand(bp):
    """FeedHand() (#3233, spidersuit.js feedHand): what the arms show - the suit on, climbing, swinging towards the anchor,
    the façade's normal and the shots (a new one = hand.webShot) - on BPC_LundenHand, every frame."""
    g, _ = pp.function(bp, "FeedHand")
    who = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(r.valid(g, who))
    hand_path = hand_path_of()
    hand = pp.cast_component(g, g.pure("Actor:GetComponentByClass", who, ComponentClass=hand_path), pp.HAND)
    worn = g.get("Worn")
    for name, value in (("SuitOn", worn), ("SuitClimb", g.op("BooleanAND", A=g.get("Worn"), B=g.get("Climbing"))),
                        ("SuitSwing", g.op("BooleanAND", A=g.get("Worn"), B=g.get("Swinging"))), ("SuitAnchor", g.get("Anchor")),
                        ("SuitWallN", g.get("WallN")), ("SuitShots", g.get("Shots"))):
        g.set(name, value, hand_path, hand)


def build_class(C, hurt_cm, digest, check):
    bp = ASSETS.load_asset(BLUEPRINT) if ASSETS.does_asset_exist(BLUEPRINT) else None
    saved = ASSETS.get_metadata_tag(bp, STAMP) if bp else "missing"
    if saved == digest:
        return bp.generated_class()
    if check:
        raise RuntimeError(f"Build {BLUEPRINT} before checking it: {saved[:12]} != {digest[:12]}")
    if not bp:
        listener = u.load_class(None, pp.class_path(LISTENER))
        bp = BP.create_blueprint_asset_with_parent(BLUEPRINT, listener)
        if not bp:
            raise RuntimeError("The spider suit needs the stock interaction listener")
    else:
        pp.events(bp)
        for name in [str(graph) for graph in BP.list_graph_names(bp)]:
            if name not in ("EventGraph", "OnInteractableChanged", "UserConstructionScript"):
                BP.remove_function_graph(bp, name)
    obj = BP.get_object_reference_type
    actor = obj(u.Actor.static_class())
    mesh = obj(u.StaticMeshActor.static_class())
    pp.variables(bp, {**VARIABLES, **spider_keep.VARIABLES, "FoldRoot": actor, "Model": pp.array(actor), "Pick": actor, "Strand": mesh, "Splats": pp.array(mesh),
                      "Splat": mesh, "Drawer": actor, "UseId": pp.STRING, "TraceIgnore": pp.array(actor),
                      "Rider": obj(u.Character.static_class()), "Player": obj(u.load_class(None, PLAYER)), "Controller": obj(u.PlayerController.static_class()),
                      "Movement": obj(u.CharacterMovementComponent.static_class()),
                      "Hand": obj(u.load_class(None, pp.class_path(pp.HAND))), "Step": obj(u.load_class(None, pp.class_path(STEP)))})
    for name in EDITABLE:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    # the ride's helpers read the Controller / Rider / TraceIgnore variables of this Blueprint
    r.ME = ME
    helpers(bp, C)
    modes(bp, C)
    climb(bp, C)
    swing(bp, C)
    webs(bp, C, digest)
    frame(bp, C, hurt_cm)
    spider_keep.build(bp, ME, STEP, MOVE)  # #3233
    cheat(bp)  # #2837
    send(bp)  # #3233
    feed_hand(bp)  # #3233
    events(bp)
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    tick = defaults.get_editor_property("primary_actor_tick")
    tick.set_editor_property("start_with_tick_enabled", True)
    defaults.set_editor_property("primary_actor_tick", tick)
    defaults.set_editor_property("Pending", -1.0)  # #3233: no E waiting
    ASSETS.set_metadata_tag(bp, STAMP, digest)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the spider suit Blueprint")
    return bp.generated_class()


# the level ----------------------------------------------------------------------------------------------------------

def mesh_actor(actors, label, role, mesh, material, location, rotation, scale, hidden):
    a = actors.spawn_actor_from_class(u.StaticMeshActor, location, rotation)
    a.set_actor_label(label)
    a.tags = [u.Name(TAG), u.Name(f"{TAG}:{role}")]
    comp = a.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(u.load_asset(mesh))
    comp.set_material(0, material)
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    comp.set_editor_property("cast_shadow", not hidden)
    a.set_actor_scale3d(u.Vector(*scale))
    a.set_actor_hidden_in_game(hidden)
    return a


def place(actors, cls, C, mats, pivot, row, digest):
    """The folded suit on the drawer's pivot, its E pick, the strand and the splats, the controller."""
    closed, opened = (u.Vector(*row[key]["unreal"]) for key in ("closed", "open"))
    inward = closed - opened
    inward.z = 0
    inward = inward / max(inward.length(), 1e-3)
    depth = .42  # the drawer's depth (MALM d - 0.08, spidersuit.js goHome)
    F = C["fold"]
    base = pivot.get_actor_location() + inward * ((.018 + depth / 2) * 100) + u.Vector(0, 0, 3)
    turn = u.Rotator(yaw=u.MathLibrary.make_rot_from_x(inward).yaw + 90)
    parts = [mesh_actor(actors, "Spindeldräkt", "model", "/Engine/BasicShapes/Cube", mats["Red"],
                        base + u.Vector(0, 0, F["hCm"] / 2), turn, (F["wCm"] / 100, F["dCm"] / 100, F["hCm"] / 100), False)]
    top = mesh_actor(actors, "Spindeldräkt mönster", "model", "/Engine/BasicShapes/Plane", mats["Top"],  # #3233: topTexture
                     base + u.Vector(0, 0, F["hCm"] + .05), turn, (F["wCm"] / 100, F["dCm"] / 100, 1), False)
    top.static_mesh_component.set_editor_property("cast_shadow", False)
    parts.append(top)
    for z in (2.2, 4.6):  # the folds: blue edges along the front
        parts.append(mesh_actor(actors, "Spindeldräkt veck", "model", "/Engine/BasicShapes/Cube", mats["Blue"], base + u.Vector(0, 0, z), turn,
                                ((F["wCm"] + .4) / 100, (F["dCm"] + .4) / 100, .006), False))
    # #3233: the folds and the E button hang on one empty root on the pivot, which the lay-down moves off the drawer
    root = actors.spawn_actor_from_class(u.StaticMeshActor, base, turn)
    root.set_actor_label("Spindeldräkt (vikt)")
    root.tags = [u.Name(TAG), u.Name(f"{TAG}:root")]
    root.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    root.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    attach(root, pivot)
    for part in parts:
        part.static_mesh_component.set_editor_property("cast_shadow", True)
        attach(part, root)
    button = u.load_class(None, pp.class_path(DOOR))
    use = interactable(actors, button, USE_ID, KIND_BUTTON, [base.x, base.y, base.z + 6], yaw(0), TargetOpen=False, Seconds=.1)
    use.set_actor_label("Spindelmannendräkten")
    use.tags = [*use.tags, u.Name(TAG)]
    # the pick: the suit and 2 cm over the drawer's own pick, so a look into the open drawer meets it first
    top = row["pick"]["centre"]["unreal"][2] + row["pick"]["halfCm"][2] + 2
    bottom = base.z
    pick = visibility_pick(actors, use, "Spindelmannendräkten | ta på dig | E", f"{TAG}:pick",
                           [base.x, base.y, (top + bottom) / 2], [(F["wCm"] + 4) / 2, (F["dCm"] + 4) / 2, (top - bottom) / 2], turn)
    pick.tags = [*pick.tags, u.Name(TAG)]  # #3243: counted and replaced with the suit's other actors
    attach(use, root)
    for part in (use, pick):  # (#3233: the button and its pick ride on the root when it is laid down; a static one stays)
        for comp in part.get_components_by_class(u.SceneComponent):
            comp.set_mobility(u.ComponentMobility.MOVABLE)
    # #3278: even a button runs MoveComponentTo on E. Keep both stops in the attached frame.
    rel = use.root_component
    here, turn = rel.get_editor_property("relative_location"), rel.get_editor_property("relative_rotation")
    use.set_editor_properties({"OpenLocation": here, "ClosedLocation": here, "OpenRotation": turn, "ClosedRotation": turn})
    strand = mesh_actor(actors, "Spindelnät tråd", "strand", "/Engine/BasicShapes/Cube", mats["Strand"], base, u.Rotator(), (1, .012, .012), True)
    splats = [mesh_actor(actors, f"Spindelnät {i}", "splat", "/Engine/BasicShapes/Plane", mats["Splat"], base, u.Rotator(), (1.2, 1.2, 1), True)
              for i in range(C["web"]["max"])]
    ctl = actors.spawn_actor_from_class(cls, base)
    ctl.set_actor_label("Spindelmannendräkten")
    ctl.tags = [u.Name(TAG), u.Name("spidersuit:controller"), u.Name(digest)]
    ctl.set_editor_properties({"FoldRoot": root, "Model": parts, "Pick": pick, "Strand": strand, "Splats": splats, "Drawer": pivot,
                               "SplatAge": [C["web"]["life"] + 1.0] * C["web"]["max"], "UseId": USE_ID})
    return 2 + len(parts) + 3 + len(splats)


def build(check=False):
    C = json.loads(CONTRACT.read_text(encoding="utf-8"))
    hurt_cm = json.loads(LANDING.read_text(encoding="utf-8"))["fall"]["hurt"] * 100
    rows = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["storage"]
    row = next((x for x in rows if x["id"] == DRAWER), None)
    if not row:
        raise RuntimeError(f"No storage row {DRAWER}: re-export")
    stamp = hashlib.sha256(json.dumps(row, sort_keys=True).encode() + str(hurt_cm).encode())
    spider_keep.check_web(REPO)
    spider_top.check_web(REPO)
    web = (REPO / "src/main.js").read_text(encoding="utf-8")
    for answer in (CHEAT["worn"], CHEAT["on"].replace("klick skjuter nät.", "")):
        if answer not in web:
            raise RuntimeError("src/main.js cheats.spiderman changed: update build_spider_suit.py CHEAT")
    for path in (CONTRACT, Path(__file__), Path(r.__file__), Path(spider_keep.__file__), Path(spider_top.__file__), spider_top.png(REPO)):
        stamp.update(path.read_bytes().replace(b"\r\n", b"\n"))
    digest = stamp.hexdigest()
    mats = materials(C, digest)
    mats["Top"] = spider_top.material(REPO, digest, STAMP)
    cls = build_class(C, hurt_cm, digest, check)
    world = LOADER.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the L1007 interaction level (build_interaction.py) before the spider suit")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    every = actors.get_all_level_actors()
    # #3243: a pick from before the fix carries only its own tag; take it along so a rebuild leaves no stray one
    current = [a for a in every if a.actor_has_tag(TAG) or a.actor_has_tag(TAG + ":pick")]
    mounts = [a for a in current if a.actor_has_tag("spidersuit:controller")]
    expected = 2 + 4 + 3 + C["web"]["max"]  # (#3233: the folded suit's root)
    exact = len(current) == expected and len(mounts) == 1 and mounts[0].actor_has_tag(digest) and mounts[0].get_class() == cls
    if not exact:
        if check:
            raise RuntimeError("Level_l1007_interaction must hold the exact spider suit: run build_spider_suit.py")
        for actor in current:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the old spider suit")
        door = u.load_class(None, pp.class_path(DOOR))
        pivot = next((a for a in every if a.actor_has_tag("interact:" + DRAWER) and a.get_class() == door), None)
        if not pivot:
            raise RuntimeError(f"No drawer pivot interact:{DRAWER} in {LEVEL}")
        placed = place(actors, cls, C, mats, pivot, row, digest)
        if placed != expected:
            raise RuntimeError(f"Placed {placed} spider suit actors, expected {expected}")
        if not LOADER.save_map(world, LEVEL):
            raise RuntimeError("Could not save the spider suit")
    u.log(f"LUNDEN_SPIDER_SUIT_OK digest={digest[:16]} check={check}")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
