"""#3579: furniture_seats.py FollowTops and furniture_showcase.py run without Unreal (graph_sim.py): a display cabinet with glasses and a bottle goes
to Förrådet and comes out again, above a cabinet with glass doors and above an ordinary one.

    python3 tools/unreal-engine/tests/furniture_showcase_test.py
"""
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import graph_sim as sim  # noqa: E402

LAYOUT = "/Game/Lunden/Furniture/BP_LundenFurnitureLayout"
NAMES = ["glass0", "glass1", "bottle", "book"]
HALF = [(3.5, 3.5, 10), (3.5, 3.5, 10), (4, 4, 14), (10, 7, 1)]
LOCAL = [(-30, 0, 100), (-10, 0, 100), (20, 0, 100), (0, 0, 140)]  # in the display cabinet; the book on its top
SHELVES = [(-40, 2, 30), (40, 2, 30), (0, 2, 60)]  # the web's places in the cabinet below (the third: the bottle)
TURN = sim.Turn.make(0, 0, 90)


def game(glazed=True, room=True):
    seats = sim.load("furniture_seats")
    import furniture_edit_graph as edits
    import furniture_loft as loft
    import furniture_preview as preview
    import furniture_showcase as showcase
    import furniture_store as store
    pp = seats.pp
    bp = sim.Blueprint(LAYOUT)
    pp.variables(bp, {**seats.VARIABLES, **showcase.VARIABLES, **store.VARIABLES, **edits.VARIABLES, **loft.VARIABLES, **preview.VARIABLES, "Receivers": pp.array("object"), "ShowCabinets": pp.array("object"),
                      "FurnitureId": pp.STRING, "RestoringLayout": pp.BOOL, "HomeRotation": pp.ROT, **{name: pp.INT for name, _ in edits.STATE}, "FurnitureActor": ("object", None)})
    edits.build_access(bp)
    showcase.graphs(bp, seats.HAND)
    seats.build(bp)
    actor = lambda name, at, turn: sim.Obj(name, at=at, turn=turn)  # noqa: E731
    display, cabinet = actor("display", (100, 200, 0), TURN), actor("cabinet", (100, 200, 0), sim.Turn.make(0, 0, 180))
    frame = lambda a: sim.Place(a["at"], a["turn"])  # noqa: E731
    world_of = lambda a, p: sim.OPS["TransformLocation"](frame(a), p)  # noqa: E731
    things = [actor(name, world_of(display, p), TURN) for name, p in zip(NAMES, LOCAL)]
    boxes = [sim.Obj("box " + t.name, thing=t) for t in things]
    hand = sim.Obj("BPC_LundenHand", HomeReady=True, Held=-1, SlotItems=[-1, -1], ItemTags=NAMES, ItemPlaces=[-1] * 4, ItemNeedsOpen=[False] * 4, ItemHomeSlots=[-1] * 4,
                   DrawerItems=[], RestLift=[0.0] * 4, HomeKnown=[False] * 4, HomeLocation=[(0, 0, 0)] * 4, HomeRotation=[sim.Turn.make()] * 4, RugCentre=[], RugHalf=[], RugYaw=[], RugRound=[],
                   TopMin=[(80, 150, 139), (60, 180, 80), (60, 180, 30)], TopMax=[(120, 250, 139), (140, 220, 80), (140, 220, 30)], saved={})
    low = sim.Obj(bp, FurnitureId="low", FurnitureActor=cabinet, TopIndex=[1, 2], LastFrame=frame(cabinet), FloorZ=0.0, HomeRotation=cabinet["turn"])
    me = sim.Obj(bp, FurnitureId="display", FurnitureActor=display, TopIndex=[0], TopAt=[(0, 0, 139)], TopHalf=[(50, 20, 0)], TopSpan=[(50, 20, 0)], LastFrame=frame(display), FloorZ=0.0,
                 HomeRotation=TURN, HomeItems=[0, 1, 2], BoxLow=(-50, -20, 60), BoxHigh=(50, 20, 139),
                 ShowItems=[0, 1, 2], ShowHome=LOCAL[:3], ShowCabinets=[low] if glazed else [], ShowAt=(SHELVES if room else [*SHELVES[:2], (0, 0, showcase.NO_ROOM)]) if glazed else [])
    low["Receivers"] = me["Receivers"] = [me, low]

    def cache(target, /, Index, Thing):
        if not target["HomeKnown"][Index]:
            target["HomeKnown"][Index], target["HomeLocation"][Index], target["HomeRotation"][Index] = True, Thing["at"], Thing["turn"]

    def remember(target, /, Placed, Index, Thing, Returned):
        target["saved"].pop(Index, None) if Returned else target["saved"].__setitem__(Index, Thing["at"])

    def put(target, /, NewLocation, NewRotation, **_): target["at"], target["turn"] = NewLocation, NewRotation
    def offset(target, /, DeltaLocation, **_): target["at"] = tuple(a + b for a, b in zip(target["at"], sim._xyz(DeltaLocation)))
    world = sim.World({
        "GameplayStatics:GetPlayerCharacter": lambda PlayerIndex: "pawn", "Actor:GetComponentByClass": lambda target, /, ComponentClass: hand,
        "GameplayStatics:GetAllActorsWithTag": lambda Tag: {"OutActors": [b for b in boxes if "carry:" + b["thing"].name == Tag]},
        "KismetStringLibrary:Conv_NameToString": lambda InName: InName, "KismetStringLibrary:Conv_StringToName": lambda InString: InString,
        "Actor:GetAttachParentActor": lambda target, /: target["thing"], "Actor:GetTransform": lambda target, /: frame(target),
        "Actor:K2_GetActorLocation": lambda target, /: target["at"], "Actor:K2_GetActorRotation": lambda target, /: target["turn"],
        "Actor:GetActorBounds": lambda target, /, bOnlyCollidingComponents: {"Origin": tuple(a + b for a, b in zip(target["at"], (0, 0, HALF[NAMES.index(target.name)][2]))), "BoxExtent": HALF[NAMES.index(target.name)]},
        "Actor:K2_SetActorLocationAndRotation": put, "Actor:K2_AddActorWorldOffset": offset, "CacheHome": cache, "RememberHome": remember,
        "Actor:K2_SetActorTransform": lambda target, /, NewTransform, **_: put(target, NewTransform["Location"], NewTransform["Rotation"]),
    })

    def away(piece):
        piece["FurnitureActor"]["at"] = tuple(a + b for a, b in zip(piece["FurnitureActor"]["at"], (0, 0, -store.PARK)))
        piece["Stored"] = True
        world.call(piece, "FollowTops")

    def out(piece, at, turn):
        piece["Returning"], piece["Stored"] = True, False
        piece["FurnitureActor"]["at"], piece["FurnitureActor"]["turn"] = at, turn
        world.call(piece, "FollowTops")
        piece["Returning"] = False
    return me, low, hand, things, world_of, away, out


def near(a, b, what): assert math.dist(a, b) < .2, (what, a, b)


def run():
    me, low, hand, things, world_of, away, out = game()
    start = [t["at"] for t in things]
    cabinet, display = low["FurnitureActor"], me["FurnitureActor"]
    away(me)
    for i in range(3):
        near(things[i]["at"], world_of(cabinet, SHELVES[i]), NAMES[i])
        assert abs((things[i]["turn"].yaw - 180 + 180) % 360 - 180) < .01  # (turned with the cabinet: 90 + 180 - 90)
        near(hand["HomeLocation"][i], things[i]["at"], "home")
    assert not hand["saved"], "nothing was put there by a player"
    near(things[3]["at"], (*start[3][:2], 80.1), "the book falls on the cabinet's top")
    things[1]["at"] = (400, 400, 0)  # somebody has taken a glass and put it on the floor
    hand["Held"] = 2  # and holds the bottle
    at, turn = (300, 100, 0), sim.Turn.make(0, 0, 0)
    out(me, at, turn)
    near(things[0]["at"], world_of(display, LOCAL[0]), "back behind its own glass")
    assert abs(things[0]["turn"].yaw) < .01
    near(things[3]["at"], world_of(display, LOCAL[3]), "the book too")
    near(things[1]["at"], (400, 400, 0), "the moved glass stays")
    for i in range(4):
        near(hand["HomeLocation"][i], world_of(display, LOCAL[i]), "its place follows " + NAMES[i])
    assert not me["Dropped"]

    # the bottle has no room on the shelves, and without glass doors everything falls on the top
    for options, high in (({"room": False}, [SHELVES[0], SHELVES[1], None]), ({"glazed": False}, [None] * 3)):
        me, low, hand, things, world_of, away, out = game(**options)
        start = [t["at"] for t in things]
        away(me)
        for i, place in enumerate(high):
            near(things[i]["at"], world_of(low["FurnitureActor"], place) if place else (*start[i][:2], 80.1 if 180 <= start[i][1] <= 220 else .1), (options, NAMES[i]))

    # the cabinet is away too: to the floor; back in the other order nothing leaves the piece it belongs on
    me, low, hand, things, world_of, away, out = game()
    low["TopAt"], low["TopSpan"], low["TopHalf"] = [(0, 0, 80), (0, 0, 30)], [(40, 20, 0)] * 2, [(40, 20, 0)] * 2
    away(me)
    low["HomeItems"] = []
    away(low)
    assert all(abs(things[i]["at"][2] - .1) < .2 for i in range(4)), [t["at"] for t in things]
    out(me, (100, 200, 0), TURN)
    out(low, (500, 200, 0), TURN)
    for i in range(4):
        near(things[i]["at"], world_of(me["FurnitureActor"], LOCAL[i]), "home " + NAMES[i])
    low["Stored"] = True
    me, low, hand, things, world_of, away, out = game()
    low["Stored"] = True
    away(me)
    assert all(abs(t["at"][2] - 80.1) < .2 or abs(t["at"][2] - .1) < .2 for t in things)  # (not in a cabinet that is away)
    print("OK: glasses and bottles stand behind the cabinet's glass, and everything goes back to its piece")


if __name__ == "__main__":
    run()
