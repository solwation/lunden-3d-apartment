"""#3413: the big beer served when you sit down in the patio's lounge sofa (src/beer.js Beer, #117, #472).

    run-python.ps1 tools/unreal-engine/python/build_lounge_beer.py [--check]     (after build_drinks.py and build_nerf.py)

lounge-beer-contract.mjs gives the tankard's triangles, its spot on the lounge table for each of the sofa's seats and its
carry row. This builder makes three meshes (glass, beer, foam) and BP_LundenLoungeBeer, and puts the tankard with its grab
box `carry:furn_lounge_beer` and the controller into Level_l1007_interaction. The hand holds it (lounge_beer_hand.py), a
click drinks a gulp (BP_LundenDrinks, drinks_beer.py BeerLounge) and it shatters (nerf_break.py). The controller:
  Find()        BP_LundenDrinks, the player's hand and BPC_LundenRest; registers the tankard in the drinks' arrays when this
                level streamed in after their Setup.
  Serve(Seat)   Beer.serve: its home moves to the table in front of the seat (Beer.placeForSpot); not in the hand and not put
                down somewhere, it stands there, full (a new serving when any was drunk), with a click the first time.
  Refill()      Beer.goHome: a tankard standing at its home is full again, a new serving.
  Frame()       every frame: BPC_LundenRest.Spot turning into one of the sofa's seats serves; back home refills; the beer and
                the foam follow the level (Beer.setLevel); hidden until served and while the furniture is switched off
                (main.js toggleFurniture: `beer.show(false)`, else `beer.show(beer.out)`).
  Pints()       the two summer pints on the slat table (`season:patioBeers`, their level streams in on its own) get the same
                clear glass once found (#3096): the imported 24 % near-white crystal bleached their beer to peach.
Seated at the start (a saved seat) it is served only when it was out (sitAt `now && beer.out`).
Unreal differences: the glass is a material of its own (glass_material) and the beer BP_LundenDrinks' opaque one (the
imported translucent beer of the summer glasses reads pale peach in the sun); the serving after a reload starts at the last served seat's saved pose.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asset_reuse  # noqa: E402
import hob_audio  # noqa: E402
import player_parts as pp  # noqa: E402
import river_fishing_input as inputs  # noqa: E402
from build_interaction import GRAB_MIN, visibility_pick  # noqa: E402
from river_fish import expr  # noqa: E402

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
CONTRACT_FILE = PROJECT.parents[1] / "tools/unreal-engine/lounge-beer-contract.json"
FOLDER = "/Game/Lunden/Generated/LoungeBeer"
PATH = FOLDER + "/BP_LundenLoungeBeer"
MESHES = {"glass": FOLDER + "/SM_LundenTankard", "beer": FOLDER + "/SM_LundenTankardBeer", "foam": FOLDER + "/SM_LundenTankardFoam"}
GLASS = FOLDER + "/M_LundenTankardGlass"
PINT_GLASS = FOLDER + "/M_LundenPintGlass"  # the same without the handle's opacity (the pints' UV 0 runs around the wall)
PINT_TAG, PINT_KEY = "season:patioBeers", "phys_f5fafb"  # the summer pints' actors and their imported glass (src/patio.js glassMat)
GLASS_FACING, GLASS_EDGE, GLASS_HANDLE = 0.09, 0.7, 0.32  # the wall's opacity straight on and at its edges, the handle's (*guess*, matched to the web's picture)
MATERIALS = {"glass": GLASS,
             "beer": "/Game/Lunden/Kitchen/M_LundenGlassBeer",  # (build_drinks.py: opaque, the web's 0xd99a1e)
             "foam": "/Game/Lunden/Generated/l1007-uteplats/Materials/std_fbf6ea_r90_m0"}
DRINKS, HAND, REST = "/Game/Lunden/Kitchen/BP_LundenDrinks", "/Game/Lunden/Player/BPC_LundenHand", "/Game/Lunden/Player/BPC_LundenRest"
NERF = "/Game/Lunden/Nerf/BP_LundenNerf"
VISIBILITY = "/Game/Lunden/Generated/Interaction/BFL_LundenCurtainLighting"  # an Actor graph's bHidden getter means self (build_curtains.py)
LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
TAG, STAMP = "loungebeer:3413", "Lunden.LoungeBeer"
ME = pp.class_path(PATH) + ":"
A, S, K, G = "KismetArrayLibrary:", "KismetStringLibrary:", "KismetSystemLibrary:", "GameplayStatics:"
ASSETS, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary
FUNCTIONS = ("Find", "Refill", "Serve", "Frame", "Pints")
UNSET = -2  # LastSpot before the first frame


def contract():
    return json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))


def seat_spots(C):
    """The sofa's seats as indices of measurements.json spawn.rest.spots, in the contract's order (checked by place)."""
    spots = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]["rest"]["spots"]
    rows = [(i, s) for i, s in enumerate(spots) if s["name"] == C["sofa"]]
    if len(rows) != len(C["seats"]) or any(max(abs(a - b) for a, b in zip(s["eye"]["unreal"], c["at"])) > 0.5 for (_, s), c in zip(rows, C["seats"])):
        raise RuntimeError("The lounge sofa's seats differ from lounge-beer-contract.json")
    return [i for i, _ in rows]


def save(asset, stamp):
    ASSETS.set_metadata_tag(asset, STAMP, stamp)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def current(path, stamp):
    return ASSETS.does_asset_exist(path) and ASSETS.get_metadata_tag(ASSETS.load_asset(path), STAMP) == stamp


def glass_material(path, colour, stamp, with_handle):
    """The tankard's clear glass. The web lays its 32 % near-white glass over the beer in display values; Unreal blends in
    linear light, where even the crystal glasses' 24 % turns the amber beer pale peach. So it is almost clear straight on
    and denser towards its edges (Fresnel), as glass is; the handle, with no beer behind
    it, keeps the web's 32 % (UV 0 x is 1 on it, build_mesh)."""
    if current(path, stamp):
        return ASSETS.load_asset(path)
    if ASSETS.does_asset_exist(path):
        m = ASSETS.load_asset(path)
        MEL.delete_all_material_expressions(m)
    else:
        folder, name = path.rsplit("/", 1)
        m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    m.set_editor_property("two_sided", True)
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in ((colour >> s & 255) / 255 for s in (16, 8, 0))]
    base = expr(m, u.MaterialExpressionConstant3Vector, -500, 0, constant=u.LinearColor(*lin, 1))
    rough = expr(m, u.MaterialExpressionConstant, -500, 150, r=0.05)
    rim = expr(m, u.MaterialExpressionFresnel, -700, 300, exponent=2.0, base_reflect_fraction=0.0)
    wall = expr(m, u.MaterialExpressionLinearInterpolate, -500, 300, const_a=GLASS_FACING, const_b=GLASS_EDGE)
    if not MEL.connect_material_expressions(rim, "", wall, "Alpha"):
        raise RuntimeError("Cannot wire the glass wall")
    alpha = wall
    if with_handle:
        uv = expr(m, u.MaterialExpressionTextureCoordinate, -700, 500, coordinate_index=0)
        handle = expr(m, u.MaterialExpressionComponentMask, -550, 500, r=True, g=False, b=False, a=False)
        alpha = expr(m, u.MaterialExpressionLinearInterpolate, -300, 350, const_b=GLASS_HANDLE)
        if not all(MEL.connect_material_expressions(*w) for w in ((uv, "", handle, ""), (wall, "", alpha, "A"), (handle, "", alpha, "Alpha"))):
            raise RuntimeError("Cannot wire the tankard's handle")
    for source, prop in ((base, u.MaterialProperty.MP_BASE_COLOR), (rough, u.MaterialProperty.MP_ROUGHNESS), (alpha, u.MaterialProperty.MP_OPACITY)):
        if not MEL.connect_material_property(source, "", prop):
            raise RuntimeError(f"Cannot wire {prop}")
    MEL.recompile_material(m)
    save(m, stamp)
    return m


def build_mesh(part, tris, radius, stamp):
    """A static mesh from [a, b, c, na, nb, nc] in cm (build_balloon.py build_mesh's winding)."""
    path = MESHES[part]
    if current(path, stamp):
        return ASSETS.load_asset(path)
    mat = ASSETS.load_asset(MATERIALS[part])
    if not isinstance(mat, u.MaterialInterface):
        raise RuntimeError(f"Missing {MATERIALS[part]}: import l1007 and l1007-uteplats")
    sm = asset_reuse.fresh_mesh(path)
    sm.set_editor_property("static_materials", [u.StaticMaterial(material_interface=mat, material_slot_name=u.Name(part))])
    sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    group = desc.create_polygon_group()
    desc.set_polygon_group_material_slot_name(group, u.Name(part))
    for t in tris:
        corners = []
        grip = max(math.hypot(p[0], p[1]) for p in t[:3]) > radius * 1.02  # (the handle stands out from the wall)
        for p, n in zip(t[:3], t[3:6]):
            vertex = desc.create_vertex()
            desc.set_vertex_position(vertex, u.Vector(*p))
            made = desc.create_vertex_instance(vertex)
            if hasattr(desc, "set_vertex_instance_normal"):
                desc.set_vertex_instance_normal(made, u.Vector(*n))
            desc.set_vertex_instance_uv(made, u.Vector2D(1.0 if part == "glass" and grip else 0.0, p[2] * .01))
            corners.append((made, u.Vector(*p)))
        outward = u.Vector(*[sum(n[k] for n in t[3:6]) for k in range(3)])
        (ia, pa), (ib, pb), (ic, pc) = corners
        if (pc - pa).cross(pb - pa).dot(outward) < 0:
            ib, ic = ic, ib
        desc.create_triangle(group, [ia, ib, ic])
    sm.build_from_static_mesh_descriptions([desc], False, False)
    sm.set_material(0, mat)
    save(sm, stamp)
    return sm


def valid(g, thing):
    return g.pure(K + "IsValid", Object=thing)


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def no(g, value):
    return g.op("Not_PreBool", A=value)


def rejoin(g, *pins):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in (g.exec, *pins):
        pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")


def build_functions(bp):
    drinks_cp, hand_cp, rest_cp, nerf_cp = (pp.class_path(p) for p in (DRINKS, HAND, REST, NERF))

    def drink(g, name):
        return g.get(name, drinks_cp, g.get("Drinks"))

    def slot(g, name):
        return g.item(drink(g, name), g.get("Slot"))

    def hand(g, name):
        return g.get(name, hand_cp, g.get("Hand"))

    def put(g, name, value):
        g.run(A + "Array_Set", TargetArray=drink(g, name), Index=g.get("Slot"), Item=value, bSizeToFit=False)

    def held(g):
        return g.op("EqualEqual_IntInt", A=hand(g, "Held"), B=g.get("HandIndex"))

    def at_home(g):
        """Standing where the hand's row has its home (Holdable: not held and not `placed`)."""
        return both(g, no(g, held(g)), g.op("LessEqual_DoubleDouble", A=g.op(
            "Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=g.get("Glass")),
            V2=g.item(hand(g, "HomeLocation"), g.get("HandIndex"))), B=1.0))

    # Find(): sets Ready when the drinks, the hand and the rest are there and know the tankard
    g, _ = pp.function(bp, "Find")
    g.set("Ready", False)
    known = g.branch(no(g, valid(g, g.get("Drinks"))))
    found = g.pure(G + "GetActorOfClass", ActorClass=drinks_cp)
    none = g.branch(valid(g, found))
    g.set("Drinks", g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, drinks_cp)))
    rejoin(g, known, none)
    known = g.branch(g.op("BooleanOR", A=no(g, valid(g, g.get("Hand"))), B=no(g, valid(g, g.get("Rest")))))
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    raw = g.pure("Actor:GetComponentByClass", target=who, ComponentClass=hand_cp)
    g.branch(valid(g, raw))
    g.set("Hand", pp.cast_component(g, raw, HAND))
    raw = g.pure("Actor:GetComponentByClass", target=inputs.pawn(g), ComponentClass=rest_cp)
    g.branch(valid(g, raw))
    g.set("Rest", pp.cast_component(g, raw, REST))
    rejoin(g, known)
    g.branch(both(g, valid(g, g.get("Drinks")), hand(g, "HomeReady")))
    g.set("HandIndex", g.pure(A + "Array_Find", TargetArray=hand(g, "ItemTags"), ItemToFind=g.get("Id")))
    g.set("Slot", g.pure(A + "Array_Find", TargetArray=drink(g, "BeerTags"), ItemToFind=g.get("CarryTag")))
    g.branch(both(g, g.op("GreaterEqual_IntInt", A=g.get("HandIndex"), B=0), g.op("GreaterEqual_IntInt", A=g.get("Slot"), B=0),
                  g.op("Less_IntInt", A=g.get("Slot"), B=g.pure(A + "Array_Length", TargetArray=drink(g, "Beers")))))
    known = g.branch(no(g, valid(g, slot(g, "Beers"))))
    put(g, "Beers", g.get("Glass"))
    put(g, "BeerBoxes", g.get("Pick"))
    rejoin(g, known)
    g.branch(drink(g, "Loaded"))
    g.set("Ready", True)

    # Refill(): Beer.newServing and setLevel(1)
    g, _ = pp.function(bp, "Refill")
    put(g, "BeerMl", slot(g, "BeerFull"))
    put(g, "BeerDrunk", 0.0)
    g.set("Refills", g.op("Add_IntInt", A=g.get("Refills"), B=1))
    g.run(drinks_cp + ":SaveDrinks", target=g.get("Drinks"))

    # Serve(Seat): Beer.serve(spot)
    g, p = pp.function(bp, "Serve", [("Seat", pp.INT)])
    g.set("WasHome", at_home(g))
    g.set("WasAway", slot(g, "BeerAway"))
    for name, value in (("HomeLocation", g.item(g.get("SeatLocation"), p["Seat"])), ("HomeRotation", g.item(g.get("SeatRotation"), p["Seat"])),
                        ("HomeKnown", True)):
        g.run(A + "Array_Set", TargetArray=hand(g, name), Index=g.get("HandIndex"), Item=value, bSizeToFit=False)
    # shot to pieces (#263): a new one at once, not after BREAK.back
    nerf = g.pure(G + "GetActorOfClass", ActorClass=nerf_cp)
    absent = g.branch(valid(g, nerf))
    typed = g.cast(nerf, ["CastToActor"], u.Actor.static_class(), u.load_class(None, nerf_cp))
    at = g.pure(A + "Array_Find", TargetArray=g.get("ThingTags", nerf_cp, typed), ItemToFind=g.get("CarryTag"))
    whole = g.branch(g.op("GreaterEqual_IntInt", A=at, B=0))
    unbroken = g.branch(g.op("Greater_DoubleDouble", A=g.item(g.get("ThingBackAt", nerf_cp, typed), at), B=0.0))
    g.run(A + "Array_Set", TargetArray=g.get("ThingBackAt", nerf_cp, typed), Index=at, Item=-1.0, bSizeToFit=False)
    g.set("LastShown", False)
    g.set("WasHome", True)
    rejoin(g, absent, whole, unbroken)
    put(g, "BeerAway", False)
    # in the hand or put down: it stays there (`if (this.held || this.placed)`)
    g.branch(g.op("BooleanOR", A=g.get("WasHome"), B=g.get("WasAway")))
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.get("Glass"), NewLocation=g.item(g.get("SeatLocation"), p["Seat"]),
          NewRotation=g.item(g.get("SeatRotation"), p["Seat"]), bSweep=False, bTeleport=True)
    g.run(ME + "Refill")
    g.set("Serves", g.op("Add_IntInt", A=g.get("Serves"), B=1))
    g.branch(g.get("WasAway"))  # (`if (!this.out) sfx.click`)
    g.run(G + "PlaySoundAtLocation", Sound=g.get("ClickSound"), Location=g.pure("Actor:K2_GetActorLocation", target=g.get("Glass")))

    # Pints(): the summer pints' clear glass; tried every frame until their level is in (PintsDone)
    g, _ = pp.function(bp, "Pints")
    g.branch(no(g, g.get("PintsDone")))
    part, _, _ = g.loop(g.pure(G + "GetAllActorsWithTag", Tag=PINT_TAG, result="OutActors"))
    g.set("PintPart", part)
    raw = g.pure("Actor:GetComponentByClass", target=g.get("PintPart"), ComponentClass=u.StaticMeshComponent.static_class())
    g.branch(valid(g, raw))
    mesh = g.cast(raw, ["CastToStaticMeshComponent"], u.StaticMeshComponent.static_class())
    g.set("PintMesh", mesh)
    name = g.pure(K + "GetObjectName", Object=g.pure("PrimitiveComponent:GetMaterial", target=g.get("PintMesh"), ElementIndex=0))
    g.branch(g.pure(S + "Contains", SearchIn=name, Substring=PINT_KEY))
    g.run("PrimitiveComponent:SetMaterial", target=g.get("PintMesh"), ElementIndex=0, Material=g.get("PintGlass"))
    g.set("PintsDone", True)

    # Frame()
    g, _ = pp.function(bp, "Frame")
    g.run(ME + "Pints")
    g.run(ME + "Find")
    g.branch(g.get("Ready"))
    spot = g.get("Spot", rest_cp, g.get("Rest"))
    same = g.branch(g.op("NotEqual_IntInt", A=spot, B=g.get("LastSpot")))
    g.set("First", g.op("EqualEqual_IntInt", A=g.get("LastSpot"), B=UNSET))
    g.set("LastSpot", g.get("Spot", rest_cp, g.get("Rest")))
    g.set("Seat", g.pure(A + "Array_Find", TargetArray=g.get("SeatSpots"), ItemToFind=g.get("LastSpot")))
    other = g.branch(both(g, g.op("GreaterEqual_IntInt", A=g.get("Seat"), B=0),
                          no(g, both(g, g.get("First"), slot(g, "BeerAway")))))
    g.run(ME + "Serve", Seat=g.get("Seat"))
    rejoin(g, same, other)
    # back on the table: a fresh one (Beer.goHome)
    full = g.branch(both(g, no(g, slot(g, "BeerAway")), at_home(g), g.op(
        "Less_DoubleDouble", A=slot(g, "BeerMl"), B=g.op("Multiply_DoubleDouble", A=slot(g, "BeerFull"), B=0.99))))
    g.run(ME + "Refill")
    rejoin(g, full)
    # the level (Beer.setLevel): the beer is one unit high, scaled; the foam on top; both gone when empty
    g.set("Level", g.op("Divide_DoubleDouble", A=slot(g, "BeerMl"), B=g.op("FMax", A=slot(g, "BeerFull"), B=1.0)))
    high = g.op("FMax", A=0.1, B=g.op("Multiply_DoubleDouble", A=g.get("FullHeight"), B=g.get("Level")))
    base = g.get("Bottom")
    g.run("Actor:SetActorRelativeScale3D", target=g.get("Beer"), NewRelativeScale=g.op("MakeVector", X=1.0, Y=1.0, Z=g.op(
        "Divide_DoubleDouble", A=high, B=100.0)))
    g.run("Actor:K2_SetActorRelativeLocation", target=g.get("Beer"), bSweep=False, bTeleport=True, NewRelativeLocation=g.op(
        "MakeVector", X=0.0, Y=0.0, Z=g.op("Add_DoubleDouble", A=base, B=g.op("Multiply_DoubleDouble", A=high, B=0.5))))
    g.run("Actor:K2_SetActorRelativeLocation", target=g.get("Foam"), bSweep=False, bTeleport=True, NewRelativeLocation=g.op(
        "MakeVector", X=0.0, Y=0.0, Z=g.op("Add_DoubleDouble", A=g.op("Add_DoubleDouble", A=base, B=high), B=g.get("FoamLift"))))
    # out and with the furniture shown; the grab box only when that changes (the hand turns it off while held)
    pc = g.pure(G + "GetPlayerController", PlayerIndex=0)
    g.set("Shown", both(g, no(g, slot(g, "BeerAway")), no(g, g.pure("Actor:ActorHasTag", target=pc, Tag="lunden:furniture-off"))))
    kept = g.branch(g.op("NotEqual_BoolBool", A=g.get("Shown"), B=g.get("LastShown")))
    g.set("LastShown", g.get("Shown"))
    g.run("Actor:SetActorHiddenInGame", target=g.get("Glass"), bNewHidden=no(g, g.get("Shown")))
    g.run("Actor:SetActorEnableCollision", target=g.get("Pick"), bNewActorEnableCollision=both(g, g.get("Shown"), no(g, held(g))))
    rejoin(g, kept)
    # (a broken or pocketed tankard's glass is hidden by others: its beer follows the glass)
    gone = g.op("BooleanOR", A=no(g, g.pure(pp.class_path(VISIBILITY) + ":IsLampVisible", result="Visible", Lamp=g.get("Glass"))),
                B=g.op("LessEqual_DoubleDouble", A=g.get("Level"), B=0.01))
    g.set("Dry", gone)
    for part in ("Beer", "Foam"):
        g.run("Actor:SetActorHiddenInGame", target=g.get(part), bNewHidden=g.get("Dry"))


def build_blueprint(stamp):
    if current(PATH, stamp):
        return ASSETS.load_asset(PATH).generated_class()
    if ASSETS.does_asset_exist(PATH):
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
    ref = pp.BP.get_object_reference_type
    actor = ref(u.Actor.static_class())
    values = {"Glass": actor, "Beer": actor, "Foam": actor, "Pick": actor, "Id": pp.NAME, "CarryTag": pp.NAME, "SeatSpots": pp.array(pp.INT),
              "SeatLocation": pp.array(pp.VEC), "SeatRotation": pp.array(pp.ROT), "FullHeight": pp.REAL, "Bottom": pp.REAL,
              "FoamLift": pp.REAL, "PintGlass": ref(u.MaterialInterface.static_class()), "ClickSound": ref(u.SoundBase.static_class()), "LastSpot": pp.INT}
    state = {"Ready": pp.BOOL, "HandIndex": pp.INT, "Slot": pp.INT, "Seat": pp.INT, "First": pp.BOOL, "WasHome": pp.BOOL, "WasAway": pp.BOOL,
             "Level": pp.REAL, "Shown": pp.BOOL, "LastShown": pp.BOOL, "Dry": pp.BOOL, "PintsDone": pp.BOOL, "PintPart": actor, "PintMesh": ref(u.StaticMeshComponent.static_class()), "Serves": pp.INT, "Refills": pp.INT,
             "Drinks": ref(u.load_class(None, pp.class_path(DRINKS))), "Hand": ref(u.load_class(None, pp.class_path(HAND))),
             "Rest": ref(u.load_class(None, pp.class_path(REST)))}
    pp.variables(bp, {**values, **state})
    for name in values:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    pp.BP.compile_blueprint(bp)
    build_functions(bp)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    g.run(ME + "Frame")
    pp.compiled(bp)
    save(bp, stamp)
    return bp.generated_class()


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


def place(actors, cls, C, meshes, seats, digest):
    first = C["seats"][0]["home"]
    where, turn = u.Vector(*first["location"]), rotator(first["axes"])
    made = {}
    for part, mesh in meshes.items():
        a = actors.spawn_actor_from_class(u.StaticMeshActor, where, turn)
        c = a.static_mesh_component
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_static_mesh(mesh)
        c.set_collision_profile_name("NoCollision")
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        c.set_cast_shadow(part == "beer")  # (clear glass casts none)
        a.set_actor_label(f"Loungeöl {part}")
        a.tags = [u.Name(TAG), u.Name("loungebeer:" + part)]
        a.set_actor_hidden_in_game(True)
        made[part] = a
    for part in ("beer", "foam"):
        made[part].attach_to_actor(made["glass"], u.Name("None"), u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
    carry = C["carry"]
    centre = u.MathLibrary.transform_location(made["glass"].get_actor_transform(), u.Vector(*carry["grab"]["centre"]))
    pick = visibility_pick(actors, made["glass"], "Loungeöl grab", "carry:" + carry["id"], (centre.x, centre.y, centre.z),
                           [max(h, GRAB_MIN) for h in carry["grab"]["half"]], turn)
    pick.tags = [*pick.tags, u.Name(TAG)]
    pick.set_actor_enable_collision(False)  # (not served yet)
    controller = actors.spawn_actor_from_class(cls, where)
    controller.set_actor_label("Loungeöl (styrning)")
    controller.tags = [u.Name(TAG), u.Name("loungebeer:controller"), u.Name(digest)]
    top = C["levels"][0]
    bottom = top["beerZ"] - top["height"] / 2
    for name, value in {"Glass": made["glass"], "Beer": made["beer"], "Foam": made["foam"], "Pick": pick, "Id": u.Name(carry["id"]),
                        "CarryTag": u.Name("carry:" + carry["id"]), "SeatSpots": seats,
                        "SeatLocation": [u.Vector(*s["home"]["location"]) for s in C["seats"]],
                        "SeatRotation": [rotator(s["home"]["axes"]) for s in C["seats"]], "FullHeight": top["height"], "Bottom": bottom,
                        "FoamLift": top["foamZ"] - bottom - top["height"], "PintGlass": ASSETS.load_asset(PINT_GLASS), "ClickSound": hob_audio.build(PROJECT)["Click"], "LastSpot": UNSET}.items():
        controller.set_editor_property(name, value)


def build(check=False):
    C = contract()
    seats = seat_spots(C)
    source = Path(__file__).read_bytes().replace(b"\r\n", b"\n")
    stamp = hashlib.sha256(source + json.dumps([C, seats], sort_keys=True).encode()).hexdigest()
    look = hashlib.sha256(json.dumps([C["parts"], MATERIALS, C["colours"], GLASS_FACING, GLASS_EDGE, GLASS_HANDLE], sort_keys=True).encode() + b"look-4").hexdigest()
    for path in (DRINKS, HAND, REST, NERF, VISIBILITY):
        if not u.load_class(None, pp.class_path(path)):
            raise RuntimeError(f"{path} is required for the lounge beer")
    if check and not (current(PATH, stamp) and all(current(p, look) for p in (GLASS, PINT_GLASS, *MESHES.values()))):
        raise RuntimeError("BP_LundenLoungeBeer is missing or stale: run build_lounge_beer.py")
    if not check:
        glass_material(GLASS, C["colours"]["glass"], look, True)
        glass_material(PINT_GLASS, C["colours"]["glass"], look, False)
    meshes = {part: build_mesh(part, C["parts"][part], C["beer"]["radius"], look) for part in MESHES}
    cls = build_blueprint(stamp)
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the L1007 interaction level (build_interaction.py) before the lounge beer")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    present = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    owners = [a for a in present if a.actor_has_tag("loungebeer:controller")]
    exact = len(present) == 5 and len(owners) == 1 and owners[0].actor_has_tag(stamp) and owners[0].get_class() == cls
    if not exact:
        if check:
            raise RuntimeError("Level_l1007_interaction must hold the current lounge beer: run build_lounge_beer.py")
        for a in present:
            if not actors.destroy_actor(a):
                raise RuntimeError("Could not replace the old lounge beer")
        place(actors, cls, C, meshes, seats, stamp)
        if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
            raise RuntimeError("Could not save the lounge beer")
    u.log(f"LUNDEN_LOUNGE_BEER_OK seats={seats} check={check}")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
