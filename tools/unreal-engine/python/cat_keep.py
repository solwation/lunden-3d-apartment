"""#2344: src/keep.js `cat` for BP_LundenIndoorCat (build_indoor_cats.py): the ordinary cat that sits or sleeps somewhere is
still there after a restart, the same breed, coat, age and name, where it was. As on the web a cat walking off, just put
down or in the arms is not kept, and a kept cat comes back awake and sitting. The record lives in the active player's
KitchenValues (keys PREFIX*; Återställ hemmet clears them, as the web's reset); the name and the door it came through are
strings, so they are the tail of their own keys. Written when something changes, looked at every EVERY s (the web saves the
home about that often).
"""
import unreal as u

import player_parts as pp
from build_network_peers import local_value

SAVE_LIB = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE_CLASS = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
MAPS = "/Script/Engine.BlueprintMapLibrary:"
TEXT = "KismetStringLibrary:"
PREFIX = "l1007.cat."
NAME_KEY, DOOR_KEY = PREFIX + "name:", PREFIX + "door:"
EVERY = 1.0  # s between looks (web: the home is saved about every 2 s)
IGNORED_STEP = 5.0  # s: the ignored-time (keep.js `i`) is rewritten this coarsely
NUMBERS = ("have", "breed", "coat", "kitten", "x", "y", "z", "yaw", "on", "shut", "seen", "photo", "ignored", "out")
VARIABLES = {"KeepLoaded": pp.BOOL, "KeepT": pp.REAL, "KeptSig": pp.STRING, "KeptNameKey": pp.STRING, "KeptDoorKey": pp.STRING,
             "KeptFigure": pp.INT, "Keeps": pp.INT, "Restores": pp.INT}
FUNCTIONS = ("CatKeepable", "CatSignature", "WriteCat", "KeepCat", "RestoreCat", "KeepStep")


def build(bp, me, figure_actor, wash):
    op = lambda g, name, **args: g.op(name, **args)  # noqa: E731
    save_type = pp.BP.get_object_reference_type(u.load_class(None, SAVE_CLASS))

    def concat(g, a, b):
        return g.pure(TEXT + "Concat_StrStr", A=a, B=b)

    def load(g):
        return local_value(g, "Saved", save_type, g.pure(SAVE_LIB + ":LoadSave", result="Save"))

    def valid(g, obj):
        return g.pure("KismetSystemLibrary:IsValid", Object=obj)

    def flag(g, value):
        return op(g, "SelectFloat", A=1.0, B=0.0, bPickA=value)

    def parts(g):
        at = g.node_of("KismetMathLibrary:BreakVector", InVec=g.pure("Actor:K2_GetActorLocation", figure_actor(g)))
        turn = g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", figure_actor(g)))
        return pp.out(at, "X"), pp.out(at, "Y"), pp.out(at, "Z"), pp.out(turn, "Yaw")

    # CatKeepable: keep.js save()'s "not while leaving, just put down or held"
    g, _ = pp.function(bp, "CatKeepable", outputs=[("Keep", pp.BOOL)], pure=True)
    keep = op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0)
    for name in ("Leaving", "Released", "Carried"):
        keep = op(g, "BooleanAND", A=keep, B=op(g, "Not_PreBool", A=g.get(name)))
    g.ret(Keep=op(g, "BooleanAND", A=keep, B=g.get("Visible")))

    # CatSignature: what a write would hold, "" for nothing
    g, _ = pp.function(bp, "CatSignature", outputs=[("Sig", pp.STRING)])
    nothing = g.branch(g.pure(me + "CatKeepable", result="Keep"))
    x, y, z, yaw = parts(g)
    number = lambda v: g.pure(TEXT + "Conv_IntToString", InInt=v)  # noqa: E731
    floor = lambda v: number(op(g, "FFloor", A=v))  # noqa: E731
    sig = g.get("CatName")
    for piece in (number(g.get("Figure")), g.get("CatDoor"), number(g.get("On")), floor(flag(g, g.get("ClosedSince"))),
                  floor(flag(g, g.get("MieleSeen"))), floor(flag(g, g.get("PhotoDone"))), floor(x), floor(y), floor(z), floor(yaw),
                  floor(op(g, "Divide_DoubleDouble", A=g.get("Ignored"), B=IGNORED_STEP)), floor(flag(g, g.get("Outdoor")))):
        sig = concat(g, concat(g, sig, "|"), piece)
    g.ret(Sig=sig)
    g.fork(nothing, 500).ret(Sig="")

    # WriteCat: the record as the cat is now (have 0: none)
    g, _ = pp.function(bp, "WriteCat")
    saved = load(g)
    g.branch(valid(g, saved))
    values = lambda: g.get("KitchenValues", SAVE_CLASS, saved)  # noqa: E731
    for key in ("KeptNameKey", "KeptDoorKey"):
        g.run(MAPS + "Map_Remove", TargetMap=values(), Key=g.get(key))
    keepable = g.pure(me + "CatKeepable", result="Keep")
    g.run(MAPS + "Map_Add", TargetMap=values(), Key=PREFIX + "have", Value=flag(g, keepable))
    gone = g.branch(g.pure(me + "CatKeepable", result="Keep"))
    x, y, z, yaw = parts(g)
    figure = g.get("Figure")
    real = lambda v: op(g, "Conv_IntToDouble", InInt=v)  # noqa: E731
    row = {"breed": real(g.item(g.get("WebBreed"), figure)), "coat": real(g.item(g.get("WebCoat"), figure)),
           "kitten": flag(g, g.get("IsKitten")), "x": x, "y": y, "z": z, "yaw": yaw, "on": real(g.get("On")),
           "shut": flag(g, g.get("ClosedSince")), "seen": flag(g, g.get("MieleSeen")), "photo": flag(g, g.get("PhotoDone")),
           "ignored": g.get("Ignored"),  # keep.js `out`: put down outdoors (#1287), stays
           "out": flag(g, op(g, "BooleanAND", A=g.get("Outdoor"), B=op(g, "Greater_IntInt", A=g.get("On"), B=0)))}
    assert set(row) | {"have"} == set(NUMBERS)
    for field, value in row.items():
        g.run(MAPS + "Map_Add", TargetMap=values(), Key=PREFIX + field, Value=value)
    g.set("KeptNameKey", concat(g, NAME_KEY, g.get("CatName")))
    g.set("KeptDoorKey", concat(g, DOOR_KEY, g.get("CatDoor")))
    for key in ("KeptNameKey", "KeptDoorKey"):
        g.run(MAPS + "Map_Add", TargetMap=values(), Key=g.get(key), Value=1.0)
    g.run(SAVE_LIB + ":WriteSave", Save=saved)
    g.set("Keeps", op(g, "Add_IntInt", A=g.get("Keeps"), B=1))
    e = g.fork(gone, 600)
    e.run(SAVE_LIB + ":WriteSave", Save=saved)
    e.set("Keeps", op(e, "Add_IntInt", A=e.get("Keeps"), B=1))

    # KeepCat: write when it differs from what was last written
    g, _ = pp.function(bp, "KeepCat")
    now = g.node_of(me + "CatSignature")
    g.branch(g.pure(TEXT + "NotEqual_StrStr", A=pp.out(now, "Sig"), B=g.get("KeptSig")))
    g.set("KeptSig", pp.out(now, "Sig"))
    g.run(me + "WriteCat")

    # RestoreCat: keep.js load()
    g, _ = pp.function(bp, "RestoreCat")
    g.set("KeepLoaded", True)
    # #3409: the saved switch may already have run before the cat's first tick.
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(valid(g, pc))
    g.branch(op(g, "Not_PreBool", A=g.pure("Actor:ActorHasTag", pc, Tag="lunden:furniture-off")))
    saved = load(g)
    g.branch(valid(g, saved))

    g.branch(op(g, "Greater_DoubleDouble", A=_field(g, saved, "have"), B=0.5))
    g.set("KeptSig", "restored")  # there is a record: the first look writes, also when the cat already walks off
    keys = local_value(g, "Keys", pp.array(pp.STRING), g.pure(MAPS + "Map_Keys", TargetMap=g.get("KitchenValues", SAVE_CLASS, saved), result="Keys"))
    key, _, done = g.loop(keys)
    for name, prefix in (("KeptNameKey", NAME_KEY), ("KeptDoorKey", DOOR_KEY)):
        g.set(name, op(g, "SelectString", A=key, B=g.get(name), bPickA=g.pure(TEXT + "StartsWith", SourceString=key, InPrefix=prefix)))
    f = g.fork(done, g.y + 400)
    f.set("KeptFigure", -1)
    breed, index, found = f.loop(f.get("WebBreed"))
    same = op(f, "BooleanAND", A=op(f, "EqualEqual_IntInt", A=breed, B=op(f, "Round", A=_field(f, saved, "breed"))),
              B=op(f, "EqualEqual_IntInt", A=f.item(f.get("WebCoat"), index), B=op(f, "Round", A=_field(f, saved, "coat"))))
    age = op(f, "EqualEqual_BoolBool", A=f.item(f.get("FigureKitten"), index),
             B=op(f, "Greater_DoubleDouble", A=_field(f, saved, "kitten"), B=0.5))
    f.branch(op(f, "BooleanAND", A=same, B=age))
    f.set("KeptFigure", index)
    a = f.fork(found, f.y + 500)
    a.branch(op(a, "GreaterEqual_IntInt", A=a.get("KeptFigure"), B=0))
    num = lambda name: _field(a, saved, name)  # noqa: E731
    on = lambda name: op(a, "Greater_DoubleDouble", A=num(name), B=0.5)  # noqa: E731
    chop = lambda key_, prefix: a.pure(TEXT + "RightChop", SourceString=a.get(key_), Count=len(prefix))  # noqa: E731
    a.set("Figure", a.get("KeptFigure"))
    a.set("CatName", chop("KeptNameKey", NAME_KEY))
    a.set("CatDoor", chop("KeptDoorKey", DOOR_KEY))
    a.set("IsKitten", a.item(a.get("FigureKitten"), a.get("Figure")))
    a.set("IsMiele", op(a, "EqualEqual_IntInt", A=a.get("Figure"), B=a.get("MieleIndex")))
    a.set("MieleLock", a.get("IsMiele"))
    a.set("On", op(a, "Round", A=num("on")))
    a.set("ClosedSince", on("shut"))
    a.set("MieleSeen", on("seen"))
    a.set("PhotoDone", on("photo"))
    a.set("Ignored", num("ignored"))
    a.set("Outdoor", on("out"))
    where = op(a, "MakeVector", X=num("x"), Y=num("y"), Z=num("z"))
    a.run("Actor:K2_SetActorLocationAndRotation", figure_actor(a), NewLocation=where,
          NewRotation=op(a, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=num("yaw")), bSweep=False, bTeleport=True)
    a.run("Actor:SetActorHiddenInGame", figure_actor(a), bNewHidden=False)
    for name, value in (("Visible", True), ("Rest", 0), ("Waking", False), ("Leaving", False), ("Block", -1), ("Clip", -1),
                        ("FishPhase", 0), ("OutdoorCat", "")):
        a.set(name, value)
    a.set("NextMeow", op(a, "RandomFloatInRange", Min=2.0, Max=5.0))  # keep.js: 2 + random * 3
    a.set("TailWait", op(a, "RandomFloatInRange", Min=a.get("TailEveryMin"), Max=a.get("TailEveryMax")))
    a.run(me + "PlayClip", Index=wash)
    a.set("Restores", op(a, "Add_IntInt", A=a.get("Restores"), B=1))

    # KeepStep(Dt): every frame
    g, p = pp.function(bp, "KeepStep", [("Dt", pp.REAL)])
    first = g.branch(g.get("KeepLoaded"))
    g.set("KeepT", op(g, "Add_DoubleDouble", A=g.get("KeepT"), B=p["Dt"]))
    g.branch(op(g, "GreaterEqual_DoubleDouble", A=g.get("KeepT"), B=EVERY))
    g.set("KeepT", 0.0)
    g.run(me + "KeepCat")
    g.fork(first, 500).run(me + "RestoreCat")


def _field(g, saved, name):
    found = g.node_of(MAPS + "Map_Find", TargetMap=g.get("KitchenValues", SAVE_CLASS, saved), Key=PREFIX + name)
    return pp.out(found, "Value")
