"""#2917: BPC_LundenRest without its own E: the controller's UseDoor is the one use dispatcher.

build_player.py calls rewire() right after player_parts.build_rest. Before #2917 Rest's Tick read E itself and Use()
asked BPC_LundenHand.TryUse again, so one press could reach the hand twice (the controller's UseDoor asked it too): at a
shut tap with the dirty pan the tap opened and the pan was washed with one press. Now:

- Use(): resting: StandUp; else (not at the desk sheet, which is the drawing's, #3135) PickSpot, a rumpled bed's TryMake
  (#2652) and BeginRest. No TryUse: UseDoor
  (build_pilot_doors.py use_function) calls Use() only after the hand and the door had nothing, as src/main.js's E
  does (a focused thing first, then standUp). The pad's X reaches it the same way, through UseDoor.
- #2352: while the BIO's screen is aimed at from afar (BP_LundenCinema.ReachScreen tags the pawn's root
  `lunden:screen-reach`) the press is the screen's: Use() neither stands up nor sits down, as the web's E uses the focused
  screen (src/main.js updateFocus). A tag, since the cinema is generated after the player (build_cinema.py).
- #2352: seated with a tub that has popcorn left (BP_LundenPopcorn.Snack tags the pawn's root `lunden:snack`), E eats
  instead of standing up, as the web's E uses the held thing's useLabel ("Ät") before standUp (src/main.js keydown).
  Use() sets SnackBite (a variable, not a tag: a getter of ComponentTags here is always Rest's own); the popcorn's Snack
  takes one bite for it on its next tick and clears it (build_popcorn.py).
- #2352: standing with a tub that has popcorn left (`lunden:popcorn-held`, also from Snack) and no rest spot in view, E eats the
  same way: the press only gets here when nothing else took it (the hand, a door), which is the web's "nothing focused"
  before the held thing's useLabel (src/main.js keydown). With the tub empty it does nothing, as on the web.
- Tick: Space and Ctrl stand up from a rest (WasInputKeyJustPressed), then the glide. E is not read here.
- #3116 (src/rest.js `taken`): TakenSpots holds the spots someone else has (SetTaken(Index, Taken); Santa's seat or his
  whole sofa, build_santa.py). PickSpot is rebuilt here to skip them as chooseSpot does; PickTaken finds the nearest taken
  spot under the same rules, and PickBlocked returns it when every spot of its piece (SpotItem) is taken (restTarget's
  `blocked`); the HUD's RestPrompt then shows BlockedText ("Upptaget", build_ui.py).

A module of its own (not player_parts.py), since eleven builders hash player_parts.py into their specs.
"""
import unreal as u

import player_parts as pp
from build_pilot_doors import DOOR

BED_CARE = "/Game/Lunden/BedCare/BPC_LundenBedCare"  # #2652, build_bedcare.py
DRAWINGS = "/Game/Lunden/Drawings/BPC_LundenDrawings"  # #3135: the controller's desk sheet (build_drawings.py)
SCREEN_REACH_TAG = "lunden:screen-reach"  # #2352: build_cinema.py REACH_TAG
SNACK_TAG = "lunden:snack"  # #2352: BP_LundenPopcorn.Snack, seated with popcorn in the hand (build_popcorn.py)
POPCORN_TAG = "lunden:popcorn-held"  # #2352: BP_LundenPopcorn.Snack, popcorn in the hand, seated or not (build_popcorn.py)
BITE = "SnackBite"  # #2352: E asked for a bite; BP_LundenPopcorn.Snack takes it and clears it (build_popcorn.py BITE)


def clear_function(bp, name):
    """The function's graph emptied but its entry kept, so callers stay valid while it is rebuilt."""
    graph = pp.GRAPH.get_graph_editor_by_name(bp, name)
    if not graph:
        raise RuntimeError(f"BPC_LundenRest has no {name}: build it with player_parts.build_rest first")
    graph.remove_nodes([node for node in graph.list_all_nodes() if node.get_class().get_name() != "K2Node_FunctionEntry"])
    return pp.Graph(graph, graph.find_graph_entry_pin(), bp)


TAKEN_FUNCTIONS = ("PickSpot", "PickTaken", "PickBlocked", "SetTaken", "SeatLidReason", "FindSeatLid", "IgnoresSeatLid")
BLOCKED_TEXT = "Upptaget"  # #3116: src/rest.js restTarget, R.blockedText ?? 'Upptaget'


def lid_row(g, index):
    return g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("LidSpots"), ItemToFind=index)


def seat_lids(bp, me, hinge):
    """#3359: resolve the exported blocker by tag, including after its level streams back in."""
    lid_type = pp.BP.get_object_reference_type(hinge)
    g, p = pp.function(bp, "FindSeatLid", [("Tag", pp.NAME)], [("Lid", lid_type)])
    cached = g.get("CachedSeatLid")
    absent = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=cached))
    different = g.branch(g.pure("Actor:ActorHasTag", target=cached, Tag=p["Tag"]))
    g.ret(Lid=cached)
    lookup = g.fork(absent, 400)
    actors = lookup.node_of("GameplayStatics:GetAllActorsOfClassWithTag", ActorClass=DOOR, Tag=p["Tag"])
    pp.link(different, pp.inp(actors, "execute"))
    found = pp.out(actors, "OutActors")
    empty = lookup.branch(lookup.op("Greater_IntInt", A=lookup.pure("KismetArrayLibrary:Array_Length", TargetArray=found), B=0))
    # GetAllActorsOfClassWithTag types OutActors from ActorClass, so each element is already a hinge.
    lookup.fork(empty, 700).ret()  # explicitly return a null Lid after a miss
    lid = lookup.item(found, 0)
    lookup.set("CachedSeatLid", lid)
    lookup.ret(Lid=lid)

    g, p = pp.function(bp, "SeatLidReason", [("Index", pp.INT)], [("Words", pp.STRING)])
    row = lid_row(g, p["Index"])
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=row, B=0)), 250).ret(Words="")
    reason = g.item(g.get("LidTexts"), row)
    lid = g.pure(me + ":FindSeatLid", result="Lid", Tag=g.item(g.get("LidTags"), row))
    g.fork(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=lid)), 500).ret(Words=reason)
    shutting = g.branch(g.get("TargetOpen", DOOR, lid))
    g.ret(Words=reason)
    k = g.fork(shutting, 750)
    root = k.pure("Actor:K2_GetRootComponent", target=lid)
    closed = k.op("Conv_RotatorToQuaternion", InRot=k.get("ClosedRotation", DOOR, lid))
    current = k.op("Conv_RotatorToQuaternion", InRot=k.get("RelativeRotation", "/Script/Engine.SceneComponent", root))
    opened = k.op("Conv_RotatorToQuaternion", InRot=k.get("OpenRotation", DOOR, lid))
    remaining = k.op("Quat_AngularDistance", A=current, B=closed)
    travel = k.op("Quat_AngularDistance", A=opened, B=closed)
    # src/rest.js: a closing lid still blocks the spot while more than 1% open.
    moving = k.op("Greater_DoubleDouble", A=remaining, B=k.op("Multiply_DoubleDouble", A=travel, B=0.01))
    k.ret(Words=k.op("SelectString", A=reason, B="", bPickA=moving))

    g, p = pp.function(bp, "IgnoresSeatLid", [("Hinge", pp.BP.get_object_reference_type(u.Actor.static_class()))], [("Ignore", pp.BOOL)])
    row = lid_row(g, g.get("Spot"))
    other_seat = g.branch(g.op("GreaterEqual_IntInt", A=row, B=0))
    no_hinge = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=p["Hinge"]))
    g.ret(Ignore=g.pure("Actor:ActorHasTag", target=p["Hinge"], Tag=g.item(g.get("LidTags"), row)))
    keep = g.fork(other_seat, 300).ret(Ignore=False)
    pp.link(no_hinge, pp.inp(keep, "execute"))


def spot_taken(g, me, index):
    held = g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("TakenSpots"), ItemToFind=index)
    reason = g.pure(me + ":SeatLidReason", result="Words", Index=index)
    blocked = g.pure("KismetStringLibrary:NotEqual_StrStr", A=reason, B="")
    return g.op("BooleanOR", A=held, B=blocked)


def pick_graph(bp, me, name, taken):
    """#3116: PickSpot (a free spot) or PickTaken (a taken one): the spot whose aim point lies nearest the view ray
    (chooseSpot), within Reach along the ray and PickRadius from it, and not behind the first thing the view hits.
    player_parts.build_rest's PickSpot with the taken test (`if (sp.taken?.()) continue`)."""
    g, _ = pp.function(bp, name, [], [("Index", pp.INT)])
    owner = g.pure("ActorComponent:GetOwner")
    view = g.node_of("Actor:GetActorEyesViewPoint", target=owner)
    eye, rot = pp.out(view, "OutLocation"), pp.out(view, "OutRotation")
    ahead = g.op("GetForwardVector", InRot=rot)
    far = g.op("Add_DoubleDouble", A=g.get("Reach"), B=g.get("PickRadius"))
    trace = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=eye,
                      End=g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorFloat", A=ahead, B=far)),
                      TraceChannel="TraceTypeQuery1", bTraceComplex=True, DrawDebugType="None", bIgnoreSelf=True)
    split = g.call("GameplayStatics:BreakHitResult")
    pp.link(pp.out(trace, "OutHit"), pp.inp(split, "Hit"))
    blocked = g.op("Add_DoubleDouble", A=pp.out(split, "Distance"), B=g.get("PickRadius"))
    far_again = g.op("Add_DoubleDouble", A=g.get("Reach"), B=g.get("PickRadius"))  # (one promotable output per use)
    g.set("MaxAlong", g.op("SelectFloat", A=blocked, B=far_again, bPickA=pp.out(trace, "ReturnValue")))
    g.set("BestIndex", -1)
    g.set("BestDistance", g.get("PickRadius"))
    element, index, done = g.loop(g.get("SpotAim"))
    rel = g.op("Subtract_VectorVector", A=element, B=eye)
    along = g.op("Dot_VectorVector", A=rel, B=ahead)
    across = g.op("VSize", A=g.op("Subtract_VectorVector", A=rel, B=g.op("Multiply_VectorFloat", A=ahead, B=along)))
    ok = g.op("BooleanAND", A=g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=along, B=0),
                                   B=g.op("LessEqual_DoubleDouble", A=along, B=g.get("MaxAlong"))),
              B=g.op("Less_DoubleDouble", A=across, B=g.get("BestDistance")))
    g.branch(ok)
    # #3409: PickSpot and PickTaken both use geometric aim points, even when the
    # mesh and its collision were hidden. Retain the outdoor and later appended seats.
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    off = g.pure("Actor:ActorHasTag", pc, Tag="lunden:furniture-off")
    loose = g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("LooseSpots"), ItemToFind=index)
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=off, B=loose)))
    held = spot_taken(g, me, index)
    g.branch(held if taken else g.op("Not_PreBool", A=held))
    g.set("BestIndex", index)
    g.set("BestDistance", across)
    tail = g.fork(done, 700)
    tail.ret(Index=tail.get("BestIndex"))


def taken_spots(bp, me, spots):
    """#3116: TakenSpots, PickSpot / PickTaken, PickBlocked and SetTaken (see the module notes)."""
    pp.variables(bp, {"LooseSpots": pp.array(pp.INT), "TakenSpots": pp.array(pp.INT), "BlockedText": pp.STRING, "TakenItem": pp.STRING, "AllTaken": pp.BOOL})
    hinge = u.load_class(None, DOOR)
    pp.variables(bp, {"LidSpots": pp.array(pp.INT), "LidTags": pp.array(pp.NAME), "LidTexts": pp.array(pp.STRING),
                      "CachedSeatLid": pp.BP.get_object_reference_type(hinge)})
    clear_function(bp, "Use")  # (its call of the old PickSpot goes first; rewire builds Use again)
    for name in TAKEN_FUNCTIONS:
        if pp.BP.find_graph(bp, name):
            pp.BP.remove_function_graph(bp, name)
    pp.BP.compile_blueprint(bp)
    seat_lids(bp, me, hinge)
    for name, taken in (("PickSpot", False), ("PickTaken", True)):
        pick_graph(bp, me, name, taken)

    # PickBlocked() -> Index: the taken spot in view when every spot of its piece is taken (restTarget `blocked`), else -1
    g, _ = pp.function(bp, "PickBlocked", [], [("Index", pp.INT)])
    found = pp.out(g.run(me + ":PickTaken"), "Index")
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=found, B=0)), 300).ret(Index=-1)
    reason = g.pure(me + ":SeatLidReason", result="Words", Index=found)
    g.set("BlockedText", g.op("SelectString", A=reason, B=BLOCKED_TEXT,
                              bPickA=g.pure("KismetStringLibrary:NotEqual_StrStr", A=reason, B="")))
    g.set("TakenItem", g.item(g.get("SpotItem"), found))
    g.set("AllTaken", True)
    element, index, done = g.loop(g.get("SpotItem"))
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=element, B=g.get("TakenItem")))
    g.branch(g.op("Not_PreBool", A=spot_taken(g, me, index)))
    g.set("AllTaken", False)
    tail = g.fork(done, 700)
    tail.ret(Index=tail.op("SelectInt", A=found, B=-1, bPickA=tail.get("AllTaken")))

    # SetTaken(Index, Taken): someone else has the spot (src/santa.js reserves), or no longer
    g, p = pp.function(bp, "SetTaken", [("Index", pp.INT), ("Taken", pp.BOOL)], [])
    free = g.branch(p["Taken"])
    g.run("KismetArrayLibrary:Array_AddUnique", TargetArray=g.get("TakenSpots"), NewItem=p["Index"])
    g.fork(free, 300).run("KismetArrayLibrary:Array_RemoveItem", TargetArray=g.get("TakenSpots"), Item=p["Index"])
    pp.BP.compile_blueprint(bp)
    defaults = u.get_default_object(bp.generated_class())
    defaults.set_editor_property("LooseSpots", [i for i, s in enumerate(spots) if not s.get("outdoor")])
    defaults.set_editor_property("BlockedText", BLOCKED_TEXT)
    gated = [(i, s["blocked"]) for i, s in enumerate(spots) if s.get("blocked")]
    defaults.set_editor_property("LidSpots", [i for i, _ in gated])
    defaults.set_editor_property("LidTags", [u.Name("interact:" + b["by"]) for _, b in gated])
    defaults.set_editor_property("LidTexts", [b["text"] for _, b in gated])


def rewire(bp, path, spots):
    me = pp.class_path(path)
    pp.variables(bp, {BITE: pp.BOOL})
    taken_spots(bp, me, spots)  # #3116 (before Use, which calls the rebuilt PickSpot)

    # Use(): E and the pad's X, from the controller's UseDoor
    g = clear_function(bp, "Use")
    root = g.pure("Actor:K2_GetRootComponent", target=g.pure("ActorComponent:GetOwner"))
    g.branch(g.op("Not_PreBool", A=g.pure("ActorComponent:ComponentHasTag", target=root, Tag=SCREEN_REACH_TAG)))
    standing = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Spot"), B=0))
    eat = g.branch(g.op("Not_PreBool", A=g.pure("ActorComponent:ComponentHasTag", target=root, Tag=SNACK_TAG)))
    g.run(me + ":StandUp")
    g.fork(eat, 300).set(BITE, True)  # #2352: the press is the tub's bite, the seat is kept
    other = g.fork(standing, 500)
    if u.load_class(None, pp.class_path(DRAWINGS)):
        # #3135: E on the desk sheet is the drawing's (BPC_LundenDrawings reads the same press in its own tick: "rita på"
        # or put the drawing back), never also the desk chair's seat: one focused target per press, as on the web
        pc = other.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
        found = other.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(DRAWINGS))
        absent = other.branch(other.pure("KismetSystemLibrary:IsValid", Object=found))
        typed = pp.cast_component(other, found, DRAWINGS)
        other.run(pp.class_path(DRAWINGS) + ":Look", target=typed)
        free = other.branch(other.op("Not_PreBool", A=other.pure(pp.class_path(DRAWINGS) + ":AimedDesk", target=typed, result="Aims")))
        seat = other.at(other.g.add_branch_node())
        pp.feed(seat, "Condition", True)
        pp.link(absent, pp.inp(seat, "execute"))
        other.step(seat)
        other = other.fork(pp.out(seat, "then"), 700)
    else:
        u.log_warning("BPC_LundenRest built without the desk sheet's turn: build_drawings.py first (#3135)")
    pick = other.node_of(me + ":PickSpot")
    index = pp.out(pick, "Index")
    # #2352: no spot in view and popcorn in the hand: the press is the tub's bite (Snack takes it), not a rest
    root = other.pure("Actor:K2_GetRootComponent", target=other.pure("ActorComponent:GetOwner"))
    snack = other.branch(other.op("Not_PreBool", A=other.op("BooleanAND", A=other.op("Less_IntInt", A=index, B=0),
                                                             B=other.pure("ActorComponent:ComponentHasTag", target=root, Tag=POPCORN_TAG))))
    other.fork(snack, other.y + 300).set(BITE, True)
    if u.load_class(None, pp.class_path(BED_CARE)):  # #2652: E on a rumpled bed's lie spot makes the bed instead
        care = other.pure("Actor:GetComponentByClass", target=other.pure("ActorComponent:GetOwner"),
                          ComponentClass=pp.class_path(BED_CARE))
        absent = other.branch(other.pure("KismetSystemLibrary:IsValid", Object=care))
        typed = pp.cast_component(other, care, BED_CARE)
        unused = other.branch(other.pure(pp.class_path(BED_CARE) + ":TryMake", target=typed, result="Used", Index=index))
        lie = other.at(other.g.add_branch_node())
        pp.feed(lie, "Condition", True)
        pp.link(absent, pp.inp(lie, "execute"))
        pp.link(unused, pp.inp(lie, "execute"))
        other = other.fork(pp.out(lie, "then"), 900)
    else:
        u.log_warning("BPC_LundenRest built without bed making: build_bedcare.py first (#2652)")
    other.run(me + ":BeginRest", Index=index)

    # Tick: Space and Ctrl, then the glide (no E)
    g = pp.events(bp)  # (emptied)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    up = g.op("BooleanOR", A=g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="SpaceBar"),
              B=g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="LeftControl"))
    resting = g.op("GreaterEqual_IntInt", A=g.get("Spot"), B=0)
    after = g.branch(g.op("BooleanAND", A=up, B=resting))
    g.run(me + ":StandUp")
    g.run(me + ":Glide", DeltaSeconds=pp.out(tick, "DeltaSeconds"))
    k = g.fork(after, 1000)
    k.run(me + ":Glide", DeltaSeconds=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    return bp
