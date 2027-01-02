"""#2356: the hot-air balloon (#1646, #1770: src/balloon.js Balloon, src/balloongeo.js) over the quarter, from
tools/unreal-engine/balloon-contract.json (balloon-contract.mjs: the web's own mesh, BALLOON and its sampled answers).

    run-python.ps1 tools/unreal-engine/python/build_balloon.py [--check]

Generated (/Game/Lunden/Generated/Balloon): SM_LundenBalloon (the web's one merged mesh: the rainbow envelope's gores, the
basket's wall, floor and rim, the four ropes; each corner's colour as a palette entry and tint in UV 0), M_LundenBalloon
(the web's two-sided MeshLambertMaterial: the palette's colour times the tint, fully rough, no metal), SM_LundenBalloonBasket (the basket's collision only: the floor
disc at the basket's floor and its wall from 30 cm under it up to the rim less 2 cm, basketFloor / basketCollide's band;
complex as simple, never drawn) and BP_LundenBalloon. In Level_kvarteret_interaction (tag balloon:2356): the balloon, the
basket and the controller.

BP_LundenBalloon follows Balloon.update every frame, before the player's movement (a tick prerequisite of the movement
component, as the web runs it before player.update):
  * the wall clock: t = UTC seconds since 1970 (the web's Date.now() / 1000) + ClockOffset (0; tests move it), or HeldT
    while Held (a test's still clock: a slow off-screen frame would otherwise move the basket from under a placed player);
  * Scale = balloonScale(t) (1 with Forced, the web's `&balloon`): it grows over BALLOON.fadeIn s at the start of every
    BALLOON.period and shrinks over the last fadeIn s of its BALLOON.window; drawn while the eye is within radius + far
    of BALLOON.center and the scale is above 0, or while somebody is aboard (then at scale 1);
  * Pos = balloonPos(t): the basket's floor centre on the circle round BALLOON.center at BALLOON.floor, BALLOON.speed along it;
  * Active (scale >= 0.999): the basket's floor and wall collide, so the player stands in it (and lands in it with the
    jetpack); Aboard = Active and basketCarries (within basketR, feet from 10 cm under the floor to 2 m over it);
  * carried along: standing on the basket's floor the character's own based movement moves it with the basket; aboard
    but off the floor (a jump inside it) the controller adds the basket's move itself, as the web does for every visitor
    aboard (Carries counts those frames). #3343: aboard, the character's movement imparts no base velocity on a jump
    (bImpartBaseVelocityX/Y off while Aboard): carried twice, by that velocity and by the controller, a jump took the
    visitor out over the rim. The frame of the jump itself is carried by neither the based movement nor the controller,
    so the first frame in the air adds the basket's move twice (AirLast).
#3343: the beers on the basket's floor (#1770, src/balloonbeer.js BalloonBeer; the contract's `beer`): four bottles
(SM_LundenBalloonBeer, the palette's bottle colours) attached to the balloon at their spots, each with its grab box
`carry:furn_balloon_beer_<i>` (balloon_hand.py: BPC_LundenHand's carry items; BP_LundenDrinks drinks them, drinks_beer.py).
BeerFrame every frame: a beer at home (attached to the balloon) is drawn with it and can be taken only while it is up
(Active, the web's `target`), and lies on its spot; on a new appearance (Stock = floor(t / period), Balloon.appearance)
every beer not in the hand or a pocket place is back on its spot, full, a new serving (BalloonBeer.restock), and Toasted
is cleared. The first gulp of a basket beer in an appearance (BP_LundenDrinks.BeerGulps, its SipThing) says main.js's
"Skål över molnen!" on the badge line (its emoji left out: the UI font has none). Unreal differences: E aimed at the beer's level-start spot is the hand's home,
not the moving basket (the web's goHome rides the basket); a beer put back that way waits there for the next appearance.
Where it differs: the web's `hidden` (no balloon from the garage) is left out (the garage's roof hides the sky anyway).
Ends with LUNDEN_BALLOON_OK.
"""

import hashlib
import json
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asset_reuse  # noqa: E402
import player_parts as pp  # noqa: E402
import river_fishing_input as inputs  # noqa: E402
import say_hud  # noqa: E402  #3343: the toast on the badge line
import plain_words  # noqa: E402
from plain_words import plain  # noqa: E402
from build_interaction import GRAB_MIN, visibility_pick  # noqa: E402  #3343: the beers' grab boxes
from river_fish import custom, expr  # noqa: E402

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
CONTRACT_FILE = PROJECT.parents[1] / "tools/unreal-engine/balloon-contract.json"
FOLDER = "/Game/Lunden/Generated/Balloon"
PATH = FOLDER + "/BP_LundenBalloon"
MESH = FOLDER + "/SM_LundenBalloon"
BASKET = FOLDER + "/SM_LundenBalloonBasket"
MATERIAL = FOLDER + "/M_LundenBalloon"
BEER_MESH = FOLDER + "/SM_LundenBalloonBeer"  # #3343
DRINKS = "/Game/Lunden/Kitchen/BP_LundenDrinks"  # #3343: drinks the beers (drinks_beer.py)
HAND = "/Game/Lunden/Player/BPC_LundenHand"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
TAG = "balloon:2356"
STAMP = "Lunden.Balloon"
ME = pp.class_path(PATH) + ":"
CHARACTER = "/Script/Engine.Character"
MESH_ACTOR = "/Script/Engine.StaticMeshActor"
ASSETS, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary
FUNCTIONS = ("Smooth", "Clock", "ScaleAt", "PosAt", "InBasket", "Feet", "Hide", "Update", "Say", "FindDrinks", "BeerHome",
             "Restock", "BeerFrame")
CONSTANTS = ("CenterX", "CenterY", "Radius", "Speed", "Floor", "Period", "Window", "FadeIn", "BasketR", "Far", "CarryBelow", "CarryAbove")
STATE = {"Scale": pp.REAL, "Active": pp.BOOL, "Aboard": pp.BOOL, "Pos": pp.VEC, "Last": pp.VEC, "LastOk": pp.BOOL, "T": pp.REAL,
         "Forced": pp.BOOL, "ClockOffset": pp.REAL, "Ordered": pp.BOOL, "Carries": pp.INT, "Shown": pp.BOOL,
         "Inside": pp.BOOL, "FeetAt": pp.VEC, "Held": pp.BOOL, "HeldT": pp.REAL,
         # #3343: the basket's beers
         "WasAboard": pp.BOOL, "AirLast": pp.BOOL,  # #3343: the impart flags last set for it; in the air last frame
         "Stock": pp.INT, "Toasted": pp.BOOL, "SeenGulps": pp.INT, "Toast": pp.STRING, "Restocks": pp.INT, "Toasts": pp.INT}
SEGMENTS = 24  # the basket collision's round (the web's wall is 16-sided; *guess*, finer for a smoother rim)


def contract():
    return json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))


def save(asset, stamp=None):
    if stamp:
        ASSETS.set_metadata_tag(asset, STAMP, stamp)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def current(path, stamp):
    return ASSETS.does_asset_exist(path) and ASSETS.get_metadata_tag(ASSETS.load_asset(path), STAMP) == stamp


# the material and the meshes ---------------------------------------------------------------------------------------------

def material(C, stamp):
    """MeshLambertMaterial({ vertexColors: true, side: DoubleSide }): fully rough, no metal. The script's mesh description has
    no vertex colours (no set_vertex_instance_color in 5.8's Python), so each corner carries its colour in UV 0: x the
    palette entry (index / 16), y the tint; the palette (linear, the contract's) is in the shader."""
    if current(MATERIAL, stamp):
        return ASSETS.load_asset(MATERIAL)
    if ASSETS.does_asset_exist(MATERIAL):
        m = ASSETS.load_asset(MATERIAL)
        MEL.delete_all_material_expressions(m)
    else:
        folder, name = MATERIAL.rsplit("/", 1)
        m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    m.set_editor_property("two_sided", True)
    palette = C["palette"] + C.get("beerPalette", [])  # (#3343: the bottles' colours after the balloon's)
    rows = ", ".join(f"float3({r:.5f}, {g:.5f}, {b:.5f})" for r, g, b in palette)
    code = (f"float3 P[{len(palette)}] = {{ {rows} }};\n"
            f"int i = clamp((int)floor(UV.x * 16.0), 0, {len(palette) - 1});\n"
            "return P[i] * UV.y;")
    uv = expr(m, u.MaterialExpressionTextureCoordinate, -800, 0, coordinate_index=0)
    colour = custom(m, "balloon palette", code, {"UV": (uv, "")}, -500, 0, u.CustomMaterialOutputType.CMOT_FLOAT3)
    if not MEL.connect_material_property(colour, "", u.MaterialProperty.MP_BASE_COLOR):
        raise RuntimeError("Cannot wire the balloon's colour")
    for prop, value, y in ((u.MaterialProperty.MP_ROUGHNESS, 1.0, 200), (u.MaterialProperty.MP_METALLIC, 0.0, 300),
                           (u.MaterialProperty.MP_SPECULAR, 0.2, 400)):
        if not MEL.connect_material_property(expr(m, u.MaterialExpressionConstant, -500, y, r=value), "", prop):
            raise RuntimeError(f"Cannot wire {prop}")
    MEL.recompile_material(m)
    save(m, stamp)
    return m


def palette_uv(colour, palette, first=0):
    """A linear colour as (palette entry / 16 + 1/32, tint): the nearest entry by direction, the tint by the largest channel.
    `first`: the material palette's index of `palette`'s first entry (#3343: the beers' own colours follow the balloon's)."""
    norm = math.sqrt(sum(v * v for v in colour)) or 1.0
    best = max(range(len(palette)), key=lambda i: sum(a * b for a, b in zip(colour, palette[i]))
               / (norm * (math.sqrt(sum(b * b for b in palette[i])) or 1.0)))
    return (first + best + .5) / 16, max(colour) / max(max(palette[best]), 1e-6)


def build_mesh(path, tris, mat, stamp, palette=None, first=0):
    """A static mesh from [a, b, c, na, nb, nc, (ca, cb, cc)] in cm. Unreal's front face: (c - a) x (b - a) along the
    outward normal (build_jetpack.py)."""
    if current(path, stamp):
        return ASSETS.load_asset(path)
    sm = asset_reuse.fresh_mesh(path)
    sm.set_editor_property("static_materials", [u.StaticMaterial(material_interface=mat, material_slot_name=u.Name("balloon"))])
    sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    group = desc.create_polygon_group()
    desc.set_polygon_group_material_slot_name(group, u.Name("balloon"))
    for t in tris:
        corners = []
        for i in range(3):
            p, n = t[i], t[3 + i]
            vertex = desc.create_vertex()
            desc.set_vertex_position(vertex, u.Vector(*p))
            made = desc.create_vertex_instance(vertex)
            if hasattr(desc, "set_vertex_instance_normal"):
                desc.set_vertex_instance_normal(made, u.Vector(*n))
            desc.set_vertex_instance_uv(made, u.Vector2D(*(palette_uv(t[6 + i], palette, first) if palette else (p[0] * .001, p[1] * .001))))
            corners.append((made, u.Vector(*p)))
        outward = u.Vector(*[sum(n[k] for n in t[3:6]) for k in range(3)])
        (ia, pa), (ib, pb), (ic, pc) = corners
        if (pc - pa).cross(pb - pa).dot(outward) < 0:
            ib, ic = ic, ib
        desc.create_triangle(group, [ia, ib, ic])
    sm.build_from_static_mesh_descriptions([desc], False, False)
    sm.set_material(0, mat)
    body = sm.get_editor_property("body_setup")
    if body:
        body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        body.set_editor_property("double_sided_geometry", True)
    save(sm, stamp)
    return sm


def basket_triangles(B):
    """basketFloor's disc (radius basketR at the floor) and basketCollide's wall (radius basketR, from rimBelow under the
    floor to the rim less rimSlack), as triangles in the basket floor's frame (cm)."""
    r, low, high = B["basketR"], -B["rimBelow"], B["rim"] - B["rimSlack"]
    tris = []
    for i in range(SEGMENTS):
        a0, a1 = 2 * math.pi * i / SEGMENTS, 2 * math.pi * (i + 1) / SEGMENTS
        p0, p1 = (r * math.cos(a0), r * math.sin(a0)), (r * math.cos(a1), r * math.sin(a1))
        up = [0, 0, 1]
        tris.append([[0, 0, 0], [*p0, 0], [*p1, 0], up, up, up])
        out0, out1 = [math.cos(a0), math.sin(a0), 0], [math.cos(a1), math.sin(a1), 0]
        tris.append([[*p0, low], [*p1, low], [*p1, high], out0, out1, out1])
        tris.append([[*p0, low], [*p1, high], [*p0, high], out0, out1, out0])
    return tris


# the Blueprint -------------------------------------------------------------------------------------------------------------

def num(g, a, op, b):
    return g.op(op + "_DoubleDouble", A=a, B=b)


def add(g, a, b):
    return g.op("Add_DoubleDouble", A=a, B=b)


def sub(g, a, b):
    return g.op("Subtract_DoubleDouble", A=a, B=b)


def mul(g, a, b):
    return g.op("Multiply_DoubleDouble", A=a, B=b)


def div(g, a, b):
    return g.op("Divide_DoubleDouble", A=a, B=b)


def split(g, v):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=v)
    return pp.out(node, "X"), pp.out(node, "Y"), pp.out(node, "Z")


def is_falling(g, move):
    """The movement component's IsFalling (declared on a different base class across engine versions: build_jetpack.py)."""
    for owner in ("NavMovementComponent", "PawnMovementComponent", "MovementComponent", "CharacterMovementComponent"):
        node = g.g.add_call_function_node(f"/Script/Engine.{owner}:IsFalling")
        if node:
            g.at(node)
            pp.link(move, pp.inp(node, "self"))
            return pp.out(node, "ReturnValue")
    raise RuntimeError("No IsFalling")


def component(g, actor):
    return g.get("StaticMeshComponent", MESH_ACTOR, g.get(actor))


def build_functions(bp):
    # Smooth(A, B, X): balloongeo.js smooth: t = clamp((x - a) / (b - a)), t² (3 - 2t)
    g, p = pp.function(bp, "Smooth", [("A", pp.REAL), ("B", pp.REAL), ("X", pp.REAL)], [("Out", pp.REAL)], pure=True)
    k = g.op("FClamp", Value=div(g, sub(g, p["X"], p["A"]), sub(g, p["B"], p["A"])), Min=0.0, Max=1.0)
    g.ret(Out=mul(g, mul(g, k, k), sub(g, 3.0, mul(g, 2.0, k))))

    # Clock(): the web's Date.now() / 1000 (UTC seconds since 1970) + ClockOffset
    g, _ = pp.function(bp, "Clock", [], [("T", pp.REAL)], pure=True)
    epoch = g.op("MakeDateTime", Year=1970, Month=1, Day=1)
    now = g.pure("KismetMathLibrary:GetTotalSeconds", A=g.op("Subtract_DateTimeDateTime", A=g.op("UtcNow"), B=epoch))
    g.ret(T=add(g, now, g.get("ClockOffset")))

    # ScaleAt(T): balloonScale
    g, p = pp.function(bp, "ScaleAt", [("T", pp.REAL)], [("Scale", pp.REAL)], pure=True)
    period = g.get("Period")
    c = g.op("Percent_FloatFloat", A=add(g, g.op("Percent_FloatFloat", A=p["T"], B=period), period), B=period)
    grow = g.pure(ME + "Smooth", result="Out", A=0.0, B=g.get("FadeIn"), X=c)
    shrink = g.pure(ME + "Smooth", result="Out", A=sub(g, g.get("Window"), g.get("FadeIn")), B=g.get("Window"), X=c)
    g.ret(Scale=g.op("FMin", A=grow, B=sub(g, 1.0, shrink)))

    # PosAt(T): balloonPos: the floor centre on the circle (the angle follows the clock)
    g, p = pp.function(bp, "PosAt", [("T", pp.REAL)], [("Pos", pp.VEC)], pure=True)
    a = div(g, mul(g, p["T"], g.get("Speed")), g.get("Radius"))
    x = add(g, g.get("CenterX"), mul(g, g.op("Cos", A=a), g.get("Radius")))
    y = add(g, g.get("CenterY"), mul(g, g.op("Sin", A=a), g.get("Radius")))
    g.ret(Pos=g.op("MakeVector", X=x, Y=y, Z=g.get("Floor")))

    # InBasket(B, Feet): basketCarries
    g, p = pp.function(bp, "InBasket", [("B", pp.VEC), ("Feet", pp.VEC)], [("Yes", pp.BOOL)], pure=True)
    bx, by, bz = split(g, p["B"])
    fx, fy, fz = split(g, p["Feet"])
    within = num(g, g.op("Vector_Distance2D", V1=p["B"], V2=p["Feet"]), "Less", g.get("BasketR"))
    above = num(g, fz, "Greater", sub(g, bz, g.get("CarryBelow")))
    below = num(g, fz, "Less", add(g, bz, g.get("CarryAbove")))
    g.ret(Yes=g.op("BooleanAND", A=within, B=g.op("BooleanAND", A=above, B=below)))
    del bx, by, fx, fy

    # Feet(): the player's feet (the capsule's bottom), or far away without a player
    g, _ = pp.function(bp, "Feet", [], [("At", pp.VEC)])
    who = inputs.pawn(g)
    none = g.fork(g.branch(inputs.valid(g, who)), 300)
    none.ret(At="0,0,-1000000")
    half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", target=g.get("CapsuleComponent", CHARACTER, who))
    g.ret(At=g.op("Subtract_VectorVector", A=inputs.location(g, who), B=g.op("MakeVector", X=0, Y=0, Z=half)))

    # Hide(): not drawn, nobody aboard, the basket open to nothing
    g, _ = pp.function(bp, "Hide")
    g.set("Active", False)
    g.set("Aboard", False)
    g.set("LastOk", False)
    g.set("Shown", False)
    g.run("Actor:SetActorHiddenInGame", g.get("Body"), bNewHidden=True)
    g.run("PrimitiveComponent:SetCollisionEnabled", component(g, "Basket"), NewType="NoCollision")

    # Update(): Balloon.update
    g, _ = pp.function(bp, "Update")
    t = g.pure(ME + "Clock", result="T")
    g.set("T", g.op("SelectFloat", A=g.get("HeldT"), B=t, bPickA=g.get("Held")))
    g.set("Scale", g.op("SelectFloat", A=1.0, B=g.pure(ME + "ScaleAt", result="Scale", T=g.get("T")), bPickA=g.get("Forced")))
    keep = g.get("Aboard")
    centre = g.op("MakeVector", X=g.get("CenterX"), Y=g.get("CenterY"), Z=0.0)
    near = num(g, g.op("Vector_Distance2D", V1=inputs.eye(g), V2=centre), "Less", add(g, g.get("Radius"), g.get("Far")))
    show = g.op("BooleanAND", A=near, B=g.op("BooleanOR", A=num(g, g.get("Scale"), "Greater", 0.0), B=keep))
    off = g.fork(g.branch(show), 900)
    shown = off.fork(off.branch(off.op("BooleanOR", A=off.get("Shown"), B=off.get("Active"))), 1200)
    off.run(ME + "Hide")
    del shown
    # (shown) a visitor aboard keeps it up past its window, at full size
    g.set("Scale", g.op("SelectFloat", A=1.0, B=g.get("Scale"), bPickA=num(g, g.get("Scale"), "LessEqual", 0.0)))
    g.set("Pos", g.pure(ME + "PosAt", result="Pos", T=g.get("T")))
    move = g.op("Subtract_VectorVector", A=g.get("Pos"), B=g.get("Last"))
    who = inputs.pawn(g)
    airborne = is_falling(g, g.get("CharacterMovement", CHARACTER, who))
    carry = g.op("BooleanAND", A=g.op("BooleanAND", A=g.get("LastOk"), B=g.get("Aboard")),
                 B=g.op("BooleanAND", A=inputs.valid(g, who), B=airborne))
    skip = g.fork(g.branch(carry), 1500)
    # carried along while in the air (a jump: on the floor the character's based movement does it)
    # (#3343: the frame of the jump itself had neither the based movement, which the jump ends, nor this carry, which waits
    # for the air: the first frame in the air makes up for it with the same move)
    twice = g.op("SelectFloat", A=1.0, B=2.0, bPickA=g.get("AirLast"))
    g.run("Actor:K2_AddActorWorldOffset", who, DeltaLocation=g.op("Multiply_VectorVector", A=move, B=g.op("MakeVector", X=twice, Y=twice, Z=0.0)),
          bSweep=False, bTeleport=False)
    g.set("Carries", g.op("Add_IntInt", A=g.get("Carries"), B=1))
    # #3343: the jump took the basket's velocity along (the movement's impart base velocity), and the controller carries
    # the visitor too: on the first frame in the air that velocity is taken off again (else twice the basket's speed took
    # the visitor out over the rim, to fall 250 m)
    rest = g.g.add_branch_node()
    pp.feed(rest, "Condition", True)
    g.step(rest)
    pp.link(skip.exec, pp.inp(rest, "execute"))
    # the feet where they will be this frame: standing (not in the air) on the basket, the based movement that runs after
    # this tick adds the basket's move (the web carries first and then asks basketCarries)
    pending = g.op("BooleanAND", A=g.get("LastOk"), B=g.op("Not_PreBool", A=is_falling(g, g.get("CharacterMovement", CHARACTER, inputs.pawn(g)))))
    ahead = g.op("SelectVector", A=g.op("Multiply_VectorVector", A=g.op("Subtract_VectorVector", A=g.get("Pos"), B=g.get("Last")), B="1,1,0"),
                 B="0,0,0", bPickA=pending)
    g.set("FeetAt", g.op("Add_VectorVector", A=g.pure(ME + "Feet", result="At"), B=ahead))
    g.set("Last", g.get("Pos"))
    g.set("LastOk", True)
    g.set("AirLast", is_falling(g, g.get("CharacterMovement", CHARACTER, inputs.pawn(g))))  # #3343
    g.set("Inside", g.pure(ME + "InBasket", result="Yes", B=g.get("Pos"), Feet=g.get("FeetAt")))
    g.set("Active", num(g, g.get("Scale"), "GreaterEqual", 0.999))
    g.set("Aboard", g.op("BooleanAND", A=g.get("Active"), B=g.get("Inside")))
    g.set("Shown", True)
    g.run("Actor:SetActorHiddenInGame", g.get("Body"), bNewHidden=False)
    g.run("Actor:K2_SetActorLocation", g.get("Body"), NewLocation=g.get("Pos"), bSweep=False, bTeleport=True)
    s = g.op("FMax", A=0.01, B=g.get("Scale"))
    g.run("Actor:SetActorScale3D", g.get("Body"), NewScale3D=g.op("MakeVector", X=s, Y=s, Z=s))
    g.run("Actor:K2_SetActorLocation", g.get("Basket"), NewLocation=g.get("Pos"), bSweep=False, bTeleport=False)
    solid = g.fork(g.branch(g.get("Active")), 1800)
    g.run("PrimitiveComponent:SetCollisionEnabled", component(g, "Basket"), NewType="QueryAndPhysics")
    solid.run("PrimitiveComponent:SetCollisionEnabled", component(solid, "Basket"), NewType="NoCollision")

    # the event graph: once, before the player's movement; then Update every frame
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    play = g.fork(pp.out(seq, "then_1"), 600)
    g.branch(g.op("Not_PreBool", A=g.get("Ordered")))
    g.branch(inputs.valid(g, inputs.pawn(g)))
    g.run("ActorComponent:AddTickPrerequisiteActor", g.get("CharacterMovement", CHARACTER, inputs.pawn(g)), PrerequisiteActor=g.get("Me"))
    g.set("Ordered", True)
    play.run(ME + "Update")
    play.run(ME + "BeerFrame")  # #3343


def build_beer_functions(bp):
    """#3343: the basket's beers (BalloonBeer): FindDrinks, BeerHome, Restock and BeerFrame (and Say, say_hud.py)."""
    drinks_cp, hand_cp = pp.class_path(DRINKS), pp.class_path(HAND)
    A, S = "KismetArrayLibrary:", "KismetStringLibrary:"
    say_hud.build(bp)

    def valid(g, thing):
        return g.pure("KismetSystemLibrary:IsValid", Object=thing)

    def rejoin(g, *pins):
        node = g.at(g.g.add_branch_node())
        pp.feed(node, "Condition", True)
        for pin in (g.exec, *pins):
            pp.link(pin, pp.inp(node, "execute"))
        g.exec = pp.out(node, "then")

    # FindDrinks(): BP_LundenDrinks (it drinks them) and the player's hand (is one in it or a pocket place?)
    g, _ = pp.function(bp, "FindDrinks")
    known = g.branch(g.op("Not_PreBool", A=valid(g, g.get("Drinks"))))
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=drinks_cp)
    none = g.branch(valid(g, found))
    g.set("Drinks", g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, drinks_cp)))
    rejoin(g, known, none)
    g.branch(g.op("Not_PreBool", A=valid(g, g.get("Hand"))))
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    hand = g.pure("Actor:GetComponentByClass", target=who, ComponentClass=hand_cp)
    g.branch(valid(g, hand))
    g.set("Hand", pp.cast_component(g, hand, HAND))

    # BeerHome(I): BalloonBeer.goHome: on its spot on the basket floor, riding the balloon (its scale too)
    g, p = pp.function(bp, "BeerHome", [("I", pp.INT)])
    beer = g.item(g.get("Beers"), p["I"])
    g.branch(valid(g, beer))
    g.run("Actor:K2_AttachToActor", target=beer, ParentActor=g.get("Body"), SocketName="None", LocationRule="SnapToTarget",
          RotationRule="SnapToTarget", ScaleRule="SnapToTarget", bWeldSimulatedBodies=False)
    g.run("Actor:K2_SetActorRelativeLocation", target=beer, NewRelativeLocation=g.item(g.get("SpotLoc"), p["I"]), bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", target=beer, NewRelativeRotation=g.item(g.get("SpotRot"), p["I"]), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorRelativeScale3D", target=beer, NewRelativeScale="1,1,1")

    # Restock(): Balloon.update's new appearance (k = floor(t / period)): Toasted cleared; every beer not in the hand or a
    # pocket place back on its spot, full, a new serving (BalloonBeer.restock: BP_LundenDrinks' ml, drunk and away)
    g, _ = pp.function(bp, "Restock")
    g.branch(g.get("Shown"))
    k = g.op("FFloor", A=div(g, g.get("T"), g.get("Period")))
    g.branch(g.op("NotEqual_IntInt", A=k, B=g.get("Stock")))
    g.set("Stock", g.op("FFloor", A=div(g, g.get("T"), g.get("Period"))))
    g.set("Toasted", False)
    g.set("Restocks", g.op("Add_IntInt", A=g.get("Restocks"), B=1))
    g.run(ME + "FindDrinks")
    beer, i, _ = g.loop(g.get("Beers"))
    g.branch(valid(g, beer))
    g.set("BeerBusy", False)
    no_hand = g.branch(valid(g, g.get("Hand")))
    hand = g.get("Hand")
    index = g.pure(A + "Array_Find", TargetArray=g.get("ItemTags", hand_cp, hand), ItemToFind=g.item(g.get("BeerIds"), i))
    held = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=index, B=0), B=g.op("EqualEqual_IntInt", A=g.get("Held", hand_cp, hand), B=index))
    stowed = g.pure(A + "Array_Contains", TargetArray=g.get("SlotItems", hand_cp, hand), ItemToFind=index)
    g.set("BeerBusy", g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=index, B=0), B=g.op("BooleanOR", A=held, B=stowed)))
    rejoin(g, no_hand)  # (no hand: not busy)
    g.branch(g.op("Not_PreBool", A=g.get("BeerBusy")))
    g.run(ME + "BeerHome", I=i)
    g.branch(valid(g, g.get("Drinks")))
    drinks = g.get("Drinks")
    d = g.pure(A + "Array_Find", TargetArray=g.get("Beers", drinks_cp, drinks), ItemToFind=g.item(g.get("Beers"), i))
    g.branch(g.op("GreaterEqual_IntInt", A=d, B=0))
    for name, value in (("BeerMl", g.item(g.get("BeerFull", drinks_cp, g.get("Drinks")), d)), ("BeerDrunk", 0.0), ("BeerAway", False)):
        g.run(A + "Array_Set", TargetArray=g.get(name, drinks_cp, g.get("Drinks")), Index=d, Item=value, bSizeToFit=False)
    g.run(drinks_cp + ":ShowBeer", target=g.get("Drinks"), Index=d)

    # BeerFrame(): every frame after Update: a beer at home is drawn with the balloon and taken only while it is up (Active:
    # BalloonBeer.target) and lies on its spot; one BP_LundenDrinks did not find yet (this level streamed in later) is
    # registered there; a new appearance restocks; the first gulp of a basket beer in an appearance says the toast
    g, _ = pp.function(bp, "BeerFrame")
    # (#3343, the jump) aboard, the character's movement imparts no base velocity on a jump: the controller carries a visitor
    # in the air itself (Update), and carried twice a jump took the visitor out over the rim; set when Aboard changes
    side = g.named("Utilities|FlowControl|Sequence")
    g.step(side, exec_out="then_1")
    j = g.fork(pp.out(side, "then_0"), g.y + 150)
    j.branch(j.op("NotEqual_BoolBool", A=j.get("Aboard"), B=j.get("WasAboard")))
    j.set("WasAboard", j.get("Aboard"))
    who = inputs.pawn(j)
    j.branch(inputs.valid(j, who))
    for axis in ("X", "Y"):
        j.set("bImpartBaseVelocity" + axis, j.op("Not_PreBool", A=j.get("Aboard")), "/Script/Engine.CharacterMovementComponent",
              j.get("CharacterMovement", CHARACTER, inputs.pawn(j)))
    g.run(ME + "FindDrinks")
    beer, i, done = g.loop(g.get("Beers"))
    g.branch(valid(g, beer))
    no_drinks = g.branch(valid(g, g.get("Drinks")))
    drinks = g.get("Drinks")
    tag = g.pure(S + "Conv_StringToName", InString=g.pure(S + "Concat_StrStr", A="carry:",
                                                           B=g.pure(S + "Conv_NameToString", InName=g.item(g.get("BeerIds"), i))))
    d = g.pure(A + "Array_Find", TargetArray=g.get("BeerTags", drinks_cp, drinks), ItemToFind=tag)
    g.set("BeerSlot", d)
    skip = g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("BeerSlot"), B=0),
                         B=g.op("Less_IntInt", A=g.get("BeerSlot"), B=g.pure(A + "Array_Length", TargetArray=g.get("Beers", drinks_cp, g.get("Drinks"))))))
    known = g.branch(g.op("Not_PreBool", A=valid(g, g.item(g.get("Beers", drinks_cp, g.get("Drinks")), g.get("BeerSlot")))))
    g.run(A + "Array_Set", TargetArray=g.get("Beers", drinks_cp, g.get("Drinks")), Index=g.get("BeerSlot"), Item=g.item(g.get("Beers"), i), bSizeToFit=False)
    g.run(A + "Array_Set", TargetArray=g.get("BeerBoxes", drinks_cp, g.get("Drinks")), Index=g.get("BeerSlot"), Item=g.item(g.get("Picks"), i), bSizeToFit=False)
    rejoin(g, no_drinks, skip, known)
    at_home = g.op("EqualEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=g.item(g.get("Beers"), i)), B=g.get("Body"))
    g.branch(at_home)
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("Beers"), i), bNewHidden=g.op("Not_PreBool", A=g.get("Shown")))
    g.run("Actor:SetActorEnableCollision", target=g.item(g.get("Picks"), i), bNewActorEnableCollision=g.get("Active"))
    spot = g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=g.get("Body")), Location=g.item(g.get("SpotLoc"), i))
    g.branch(num(g, g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=g.item(g.get("Beers"), i)), V2=spot), "Greater", 1.0))
    g.run(ME + "BeerHome", I=i)
    g.exec = done
    g.run(ME + "Restock")
    g.branch(valid(g, g.get("Drinks")))
    gulps = g.get("BeerGulps", drinks_cp, g.get("Drinks"))
    g.branch(g.op("NotEqual_IntInt", A=gulps, B=g.get("SeenGulps")))
    first = g.op("Less_IntInt", A=g.get("SeenGulps"), B=0)
    g.set("SeenGulps", g.get("BeerGulps", drinks_cp, g.get("Drinks")))
    g.branch(g.op("Not_PreBool", A=first))
    g.branch(g.op("Not_PreBool", A=g.get("Toasted")))
    g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("Beers"), ItemToFind=g.get("SipThing", drinks_cp, g.get("Drinks"))))
    g.set("Toasted", True)
    g.set("Toasts", g.op("Add_IntInt", A=g.get("Toasts"), B=1))
    g.run(ME + "Say", Text=g.get("Toast"))


def build_blueprint(stamp):
    if current(PATH, stamp):
        return ASSETS.load_asset(PATH).generated_class()
    if ASSETS.does_asset_exist(PATH):  # (the level's controller references it: emptied, not deleted)
        bp = ASSETS.load_asset(PATH)
        editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        editor.remove_nodes(list(editor.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
        pp.BP.compile_blueprint(bp)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    actor_ref = pp.BP.get_object_reference_type(u.Actor.static_class())
    mesh_ref = pp.BP.get_object_reference_type(u.StaticMeshActor.static_class())
    beers = {"Beers": pp.array(actor_ref), "Picks": pp.array(actor_ref), "SpotLoc": pp.array(pp.VEC), "SpotRot": pp.array(pp.ROT),
             "BeerIds": pp.array(pp.NAME), "BeerBusy": pp.BOOL, "BeerSlot": pp.INT,
             "Drinks": pp.BP.get_object_reference_type(u.load_class(None, pp.class_path(DRINKS))),
             "Hand": pp.BP.get_object_reference_type(u.load_class(None, pp.class_path(HAND)))}  # #3343
    pp.variables(bp, {**{k: pp.REAL for k in CONSTANTS}, **STATE, "Body": mesh_ref, "Basket": mesh_ref, "Me": actor_ref, **beers})
    for name in ("Body", "Basket", "Me", *CONSTANTS, *STATE, "Beers", "Picks", "SpotLoc", "SpotRot", "BeerIds"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    pp.BP.compile_blueprint(bp)
    build_beer_functions(bp)  # #3343 (before the event graph that calls BeerFrame)
    build_functions(bp)
    pp.compiled(bp)
    save(bp, stamp)
    return bp.generated_class()


# the level -----------------------------------------------------------------------------------------------------------------

def defaults(C):
    B = C["balloon"]
    return {"CenterX": float(B["center"][0]), "CenterY": float(B["center"][1]), "Radius": float(B["radius"]), "Speed": float(B["speed"]),
            "Floor": float(B["floor"]), "Period": float(B["period"]), "Window": float(B["window"]), "FadeIn": float(B["fadeIn"]),
            "BasketR": float(B["basketR"]), "Far": float(B["far"]), "CarryBelow": float(B["carryBelow"]), "CarryAbove": float(B["carryAbove"])}


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


def place(actors, cls, C, body_mesh, basket_mesh, digest, beer_mesh=None):
    start = C["samples"][3]["at"]  # where the editor shows it (a full-size sample): the controller moves it every frame

    def marked(a, label, role):
        if not a:
            raise RuntimeError("Could not place " + label)
        a.set_actor_label(label)
        a.tags = [*a.tags, u.Name(TAG), u.Name(role)]
        return a

    def mesh_actor(mesh, label, role):
        a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*start), u.Rotator(0, 0, 0))
        c = a.static_mesh_component
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_static_mesh(mesh)
        c.set_cast_shadow(False)  # (the web's mesh casts none)
        return marked(a, label, role)

    body = mesh_actor(body_mesh, "Luftballong", "balloon:body")
    body.static_mesh_component.set_collision_profile_name("NoCollision")
    body.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    body.set_actor_hidden_in_game(True)
    basket = mesh_actor(basket_mesh, "Luftballong korg (kollision)", "balloon:basket")
    c = basket.static_mesh_component
    c.set_collision_profile_name("BlockAll")
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_editor_property("visible", False)
    c.set_editor_property("can_character_step_up_on", u.CanBeCharacterBase.ECB_YES)
    # #3343: the beers on the basket's floor, riding the balloon, each with its grab box
    beers, picks, locs, rots, ids = [], [], [], [], []
    for row in (C.get("beer") or {}).get("rows", []) if beer_mesh else []:
        loc, rot = u.Vector(*row["spot"]["location"]), rotator(row["spot"]["axes"])
        carry = row["carry"]
        a = mesh_actor(beer_mesh, f"Luftballong öl {row['index']}", f"balloon:beer{row['index']}")
        a.static_mesh_component.set_collision_profile_name("NoCollision")
        a.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        a.set_actor_location_and_rotation(u.Vector(*start) + loc, rot, False, True)
        grab = carry["grab"]
        centre = u.MathLibrary.transform_location(a.get_actor_transform(), u.Vector(*grab["centre"]))
        pick = visibility_pick(actors, a, f"Luftballong öl {row['index']} grab", "carry:" + carry["id"], (centre.x, centre.y, centre.z),
                               [max(h, GRAB_MIN) for h in grab["half"]], rot)
        pick.tags = [*pick.tags, u.Name(TAG)]
        a.attach_to_actor(body, u.Name("None"), u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
        beers.append(a)
        picks.append(pick)
        locs.append(loc)
        rots.append(rot)
        ids.append(u.Name(carry["id"]))
    controller = marked(actors.spawn_actor_from_class(cls, u.Vector(*start), u.Rotator(0, 0, 0)), "Luftballong (styrning)", "balloon:controller")
    controller.tags = [*controller.tags, u.Name(digest)]
    for name, value in {**defaults(C), "Body": body, "Basket": basket, "Me": controller, "Beers": beers, "Picks": picks, "SpotLoc": locs,
                        "SpotRot": rots, "BeerIds": ids, "Toast": plain((C.get("beer") or {}).get("toast", "")), "Stock": -1, "SeenGulps": -1}.items():
        controller.set_editor_property(name, value)
    return controller


def build(check=False):
    C = contract()
    source = b"".join(Path(f).read_bytes().replace(b"\r\n", b"\n") for f in (__file__, plain_words.__file__))
    stamp = hashlib.sha256(source + json.dumps(C, sort_keys=True).encode()).hexdigest()
    if C.get("beer") and not u.load_class(None, pp.class_path(DRINKS)):
        raise RuntimeError("BP_LundenDrinks is required for the basket's beers (build_drinks.py before this builder)")
    look = hashlib.sha256(json.dumps([C["triangles"], C["balloon"], C["look"], C["palette"], C.get("beerPalette"), (C.get("beer") or {}).get("triangles")],
                                     sort_keys=True).encode() + b"look-3").hexdigest()
    if check:
        for path in (PATH, MESH, BASKET, MATERIAL, *([BEER_MESH] if C.get("beer") else [])):
            if not ASSETS.does_asset_exist(path):
                raise RuntimeError("Missing " + path + ": run build_balloon.py")
        if not current(PATH, stamp):
            raise RuntimeError("BP_LundenBalloon is stale: run build_balloon.py")
    mat = material(C, look)
    body_mesh = build_mesh(MESH, C["triangles"], mat, look, C["palette"])
    basket_mesh = build_mesh(BASKET, basket_triangles(C["balloon"]), mat, look)
    beer = C.get("beer")  # #3343: the bottles' colours after the balloon's in the material's palette
    beer_mesh = build_mesh(BEER_MESH, beer["triangles"], mat, look, C["beerPalette"], len(C["palette"])) if beer else None
    cls = build_blueprint(stamp) if not check else ASSETS.load_asset(PATH).generated_class()
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the world interaction level before adding the balloon")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    present = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    owners = [a for a in present if a.actor_has_tag("balloon:controller")]
    expected = 3 + 2 * len((C.get("beer") or {}).get("rows", []))  # (#3343: each beer and its grab box)
    exact = len(owners) == 1 and owners[0].actor_has_tag(stamp) and owners[0].get_class() == cls and len(present) == expected
    if not exact:
        if check:
            raise RuntimeError("The world interaction level must hold the current balloon: run build_balloon.py")
        for actor in present:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the old balloon")
        place(actors, cls, C, body_mesh, basket_mesh, stamp, beer_mesh)
        if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
            raise RuntimeError("Could not save the balloon")
    u.log(f"LUNDEN_BALLOON_OK triangles={len(C['triangles'])} stamp={stamp[:16]} check={check}")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
