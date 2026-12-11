"""#2696: the web's bite and catch rules for the river fishing (src/fishing.js appetite / update / land).

- RiverProject(Point): the point in the river frame as riverProject / riverPoint / waterAt do it: the nearest point on the
  centre line (`RiverPoints`, the water line as Z), its distance from the line, half the open channel and the water line there.
- FindFish(): the river's fish (BP_LundenRiverFish's meshes, tagged `river-fish:<id>` on the always-loaded site level) by id,
  once they are there.
- Appetite(): the web's appetite(): every fish within the radius of the float that is not shy weighs its species' appetite
  x (1 - distance / radius); the sum x FISHING.wait.rate is the hazard per second, and a draw over the weights picks the fish.
- TryBite(): once a frame while waiting, after `minSeconds`: a bite with probability 1 - exp(-rate x dt), as the web.
- ShowCatch(): the caught fish's own species model at its caught length (catchCm of that fish), into the hand.
- Release(): the fish in the hand back into the water where the eye's ray meets it (an Unreal addition the issue asks for:
  the web keeps every catch; it does not change the river's fish, which Unreal does not take out yet, #2965).
"""

import unreal as u

import player_parts as pp
from river_fishing_input import ACTOR, ME, add, game_time, horizontal, location, subtract, xyz

ARRAY = "KismetArrayLibrary:"
TEXT = "KismetStringLibrary:"
MESH = u.StaticMesh.static_class()
METHODS = ("RiverProject", "FindFish", "Appetite", "TryBite", "ShowCatch", "Release", "Say")
VARIABLES = {
    "RiverPoints": pp.array(pp.VEC), "RiverHalf": pp.array(pp.REAL),
    "FishSpecies": pp.array(pp.INT), "FishCm": pp.array(pp.INT), "FishActors": pp.array(ACTOR), "FishShy": pp.array(pp.REAL),
    "SpeciesBite": pp.array(pp.REAL), "SpeciesLabel": pp.array(pp.STRING), "SpeciesWord": pp.array(pp.STRING),
    "SpeciesMeshes": pp.array(pp.BP.get_object_reference_type(MESH)),
    "Weights": pp.array(pp.REAL), "AppetiteSum": pp.REAL, "AppetiteRate": pp.REAL, "Picked": pp.INT, "Near": pp.INT,
    "Hooked": pp.INT, "CatchSpecies": pp.INT, "CatchCm": pp.INT, "HasCatch": pp.BOOL, "Released": pp.INT,
    "RateScale": pp.REAL, "Hinted": pp.BOOL, "Notice": pp.STRING, "NoticeUntil": pp.REAL, "AwaySince": pp.REAL,
    "ProjAbs": pp.REAL, "ProjHalf": pp.REAL, "ProjWater": pp.REAL, "Draw": pp.REAL,
}
# set per placed actor from the export (instance editable)
EDITABLE = ("RiverPoints", "RiverHalf", "FishSpecies", "FishCm", "SpeciesBite", "SpeciesLabel", "SpeciesWord", "SpeciesMeshes",
            "RateScale")


def river_project(bp):
    g, p = pp.function(bp, "RiverProject", [("Point", pp.VEC)], [("Abs", pp.REAL), ("Half", pp.REAL), ("Water", pp.REAL)])
    g.set("ProjAbs", 1e12)
    last = g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("RiverPoints")), B=2)
    i, done = g.count(0, last)
    a, b = g.item(g.get("RiverPoints"), i), g.item(g.get("RiverPoints"), g.op("Add_IntInt", A=i, B=1))
    seg = horizontal(g, subtract(g, b, a))
    length = g.op("FMax", A=g.op("VSize", A=seg), B=.001)
    along = g.op("Divide_VectorFloat", A=seg, B=length)
    k = g.op("FClamp", Value=g.op("Dot_VectorVector", A=horizontal(g, subtract(g, p["Point"], a)), B=along), Min=0, Max=length)
    foot = add(g, horizontal(g, a), g.op("Multiply_VectorFloat", A=along, B=k))
    distance = g.op("VSize", A=subtract(g, horizontal(g, p["Point"]), foot))
    g.branch(g.op("Less_DoubleDouble", A=distance, B=g.get("ProjAbs")))
    fraction = g.op("Divide_DoubleDouble", A=k, B=length)
    g.set("ProjAbs", distance)
    g.set("ProjHalf", g.op("Lerp", A=g.item(g.get("RiverHalf"), i),
                           B=g.item(g.get("RiverHalf"), g.op("Add_IntInt", A=i, B=1)), Alpha=fraction))
    g.set("ProjWater", g.op("Lerp", A=z_of(g, a), B=z_of(g, b), Alpha=fraction))
    g = g.fork(done, 700)
    g.ret(Abs=g.get("ProjAbs"), Half=g.get("ProjHalf"), Water=g.get("ProjWater"))


def z_of(g, vector):
    return g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=vector)


def find_fish(bp, spec):
    g, _ = pp.function(bp, "FindFish")
    count = len(spec["fish"])
    g.branch(g.op("Less_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("FishActors")), B=count))
    g.run(ARRAY + "Array_Clear", TargetArray=g.get("FishActors"))
    g.run(ARRAY + "Array_Clear", TargetArray=g.get("FishShy"))
    i, done = g.count(0, count - 1)
    tag = g.pure(TEXT + "Conv_StringToName", InString=g.pure(TEXT + "Concat_StrStr", A="river-fish:",
                                                                  B=g.pure(TEXT + "Conv_IntToString", InInt=i)))
    found = g.node_of("GameplayStatics:GetAllActorsWithTag", Tag=tag)
    actors = pp.out(found, "OutActors")
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=actors), B=0))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("FishActors"), NewItem=g.item(actors, 0))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("FishShy"), NewItem=0)
    # a fish not there yet (the site level still loading) leaves the list short: empty it, so the next frame looks again
    g = g.fork(done, 600)
    g.branch(g.op("Less_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("FishActors")), B=count))
    g.run(ARRAY + "Array_Clear", TargetArray=g.get("FishActors"))


def appetite(bp, spec):
    g, _ = pp.function(bp, "Appetite")
    bite = spec["bite"]
    g.run(ME + "FindFish")
    g.run(ARRAY + "Array_Clear", TargetArray=g.get("Weights"))
    g.set("AppetiteSum", 0)
    g.set("Near", 0)
    g.set("Picked", -1)
    last = g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("FishActors")), B=1)
    i, done = g.count(0, last)
    fish = g.item(g.get("FishActors"), i)
    distance = g.op("Vector_Distance2D", V1=location(g, fish), V2=g.get("WaterPoint"))
    awake = g.op("LessEqual_DoubleDouble", A=g.item(g.get("FishShy"), i), B=game_time(g))
    close = g.op("LessEqual_DoubleDouble", A=distance, B=bite["radiusCm"])
    appetite_of = g.item(g.get("SpeciesBite"), g.item(g.get("FishSpecies"), i))
    weight = g.op("Multiply_DoubleDouble", A=appetite_of,
                  B=g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=1, B=g.op("Divide_DoubleDouble", A=distance, B=bite["radiusCm"]))))
    weight = g.op("SelectFloat", A=weight, B=0, bPickA=g.op("BooleanAND", A=awake, B=close))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("Weights"), NewItem=weight)
    g.set("AppetiteSum", g.op("Add_DoubleDouble", A=g.get("AppetiteSum"), B=weight))
    g.set("Near", g.op("Add_IntInt", A=g.get("Near"), B=g.op("SelectInt", A=1, B=0, bPickA=g.op("Greater_DoubleDouble", A=weight, B=0))))
    g = g.fork(done, 800)
    g.set("AppetiteRate", g.op("Multiply_DoubleDouble", A=bite["rate"], B=g.get("AppetiteSum")))
    g.branch(g.op("Greater_DoubleDouble", A=g.get("AppetiteSum"), B=0))
    # the web's pick: r = rnd x sum, the first fish whose running weight takes r to 0 or below
    g.set("Draw", g.op("Multiply_DoubleDouble", A=g.op("RandomFloat"), B=g.get("AppetiteSum")))
    j, _ = g.count(0, g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Weights")), B=1))
    g.branch(g.op("Less_IntInt", A=g.get("Picked"), B=0))
    w = g.item(g.get("Weights"), j)
    g.branch(g.op("Greater_DoubleDouble", A=w, B=0))
    g.set("Draw", g.op("Subtract_DoubleDouble", A=g.get("Draw"), B=w))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("Draw"), B=0))
    g.set("Picked", j)


def try_bite(bp, spec, phase_of_bite):
    g, _ = pp.function(bp, "TryBite")
    bite = spec["bite"]
    g.run(ME + "Appetite")
    none = g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("Picked"), B=0)), 500)
    # the web's idle hint: no fish near the float for a while
    none.branch(none.op("Not_PreBool", A=none.get("Hinted")))
    none.branch(none.op("Greater_DoubleDouble", A=none.op("Subtract_DoubleDouble", A=game_time(none), B=none.get("StateSince")),
                        B=bite["idleHintSeconds"]))
    none.set("Hinted", True)
    none.run(ME + "Say", Words="Inga fiskar i närheten – prova ett annat ställe")
    rate = g.op("Multiply_DoubleDouble", A=g.get("AppetiteRate"), B=g.get("RateScale"))
    dt = g.pure("GameplayStatics:GetWorldDeltaSeconds")
    chance = g.op("Subtract_DoubleDouble", A=1, B=g.op("Exp", A=g.op("Multiply_DoubleDouble", A=-1, B=g.op("Multiply_DoubleDouble", A=rate, B=dt))))
    g.branch(g.op("Less_DoubleDouble", A=g.op("RandomFloat"), B=chance))
    g.set("Hooked", g.get("Picked"))
    g.run(ME + "SetPhase", Phase=phase_of_bite)


def show_catch(bp):
    g, _ = pp.function(bp, "ShowCatch")
    g.set("CatchSpecies", g.item(g.get("FishSpecies"), g.get("Hooked")))
    g.set("CatchCm", g.item(g.get("FishCm"), g.get("Hooked")))
    g.set("HasCatch", True)
    catch = g.get("Catch")
    body = g.pure("Actor:GetComponentByClass", catch, ComponentClass="/Script/Engine.StaticMeshComponent")
    body = g.cast(body, ["CastToStaticMeshComponent", "CastToActorComponent"], u.ActorComponent.static_class(),
                  u.StaticMeshComponent.static_class())
    g.run("StaticMeshComponent:SetStaticMesh", body, NewMesh=g.item(g.get("SpeciesMeshes"), g.get("CatchSpecies")))
    size = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("CatchCm")), B=100)
    g.run("Actor:SetActorScale3D", g.get("Catch"), NewScale3D=g.op("MakeVector", X=size, Y=size, Z=size))
    words = join(g, ["Du fick en ", g.item(g.get("SpeciesWord"), g.get("CatchSpecies")), ", ",
                     g.pure(TEXT + "Conv_IntToString", InInt=g.get("CatchCm")), " cm!"])
    g.run(ME + "Say", Words=words)


def release(bp, home):
    g, _ = pp.function(bp, "Release")
    g.set("HasCatch", False)
    g.set("Released", g.op("Add_IntInt", A=g.get("Released"), B=1))
    g.run("Actor:SetActorHiddenInGame", g.get("Catch"), bNewHidden=True)
    g.run(ME + "Say", Words=join(g, ["Du släppte tillbaka en ", g.item(g.get("SpeciesWord"), g.get("CatchSpecies")), " i ån."]))
    g.run(ME + "SetPhase", Phase=home)


def say(bp):
    g, p = pp.function(bp, "Say", [("Words", pp.STRING)])
    g.set("Notice", p["Words"])
    g.set("NoticeUntil", g.op("Add_DoubleDouble", A=game_time(g), B=4))


def join(g, parts):
    value = parts[0]
    for part in parts[1:]:
        value = g.pure(TEXT + "Concat_StrStr", A=value, B=part)
    return value


def build(bp, spec, phases):
    """After RiverProject (river_project) and SetPhase."""
    find_fish(bp, spec)
    appetite(bp, spec)
    say(bp)
    try_bite(bp, spec, phases["BITE"])
    show_catch(bp)
    release(bp, phases["HOME"])
