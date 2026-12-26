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
    aboard (Carries counts those frames).
Where it differs: the web's `hidden` (no balloon from the garage) is left out (the garage's roof hides the sky anyway);
the beers on the basket's floor (#1770, balloonbeer.js) are not ported yet. Ends with LUNDEN_BALLOON_OK.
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
from river_fish import custom, expr  # noqa: E402

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
CONTRACT_FILE = PROJECT.parents[1] / "tools/unreal-engine/balloon-contract.json"
FOLDER = "/Game/Lunden/Generated/Balloon"
PATH = FOLDER + "/BP_LundenBalloon"
MESH = FOLDER + "/SM_LundenBalloon"
BASKET = FOLDER + "/SM_LundenBalloonBasket"
MATERIAL = FOLDER + "/M_LundenBalloon"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
TAG = "balloon:2356"
STAMP = "Lunden.Balloon"
ME = pp.class_path(PATH) + ":"
CHARACTER = "/Script/Engine.Character"
MESH_ACTOR = "/Script/Engine.StaticMeshActor"
ASSETS, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary
FUNCTIONS = ("Smooth", "Clock", "ScaleAt", "PosAt", "InBasket", "Feet", "Hide", "Update")
CONSTANTS = ("CenterX", "CenterY", "Radius", "Speed", "Floor", "Period", "Window", "FadeIn", "BasketR", "Far", "CarryBelow", "CarryAbove")
STATE = {"Scale": pp.REAL, "Active": pp.BOOL, "Aboard": pp.BOOL, "Pos": pp.VEC, "Last": pp.VEC, "LastOk": pp.BOOL, "T": pp.REAL,
         "Forced": pp.BOOL, "ClockOffset": pp.REAL, "Ordered": pp.BOOL, "Carries": pp.INT, "Shown": pp.BOOL,
         "Inside": pp.BOOL, "FeetAt": pp.VEC, "Held": pp.BOOL, "HeldT": pp.REAL}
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
    rows = ", ".join(f"float3({r:.5f}, {g:.5f}, {b:.5f})" for r, g, b in C["palette"])
    code = (f"float3 P[{len(C['palette'])}] = {{ {rows} }};\n"
            f"int i = clamp((int)floor(UV.x * 16.0), 0, {len(C['palette']) - 1});\n"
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


def palette_uv(colour, palette):
    """A linear colour as (palette entry / 16 + 1/32, tint): the nearest entry by direction, the tint by the largest channel."""
    norm = math.sqrt(sum(v * v for v in colour)) or 1.0
    best = max(range(len(palette)), key=lambda i: sum(a * b for a, b in zip(colour, palette[i]))
               / (norm * (math.sqrt(sum(b * b for b in palette[i])) or 1.0)))
    return (best + .5) / 16, max(colour) / max(max(palette[best]), 1e-6)


def build_mesh(path, tris, mat, stamp, palette=None):
    """A static mesh from [a, b, c, na, nb, nc, (ca, cb, cc)] in cm. Unreal's front face: (c - a) x (b - a) along the
    outward normal (build_jetpack.py)."""
    if current(path, stamp):
        return ASSETS.load_asset(path)
    sm = asset_reuse.fresh_mesh(path)
    sm.set_editor_property("static_materials", [u.StaticMaterial(material_interface=mat, material_slot_name=u.Name("balloon"))])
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
            desc.set_vertex_instance_uv(made, u.Vector2D(*(palette_uv(t[6 + i], palette) if palette else (p[0] * .001, p[1] * .001))))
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
    g.run("Actor:K2_AddActorWorldOffset", who, DeltaLocation=g.op("Multiply_VectorVector", A=move, B="1,1,0"), bSweep=False, bTeleport=False)
    g.set("Carries", g.op("Add_IntInt", A=g.get("Carries"), B=1))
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
    pp.variables(bp, {**{k: pp.REAL for k in CONSTANTS}, **STATE, "Body": mesh_ref, "Basket": mesh_ref, "Me": actor_ref})
    for name in ("Body", "Basket", "Me", *CONSTANTS, *STATE):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    pp.BP.compile_blueprint(bp)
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


def place(actors, cls, C, body_mesh, basket_mesh, digest):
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
    controller = marked(actors.spawn_actor_from_class(cls, u.Vector(*start), u.Rotator(0, 0, 0)), "Luftballong (styrning)", "balloon:controller")
    controller.tags = [*controller.tags, u.Name(digest)]
    for name, value in {**defaults(C), "Body": body, "Basket": basket, "Me": controller}.items():
        controller.set_editor_property(name, value)
    return controller


def build(check=False):
    C = contract()
    source = Path(__file__).read_bytes().replace(b"\r\n", b"\n")
    stamp = hashlib.sha256(source + json.dumps(C, sort_keys=True).encode()).hexdigest()
    look = hashlib.sha256(json.dumps([C["triangles"], C["balloon"], C["look"], C["palette"]], sort_keys=True).encode() + b"look-2").hexdigest()
    if check:
        for path in (PATH, MESH, BASKET, MATERIAL):
            if not ASSETS.does_asset_exist(path):
                raise RuntimeError("Missing " + path + ": run build_balloon.py")
        if not current(PATH, stamp):
            raise RuntimeError("BP_LundenBalloon is stale: run build_balloon.py")
    mat = material(C, look)
    body_mesh = build_mesh(MESH, C["triangles"], mat, look, C["palette"])
    basket_mesh = build_mesh(BASKET, basket_triangles(C["balloon"]), mat, look)
    cls = build_blueprint(stamp) if not check else ASSETS.load_asset(PATH).generated_class()
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the world interaction level before adding the balloon")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    present = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    owners = [a for a in present if a.actor_has_tag("balloon:controller")]
    exact = len(owners) == 1 and owners[0].actor_has_tag(stamp) and owners[0].get_class() == cls and len(present) == 3
    if not exact:
        if check:
            raise RuntimeError("The world interaction level must hold the current balloon: run build_balloon.py")
        for actor in present:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the old balloon")
        place(actors, cls, C, body_mesh, basket_mesh, stamp)
        if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
            raise RuntimeError("Could not save the balloon")
    u.log(f"LUNDEN_BALLOON_OK triangles={len(C['triangles'])} stamp={stamp[:16]} check={check}")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
