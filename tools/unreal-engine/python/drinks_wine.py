"""#2341: the living room's glasses and bottles (src/things.js Glass / Bottle), part of BP_LundenDrinks (build_drinks.py).

BESTÅ's wine, champagne and whisky glasses are further drinking glasses of the drinks actor (indices from LivingStart),
with levels of their own inner profile. With a bottle (BESTÅ's whisky, the wine rack's) or a beer with something left in
the hand, E on such a glass standing out (not at its place in BESTÅ) pours up to the drink's level (DRINKS.pour.glass),
over DRINKS.secs with the bottle tipped; the bottles never run dry, a beer loses what it pours. E on a glass that already
has enough runs it over (#288): a splash on the surface beside it and penalties.spill. A click drinks DRINKS.sip of the
glass (the statistic of the drink), a glass back at its place in BESTÅ is empty and clean again (Glass.goHome), and it is
washed at the tap like the other glasses (the drinks actor pours out what is left first, BPC_LundenDishes washes).
Saved in KitchenValues `l1007.drinks.<glass id>.drink` (0 milk or water, else the index in DRINKS below).
Coffee cups (#2341): PourCup(Hit, Held) runs before PourWine: the jug on a full cup and the whisky bottle go to
BP_LundenCoffee.HeldIntoCup; a splash of whisky tips the bottle, a full cup runs over (#288, SpillAt, penalties.spill).
Deviations: a glass holds one kind for its colour (the web mixes), milk and water are not mixed with the alcoholic drinks
("Häll ut ... först"), no toast (Skåla), no dishwasher rack, the splash is one disc that the next spill moves.
"""
import math
from pathlib import Path
import re

import unreal as u

import coffee_milk
import player_parts as pp
from build_stats import penalize_function

K, A, S, G = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "GameplayStatics:"
M = "KismetMathLibrary:"
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
MATERIAL = pp.BP.get_object_reference_type(u.MaterialInterface.static_class())
WORDS = ["", "vin", "champagne", "whisky", "öl"]
THE = ["", "vinet", "champagnen", "whiskyn", "ölen"]  # src/dishes.js `the`
STATS = ["", "wine", "champagne", "whisky", "beer"]
BEER = 4
WHISKY = 3
COFFEE_LOOK, MILK_LOOK = 5, 6  # DrinkMaterials after the glasses' drinks: a cup run over with coffee or milk
COFFEE = "/Game/Lunden/Kitchen/BP_LundenCoffee"
OUT_CM = 3.0  # this far from its home a glass stands out (web: Holdable `placed`)
SPILL_AT_CM = 7.0  # main.js spill: the splash 7 cm from the glass towards the viewer
SPILL_CM = 8.0  # its size
MATERIALS = "/Game/Lunden/Kitchen/M_LundenGlass"  # + Wine / Champagne / Whisky / Beer
VARIABLES = {"LivingStart": pp.INT, "GlassNames": pp.array(pp.STRING), "GlassDrink": pp.array(pp.INT),
             "LivingOut": pp.array(pp.BOOL), "Bottles": pp.array(ACTOR), "BottleTags": pp.array(pp.NAME),
             "BottleKind": pp.array(pp.INT), "DrinkWords": pp.array(pp.STRING), "TheWords": pp.array(pp.STRING),
             "DrinkStats": pp.array(pp.STRING), "DrinkTargets": pp.array(pp.REAL), "DrinkAdds": pp.array(pp.REAL),
             "DrinkMaterials": pp.array(MATERIAL), "WineSipMl": pp.REAL, "WineSeconds": pp.REAL, "PourThing": ACTOR,
             "TiltThing": ACTOR, "PourDrink": pp.INT, "PourBeer": pp.INT, "PourLabel": pp.STRING, "PourTime": pp.REAL,
             "Splash": ACTOR, "Spills": pp.INT, "WinePours": pp.INT, "Kind": pp.INT, "BeerIndex": pp.INT,
             "Out": pp.BOOL, "Target": pp.REAL, "WineHint": pp.STRING,
             # the toast (#1222; BP_LundenNewYear sends it, new_year_flutes.py GlassToast)
             "ToastGlass": ACTOR, "RaiseThing": ACTOR, "RaiseStart": pp.REAL, "RaiseSeconds": pp.REAL, "Raising": pp.BOOL,
             "Raises": pp.INT}
FUNCTIONS = ("PenalizeScore", "WineKind", "StandsOut", "SpillAt", "Spill", "PourCup", "PourWine", "AfterSip", "TickHome", "HintWine", "LivingFilled", "Raise", "TickRaise")
DEFAULTS = {"RaiseStart": -100.0}
# things.js Glass.tick's toast: out and up with a small clink-jerk at the top (web metres x right, y up, z back -> cm
# forward, right, up in the camera's frame; rotation.z + 0.25 rad is Unreal's -Roll)
RAISE_CM = (14.0, 4.0, 10.0)
JERK_CM = 2.0
RAISE_ROLL = -14.324


def toast_raise():
    """TOAST.raise (s) from src/config.js."""
    config = (Path(__file__).resolve().parents[3] / "src/config.js").read_text(encoding="utf-8")
    found = re.search(r"TOAST = \{ every: [0-9.]+, raise: ([0-9.]+),", config)
    if not found:
        raise RuntimeError("TOAST.raise not found in src/config.js")
    return float(found.group(1))


def data(spec):
    """The level's values from measurements.json interaction.drinks (export-drinks.js)."""
    drinks = {d["kind"]: d for d in spec["drinks"]}
    order = STATS[1:]
    if sorted(drinks) != sorted(order):
        raise RuntimeError("DRINKS.pour.glass changed its alcoholic drinks (#2341)")
    bad = [b["id"] for b in spec["bottles"] if b["kind"] not in order]
    if bad:
        raise RuntimeError(f"Unknown bottle kind: {bad}")
    return {"drinks": [drinks[k] for k in order], "bottles": spec["bottles"], "sipMl": spec["livingSip"] * spec["livingMl"],
            "seconds": spec["livingSeconds"], "raise": toast_raise()}


def values(wine, names, living_start, material):
    """`material(path, colour, opacity)` builds a drink's translucent liquid."""
    drinks = wine["drinks"]
    liquids = [material(MATERIALS + d["kind"].capitalize(), f"{d['colour']:06x}", d["opacity"]) for d in drinks]
    n = len(names)
    return {"LivingStart": living_start, "GlassNames": names, "GlassDrink": [0] * n, "LivingOut": [False] * n,
            "BottleTags": [u.Name("carry:" + b["id"]) for b in wine["bottles"]],
            "BottleKind": [STATS.index(b["kind"]) for b in wine["bottles"]], "DrinkWords": WORDS, "TheWords": THE,
            "DrinkStats": STATS, "DrinkTargets": [0.0] + [float(d.get("to", 0.0)) for d in drinks],
            "DrinkAdds": [0.0] + [float(d.get("add", 0.0)) for d in drinks],
            "DrinkMaterials": [liquids[0]] + liquids + [
                material(MATERIALS + name, f"{coffee_milk.config()[key]:06x}", 1.0)
                for name, key in (("Coffee", "coffee"), ("Milk", "milk"))], "WineSipMl": float(wine["sipMl"]),
            "WineSeconds": float(wine["seconds"]), "RaiseSeconds": wine["raise"]}


def _valid(g, thing):
    return g.pure(K + "IsValid", Object=thing)


def _all(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def _put(g, array, index, item):
    g.run(A + "Array_Set", TargetArray=g.get(array), Index=index, Item=item, bSizeToFit=False)


def _cat(g, *parts):
    out = parts[0]
    for part in parts[1:]:
        out = g.pure(S + "Concat_StrStr", A=out, B=part)
    return out


def setup(g):
    """In Setup, before Loaded: the bottles by tag (their actors are what the hand holds)."""
    g.run(A + "Array_Clear", TargetArray=g.get("Bottles"))
    tag, _, done = g.loop(g.get("BottleTags"))
    boxes = g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=boxes), B=0))
    g.run(A + "Array_Add", TargetArray=g.get("Bottles"), NewItem=g.pure("Actor:GetAttachParentActor", target=g.item(boxes, 0)))
    g.exec = done
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Bottles")),
                  B=g.pure(A + "Array_Length", TargetArray=g.get("BottleTags"))))


def build_functions(bp, me, hand_path):
    """Call after the motion's functions (StartTilt) and the beers' (CountStat), before UseDrinks and DrinkHeld."""
    HAND = hand_path
    penalize_function(bp)

    # WineKind(Held): what the held thing pours into a glass: Kind (0 nothing), and BeerIndex when it is a beer
    g, p = pp.function(bp, "WineKind", [("Held", ACTOR)])
    g.set("Kind", 0)
    g.set("BeerIndex", -1)
    bottle = g.pure(A + "Array_Find", TargetArray=g.get("Bottles"), ItemToFind=p["Held"])
    other = g.branch(g.op("GreaterEqual_IntInt", A=bottle, B=0))
    g.set("Kind", g.item(g.get("BottleKind"), bottle))
    g = g.fork(other, 300)
    g.set("BeerIndex", g.pure(A + "Array_Find", TargetArray=g.get("Beers"), ItemToFind=p["Held"]))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("BeerIndex"), B=0))
    g.branch(_all(g, g.op("Greater_DoubleDouble", A=g.item(g.get("BeerMl"), g.get("BeerIndex")), B=0.5),
                  g.op("Not_PreBool", A=g.item(g.get("BeerAway"), g.get("BeerIndex")))))
    g.set("Kind", BEER)

    # StandsOut(Index): Out = the glass is away from its place (held in a hand, or set down somewhere)
    g, p = pp.function(bp, "StandsOut", [("Index", pp.INT)])
    g.set("Out", False)
    g.branch(_valid(g, g.get("Hand")))
    hand = g.get("Hand")
    item = g.pure(A + "Array_Find", TargetArray=g.get("ItemTags", HAND, hand),
                  ItemToFind=g.pure(S + "Conv_StringToName", InString=g.item(g.get("GlassIds"), p["Index"])))
    g.branch(g.op("GreaterEqual_IntInt", A=item, B=0))
    at = g.pure("Actor:K2_GetActorLocation", target=g.item(g.get("Glasses"), p["Index"]))
    far = g.pure(M + "Vector_Distance", V1=at, V2=g.item(g.get("HomeLocation", HAND, hand), item))
    g.set("Out", g.op("Greater_DoubleDouble", A=far, B=OUT_CM))

    # SpillAt(At, Look, Held): run over (#288): what is held tips, a splash beside the vessel, penalties.spill
    g, p = pp.function(bp, "SpillAt", [("At", pp.VEC), ("Look", MATERIAL), ("Held", ACTOR)])
    g.set("PourThing", p["Held"])
    g.set("PourTime", g.get("WineSeconds"))
    glass_at = p["At"]
    g.run(me + "StartTilt", At=glass_at)
    g.set("Spills", g.op("Add_IntInt", A=g.get("Spills"), B=1))
    g.run(me + "PenalizeScore", Key="spill")
    g.branch(_valid(g, g.get("Splash")))
    eye = g.pure("Actor:K2_GetActorLocation", target=g.pure(G + "GetPlayerCameraManager", PlayerIndex=0))
    to = g.pure(M + "Subtract_VectorVector", A=eye, B=glass_at)
    x, y, _ = [g.pure(M + "BreakVector", InVec=to, result=n) for n in ("X", "Y", "Z")]
    flat = g.pure(M + "Normal", A=g.op("MakeVector", X=x, Y=y, Z=0.0))
    # (#3311: a number straight on the B pin is dropped once A is wired: a typed literal)
    side = g.pure(M + "Multiply_VectorFloat", A=flat, B=g.pure("KismetSystemLibrary:MakeLiteralDouble", Value=SPILL_AT_CM))
    at = g.pure(M + "Add_VectorVector", A=g.pure(M + "Add_VectorVector", A=glass_at, B=side),
                B=g.op("MakeVector", X=0.0, Y=0.0, Z=0.15))
    g.run("Actor:K2_SetActorLocation", target=g.get("Splash"), NewLocation=at, bSweep=False, bTeleport=True)
    mesh = g.pure("Actor:GetComponentByClass", target=g.get("Splash"), ComponentClass="/Script/Engine.StaticMeshComponent")
    typed = g.cast(mesh, ["CastToStaticMeshComponent", "CastToPrimitiveComponent"], None)
    g.run("PrimitiveComponent:SetMaterial", typed, ElementIndex=0, Material=p["Look"])
    g.run("Actor:SetActorHiddenInGame", target=g.get("Splash"), bNewHidden=False)

    # Spill(Index, Kind, Held): a glass run over
    g, p = pp.function(bp, "Spill", [("Index", pp.INT), ("Drink", pp.INT), ("Held", ACTOR)])
    g.run(me + "SpillAt", At=g.pure("Actor:K2_GetActorLocation", target=g.item(g.get("Glasses"), p["Index"])),
          Look=g.item(g.get("DrinkMaterials"), p["Drink"]), Held=p["Held"])

    # PourCup(Hit, Held) -> Used: the jug on a full cup, the whisky bottle on any cup that stands out (#2341)
    coffee_cls = u.load_class(None, pp.class_path(COFFEE))
    g, p = pp.function(bp, "PourCup", [("Hit", ACTOR), ("Held", ACTOR)], [("Used", pp.BOOL)])
    g.branch(g.get("Loaded"))
    g.run(me + "WineKind", Held=p["Held"])
    found = g.pure(G + "GetActorOfClass", ActorClass=pp.class_path(COFFEE))
    g.branch(_valid(g, found))
    cups = g.cast(found, ["CastToActor"], u.Actor.static_class(), coffee_cls)
    into = g.run(pp.class_path(COFFEE) + ":HeldIntoCup", target=cups, Hit=p["Hit"], Held=p["Held"],
                 Whisky=g.op("EqualEqual_IntInt", A=g.get("Kind"), B=WHISKY))
    over = g.branch(pp.out(into, "Poured"))
    g.set("PourThing", p["Held"])
    g.set("PourTime", g.get("WineSeconds"))
    g.run(me + "StartTilt", At=pp.out(into, "At"))
    g.ret(Used=True)
    o = g.fork(over, 700)
    none = o.branch(pp.out(into, "Over"))
    o.run(me + "Refuse", Text=o.get("CupFullText"))  # Cup.blockedText, on the hint line
    o.run(me + "SpillAt", At=pp.out(into, "At"), Look=o.item(o.get("DrinkMaterials"), o.op(
        "SelectInt", A=WHISKY, B=COFFEE_LOOK, bPickA=o.op("EqualEqual_IntInt", A=o.get("Kind"), B=WHISKY))),
          Held=p["Held"])
    o.ret(Used=True)
    o.fork(none, 1000).ret(Used=False)

    # PourWine(Hit, Held) -> Used (from UseDrinks, the held thing not the carton)
    g, p = pp.function(bp, "PourWine", [("Hit", ACTOR), ("Held", ACTOR)], [("Used", pp.BOOL)])
    g.branch(g.get("Loaded"))
    g.run(me + "WineKind", Held=p["Held"])
    g.branch(g.op("Greater_IntInt", A=g.get("Kind"), B=0))
    g.set("Found", pp.out(g.run(me + "FindBox", Thing=p["Hit"]), "Index"))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=g.get("LivingStart")))
    g.run(me + "StandsOut", Index=g.get("Found"))
    g.branch(g.get("Out"))
    g.branch(g.op("Not_PreBool", A=_valid(g, g.pure("Actor:GetAttachParentActor", target=g.item(g.get("Glasses"), g.get("Found"))))))
    busy = g.branch(g.op("Less_IntInt", A=g.get("PourIndex"), B=0))
    ml = g.item(g.get("GlassMl"), g.get("Found"))
    plain = g.branch(g.op("Not_PreBool", A=_all(g, g.op("Greater_DoubleDouble", A=ml, B=0.5), g.op(
        "EqualEqual_IntInt", A=g.item(g.get("GlassDrink"), g.get("Found")), B=0))))
    cap = g.get("GlassCap")
    fill = g.op("Divide_DoubleDouble", A=g.item(g.get("GlassMl"), g.get("Found")), B=cap)
    add = g.item(g.get("DrinkAdds"), g.get("Kind"))
    g.set("Target", g.op("SelectFloat", A=g.op("Add_DoubleDouble", A=fill, B=add),
                         B=g.op("FMax", A=fill, B=g.item(g.get("DrinkTargets"), g.get("Kind"))),
                         bPickA=g.op("Greater_DoubleDouble", A=add, B=0.0)))
    g.set("PourGot", g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.op(
        "FMin", A=g.get("Target"), B=1.0), B=fill), B=cap))
    bottle = g.branch(g.op("EqualEqual_IntInt", A=g.get("Kind"), B=BEER))
    g.set("PourGot", g.op("FMin", A=g.get("PourGot"), B=g.item(g.get("BeerMl"), g.get("BeerIndex"))))
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    pp.link(g.exec, pp.inp(node, "execute"))
    pp.link(bottle, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")
    full = g.branch(g.op("Greater_DoubleDouble", A=g.get("PourGot"), B=g.op("Multiply_DoubleDouble", A=cap, B=0.005)))
    # the glass takes the colour of the drink there is most of
    keep = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("PourGot"), B=g.item(g.get("GlassMl"), g.get("Found"))))
    _put(g, "GlassDrink", g.get("Found"), g.get("Kind"))
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    pp.link(g.exec, pp.inp(node, "execute"))
    pp.link(keep, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")
    _put(g, "GlassWater", g.get("Found"), False)
    g.run(me + "ShowKind", Index=g.get("Found"))
    g.set("PourFrom", g.item(g.get("GlassMl"), g.get("Found")))
    g.set("PourStart", g.pure(G + "GetTimeSeconds"))
    g.set("PourThing", p["Held"])
    g.set("PourDrink", g.get("Kind"))
    g.set("PourBeer", g.get("BeerIndex"))
    g.set("PourTime", g.get("WineSeconds"))
    g.set("PourLabel", _cat(g, "Hälla ", g.item(g.get("DrinkWords"), g.get("Kind")), " i ",
                            g.item(g.get("GlassNames"), g.get("Found"))))
    g.set("PourIndex", g.get("Found"))
    g.set("WinePours", g.op("Add_IntInt", A=g.get("WinePours"), B=1))
    g.run(me + "StartTilt", At=g.pure("Actor:K2_GetActorLocation", target=g.item(g.get("Glasses"), g.get("Found"))))
    g.ret(Used=True)
    g.fork(busy, 1200).ret(Used=True)
    r = g.fork(plain, 1350)
    r.run(me + "Refuse", Text="Häll ut det som är i glaset först")
    r.ret(Used=True)
    r = g.fork(full, 1550)
    r.run(me + "Spill", Index=r.get("Found"), Drink=r.get("Kind"), Held=p["Held"])
    r.ret(Used=True)

    # AfterSip(Index): the drink's statistic; drunk up, the glass holds nothing again
    g, p = pp.function(bp, "AfterSip", [("Index", pp.INT)])
    drink = g.item(g.get("GlassDrink"), p["Index"])
    g.branch(g.op("Greater_IntInt", A=drink, B=0))
    g.run(me + "CountStat", Key=g.item(g.get("DrinkStats"), drink), Amount=1)
    g.branch(g.op("LessEqual_DoubleDouble", A=g.item(g.get("GlassMl"), p["Index"]), B=0.5))
    _put(g, "GlassDrink", p["Index"], 0)

    # TickHome(): a living room glass put back at its place in BESTÅ is empty and clean again (Glass.goHome)
    g, _ = pp.function(bp, "TickHome")
    g.branch(_all(g, g.get("Loaded"), _valid(g, g.get("Hand"))))
    _, index, _ = g.loop(g.get("Glasses"))
    g.branch(g.op("GreaterEqual_IntInt", A=index, B=g.get("LivingStart")))
    g.run(me + "StandsOut", Index=index)
    still = g.branch(_all(g, g.item(g.get("LivingOut"), index), g.op("Not_PreBool", A=g.get("Out"))))
    _put(g, "LivingOut", index, False)
    _put(g, "GlassMl", index, 0.0)
    _put(g, "GlassDrink", index, 0)
    _put(g, "GlassWater", index, False)
    g.run(me + "SaveDrinks")
    dishes_path = pp.class_path("/Game/Lunden/Dishes/BPC_LundenDishes")
    pawn = g.pure(G + "GetPlayerPawn", PlayerIndex=0)
    dishes = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=dishes_path)
    g.branch(_valid(g, dishes))
    typed = pp.cast_component(g, dishes, dishes_path.rsplit(".", 1)[0])
    item = pp.out(g.run(dishes_path + ":Find", target=typed, Thing=g.item(g.get("Glasses"), index)), "Index")
    g.branch(g.op("GreaterEqual_IntInt", A=item, B=0))
    g.run(dishes_path + ":Commit", target=typed, Index=item, Level=0)
    s = g.fork(still, 600)
    _put(s, "LivingOut", index, s.get("Out"))

    # HintWine(Held, Aimed): WineHint = the pour E would start, else empty
    g, p = pp.function(bp, "HintWine", [("Held", ACTOR), ("Aimed", pp.INT), ("Pad", pp.BOOL)])
    g.set("WineHint", "")
    g.run(me + "WineKind", Held=p["Held"])
    glassy = g.branch(g.op("GreaterEqual_IntInt", A=p["Aimed"], B=0))
    g.branch(g.op("GreaterEqual_IntInt", A=p["Aimed"], B=g.get("LivingStart")))
    g.branch(g.op("Greater_IntInt", A=g.get("Kind"), B=0))
    g.run(me + "StandsOut", Index=p["Aimed"])
    g.branch(g.get("Out"))
    g.branch(g.op("Not_PreBool", A=_valid(g, g.pure("Actor:GetAttachParentActor", target=g.item(g.get("Glasses"), p["Aimed"])))))
    g.set("WineHint", _cat(g, g.op("SelectString", A="Tryck X för att hälla ", B="Tryck E för att hälla ", bPickA=p["Pad"]),
                           g.item(g.get("DrinkWords"), g.get("Kind")), " i ", g.item(g.get("GlassNames"), p["Aimed"])))
    # the whisky bottle aimed at a coffee cup that stands out (cups.js verb / blockedText)
    c = g.fork(glassy, 900)
    c.branch(c.op("EqualEqual_IntInt", A=c.get("Kind"), B=WHISKY))
    found = c.pure(G + "GetActorOfClass", ActorClass=pp.class_path(COFFEE))
    c.branch(_valid(c, found))
    cups = c.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(COFFEE)))
    hit = c.get("HitActor", HAND, c.get("Hand"))
    at = c.pure(A + "Array_Find", TargetArray=c.get("CupBoxes", pp.class_path(COFFEE), cups), ItemToFind=hit)
    c.branch(c.op("GreaterEqual_IntInt", A=at, B=0))
    where = c.pure("Actor:K2_GetActorLocation", target=c.pure("Actor:GetAttachParentActor", target=hit))
    c.branch(c.op("Greater_DoubleDouble", A=c.pure(M + "Vector_Distance", V1=where, V2=c.item(
        c.get("CupHomes", pp.class_path(COFFEE), cups), at)), B=1.0))
    fill = c.item(c.get("CupAmounts", pp.class_path(COFFEE), cups), at)
    full = c.op("Greater_DoubleDouble", A=fill, B=0.995)
    # cups.js target.name: coffee and whisky in it (Contents.has, over 0.005 each) is "koppen med kaffekask" (#169)
    milk = c.op("FClamp", Value=c.item(c.get("CupMilk", pp.class_path(COFFEE), cups), at), Min=0, Max=fill)
    whisky = c.op("FClamp", Value=c.item(c.get("CupWhisky", pp.class_path(COFFEE), cups), at), Min=0,
                  Max=c.op("Subtract_DoubleDouble", A=fill, B=milk))
    black = c.op("Subtract_DoubleDouble", A=c.op("Subtract_DoubleDouble", A=fill, B=milk), B=whisky)
    kask = c.op("BooleanAND", A=c.op("Greater_DoubleDouble", A=black, B=0.005),
                B=c.op("Greater_DoubleDouble", A=whisky, B=0.005))
    name = c.op("SelectString", A="koppen med kaffekask", B="koppen", bPickA=kask)
    c.set("WineHint", c.op("SelectString", A="Koppen är full", B=_cat(c, c.op(
        "SelectString", A="Tryck X för att hälla whisky i ", B="Tryck E för att hälla whisky i ",
        bPickA=p["Pad"]), name), bPickA=full))

    # LivingFilled(Thing): a living room glass with something in it (the dishwasher takes it empty only)
    g, p = pp.function(bp, "LivingFilled", [("Thing", ACTOR)], [("Yes", pp.BOOL)])
    g.set("Found", pp.out(g.run(me + "FindGlass", Thing=p["Thing"]), "Index"))
    other = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=g.get("LivingStart")))
    g.ret(Yes=g.op("Greater_DoubleDouble", A=g.item(g.get("GlassMl"), g.get("Found")), B=0.5))
    g.fork(other, 400).ret(Yes=False)

    # Raise(): the toast's raise of the glass in the hand (Glass.useAlt)
    g, _ = pp.function(bp, "Raise")
    g.branch(_valid(g, g.get("ToastGlass")))
    g.set("RaiseThing", g.get("ToastGlass"))
    g.set("RaiseStart", g.pure(G + "GetTimeSeconds"))
    g.set("Raising", True)
    g.set("Raises", g.op("Add_IntInt", A=g.get("Raises"), B=1))

    # TickRaise(): ToastGlass = the living room glass in the hand (else none); a toast lifts it out and up and back
    g, _ = pp.function(bp, "TickRaise")
    g.branch(_all(g, g.get("Loaded"), _valid(g, g.get("Hand"))))
    hand = g.get("Hand")
    g.set("ToastGlass", None)
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Held", HAND, hand), B=0))
    g.set("Found", pp.out(g.run(me + "FindGlass", Thing=g.get("HeldActor", HAND, hand)), "Index"))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=g.get("LivingStart")))
    g.set("ToastGlass", g.get("HeldActor", HAND, hand))
    g.branch(_all(g, g.get("Raising"), g.op("EqualEqual_ObjectObject", A=g.get("RaiseThing"), B=g.get("ToastGlass")),
                  g.op("Less_IntInt", A=g.get("SipIndex"), B=0)))
    k = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op(
        "Subtract_DoubleDouble", A=g.pure(G + "GetTimeSeconds"), B=g.get("RaiseStart")),
        B=g.op("FMax", A=g.get("RaiseSeconds"), B=0.01)), Min=0, Max=1)
    lift = g.op("Sin", A=g.op("Multiply_DoubleDouble", A=k, B=math.pi))
    left = g.op("Subtract_DoubleDouble", A=1.0, B=k)
    jerk = g.op("SelectFloat", A=JERK_CM, B=0.0, bPickA=g.op(
        "BooleanAND", A=g.op("Greater_DoubleDouble", A=left, B=0.4), B=g.op("Less_DoubleDouble", A=left, B=0.55)))
    offset = g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=lift, B=RAISE_CM[0]),
                  Y=g.op("Multiply_DoubleDouble", A=lift, B=RAISE_CM[1]),
                  Z=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=lift, B=RAISE_CM[2]), B=jerk))
    index = g.get("Held", HAND, hand)
    g.run("Actor:K2_SetActorRelativeLocation", target=g.get("ToastGlass"), bSweep=False, bTeleport=True,
          NewRelativeLocation=g.op("Add_VectorVector", A=g.item(g.get("HeldLocation", HAND, hand), index), B=offset))
    g.run("Actor:K2_SetActorRelativeRotation", target=g.get("ToastGlass"), bSweep=False, bTeleport=True,
          NewRelativeRotation=g.op("ComposeRotators", A=g.item(g.get("HeldRotation", HAND, hand), index),
                                   B=g.op("MakeRotator", Roll=g.op("Multiply_DoubleDouble", A=lift, B=RAISE_ROLL))))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=k, B=1.0))
    g.set("Raising", False)
