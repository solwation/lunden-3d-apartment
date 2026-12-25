"""#2341: drinking the beers from the fridge's shelf (src/beercan.js), part of BP_LundenDrinks (build_drinks.py).

The beers are carry things of the export (furn_fridge_beer_<i>, data/beer-shelf-default.json). With one in the hand a click
or the pad's RT takes a gulp: a fifth of its millilitres (BEER_CAN.sips), BEER_CAN.cooldown apart, the hand up to the mouth
and tipped (BeerCan.tick), sfx.gulp, the room's sip and the statistic `beer`. Empty it is package waste under the web's
name ("den tomma burken" / "den tomma flaskan"); thrown away it is gone, hidden and out of reach, until the fridge is next
opened after being shut, when a full one stands on its shelf again (discard / idle).
Saved in KitchenValues `l1007.drinks.beer<i>` (ml; missing = full) and `l1007.drinks.beer<i>.away`.
Pouring it into a glass: drinks_wine.py. Not ported: the lighter beer riding higher in the hand, the beer's life portion, the
cleaning codes throwing away the empties.
"""
import json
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
             "BeerGulps": pp.INT, "BeerThrows": pp.INT, "Beer": pp.INT}
FUNCTIONS = ("CountStat", "ShowBeer", "DrinkBeer", "TickBeers")


def data(repo, items):
    """The level's values: the beers in the export's carry order with their millilitres and kind, and BEER_CAN."""
    shelf = json.loads((repo / "data/beer-shelf-default.json").read_text(encoding="utf-8"))["beers"]
    by_name = {b["name"]: b for b in shelf}
    rows = [i for i in items if i["id"].startswith("furn_fridge_beer_")]
    config = (repo / "src/config.js").read_text(encoding="utf-8")
    can = re.search(r"BEER_CAN = \{ held: \{[^}]*\}, sips: (\d+), lift: [0-9.]+, cooldown: ([0-9.]+) \}", config)
    if not can or not rows or any(r["name"] not in by_name for r in rows):
        raise RuntimeError("The beers differ from data/beer-shelf-default.json or src/config.js BEER_CAN (#2341)")
    return {"ids": [r["id"] for r in rows], "ml": [float(by_name[r["name"]]["ml"]) for r in rows],
            "bottle": [by_name[r["name"]]["type"] != "can" for r in rows], "sips": int(can.group(1)), "cooldown": float(can.group(2))}


def values(beers):
    n = len(beers["ids"])
    return {"BeerTags": [u.Name("carry:" + i) for i in beers["ids"]], "BeerMl": beers["ml"], "BeerFull": beers["ml"],
            "BeerBottle": beers["bottle"], "BeerAway": [False] * n, "BeerWas": [False] * n,
            "BeerSips": beers["sips"], "BeerCooldown": beers["cooldown"]}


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


def _key(g, index, suffix=""):
    key = g.pure(S + "Concat_StrStr", A=KEY, B=g.pure(S + "Conv_IntToString", InInt=index))
    return g.pure(S + "Concat_StrStr", A=key, B=suffix) if suffix else key


def setup(g):
    """In Setup, before Loaded: the beers and their grab boxes by tag (the interaction level may stream in later)."""
    g.run(A + "Array_Clear", TargetArray=g.get("BeerBoxes"))
    g.run(A + "Array_Clear", TargetArray=g.get("Beers"))
    tag, _, done = g.loop(g.get("BeerTags"))
    boxes = g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=boxes), B=0))
    g.run(A + "Array_Add", TargetArray=g.get("BeerBoxes"), NewItem=g.item(boxes, 0))
    g.run(A + "Array_Add", TargetArray=g.get("Beers"), NewItem=g.pure("Actor:GetAttachParentActor", target=g.item(boxes, 0)))
    g.exec = done
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Beers")),
                  B=g.pure(A + "Array_Length", TargetArray=g.get("BeerTags"))))


def restore(g, me, values_pin):
    """In Setup, with the profile's KitchenValues."""
    _, index, done = g.loop(g.get("BeerTags"))
    found = g.node_of(MAP + "Map_Find", TargetMap=values_pin, Key=_key(g, index))
    _put(g, "BeerMl", index, g.op("FClamp", Value=g.op("SelectFloat", A=pp.out(found, "Value"), B=_at(g, "BeerFull", index),
                                                        bPickA=pp.out(found, "ReturnValue")), Min=0, Max=_at(g, "BeerFull", index)))
    away = g.node_of(MAP + "Map_Find", TargetMap=values_pin, Key=_key(g, index, ".away"))
    _put(g, "BeerAway", index, g.op("Greater_DoubleDouble", A=pp.out(away, "Value"), B=0.5))
    _put(g, "BeerWas", index, pp.out(g.run(me + "FridgeOpen"), "Open"))
    g.run(me + "ShowBeer", Index=index)
    g.exec = done


def save(g, values_pin):
    """In SaveDrinks."""
    value, index, done = g.loop(g.get("BeerMl"))
    g.run(MAP + "Map_Add", TargetMap=values_pin, Key=_key(g, index), Value=value)
    g.run(MAP + "Map_Add", TargetMap=values_pin, Key=_key(g, index, ".away"),
          Value=g.op("SelectFloat", A=1.0, B=0.0, bPickA=_at(g, "BeerAway", index)))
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
    """DrinkBeer(Held) -> IsBeer, Used (called first by DrinkHeld) and TickBeers; call after SaveDrinks."""
    g, p = pp.function(bp, "DrinkBeer", [("Held", ACTOR)], [("IsBeer", pp.BOOL), ("Used", pp.BOOL)])
    g.set("Beer", g.pure(A + "Array_Find", TargetArray=g.get("Beers"), ItemToFind=p["Held"]))
    other = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Beer"), B=0))
    empty = g.branch(_all(g, g.op("Greater_DoubleDouble", A=_at(g, "BeerMl", g.get("Beer")), B=0.5),
                          g.op("Not_PreBool", A=_at(g, "BeerAway", g.get("Beer")))))
    now = g.pure(G + "GetTimeSeconds")
    busy = g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextSip")))
    left = g.op("Subtract_DoubleDouble", A=_at(g, "BeerMl", g.get("Beer")), B=g.op(
        "Divide_DoubleDouble", A=_at(g, "BeerFull", g.get("Beer")), B=g.op("Conv_IntToDouble", InInt=g.get("BeerSips"))))
    _put(g, "BeerMl", g.get("Beer"), g.op("SelectFloat", A=0.0, B=left, bPickA=g.op("Less_DoubleDouble", A=left, B=0.5)))
    g.set("BeerGulps", g.op("Add_IntInt", A=g.get("BeerGulps"), B=1))
    g = shared_mouth.send(g, "sip")
    g.set("NextSip", g.op("Add_DoubleDouble", A=g.pure(G + "GetTimeSeconds"), B=g.get("BeerCooldown")))
    g.set("SipThing", _at(g, "Beers", g.get("Beer")))
    g.set("SipIndex", g.op("Add_IntInt", A=g.get("Beer"), B=100))
    g.set("SipStart", g.pure(G + "GetTimeSeconds"))
    g.set("Gulped", False)
    g.set("SipDuration", ANIM_SECONDS)
    g.set("SipVector", g.op("MakeVector", X=OFFSET_CM[0], Y=OFFSET_CM[1], Z=OFFSET_CM[2]))
    g.set("SipPitch", TIP_DEGREES)
    g.set("SipRoll", ROLL_DEGREES)
    g.run(me + "CountStat", Key="beer", Amount=1)
    g.run(me + "SaveDrinks")
    g.ret(IsBeer=True, Used=True)
    g.fork(busy, 900).ret(IsBeer=True, Used=True)
    g.fork(empty, 1100).ret(IsBeer=True, Used=False)  # (an empty one has no use of its own: BeerCan.useLabel)
    g.fork(other, 1300).ret(IsBeer=False, Used=False)

    # TickBeers(): empty = package waste; thrown = away until the fridge is opened again after being shut
    g, _ = pp.function(bp, "TickBeers")
    g.branch(g.get("Loaded"))
    value, index, done = g.loop(g.get("BeerMl"))
    root = g.pure("Actor:K2_GetRootComponent", target=_at(g, "Beers", index))
    empty = _all(g, g.op("LessEqual_DoubleDouble", A=value, B=0.5), g.op("Not_PreBool", A=_at(g, "BeerAway", index)))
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
    g.branch(value)
    g.run(me + "ShowBeer", Index=index)
    open_ = pp.out(g.run(me + "FridgeOpen"), "Open")
    later = g.branch(_all(g, open_, g.op("Not_PreBool", A=_at(g, "BeerWas", index))))
    _put(g, "BeerAway", index, False)
    g.run(me + "ShowBeer", Index=index)
    g.run(me + "SaveDrinks")
    f = g.fork(later, g.y + 300)
    _put(f, "BeerWas", index, open_)
