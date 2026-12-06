"""#2651 (part of #2342): the web's washing up by hand (src/dishes.js `wash`) for the active local player.

    run-python.ps1 tools/unreal-engine/python/build_dishes.py [<measurements.json>] [--force | --check]

Builds /Game/Lunden/Dishes/BPC_LundenDishes, a character component (player-extensions.json row Dishes):
  Levels         each washable kitchen thing's cleanliness (items.js `clean`: 0 clean, 1 used, 2 dirty), kept in the active
                 player's KitchenValues as l1007.dishes.<carry id> (missing = clean, as Life.restock gives; Återställ hemmet
                 clears KitchenValues, so the home's dishes start clean again, as the web's restock).
  TryUse(Held, HitActor) -> Used
                 called by BPC_LundenHand.TryUse before its stores (dishes_hand.py): a washable thing in the hand aimed at
                 a kitchen tap of LIFE.wash.taps: a closed tap is turned on; a clean thing turns it off (the wash row is
                 quiet, the tap's own row is next); a used or dirty thing starts the scrub of LIFE.wash.seconds.
  Finish()       the scrub's end: still in the hand and the tap still running -> clean, saved at once, and the task
                 goals the web's 'washed' event completes (BPC_LundenTasks.CompleteGoal: washDish.wash, resetKitchen.dishes).
  Soil(Id, Level) -> Changed
                 makes a thing used or dirty (never cleaner); the hook for the eating and drinking flows still to be ported
                 (the web's bite / sip, #2651 child issues) and for the test.
  ApplyLooks()   a used or dirty thing shows darker (a tint on its BaseColorFactor; the web draws smears, a film and a
                 ring: lifemodels.js. Deviation, the tints are assumptions).
Data: tools/unreal-engine/dishes-contract.json (src/dishes.js, LIFE.wash, ITEMS) and measurements.json (the carry items
with a store type, the taps by name).
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp

ROOT = "/Game/Lunden/Dishes"
COMPONENT = ROOT + "/BPC_LundenDishes"
PROFILE = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
DATA = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
TASKS = pp.class_path("/Game/Lunden/Tasks/BPC_LundenTasks")
TAP = pp.class_path("/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor")
INTERACTION = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
CONTRACT = REPO / "tools/unreal-engine/dishes-contract.json"
SPEC_TAG = "Lunden.DishesSpec"
ME = pp.class_path(COMPONENT) + ":"
SAVE_MAP = "KitchenValues"
KEY = "l1007.dishes."
MAP = "/Script/Engine.BlueprintMapLibrary:"
K, A, S, G = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "GameplayStatics:"
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
COLOUR = pp.BP.get_struct_type(u.LinearColor.static_struct())
MID = pp.BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class())
STRINGS = pp.array(pp.STRING)
FUNCTIONS = ("Key", "Find", "CollectLooks", "ApplyLooks", "Restore", "Commit", "Soil", "Finish", "TryUse")
# Unreal-only stand-ins for the web's smears / film / ring (lifemodels.js): the base colour times these (assumption)
TINTS = {1: (0.9, 0.86, 0.78), 2: (0.72, 0.6, 0.45)}


def read_spec(path):
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    if contract["formatVersion"] != 1 or contract["levels"] != ["clean", "used", "dirty"]:
        raise RuntimeError("Invalid dishes contract")
    interaction = json.loads(path.read_text(encoding="utf-8"))["interaction"]
    types = {w["type"]: w for w in contract["washable"]}
    items = [{"id": i["id"], "name": i["name"], "type": i["store"]["type"]} for i in interaction["carry"]["items"]
             if i.get("store", {}).get("type") in types]
    if not items:
        raise RuntimeError("No washable carry item in the export")
    for item in items:
        if types[item["type"]]["start"] != "clean":
            raise RuntimeError(f"{item['id']} would not start clean: Levels' missing value is clean")
    taps = [t["id"] for t in interaction["taps"] if t["name"] in contract["taps"] and not t["shower"]]
    if len(taps) != len(contract["taps"]):
        raise RuntimeError(f"The export does not name the wash taps {contract['taps']}")
    return {"items": items, "taps": taps, "seconds": contract["washSeconds"], "goals": contract["goals"]}


def is_valid(g, obj):
    return g.pure(K + "IsValid", Object=obj)


def merge(g, pins, y):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        pp.link(pin, pp.inp(node, "execute"))
    return g.fork(pp.out(node, "then"), y)


def build_functions(bp):
    g, p = pp.function(bp, "Key", [("Index", pp.INT)], [("Key", pp.STRING)], pure=True)
    ident = g.pure(S + "Conv_NameToString", InName=g.item(g.get("ItemTags"), p["Index"]))
    g.ret(Key=g.pure(S + "Concat_StrStr", A=KEY, B=ident))

    # Find(Thing) -> Index: the washable thing the actor is (its export id is an actor tag), or -1
    g, p = pp.function(bp, "Find", [("Thing", ACTOR)], [("Index", pp.INT)])
    g.set("Found", -1)
    invalid = g.branch(is_valid(g, p["Thing"]))
    tag, i, done = g.loop(g.get("ItemTags"))
    g.branch(g.pure("Actor:ActorHasTag", target=p["Thing"], Tag=tag))
    g.set("Found", i)
    end = merge(g, [done, invalid], 500)
    end.ret(Index=end.get("Found"))

    # CollectLooks(): a dynamic material on every mesh of every washable thing, with its own base colour remembered
    g, _ = pp.function(bp, "CollectLooks")
    for var in ("Looks", "LookItem", "LookColour"):
        g.run(A + "Array_Clear", TargetArray=g.get(var))
    tag, i, _ = g.loop(g.get("ItemTags"))
    root, _, _ = g.loop(g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag))
    g.run(A + "Array_Clear", TargetArray=g.get("Parts"))
    g.run(A + "Array_Add", TargetArray=g.get("Parts"), NewItem=root)
    g.run(A + "Array_Append", TargetArray=g.get("Parts"), SourceArray=g.pure(
        "Actor:GetAttachedActors", target=root, result="OutActors", bResetArray=True, bRecursivelyIncludeAttachedActors=True))
    actor, _, _ = g.loop(g.get("Parts"))
    found, _, _ = g.loop(g.pure("Actor:K2_GetComponentsByClass", target=actor, ComponentClass="/Script/Engine.StaticMeshComponent"))
    mesh = g.cast(found, ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class())
    material = g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=mesh, ElementIndex=0)
    g.branch(is_valid(g, material))
    g.run(A + "Array_Add", TargetArray=g.get("Looks"), NewItem=material)
    g.run(A + "Array_Add", TargetArray=g.get("LookItem"), NewItem=i)
    g.run(A + "Array_Add", TargetArray=g.get("LookColour"), NewItem=g.pure(
        "MaterialInstanceDynamic:K2_GetVectorParameterValue", target=material, ParameterName="BaseColorFactor"))

    g, _ = pp.function(bp, "ApplyLooks")
    look, i, _ = g.loop(g.get("Looks"))
    level = g.item(g.get("Levels"), g.item(g.get("LookItem"), i))
    tint = g.op("SelectColor", A=g.get("DirtyTint"), B=g.get("UsedTint"), bPickA=g.op("GreaterEqual_IntInt", A=level, B=2))
    tint = g.op("SelectColor", A=tint, B="(R=1.000000,G=1.000000,B=1.000000,A=1.000000)", bPickA=g.op("Greater_IntInt", A=level, B=0))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=look, ParameterName="BaseColorFactor",
          Value=g.op("Multiply_LinearColorLinearColor", A=g.item(g.get("LookColour"), i), B=tint))

    # Restore(): the active player's levels once the kitchen is loaded (a looping timer until then)
    g, _ = pp.function(bp, "Restore")
    level = g.pure(G + "GetStreamingLevel", PackageName=INTERACTION)
    g.branch(is_valid(g, level))
    g.branch(g.pure("LevelStreaming:IsLevelVisible", target=level))
    loaded = g.pure(PROFILE + ":LoadSave", result="Save")
    g.branch(is_valid(g, loaded))
    g.set("Profile", g.get("PlayerId", DATA, loaded))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("Profile"))))
    g.run(K + "K2_ClearTimer", FunctionName="Restore")
    values = g.get(SAVE_MAP, DATA, loaded)
    _, i, done = g.loop(g.get("ItemTags"))
    mark = g.node_of(MAP + "Map_Find", TargetMap=values, Key=g.pure(ME + "Key", result="Key", Index=i))
    saved = g.op("Clamp", Value=g.op("Round", A=pp.out(mark, "Value")), Min=0, Max=2)
    g.run(A + "Array_Set", TargetArray=g.get("Levels"), Index=i, Item=saved, bSizeToFit=False)
    g.exec = done
    g.run(ME + "CollectLooks")
    g.run(ME + "ApplyLooks")
    g.set("Ready", True)

    # Commit(Index, Level): read the profile right before writing, so its other keys survive
    g, p = pp.function(bp, "Commit", [("Index", pp.INT), ("Level", pp.INT)])
    saved = g.pure(PROFILE + ":LoadSave", result="Save")
    g.branch(is_valid(g, saved))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", DATA, saved), B=g.get("Profile")))
    g.run(MAP + "Map_Add", TargetMap=g.get(SAVE_MAP, DATA, saved), Key=g.pure(ME + "Key", result="Key", Index=p["Index"]),
          Value=g.op("Conv_IntToDouble", InInt=p["Level"]))
    written = g.run(PROFILE + ":WriteSave", Save=saved)
    g.branch(pp.out(written, "Success"))
    g.run(A + "Array_Set", TargetArray=g.get("Levels"), Index=p["Index"], Item=p["Level"], bSizeToFit=False)
    g.run(ME + "ApplyLooks")

    # Soil(Id, Level) -> Changed: used (1) or dirty (2), never cleaner than it is
    g, p = pp.function(bp, "Soil", [("Id", pp.STRING), ("Level", pp.INT)], [("Changed", pp.BOOL)])
    g.set("Found", -1)
    tag, i, done = g.loop(g.get("ItemTags"))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.pure(S + "Conv_NameToString", InName=tag), B=p["Id"]))
    g.set("Found", i)
    g = g.fork(done, 500)
    found = g.get("Found")
    known = g.op("BooleanAND", A=g.get("Ready"), B=g.op("GreaterEqual_IntInt", A=found, B=0))
    no = g.branch(g.op("BooleanAND", A=known, B=g.op("InRange_IntInt", Value=p["Level"], Min=1, Max=2,
                                                     InclusiveMin=True, InclusiveMax=True)))
    same = g.branch(g.op("Greater_IntInt", A=p["Level"], B=g.item(g.get("Levels"), g.get("Found"))))
    g.run(ME + "Commit", Index=g.get("Found"), Level=p["Level"])
    g.ret(Changed=True)
    merge(g, [no, same], 800).ret(Changed=False)

    # Finish(): the scrub is over (dishes.js wash commit + emit 'washed')
    g, _ = pp.function(bp, "Finish")
    thing = g.get("JobActor")
    g.branch(is_valid(g, thing))
    camera = g.pure(G + "GetPlayerCameraManager", PlayerIndex=0)
    g.branch(g.op("EqualEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=thing), B=camera))
    tap = g.get("JobTap")
    g.branch(is_valid(g, tap))
    g.branch(g.get("TargetOpen", TAP, tap))
    g.run(ME + "Commit", Index=g.get("JobItem"), Level=0)
    g.set("Washed", g.op("Add_IntInt", A=g.get("Washed"), B=1))
    pawn = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPawn"], u.Pawn.static_class())
    tasks = g.pure("Actor:GetComponentByClass", target=g.pure("Pawn:GetController", target=pawn), ComponentClass=TASKS)
    g.branch(is_valid(g, tasks))
    typed = pp.cast_component(g, tasks, TASKS.rsplit(".", 1)[0])
    task, i, _ = g.loop(g.get("GoalTasks"))
    g.run(TASKS + ":CompleteGoal", target=typed, Task=task, Goal=g.item(g.get("GoalIds"), i))

    # TryUse(Held, HitActor) -> Used
    g, p = pp.function(bp, "TryUse", [("Held", ACTOR), ("HitActor", ACTOR)], [("Used", pp.BOOL)])
    unready = g.branch(g.get("Ready"))
    index = pp.out(g.run(ME + "Find", Thing=p["Held"]), "Index")
    other = g.branch(g.op("GreaterEqual_IntInt", A=index, B=0))
    g.set("Aimed", index)
    missed = g.branch(is_valid(g, p["HitActor"]))
    parent = g.pure("Actor:GetAttachParentActor", target=p["HitActor"])
    cast = g.at(g.g.create_node_from_name("Utilities|Casting|CastToActor", u.Vector2D(), []))
    if not g.g.retarget_node_class(cast, u.Actor.static_class(), u.load_class(None, TAP)):
        raise RuntimeError("Could not cast to the kitchen tap")
    g.step(cast)
    pp.link(parent, pp.inp(cast, "Object"))
    tap = pp.cast_out(cast)
    elsewhere = g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("TapIds"), ItemToFind=g.get("Id", TAP, tap)))
    idle = g.branch(g.pure(K + "K2_IsTimerActive", FunctionName="Finish"))
    g.ret(Used=True)  # (scrubbing: the press is taken, nothing more)
    g = g.fork(idle, 1300)
    closed = g.branch(g.get("TargetOpen", TAP, tap))
    clean = g.branch(g.op("Greater_IntInt", A=g.item(g.get("Levels"), g.get("Aimed")), B=0))
    g.set("JobItem", g.get("Aimed"))
    g.set("JobActor", p["Held"])
    g.set("JobTap", tap)
    g.run(K + "K2_SetTimer", FunctionName="Finish", Time=g.get("WashSeconds"), bLooping=False)
    g.ret(Used=True)
    on = g.fork(closed, 1600)
    on.run(TAP + ":OpenDoor", target=tap)
    on.ret(Used=True)
    off = g.fork(clean, 1850)
    off.run(TAP + ":CloseDoor", target=tap)
    off.ret(Used=True)
    merge(g, [unready, other, missed, pp.out(cast, "CastFailed"), elsewhere], 2100).ret(Used=False)


def build(spec):
    if SAVE_MAP not in {str(n) for n in pp.BP.list_member_variable_names(pp.ASSETS.load_asset(DATA.split(".")[0]))}:
        raise RuntimeError("The profile must provide KitchenValues first (build_save.py)")
    if not u.load_class(None, TASKS):
        raise RuntimeError("Build the tasks first (build_tasks.py)")
    bp = pp.fresh_component(COMPONENT, FUNCTIONS)
    pp.variables(bp, {"ItemTags": pp.array(pp.NAME), "ItemNames": STRINGS, "Levels": pp.array(pp.INT), "TapIds": STRINGS,
                      "WashSeconds": pp.REAL, "GoalTasks": STRINGS, "GoalIds": STRINGS, "UsedTint": COLOUR,
                      "DirtyTint": COLOUR, "Profile": pp.STRING, "Ready": pp.BOOL, "Found": pp.INT, "Aimed": pp.INT,
                      "Parts": pp.array(ACTOR), "Looks": pp.array(MID), "LookItem": pp.array(pp.INT),
                      "LookColour": pp.array(COLOUR), "JobItem": pp.INT, "JobActor": ACTOR,
                      "JobTap": pp.BP.get_object_reference_type(u.load_class(None, TAP)), "Washed": pp.INT})
    build_functions(bp)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(K + "K2_SetTimer", FunctionName="Restore", Time=.25, bLooping=True)
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    items = spec["items"]
    for name, value in {
        "ItemTags": [u.Name(i["id"]) for i in items], "ItemNames": [i["name"] for i in items], "Levels": [0] * len(items),
        "TapIds": spec["taps"], "WashSeconds": float(spec["seconds"]),
        "GoalTasks": [g["task"] for g in spec["goals"]], "GoalIds": [g["goal"] for g in spec["goals"]],
        "UsedTint": u.LinearColor(*TINTS[1], 1), "DirtyTint": u.LinearColor(*TINTS[2], 1),
        "Found": -1, "Aimed": -1, "JobItem": -1,
    }.items():
        defaults.set_editor_property(name, value)
    return bp


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    spec = read_spec(Path(args[0]) if args else PROJECT / "Import/measurements.json")
    stamp = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + json.dumps(spec, sort_keys=True).encode()).hexdigest()
    asset = pp.ASSETS.load_asset(COMPONENT) if pp.ASSETS.does_asset_exist(COMPONENT) else None
    if asset and pp.ASSETS.get_metadata_tag(asset, SPEC_TAG) == stamp and "--force" not in argv:
        pp.compiled(asset)
    elif "--check" in argv:
        raise RuntimeError(f"Rebuild the dishes component from the current export and contract ({stamp[:16]})")
    else:
        asset = build(spec)
        pp.ASSETS.set_metadata_tag(asset, SPEC_TAG, stamp)
        pp.compiled(asset)
        if not pp.ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + COMPONENT)
    u.log(f"LUNDEN_DISHES_OK items={len(spec['items'])} taps={spec['taps']} spec={stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
