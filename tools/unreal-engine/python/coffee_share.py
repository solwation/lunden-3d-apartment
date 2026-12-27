"""#2775: the coffee cups and the jug in the shared room, part of BP_LundenCoffee (build_coffee.py).

The web shares its cups as `u<i>` (main.js `cups.cups.forEach((c, i) => thingShare.register(`u${i}`, c, cupShare))`; the
first CUPS.n are the cabinet's, which Unreal has as coffee-cup-1 ... -N) and the jug as `j0` (shared_thing_ids.py).
BPC_LundenSharedThings moves them like any shared thing; their home (the cabinet shelf, the machine's plate) keeps no
contents (`plainHome`). What stands elsewhere carries:
  ShareData(Thing) -> Data   a cup: src/thingcontents.js `cupData`, `\\t{"a":{"whisky":…,"milk":…,"coffee":…},"u":1,"h":…,"g":…}`
                             with the quotes as %22 (the launcher's bridge): the parts of CupAmounts (three decimals, over
                             0.005), `u` while BPC_LundenDishes has it soiled, the heat in half steps while it holds a drink,
                             and its pattern (the export's `design`). The jug: `{"f":…}`, its coffee in tenths, over 0.05.
                             '' for anything else.
  ShareLoad(Thing, Data)     another player's cup: coffee, milk and whisky (the drinks an Unreal cup holds; other kinds are
                             dropped, the sum at most a full cup), its heat, and `u` soiled / none clean (readCup). The
                             pattern stays the cup's own: Unreal's cups wear baked patterns. The jug: that much coffee ('' or
                             no `f`: the level stays, as the web's load).
  ShareOther(Thing, Other)   nothing: a thing another player holds is hidden at its home by BPC_LundenSharedThings.
"""
import player_parts as pp
import unreal as u

K, A, S, G = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "GameplayStatics:"
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
DISHES = pp.class_path("/Game/Lunden/Dishes/BPC_LundenDishes")
Q = "%22"  # a quote as the bridge carries it (PresencePacket.EncodeName)
PARTS = (("whisky", "CupWhisky"), ("milk", "CupMilk"))  # the parts of CupAmounts besides coffee (coffee_milk.py)
VARIABLES = {"CupDesigns": pp.array(pp.STRING), "ShareText": pp.STRING, "ShareIndex": pp.INT, "ShareAt": pp.INT,
             "ShareCoffee": pp.REAL, "ShareMilk": pp.REAL, "ShareWhisky": pp.REAL, "ShareItem": pp.INT,
             "ShareDrink": pp.BOOL}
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


def _rounded(g, value, steps):
    """value rounded to 1/steps, as text (FString::SanitizeFloat: "0.42", "1.0")."""
    return g.pure(S + "Conv_DoubleToString", InDouble=g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.op(
        "Round", A=g.op("Multiply_DoubleDouble", A=value, B=float(steps)))), B=float(steps)))


def _part(g, key, value):
    """`,"key":value` (three decimals) when value is over 0.005, else ''."""
    return g.op("SelectString", A=_cat(g, f",{Q}{key}{Q}:", _rounded(g, g.op("FMin", A=value, B=1.0), 1000)), B="",
                bPickA=g.op("Greater_DoubleDouble", A=value, B=0.005))


def _number(g, data, key):
    """(found pin, the number after `"key":` in data); the number runs to the next `,` or `}`, where the conversion stops."""
    token = f"{Q}{key}{Q}:"
    at = g.pure(S + "FindSubstring", SearchIn=data, Substring=token, bUseCase=True, bSearchFromEnd=False, StartPosition=-1)
    return (g.op("GreaterEqual_IntInt", A=at, B=0),
            g.pure(S + "Conv_StringToDouble", InString=g.pure(S + "RightChop", SourceString=data, Count=g.op("Add_IntInt", A=at, B=len(token)))))


def _dishes(g):
    """(side chain with the typed BPC_LundenDishes of the player's pawn, join)."""
    found = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=DISHES)
    side, done = _only_if(g, g.pure(K + "IsValid", Object=found))
    return side, pp.cast_component(side, found, DISHES.rsplit(".", 1)[0]), done


def build_functions(bp, me):
    """After ShowCup, SaveCoffee and UpdateCoffee."""
    # ShareData(Thing) -> Data
    g, p = pp.function(bp, "ShareData", [("Thing", ACTOR)], [("Data", pp.STRING)])
    thing = p["Thing"]
    cup = g.branch(g.op("EqualEqual_ObjectObject", A=thing, B=g.get("Jug")))
    full = g.op("Greater_DoubleDouble", A=g.get("JugCoffee"), B=0.05)
    g.ret(Data=g.op("SelectString", A=_cat(g, f"\t{{{Q}f{Q}:", _rounded(g, g.op("FMin", A=g.get("JugCoffee"), B=1.0), 10), "}"),
                    B="", bPickA=full))
    g = g.fork(cup, g.y + 400)
    g.set("ShareIndex", g.pure(A + "Array_Find", TargetArray=g.get("Cups"), ItemToFind=thing))
    other = g.branch(g.op("GreaterEqual_IntInt", A=g.get("ShareIndex"), B=0))
    i = g.get("ShareIndex")
    fill = g.op("FClamp", Value=g.item(g.get("CupAmounts"), i), Min=0.0, Max=1.0)
    milk = g.op("FClamp", Value=g.item(g.get("CupMilk"), i), Min=0.0, Max=fill)
    whisky = g.op("FClamp", Value=g.item(g.get("CupWhisky"), i), Min=0.0, Max=g.op("Subtract_DoubleDouble", A=fill, B=milk))
    coffee = g.op("Subtract_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=fill, B=milk), B=whisky)
    g.set("ShareText", _cat(g, _part(g, "whisky", whisky), _part(g, "milk", milk), _part(g, "coffee", coffee)))
    g.set("ShareDrink", g.pure(S + "NotEqual_StrStr", A=g.get("ShareText"), B=""))
    drink = g.get("ShareDrink")  # (a variable: ShareText grows below)
    g.set("ShareText", g.op("SelectString", A=_cat(g, f",{Q}a{Q}:{{", g.pure(S + "RightChop", SourceString=g.get("ShareText"), Count=1), "}"),
                            B="", bPickA=drink))
    side, dishes, done = _dishes(g)
    side.set("ShareItem", pp.out(side.run(DISHES + ":Find", target=dishes, Thing=thing), "Index"))
    side.branch(side.op("GreaterEqual_IntInt", A=side.get("ShareItem"), B=0))
    side.branch(side.op("Greater_IntInt", A=side.item(side.get("Levels", DISHES, dishes), side.get("ShareItem")), B=0))
    side.set("ShareText", _cat(side, side.get("ShareText"), f",{Q}u{Q}:1"))
    done()
    # the heat in half steps, only with a drink in it (drinkData), then the pattern (cupData: never left out)
    half = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.op("Round", A=g.op(
        "Multiply_DoubleDouble", A=g.op("FClamp", Value=g.item(g.get("CupHeat"), i), Min=0.0, Max=1.0), B=2.0))), B=2.0)
    heat = g.op("SelectString", A=_cat(g, f",{Q}h{Q}:", g.pure(S + "Conv_DoubleToString", InDouble=half)), B="",
                bPickA=_all(g, drink, g.op("Greater_DoubleDouble", A=half, B=0.01)))
    g.set("ShareText", _cat(g, g.get("ShareText"), heat, f",{Q}g{Q}:{Q}", g.item(g.get("CupDesigns"), i), Q))
    g.ret(Data=_cat(g, "\t{", g.pure(S + "RightChop", SourceString=g.get("ShareText"), Count=1), "}"))
    g.fork(other, g.y + 600).ret(Data="")

    # ShareLoad(Thing, Data)
    g, p = pp.function(bp, "ShareLoad", [("Thing", ACTOR), ("Data", pp.STRING)])
    thing, data = p["Thing"], p["Data"]
    cup = g.branch(g.op("EqualEqual_ObjectObject", A=thing, B=g.get("Jug")))
    found, number = _number(g, data, "f")
    g.branch(found)
    g.set("JugCoffee", g.op("FClamp", Value=number, Min=0.0, Max=1.0))
    g.run(me + "UpdateCoffee")
    g.run(me + "SaveCoffee")
    g = g.fork(cup, g.y + 500)
    g.set("ShareIndex", g.pure(A + "Array_Find", TargetArray=g.get("Cups"), ItemToFind=thing))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("ShareIndex"), B=0))
    # readDrink: each kind over 0.005 while the sum stays within a full cup, in the web's KINDS order (whisky, milk, coffee)
    for name in ("ShareWhisky", "ShareMilk", "ShareCoffee"):
        g.set(name, 0.0)
    total = lambda c: c.op("Add_DoubleDouble", A=c.op("Add_DoubleDouble", A=c.get("ShareWhisky"), B=c.get("ShareMilk")),  # noqa: E731
                           B=c.get("ShareCoffee"))
    for key, name in (("whisky", "ShareWhisky"), ("milk", "ShareMilk"), ("coffee", "ShareCoffee")):
        there, value = _number(g, data, key)
        side, done = _only_if(g, _all(g, there, g.op("Greater_DoubleDouble", A=value, B=0.005),
                                      g.op("LessEqual_DoubleDouble", A=g.op("Add_DoubleDouble", A=total(g), B=value), B=1.0005)))
        side.set(name, side.op("FMin", A=value, B=1.0))
        done()
    i = g.get("ShareIndex")
    fill = g.op("FMin", A=total(g), B=1.0)
    _put(g, "CupAmounts", i, fill)
    _put(g, "CupMilk", i, g.get("ShareMilk"))
    _put(g, "CupWhisky", i, g.get("ShareWhisky"))
    there, heat = _number(g, data, "h")
    _put(g, "CupHeat", i, g.op("SelectFloat", A=g.op("FClamp", Value=heat, Min=0.0, Max=1.0), B=0.0,
                               bPickA=_all(g, there, g.op("Greater_DoubleDouble", A=fill, B=0.0))))
    _put(g, "CupWas", i, g.get("ShareCoffee"))  # (load: coffeeWas / milkWas, so the loaded coffee does not heat it again)
    _put(g, "CupMilkWas", i, g.get("ShareMilk"))
    g.run(me + "ShowCup", Index=i)
    g.run(me + "SaveCoffee")
    # drunk from there: soiled here (a dirtier cup stays as it is); clean there: clean here
    used = g.pure(S + "Contains", SearchIn=data, Substring=f"{Q}u{Q}:1", bUseCase=True, bSearchFromEnd=False)
    side, dishes, done = _dishes(g)
    side.set("ShareItem", pp.out(side.run(DISHES + ":Find", target=dishes, Thing=thing), "Index"))
    side.branch(side.op("GreaterEqual_IntInt", A=side.get("ShareItem"), B=0))
    level = side.item(side.get("Levels", DISHES, dishes), side.get("ShareItem"))
    side.branch(side.op("BooleanXOR", A=used, B=side.op("Greater_IntInt", A=level, B=0)))
    side.run(DISHES + ":Commit", target=dishes, Index=side.get("ShareItem"), Level=side.op("SelectInt", A=1, B=0, bPickA=used))
    done()

    # ShareOther(Thing, Other): nothing to do (hidden at home meanwhile by BPC_LundenSharedThings)
    pp.function(bp, "ShareOther", [("Thing", ACTOR), ("Other", pp.BOOL)])
