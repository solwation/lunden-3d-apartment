"""#2341: drinking the beers from the fridge's shelf (src/beercan.js), part of BP_LundenDrinks (build_drinks.py).

The beers are carry things of the export (furn_fridge_beer_<i>, data/beer-shelf-default.json). With one in the hand a click
or the pad's RT takes a gulp: a fifth of its millilitres (BEER_CAN.sips), BEER_CAN.cooldown apart, the hand up to the mouth
and tipped (BeerCan.tick), sfx.gulp, the room's sip and the statistic `beer`. Empty it is package waste under the web's
name ("den tomma burken" / "den tomma flaskan"); thrown away it is gone, hidden and out of reach, until the fridge is next
opened after being shut, when a full one stands on its shelf again (discard / idle).
Saved in KitchenValues `l1007.drinks.beer<i>` (ml; missing = full), `l1007.drinks.beer<i>.away` and
`l1007.drinks.beer<i>.drunk` (ml of this serving drunk straight from it; missing = full - ml, as BeerCan.loadKeep).
Pouring it into a glass: drinks_wine.py.
#2341, the rest of BeerCan:
  life portion   the gulp that finishes the serving (BeerPortion.drink's `terminal`: everything drunk) claims the portion
                 (combat.js hookBeer -> consume): offline one life back, COMBAT.portionLife, never above MaxLives
                 (BP_LundenPlayer.Lives, as src/combat.js consume's offline branch). A new serving (back on the shelf) is a
                 new portion. Online the web asks the room server (`consume`); the launcher has no such request yet, so in a
                 shared room the beer gives no life here (the room's own life stays authoritative).
  lighter        while held it rides BEER_CAN.lift higher for what is drunk (BeerCan.tick: lift * (1 - ml / full)), on top
                 of the sip's movement (TickBeers, after TickSip).
  cleaning codes CleanBeers (in CleanUp, src/cheatclean.js cleanHome: `item.wasteKind && discard()`): every empty beer is
                 thrown away as BeerCan.discard, out of the hand first; back full when the fridge is next opened.
Deviation: a beer partly poured into a glass and drunk there never finishes its portion (the glasses keep no ledger).
#3343: the hot-air balloon's basket beers (src/balloonbeer.js, #1770; balloon-contract.json `beer`, build_balloon.py) follow
the fridge beers in these arrays (BeerBalloon): drunk, emptied, thrown and cleaned the same way, but not saved (keep.js skips
isBalloonBeer) and not put back by the fridge: BP_LundenBalloon restocks them on the balloon's next appearance and registers
one whose level streamed in after Setup.
#3413: the big beer served in the patio's lounge sofa (src/beer.js, #117; lounge-beer-contract.json, build_lounge_beer.py)
is the last row (BeerLounge): five gulps of its glass, the statistic and the life portion as the others, its own sip
movement and no lift (Beer.tick). `BeerAway` is "not served yet" for it (Beer.out), saved like the fridge's; it is a glass,
never package waste, and neither the fridge nor the cleaning codes touch it: BP_LundenLoungeBeer serves and refills it.
"""
import json
from pathlib import Path
import re

import unreal as u

import player_parts as pp
import shared_mouth
from build_stats import count_function

K, A, S, G = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "GameplayStatics:"
MAP = "/Script/Engine.BlueprintMapLibrary:"
TAGS = "/Script/Engine.ActorComponent"
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
PACKAGE = "waste:package"
KEY = "l1007.drinks.beer"
ANIM_SECONDS = 1 / 1.6  # BeerCan.tick: sip -= dt * 1.6
OFFSET_CM = (-8.0, -14.0, 18.0)  # web (x -0.14, y +0.18, z +0.08) m in the camera's frame -> forward, right, up
TIP_DEGREES, ROLL_DEGREES = 63.025, -17.189  # rotation.x + 1.1, rotation.z + 0.3 (rad)
VARIABLES = {"BeerTags": pp.array(pp.NAME), "Beers": pp.array(ACTOR), "BeerBoxes": pp.array(ACTOR),
             "BeerMl": pp.array(pp.REAL), "BeerFull": pp.array(pp.REAL), "BeerBottle": pp.array(pp.BOOL),
             "BeerAway": pp.array(pp.BOOL), "BeerWas": pp.array(pp.BOOL), "BeerSips": pp.INT, "BeerCooldown": pp.REAL,
             "BeerGulps": pp.INT, "BeerThrows": pp.INT, "Beer": pp.INT,
             # #2341: the life portion, the lighter beer, the cleaning codes (and test log: Portions, Lifted, Cleaned)
             "BeerDrunk": pp.array(pp.REAL), "BeerFinishes": pp.BOOL, "PortionLife": pp.INT, "BeerLiftCm": pp.REAL,
             "BeerPortions": pp.INT, "BeerLifted": pp.REAL, "BeerCleaned": pp.INT,
             "BeerBalloon": pp.array(pp.BOOL),  # #3343
             "BeerLounge": pp.array(pp.BOOL)}  # #3413
FUNCTIONS = ("CountStat", "ShowBeer", "DrinkBeer", "ClaimBeer", "TickBeers", "CleanBeers")
PLAYER = "/Game/Lunden/Player/BP_LundenPlayer"
COMBAT = "/Game/Lunden/Combat/BPC_LundenCombat"
EPS = 1e-4  # BeerPortion.drink: drunk >= total - 1e-4
HAND = pp.class_path("/Game/Lunden/Player/BPC_LundenHand")


BALLOON = Path(__file__).resolve().parents[1] / "balloon-contract.json"  # #3343


def balloon_rows():
    """#3343: the balloon's basket beers (carry ids, ml, bottle) from balloon-contract.json, [] without them."""
    beer = json.loads(BALLOON.read_text(encoding="utf-8")).get("beer") if BALLOON.is_file() else None
    return [{"id": r["carry"]["id"], "ml": float(beer["ml"]), "bottle": bool(beer["bottle"])} for r in beer["rows"]] if beer else []


LOUNGE = Path(__file__).resolve().parents[1] / "lounge-beer-contract.json"  # #3413
LOUNGE_ML = 500.0  # "a 50 cl tankard" (src/beer.js)
# Beer.tick, k = sin(sip * pi): position -0.16 x, +0.17 y, +0.18 z (m, camera frame); rotation.x 0.9, rotation.y +0.3 (rad)
LOUNGE_OFFSET_CM = (-18.0, -16.0, 17.0)
LOUNGE_TIP_DEGREES, LOUNGE_ROLL_DEGREES = 51.566, 0.0  # (its 0.3 rad turn about the glass's own axis is left out)


def lounge_rows():
    """#3413: the lounge sofa's beer from its contract, [] without it."""
    if not LOUNGE.is_file():
        return []
    contract = json.loads(LOUNGE.read_text(encoding="utf-8"))
    if abs(contract["beer"]["gulp"] - 0.2) > 1e-6 or contract["beer"]["cooldown"] != 0.6:
        raise RuntimeError("The lounge beer no longer drinks as BEER_CAN (#3413)")
    return [contract["carry"]["id"]]


def data(repo, items):
    """The level's values: the beers in the export's carry order with their millilitres and kind, and BEER_CAN."""
    shelf = json.loads((repo / "data/beer-shelf-default.json").read_text(encoding="utf-8"))["beers"]
    by_name = {b["name"]: b for b in shelf}
    rows = [i for i in items if i["id"].startswith("furn_fridge_beer_")]
    config = (repo / "src/config.js").read_text(encoding="utf-8")
    can = re.search(r"BEER_CAN = \{ held: \{[^}]*\}, sips: (\d+), lift: ([0-9.]+), cooldown: ([0-9.]+) \}", config)
    life = re.search(r"export const COMBAT = \{[^\n]*?portionLife: (\d+)", config)
    if not can or not life or not rows or any(r["name"] not in by_name for r in rows):
        raise RuntimeError("The beers differ from data/beer-shelf-default.json or src/config.js BEER_CAN (#2341)")
    up = balloon_rows()  # #3343: after the fridge's, so their saved keys keep their indices
    lounge = lounge_rows()  # #3413: last
    return {"ids": [r["id"] for r in rows] + [b["id"] for b in up] + lounge,
            "ml": [float(by_name[r["name"]]["ml"]) for r in rows] + [b["ml"] for b in up] + [LOUNGE_ML] * len(lounge),
            "bottle": [by_name[r["name"]]["type"] != "can" for r in rows] + [b["bottle"] for b in up] + [True] * len(lounge),
            "balloon": [False] * len(rows) + [True] * len(up) + [False] * len(lounge),
            "lounge": [False] * (len(rows) + len(up)) + [True] * len(lounge), "sips": int(can.group(1)),
            "lift": float(can.group(2)), "cooldown": float(can.group(3)), "portionLife": int(life.group(1))}


def values(beers):
    n = len(beers["ids"])
    return {"BeerTags": [u.Name("carry:" + i) for i in beers["ids"]], "BeerMl": beers["ml"], "BeerFull": beers["ml"],
            "BeerBottle": beers["bottle"], "BeerAway": list(beers["lounge"]), "BeerWas": [False] * n,
            "BeerSips": beers["sips"], "BeerCooldown": beers["cooldown"], "BeerDrunk": [0.0] * n,
            "PortionLife": beers["portionLife"], "BeerLiftCm": beers["lift"] * 100, "BeerBalloon": beers["balloon"], "BeerLounge": beers["lounge"]}


def _valid(g, thing):
    return g.pure(K + "IsValid", Object=thing)


def _all(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def _at(g, array, index):
    return g.item(g.get(array), index)


def _put(g, array, index, item):
    g.run(A + "Array_Set", TargetArray=g.get(array), Index=index, Item=item, bSizeToFit=False)


def _merge(g, pins, y):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        pp.link(pin, pp.inp(node, "execute"))
    return g.fork(pp.out(node, "then"), y)


def _key(g, index, suffix=""):
    key = g.pure(S + "Concat_StrStr", A=KEY, B=g.pure(S + "Conv_IntToString", InInt=index))
    return g.pure(S + "Concat_StrStr", A=key, B=suffix) if suffix else key


def setup(g):
    """In Setup, before Loaded: the beers and their grab boxes by tag (the interaction level may stream in later)."""
    g.run(A + "Array_Clear", TargetArray=g.get("BeerBoxes"))
    g.run(A + "Array_Clear", TargetArray=g.get("Beers"))
    tag, index, done = g.loop(g.get("BeerTags"))
    boxes = g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag)
    missing = g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=boxes), B=0))
    g.run(A + "Array_Add", TargetArray=g.get("BeerBoxes"), NewItem=g.item(boxes, 0))
    g.run(A + "Array_Add", TargetArray=g.get("Beers"), NewItem=g.pure("Actor:GetAttachParentActor", target=g.item(boxes, 0)))
    # #3343: a balloon beer not there yet (its level streams in later) keeps its place empty: BP_LundenBalloon registers it
    m = g.fork(missing, g.y + 300)
    m.branch(m.op("BooleanOR", A=_at(m, "BeerBalloon", index), B=_at(m, "BeerLounge", index)))  # (#3413 likewise)
    m.run(A + "Array_Add", TargetArray=m.get("BeerBoxes"))  # (None)
    m.run(A + "Array_Add", TargetArray=m.get("Beers"))
    g.exec = done
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Beers")),
                  B=g.pure(A + "Array_Length", TargetArray=g.get("BeerTags"))))


def restore(g, me, values_pin):
    """In Setup, with the profile's KitchenValues."""
    _, index, done = g.loop(g.get("BeerTags"))
    g.branch(g.op("Not_PreBool", A=_at(g, "BeerBalloon", index)))  # #3343: not saved (keep.js)
    found = g.node_of(MAP + "Map_Find", TargetMap=values_pin, Key=_key(g, index))
    _put(g, "BeerMl", index, g.op("FClamp", Value=g.op("SelectFloat", A=pp.out(found, "Value"), B=_at(g, "BeerFull", index),
                                                        bPickA=pp.out(found, "ReturnValue")), Min=0, Max=_at(g, "BeerFull", index)))
    away = g.node_of(MAP + "Map_Find", TargetMap=values_pin, Key=_key(g, index, ".away"))
    _put(g, "BeerAway", index, g.op("BooleanOR", A=g.op("Greater_DoubleDouble", A=pp.out(away, "Value"), B=0.5), B=_all(
        g, _at(g, "BeerLounge", index), g.op("Not_PreBool", A=pp.out(away, "ReturnValue")))))  # (#3413: not served yet)
    _put(g, "BeerWas", index, pp.out(g.run(me + "FridgeOpen"), "Open"))
    drunk = g.node_of(MAP + "Map_Find", TargetMap=values_pin, Key=_key(g, index, ".drunk"))
    full = _at(g, "BeerFull", index)
    _put(g, "BeerDrunk", index, g.op("FClamp", Value=g.op("SelectFloat", A=pp.out(drunk, "Value"), B=g.op(
        "Subtract_DoubleDouble", A=full, B=_at(g, "BeerMl", index)), bPickA=pp.out(drunk, "ReturnValue")), Min=0, Max=full))
    g.run(me + "ShowBeer", Index=index)
    g.exec = done


def save(g, values_pin):
    """In SaveDrinks."""
    value, index, done = g.loop(g.get("BeerMl"))
    g.branch(g.op("Not_PreBool", A=_at(g, "BeerBalloon", index)))  # #3343: not saved (keep.js)
    g.run(MAP + "Map_Add", TargetMap=values_pin, Key=_key(g, index), Value=value)
    g.run(MAP + "Map_Add", TargetMap=values_pin, Key=_key(g, index, ".away"),
          Value=g.op("SelectFloat", A=1.0, B=0.0, bPickA=_at(g, "BeerAway", index)))
    g.run(MAP + "Map_Add", TargetMap=values_pin, Key=_key(g, index, ".drunk"), Value=_at(g, "BeerDrunk", index))
    g.exec = done


def build_functions(bp, me):
    """CountStat and ShowBeer; call before Setup (it restores through ShowBeer)."""
    count_function(bp)

    # ShowBeer(Index): away = hidden and out of reach (BeerCan.discard)
    g, p = pp.function(bp, "ShowBeer", [("Index", pp.INT)])
    g.branch(_valid(g, _at(g, "Beers", p["Index"])))
    g.run("Actor:SetActorEnableCollision", target=_at(g, "BeerBoxes", p["Index"]),
          bNewActorEnableCollision=g.op("Not_PreBool", A=_at(g, "BeerAway", p["Index"])))
    g.run("Actor:SetActorHiddenInGame", target=_at(g, "Beers", p["Index"]), bNewHidden=_at(g, "BeerAway", p["Index"]))
    part, _, _ = g.loop(g.pure("Actor:GetAttachedActors", target=_at(g, "Beers", p["Index"]), result="OutActors",
                               bResetArray=True, bRecursivelyIncludeAttachedActors=True))
    g.branch(g.op("NotEqual_ObjectObject", A=part, B=_at(g, "BeerBoxes", p["Index"])))
    g.run("Actor:SetActorHiddenInGame", target=part, bNewHidden=_at(g, "BeerAway", p["Index"]))


def build_drink(bp, me, waste):
    """ClaimBeer, DrinkBeer(Held) -> IsBeer, Used (called first by DrinkHeld), LiftBeer, TickBeers and CleanBeers;
    call after SaveDrinks."""
    # ClaimBeer(): the finished serving's life portion (src/combat.js consume): offline Lives + COMBAT.portionLife, at most
    # MaxLives; in a shared room nothing (the web's server claim has no launcher request yet)
    g, _ = pp.function(bp, "ClaimBeer")
    player = pp.class_path(PLAYER)
    who = g.cast(g.pure(G + "GetPlayerCharacter", PlayerIndex=0), ["CastToCharacter"], u.Character.static_class(),
                 u.load_class(None, player))
    combat = g.pure("Actor:GetComponentByClass", target=who, ComponentClass=pp.class_path(COMBAT))
    alone = g.branch(_valid(g, combat))
    typed = pp.cast_component(g, combat, COMBAT)
    g.branch(g.op("Not_PreBool", A=g.pure(pp.class_path(COMBAT) + ":Online", typed, result="Yes")))
    g = _merge(g, [g.exec, alone], 0)
    g.set("Lives", g.op("Min", A=g.get("MaxLives", player, who),
                        B=g.op("Add_IntInt", A=g.get("Lives", player, who), B=g.get("PortionLife"))), player, who)
    g.set("BeerPortions", g.op("Add_IntInt", A=g.get("BeerPortions"), B=1))

    g, p = pp.function(bp, "DrinkBeer", [("Held", ACTOR)], [("IsBeer", pp.BOOL), ("Used", pp.BOOL)])
    g.set("Beer", g.pure(A + "Array_Find", TargetArray=g.get("Beers"), ItemToFind=p["Held"]))
    other = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Beer"), B=0))
    empty = g.branch(_all(g, g.op("Greater_DoubleDouble", A=_at(g, "BeerMl", g.get("Beer")), B=0.5),
                          g.op("Not_PreBool", A=_at(g, "BeerAway", g.get("Beer")))))
    now = g.pure(G + "GetTimeSeconds")
    busy = g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextSip")))
    gulp = g.op("Divide_DoubleDouble", A=_at(g, "BeerFull", g.get("Beer")), B=g.op("Conv_IntToDouble", InInt=g.get("BeerSips")))
    # BeerCan.onUse: canDrink = min(ml, gulp) goes to the portion; the gulp that drinks it all is `terminal`
    can = g.op("FMin", A=_at(g, "BeerMl", g.get("Beer")), B=gulp)
    drunk = _at(g, "BeerDrunk", g.get("Beer"))
    whole = g.op("Subtract_DoubleDouble", A=_at(g, "BeerFull", g.get("Beer")), B=EPS)
    g.set("BeerFinishes", _all(g, g.op("Less_DoubleDouble", A=drunk, B=whole),
                               g.op("GreaterEqual_DoubleDouble", A=g.op("Add_DoubleDouble", A=drunk, B=can), B=whole)))
    _put(g, "BeerDrunk", g.get("Beer"), g.op("FMin", A=_at(g, "BeerFull", g.get("Beer")),
                                              B=g.op("Add_DoubleDouble", A=drunk, B=can)))
    left = g.op("Subtract_DoubleDouble", A=_at(g, "BeerMl", g.get("Beer")), B=gulp)
    _put(g, "BeerMl", g.get("Beer"), g.op("SelectFloat", A=0.0, B=left, bPickA=g.op("Less_DoubleDouble", A=left, B=0.5)))
    g.set("BeerGulps", g.op("Add_IntInt", A=g.get("BeerGulps"), B=1))
    g = shared_mouth.send(g, "sip")
    g.set("NextSip", g.op("Add_DoubleDouble", A=g.pure(G + "GetTimeSeconds"), B=g.get("BeerCooldown")))
    g.set("SipThing", _at(g, "Beers", g.get("Beer")))
    g.set("SipIndex", g.op("Add_IntInt", A=g.get("Beer"), B=100))
    g.set("SipStart", g.pure(G + "GetTimeSeconds"))
    g.set("Gulped", False)
    g.set("SipDuration", ANIM_SECONDS)
    big = _at(g, "BeerLounge", g.get("Beer"))  # #3413
    g.set("SipVector", g.op("SelectVector", A=g.op("MakeVector", X=LOUNGE_OFFSET_CM[0], Y=LOUNGE_OFFSET_CM[1], Z=LOUNGE_OFFSET_CM[2]),
                            B=g.op("MakeVector", X=OFFSET_CM[0], Y=OFFSET_CM[1], Z=OFFSET_CM[2]), bPickA=big))
    g.set("SipPitch", g.op("SelectFloat", A=LOUNGE_TIP_DEGREES, B=TIP_DEGREES, bPickA=big))
    g.set("SipRoll", g.op("SelectFloat", A=LOUNGE_ROLL_DEGREES, B=ROLL_DEGREES, bPickA=big))
    g.run(me + "CountStat", Key="beer", Amount=1)
    g.run(me + "SaveDrinks")
    unfinished = g.branch(g.get("BeerFinishes"))
    g.run(me + "ClaimBeer")
    g.ret(IsBeer=True, Used=True)
    g.fork(unfinished, 700).ret(IsBeer=True, Used=True)
    g.fork(busy, 900).ret(IsBeer=True, Used=True)
    g.fork(empty, 1100).ret(IsBeer=True, Used=False)  # (an empty one has no use of its own: BeerCan.useLabel)
    g.fork(other, 1300).ret(IsBeer=False, Used=False)

    # LiftBeer(): the beer in the hand rides BEER_CAN.lift * (1 - ml / full) higher (BeerCan.tick), the sip's movement
    # (TickSip, which ran first this frame) on top
    g, _ = pp.function(bp, "LiftBeer")
    hand = g.get("Hand")
    g.branch(_valid(g, hand))
    held = g.get("Held", HAND, hand)
    g.branch(g.op("GreaterEqual_IntInt", A=held, B=0))
    thing = g.get("HeldActor", HAND, hand)
    g.set("Beer", g.pure(A + "Array_Find", TargetArray=g.get("Beers"), ItemToFind=thing))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Beer"), B=0))
    g.branch(g.op("Not_PreBool", A=_at(g, "BeerLounge", g.get("Beer"))))  # (#3413: Beer.tick lifts nothing)
    g.set("BeerLifted", g.op("Multiply_DoubleDouble", A=g.get("BeerLiftCm"), B=g.op("Subtract_DoubleDouble", A=1.0, B=g.op(
        "Divide_DoubleDouble", A=_at(g, "BeerMl", g.get("Beer")), B=g.op("FMax", A=_at(g, "BeerFull", g.get("Beer")), B=1.0)))))
    sipping = _all(g, g.op("GreaterEqual_IntInt", A=g.get("SipIndex"), B=0), g.op("EqualEqual_ObjectObject", A=g.get("SipThing"), B=thing))
    sip = g.op("Multiply_VectorFloat", A=g.get("SipVector"), B=g.op("SelectFloat", A=g.get("SipLift"), B=0.0, bPickA=sipping))
    g.run("Actor:K2_SetActorRelativeLocation", target=thing, bSweep=False, bTeleport=True, NewRelativeLocation=g.op(
        "Add_VectorVector", A=g.op("Add_VectorVector", A=g.item(g.get("HeldLocation", HAND, hand), held),
                                   B=g.op("MakeVector", X=0.0, Y=0.0, Z=g.get("BeerLifted"))), B=sip))

    # TickBeers(): empty = package waste; thrown = away until the fridge is opened again after being shut
    g, _ = pp.function(bp, "TickBeers")
    g.branch(g.get("Loaded"))
    g.run(me + "LiftBeer")
    value, index, done = g.loop(g.get("BeerMl"))
    g.branch(_valid(g, _at(g, "Beers", index)))  # (#3343: a balloon beer not registered yet)
    root = g.pure("Actor:K2_GetRootComponent", target=_at(g, "Beers", index))
    empty = _all(g, g.op("LessEqual_DoubleDouble", A=value, B=0.5), g.op("Not_PreBool", A=_at(g, "BeerAway", index)),
                 g.op("Not_PreBool", A=_at(g, "BeerLounge", index)))  # (#3413: a glass is no waste)
    full = g.branch(empty)
    name = g.op("SelectString", A="name:den tomma flaskan", B="name:den tomma burken", bPickA=_at(g, "BeerBottle", index))
    g.run(A + "Array_AddUnique", TargetArray=g.get("ComponentTags", TAGS, root), NewItem=PACKAGE)
    g.run(A + "Array_AddUnique", TargetArray=g.get("ComponentTags", TAGS, root), NewItem=g.pure(S + "Conv_StringToName", InString=name))
    f = g.fork(full, g.y + 300)
    f.run(A + "Array_RemoveItem", TargetArray=f.get("ComponentTags", TAGS, f.pure(
        "Actor:K2_GetRootComponent", target=_at(f, "Beers", index))), Item=PACKAGE)
    g.exec = done
    # thrown into a bin (BP_LundenWaste.Throws / LastThrown; the hand sends it home)
    waste_cls = u.load_class(None, waste)
    found = g.pure(G + "GetActorOfClass", ActorClass=waste)
    none = g.branch(_valid(g, found))
    bins = g.cast(found, ["CastToActor"], u.Actor.static_class(), waste_cls)
    seen = g.branch(g.op("NotEqual_IntInt", A=g.get("Throws", waste, bins), B=g.get("BeerThrows")))
    g.set("BeerThrows", g.get("Throws", waste, bins))
    g.set("Beer", g.pure(A + "Array_Find", TargetArray=g.get("Beers"), ItemToFind=g.get("LastThrown", waste, bins)))
    other = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Beer"), B=0))
    _put(g, "BeerAway", g.get("Beer"), True)
    _put(g, "BeerMl", g.get("Beer"), _at(g, "BeerFull", g.get("Beer")))
    _put(g, "BeerWas", g.get("Beer"), pp.out(g.run(me + "FridgeOpen"), "Open"))
    g.run(A + "Array_RemoveItem", TargetArray=g.get("ComponentTags", TAGS, g.pure(
        "Actor:K2_GetRootComponent", target=_at(g, "Beers", g.get("Beer")))), Item=PACKAGE)
    g.run(me + "SaveDrinks")
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in (g.exec, other, seen, none):
        pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")
    # back on the shelf the next time the fridge is opened after being shut (idle)
    value, index, done = g.loop(g.get("BeerAway"))
    g.branch(_all(g, value, g.op("Not_PreBool", A=_at(g, "BeerBalloon", index)),  # (#3343: the balloon restocks its own)
                  g.op("Not_PreBool", A=_at(g, "BeerLounge", index))))  # (#3413: served in the sofa)
    g.run(me + "ShowBeer", Index=index)
    open_ = pp.out(g.run(me + "FridgeOpen"), "Open")
    later = g.branch(_all(g, open_, g.op("Not_PreBool", A=_at(g, "BeerWas", index))))
    _put(g, "BeerAway", index, False)
    _put(g, "BeerDrunk", index, 0.0)  # (BeerCan.idle: newServing, a new portion)
    g.run(me + "ShowBeer", Index=index)
    g.run(me + "SaveDrinks")
    f = g.fork(later, g.y + 300)
    _put(f, "BeerWas", index, open_)

    # CleanBeers(): the cleaning codes (src/cheatclean.js cleanHome: every holdable with a wasteKind is discarded): each
    # empty beer is thrown away as BeerCan.discard (out of the hand to its home first), full again and away until the
    # fridge is next opened after being shut. Called by CleanUp (build_drinks.py).
    g, _ = pp.function(bp, "CleanBeers")
    value, index, done = g.loop(g.get("BeerMl"))
    g.branch(_all(g, g.op("LessEqual_DoubleDouble", A=value, B=0.5), g.op("Not_PreBool", A=_at(g, "BeerAway", index)),
                  _valid(g, _at(g, "Beers", index)), g.op("Not_PreBool", A=_at(g, "BeerLounge", index))))
    hand = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=HAND)
    no_hand = g.branch(_valid(g, hand))
    typed = pp.cast_component(g, hand, HAND.rsplit(".", 1)[0])
    held = g.get("Held", HAND, typed)
    other = g.branch(_all(g, g.op("GreaterEqual_IntInt", A=held, B=0),
                          g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", HAND, typed), B=_at(g, "Beers", index))))
    g.run(HAND + ":Release", typed, Location=g.item(g.get("HomeLocation", HAND, typed), held),
          Rotation=g.item(g.get("HomeRotation", HAND, typed), held), Returned=True)
    g = _merge(g, [g.exec, other, no_hand], 800)
    g.run(A + "Array_RemoveItem", TargetArray=g.get("ComponentTags", TAGS, g.pure(
        "Actor:K2_GetRootComponent", target=_at(g, "Beers", index))), Item=PACKAGE)
    _put(g, "BeerAway", index, True)
    _put(g, "BeerMl", index, _at(g, "BeerFull", index))
    _put(g, "BeerWas", index, pp.out(g.run(me + "FridgeOpen"), "Open"))
    g.set("BeerCleaned", g.op("Add_IntInt", A=g.get("BeerCleaned"), B=1))
    g.run(me + "ShowBeer", Index=index)
    g.exec = done
    g.run(me + "SaveDrinks")
