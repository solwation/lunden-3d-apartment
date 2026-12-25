"""Persist the kitchen's quantities and its active brew in the player SaveGame.

The hand's existing save owns placements. This actor saves the contents and
brew timer in the same profile, without restoring elapsed wall-clock time.
"""

import coffee_brew
import player_parts as pp


LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
MAP = "/Script/Engine.BlueprintMapLibrary:"
KL = "KismetStringLibrary:"
STATE_MAP = "KitchenValues"
FUNCTIONS = ("RestoreCoffee", "SaveCoffee", "CheckpointCoffee")
VARIABLES = {"Profile": pp.STRING, "NextSave": pp.REAL, "CoffeeLoaded": pp.BOOL}


def key(name):
    return "l1007.coffee." + name


def cup_key(g, index, part="cup."):
    """l1007.coffee.cup.<i>: the cup's fill; l1007.coffee.milk.<i> (#2913): the milk part of it (missing = none)."""
    return g.pure(KL + "Concat_StrStr", A=key(part), B=g.pure(KL + "Conv_IntToString", InInt=index))


def find(g, row, name):
    result = g.node_of(MAP + "Map_Find", TargetMap=row, Key=name)
    return pp.out(result, "Value")


def value_from_save(g, number, kind):
    if kind == pp.BOOL:
        return g.op("Greater_DoubleDouble", A=number, B=0.5)
    if kind == pp.INT:
        return g.op("Round", A=number)
    return number


def value_to_save(g, value, kind):
    if kind == pp.BOOL:
        return g.op("SelectFloat", A=1, B=0, bPickA=value)
    if kind == pp.INT:
        return g.op("Conv_IntToDouble", InInt=value)
    return value


def fit_whisky(g):
    """#2341: CupWhisky as long as CupAmounts. A Level_l1007_coffee built before the whisky (826187080) leaves the array
    empty, and every read logged "invalid index" each frame; the level is generated per checkout and can lag the Blueprint."""
    g.run("KismetArrayLibrary:Array_Resize", TargetArray=g.get("CupWhisky"),
          Size=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("CupAmounts")))


def restore(bp):
    g, _ = pp.function(bp, "RestoreCoffee")
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    row = g.get(STATE_MAP, SAVE, saved)
    for name, kind in coffee_brew.STATE.items():
        g.set(name, value_from_save(g, find(g, row, key(name)), kind))
    index_start = 0
    fit_whisky(g)
    cups = g.get("CupAmounts")
    count = g.pure("KismetArrayLibrary:Array_Length", TargetArray=cups)
    index, done = g.count(index_start, g.op("Subtract_IntInt", A=count, B=1))
    amount = find(g, row, cup_key(g, index))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=cups, Index=index, Item=amount, bSizeToFit=False)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("CupMilk"), Index=index,
          Item=g.op("FClamp", Value=find(g, row, cup_key(g, index, "milk.")), Min=0, Max=amount), bSizeToFit=False)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("CupWhisky"), Index=index,
          Item=g.op("FClamp", Value=find(g, row, cup_key(g, index, "whisky.")), Min=0, Max=amount), bSizeToFit=False)
    g.exec = done
    g.set("CoffeeLoaded", True)


def save(bp):
    g, _ = pp.function(bp, "SaveCoffee")
    g.branch(g.get("CoffeeLoaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure(KL + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    row = g.get(STATE_MAP, SAVE, saved)
    for name, kind in coffee_brew.STATE.items():
        g.run(MAP + "Map_Add", TargetMap=row, Key=key(name), Value=value_to_save(g, g.get(name), kind))
    amount, index, done = g.loop(g.get("CupAmounts"))
    g.run(MAP + "Map_Add", TargetMap=row, Key=cup_key(g, index), Value=amount)
    g.run(MAP + "Map_Add", TargetMap=row, Key=cup_key(g, index, "milk."), Value=g.item(g.get("CupMilk"), index))
    g.run(MAP + "Map_Add", TargetMap=row, Key=cup_key(g, index, "whisky."), Value=g.item(g.get("CupWhisky"), index))
    g.exec = done
    g.run(LIBRARY + ":WriteSave", Save=saved)


def checkpoint(bp, path):
    g, _ = pp.function(bp, "CheckpointCoffee")
    elapsed = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=elapsed, B=g.get("NextSave")))
    g.set("NextSave", g.op("Add_DoubleDouble", A=elapsed, B=1))
    g.run(path + ":SaveCoffee")


def build(bp):
    pp.variables(bp, VARIABLES)
    restore(bp)
    save(bp)
    checkpoint(bp, bp.generated_class().get_path_name())
