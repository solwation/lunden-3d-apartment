"""#2697: the caught fish kept, cooked in the pan and eaten (src/fishing.js CaughtFish and Fishing.addFish / saveState).

FISHING.keep catches stand ready on the fishing level (`Kept`: a mesh actor each with a grab box tagged
`carry:river_fishing_kept_<n>`, hidden while unused). A landed fish takes a free one (or, as addFish, the oldest one that
is neither in the hand nor in a place of the inventory) and gets the hooked fish's identity: species, length, cooking,
bites and a serial number. The hand then takes it (BPC_LundenHand.TryTake): from there it is an ordinary carry item
(fishing_hand.py), carried, stowed, put down and saved with the hand.

- Look (ApplyLook / Paint): the species' model at its length (the body shortened along its length by the bites, setBites)
  and CaughtFish.paint's tint: white -> FISHING.cook.golden x (skin / lum) while raw, golden -> charred once cooked, on the
  material's base colour factor (a dynamic instance per catch).
- UseCatch: aimed at the pan standing on the hob (its box or the hob's glass), a catch not bitten into goes into the pan
  unless it is busy (the egg in it, or another catch: "Stekpannan är upptagen"); with the hob off "Slå på plattan så steks
  fisken".
- UseCatch, not at the pan: aimed at the water (CastTarget) it goes back into the river (#2696). EatCatch: a bite.
- TickKeep: a catch in the pan rides with it (attached) and cooks while the pan stands on the hob and the hob is on:
  cook += dt x cookRate('caughtFish', 'pan'), up to `burn`; raw below `done`, burnt at `burn`. Taken out it stops.
- EatCatch: a cooked catch in the hand loses a bite (four); a raw one says "Fisken är rå – grilla eller stek den först".
- #2873: UseCatch aimed at a kettle grill (its Owns: E box, bowl or lid; main.js grillCatch): a catch not bitten into goes onto
  its grate across it (CaughtFish.intoGrill: yaw PI/2 + 0.25) unless the whole chicken lies there ("Kycklingen tar hela
  grillen") or another catch does ("Det ligger redan en fisk på grillen"); on a cold grill "Tänd grillen så grillas fisken"
  (it lies there anyway). It rides with the grill (attached) and cooks while that grill burns at cookRate('caughtFish',
  'grill'); the grill's HasFish keeps its lid open (#708) and makes the chicken wait ("Ta av fisken först – …", build_oven.py).
- #3129: a catch that burns in the pan or on a grill (cook reaches `burn`; once, as CaughtFish.burntCounted) costs the
  score's `burnt` deduction (PenalizeScore) and says "Fisken blev bränd" (main.js onBurnt; the badge's emoji left out).
  Taken off cooked and not burnt it is the quest's cook, as out of the pan (src/fishing.js takenOff).
- Save: the active player's KitchenValues keep fishing.kept.<n>.{used, sp, cm, cook, bites, pan, grill, id} and fishing.kept.next
  (numbers, as the rest of KitchenValues); the hand keeps where each lies or which place carries it. Återställ hemmet clears
  KitchenValues, so the catches are gone, as the web's reset drops keep.js.
"""

import re
from pathlib import Path

import unreal as u

import player_parts as pp
import pad_input
import river_fishing_drop as drop
import river_fishing_quest as quest  # #2699
import grill_food_effects  # #2873: the sizzle while it cooks
from build_stats import count_function, penalize_function  # #3129: main.js onBurnt penalize('burnt')
from river_fishing_input import ACTOR, HAND, ME, add, controller, game_time, location, pawn, typed_component

ARRAY = "KismetArrayLibrary:"
MAP = "/Script/Engine.BlueprintMapLibrary:"
TEXT = "KismetStringLibrary:"
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
SETTLE = 0.5  # s after a catch is taken into the hand in which it ignores a use (see UseCatch)
HOB = pp.class_path("/Game/Lunden/Kitchen/BP_LundenHob")
GRILL = pp.class_path("/Game/Lunden/Outdoor/BP_LundenGrill")  # #2873 (build_grill.py; committed, so built before this)
GRILL_TAGS = ("grill:courtyard", "grill:patio")  # KeptGrill 1 / 2 (as BP_LundenOven ChickenGrill)
GRATE_LIFT = 2.6  # cm above the grate a catch lies on it (PAN_LIFT less the pan's floor: the web's rest lift on the grate)
GRILL_YAW = 104.3  # degrees: CaughtFish.intoGrill's yaw PI/2 + 0.25 (as PAN_YAW)
# #2873: the web's own words (src/fishing.js intoGrill, src/main.js grillCatch)
GRILL_WORDS = {"grillOff": "Tänd grillen så grillas fisken", "grillChicken": "Kycklingen tar hela grillen",
               "grillBusy": "Det ligger redan en fisk på grillen"}
ON_HOB = 5.0  # cm: build_hob.py ON_HOB (src/pan.js onHob)
PAN_LIFT = 3.0  # cm above the pan's origin a catch lies in it (the web: the pan's floor + the fish's rest lift)
PAN_YAW = 78.5  # degrees: the web's yaw PI/2 - 0.2 in the pan
MID = u.MaterialInstanceDynamic.static_class()
FIELDS = ("used", "sp", "cm", "cook", "bites", "pan", "grill", "id")
METHODS = ("CountStat", "PenalizeScore", "FindHob", "FindGrills", "PanReady", "InHand", "ApplyLook", "Paint", "Keep", "KeepLaid", "UseCatch", "EatCatch", "TickKeep",
           "RestoreKeep", "SaveKeep") + drop.METHODS
VARIABLES = {
    **drop.VARIABLES,
    "Kept": pp.array(ACTOR), "KeptBoxes": pp.array(ACTOR), "KeptUsed": pp.array(pp.BOOL), "KeptSpecies": pp.array(pp.INT),
    "KeptCm": pp.array(pp.INT), "KeptCook": pp.array(pp.REAL), "KeptBites": pp.array(pp.INT), "KeptPan": pp.array(pp.BOOL),
    "KeptId": pp.array(pp.INT), "KeptPending": pp.array(pp.INT), "KeptMids": pp.array(pp.BP.get_object_reference_type(MID)),
    "NextKeptId": pp.INT, "Hob": ACTOR, "KeepLoaded": pp.BOOL, "KeepProfile": pp.STRING, "NextKeepSave": pp.REAL,
    "Lums": pp.array(pp.REAL), "Golden": pp.VEC, "Char": pp.VEC, "Skin": pp.REAL, "CookDone": pp.REAL, "CookBurn": pp.REAL,
    "PanRate": pp.REAL, "BiteCount": pp.INT, "KeepFresh": pp.BOOL, "KeptTaken": pp.array(pp.REAL), "KeptWasHeld": pp.array(pp.BOOL), "KeepReleased": pp.BOOL, "KeptAt": pp.REAL, "TintParam": pp.NAME, "RoughParam": pp.NAME, "MetalParam": pp.NAME,
    "RoughRaw": pp.REAL, "RoughCooked": pp.REAL, "MetalRaw": pp.REAL, "MetalCooked": pp.REAL, "KeepIndex": pp.INT, "KeepOldest": pp.INT,
    "KeptGrill": pp.array(pp.INT), "Grills": pp.array(ACTOR), "GrillRate": pp.REAL,  # #2873
    "KeepSizzleT": pp.REAL, "KeepSizzles": pp.INT,  # #2873: the sizzle's clock and how many played (CaughtFish.cookTick)
    "KeepWasBurnt": pp.BOOL,  # #3129: the catch cooking now was burnt before this step
    "KeepWasRaw": pp.BOOL,  # #2355: and raw (main.js onCooked counts the step from raw to cooked)
}
EDITABLE = ("Kept", "KeptBoxes", "Lums", "Golden", "Char", "Skin", "CookDone", "CookBurn", "PanRate", "GrillRate", "BiteCount", "TintParam",
            "RoughParam", "MetalParam", "RoughRaw", "RoughCooked", "MetalRaw", "MetalCooked",
            "KeptUsed", "KeptCook", "KeptPan", "KeptGrill", "KeptPending")  # (#3129: a test lays a catch on a grill)
BURNT_WORDS = "Fisken blev bränd"  # #3129: main.js fishing.onBurnt's badge (its emoji: the UI font has none)
PENDING_RELEASE, PENDING_EATEN, PENDING_PAN, PENDING_GRILL = 1, 2, 3, 4


def grill_rate():
    """cookRate('caughtFish', 'grill'): src/config.js COOKING.foods.caughtFish.rate.grill (src/cookrules.js cookRate)."""
    text = (Path(__file__).resolve().parents[3] / "src/config.js").read_text(encoding="utf-8")
    found = re.search(r"caughtFish: \{[^\n]*?rate: \{[^}]*?\bgrill: ([\d.]+)", text)
    if not found:
        raise RuntimeError("river_fishing_keep: COOKING.foods.caughtFish.rate.grill not found in src/config.js")
    return float(found.group(1))


def grill_cls():
    cls = u.load_class(None, GRILL)
    if not cls:
        raise RuntimeError("Build the grills before the river fishing (build_grill.py)")
    return cls


def grill_of(g, actor):
    return g.cast(actor, ["CastToActor"], u.Actor.static_class(), grill_cls())


def find_grills(bp):
    """FindGrills(): Grills = [the courtyard's, the patio's] BP_LundenGrill once both have streamed in."""
    g, _ = pp.function(bp, "FindGrills")
    g.branch(g.op("NotEqual_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Grills")), B=len(GRILL_TAGS)))
    found = [g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag) for tag in GRILL_TAGS]
    both = g.op("BooleanAND", A=g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=found[0]), B=0),
                B=g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=found[1]), B=0))
    g.branch(both)
    for actors in found:
        g.run(ARRAY + "Array_Add", TargetArray=g.get("Grills"), NewItem=g.item(actors, 0))


def grills_ready(g):
    return g.op("EqualEqual_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Grills")), B=len(GRILL_TAGS))


def grill_at(g, number):
    """The BP_LundenGrill of KeptGrill `number` (1 / 2), cast."""
    return grill_of(g, g.item(g.get("Grills"), g.op("Subtract_IntInt", A=number, B=1)))


def item(g, name, index):
    return g.item(g.get(name), index)


def put(g, name, index, value):
    g.run(ARRAY + "Array_Set", TargetArray=g.get(name), Index=index, Item=value, bSizeToFit=True)


def hand(g):
    return typed_component(g, pawn(g), HAND)


def box_on(g, index, on):
    g.run("Actor:SetActorEnableCollision", item(g, "KeptBoxes", index), bNewActorEnableCollision=on)


def find_hob(bp):
    g, _ = pp.function(bp, "FindHob")
    g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hob"))))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag="lunden:hob")
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=found), B=0))
    g.set("Hob", g.item(found, 0))


def hob_cls():
    cls = u.load_class(None, HOB)
    if not cls:
        raise RuntimeError("Build the hob before the river fishing (build_hob.py)")
    return cls


def pan_ready(bp):
    """PanReady -> Ready, Hot, Pan, Busy: the pan stands on the hob's front zone; the hob is on; the egg is in the pan."""
    g, _ = pp.function(bp, "PanReady", outputs=[("Ready", pp.BOOL), ("Hot", pp.BOOL), ("Pan", ACTOR), ("Egg", pp.BOOL)])
    g.run(ME + "FindHob")
    g.fork(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hob"))), 300).ret(Ready=False, Hot=False, Egg=False)
    hob = g.cast(g.get("Hob"), ["CastToActor"], u.Actor.static_class(), hob_cls())
    pan = g.get("Pan", HOB, hob)
    ready = g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=location(g, pan), V2=g.get("PanOnHobLocation", HOB, hob)), B=ON_HOB)
    g.ret(Ready=ready, Hot=g.op("BooleanAND", A=ready, B=g.get("HobOn", HOB, hob)), Pan=pan,
          Egg=g.op("EqualEqual_IntInt", A=g.get("EggState", HOB, hob), B=1))


def in_hand(bp):
    g, p = pp.function(bp, "InHand", [("Index", pp.INT)], [("Yes", pp.BOOL)])
    h = hand(g)
    # (SlotActors keeps the last thing of an emptied place: the place counts only while its SlotItems entry is set)
    slot = g.pure(ARRAY + "Array_Find", TargetArray=g.get("SlotActors", HAND, h), ItemToFind=item(g, "Kept", p["Index"]))
    found = g.op("GreaterEqual_IntInt", A=slot, B=0)
    filled = g.op("GreaterEqual_IntInt", A=g.item(g.get("SlotItems", HAND, h), g.op("Max", A=slot, B=0)), B=0)
    g.ret(Yes=g.op("BooleanAND", A=found, B=filled))


def body_of(g, actor):
    found = g.pure("Actor:GetComponentByClass", actor, ComponentClass="/Script/Engine.StaticMeshComponent")
    return g.cast(found, ["CastToStaticMeshComponent", "CastToActorComponent"], u.ActorComponent.static_class(),
                  u.StaticMeshComponent.static_class())


def apply_look(bp):
    """The species' model at the catch's length, shortened by its bites (setBites: scale.z = L (1 - n / (bites + 0.6)))."""
    g, p = pp.function(bp, "ApplyLook", [("Index", pp.INT)])
    i = p["Index"]
    actor = item(g, "Kept", i)
    body = body_of(g, actor)
    g.run("StaticMeshComponent:SetStaticMesh", body, NewMesh=g.item(g.get("SpeciesMeshes"), item(g, "KeptSpecies", i)))
    mid = g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", body, ElementIndex=0)
    put(g, "KeptMids", i, mid)
    size = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=item(g, "KeptCm", i)), B=100)
    short = g.op("Subtract_DoubleDouble", A=1, B=g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=item(g, "KeptBites", i)),
                                                    B=g.op("Add_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("BiteCount")), B=.6)))
    g.run("Actor:SetActorScale3D", actor, NewScale3D=g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=size, B=short), Y=size, Z=size))
    g.run(ME + "Paint", Index=i)


def paint(bp):
    """CaughtFish.paint: k = skin / max(.15, lum); raw: white -> golden k by cook / done; cooked: golden -> char by the rest, x k."""
    g, p = pp.function(bp, "Paint", [("Index", pp.INT)])
    i = p["Index"]
    cook = item(g, "KeptCook", i)
    k = g.op("Divide_DoubleDouble", A=g.get("Skin"), B=g.op("FMax", A=.15, B=g.item(g.get("Lums"), item(g, "KeptSpecies", i))))
    golden_k = g.op("Multiply_VectorFloat", A=g.get("Golden"), B=k)
    raw = g.op("VLerp", A=pp_vec(g, 1, 1, 1), B=golden_k, Alpha=g.op("Divide_DoubleDouble", A=cook, B=g.get("CookDone")))
    over = g.op("FMin", A=1, B=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=cook, B=g.get("CookDone")),
                                    B=g.op("Subtract_DoubleDouble", A=g.get("CookBurn"), B=g.get("CookDone"))))
    done = g.op("Multiply_VectorFloat", A=g.op("VLerp", A=g.get("Golden"), B=g.get("Char"), Alpha=over), B=k)
    colour = g.op("SelectVector", A=raw, B=done, bPickA=g.op("Less_DoubleDouble", A=cook, B=g.get("CookDone")))
    mid = item(g, "KeptMids", i)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=mid))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", mid, ParameterName=g.get("TintParam"),
          Value=g.op("Conv_VectorToLinearColor", InVec=colour))
    # the surface: rougher and no longer metallic once any cooking has begun (paint's roughness / metalness)
    begun = g.op("Greater_DoubleDouble", A=cook, B=0)
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", mid, ParameterName=g.get("RoughParam"),
          Value=g.op("SelectFloat", A=g.get("RoughCooked"), B=g.get("RoughRaw"), bPickA=begun))
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", mid, ParameterName=g.get("MetalParam"),
          Value=g.op("SelectFloat", A=g.get("MetalCooked"), B=g.get("MetalRaw"), bPickA=begun))


def pp_vec(g, x, y, z):
    return g.op("MakeVector", X=x, Y=y, Z=z)


def keep(bp, name="Keep", take=True):
    """Keep(Hooked): the landed fish takes a free catch (or the oldest one neither held nor stowed: Fishing.addFish) and goes
    into the hand. KeepLaid(Hooked) (#3066, take False): the same catch laid at the player's feet and left there, as the
    harpoon's Fishing.landSpeared (the gun stays in the hand)."""
    g, p = pp.function(bp, name, [("Hooked", pp.INT)])
    count = g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Kept")), B=1)
    g.set("KeepIndex", g.pure(ARRAY + "Array_Find", TargetArray=g.get("KeptUsed"), ItemToFind=False))
    free = g.branch(g.op("Less_IntInt", A=g.get("KeepIndex"), B=0))
    # every catch is kept: the oldest (lowest serial) that is neither in the hand nor in a place goes
    g.set("KeepOldest", 2147483647)
    n, done = g.count(0, count)
    g.branch(g.op("Not_PreBool", A=g.pure(ME + "InHand", result="Yes", Index=n)))
    g.branch(g.op("Less_IntInt", A=item(g, "KeptId", n), B=g.get("KeepOldest")))
    g.set("KeepOldest", item(g, "KeptId", n))
    g.set("KeepIndex", n)
    g = g.fork(done, 700)
    g.run("Actor:K2_DetachFromActor", item(g, "Kept", g.get("KeepIndex")), LocationRule="KeepWorld", RotationRule="KeepWorld",
          ScaleRule="KeepWorld")
    start = g.named("Utilities|FlowControl|Sequence")
    g.step(start, exec_out="then_0")
    pp.link(free, pp.inp(start, "execute"))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("KeepIndex"), B=0))
    i = g.get("KeepIndex")
    put(g, "KeptUsed", i, True)
    put(g, "KeptSpecies", i, g.item(g.get("FishSpecies"), p["Hooked"]))
    put(g, "KeptCm", i, g.item(g.get("FishCm"), p["Hooked"]))
    put(g, "KeptCook", i, 0.0)
    put(g, "KeptBites", i, 0)
    put(g, "KeptPan", i, False)
    put(g, "KeptGrill", i, 0)
    put(g, "KeptPending", i, 0)
    put(g, "KeptDrop", i, g.pure(ME + "NewDrop", result="Id"))  # #2698: the web's drop id (src/fishing.js CaughtFish dropId)
    put(g, "KeptForeign", i, False)
    g.set("NextKeptId", g.op("Add_IntInt", A=g.get("NextKeptId"), B=1))
    put(g, "KeptId", i, g.get("NextKeptId"))
    g.run(ME + "ApplyLook", Index=i)
    actor = item(g, "Kept", i)
    g.run(ME + "LandNearPlayer", Item=actor, Side=50)
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=False)
    box_on(g, i, True)
    if not take:
        g.set("KeptAt", game_time(g))
        g.run(ME + "SaveKeep")
        return
    h = hand(g)
    g.set("HitActor", item(g, "KeptBoxes", i), HAND, h)
    g.node_of(pp.class_path("/Game/Lunden/Player/BPC_LundenHand") + ":TryTake", target=h)
    # the same press must not also reach the hand's own use (it would release or lay the catch down again): the hand's
    # REPEAT window is a tenth of a second and the press can last longer, so UseCatch swallows it until E is let go
    g.set("LastUse", game_time(g), HAND, h)
    g.set("KeepFresh", True)
    g.set("KeptAt", game_time(g))
    g.run(ME + "SaveKeep")


def use_catch(bp, words):
    g, p = pp.function(bp, "UseCatch", [("Hit", ACTOR), ("Held", ACTOR), ("HasHeld", pp.BOOL)],
                       [("Used", pp.BOOL), ("Place", pp.BOOL), ("PlaceLocation", pp.VEC), ("PlaceRotation", pp.ROT)])
    g.fork(g.branch(p["HasHeld"]), 250).ret(Used=False, Place=False)
    g.set("KeepIndex", g.pure(ARRAY + "Array_Find", TargetArray=g.get("Kept"), ItemToFind=p["Held"]))
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("KeepIndex"), B=0)), 450).ret(Used=False, Place=False)
    # the strike's own press (Keep) is not a use of the catch (at most 1.5 s: a press held on), nor is a use within SETTLE s
    # of its being taken into the hand (a press spread over slow frames would lay it down again just as it was taken)
    swallow = g.op("BooleanAND", A=g.get("KeepFresh"),
                   B=g.op("Less_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=game_time(g), B=g.get("KeptAt")), B=1.5))
    settling = g.op("Less_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=game_time(g), B=item(g, "KeptTaken", g.get("KeepIndex"))), B=SETTLE)
    swallow = g.op("BooleanOR", A=swallow, B=settling)
    g.fork(g.branch(g.op("Not_PreBool", A=swallow)), 600).ret(Used=True, Place=False)
    # 0. #2873: onto a kettle grill's grate (main.js grillCatch: a catch not bitten into, aimed at the grill)
    g.run(ME + "FindGrills")
    kettle, j, done = g.loop(g.get("Grills"))
    grill = grill_of(g, kettle)
    fresh0 = g.op("EqualEqual_IntInt", A=item(g, "KeptBites", g.get("KeepIndex")), B=0)
    g.branch(g.op("BooleanAND", A=fresh0, B=g.pure(GRILL + ":Owns", target=grill, result="Yes", Hit=p["Hit"])))
    number = g.op("Add_IntInt", A=j, B=1)
    chicken = g.fork(g.branch(g.get("HasChicken", GRILL, grill)), 1900)
    g.run(ME + "Say", Words=words["grillChicken"])
    g.ret(Used=True, Place=False)
    g = chicken
    other = g.pure(ARRAY + "Array_Contains", TargetArray=g.get("KeptGrill"), ItemToFind=number)
    free = g.fork(g.branch(other), 2100)
    g.run(ME + "Say", Words=words["grillBusy"])
    g.ret(Used=True, Place=False)
    g = free
    put(g, "KeptGrill", g.get("KeepIndex"), number)
    put(g, "KeptPending", g.get("KeepIndex"), PENDING_GRILL)

    def onto_grill(c):
        t = c.pure("Actor:GetTransform", target=grill)
        yaw = c.op("Add_DoubleDouble", A=c.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=c.pure("Actor:K2_GetActorRotation", grill)),
                   B=GRILL_YAW)
        c.ret(Used=False, Place=True, PlaceLocation=add(c, c.op("TransformLocation", T=t, Location=c.get("Grate", GRILL, grill)), f"0,0,{GRATE_LIFT}"),
              PlaceRotation=c.op("MakeRotator", Roll=0, Pitch=0, Yaw=yaw))
    cold = g.fork(g.branch(g.get("On", GRILL, grill)), 2300)
    onto_grill(g)
    cold.run(ME + "Say", Words=words["grillOff"])
    onto_grill(cold)
    g = g.fork(done, 2500)
    i = g.get("KeepIndex")
    # 1. into the pan on the hob (main.js fryCatch: a catch not bitten into, aimed at the pan or the hob's glass)
    ready = g.node_of(ME + "PanReady")
    no_hob = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hob")))
    hob = g.cast(g.get("Hob"), ["CastToActor"], u.Actor.static_class(), hob_cls())
    hit = p["Hit"]
    at_pan = g.op("BooleanOR", A=g.op("EqualEqual_ObjectObject", A=hit, B=pp.out(ready, "Pan")),
                  B=g.op("BooleanOR", A=g.op("EqualEqual_ObjectObject", A=hit, B=g.get("PanBox", HOB, hob)),
                         B=g.op("EqualEqual_ObjectObject", A=hit, B=g.get("HobBox", HOB, hob))))
    fresh = g.op("EqualEqual_IntInt", A=item(g, "KeptBites", i), B=0)
    not_pan = g.branch(g.op("BooleanAND", A=g.op("BooleanAND", A=pp.out(ready, "Ready"), B=at_pan), B=fresh))
    busy = g.op("BooleanOR", A=pp.out(ready, "Egg"), B=g.pure(ARRAY + "Array_Contains", TargetArray=g.get("KeptPan"), ItemToFind=True))
    free = g.fork(g.branch(busy), 700)
    g.run(ME + "Say", Words=words["busy"])
    g.ret(Used=True, Place=False)
    g = free
    put(g, "KeptPan", g.get("KeepIndex"), True)
    put(g, "KeptPending", g.get("KeepIndex"), PENDING_PAN)
    pan = pp.out(ready, "Pan")

    def into_pan(c):
        yaw = c.op("Add_DoubleDouble", A=c.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=c.pure("Actor:K2_GetActorRotation", pan)),
                   B=PAN_YAW)
        c.ret(Used=False, Place=True, PlaceLocation=add(c, location(c, pan), f"0,0,{PAN_LIFT}"),
              PlaceRotation=c.op("MakeRotator", Roll=0, Pitch=0, Yaw=yaw))
    cold = g.fork(g.branch(pp.out(ready, "Hot")), 820)
    into_pan(g)
    cold.run(ME + "Say", Words=words["hobOff"])
    into_pan(cold)
    # 2. aimed at the water it goes back into the river (#2696: before the hand's own place, which may find the river bed)
    for c, y in ((g.fork(not_pan, 1100), 0), (g.fork(no_hob, 1500), 1)):
        water = c.node_of(ME + "CastTarget")
        land = c.fork(c.branch(pp.out(water, "Valid")), c.y + 300)
        put(c, "KeptPending", c.get("KeepIndex"), PENDING_RELEASE)
        c.ret(Used=False, Place=True, PlaceLocation=pp.out(water, "Point"), PlaceRotation=c.op("MakeRotator", Roll=0, Pitch=0, Yaw=0))
        # 3. outdoors the hand has no place (its places are tops and the flat's floors): looking down it is laid on the
        # ground in front of the player (#2696's bank, the web's dropSpot); anything else is the hand's own (a place; with none and aimed at
        # nothing, EatCatch: a bite)
        hd = hand(land)
        spotless = land.op("Less_DoubleDouble", A=land.get("SpotDistance", HAND, hd), B=0)
        downward = land.op("Less_DoubleDouble", A=land.pure("KismetMathLibrary:BreakVector", result="Z", InVec=land.get("Ahead", HAND, hd)), B=-.2)
        own = land.fork(land.branch(land.op("BooleanAND", A=spotless, B=downward)), land.y + 400)
        # where the eye meets the ground within reach (the web's dropSpot), else in front of the feet
        aimed = land.op("Less_DoubleDouble", A=land.get("HitDistance", HAND, hd), B=land.get("Reach", HAND, hd))
        feet = land.fork(land.branch(aimed), land.y + 300)
        ahead = land.get("Ahead", HAND, hd)
        point = add(land, land.op("Add_VectorVector", A=land.get("Eye", HAND, hd),
                                  B=land.op("Multiply_VectorFloat", A=ahead, B=land.get("HitDistance", HAND, hd))), "0,0,3")
        yaw = land.op("Add_DoubleDouble", A=land.pure("KismetMathLibrary:BreakRotator", result="Yaw",
                                                      InRot=land.pure("Controller:GetControlRotation", controller(land))), B=90)
        land.ret(Used=False, Place=True, PlaceLocation=point, PlaceRotation=land.op("MakeRotator", Roll=0, Pitch=0, Yaw=yaw))
        actor = item(feet, "Kept", feet.get("KeepIndex"))
        feet.run(ME + "LandNearPlayer", Item=actor, Side=0)
        feet.ret(Used=False, Place=True, PlaceLocation=location(feet, actor), PlaceRotation=feet.pure("Actor:K2_GetActorRotation", actor))
        own.ret(Used=False, Place=False)


def eat_catch(bp, words):
    g, p = pp.function(bp, "EatCatch", [("Held", ACTOR)], [("Used", pp.BOOL), ("Gone", pp.BOOL)])
    g.set("KeepIndex", g.pure(ARRAY + "Array_Find", TargetArray=g.get("Kept"), ItemToFind=p["Held"]))
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("KeepIndex"), B=0)), 250).ret(Used=False, Gone=False)
    i = g.get("KeepIndex")
    cooked = g.fork(g.branch(g.op("Less_DoubleDouble", A=item(g, "KeptCook", i), B=g.get("CookDone"))), 450)
    g.run(ME + "Say", Words=words["raw"])
    g.ret(Used=True, Gone=False)
    g = cooked
    i = g.get("KeepIndex")
    put(g, "KeptBites", i, g.op("Add_IntInt", A=item(g, "KeptBites", i), B=1))
    left = g.fork(g.branch(g.op("GreaterEqual_IntInt", A=item(g, "KeptBites", i), B=g.get("BiteCount"))), 650)
    put(g, "KeptPending", i, PENDING_EATEN)
    g.run(ME + "SaveKeep")
    g.run(ME + "CountStat", Key="fishEaten", Amount=1)  # #2876
    # #2699: main.js onEaten: the last bite of a cooked (not burnt) catch is the quest's optional step
    tasted = g.fork(g.branch(quest.cooked_not_burnt(g, item(g, "KeptCook", g.get("KeepIndex")))), 900)
    quest.step(g, "eat")
    g.ret(Used=True, Gone=True)
    tasted.ret(Used=True, Gone=True)
    left.run(ME + "ApplyLook", Index=left.get("KeepIndex"))
    left.run(ME + "SaveKeep")
    left.ret(Used=True, Gone=False)


def tick_keep(bp):
    g, _ = pp.function(bp, "TickKeep")
    # the press that landed a catch is over once E, the left button and the pad's X are all up (UseCatch)
    pc = controller(g)
    down = g.op("BooleanOR", A=pad_input.key(g, pc, "E", "IsInputKeyDown"), B=pad_input.key(g, pc, "LeftMouseButton", "IsInputKeyDown"))
    g.set("KeepFresh", g.op("BooleanAND", A=g.get("KeepFresh"), B=down))
    loading = g.fork(g.branch(g.get("KeepLoaded")), 250)
    loading.run(ME + "RestoreKeep")
    g.run(ME + "ReadDrop")  # #2698: the room's fish (river_fishing_drop.py)
    g.run(ME + "SendDrop")
    # #2873: each kettle knows whether a catch lies on its grate (its lid stays open, the chicken waits: BP_LundenGrill HasFish)
    g.run(ME + "FindGrills")
    kettle, j, listed = g.loop(g.get("Grills"))
    g.set("HasFish", g.pure(ARRAY + "Array_Contains", TargetArray=g.get("KeptGrill"), ItemToFind=g.op("Add_IntInt", A=j, B=1)),
          owner=GRILL, target=grill_of(g, kettle))
    g = g.fork(listed, g.y + 200)
    ready = g.node_of(ME + "PanReady")
    dt = g.pure("GameplayStatics:GetWorldDeltaSeconds")
    g.set("KeepSizzleT", g.op("Subtract_DoubleDouble", A=g.get("KeepSizzleT"), B=dt))  # (one clock for all catches)
    n, done = g.count(0, g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Kept")), B=1))
    actor, box = item(g, "Kept", n), item(g, "KeptBoxes", n)
    held = g.pure(ME + "InHand", result="Yes", Index=n)
    used = g.fork(g.branch(g.op("Not_PreBool", A=item(g, "KeptUsed", n))), 300)
    # an unused catch waits hidden and out of reach
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=True)
    g.run("Actor:SetActorEnableCollision", box, bNewActorEnableCollision=False)
    g = used
    pending = item(g, "KeptPending", n)
    # when it came into the hand (UseCatch's SETTLE)
    taken = g.fork(g.branch(g.op("BooleanAND", A=held, B=g.op("Not_PreBool", A=item(g, "KeptWasHeld", n)))), g.y + 250)
    put(g, "KeptTaken", n, game_time(g))
    step = g.named("Utilities|FlowControl|Sequence")
    g.step(step, exec_out="then_0")
    pp.link(taken.exec, pp.inp(step, "execute"))
    put(g, "KeptWasHeld", n, held)
    g.branch(g.op("Not_PreBool", A=held))
    # what the hand let go of last: released into the river, eaten up, or laid into the pan
    gone = g.fork(g.branch(g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=pending, B=PENDING_RELEASE),
                                         B=g.op("EqualEqual_IntInt", A=pending, B=PENDING_EATEN))), 520)
    # (read before the pending code is cleared: pure nodes are evaluated when used)
    g.set("KeepReleased", g.op("EqualEqual_IntInt", A=pending, B=PENDING_RELEASE))
    released = g.get("KeepReleased")
    put(g, "KeptUsed", n, False)
    put(g, "KeptPan", n, False)
    put(g, "KeptGrill", n, 0)
    put(g, "KeptPending", n, 0)
    say = g.fork(g.branch(released), 450)
    g.run(ME + "Say", Words=g.pure(TEXT + "Concat_StrStr", A=g.pure(TEXT + "Concat_StrStr", A="Du släppte tillbaka en ",
                                                                   B=g.item(g.get("SpeciesWord"), item(g, "KeptSpecies", n))), B=" i ån."))
    g.run(ME + "SaveKeep")
    say.run(ME + "SaveKeep")
    g = gone
    into = g.fork(g.branch(g.op("EqualEqual_IntInt", A=item(g, "KeptPending", n), B=PENDING_PAN)), 700)
    put(g, "KeptPending", n, 0)
    g.run("Actor:K2_AttachToActor", actor, ParentActor=pp.out(ready, "Pan"), SocketName="None", LocationRule="KeepWorld",
          RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.run(ME + "SaveKeep")
    g = into
    # #2873: laid on a grill's grate: it rides with that grill (the patio kettle can be moved)
    on_grill = g.fork(g.branch(g.op("EqualEqual_IntInt", A=item(g, "KeptPending", n), B=PENDING_GRILL)), g.y + 250)
    put(g, "KeptPending", n, 0)
    g.branch(grills_ready(g))
    g.branch(g.op("Greater_IntInt", A=item(g, "KeptGrill", n), B=0))
    g.run("Actor:K2_AttachToActor", actor, ParentActor=grill_at(g, item(g, "KeptGrill", n)), SocketName="None", LocationRule="KeepWorld",
          RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.run(ME + "SaveKeep")
    g = on_grill

    def cooking(c, rate):
        # #3129: (read before KeptCook is set: pure nodes are evaluated when used)
        c.set("KeepWasBurnt", c.op("GreaterEqual_DoubleDouble", A=item(c, "KeptCook", n), B=c.get("CookBurn")))
        c.set("KeepWasRaw", c.op("Less_DoubleDouble", A=item(c, "KeptCook", n), B=c.get("CookDone")))  # #2355
        cook = c.op("FMin", A=c.get("CookBurn"), B=c.op("Add_DoubleDouble", A=item(c, "KeptCook", n),
                                                       B=c.op("Multiply_DoubleDouble", A=dt, B=c.get(rate))))
        put(c, "KeptCook", n, cook)
        c.run(ME + "Paint", Index=n)
        # #2355: src/fishing.js cookTick: was raw && cooked -> main.js onCooked: bump('fishCooked'), whatever cooks it
        done = c.branch(c.op("BooleanAND", A=c.get("KeepWasRaw"),
                             B=c.op("GreaterEqual_DoubleDouble", A=item(c, "KeptCook", n), B=c.get("CookDone"))))
        c.run(ME + "CountStat", Key="fishCooked", Amount=1)
        counted = c.at(c.g.add_branch_node())
        pp.feed(counted, "Condition", True)
        pp.link(c.exec, pp.inp(counted, "execute"))
        pp.link(done, pp.inp(counted, "execute"))
        c.exec = pp.out(counted, "then")
        # #3129: src/fishing.js cookTick: !burntCounted && burnt -> main.js onBurnt: penalize('burnt') and its badge
        fresh = c.branch(c.op("BooleanAND", A=c.op("Not_PreBool", A=c.get("KeepWasBurnt")),
                              B=c.op("GreaterEqual_DoubleDouble", A=item(c, "KeptCook", n), B=c.get("CookBurn"))))
        c.run(ME + "PenalizeScore", Key="burnt")
        c.run(ME + "Say", Words=BURNT_WORDS)
        rejoin = c.at(c.g.add_branch_node())
        pp.feed(rejoin, "Condition", True)
        pp.link(c.exec, pp.inp(rejoin, "execute"))
        pp.link(fresh, pp.inp(rejoin, "execute"))
        c.exec = pp.out(rejoin, "then")
        # #2873: cooked past a second it sizzles at itself every 0.7 + 0.4 random s, in the pan or on a grill
        # (src/fishing.js CaughtFish.cookTick: cook > 1, not in the oven); the hob's sizzle
        low, span = grill_food_effects.FISH_SIZZLE
        quiet = c.branch(c.op("BooleanAND", A=c.op("Greater_DoubleDouble", A=item(c, "KeptCook", n), B=grill_food_effects.FISH_SIZZLE_AFTER),
                              B=c.op("BooleanAND", A=c.op("LessEqual_DoubleDouble", A=c.get("KeepSizzleT"), B=0),
                                     B=c.pure("KismetSystemLibrary:IsValid", Object=c.get("Hob")))))  # (the cast below holds)
        c.set("KeepSizzleT", c.op("Add_DoubleDouble", A=low, B=c.op("Multiply_DoubleDouble", A=c.op("RandomFloat"), B=span)))
        c.set("KeepSizzles", c.op("Add_IntInt", A=c.get("KeepSizzles"), B=1))
        c.run("GameplayStatics:PlaySoundAtLocation", Sound=c.get("SizzleSound", HOB, c.cast(c.get("Hob"), ["CastToActor"], u.Actor.static_class(), hob_cls())),
              Location=location(c, item(c, "Kept", n)))
        join = c.at(c.g.add_branch_node())
        pp.feed(join, "Condition", True)
        pp.link(c.exec, pp.inp(join, "execute"))
        pp.link(quiet, pp.inp(join, "execute"))
        c.exec = pp.out(join, "then")
        now = game_time(c)
        c.branch(c.op("GreaterEqual_DoubleDouble", A=now, B=c.get("NextKeepSave")))
        c.set("NextKeepSave", c.op("Add_DoubleDouble", A=now, B=1))
        c.run(ME + "SaveKeep")
    # cooking: in the pan, the pan on the hob and the hob on
    no_pan = g.branch(item(g, "KeptPan", n))
    g.branch(pp.out(ready, "Hot"))
    cooking(g, "PanRate")
    # #2873: or on a grill's grate while that grill burns (CaughtFish.cookTick: h.grill.on)
    c = g.fork(no_pan, g.y + 400)
    c.branch(c.op("BooleanAND", A=grills_ready(c), B=c.op("Greater_IntInt", A=item(c, "KeptGrill", n), B=0)))
    c.branch(c.get("On", GRILL, grill_at(c, item(c, "KeptGrill", n))))
    cooking(c, "GrillRate")
    # a catch taken out of the pan by the hand no longer cooks (held is checked above: the loop body ends there)
    after = g.fork(done, 1400)
    m, _ = after.count(0, after.op("Subtract_IntInt", A=after.pure(ARRAY + "Array_Length", TargetArray=after.get("Kept")), B=1))
    after.branch(after.op("BooleanOR", A=item(after, "KeptPan", m), B=after.op("Greater_IntInt", A=item(after, "KeptGrill", m), B=0)))
    after.branch(after.pure(ME + "InHand", result="Yes", Index=m))
    put(after, "KeptPan", m, False)
    put(after, "KeptGrill", m, 0)  # #2873: off the grill
    after.run(ME + "SaveKeep")
    # #2699: src/fishing.js takenOff: out of the pan (#2873: or off a grill) cooked and not burnt is the quest's cook
    after.branch(quest.cooked_not_burnt(after, item(after, "KeptCook", m)))
    quest.step(after, "cook")


def key(g, index, field):
    return g.pure(TEXT + "Concat_StrStr", A=g.pure(TEXT + "Concat_StrStr", A="fishing.kept.", B=g.pure(TEXT + "Conv_IntToString", InInt=index)),
                  B="." + field)


def restore_keep(bp):
    """After the hand has restored where things lie (HomeReady): the catches' identity, look and visibility."""
    g, _ = pp.function(bp, "RestoreKeep")
    h = hand(g)
    g.branch(g.get("HomeReady", HAND, h))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("KeepProfile", g.get("PlayerId", SAVE, saved))
    row = g.get("KitchenValues", SAVE, saved)
    nxt = g.node_of(MAP + "Map_Find", TargetMap=row, Key="fishing.kept.next")
    g.set("NextKeptId", g.op("Round", A=pp.out(nxt, "Value")))
    n, done = g.count(0, g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Kept")), B=1))
    values = {}
    for field in FIELDS:
        found = g.node_of(MAP + "Map_Find", TargetMap=row, Key=key(g, n, field))
        values[field] = pp.out(found, "Value")
    used = g.op("Greater_DoubleDouble", A=values["used"], B=.5)
    put(g, "KeptUsed", n, used)
    put(g, "KeptSpecies", n, g.op("Round", A=values["sp"]))
    put(g, "KeptCm", n, g.op("Round", A=values["cm"]))
    put(g, "KeptCook", n, values["cook"])
    put(g, "KeptBites", n, g.op("Round", A=values["bites"]))
    put(g, "KeptPan", n, g.op("Greater_DoubleDouble", A=values["pan"], B=.5))
    put(g, "KeptGrill", n, g.op("Round", A=values["grill"]))
    put(g, "KeptId", n, g.op("Round", A=values["id"]))
    put(g, "KeptPending", n, 0)
    put(g, "KeptTaken", n, -10.0)
    put(g, "KeptForeign", n, False)
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("HandItems", SAVE, saved), Key=key(g, n, "drop"))
    saved_drop = g.pure(TEXT + "Conv_NameToString", InName=pp.out(found, "Value"))
    whole = g.op("EqualEqual_IntInt", A=g.pure(TEXT + "Len", S=saved_drop), B=32)
    put(g, "KeptDrop", n, g.op("SelectString", A=saved_drop, B=g.pure(ME + "NewDrop", result="Id"), bPickA=whole))
    put(g, "KeptWasHeld", n, g.pure(ME + "InHand", result="Yes", Index=n))
    g.branch(used)
    g.run(ME + "ApplyLook", Index=n)
    carried = g.fork(g.branch(g.op("Not_PreBool", A=g.pure(ME + "InHand", result="Yes", Index=n))), 900)
    g.run("Actor:SetActorHiddenInGame", item(g, "Kept", n), bNewHidden=False)
    box_on(g, n, True)
    # #2873: on a grill's grate it rides with that grill again (the hand put it back where it lay)
    g.run(ME + "FindGrills")
    grilled = g.fork(g.branch(g.op("BooleanAND", A=grills_ready(g), B=g.op("Greater_IntInt", A=item(g, "KeptGrill", n), B=0))), g.y + 250)
    g.run("Actor:K2_AttachToActor", item(g, "Kept", n), ParentActor=grill_at(g, item(g, "KeptGrill", n)), SocketName="None",
          LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g = grilled
    g.branch(item(g, "KeptPan", n))
    ready = g.node_of(ME + "PanReady")
    g.run("Actor:K2_AttachToActor", item(g, "Kept", n), ParentActor=pp.out(ready, "Pan"), SocketName="None", LocationRule="KeepWorld",
          RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    finish = g.fork(done, 1300)
    finish.set("KeepLoaded", True)


def save_keep(bp):
    g, _ = pp.function(bp, "SaveKeep")
    g.branch(g.get("KeepLoaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure(TEXT + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("KeepProfile")))
    row = g.get("KitchenValues", SAVE, saved)
    g.run(MAP + "Map_Add", TargetMap=row, Key="fishing.kept.next", Value=g.op("Conv_IntToDouble", InInt=g.get("NextKeptId")))
    n, done = g.count(0, g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Kept")), B=1))
    numbers = {
        # (#2698: a room fish shown here is the room's, not saved: SharedFish keptFish leaves the foreign out)
        "used": g.op("SelectFloat", A=1, B=0, bPickA=g.op("BooleanAND", A=item(g, "KeptUsed", n),
                                                       B=g.op("Not_PreBool", A=item(g, "KeptForeign", n)))),
        "sp": g.op("Conv_IntToDouble", InInt=item(g, "KeptSpecies", n)),
        "cm": g.op("Conv_IntToDouble", InInt=item(g, "KeptCm", n)),
        "cook": item(g, "KeptCook", n),
        "bites": g.op("Conv_IntToDouble", InInt=item(g, "KeptBites", n)),
        "pan": g.op("SelectFloat", A=1, B=0, bPickA=item(g, "KeptPan", n)),
        "grill": g.op("Conv_IntToDouble", InInt=item(g, "KeptGrill", n)),
        "id": g.op("Conv_IntToDouble", InInt=item(g, "KeptId", n)),
    }
    for field, value in numbers.items():
        g.run(MAP + "Map_Add", TargetMap=row, Key=key(g, n, field), Value=value)
    # #2698: the web's drop id beside the numbers (HandItems: string -> name)
    g.run(MAP + "Map_Add", TargetMap=g.get("HandItems", SAVE, saved), Key=key(g, n, "drop"),
          Value=g.pure(TEXT + "Conv_StringToName", InString=item(g, "KeptDrop", n)))
    g = g.fork(done, 900)
    g.run(LIBRARY + ":WriteSave", Save=saved)


def build(bp, words):
    """After SetPhase, Say, LandNearPlayer and CastTarget, which these call."""
    words = {**words, **GRILL_WORDS}
    penalize_function(bp)  # #3129: PenalizeScore(Key), main.js penalize
    find_hob(bp)
    find_grills(bp)
    pan_ready(bp)
    in_hand(bp)
    paint(bp)
    apply_look(bp)
    save_keep(bp)
    drop.build(bp)  # #2698
    restore_keep(bp)
    keep(bp)
    keep(bp, "KeepLaid", take=False)  # #3066: the harpoon's catch
    use_catch(bp, words)
    eat_catch(bp, words)
    tick_keep(bp)
