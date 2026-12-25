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

A module of its own (not player_parts.py), since eleven builders hash player_parts.py into their specs.
"""
import unreal as u

import player_parts as pp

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


def rewire(bp, path):
    me = pp.class_path(path)
    pp.variables(bp, {BITE: pp.BOOL})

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
