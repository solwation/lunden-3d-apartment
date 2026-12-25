"""Build L1007's sandwich (#2916, part of #2641; src/cooking.js dispense / dab / spread / slice / cut / addTopping / eat).

    run-python.ps1 tools/unreal-engine/python/build_sandwich.py [<measurements.json>] [--force | --check]

sandwich-contract.json (sandwich-contract.mjs) carries the web's amounts, bites and texts; measurements.json the carry items
by their store type (the bread bag, the butter, the cheese, the cucumber, the kitchen knife, the butter knife, the cheese
slicer and the cutting board). This builder makes Generated/Kitchen/Level_l1007_sandwich with one BP_LundenSandwich actor:
one slice of bread at a time, drawn with engine shapes (a bread slice, a butter layer, a cheese slice and up to six
cucumber slices; *assumption*: the web's lifemodels.js shapes are not exported) and a Visibility pick box.
  Click(Held, HasHeld, Hit) -> Used
                 BPC_LundenHand.TryFlashlightClick (a click / the pad's RT, the web's use; sandwich_hand.py), before the
                 empty-hand check:
                 - the bread bag in the hand aimed at the cutting board: a slice of bread onto the board (dispense; the
                   web takes it into the free hand first, deviation), crumbs by the board (#388);
                 - the butter knife at the butter: a dab (LIFE.butter.g), the knife dirty; at the slice: the butter
                   layer (spread; "Smöret ska ligga under pålägget");
                 - the cheese slicer at the cheese / the kitchen knife at the cucumber: one slice (12 g / 10 g, the
                   cucumber's last 10 g are its end) straight onto the bread (the web lays it on the board and the hand
                   moves it over, deviation), the tool dirty;
                 - the empty hand at the sandwich: taken into the hand; the empty hand with the sandwich held: a bite
                   (four; crumbs at the feet through BP_LundenMess.AddMess). The last bite eats it up.
                 The first layer (and every bite) completes makeSandwich.prep, the last bite makeSandwich.eat
                 (BPC_LundenTasks.CompleteGoal; src/tasks.js: a breadSlice with parts).
Save: the active player's KitchenValues keep l1007.sandwich.bag / .butter / .cheese / .cucumber (what is left; missing =
full, as the web's restock), .exists, .bites, .b (butter on it), .c (cheese slices), .u (cucumber slices) and .load (the
butter knife's dab). The sandwich always lies on the cutting board after a restart. Återställ hemmet clears KitchenValues.
Build after build_dishes.py, build_mess.py and build_tasks.py, before build_hand.py.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import shared_mouth  # noqa: E402
import say_hud  # noqa: E402  #2874
from build_coffee import visibility_pick  # noqa: E402
from build_clubhouse import material  # noqa: E402
from build_stats import count_function  # noqa: E402  #2876

PATH = "/Game/Lunden/Kitchen/BP_LundenSandwich"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_sandwich"
STAMP = "Lunden.SpecHash"
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
DISHES = pp.class_path("/Game/Lunden/Dishes/BPC_LundenDishes")
TASKS = pp.class_path("/Game/Lunden/Tasks/BPC_LundenTasks")
MESS = pp.class_path("/Game/Lunden/Kitchen/BP_LundenMess")
HOB = pp.class_path("/Game/Lunden/Kitchen/BP_LundenHob")  # #3156: the fried egg (build_hob.py, built before this)
MAP = "/Script/Engine.BlueprintMapLibrary:"
K, A, S, G = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "GameplayStatics:"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = Path(__file__).resolve().parents[3]
CONTRACT = REPO / "tools/unreal-engine/sandwich-contract.json"
ACTOR = pp.BP.get_object_reference_type(u.Actor)
KEY = "l1007.sandwich."
MAX_CUCUMBER = 6  # LIFE.sandwich.max layers: at most six cucumber slices can show
TOASTED = 0x9a6328  # #2341: toasted bread (*guess*: a golden brown)
USED = 1  # BPC_LundenDishes' cleanliness level for 'used' (dishes-contract.json levels)
# the shapes (cm; *assumption*, read off lifemodels.js breadSlice / cheeseSlice / cucumberSlice by eye)
BREAD = (11.0, 10.0, 1.4)
LIFT_CM = 0.3  # the bread's bottom over the board's top face (cm)
# where the held sandwich rides in front of the camera (cm, camera frame; *assumption*)
HAND_AT = (32.0, 9.0, -14.0)
COLOURS = {"bread": 0xe8d3a8, "butter": 0xf5e27a, "cheese": 0xf6dc7e, "cucumber": 0x9cc46a}  # lifemodels.js M
# #3156: the egg's white and yolk thickness (cm): src/eggmodels.js friedEgg's white extruded 0.25 cm; the yolk is a sphere
# flattened by the contract's yolkFlat. How far each layer below lifts it (cm, the shapes below: butter, cheese, cucumber)
EGG_WHITE_CM = 0.25
EGG_LIFT = (0.2, 0.35, 0.45)
VARIABLES = {
    "BagId": pp.NAME, "ButterId": pp.NAME, "CheeseId": pp.NAME, "CucumberId": pp.NAME, "KnifeId": pp.NAME,
    "ButterKnifeId": pp.NAME, "SlicerId": pp.NAME, "BoardId": pp.NAME,
    "Bread": ACTOR, "ButterLayer": ACTOR, "CheeseLayer": ACTOR, "Cucumbers": pp.array(ACTOR), "Pick": ACTOR, "Board": ACTOR,
    "BoardBox": ACTOR, "BoardTopCm": pp.REAL,
    "Exists": pp.BOOL, "InHand": pp.BOOL, "Bites": pp.INT, "HasButter": pp.BOOL, "CheeseN": pp.INT, "CucN": pp.INT,
    "Load": pp.REAL, "BagLeft": pp.REAL, "ButterG": pp.REAL, "CheeseG": pp.REAL, "CucumberG": pp.REAL,
    "BagFull": pp.REAL, "ButterFull": pp.REAL, "CheeseFull": pp.REAL, "CucumberFull": pp.REAL, "DabG": pp.REAL,
    "SliceG": pp.REAL, "CutG": pp.REAL, "EndG": pp.REAL, "BitesFull": pp.INT, "MaxLayers": pp.INT, "Dirty": pp.INT,
    "Texts": pp.array(pp.STRING), "LastRefusal": pp.STRING, "Profile": pp.STRING, "Loaded": pp.BOOL, "Got": pp.REAL,
    "Slices": pp.INT, "Spreads": pp.INT, "Dabs": pp.INT, "Toppings": pp.INT, "BitesTaken": pp.INT, "Eaten": pp.INT,
    "Crumbs": pp.INT, "HandAt": pp.VEC,
    # #3156: fried eggs on the bread (addTopping; one egg is drawn however many), the egg's two shapes, the bread's top (cm)
    "EggN": pp.INT, "EggWhite": ACTOR, "EggYolk": ACTOR, "BreadTop": pp.REAL,
    # #2341: the slice in the toaster (build_toaster.py places it), toasted or not, and the bread's two looks
    "InToaster": pp.BOOL, "Toasted": pp.BOOL, "BreadLooks": pp.array(pp.BP.get_object_reference_type(u.MaterialInterface)),
}
FUNCTIONS = ("CountStat", "Refuse", "Is", "LayerCount", "Show", "Place", "SaveSandwich", "Setup", "Soil", "Goal", "Crumb", "Bite", "FeedBite", "Click")
TEXTS = ("bagEmpty", "butterEmpty", "cheeseEmpty", "cucumberEnd", "loaded", "unloaded", "buttered", "under", "full",
         "noBread", "one", "eggRaw")


def merge(g, pins, y):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    return g.fork(pp.out(node, "then"), y)


def valid(g, thing):
    return g.pure(K + "IsValid", Object=thing)


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def inc(g, name, by=1):
    g.set(name, g.op("Add_IntInt", A=g.get(name), B=by))


def text(g, name):
    return g.item(g.get("Texts"), TEXTS.index(name))


def refuse(g, me, name, y):
    """A branch's false pin -> refuse with the contract's text and return Used."""
    def at(pin):
        r = g.fork(pin, y)
        r.run(me + "Refuse", Text=text(r, name))
        r.ret(Used=True)
    return at


def build_functions(bp, me):
    count_function(bp)  # #2876: CountStat(Key, Amount), the statistics' life.bump
    # Refuse(Text): the web's blocked action (its prompt text) on the badge line (#2874), kept for tests and logged
    g, p = pp.function(bp, "Refuse", [("Text", pp.STRING)])
    g.set("LastRefusal", p["Text"])
    g.run(K + "PrintString", InString=p["Text"], bPrintToScreen=False, bPrintToLog=True)
    say_hud.notice(g, p["Text"])  # #2874: on the badge line, as the web's life.say

    # Is(Thing, Id) -> Yes: the carry thing with that export id, or its pick box (whose parent is the thing)
    # (sequential branches: a Blueprint AND reads every pin, so the tag of a missing thing or parent is never asked, #3164)
    g, p = pp.function(bp, "Is", [("Thing", ACTOR), ("Id", pp.NAME)], [("Yes", pp.BOOL)], pure=True)
    none = g.branch(valid(g, p["Thing"]))
    mine = g.branch(g.op("Not_PreBool", A=g.pure("Actor:ActorHasTag", target=p["Thing"], Tag=p["Id"])))
    parent = g.pure("Actor:GetAttachParentActor", target=p["Thing"])
    alone = g.branch(valid(g, parent))
    g.ret(Yes=g.pure("Actor:ActorHasTag", target=parent, Tag=p["Id"]))
    g.fork(none, 300).ret(Yes=False)
    g.fork(mine, 450).ret(Yes=True)
    g.fork(alone, 600).ret(Yes=False)

    # LayerCount() -> N (not "Layers": an actor property): the parts on the bread (butter, cheese slices, cucumber slices)
    g, _ = pp.function(bp, "LayerCount", [], [("N", pp.INT)], pure=True)
    butter = g.op("SelectInt", A=1, B=0, bPickA=g.get("HasButter"))
    g.ret(N=g.op("Add_IntInt", A=g.op("Add_IntInt", A=butter, B=g.op("Add_IntInt", A=g.get("CheeseN"), B=g.get("CucN"))),
                 B=g.get("EggN")))

    # Show(): the parts by the state; a bitten sandwich is shorter (bites left / bites)
    g, _ = pp.function(bp, "Show")
    gone = g.op("Not_PreBool", A=g.get("Exists"))
    bread = g.cast(g.get("Bread"), ["CastToStaticMeshActor"], u.StaticMeshActor.static_class())
    g.run("PrimitiveComponent:SetMaterial", target=g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", bread),
          ElementIndex=0, Material=g.item(g.get("BreadLooks"), g.op("SelectInt", A=1, B=0, bPickA=g.get("Toasted"))))
    g.run("Actor:SetActorHiddenInGame", target=g.get("Bread"), bNewHidden=gone)
    g.run("Actor:SetActorHiddenInGame", target=g.get("ButterLayer"),
          bNewHidden=g.op("BooleanOR", A=gone, B=g.op("Not_PreBool", A=g.get("HasButter"))))
    g.run("Actor:SetActorHiddenInGame", target=g.get("CheeseLayer"),
          bNewHidden=g.op("BooleanOR", A=gone, B=g.op("LessEqual_IntInt", A=g.get("CheeseN"), B=0)))
    g.run("Actor:SetActorEnableCollision", target=g.get("Pick"),
          bNewActorEnableCollision=both(g, g.get("Exists"), g.op("Not_PreBool", A=g.get("InHand"))))
    left = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("Bites")),
                B=g.op("Conv_IntToDouble", InInt=g.get("BitesFull")))
    g.run("Actor:SetActorScale3D", NewScale3D=g.op("MakeVector", X=g.op("FMax", A=0.25, B=left), Y=1.0, Z=1.0))
    # #3156: the fried egg on top of the layers under it (src/lifemodels.js sandwichLayers: each layer lifts the next)
    no_egg = g.op("BooleanOR", A=gone, B=g.op("LessEqual_IntInt", A=g.get("EggN"), B=0))
    lift = g.get("BreadTop")
    for flag, cm in zip((g.get("HasButter"), g.op("Greater_IntInt", A=g.get("CheeseN"), B=0),
                         g.op("Greater_IntInt", A=g.get("CucN"), B=0)), EGG_LIFT):
        lift = g.op("Add_DoubleDouble", A=lift, B=g.op("SelectFloat", A=cm, B=0.0, bPickA=flag))
    for var, x, y_, up in (("EggWhite", 0.0, 0.0, EGG_WHITE_CM / 2), ("EggYolk", 0.6, 0.6, EGG_WHITE_CM)):
        g.run("Actor:SetActorHiddenInGame", target=g.get(var), bNewHidden=no_egg)
        g.run("Actor:K2_SetActorRelativeLocation", target=g.get(var), bSweep=False, bTeleport=True,
              NewRelativeLocation=g.op("MakeVector", X=x, Y=y_, Z=g.op("Add_DoubleDouble", A=lift, B=up)))
    cuc, k, _ = g.loop(g.get("Cucumbers"))
    g.run("Actor:SetActorHiddenInGame", target=cuc,
          bNewHidden=g.op("BooleanOR", A=gone, B=g.op("GreaterEqual_IntInt", A=k, B=g.get("CucN"))))

    # Place(): in the hand in front of the camera, else on the cutting board's top (riding with the board)
    g, _ = pp.function(bp, "Place")
    g.branch(g.op("Not_PreBool", A=g.get("InToaster")))  # (#2341: in the toaster it rides that)
    g.run("Actor:K2_DetachFromActor", LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    held = g.branch(g.get("InHand"))
    cam = g.pure(G + "GetPlayerCameraManager", PlayerIndex=0)
    g.run("Actor:K2_AttachToActor", ParentActor=cam, LocationRule="SnapToTarget", RotationRule="SnapToTarget",
          ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.run("Actor:K2_SetActorRelativeLocation", NewRelativeLocation=g.get("HandAt"), bSweep=False, bTeleport=True)
    b = g.fork(held, 400)
    b.branch(valid(b, b.get("Board")))
    # the board's top in its own frame (its grab box: centre z + half z over the model's origin), so a board lying flat
    # carries the bread on its face (GetActorBounds of the pick box gave a far too tall box in PIE, #2916)
    top = b.pure("Actor:K2_GetActorLocation", target=b.get("Board"))
    lift = b.op("Multiply_VectorFloat", A=b.pure("Actor:GetActorUpVector", target=b.get("Board")), B=b.get("BoardTopCm"))
    b.run("Actor:K2_SetActorLocationAndRotation", NewLocation=b.op("Add_VectorVector", A=top, B=lift),
          NewRotation=b.pure("Actor:K2_GetActorRotation", target=b.get("Board")), bSweep=False, bTeleport=True)
    b.run("Actor:K2_AttachToActor", ParentActor=b.get("Board"), LocationRule="KeepWorld", RotationRule="KeepWorld",
          ScaleRule="KeepWorld", bWeldSimulatedBodies=False)

    # SaveSandwich(): read the profile right before writing, so its other keys survive
    fields = (("bag", "BagLeft", None), ("butter", "ButterG", None), ("cheese", "CheeseG", None), ("cucumber", "CucumberG", None),
              ("load", "Load", None), ("bites", "Bites", "int"), ("c", "CheeseN", "int"), ("u", "CucN", "int"),
              ("exists", "Exists", "bool"), ("b", "HasButter", "bool"), ("e", "EggN", "int"),  # (#3156: e, the eggs)
              ("t", "InToaster", "bool"), ("tst", "Toasted", "bool"))  # (#2341)
    g, _ = pp.function(bp, "SaveSandwich")
    g.branch(g.get("Loaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(valid(g, saved))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    values = g.get("KitchenValues", SAVE, saved)
    for key, var, kind in fields:
        value = g.get(var)
        if kind == "int":
            value = g.op("Conv_IntToDouble", InInt=value)
        elif kind == "bool":
            value = g.op("SelectFloat", A=1.0, B=0.0, bPickA=value)
        g.run(MAP + "Map_Add", TargetMap=values, Key=KEY + key, Value=value)
    g.run(LIBRARY + ":WriteSave", Save=saved)

    # Setup(): a looping timer until the cutting board is loaded and the active profile is known; then the saved state
    g, _ = pp.function(bp, "Setup")
    boxes = g.pure(G + "GetAllActorsWithTag", result="OutActors",
                   Tag=g.pure(S + "Conv_StringToName", InString=g.pure(S + "Concat_StrStr", A="carry:",
                                                                         B=g.pure(S + "Conv_NameToString", InName=g.get("BoardId")))))
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=boxes), B=0))
    g.set("BoardBox", g.item(boxes, 0))
    g.set("Board", g.pure("Actor:GetAttachParentActor", target=g.get("BoardBox")))
    g.branch(valid(g, g.get("Board")))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(valid(g, saved))
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("Profile"))))
    g.run(K + "K2_ClearTimer", FunctionName="Setup")
    values = g.get("KitchenValues", SAVE, saved)
    defaults = {"BagLeft": g.get("BagFull"), "ButterG": g.get("ButterFull"), "CheeseG": g.get("CheeseFull"),
                "CucumberG": g.get("CucumberFull")}
    for key, var, kind in fields:
        found = g.node_of(MAP + "Map_Find", TargetMap=values, Key=KEY + key)
        value = g.op("SelectFloat", A=pp.out(found, "Value"), B=defaults.get(var, 0.0), bPickA=pp.out(found, "ReturnValue"))
        if kind == "int":
            value = g.op("Round", A=value)
        elif kind == "bool":
            value = g.op("Greater_DoubleDouble", A=value, B=0.5)
        g.set(var, value)
    g.set("InHand", False)
    g.set("Loaded", True)
    g.run(me + "Place")
    g.run(me + "Show")

    # Soil(Id, Level): BPC_LundenDishes on the player's pawn marks the thing used (1) or dirty (2) and saves it (#2651's hook)
    g, p = pp.function(bp, "Soil", [("Id", pp.NAME), ("Level", pp.INT)])
    dishes = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=DISHES)
    g.branch(valid(g, dishes))
    typed = pp.cast_component(g, dishes, DISHES.rsplit(".", 1)[0])
    g.run(DISHES + ":Soil", target=typed, Id=g.pure(S + "Conv_NameToString", InName=p["Id"]), Level=p["Level"])

    # Goal(Goal): BPC_LundenTasks.CompleteGoal('makeSandwich', Goal) on the player's controller
    g, p = pp.function(bp, "Goal", [("Goal", pp.STRING)])
    tasks = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerController", PlayerIndex=0), ComponentClass=TASKS)
    g.branch(valid(g, tasks))
    typed = pp.cast_component(g, tasks, TASKS.rsplit(".", 1)[0])
    g.run(TASKS + ":CompleteGoal", target=typed, Task="makeSandwich", Goal=p["Goal"])

    # Crumb(Location, Surf): one crumb spot (src/mess.js add through 'crumbs', #388)
    g, p = pp.function(bp, "Crumb", [("Location", pp.VEC), ("Surf", pp.INT)])
    mess_cls = u.load_class(None, MESS)
    if mess_cls:
        found = g.pure(G + "GetActorOfClass", ActorClass=MESS)
        g.branch(valid(g, found))
        typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), mess_cls)
        g.run(MESS + ":AddMess", target=typed, Kind=0, Location=p["Location"], Amount=1.0, Room=-1, Surf=p["Surf"])
        inc(g, "Crumbs")

    # Bite(): a bite of the held sandwich (cooking.js eat): crumbs at the feet, the last bite eats it up
    g, _ = pp.function(bp, "Bite")
    g.set("Bites", g.op("Max", A=0, B=g.op("Subtract_IntInt", A=g.get("Bites"), B=1)))
    inc(g, "BitesTaken")
    pawn = g.pure(G + "GetPlayerPawn", PlayerIndex=0)
    at = g.pure("Actor:K2_GetActorLocation", target=pawn)
    trace = g.node_of(K + "LineTraceSingle", Start=at, End=g.op("Subtract_VectorVector", A=at, B=g.op("MakeVector", X=0, Y=0, Z=300)),
                      TraceChannel="TraceTypeQuery1", bTraceComplex=False, DrawDebugType="None", bIgnoreSelf=True)
    hit = g.call("GameplayStatics:BreakHitResult")
    pp.link(pp.out(trace, "OutHit"), pp.inp(hit, "Hit"))
    g.run(me + "Crumb", Location=pp.out(hit, "Location"), Surf=0)
    something = g.op("Greater_IntInt", A=g.pure(me + "LayerCount", result="N"), B=0)
    plain = g.branch(something)
    g.run(me + "Goal", Goal="prep")
    g = merge(g, [g.exec, plain], 300)
    whole = g.branch(g.op("LessEqual_IntInt", A=g.get("Bites"), B=0))
    g.set("Exists", False)
    g.set("InHand", False)
    inc(g, "Eaten")
    plain = g.branch(something)
    # cooking.js eat: a sandwich with more than butter on it (cheese or cucumber), eaten up, counts
    # life.bump('sandwiches', 1) (#2876)
    topped = g.op("Greater_IntInt", A=g.op("Add_IntInt", A=g.op("Add_IntInt", A=g.get("CheeseN"), B=g.get("CucN")),
                                           B=g.get("EggN")), B=0)  # (#3156: an egg too, parts other than butter)
    g.run(me + "CountStat", Key="sandwiches", Amount=g.op("SelectInt", A=1, B=0, bPickA=topped))
    g.run(me + "Goal", Goal="eat")
    g = merge(g, [g.exec, plain, whole], 600)
    g.run(me + "Place")
    g.run(me + "Show")
    g.run(me + "SaveSandwich")

    # FeedBite() -> Given (#2939, src/duckbrain.js heldBread / feedBread): a plain slice in the hand (nothing on it) gives a
    # mallard one of its bites; the last one uses it up. No crumbs, statistics or task goals: the player does not eat it.
    g, _ = pp.function(bp, "FeedBite", [], [("Given", pp.BOOL)])
    plain = g.op("EqualEqual_IntInt", A=g.pure(me + "LayerCount", result="N"), B=0)
    held = g.branch(both(g, g.get("Exists"), g.get("InHand"), plain, g.op("Greater_IntInt", A=g.get("Bites"), B=0)))
    g.set("Bites", g.op("Subtract_IntInt", A=g.get("Bites"), B=1))
    whole = g.branch(g.op("LessEqual_IntInt", A=g.get("Bites"), B=0))
    g.set("Exists", False)
    g.set("InHand", False)
    g = merge(g, [g.exec, whole], 300)
    g.run(me + "Place")
    g.run(me + "Show")
    g.run(me + "SaveSandwich")
    g.ret(Given=True)
    g.fork(held, 600).ret(Given=False)

    # Click(Held, HasHeld, Hit) -> Used
    g, p = pp.function(bp, "Click", [("Held", ACTOR), ("HasHeld", pp.BOOL), ("Hit", ACTOR)], [("Used", pp.BOOL), ("Bit", pp.BOOL)])
    is_ = lambda h, thing, var: h.pure(me + "Is", result="Yes", Thing=thing, Id=h.get(var))  # noqa: E731
    mine = lambda h: both(h, valid(h, p["Hit"]), h.op("EqualEqual_ObjectObject", A=p["Hit"], B=h.get("Pick")))  # noqa: E731
    unready = g.branch(g.get("Loaded"))
    g.fork(unready, 4000).ret(Used=False)
    holding = g.branch(g.op("Not_PreBool", A=p["HasHeld"]))
    # the empty hand: a bite of the held sandwich, or the sandwich taken off the board
    other = g.branch(both(g, g.get("Exists"), g.get("InHand")))
    # #2341: the held slice aimed at the board is laid on it (a toasted slice goes back for its butter); anywhere else it is bitten
    eating = g.branch(g.op("EqualEqual_ObjectObject", A=p["Hit"], B=g.get("BoardBox")))
    g.set("InHand", False)
    g.run(me + "Place")
    g.run(me + "Show")
    g.run(me + "SaveSandwich")
    g.ret(Used=True)
    g = g.fork(eating, 150)
    g.run(me + "Bite")
    g = shared_mouth.send(g, "bite")  # #3224: src/cooking.js eat: sfx.mouth('bite')
    g.ret(Used=True, Bit=True)
    e = g.fork(other, 300)
    nothing = e.branch(both(e, e.get("Exists"), mine(e)))
    e.set("InToaster", False)
    e.set("InHand", True)
    e.run(me + "Place")
    e.run(me + "Show")
    e.ret(Used=True)
    e.fork(nothing, 500).ret(Used=False)
    y = 800
    h = g.fork(holding, y)
    # the bread bag at the cutting board (or the sandwich on it): one slice of bread onto the board
    no_bag = h.branch(both(h, is_(h, p["Held"], "BagId"),
                           h.op("BooleanOR", A=is_(h, p["Hit"], "BoardId"), B=mine(h))))
    refuse(h, me, "one", y + 200)(h.branch(h.op("Not_PreBool", A=h.get("Exists"))))
    refuse(h, me, "bagEmpty", y + 350)(h.branch(h.op("GreaterEqual_DoubleDouble", A=h.get("BagLeft"), B=1.0)))
    h.set("BagLeft", h.op("Subtract_DoubleDouble", A=h.get("BagLeft"), B=1.0))
    h.set("Exists", True)
    h.set("InHand", False)
    h.set("Bites", h.get("BitesFull"))
    h.set("HasButter", False)
    h.set("CheeseN", 0)
    h.set("CucN", 0)
    h.set("EggN", 0)
    h.set("InToaster", False)
    h.set("Toasted", False)
    inc(h, "Slices")
    h.run(me + "Place")
    h.run(me + "Show")
    h.run(me + "Crumb", Location=h.pure("Actor:K2_GetActorLocation", target=h.get("Board")), Surf=1)
    h.run(me + "Soil", Id=h.get("BoardId"), Level=USED)  # (src/life.js: food on the board, used)
    h.run(me + "SaveSandwich")
    h.ret(Used=True)
    # the butter knife at the butter: a dab
    y += 600
    h = h.fork(no_bag, y)
    no_dab = h.branch(both(h, is_(h, p["Held"], "ButterKnifeId"), is_(h, p["Hit"], "ButterId")))
    refuse(h, me, "loaded", y + 200)(h.branch(h.op("LessEqual_DoubleDouble", A=h.get("Load"), B=0.0)))
    refuse(h, me, "butterEmpty", y + 350)(h.branch(h.op("Greater_DoubleDouble", A=h.get("ButterG"), B=1e-6)))
    h.set("Got", h.op("FMin", A=h.get("DabG"), B=h.get("ButterG")))
    h.set("ButterG", h.op("FMax", A=0.0, B=h.op("Subtract_DoubleDouble", A=h.get("ButterG"), B=h.get("Got"))))
    h.set("Load", h.get("Got"))
    inc(h, "Dabs")
    h.run(me + "Soil", Id=h.get("ButterKnifeId"), Level=h.get("Dirty"))
    h.run(me + "SaveSandwich")
    h.ret(Used=True)
    # the butter knife at the slice: spread
    y += 600
    h = h.fork(no_dab, y)
    no_spread = h.branch(both(h, is_(h, p["Held"], "ButterKnifeId"), mine(h), h.get("Exists"),
                              h.op("Not_PreBool", A=h.get("InToaster"))))
    refuse(h, me, "unloaded", y + 200)(h.branch(h.op("Greater_DoubleDouble", A=h.get("Load"), B=0.0)))
    refuse(h, me, "buttered", y + 350)(h.branch(h.op("Not_PreBool", A=h.get("HasButter"))))
    refuse(h, me, "full", y + 500)(h.branch(h.op("Less_IntInt", A=h.pure(me + "LayerCount", result="N"), B=h.get("MaxLayers"))))
    refuse(h, me, "under", y + 650)(h.branch(h.op("LessEqual_IntInt", A=h.pure(me + "LayerCount", result="N"), B=0)))
    h.set("HasButter", True)
    h.set("Load", 0.0)
    inc(h, "Spreads")
    h.run(me + "Show")
    h.run(me + "Goal", Goal="prep")
    h.run(me + "SaveSandwich")
    h.ret(Used=True)
    # the cheese slicer at the cheese / the knife at the cucumber: a slice onto the bread
    for tool, food, amount, step, count, empty_text, stat in (
            ("SlicerId", "CheeseId", "CheeseG", "SliceG", "CheeseN", "cheeseEmpty", "Toppings"),
            ("KnifeId", "CucumberId", "CucumberG", "CutG", "CucN", "cucumberEnd", "Toppings")):
        y += 900
        h = h.fork(no_spread, y)
        no_spread = h.branch(both(h, is_(h, p["Held"], tool), is_(h, p["Hit"], food)))
        refuse(h, me, "noBread", y + 200)(h.branch(both(h, h.get("Exists"), h.op("Not_PreBool", A=h.get("InHand")),
                                                        h.op("Not_PreBool", A=h.get("InToaster")))))
        if food == "CheeseId":
            enough = h.op("Greater_DoubleDouble", A=h.get(amount), B=1e-6)
        else:  # cooking.js cutsLeft: (amount - end) / g slices
            enough = h.op("GreaterEqual_DoubleDouble", A=h.op("Subtract_DoubleDouble", A=h.get(amount), B=h.get("EndG")),
                          B=h.op("Subtract_DoubleDouble", A=h.get(step), B=1e-6))
        refuse(h, me, empty_text, y + 350)(h.branch(enough))
        refuse(h, me, "full", y + 500)(h.branch(h.op("Less_IntInt", A=h.pure(me + "LayerCount", result="N"), B=h.get("MaxLayers"))))
        h.set(amount, h.op("FMax", A=0.0, B=h.op("Subtract_DoubleDouble", A=h.get(amount), B=h.get(step))))
        inc(h, count)
        inc(h, stat)
        if food == "CucumberId":  # cooking.js cut: life.bump(cut.stat, made.length), cucumberSlices (#2876)
            h.run(me + "CountStat", Key="cucumberSlices", Amount=1)
        h.run(me + "Soil", Id=h.get(tool), Level=h.get("Dirty"))
        h.run(me + "Soil", Id=h.get("BoardId"), Level=h.get("Dirty"))  # (src/cooking.js cut / slice: the board under it)
        h.run(me + "Show")
        h.run(me + "Goal", Goal="prep")
        h.run(me + "SaveSandwich")
        h.ret(Used=True)
    # #3156: the fried egg in the hand at the sandwich on the board: onto the bread (addTopping; "Stek ägget först" while it
    # is not cooked). The egg leaves the hand: BP_LundenHob's egg is eaten up (EggState 0) and the hand lets it go home,
    # where RefreshMovedHob parks it, as after the last bite
    y += 900
    h = h.fork(no_spread, y)
    hob_cls = u.load_class(None, HOB)
    hob_path = hob_cls.get_path_name()
    found = h.pure(G + "GetActorOfClass", ActorClass=HOB)
    no_hob = h.branch(valid(h, found))
    hob = h.cast(found, ["CastToActor"], u.Actor.static_class(), hob_cls)
    no_egg = h.branch(both(h, p["HasHeld"], h.op("EqualEqual_ObjectObject", A=p["Held"], B=h.get("Egg", hob_path, hob)), mine(h)))
    refuse(h, me, "eggRaw", y + 200)(h.branch(h.op("GreaterEqual_DoubleDouble", A=h.get("Cook", hob_path, hob),
                                                   B=h.get("EggSeconds", hob_path, hob))))
    refuse(h, me, "full", y + 350)(h.branch(h.op("Less_IntInt", A=h.pure(me + "LayerCount", result="N"), B=h.get("MaxLayers"))))
    inc(h, "EggN")
    inc(h, "Toppings")
    for var, value in (("EggState", 0), ("Bitten", 0), ("EggFromPlate", 0)):
        h.set(var, value, hob_path, hob)
    h.run(HOB + ":HandHome", target=hob)
    h.run(HOB + ":SaveHob", target=hob)
    h.run(me + "Show")
    h.run(me + "Goal", Goal="prep")
    h.run(me + "SaveSandwich")
    h.ret(Used=True)
    merge(h, [no_hob, no_egg], y + 600).ret(Used=False)


def build_blueprint():
    sources = (Path(__file__), Path(pp.__file__), Path(__file__).with_name("say_hud.py"), CONTRACT)
    signature = hashlib.sha256(b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in sources)).hexdigest()
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if bp and pp.ASSETS.get_metadata_tag(bp, STAMP) == signature and "--force" not in sys.argv:
        return bp.generated_class()
    if "--check" in sys.argv:
        raise RuntimeError(f"{PATH} is not built from this builder ({signature[:16]})")
    for needed, what in ((DISHES, "build_dishes.py"), (TASKS, "build_tasks.py"), (HOB, "build_hob.py")):
        if not u.load_class(None, needed):
            raise RuntimeError(f"Build {what} first")
    if bp:
        event_graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        event_graph.remove_nodes(list(event_graph.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
        pp.BP.compile_blueprint(bp)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not build " + PATH)
    pp.variables(bp, VARIABLES)
    for name in VARIABLES:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH) + ":"
    build_functions(bp, me)
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(K + "K2_SetTimer", FunctionName="Setup", Time=0.25, bLooping=True)
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def shape(actors, parent, label, mesh, offset, size, colour):
    obj = actors.spawn_actor_from_class(u.StaticMeshActor, parent.get_actor_location() + u.Vector(*offset))
    obj.set_actor_label(label)
    comp = obj.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(u.load_asset(mesh))
    comp.set_material(0, material(colour))
    comp.set_collision_profile_name("NoCollision")
    comp.set_editor_property("cast_shadow", False)
    obj.set_actor_scale3d(u.Vector(size[0] / 100, size[1] / 100, size[2] / 100))
    obj.attach_to_actor(parent, "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
    obj.set_actor_hidden_in_game(True)
    return obj


def build_level(cls, spec, contract):
    maps = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if pp.ASSETS.does_asset_exist(LEVEL):
        maps.new_blank_map(False)
        if not pp.ASSETS.delete_asset(LEVEL):
            raise RuntimeError(f"Could not clear previous generated level {LEVEL}")
    world = maps.new_blank_map(False)
    if not world or not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not make " + LEVEL)
    world = maps.load_map(LEVEL)
    origin = u.Vector(*spec["boardAt"])
    sandwich = actors.spawn_actor_from_class(cls, origin)
    sandwich.set_actor_label("L1007 sandwich")
    sandwich.tags = [u.Name("lunden:sandwich")]
    if sandwich.root_component:
        sandwich.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cube, cyl = "/Engine/BasicShapes/Cube.Cube", "/Engine/BasicShapes/Cylinder.Cylinder"
    bx, by, bz = BREAD
    bread = shape(actors, sandwich, "Sandwich bread", cube, (0, 0, bz / 2), BREAD, COLOURS["bread"])
    looks = [material(COLOURS["bread"]), material(TOASTED)]
    butter = shape(actors, sandwich, "Sandwich butter", cube, (0, 0, bz + 0.1), (bx * 0.92, by * 0.9, 0.2), COLOURS["butter"])
    cheese = shape(actors, sandwich, "Sandwich cheese", cube, (0, 0, bz + 0.35), (bx * 0.86, by * 0.84, 0.3), COLOURS["cheese"])
    spots = [(-2.6, -2.4), (2.6, -2.4), (-2.6, 2.4), (2.6, 2.4), (0.0, 0.0), (0.0, -3.2)]
    cucumbers = [shape(actors, sandwich, f"Sandwich cucumber {i}", cyl, (x, y, bz + 0.75), (3.6, 3.6, 0.4), COLOURS["cucumber"])
                 for i, (x, y) in enumerate(spots[:MAX_CUCUMBER])]
    egg = contract["egg"]  # #3156: src/eggmodels.js friedEgg, cooked
    white = shape(actors, sandwich, "Sandwich egg white", cyl, (0, 0, bz + EGG_WHITE_CM / 2),
                  (2 * egg["whiteCm"], 2 * egg["whiteCm"] * 0.82, EGG_WHITE_CM), int(egg["white"], 16))
    yolk = shape(actors, sandwich, "Sandwich egg yolk", "/Engine/BasicShapes/Sphere.Sphere", (0.6, 0.6, bz + EGG_WHITE_CM),
                 (2 * egg["yolkCm"], 2 * egg["yolkCm"], 2 * egg["yolkCm"] * egg["yolkFlat"]), int(egg["yolk"], 16))
    pick = visibility_pick(actors, sandwich, "Sandwich pick", "lunden:sandwich-pick",
                           [origin.x, origin.y, origin.z + bz / 2 + 0.6], [bx / 2, by / 2, bz / 2 + 0.6])
    for drawn in pick.get_components_by_class(u.PrimitiveComponent):  # (the hand unhides the board's actors: no grey shape)
        drawn.set_visibility(False)
    ids = spec["ids"]
    values = {
        "BagId": u.Name(ids["bag"]), "ButterId": u.Name(ids["butter"]), "CheeseId": u.Name(ids["cheese"]),
        "CucumberId": u.Name(ids["cucumber"]), "KnifeId": u.Name(ids["knife"]), "ButterKnifeId": u.Name(ids["butterKnife"]),
        "SlicerId": u.Name(ids["slicer"]), "BoardId": u.Name(ids["board"]),
        "EggWhite": white, "EggYolk": yolk, "BreadTop": bz,
        "Bread": bread, "ButterLayer": butter, "CheeseLayer": cheese, "Cucumbers": cucumbers, "Pick": pick,
        "BagFull": float(contract["bag"]["slices"]), "ButterFull": float(contract["butter"]["g"]),
        "CheeseFull": float(contract["cheese"]["g"]), "CucumberFull": float(contract["cucumber"]["g"]),
        "DabG": float(contract["butter"]["dab"]), "SliceG": float(contract["cheese"]["slice"]),
        "CutG": float(contract["cucumber"]["cut"]), "EndG": float(contract["cucumber"]["end"]),
        "BitesFull": int(contract["bites"]), "MaxLayers": int(contract["maxLayers"]), "Dirty": int(contract["dirty"]),
        "Texts": [contract["texts"][t] for t in TEXTS], "HandAt": u.Vector(*HAND_AT), "BreadLooks": looks,
        "BoardTopCm": float(spec["boardTopCm"]) + LIFT_CM,
    }
    for name, value in values.items():
        sandwich.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def read_spec(path, contract):
    carry = json.loads(path.read_text(encoding="utf-8"))["interaction"]["carry"]
    by_type = {}
    for item in carry["items"]:
        store = item.get("store") or {}
        kind = store.get("type") or ("board" if item["id"].startswith("furn_life_boardRack_") else None)
        if kind and kind not in by_type:
            by_type[kind] = item
    ids = {}
    for role, kind in contract["types"].items():
        if kind not in by_type:
            raise RuntimeError(f"measurements.json has no carry item of type {kind} ({role})")
        ids[role] = by_type[kind]["id"]
    board = by_type["board"]
    at = board.get("rest", {}).get("location") or board.get("location") or [0, 0, 0]
    grab = board["grab"]
    return {"ids": ids, "boardAt": at, "boardTopCm": grab["centre"][2] + grab["half"][2]}


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    spec = read_spec(Path(paths[0]) if paths else PROJECT / "Import/measurements.json", contract)
    cls = build_blueprint()
    level = PROJECT / "Content/Lunden/Generated/Kitchen/Level_l1007_sandwich.umap"
    stamp = level.with_name("build-stamp-sandwich.json")
    inputs = {"blueprint": pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), STAMP),
              "engine": u.SystemLibrary.get_engine_version(), "recipe": spec}
    current = stamp.is_file() and level.is_file() and json.loads(stamp.read_text(encoding="utf-8")).get("inputs") == inputs \
        and json.loads(stamp.read_text(encoding="utf-8")).get("level") == hashlib.sha256(level.read_bytes()).hexdigest()
    if "--check" in argv:
        if not current:
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_SANDWICH_CHECK_OK")
        return
    if current and "--force" not in argv:
        u.log("LUNDEN_SANDWICH_BUILD_OK (unchanged)")
        return
    build_level(cls, spec, contract)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log(f"LUNDEN_SANDWICH_BUILD_OK ids={spec['ids']}")


if __name__ == "__main__":
    main(sys.argv[1:])
