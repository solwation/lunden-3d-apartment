"""#2341: the living room's glasses in the shared room, part of BP_LundenDrinks (build_drinks.py).

The web shares world.things by index (main.js `things.forEach((it, i) => thingShare.register(`t${i}`, it, glassShare))`;
shared_thing_ids.py takes the index from export-drinks.js `thing`). BPC_LundenSharedThings moves them like any shared thing;
a glass's drink goes with it as src/thingcontents.js `drinkData`: `{"a":{"<kind>":<share of the glass>},"u":1}` (a three
decimal share of DRINKS.ml.glass, `u` while it was drunk from and not washed), nothing for an empty clean glass. Bottles
carry nothing (they never run dry).
  ShareData(Thing) -> Data   `\\t{…}` with the quotes as %22 (the launcher's bridge), '' for an empty clean glass and for
                             anything that is not one of the living room's glasses.
  ShareLoad(Thing, Data)     another player's drink in our glass (readDrink): the kinds Unreal pours (beer, wine, champagne,
                             whisky, milk, water) add up to the level and the largest gives the colour (a glass keeps one
                             kind, as build_drinks.py's deviation); coffee and unknown kinds are dropped. `u` makes a clean
                             glass used (BPC_LundenDishes level 1), none makes it clean. '' : empty and clean (load(item, null)).
  ShareOther(Thing, Other)   nothing: a glass another player holds is hidden at its home by BPC_LundenSharedThings.
"""
import player_parts as pp
import unreal as u

K, A, S, G = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "GameplayStatics:"
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
DISHES = pp.class_path("/Game/Lunden/Dishes/BPC_LundenDishes")
# drinks_wine.py GlassDrink (0 milk or water, 1 wine, 2 champagne, 3 whisky, 4 beer) by the web's DRINKS key; (key, kind, water)
KINDS = (("beer", 4, False), ("wine", 1, False), ("champagne", 2, False), ("whisky", 3, False), ("milk", 0, False),
         ("water", 0, True))
NAMES = ["milk", "wine", "champagne", "whisky", "beer"]  # the web's key of each GlassDrink (0: milk, or water by GlassWater)
Q = "%22"  # a quote as the bridge carries it (PresencePacket.EncodeName)
VARIABLES = {"ShareNames": pp.array(pp.STRING), "ShareText": pp.STRING, "ShareUsed": pp.BOOL, "ShareTotal": pp.REAL,
             "ShareBest": pp.REAL, "ShareKind": pp.INT, "ShareWater": pp.BOOL, "ShareAmount": pp.REAL, "ShareAt": pp.INT,
             "ShareItem": pp.INT}
DEFAULTS = {"ShareNames": NAMES}
FUNCTIONS = ("ShareData", "ShareLoad", "ShareOther")


def _merge(g, pins):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")


def _only_if(g, condition):
    """A side chain that runs when `condition`; call the returned join to go on in `g` either way."""
    skip = g.branch(condition)
    side = g.fork(g.exec, g.y + 250)

    def done():
        _merge(g, [side.exec, skip])
    g.exec = None
    return side, done


def _all(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def _cat(g, *parts):
    out = parts[0]
    for part in parts[1:]:
        out = g.pure(S + "Concat_StrStr", A=out, B=part)
    return out


def _put(g, array, index, item):
    g.run(A + "Array_Set", TargetArray=g.get(array), Index=index, Item=item, bSizeToFit=False)


def _dishes(g):
    """(side chain with the typed BPC_LundenDishes of the player's pawn, join)."""
    found = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=DISHES)
    side, done = _only_if(g, g.pure(K + "IsValid", Object=found))
    return side, pp.cast_component(side, found, DISHES.rsplit(".", 1)[0]), done


def build_functions(bp, me):
    """After FindGlass, ShowKind, SaveDrinks and UpdateDrinks."""
    # ShareData(Thing) -> Data
    g, p = pp.function(bp, "ShareData", [("Thing", ACTOR)], [("Data", pp.STRING)])
    g.set("ShareText", "")
    g.set("Found", pp.out(g.run(me + "FindGlass", Thing=p["Thing"]), "Index"))
    other = g.branch(_all(g, g.get("Loaded"), g.op("GreaterEqual_IntInt", A=g.get("Found"), B=g.get("LivingStart"))))
    found = g.get("Found")
    g.set("ShareUsed", False)
    side, dishes, done = _dishes(g)
    item = pp.out(side.run(DISHES + ":Find", target=dishes, Thing=p["Thing"]), "Index")
    side.set("ShareItem", item)
    side.set("ShareUsed", _all(side, side.op("GreaterEqual_IntInt", A=side.get("ShareItem"), B=0), side.op(
        "Greater_IntInt", A=side.item(side.get("Levels", DISHES, dishes), side.get("ShareItem")), B=0)))
    done()
    ml = g.item(g.get("GlassMl"), found)
    full = g.op("Greater_DoubleDouble", A=ml, B=0.5)
    kind = g.item(g.get("GlassDrink"), found)
    name = g.op("SelectString", A="water", B=g.item(g.get("ShareNames"), kind),
                bPickA=_all(g, g.op("EqualEqual_IntInt", A=kind, B=0), g.item(g.get("GlassWater"), found)))
    share = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.op("Round", A=g.op(
        "Multiply_DoubleDouble", A=g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=ml, B=g.get("GlassCap")), Min=0.0, Max=1.0),
        B=1000.0))), B=1000.0)
    drink = g.op("SelectString", A=_cat(g, f"{Q}a{Q}:{{{Q}", name, f"{Q}:", g.pure(S + "Conv_DoubleToString", InDouble=share), "}"),
                 B="", bPickA=full)
    used = g.op("SelectString", A=g.op("SelectString", A=f",{Q}u{Q}:1", B=f"{Q}u{Q}:1", bPickA=full), B="", bPickA=g.get("ShareUsed"))
    g.set("ShareText", g.op("SelectString", A=_cat(g, "\t{", drink, used, "}"), B="",
                            bPickA=g.op("BooleanOR", A=full, B=g.get("ShareUsed"))))
    g.ret(Data=g.get("ShareText"))
    g.fork(other, g.y + 600).ret(Data="")

    # ShareLoad(Thing, Data)
    g, p = pp.function(bp, "ShareLoad", [("Thing", ACTOR), ("Data", pp.STRING)])
    data = p["Data"]
    g.set("Found", pp.out(g.run(me + "FindGlass", Thing=p["Thing"]), "Index"))
    g.branch(_all(g, g.get("Loaded"), g.op("GreaterEqual_IntInt", A=g.get("Found"), B=g.get("LivingStart"))))
    for name, value in (("ShareTotal", 0.0), ("ShareBest", 0.0), ("ShareKind", 0), ("ShareWater", False)):
        g.set(name, value)
    for key, kind, water in KINDS:
        token = f"{Q}{key}{Q}:"
        g.set("ShareAt", g.pure(S + "FindSubstring", SearchIn=data, Substring=token, bUseCase=True, bSearchFromEnd=False,
                                StartPosition=-1))
        side, done = _only_if(g, g.op("GreaterEqual_IntInt", A=g.get("ShareAt"), B=0))
        # (the number runs to the next `,` or `}`, where the conversion stops)
        number = side.pure(S + "Conv_StringToDouble", InString=side.pure(
            S + "RightChop", SourceString=data, Count=side.op("Add_IntInt", A=side.get("ShareAt"), B=len(token))))
        side.set("ShareAmount", side.op("FClamp", Value=number, Min=0.0, Max=1.0))
        side.set("ShareTotal", side.op("Add_DoubleDouble", A=side.get("ShareTotal"), B=side.get("ShareAmount")))
        best, joined = _only_if(side, side.op("Greater_DoubleDouble", A=side.get("ShareAmount"), B=side.get("ShareBest")))
        best.set("ShareBest", best.get("ShareAmount"))
        best.set("ShareKind", kind)
        best.set("ShareWater", water)
        joined()
        done()
    found = g.get("Found")
    ml = g.op("Multiply_DoubleDouble", A=g.op("FMin", A=g.get("ShareTotal"), B=1.0), B=g.get("GlassCap"))
    g.set("ShareAmount", g.op("SelectFloat", A=ml, B=0.0, bPickA=g.op("Greater_DoubleDouble", A=ml, B=0.5)))
    there = g.op("Greater_DoubleDouble", A=g.get("ShareAmount"), B=0.0)
    _put(g, "GlassMl", found, g.get("ShareAmount"))
    _put(g, "GlassDrink", found, g.op("SelectInt", A=g.get("ShareKind"), B=0, bPickA=there))
    _put(g, "GlassWater", found, _all(g, there, g.get("ShareWater")))
    g.run(me + "ShowKind", Index=found)
    g.run(me + "SaveDrinks")
    g.run(me + "UpdateDrinks")
    # drunk from there: used here (a dirtier glass stays as it is); clean there: clean here
    used = g.pure(S + "Contains", SearchIn=data, Substring=f"{Q}u{Q}:1", bUseCase=True, bSearchFromEnd=False)
    side, dishes, done = _dishes(g)
    side.set("ShareItem", pp.out(side.run(DISHES + ":Find", target=dishes, Thing=p["Thing"]), "Index"))
    side.branch(side.op("GreaterEqual_IntInt", A=side.get("ShareItem"), B=0))
    level = side.item(side.get("Levels", DISHES, dishes), side.get("ShareItem"))
    side.branch(side.op("BooleanXOR", A=used, B=side.op("Greater_IntInt", A=level, B=0)))
    side.run(DISHES + ":Commit", target=dishes, Index=side.get("ShareItem"), Level=side.op("SelectInt", A=1, B=0, bPickA=used))
    done()

    # ShareOther(Thing, Other): nothing to do (hidden at home meanwhile by BPC_LundenSharedThings)
    pp.function(bp, "ShareOther", [("Thing", ACTOR), ("Other", pp.BOOL)])
