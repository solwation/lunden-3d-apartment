"""#3485: Förrådet (src/rearrange.js #3481) for the shared furnishings: put a piece away and take it out again.

A row of the shared layout with a tenth field "1" (the web's `stored: true`) is a piece in Förrådet; its pose is where it
last stood. ParkPiece moves the piece PARK cm straight down, below the ground, so everything that follows a moved piece
goes with it through the ordinary Follow* steps: seats, tops, rug places, lamps, screens, sounds, picks and collision.
Loose things on it stay and drop to what is under them (furniture_seats.py `drop`, src/rearrange.js dropLoose); the fixed
decoration listed at build time (Decor, the fruit bowl) goes with the piece. LastFrame keeps where the piece stood, so
taking it out continues from there.

StoreCommand / TakeCommand are the hub's entry points (/möblera förråd, /möblera ta <namn>). A carried piece (Anchor 2: a
TV on its bench, a night lamp) cannot be aimed at a support in Unreal, so on its own it goes back where it stood, when
the piece it stood on is still there; taken out with its carrier it follows as in any move."""

import unreal as u

import build_network as network
from build_network_peers import local_value, string_eq
from furniture_edit_graph import ME, K, S, remote
import player_parts as pp

PARK = 100000.0  # cm; far outside every sound's reach and every trace of the game
REST = "/Game/Lunden/Player/BPC_LundenRest"
CAT = "/Game/Lunden/Cats/BP_LundenIndoorCat"
ARRAY = "KismetArrayLibrary:"
FUNCTIONS = ("ParkPiece", "StorePiece", "TakePiece", "StoreCommand", "TakeCommand")
VARIABLES = {"Stored": pp.BOOL, "Returning": pp.BOOL, "DropTo": pp.REAL, "DoneText": pp.STRING}


def park(bp):
    """ParkPiece(Away): after furniture_seats.build and furniture_desk.build, before ApplyLayoutRow."""
    from furniture_preview import negate
    g, p = pp.function(bp, "ParkPiece", [("Away", pp.BOOL)])
    steps = g.named("Utilities|FlowControl|Sequence")
    g.step(steps, exec_out="then_1")
    # whoever sits or lies on it gets up while the floor points beside it are still there
    up = g.fork(pp.out(steps, "then_0"), 500)
    up.branch(p["Away"])
    pawn = up.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    up.branch(up.pure(K + "IsValid", Object=pawn))
    R = pp.class_path(REST)
    rest = pp.cast_component(up, up.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=R), REST)
    up.branch(up.pure(ARRAY + "Array_Contains", TargetArray=up.get("SeatIndex"), ItemToFind=up.get("Spot", R, rest)))
    up.run(R + ":StandUp", target=rest)

    steps = g.named("Utilities|FlowControl|Sequence")
    g.step(steps, exec_out="then_1")
    # a cat resting on it is gone until a door brings the next one (as when the furniture is switched off, furniture_media.py)
    c = g.fork(pp.out(steps, "then_0"), 1000)
    c.branch(p["Away"])
    found = c.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag="indoor-cat")
    c.branch(c.op("Greater_IntInt", A=c.pure(ARRAY + "Array_Length", TargetArray=found), B=0))
    C = pp.class_path(CAT)
    cat = c.cast(c.item(found, 0), ["CastToActor"], u.Actor.static_class(), u.load_class(None, C))
    c.branch(c.op("BooleanAND", A=c.get("Visible", C, cat), B=c.pure(ARRAY + "Array_Contains", TargetArray=c.get("CatIndex"),
                                                                     ItemToFind=c.get("LastSpot", C, cat))))
    for field in ("Released", "Leaving"):
        c.branch(negate(c, c.get(field, C, cat)))
    c.run(C + ":HideCat", target=cat)

    g.set("Stored", p["Away"])
    shift = lambda g: g.op("SelectVector", A=f"0,0,{-PARK}", B=f"0,0,{PARK}", bPickA=p["Away"])  # noqa: E731
    g.run("Actor:K2_AddActorWorldOffset", target=g.get("FurnitureActor"), DeltaLocation=shift(g), bSweep=False, bTeleport=True)
    decor, _, done = g.loop(g.get("Decor"))
    g.run("Actor:K2_AddActorWorldOffset", target=decor, DeltaLocation=shift(g), bSweep=False, bTeleport=True)
    g = g.fork(done, 1500)
    tag, _, done = g.loop(g.get("DecorTags"))
    decor, _, _ = g.loop(g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag))
    g.run("SceneComponent:SetMobility", target=g.pure("Actor:K2_GetRootComponent", target=decor), NewMobility="Movable")
    g.run("Actor:K2_AddActorWorldOffset", target=decor, DeltaLocation=shift(g), bSweep=False, bTeleport=True)
    g = g.fork(done, 1900)
    g.branch(p["Away"])  # taken out: ApplyLayoutRow places it and runs the same steps
    for step in ("FollowCat", "FollowTops", "FollowLoftDesk", "FollowLamps", "FollowSeats"):
        g.run(ME + step)


def build(bp):
    """After furniture_preview.use, before furniture_edit_graph.build_results."""
    from furniture_preview import both, inside, negate, pose_row, rows_variable, vector, feet_height

    def capital(g, text):
        return network.join(g, [g.pure(S + "ToUpper", SourceString=g.pure(S + "Left", SourceString=text, Count=1)),
                                g.pure(S + "RightChop", SourceString=text, Count=1)])

    def send(g, verb, rows, done):
        g.run(ME + "SendEdit", Verb=verb, Argument=g.pure(S + "JoinStringArray", SourceArray=rows, Separator="\t"))
        g.branch(negate(g, network.empty(g, g.get("EditToken"))))
        g.set("DoneText", network.join(g, [capital(g, g.get("PieceName")), done]))

    g, _ = pp.function(bp, "StorePiece")
    g.branch(both(g, network.empty(g, g.get("EditToken")), negate(g, g.get("Stored"))))
    used = g.branch(g.op("BooleanOR", A=negate(g, g.get("DeskOn")), B=g.pure(ME + "DeskFree", result="Free")))
    g.fork(used, 500).run(ME + "Notice", Text="Plocka undan från loftsängens skrivbord först.")
    g.run(ME + "CancelPreview")
    g.run(ME + "GatherMembers")
    rows = rows_variable(g)
    pose_row(g, rows, g.get("FurnitureId"), g.get("PieceRevision"), g.get("FurnitureActor"))
    member, _, done = g.loop(g.get("Members"))
    pose_row(g, rows, remote(g, member, "FurnitureId"), remote(g, member, "PieceRevision"), remote(g, member, "FurnitureActor"))
    send(g.fork(done, 900), "store", rows, " ligger nu i Förrådet.")

    g, _ = pp.function(bp, "TakePiece")
    g.branch(both(g, network.empty(g, g.get("EditToken")), g.get("Stored")))
    alone = g.branch(g.op("NotEqual_IntInt", A=g.get("Anchor"), B=2))
    g.run(ME + "BeginPiece")
    # src/rearrange.js take: a floor piece only on its own storey, and the message says which
    feet = g.op("Subtract_DoubleDouble", A=feet_height(g), B=g.get("FloorZ"))
    g.branch(both(g, negate(g, g.get("CrossLevels")), negate(g, inside(g, feet, -5, 5))))
    storey = g.op("SelectString", A="Entréplan", B="Övre plan", bPickA=g.op("EqualEqual_IntInt", A=g.get("Level"), B=0))
    g.run(ME + "Notice", Text=network.join(g, ["Gå till våningen där ", g.get("PieceName"), " hör hemma (", storey, ") och placera."]))
    g = g.fork(alone, 700)
    # a carried piece: back on what it stood on (src/furnituregroups.js onTop, as GatherMembers)
    stood = local_value(g, "StoodAt", pp.VEC, g.op("Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=g.get("FurnitureActor")),
                                                   B=f"0,0,{PARK}"))
    other, _, none = g.loop(g.get("Receivers"))
    g.branch(both(g, negate(g, remote(g, other, "Stored")), g.op("EqualEqual_IntInt", A=remote(g, other, "Anchor"), B=0)))
    base = g.op("Subtract_VectorVector", A=stood, B=g.op("MakeVector", X=0, Y=0, Z=g.get("BaseDrop")))
    lx, ly, lz = vector(g, g.op("InverseTransformLocation", T=g.pure("Actor:GetTransform", target=remote(g, other, "FurnitureActor")), Location=base))
    nx, ny, nz = vector(g, remote(g, other, "SupportMin"))
    xx, xy, xz = vector(g, remote(g, other, "SupportMax"))
    g.branch(both(g, inside(g, lx, nx, xx), inside(g, ly, ny, xy), inside(g, lz, nz, xz)))
    rows = rows_variable(g)
    pose_row(g, rows, g.get("FurnitureId"), g.get("PieceRevision"), g.get("FurnitureActor"), lift=PARK)
    send(g, "move", rows, " är tillbaka där den stod.")
    g.ret()
    none = g.fork(none, 1500)
    none.run(ME + "Notice", Text=network.join(none, ["Ställ först fram möbeln som ", none.get("PieceName"), " stod på."]))

    g, _ = pp.function(bp, "StoreCommand")
    free = g.branch(negate(g, g.pure(ME + "Busy", result="Busy")))
    g.fork(free, 500).run(ME + "Notice", Text="Lägg ifrån dig det du håller och res dig först.")
    piece, _, done = g.loop(g.get("Receivers"))
    g.branch(remote(g, piece, "Previewing"))
    g.branch(negate(g, remote(g, piece, "Stored")))
    g.run(ME + "StorePiece", target=piece)
    g.ret()
    g = g.fork(done, 900)
    ray = g.run(ME + "Aim", IgnoreFurniture=False)
    missed = g.branch(pp.out(ray, "Hit"))
    g.fork(missed, 1100).run(ME + "Notice", Text="Sikta på det du vill ställa undan i Förrådet.")
    piece, _, nothing = g.loop(g.get("Receivers"))
    g.branch(g.pure(ARRAY + "Array_Contains", TargetArray=remote(g, piece, "FurnitureParts"), ItemToFind=pp.out(ray, "HitActor")))
    g.run(ME + "StorePiece", target=piece)
    g.ret()
    g.fork(nothing, 1400).run(ME + "Notice", Text="Sikta på det du vill ställa undan i Förrådet.")

    g, p = pp.function(bp, "TakeCommand", [("Name", pp.STRING)])
    free = g.branch(negate(g, g.pure(ME + "Busy", result="Busy")))
    g.fork(free, 500).run(ME + "Notice", Text="Lägg ifrån dig det du håller och res dig först.")
    names = local_value(g, "Names", pp.STRING, "")
    piece, _, done = g.loop(g.get("Receivers"))
    g.branch(remote(g, piece, "Stored"))
    name = remote(g, piece, "PieceName")
    other = g.branch(both(g, negate(g, network.empty(g, p["Name"])),
                          g.pure(S + "Contains", SearchIn=name, Substring=p["Name"], bUseCase=False, bSearchFromEnd=False)))
    chosen, _, cancelled = g.loop(g.get("Receivers"))
    g.run(ME + "CancelPreview", target=chosen)
    g = g.fork(cancelled, 1100)
    g.run(ME + "TakePiece", target=piece)
    g.ret()
    keep = g.fork(other, 1400)
    setter = keep.at(keep.g.add_set_local_variable_node("Names"))
    keep.step(setter)
    pp.feed(setter, "Names", network.join(keep, [names, keep.op("SelectString", A="", B=", ", bPickA=network.empty(keep, names)), name]))
    g = g.fork(done, 1700)
    empty = g.branch(negate(g, network.empty(g, names)))
    g.run(ME + "Notice", Text=network.join(g, ["I Förrådet: ", names, ". Skriv /möblera ta och namnet."]))
    g.fork(empty, 1900).run(ME + "Notice", Text="Inget i Förrådet heter så. Sikta på en möbel och skriv /möblera förråd för att ställa undan den.")
