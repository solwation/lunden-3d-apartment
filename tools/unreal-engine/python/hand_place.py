"""#2623: where BPC_LundenHand puts its thing down outdoors, the turn in steps (R, the pad's RB) and the ghost of the thing.

The web (src/main.js) puts a held thing on a table top first, then on the flat's floor indoors (floorSpot) or, outdoors, on
the opaque support the view ray meets (src/groundplacement.js GroundPlacement.spot): within reach, not steeper than
WALK.maxSlope, inside WALK's box, dry, with no wall between and on ground one can walk on, snapped to LIFE.place.floorGrid
and checked again straight down. `placeYaw` turns it with the view in LIFE.place.turn steps plus one step per R
(`turnPlacement`), and a see-through copy of the thing stands where it will land (`showItemGhost`).

Unreal: OutdoorSpot() follows GroundPlacement with the player's traces. Look()'s simple trace gives the support (what a
character can stand on: the ground's derived collision, roofs, patios); a complex trace from the eye must meet nothing
visible more than `tolerance` above it (a bench or a fence in front); it must be dry (main.js `dry`, from the export's
river samples: the water surface has no collision, #2280, so a trace meets the river bed under it); the support may be no higher than the character's step above the feet
(the web's groundAt); the snapped point is traced down again, both ways. PlaceSpot() puts FindSpot's top first, then the
floor indoors or OutdoorSpot outdoors (BPC_LundenStepSurface FeetInfo), and gives the pose the thing goes down with:
RestRotation turned by the view's step less PlaceTurn steps (Unreal's yaw turns the other way round from three's).
UpdatePlacement() (every tick) does that while something is held and counts R / RB presses while the spot is valid;
the turn starts again at 0 for each new thing. PoseGhost() shows the held thing's mesh components with
M_LundenPlaceGhost (white, unlit, src/main.js ghostMat's opacity 0.35) at that pose. Not run on its own: build_hand.py
calls it.
"""
import unreal as u

import asset_reuse
import player_parts as pp
import river_material

GHOST_MATERIAL = "/Game/Lunden/Player/Hand/M_LundenPlaceGhost"
GHOST_OPACITY = 0.35   # src/main.js ghostMat
OUTLINE_OPACITY = 0.85 # src/config.js LIFE.place.outlineOpacity (src/main.js ghostOutlineMat, #2865)
OUTLINE_EXPONENT = 3.0 # the rim's falloff from the silhouette inwards (*guess*: a few pixels wide on the remote at 1 m)
GHOST_PARTS = 32       # mesh components of one held thing shown as the ghost (the TV remote has more than 8: body, buttons)
GHOST_SLOTS = 4        # material slots per component given the ghost material
TURN_KEYS = ("R", "Gamepad_RightShoulder")  # src/main.js KeyR; RB is free in build_gamepad.py's scheme (#2334, #2816)
WALK_ROOF_UP = 1e-5    # src/groundplacement.js valid: on a walkable roof only a face turned upwards at all is refused (#2865)
REACH_SLACK = 5.0      # cm past the first hit an indoor spot may lie (build_hand.py's rule before #2623)
STEP = "/Game/Lunden/Player/BPC_LundenStepSurface"
FUNCTIONS = ("IsWet", "OnRoof", "OutdoorSpot", "DeskCupClear", "LoftSpot", "PlaceSpot", "UpdatePlacement", "HomeGhost", "MakeGhost", "PoseGhost")
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
SCENE = pp.BP.get_object_reference_type(u.SceneComponent.static_class())
PART = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
MATERIAL = pp.BP.get_object_reference_type(u.MaterialInterface.static_class())
VARIABLES = {"MinUp": pp.REAL, "Tolerance": pp.REAL, "WalkMin": pp.VEC, "WalkMax": pp.VEC, "HitPoint": pp.VEC, "HitNormal": pp.VEC,
             "HitBlocked": pp.BOOL, "Outdoors": pp.BOOL, "Support": pp.VEC, "PlaceIgnore": pp.array(ACTOR), "PlaceValid": pp.BOOL,
             "PlaceLocation": pp.VEC, "PlaceRotation": pp.ROT, "PlaceTurn": pp.INT, "TurnItem": pp.INT, "GhostRoot": SCENE,
             "GhostParts": pp.array(PART), "GhostShow": pp.array(pp.BOOL), "GhostItem": pp.INT, "GhostOn": pp.BOOL,
             "GhostMaterial": MATERIAL, "RugYaw": pp.array(pp.REAL), "River": pp.array(pp.VEC),
             "RiverHalf": pp.array(pp.REAL), "RiverMin": pp.VEC, "RiverMax": pp.VEC, "WaterClearance": pp.REAL,
             "GhostSources": pp.array(PART), "GhostActors": pp.array(ACTOR),
             # #2865: the walkable roofs' boxes (spawn.roofs) and the ghost at the thing's home or store slot
             "RoofMin": pp.array(pp.VEC), "RoofMax": pp.array(pp.VEC), "GhostHome": pp.BOOL, "GhostLocation": pp.VEC,
             "GhostRotation": pp.ROT, "DeskCupIndices": pp.array(pp.INT)}
# #3452: each bunk publishes its own unsnapped local top. The first pair
# bounds the desk including the PC, followed by its actual free strips.
for suffix in ("A", "B"):
    VARIABLES.update({"DeskRoot" + suffix: ACTOR, "DeskLow" + suffix: pp.array(pp.VEC), "DeskHigh" + suffix: pp.array(pp.VEC)})


def ghost_material():
    """M_LundenPlaceGhost: translucent, unlit white at the web's opacity, shown at the game's locked exposure."""
    assets, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    m = asset_reuse.fresh_material(GHOST_MATERIAL)  # #3161: emptied in place, BPC_LundenHand keeps its reference
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    k = river_material.display_gain()
    white = mel.create_material_expression(m, u.MaterialExpressionConstant3Vector, -400, 0)
    white.set_editor_property("constant", u.LinearColor(k, k, k, 1))
    # #2865: the web draws the ghost's edges as lines at LIFE.place.outlineOpacity over the 0.35 body; a translucent
    # material has no edges, so the opacity rises towards the silhouette (a Fresnel rim) instead
    body = mel.create_material_expression(m, u.MaterialExpressionConstant, -700, 200)
    body.set_editor_property("r", GHOST_OPACITY)
    edge = mel.create_material_expression(m, u.MaterialExpressionConstant, -700, 300)
    edge.set_editor_property("r", OUTLINE_OPACITY)
    rim = mel.create_material_expression(m, u.MaterialExpressionFresnel, -700, 400)
    rim.set_editor_property("exponent", OUTLINE_EXPONENT)
    rim.set_editor_property("base_reflect_fraction", 0.0)
    alpha = mel.create_material_expression(m, u.MaterialExpressionLinearInterpolate, -400, 200)
    if not (mel.connect_material_expressions(body, "", alpha, "A") and mel.connect_material_expressions(edge, "", alpha, "B")
            and mel.connect_material_expressions(rim, "", alpha, "Alpha")
            and mel.connect_material_property(white, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
            and mel.connect_material_property(alpha, "", u.MaterialProperty.MP_OPACITY)):
        raise RuntimeError("Could not wire " + GHOST_MATERIAL)
    mel.recompile_material(m)
    if not assets.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + GHOST_MATERIAL)
    return m


def loaded():
    if not u.EditorAssetLibrary.does_asset_exist(GHOST_MATERIAL):
        raise RuntimeError("Missing " + GHOST_MATERIAL + " (run build_hand.py)")
    return u.EditorAssetLibrary.load_asset(GHOST_MATERIAL)


def defaults(d, carry, material):
    d.set_editor_property("DeskCupIndices", [i for i, item in enumerate(carry["items"]) if item["id"] in carry.get("deskCups", ())])
    o = carry["outdoor"]
    for name, v in {"MinUp": float(o["minUp"]), "Tolerance": float(o["tolerance"]), "WalkMin": u.Vector(*o["walk"]["min"]["unreal"]),
                    "WalkMax": u.Vector(*o["walk"]["max"]["unreal"]), "PlaceTurn": 0, "TurnItem": -1, "GhostItem": -2,
                    "GhostShow": [False] * GHOST_PARTS, "GhostMaterial": material,
                    "RugYaw": [float(r["yaw"]) for r in carry["rugs"]], "WaterClearance": float(o["waterClearance"]),
                    "River": [u.Vector(*p[:3]) for p in o["river"]], "RiverHalf": [float(p[3]) for p in o["river"]],
                    "RiverMin": u.Vector(*(min(p[k] - (p[3] if k < 2 else 0) for p in o["river"]) for k in range(3))),
                    "RiverMax": u.Vector(*(max(p[k] + (p[3] if k < 2 else 0) for p in o["river"]) for k in range(3))),
                    "RoofMin": [u.Vector(*r[0]) for r in o.get("roofs", [])], "RoofMax": [u.Vector(*r[1]) for r in o.get("roofs", [])],
                    "GhostHome": False}.items():
        d.set_editor_property(name, v)


def split(g, vector):
    node = g.call("KismetMathLibrary:BreakVector")
    pp.feed(node, "InVec", vector)
    return [pp.out(node, k) for k in "XYZ"]


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def inside(g, value, low, high):
    return g.op("InRange_FloatFloat", Value=value, Min=low, Max=high, InclusiveMin=True, InclusiveMax=True)


def join(g, *others):
    """Continue the chain and every other exec pin in `others` into one Sequence."""
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_0")
    for other in others:
        pp.link(other, pp.inp(node, "execute"))


def merge(g, pins, y):
    """A new chain on row `y` that starts with a Sequence entered from every exec pin in `pins`."""
    node = g.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), [])
    if not node:
        raise RuntimeError("No Sequence node")
    pp.BP.set_node_pos(node, u.IntPoint(g.x, y))
    for pin in pins:
        pp.link(pin, pp.inp(node, "execute"))
    return g.fork(pp.out(node, "then_0"), y)


def trace(g, start, end, complex_):
    t = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=start, End=end, TraceChannel="TraceTypeQuery1",
                  bTraceComplex=complex_, ActorsToIgnore=g.get("PlaceIgnore"), DrawDebugType="None", bIgnoreSelf=True)
    hit = g.call("GameplayStatics:BreakHitResult")
    pp.link(pp.out(t, "OutHit"), pp.inp(hit, "Hit"))
    return pp.out(t, "ReturnValue"), hit


def look_extra(g, trace_node, hit):
    """build_hand.py Look(): keep the support point, its normal and whether anything was hit (#2623)."""
    g.set("HitBlocked", pp.out(trace_node, "ReturnValue"))
    g.set("HitPoint", pp.out(hit, "ImpactPoint"))
    g.set("HitNormal", pp.out(hit, "ImpactNormal"))


def desk_spot(bp, me):
    """src/loftbed.js fitsDesk. Test a rotated cup and its handle on one and the same rectangle."""
    g, p = pp.function(bp, "DeskCupClear", [("Point", pp.VEC)], [("Free", pp.BOOL)])
    i, _, done = g.loop(g.get("DeskCupIndices"))
    g.branch(both(g, g.op("NotEqual_IntInt", A=i, B=g.get("Held")),
                  g.op("Not_PreBool", A=g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("SlotItems"), ItemToFind=i))))
    thing = g.pure(me + ":TopThing", result="Thing", Index=i)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=thing))
    distance = g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=thing), V2=p["Point"])
    g.branch(g.op("Less_DoubleDouble", A=distance, B=8.0))
    g.ret(Free=False)
    g.fork(done, 600).ret(Free=True)

    g, p = pp.function(bp, "LoftSpot", [("Piece", ACTOR), ("Low", pp.array(pp.VEC)), ("High", pp.array(pp.VEC))])
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=p["Piece"]))
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=p["Low"]), B=0))
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.op("Not_PreBool", A=g.pure("Actor:ActorHasTag", pc, Tag="lunden:furniture-off")))
    frame = g.pure("Actor:GetTransform", target=p["Piece"])
    dz = split(g, g.get("Ahead"))[2]
    g.branch(g.op("Less_DoubleDouble", A=dz, B=-0.001))
    z = split(g, g.op("TransformLocation", T=frame, Location=g.item(p["Low"], 0)))[2]
    g.set("Along", g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=z, B=split(g, g.get("Eye"))[2]), B=dz))
    along = g.get("Along")
    g.branch(inside(g, along, 0, g.get("Reach")))
    g.branch(g.op("BooleanOR", A=g.op("Less_DoubleDouble", A=g.get("SpotDistance"), B=0),
                  B=g.op("Less_DoubleDouble", A=along, B=g.get("SpotDistance"))))
    point = g.op("Add_VectorVector", A=g.get("Eye"), B=g.op("Multiply_VectorFloat", A=g.get("Ahead"), B=along))

    def fits(index, at, margin):
        x, y, _ = split(g, g.op("InverseTransformLocation", T=frame, Location=at))
        low, high = (split(g, g.item(p[k], index)) for k in ("Low", "High"))
        return both(g, *(inside(g, v, g.op("Add_DoubleDouble", A=low[j], B=margin),
                                g.op("Subtract_DoubleDouble", A=high[j], B=margin)) for j, v in enumerate((x, y))))

    # A hit inside the desk overrides the floor even where the computer
    # or the rim blocks placement. Never snap from one strip to another.
    g.branch(fits(0, point, 0.0))
    g.set("PlaceValid", False)
    g.set("SpotDistance", along)
    g.set("SpotTop", -1)
    g.branch(g.op("LessEqual_DoubleDouble", A=along, B=g.op("Add_DoubleDouble", A=g.get("HitDistance"), B=REACH_SLACK)))
    g.branch(g.op("Not_PreBool", A=g.item(g.get("ItemSoft"), g.get("Held"))))
    cup = g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("DeskCupIndices"), ItemToFind=g.get("Held"))
    other = g.branch(cup)
    g.branch(g.pure(me + ":DeskCupClear", result="Free", Point=point))
    join(g, other)
    _, i, _ = g.loop(p["Low"])
    g.branch(g.op("Greater_IntInt", A=i, B=0))
    g.branch(fits(i, point, g.op("SelectFloat", A=4.0, B=g.get("Margin"), bPickA=cup)))
    # Rotate the local offset directly. UE 5.8 drops literal VectorFloat factors (#3208).
    handle = g.op("GreaterGreater_VectorRotator", A="6.8,0,0", B=g.get("PlaceRotation"))
    g.branch(g.op("BooleanOR", A=g.op("Not_PreBool", A=cup), B=fits(i, g.op("Add_VectorVector", A=point, B=handle), 0.7)))
    g.set("Spot", point)
    g.set("PlaceValid", True)


def build(bp, me, camera, veto=None, stack=None):
    """`veto`: the name of a hand function returning Veto (bool) that hides the ghost while true (#3220: tv_hand.py). `stack`: gift_stack.py
    when Santa's parcels are in the game (#3097)."""
    # IsWet(Point) -> Wet: main.js `dry` negated: within half the river's width of a sample and not WaterClearance above
    # its water (the water surface has no collision, so a trace meets the river bed under it)
    g, p = pp.function(bp, "IsWet", [("Point", pp.VEC)], [("Wet", pp.BOOL)])
    px, py, pz = split(g, p["Point"])
    lx, ly, _ = split(g, g.get("RiverMin"))
    hx, hy, hz = split(g, g.get("RiverMax"))
    g.fork(g.branch(both(g, inside(g, px, lx, hx), inside(g, py, ly, hy),
                         g.op("LessEqual_DoubleDouble", A=pz, B=g.op("Add_DoubleDouble", A=hz, B=g.get("WaterClearance"))))), 300).ret(Wet=False)
    sample, index, done = g.loop(g.get("River"))
    sx, sy, sz = split(g, sample)
    near = g.op("Less_DoubleDouble", A=g.op("VSizeXY", A=g.op("Subtract_VectorVector", A=p["Point"], B=sample)),
                B=g.item(g.get("RiverHalf"), index))
    g.branch(both(g, near, g.op("LessEqual_DoubleDouble", A=pz, B=g.op("Add_DoubleDouble", A=sz, B=g.get("WaterClearance")))))
    g.ret(Wet=True)
    g.fork(done, 500).ret(Wet=False)

    # OnRoof(Point) -> Up: the least upward normal a support at Point needs. GroundPlacement.valid's `walkRoof`: on a
    # walkable roof (within `tolerance` of its surface) any upward face will do, else MinUp (WALK.maxSlope). Unreal knows
    # a roof as its exported box (spawn.roofs: the plan box and the height range its surface spans), widened by Tolerance.
    g, p = pp.function(bp, "OnRoof", [("Point", pp.VEC)], [("Up", pp.REAL)], pure=True)
    px, py, pz = split(g, p["Point"])
    low, k, done = g.loop(g.get("RoofMin"))
    lx, ly, lz = split(g, low)
    hx, hy, hz = split(g, g.item(g.get("RoofMax"), k))
    tol = g.get("Tolerance")
    g.branch(both(g, inside(g, px, lx, hx), inside(g, py, ly, hy),
                  inside(g, pz, g.op("Subtract_DoubleDouble", A=lz, B=tol), g.op("Add_DoubleDouble", A=hz, B=tol))))
    g.ret(Up=WALK_ROOF_UP)
    g.fork(done, 500).ret(Up=g.get("MinUp"))

    def up_at(point):
        return g.pure(me + ":OnRoof", result="Up", Point=point)

    # OutdoorSpot() -> Outdoor (the player stands outdoors), Found (Spot / SpotDistance set)
    g, _ = pp.function(bp, "OutdoorSpot", [], [("Outdoor", pp.BOOL), ("Found", pp.BOOL)])
    who = pp.owner_character(g)
    step = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=who, ComponentClass=pp.class_path(STEP)), STEP)
    info = g.node_of(pp.class_path(STEP) + ":FeetInfo", target=step)
    g.set("Outdoors", pp.out(info, "Outdoor"))
    movement = g.get("CharacterMovement", "/Script/Engine.Character", target=who)
    rows = iter(range(400, 4000, 200))

    def nope(exec_pin):
        g.fork(exec_pin, next(rows)).ret(Outdoor=g.get("Outdoors"), Found=False)
    # (pl.unit / inCore / flying / fall / !outdoors: no spot)
    nope(g.branch(both(g, g.get("Outdoors"), g.pure("NavMovementComponent:IsMovingOnGround", target=movement))))
    _, _, az = split(g, g.get("Ahead"))
    hx, hy, hz = split(g, g.get("HitPoint"))
    _, _, nz = split(g, g.get("HitNormal"))
    wx0, wy0, _ = split(g, g.get("WalkMin"))
    wx1, wy1, _ = split(g, g.get("WalkMax"))
    _, _, feet = split(g, g.pure("Actor:K2_GetActorLocation", target=who))
    half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", target=g.get("CapsuleComponent", "/Script/Engine.Character", target=who))
    top = g.op("Add_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=feet, B=half),
               B=g.get("MaxStepHeight", "/Script/Engine.CharacterMovementComponent", target=movement))
    nope(g.branch(both(g, g.get("HitBlocked"), g.op("Less_DoubleDouble", A=az, B=-0.001),
                       g.op("Less_DoubleDouble", A=g.get("HitDistance"), B=g.get("Reach")),
                       g.op("GreaterEqual_DoubleDouble", A=nz, B=up_at(g.get("HitPoint"))),
                       inside(g, hx, wx0, wx1), inside(g, hy, wy0, wy1), g.op("LessEqual_DoubleDouble", A=hz, B=top))))
    g.set("Support", g.get("HitPoint"))
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("PlaceIgnore"))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("PlaceIgnore"), NewItem=g.get("HeldActor"))
    # nothing visible (water, a bench, a fence) more than the tolerance above the support along the view
    _, _, sz = split(g, g.get("Support"))
    end = g.op("Add_VectorVector", A=g.get("Support"), B=g.op("Multiply_VectorFloat", A=g.get("Ahead"), B=g.get("Tolerance")))
    seen, hit = trace(g, g.get("Eye"), end, True)
    _, _, vz = split(g, pp.out(hit, "ImpactPoint"))
    above = g.op("Subtract_DoubleDouble", A=g.op("SelectFloat", A=vz, B=sz, bPickA=seen), B=sz)
    nope(g.branch(g.op("LessEqual_DoubleDouble", A=above, B=g.get("Tolerance"))))
    # the grid point, its support checked again straight down (simple: one can stand there; complex: what is seen there)

    def snapped(value):
        grid = g.get("FloorGrid")
        return g.op("Multiply_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.op("Round", A=g.op("Divide_DoubleDouble", A=value, B=grid))), B=grid)
    sx, sy = snapped(hx), snapped(hy)
    g.set("Spot", g.op("MakeVector", X=sx, Y=sy, Z=sz))
    px, py, _ = split(g, g.get("Spot"))
    high = g.op("MakeVector", X=px, Y=py, Z=g.op("Add_DoubleDouble", A=sz, B=g.get("Tolerance")))
    low = g.op("MakeVector", X=px, Y=py, Z=g.op("Subtract_DoubleDouble", A=sz, B=g.get("Tolerance")))
    stand, ground = trace(g, high, low, False)
    _, _, gnz = split(g, pp.out(ground, "ImpactNormal"))
    nope(g.branch(both(g, stand, g.op("GreaterEqual_DoubleDouble", A=gnz, B=up_at(g.get("Spot"))))))
    _, _, gz = split(g, pp.out(ground, "ImpactPoint"))
    shown, surface = trace(g, high, low, True)
    _, _, cz = split(g, pp.out(surface, "ImpactPoint"))
    _, _, cnz = split(g, pp.out(surface, "ImpactNormal"))
    nope(g.branch(both(g, shown, g.op("GreaterEqual_DoubleDouble", A=cnz, B=up_at(g.get("Spot"))),
                       g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=g.op("Subtract_DoubleDouble", A=cz, B=gz)), B=g.get("Tolerance")))))
    g.set("Spot", g.op("MakeVector", X=px, Y=py, Z=cz))
    nope(g.branch(g.op("Not_PreBool", A=g.pure(me + ":IsWet", result="Wet", Point=g.get("Spot")))))  # main.js `dry`
    g.set("SpotDistance", g.op("Vector_Distance", V1=g.get("Spot"), V2=g.get("Eye")))
    nope(g.branch(g.op("LessEqual_DoubleDouble", A=g.get("SpotDistance"), B=g.get("Reach"))))
    g.set("SpotTop", -1)
    g.ret(Outdoor=True, Found=True)

    desk_spot(bp, me)

    # PlaceSpot(): PlaceValid, PlaceLocation, PlaceRotation for the held thing (Look first)
    g, _ = pp.function(bp, "PlaceSpot")
    g.set("PlaceValid", False)
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0))
    if stack:
        g = stack.place(g, me)
    g.run(me + ":FindSpot")
    g.set("PlaceValid", both(g, g.op("GreaterEqual_DoubleDouble", A=g.get("SpotDistance"), B=0),
                             g.op("LessEqual_DoubleDouble", A=g.get("SpotDistance"),
                                  B=g.op("Add_DoubleDouble", A=g.get("HitDistance"), B=REACH_SLACK))))
    on_top = g.branch(g.op("Not_PreBool", A=both(g, g.get("PlaceValid"), g.op("GreaterEqual_IntInt", A=g.get("SpotTop"), B=0))))
    o = g.node_of(me + ":OutdoorSpot")
    out_, found = pp.out(o, "Outdoor"), pp.out(o, "Found")
    g.set("PlaceValid", g.op("BooleanOR", A=both(g, out_, found), B=both(g, g.op("Not_PreBool", A=out_), g.get("PlaceValid"))))
    join(g, on_top)
    held = g.get("Held")
    view = g.call("KismetMathLibrary:BreakRotator")
    pp.feed(view, "InRot", g.pure("PlayerCameraManager:GetCameraRotation", target=camera(g)))
    steps = g.op("Subtract_IntInt", A=g.op("Round", A=g.op("Divide_DoubleDouble", A=g.op("Add_DoubleDouble", A=pp.out(view, "Yaw"), B=90),
                                                               B=g.get("Turn"))), B=g.get("PlaceTurn"))
    yaw = g.op("Multiply_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=steps), B=g.get("Turn"))
    g.set("PlaceRotation", g.op("ComposeRotators", A=g.item(g.get("RestRotation"), held), B=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=yaw)))

    for suffix in ("A", "B"):
        g.run(me + ":LoftSpot", Piece=g.get("DeskRoot" + suffix), Low=g.get("DeskLow" + suffix), High=g.get("DeskHigh" + suffix))
    g.branch(g.get("PlaceValid"))
    g.set("PlaceLocation", g.op("Add_VectorVector", A=g.get("Spot"), B=g.op("MakeVector", X=0, Y=0, Z=g.item(g.get("RestLift"), held))))

    # UpdatePlacement(): every tick, the spot under the view and the R / RB turns
    g, _ = pp.function(bp, "UpdatePlacement")
    g.set("PlaceValid", False)
    same = g.branch(g.op("NotEqual_IntInt", A=g.get("Held"), B=g.get("TurnItem")))
    g.set("TurnItem", g.get("Held"))
    g.set("PlaceTurn", 0)
    join(g, same)
    g.branch(both(g, g.get("HomeReady"), g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0)))
    g.run(me + ":Look")
    if stack:
        g.run(me + ":GiftHome")
    g.run(me + ":PlaceSpot")
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    pressed = g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=TURN_KEYS[0])
    for key in TURN_KEYS[1:]:
        pressed = g.op("BooleanOR", A=pressed, B=g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=key))
    g.branch(both(g, pressed, g.get("PlaceValid"), g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")),
                  g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc))))
    whole = g.op("Round", A=g.op("Divide_DoubleDouble", A=360, B=g.get("Turn")))
    g.set("PlaceTurn", g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.get("PlaceTurn"), B=1), B=whole))
    g.run(me + ":PlaceSpot")

    # HomeGhost(): #2865, src/main.js showItemGhost's `home`: while E would put the held thing into a store slot (AimSlot,
    # an open front) or back at its home (AimsHome, a thing that is not stored), the ghost stands there instead
    g, _ = pp.function(bp, "HomeGhost")
    g.set("GhostHome", False)
    g.branch(both(g, g.get("HomeReady"), g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0)))
    held = g.get("Held")
    loose = g.branch(g.op("GreaterEqual_IntInt", A=g.item(g.get("ItemSizes"), held), B=0))
    slot = g.pure(me + ":AimSlot", result="Slot")
    g.branch(g.op("GreaterEqual_IntInt", A=slot, B=0))
    g.branch(g.pure(me + ":FrontOpen", result="Open", Slot=slot))
    pose = g.node_of(me + ":SlotPose", Slot=slot)
    g.set("GhostLocation", pp.out(pose, "Location"))
    g.set("GhostRotation", pp.out(pose, "Rotation"))
    g.set("GhostHome", True)
    h = g.fork(loose, 600)
    h.branch(both(h, h.item(h.get("HomeKnown"), h.get("Held")), h.pure(me + ":AimsHome", result="Aims")))
    h.set("GhostLocation", h.item(h.get("HomeLocation"), h.get("Held")))
    h.set("GhostRotation", h.item(h.get("HomeRotation"), h.get("Held")))
    h.set("GhostHome", True)

    # MakeGhost(): once, a free scene component and GHOST_PARTS hidden mesh components under it
    g, _ = pp.function(bp, "MakeGhost")
    g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("GhostRoot"))))
    owner = g.pure("ActorComponent:GetOwner")
    add = g.node_of("Actor:AddComponentByClass", target=owner, Class="/Script/Engine.SceneComponent",
                    bManualAttachment=True, RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
    root = g.cast(pp.out(add, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.SceneComponent.static_class())
    g.run("SceneComponent:SetMobility", target=root, NewMobility="Movable")
    g.set("GhostRoot", root)
    for _ in range(GHOST_PARTS):
        add = g.node_of("Actor:AddComponentByClass", target=owner, Class="/Script/Engine.StaticMeshComponent",
                        bManualAttachment=True, RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
        part = g.cast(pp.out(add, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class())
        g.run("SceneComponent:SetMobility", target=part, NewMobility="Movable")
        g.run("SceneComponent:K2_AttachToComponent", target=part, Parent=g.get("GhostRoot"), SocketName="None", LocationRule="SnapToTarget",
              RotationRule="SnapToTarget", ScaleRule="SnapToTarget", bWeldSimulatedBodies=False)
        g.run("PrimitiveComponent:SetCollisionEnabled", target=part, NewType="NoCollision")
        g.run("PrimitiveComponent:SetCastShadow", target=part, NewCastShadow=False)
        # #2871: Nanite draws no translucent material (it fell back to the opaque default), so the ghost uses the plain mesh
        g.run("StaticMeshComponent:SetForceDisableNanite", target=part, bInForceDisableNanite=True)
        g.run("SceneComponent:SetVisibility", target=part, bNewVisibility=False, bPropagateToChildren=False)
        g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("GhostParts"), NewItem=part)

    # PoseGhost(): the held thing's meshes, see-through, at PlaceLocation / PlaceRotation while the spot is valid
    g, _ = pp.function(bp, "PoseGhost")
    g.run(me + ":HomeGhost")
    g.run(me + ":MakeGhost")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("GhostRoot")))
    shown = [g.get("HomeReady"), g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0),
             g.op("BooleanOR", A=g.get("PlaceValid"), B=g.get("GhostHome")),
             g.pure("KismetSystemLibrary:IsValid", Object=g.get("HeldActor"))]
    if veto:  # #3220: e.g. the TV remote aimed at a TV shows no ghost (src/main.js remoteAim hides the place target)
        shown.append(g.op("Not_PreBool", A=pp.out(g.node_of(me + ":" + veto), "Veto")))
    g.set("GhostOn", both(g, *shown))
    kept = g.branch(both(g, g.get("GhostOn"), g.op("NotEqual_IntInt", A=g.get("Held"), B=g.get("GhostItem"))))
    g.set("GhostItem", g.get("Held"))
    part, index, cleared = g.loop(g.get("GhostParts"))
    g.run("StaticMeshComponent:SetStaticMesh", target=part)  # (no mesh)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("GhostShow"), Index=index, Item=False, bSizeToFit=False)
    # the held thing's meshes: Interchange imports some loose things as a root actor with mesh actors attached to it
    r = g.fork(cleared, 900)
    r.run("KismetArrayLibrary:Array_Clear", TargetArray=r.get("GhostSources"))
    r.run("KismetArrayLibrary:Array_Clear", TargetArray=r.get("GhostActors"))
    r.run("KismetArrayLibrary:Array_Add", TargetArray=r.get("GhostActors"), NewItem=r.get("HeldActor"))
    r.run("KismetArrayLibrary:Array_Append", TargetArray=r.get("GhostActors"),
          SourceArray=r.pure("Actor:GetAttachedActors", target=r.get("HeldActor"), result="OutActors", bResetArray=True,
                             bRecursivelyIncludeAttachedActors=True))
    actor, _, gathered = r.loop(r.get("GhostActors"))
    r.branch(r.op("NotEqual_ObjectObject", A=actor, B=r.get("HeldBox")))
    found, _, _ = r.loop(r.pure("Actor:K2_GetComponentsByClass", target=actor, ComponentClass="/Script/Engine.StaticMeshComponent"))
    mesh = r.cast(found, ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class())
    r.run("KismetArrayLibrary:Array_Add", TargetArray=r.get("GhostSources"), NewItem=mesh)
    q = r.fork(gathered, 1300)
    mesh, index, done = q.loop(q.get("GhostSources"))
    q.branch(q.op("Less_IntInt", A=index, B=GHOST_PARTS))
    part = q.item(q.get("GhostParts"), index)
    q.run("StaticMeshComponent:SetStaticMesh", target=part, NewMesh=q.get("StaticMesh", "/Script/Engine.StaticMeshComponent", target=mesh))
    rel = q.op("MakeRelativeTransform", A=q.pure("SceneComponent:K2_GetComponentToWorld", target=mesh),
               RelativeTo=q.pure("Actor:GetTransform", target=q.get("HeldActor")))
    q.run("SceneComponent:K2_SetRelativeTransform", target=part, NewTransform=rel, bSweep=False, bTeleport=True)
    for slot in range(GHOST_SLOTS):
        q.run("PrimitiveComponent:SetMaterial", target=part, ElementIndex=slot, Material=q.get("GhostMaterial"))
    q.run("KismetArrayLibrary:Array_Set", TargetArray=q.get("GhostShow"), Index=index,
          Item=q.pure("SceneComponent:IsVisible", target=mesh), bSizeToFit=False)
    j = merge(q, [kept, done], 2000)
    hidden = j.branch(j.get("GhostOn"))
    scale = j.pure("Actor:GetActorScale3D", target=j.get("HeldActor"))
    j.run("SceneComponent:K2_SetWorldTransform", target=j.get("GhostRoot"), bSweep=False, bTeleport=True,
          NewTransform=j.op("MakeTransform", Scale=scale,
                            Location=j.op("SelectVector", A=j.get("GhostLocation"), B=j.get("PlaceLocation"), bPickA=j.get("GhostHome")),
                            Rotation=j.op("SelectRotator", A=j.get("GhostRotation"), B=j.get("PlaceRotation"), bPickA=j.get("GhostHome"))))
    join(j, hidden)
    part, index, _ = j.loop(j.get("GhostParts"))
    j.run("SceneComponent:SetVisibility", target=part, bPropagateToChildren=False,
          bNewVisibility=both(j, j.get("GhostOn"), j.item(j.get("GhostShow"), index)))
