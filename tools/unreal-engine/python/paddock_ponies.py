"""The paddock's two ponies (#2658): the web's rigged pony per coat and its sampled day on the paddock's waypoints.

The export (tools/unreal-engine/export-paddock-ponies.js) writes one skeletal zone per pony (`paddock-pony-<name>`, the
web's ponyFigure, src/ponymodel.js, with that pony's coat as vertex colours and its idle/walk/graze/pet clips) and
`site.paddockPonies`: 5 samples a second of the web's own Paddock simulation. build_site.py places them in the streamed
site level next to the mallards, with a frame-following patrol
(install_tick; the mallards' former patrol, kept here after #2662 baked their whole day instead).

#2659: petting and the shelter's hay. BP_LundenPaddockPony is versioned (/Game/Lunden/Paddock, not Generated) because
BPC_LundenHand.TryUse names it (pony_hand.py): its Pick box (the web's invisible pick box, src/paddock.js picks) blocks
only the view ray, so E on a pony calls Pet(From = the eye). The pony stops (the patrol's cursor waits), turns its body
to the visitor at the web's turn rate and plays the pet clip for PADDOCK.pony.pet s; a fresh pat (not while it is
already petted) whinnies (pony_audio.py, sfx.whinny at the pony's pitch), sends the web's ten hearts up from above its
head (src/pingping.js Hearts at the pony scale: StaticMeshActors on a plane with the generated heart material, turned to
the camera), counts in Pets and sets Discovered (the bestiary id `pony:<name>`, #2347's hook; Unreal has no bestiary
entry for it yet). When the pat ends it turns back to its sampled heading and walks on. The sample now includes the
ponies' walks to the hay boxes under the shelter roof (src/paddockfeed.js, #1396; their meshes are nodes of the paddock
zone, `paddock-hay-<i>` with its origin on the box floor): while its sampled state is `feed` and it is not petted, the
hay of its own box (slot i for pony i, as the web) goes down at PADDOCK.feed.rate a second and is refilled
refillSeconds after it ran empty; the hay actor's height scale follows the amount, as the web's vertex shader.
Retraced, a feeding stretch keeps its heading to the box, with a turn on the spot before and after it. #2961: where the
replay reaches the box after it ran empty, the pony stands at it (idle, not eating) until the refill, as the web's pony
stops feeding at an empty box.
"""

import hashlib
import json
import math
from pathlib import Path

import unreal as u

import player_parts as pp
import pony_audio
import pony_motion
import pony_share
import pony_voice
import paddock_grass
import room_audio
import snow_cover

PREFIX = "paddock-pony-"
GAITS = ("idle", "walk", "graze", "pet")
PET = GAITS.index("pet")
COAT = "M_PonyCoat"
ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
MEL = u.MaterialEditingLibrary
DEST = "/Game/Lunden/Paddock"  # #2659: versioned, the hand names it
CONTROL = DEST + "/BP_LundenPaddockPony"
CONTROL_CLASS = pp.class_path(CONTROL)
ME = CONTROL_CLASS + ":"
GENERATED = "/Game/Lunden/Generated/PaddockPonies"  # #2660: outside the paddock zone folder (its import stamp)
HEART = GENERATED + "/M_LundenPonyHeart"
PLANE = "/Engine/BasicShapes/Plane.Plane"  # 100 x 100 cm, facing +Z
GRAPH_TAG = "Lunden.PaddockPonyGraph"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
SNOW = snow_cover.COLLECTION + "." + snow_cover.COLLECTION.rsplit("/", 1)[1]
WEATHER_STEP = 0.25  # s between UpdateWeather runs (the web's RainWatch runs per frame; 0.25 s is far below its 20 s)
STARTUP = 2.0  # s after BeginPlay in which snow lying puts the ponies straight into their stalls
MODES = ("patrol", "to-cover", "in-cover", "back", "curious", "watch", "home")  # #2950: the visitor's curiosity
SOURCES = (Path(__file__), Path(pony_audio.__file__), Path(pony_motion.__file__), Path(pony_share.__file__), Path(pony_voice.__file__), Path(paddock_grass.__file__))
ACTOR = BP.get_object_reference_type(u.Actor.static_class())
FIGURE = BP.get_object_reference_type(u.SkeletalMeshComponent.static_class())
CLIP = BP.get_object_reference_type(u.AnimationAsset.static_class())
ANIM_RATE = "/Script/Engine.SkeletalMeshComponent"  # #2950: GlobalAnimRateScale (the clips now play in the pony's ABP)
R, I, B, V = pp.REAL, pp.INT, pp.BOOL, pp.VEC
VARS = {
    "Bird": ACTOR,
    "Figure": FIGURE, "Positions": pp.array(V), "Yaws": pp.array(pp.ROT),
    "Gaits": pp.array(I), "Clips": pp.array(CLIP), "Rate": R,
    "Cursor": R, "ActiveGait": I,
    # #2659: the hay box of this pony
    "Feeds": pp.array(I), "HayTag": pp.NAME, "Hay": ACTOR, "HayAmount": R, "HayRefillAt": R, "HayRate": R,
    "HayEmpty": R, "HayRefill": R, "HayLook": R,
    # #2659: a pat
    "PetT": R, "PetSeconds": R, "TurnRate": R, "Face": V, "Returning": B, "Pets": I, "Discovered": B,
    "DiscoveryId": pp.STRING, "Whinny": BP.get_object_reference_type(u.SoundBase.static_class()), "HeadUp": R,
    "HeadAhead": R, "Hearts": pp.array(ACTOR), "HeartDir": pp.array(V), "HeartFrom": pp.array(V),
    "HeartVel": pp.array(V), "HeartStart": R, "HeartLife": R, "HeartStagger": R, "HeartCm": R, "HeartScale": R,
    # #2660: the shared clock, rain cover, the winter stall, the rug and the shelter's winter decor
    "ClockDriven": B, "Sky": ACTOR, "Lag": R, "CatchUp": R, "HayAt": pp.array(R), "Raw": R, "Index": I, "Other": ACTOR,
    "Mode": I, "Spot": I, "Stall": I, "SpotPoints": pp.array(V), "SpotYaws": pp.array(R), "SpotFaces": pp.array(B),
    "Routes": pp.array(I), "GridX0": R, "GridY0": R, "Cell": R, "GridNX": I, "GridNY": I, "WalkCm": R, "Arrive": R,
    "Gap": R, "RainOn": R, "RainOff": R, "RainDry": R, "SeekChance": R, "Choice": R, "SeekDelay": R, "ReleaseDelay": R,
    "WinterDelay": R, "RainNow": R, "SnowNow": R, "KeyNow": R, "Wanted": B, "DryFor": R, "Winter": B, "WinterSeen": B,
    "Started": B, "Decided": B, "Seek": B, "ShowerAt": R, "ShowerKey": R, "ReleaseAt": R, "WinterAt": R, "Best": I,
    "BestScore": R, "Taken": V, "HasTaken": B, "Back": pp.array(V), "BackI": I, "BackDone": B, "BackCursor": R,
    "ChainP": V, "Eta": R, "BornAt": R, "Step": R, "Heading": R, "Covers": I,
    "Rug": ACTOR, "RugTag": pp.NAME, "RugYaw": R, "Decor": pp.array(ACTOR), "DecorTags": pp.array(pp.NAME),
    "HeartsLive": B, "HeartNow": R, "HeartDelay": pp.array(R), "HeartPhase": pp.array(R), "HeartFade": R, "HeartT": R, "HeartWobble": R, "HeartOut": R, "HeartDrift": R, "PickHalf": V, "PickLift": R, "PickAhead": R,
    **pony_motion.VARS, **pony_motion.seq_vars(),  # #2950
    **pony_voice.VARS, **pony_voice.seq_vars(), **paddock_grass.VARS,  # #2951
}
FUNCTIONS = ("PlayGait", "AdvancePatrol", "StepHay", "ShowHay", "FindHay", "StepHearts", "Burst", "Pet", "PetStep", "ReturnStep",
             "Follow", "WrapCursor", "UpdateCursor", "ReadSky", "RainWatch", "WinterEdge", "Choose", "ReadOther",
             "ChooseSpot", "StartBack", "Rejoin", "CellOf", "RoutePoint", "WalkTo", "ShelterStep", "UpdateWeather",
             "ShowWinter", "PlaceInStall", "Claim") + pony_motion.FUNCTIONS + pony_share.FUNCTIONS + pony_voice.FUNCTIONS + paddock_grass.FUNCTIONS
HEART_CODE = """float2 p = (UV - 0.5) * 2.7;
p.y = 0.2 - p.y;
float a = p.x * p.x + p.y * p.y - 1.0;
return (a * a * a - p.x * p.x * p.y * p.y * p.y) <= 0.0 ? 1.0 : 0.0;"""
HEART_RGB = (1.0, 0.42, 0.62)  # src/pingping.js Hearts.update: the big (scale > 1) hearts' opaque pink
HEART_GLOW = 0.6  # #2659 *guess*: the web draws them untonemapped; lit pink plus this glow reads by day and by night


def zones(spec):
    return tuple(model["zone"] for model in (spec or {}).get("models", []))


def clips_in(folder):
    assets = [ASSETS.load_asset(path) for path in ASSETS.list_assets(folder, recursive=True)]
    rigs = [asset for asset in assets if isinstance(asset, u.SkeletalMesh)]
    if len(rigs) != 1:
        raise RuntimeError(f"Expected one pony skeletal mesh in {folder}, got {len(rigs)}")
    clips = {}
    for name in GAITS:
        candidates = [asset for asset in assets if isinstance(asset, u.AnimSequence) and asset.get_name().endswith(name)]
        if len(candidates) != 1:
            raise RuntimeError(f"Expected one pony {name} clip in {folder}, got {len(candidates)}")
        clips[name] = candidates[0]
    return rigs[0], clips


def check_clips(clips, model):
    for row in model["clips"]:
        if abs(clips[row["name"]].get_play_length() - row["seconds"]) > .1:
            raise RuntimeError(f"Imported pony clip changed duration: {row}")


def fingerprint(folder, spec):
    rig, clips = clips_in(folder)
    check_clips(clips, spec)
    materials = []
    for slot in rig.get_editor_property("materials"):
        material = slot.get_editor_property("material_interface")
        if not isinstance(material, u.MaterialInstanceConstant):
            raise RuntimeError("The pony has a slot without a glTF material instance")
        master = material.get_base_material()
        if not master or master.get_path_name() != f"{folder}/{COAT}.{COAT}":
            raise RuntimeError(f"The pony {material.get_name()} lost its vertex-colour coat")
        materials.append(material.get_path_name())
    if not materials:
        raise RuntimeError("The pony skeletal mesh has no material slots")
    paths = sorted(ASSETS.list_assets(folder, recursive=True))
    data = {"packages": paths, "coat": materials, "rig": rig.get_path_name(),
            "clips": [(name, asset.get_path_name(), round(asset.get_play_length(), 4)) for name, asset in clips.items()]}
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest(), 0, len(paths)


def import_model(glb, folder, model, overrides, motion=None):
    """Keep glTF COLOR_0 (the coat palette) on the skeletal renderer, as for the mallards. #3270: the coat's mane and
    twitch (pony_motion.coat_motion, #3202) go on here, before import_world.py writes the zone's stamp, so the stamped
    M_PonyCoat is the finished one and the builder below finds it current instead of resaving it in the stamped zone."""
    if not motion:
        raise RuntimeError("measurements.json site.paddockPonies lacks motion: re-export with this commit (#2950)")
    task = u.AssetImportTask()
    task.filename = str(glb)
    task.destination_path = folder
    task.automated = True
    task.save = True
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    rig, clips = clips_in(folder)
    check_clips(clips, model)
    master = ASSETS.duplicate_asset("/Game/Lunden/Materials/M_LundenGltfVertexColor", folder + "/" + COAT)
    if not master:
        raise RuntimeError("The Lunden glTF vertex colour material is required for the ponies")
    edit = u.MaterialEditingLibrary
    usage = u.MaterialUsage.MATUSAGE_SKELETAL_MESH
    if not edit.has_material_usage(master, usage):
        edit.set_base_material_usage(master, usage, True)
        edit.recompile_material(master)
    pony_motion.coat_motion(master, motion)
    if not ASSETS.save_loaded_asset(master, only_if_is_dirty=False):
        raise RuntimeError("Could not save the pony coat master")
    for slot in rig.get_editor_property("materials"):
        material = slot.get_editor_property("material_interface")
        if not isinstance(material, u.MaterialInstanceConstant) or not material.get_path_name().startswith(folder + "/"):
            raise RuntimeError("Expected a zone-local pony glTF material instance")
        settings = overrides(material)
        edit.set_material_instance_parent(material, master)
        material.set_editor_property("base_property_overrides", settings)
        edit.set_material_usage_override(material, usage, True, True)
        edit.update_material_instance(material)
        if not ASSETS.save_loaded_asset(material, only_if_is_dirty=False):
            raise RuntimeError("Could not save the pony coat")


def patrol_frames(frames, turn_frames, hay_turn_frames=0):
    """Close the observed route by retracing it, with stationary turns at the two ends. #2659: a feeding stretch keeps
    its heading to the hay box on the way back, with a turn on the spot (`hay_turn_frames`) before and after it."""
    turn = lambda frame, start: [
        {**frame, "yaw": frame["yaw"] + start + 180 * i / turn_frames, "gait": "idle", "feed": -1}
        for i in range(1, turn_frames + 1)
    ]
    def spin(frame, start, end):
        """A turn on the spot at `frame` from heading `start` to `end`, the short way round."""
        delta = (end - start + 180) % 360 - 180
        return [{**frame, "yaw": start + delta * k / hay_turn_frames, "gait": "idle", "feed": -1}
                for k in range(1, hay_turn_frames + 1)]

    back, rev, i = [], list(reversed(frames[:-1])), 0
    while i < len(rev):
        if rev[i].get("feed", -1) < 0 or not hay_turn_frames:
            back.append({**rev[i], "yaw": rev[i]["yaw"] + 180})
            i += 1
            continue
        j = i
        while j < len(rev) and rev[j].get("feed", -1) >= 0:
            j += 1
        first, last = rev[i], rev[j - 1]
        before = back[-1]["yaw"] if back else first["yaw"] + 180
        after = rev[j]["yaw"] + 180 if j < len(rev) else last["yaw"] + 180
        back += spin(first, before, first["yaw"]) + rev[i:j] + spin(last, last["yaw"], after)
        i = j
    return frames + turn(frames[-1], 0) + back + turn(frames[0], 180)[:-1]


def op(g, name, **args):
    return g.op(name, **args)


def split(g, vector):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=vector)
    return [pp.out(node, k) for k in "XYZ"]


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = op(g, "BooleanAND", A=first, B=other)
    return first


def now(g):
    return g.pure("GameplayStatics:GetTimeSeconds")


def lerp_sample(g):
    """The sampled position and heading at the cursor, and the sample index."""
    count = g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Positions"))
    index = op(g, "FFloor", A=g.get("Cursor"))
    following = op(g, "Percent_IntInt", A=op(g, "Add_IntInt", A=index, B=1), B=count)
    alpha = op(g, "Subtract_DoubleDouble", A=g.get("Cursor"), B=op(g, "Conv_IntToDouble", InInt=index))
    pos = op(g, "VLerp", A=g.item(g.get("Positions"), index), B=g.item(g.get("Positions"), following), Alpha=alpha)
    rota = op(g, "RLerp", A=g.item(g.get("Yaws"), index), B=g.item(g.get("Yaws"), following), Alpha=alpha, bShortestPath=True)
    return pos, rota, index


def play_gait(g, gait):
    g.branch(op(g, "NotEqual_IntInt", A=g.get("ActiveGait"), B=gait))
    g.set("ActiveGait", gait)  # #2950: the pony's Animation Blueprint crossfades to the gait's clip


def step_hay(bp):
    """StepHay(Delta, Eating): src/paddockfeed.js step/update: a bite of `rate` a second while it eats, refilled to 1
    `refillSeconds` after it ran empty; the hay actor's height follows the amount (the web's aAmount). #2660: on the
    shared clock (ClockDriven) the amount is the one the baked day has at the cursor (HayAt, the same rules run over
    the day in build), so every client shows the same hay, also one that joins later."""
    g, p = pp.function(bp, "StepHay", [("Delta", R), ("Eating", B)])
    local = g.branch(g.get("ClockDriven"))
    g.set("HayAmount", g.item(g.get("HayAt"), op(g, "FFloor", A=g.get("Cursor"))))
    g.run(ME + "ShowHay")
    g = g.fork(local, 400)
    t = now(g)
    eaten = op(g, "FMax", A=0.0, B=op(g, "Subtract_DoubleDouble", A=g.get("HayAmount"),
                                          B=op(g, "Multiply_DoubleDouble", A=g.get("HayRate"), B=p["Delta"])))
    g.set("HayAmount", op(g, "SelectFloat", A=eaten, B=g.get("HayAmount"), bPickA=p["Eating"]))
    ran_out = both(g, op(g, "LessEqual_DoubleDouble", A=g.get("HayAmount"), B=g.get("HayEmpty")),
                   op(g, "Less_DoubleDouble", A=g.get("HayRefillAt"), B=0.0))
    g.set("HayRefillAt", op(g, "SelectFloat", A=op(g, "Add_DoubleDouble", A=t, B=g.get("HayRefill")),
                                B=g.get("HayRefillAt"), bPickA=ran_out))
    due = both(g, op(g, "GreaterEqual_DoubleDouble", A=g.get("HayRefillAt"), B=0.0),
               op(g, "GreaterEqual_DoubleDouble", A=t, B=g.get("HayRefillAt")))
    g.set("HayAmount", op(g, "SelectFloat", A=1.0, B=g.get("HayAmount"), bPickA=due))
    g.set("HayRefillAt", op(g, "SelectFloat", A=-1.0, B=g.get("HayRefillAt"), bPickA=due))
    g.run(ME + "ShowHay")


def show_hay(bp):
    """ShowHay: the hay actor's height scale is the amount; the parts are looked for while one is missing."""
    g, _ = pp.function(bp, "ShowHay")
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hay")))
    g.run("Actor:SetActorScale3D", target=g.get("Hay"),
          NewScale3D=op(g, "MakeVector", X=1.0, Y=1.0, Z=op(g, "FMax", A=g.get("HayAmount"), B=0.001)))
    complete = both(g, g.pure("KismetSystemLibrary:IsValid", Object=g.get("Rug")),
                    op(g, "EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Decor")),
                       B=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("DecorTags"))))
    incomplete = g.branch(complete)
    for k, exec_pin in enumerate((missing, incomplete)):
        f = g.fork(exec_pin, 500 + 300 * k)
        f.branch(op(f, "Greater_DoubleDouble", A=now(f), B=f.get("HayLook")))
        f.run(ME + "FindHay")


def find_hay(bp):
    """FindHay: the paddock zone's hay actor of this pony (tag `paddock-hay-<i>`), once its level has streamed in;
    looked for at most once a second. Made movable so its height can follow the amount."""
    g, _ = pp.function(bp, "FindHay")
    g.set("HayLook", op(g, "Add_DoubleDouble", A=now(g), B=1.0))
    found = pp.out(g.run("GameplayStatics:GetAllActorsWithTag", Tag=g.get("HayTag")), "OutActors")
    g.branch(op(g, "Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=found), B=0))
    g.set("Hay", g.item(found, 0))
    g.run("SceneComponent:SetMobility", target=g.pure("Actor:K2_GetRootComponent", target=g.get("Hay")),
          NewMobility="Movable")
    find_rug(g.fork(g.exec, 500))


def find_rug(g):
    """#2660: this pony's winter rug (tag `paddock-rug-<i>`), hung on the pony: snapped to its skeletal actor (the
    imported static mesh and the rig share their local axes; RugYaw 0), so it follows place, heading and scale as the web's
    rug shares the body's matrix; and the shelter's winter decor. Shown while snow lies (ShowWinter)."""
    rugs = pp.out(g.run("GameplayStatics:GetAllActorsWithTag", Tag=g.get("RugTag")), "OutActors")
    g.branch(op(g, "Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=rugs), B=0))
    g.set("Rug", g.item(rugs, 0))
    g.run("SceneComponent:SetMobility", target=g.pure("Actor:K2_GetRootComponent", target=g.get("Rug")),
          NewMobility="Movable")
    g.run("Actor:K2_AttachToActor", target=g.get("Rug"), ParentActor=g.get("Bird"), LocationRule="SnapToTarget",
          RotationRule="SnapToTarget", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.run("Actor:K2_SetActorRelativeRotation", target=g.get("Rug"),
          NewRelativeRotation=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.get("RugYaw")), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorEnableCollision", target=g.get("Rug"), bNewActorEnableCollision=False)
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("Decor"))
    tag, _, done = g.loop(g.get("DecorTags"))
    found = pp.out(g.run("GameplayStatics:GetAllActorsWithTag", Tag=tag), "OutActors")
    g.branch(op(g, "Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=found), B=0))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Decor"), NewItem=g.item(found, 0))
    d = g.fork(done, 900)
    d.run(ME + "ShowWinter")


def burst(bp):
    """Burst(At): src/pingping.js Hearts.burst at the pony scale K: heart i starts `i x 2.39996` rad round the head,
    (5 + 10 rnd) K cm out and up to 6 cm higher, and rises at (28 + 20 rnd) K cm/s while drifting 8 K cm/s outwards.
    (A number fed straight from a promotable operator into Multiply_VectorFloat re-promoted that operator to a vector and
    it read 0: such numbers go through a variable first, #2659.)"""
    g, p = pp.function(bp, "Burst", [("At", V)])
    k = g.get("HeartScale")
    direction, index, _ = g.loop(g.get("HeartDir"))
    g.set("HeartOut", op(g, "Multiply_DoubleDouble", A=k, B=op(g, "Lerp", A=5.0, B=15.0, Alpha=op(g, "RandomFloat"))))
    g.set("HeartDrift", op(g, "Multiply_DoubleDouble", A=k, B=8.0))
    start = op(g, "Add_VectorVector", A=op(g, "Add_VectorVector", A=p["At"], B=op(g, "Multiply_VectorFloat", A=direction, B=g.get("HeartOut"))),
               B=op(g, "MakeVector", X=0.0, Y=0.0, Z=op(g, "Lerp", A=0.0, B=6.0, Alpha=op(g, "RandomFloat"))))
    rise = op(g, "Multiply_DoubleDouble", A=k, B=op(g, "Lerp", A=28.0, B=48.0, Alpha=op(g, "RandomFloat")))
    speed = op(g, "Add_VectorVector", A=op(g, "Multiply_VectorFloat", A=direction, B=g.get("HeartDrift")),
               B=op(g, "MakeVector", X=0.0, Y=0.0, Z=rise))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("HeartFrom"), Index=index, Item=start)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("HeartVel"), Index=index, Item=speed)
    d = g.fork(_, 600)
    d.set("HeartStart", now(d))
    d.set("HeartsLive", True)


def step_hearts(bp):
    """StepHearts: src/pingping.js Hearts.update: heart i lives `life` s from i x `stagger` s after the burst, at
    from + vel t with a 2 cm sideways wobble sin(5 t + i), its size the web's fade b = sin(pi min(1, 1.4 k)) (1 - 0.4 k)
    (k = t / life; the web fades the big hearts' alpha together by b) and turned to the camera. (t goes through the
    HeartT variable before the vector maths, as in Burst.)"""
    g, _ = pp.function(bp, "StepHearts")
    g.branch(g.get("HeartsLive"))
    g.set("HeartNow", now(g))
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    heart, index, done = g.loop(g.get("Hearts"))
    born = op(g, "Add_DoubleDouble", A=g.get("HeartStart"), B=g.item(g.get("HeartDelay"), index))
    g.set("HeartT", op(g, "Subtract_DoubleDouble", A=g.get("HeartNow"), B=born))
    t = g.get("HeartT")
    k = op(g, "Divide_DoubleDouble", A=t, B=g.get("HeartLife"))
    alive = op(g, "InRange_FloatFloat", Value=t, Min=0.0, Max=g.get("HeartLife"), InclusiveMin=True, InclusiveMax=False)
    rise = op(g, "MultiplyByPi", Value=op(g, "FMin", A=op(g, "Multiply_DoubleDouble", A=k, B=1.4), B=1.0))
    fade = op(g, "Multiply_DoubleDouble", A=op(g, "Sin", A=rise), B=op(g, "Lerp", A=1.0, B=0.6, Alpha=k))
    g.set("HeartWobble", op(g, "Multiply_DoubleDouble", A=op(g, "Sin", A=op(g, "Add_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=t, B=5.0),
                                                                                B=g.item(g.get("HeartPhase"), index))), B=2.0))
    at = op(g, "Add_VectorVector", A=op(g, "Add_VectorVector", A=g.item(g.get("HeartFrom"), index),
                                        B=op(g, "Multiply_VectorFloat", A=g.item(g.get("HeartVel"), index), B=g.get("HeartT"))),
            B=op(g, "MakeVector", X=g.get("HeartWobble"), Y=0.0, Z=0.0))
    g.run("Actor:SetActorHiddenInGame", target=heart, bNewHidden=op(g, "Not_PreBool", A=alive))
    g.run("Actor:K2_SetActorLocationAndRotation", target=heart, NewLocation=at,
          NewRotation=op(g, "MakeRotFromZ", Z=op(g, "Subtract_VectorVector", A=eye, B=at)), bSweep=False, bTeleport=True)
    g.set("HeartFade", fade)
    size = op(g, "FMax", A=op(g, "Multiply_DoubleDouble", A=op(g, "FMax", A=g.get("HeartFade"), B=0.0),
                              B=op(g, "Multiply_DoubleDouble", A=g.get("HeartCm"), B=0.01)), B=0.001)
    g.run("Actor:SetActorScale3D", target=heart, NewScale3D=op(g, "MakeVector", X=size, Y=size, Z=size))
    d = g.fork(done, 700)
    span = op(d, "Add_DoubleDouble", A=d.get("HeartLife"), B=op(d, "Multiply_DoubleDouble", A=d.get("HeartStagger"),
              B=op(d, "Conv_IntToDouble", InInt=d.pure("KismetArrayLibrary:Array_Length", TargetArray=d.get("Hearts")))))
    d.set("HeartsLive", op(d, "Less_DoubleDouble", A=op(d, "Subtract_DoubleDouble", A=d.get("HeartNow"), B=d.get("HeartStart")),
                           B=op(d, "Add_DoubleDouble", A=span, B=0.1)))


def pet(bp):
    """Pet(From): src/paddock.js pet: the pony stops for PetSeconds facing `From`; only a fresh pat (not while it is
    still petted) whinnies, sends hearts up from above its head (headPos: HeadUp up, HeadAhead towards the visitor),
    counts and discovers it (discoverCreature `pony:<name>`, #2347's hook)."""
    g, p = pp.function(bp, "Pet", [("From", V)])
    g.run(ME + "SendPet")  # #2962: our own pat to the web leader (a no-op for a remote one)
    fresh = op(g, "LessEqual_DoubleDouble", A=g.get("PetT"), B=0.0)
    g.set("Returning", False)
    g.set("Face", p["From"])
    renewed = g.branch(fresh)
    g.set("PetT", g.get("PetSeconds"))
    # #2962: a pat by another player (RemotePat) shows here but neither counts nor discovers (src/paddock.js pet(i, from))
    g.set("Pets", op(g, "Add_IntInt", A=g.get("Pets"), B=op(g, "SelectInt", A=0, B=1, bPickA=g.get("RemotePat"))))
    g.set("Discovered", op(g, "BooleanOR", A=g.get("Discovered"), B=op(g, "Not_PreBool", A=g.get("RemotePat"))))
    loc = g.pure("Actor:K2_GetActorLocation", target=g.get("Bird"))
    fx, fy, _ = split(g, op(g, "Subtract_VectorVector", A=p["From"], B=loc))
    towards = op(g, "Normal", A=op(g, "MakeVector", X=fx, Y=fy, Z=0.0))
    head = op(g, "Add_VectorVector", A=op(g, "Add_VectorVector", A=loc, B=op(g, "MakeVector", X=0.0, Y=0.0, Z=g.get("HeadUp"))),
              B=op(g, "Multiply_VectorFloat", A=towards, B=g.get("HeadAhead")))
    g.run(room_audio.PLAY, Sound=g.get("Whinny"), Location=head)
    g.run(ME + "Burst", At=head)
    r = g.fork(renewed, 500)
    r.set("PetT", r.get("PetSeconds"))


def pet_step(bp):
    """PetStep(Delta): while petted the patrol waits; the body turns to the visitor (src/paddock.js: pet turns 1.4 rad/s
    towards lookAt) and the pet clip plays. When the pat runs out it turns back (ReturnStep)."""
    g, p = pp.function(bp, "PetStep", [("Delta", R)])
    g.set("PetT", op(g, "Subtract_DoubleDouble", A=g.get("PetT"), B=p["Delta"]))
    g.set("Returning", op(g, "LessEqual_DoubleDouble", A=g.get("PetT"), B=0.0))
    bird = g.get("Bird")
    look = op(g, "FindLookAtRotation", Start=g.pure("Actor:K2_GetActorLocation", target=bird), Target=g.get("Face"))
    _, _, yaw = [pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=look), k) for k in ("Roll", "Pitch", "Yaw")]
    target = op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=op(g, "Subtract_DoubleDouble", A=yaw, B=90.0))
    turned = op(g, "RInterpTo_Constant", Current=g.pure("Actor:K2_GetActorRotation", target=bird), Target=target,
                DeltaTime=p["Delta"], InterpSpeed=g.get("TurnRate"))
    g.run("Actor:K2_SetActorRotation", target=g.get("Bird"), NewRotation=turned, bTeleportPhysics=True)
    g.run(ME + "StepHay", Delta=p["Delta"], Eating=False)
    play_gait(g, PET)


def return_step(bp):
    """ReturnStep(Delta): after a pat the pony turns back to its sampled heading at the same rate, then walks on."""
    g, p = pp.function(bp, "ReturnStep", [("Delta", R)])
    _, rota, _ = lerp_sample(g)
    bird = g.get("Bird")
    turned = op(g, "RInterpTo_Constant", Current=g.pure("Actor:K2_GetActorRotation", target=bird), Target=rota,
                DeltaTime=p["Delta"], InterpSpeed=g.get("TurnRate"))
    g.run("Actor:K2_SetActorRotation", target=g.get("Bird"), NewRotation=turned, bTeleportPhysics=True)
    left = op(g, "NormalizedDeltaRotator", A=turned, B=rota)
    _, _, yaw = [pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=left), k) for k in ("Roll", "Pitch", "Yaw")]
    g.set("Returning", op(g, "Greater_DoubleDouble", A=op(g, "Abs", A=yaw), B=1.0))
    g.run(ME + "StepHay", Delta=p["Delta"], Eating=False)
    play_gait(g, 0)


def sample_at(g, cursor):
    """The sampled position at a cursor (any real number: wrapped onto the patrol's samples first)."""
    count = g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Positions"))
    length = op(g, "Conv_IntToDouble", InInt=count)
    wrapped = op(g, "Subtract_DoubleDouble", A=cursor, B=op(g, "Multiply_DoubleDouble", A=length,
                 B=op(g, "Conv_IntToDouble", InInt=op(g, "FFloor", A=op(g, "Divide_DoubleDouble", A=cursor, B=length)))))
    index = op(g, "FFloor", A=wrapped)
    following = op(g, "Percent_IntInt", A=op(g, "Add_IntInt", A=index, B=1), B=count)
    alpha = op(g, "Subtract_DoubleDouble", A=wrapped, B=op(g, "Conv_IntToDouble", InInt=index))
    return op(g, "VLerp", A=g.item(g.get("Positions"), index), B=g.item(g.get("Positions"), following), Alpha=alpha)


def hash01(g, salt):
    """A number 0..1 from the shower's key (the sky's date and whole hour when it began) and `salt`: the same on every
    client, as the web's per-pony random decides each shower (frac(sin(k) x 43758.5453), the shader classic)."""
    shift = salt * 78.233 if isinstance(salt, (int, float)) else op(g, "Multiply_DoubleDouble", A=salt, B=78.233)
    arg = op(g, "Add_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=g.get("ShowerKey"), B=12.9898), B=shift)
    x = op(g, "Multiply_DoubleDouble", A=op(g, "Sin", A=arg), B=43758.5453)
    return op(g, "Subtract_DoubleDouble", A=x, B=op(g, "Conv_IntToDouble", InInt=op(g, "FFloor", A=x)))


def mode_is(g, *modes):
    result = None
    for m in modes:
        test = op(g, "EqualEqual_IntInt", A=g.get("Mode"), B=MODES.index(m))
        result = test if result is None else op(g, "BooleanOR", A=result, B=test)
    return result


def wrap_cursor(bp):
    """WrapCursor: Cursor = Raw wrapped onto the patrol's samples."""
    g, _ = pp.function(bp, "WrapCursor")
    length = op(g, "Conv_IntToDouble", InInt=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Positions")))
    whole = op(g, "Multiply_DoubleDouble", A=length,
               B=op(g, "Conv_IntToDouble", InInt=op(g, "FFloor", A=op(g, "Divide_DoubleDouble", A=g.get("Raw"), B=length))))
    g.set("Cursor", op(g, "Subtract_DoubleDouble", A=g.get("Raw"), B=whole))


def update_cursor(bp, sky_class):
    """UpdateCursor(Delta), #2660: the patrol's place in its day. Shared (ClockDriven, the default): the sky's hour
    (BP_LundenSky.Hour, the launcher's shared room time) x 3600 x Rate, less Lag: so every Windows client sees the ponies
    at the same place and a client that joins or reconnects reads them back from the clock, as the ducks and squirrels.
    A pat (and the turn back after it) holds the pony here: Lag grows; afterwards it walks CatchUp faster until it is
    back on the clock (a negative Lag, early back from cover, waits). Local (ClockDriven off, tests): the cursor runs
    on at Rate from where it is, held while petted, as #2659."""
    g, p = pp.function(bp, "UpdateCursor", [("Delta", R)])
    g.set("Step", op(g, "Multiply_DoubleDouble", A=p["Delta"], B=g.get("Rate")))
    held = op(g, "BooleanOR", A=op(g, "Greater_DoubleDouble", A=g.get("PetT"), B=0.0),
              B=both(g, g.get("Returning"), mode_is(g, "patrol")))
    patrolling = mode_is(g, "patrol")
    step = g.get("Step")
    caught = op(g, "SelectFloat", A=op(g, "FMax", A=0.0, B=op(g, "Subtract_DoubleDouble", A=g.get("Lag"),
                                                              B=op(g, "Multiply_DoubleDouble", A=step, B=g.get("CatchUp")))),
                B=op(g, "FMin", A=0.0, B=op(g, "Add_DoubleDouble", A=g.get("Lag"), B=step)),
                bPickA=op(g, "Greater_DoubleDouble", A=g.get("Lag"), B=0.0))
    lag = op(g, "SelectFloat", A=op(g, "SelectFloat", A=op(g, "Add_DoubleDouble", A=g.get("Lag"), B=step), B=caught, bPickA=held),
             B=g.get("Lag"), bPickA=patrolling)
    g.set("Raw", op(g, "Add_DoubleDouble", A=g.get("Cursor"), B=op(g, "SelectFloat", A=0.0, B=step, bPickA=held)))
    local = g.branch(both(g, g.get("ClockDriven"), g.pure("KismetSystemLibrary:IsValid", Object=g.get("Sky"))))
    g.set("Lag", lag)
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    seconds = op(g, "Multiply_DoubleDouble", A=g.get("Hour", SKY, sky), B=3600.0)
    g.set("Raw", op(g, "Subtract_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=seconds, B=g.get("Rate")), B=g.get("Lag")))
    g.run(ME + "WrapCursor")
    f = g.fork(local, 600)
    f.set("Lag", 0.0)
    f.run(ME + "WrapCursor")


def read_sky(bp, sky_class):
    """ReadSky: the sky's rain (0..1; the web's Paddock.update gets the weather's rain, 0 in snow) and the shower key."""
    g, _ = pp.function(bp, "ReadSky")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Sky")))
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    g.set("RainNow", g.get("Rain", SKY, sky))
    g.set("MonthNow", g.get("Month", SKY, sky))  # #2950: the flies' months
    day = op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=g.get("Month", SKY, sky), B=31), B=g.get("Day", SKY, sky))
    g.set("KeyNow", op(g, "Add_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=op(g, "Conv_IntToDouble", InInt=day), B=24.0),
                       B=op(g, "Conv_IntToDouble", InInt=op(g, "FFloor", A=g.get("Hour", SKY, sky)))))


def rain_watch(bp):
    """RainWatch: src/paddockshelter.js RainWatch: a shower begins at RainOn and ends once the rain has been under
    RainOff for RainDry s; at its end the pony is let out after its ReleaseDelay."""
    g, _ = pp.function(bp, "RainWatch")
    wanted = g.branch(op(g, "Not_PreBool", A=g.get("Wanted")))
    g.branch(op(g, "GreaterEqual_DoubleDouble", A=g.get("RainNow"), B=g.get("RainOn")))
    g.set("Wanted", True)
    g.set("DryFor", 0.0)
    g.set("ShowerAt", now(g))
    g.set("ShowerKey", g.get("KeyNow"))
    g.set("Decided", False)
    f = g.fork(wanted, 400)
    f.set("DryFor", op(f, "SelectFloat", A=op(f, "Add_DoubleDouble", A=f.get("DryFor"), B=WEATHER_STEP), B=0.0,
                       bPickA=op(f, "Less_DoubleDouble", A=f.get("RainNow"), B=f.get("RainOff"))))
    f.branch(op(f, "GreaterEqual_DoubleDouble", A=f.get("DryFor"), B=f.get("RainDry")))
    f.set("Wanted", False)
    f.set("ReleaseAt", op(f, "Add_DoubleDouble", A=now(f), B=f.get("ReleaseDelay")))


def winter_edge(bp):
    """WinterEdge: snow starts or stops lying (MPC_LundenVegetation SnowLies, the web's snowLies: real snow cover, else
    SEASON.snowMonths). The first reading (BeginPlay) in winter puts the pony in its stall at once, as the web does
    while nobody sees the paddock (restInShed); later changes walk it there or let it out after WinterDelay."""
    g, _ = pp.function(bp, "WinterEdge")
    started = g.branch(g.get("Started"))
    g.branch(op(g, "NotEqual_BoolBool", A=g.get("Winter"), B=g.get("WinterSeen")))
    g.set("WinterSeen", g.get("Winter"))
    g.set("WinterAt", op(g, "Add_DoubleDouble", A=now(g), B=g.get("WinterDelay")))
    g.set("ReleaseAt", op(g, "Add_DoubleDouble", A=now(g), B=g.get("WinterDelay")))
    g.set("Decided", False)
    # The first STARTUP s (the snow cover's first readings, whichever actor ticks first): in the stall at once.
    f = g.fork(started, 400)
    f.set("Started", op(f, "GreaterEqual_DoubleDouble", A=now(f), B=op(f, "Add_DoubleDouble", A=f.get("BornAt"), B=STARTUP)))
    f.set("WinterSeen", f.get("Winter"))
    f.branch(f.get("Winter"))
    f.run(ME + "PlaceInStall")


def place_in_stall(bp):
    """PlaceInStall: src/paddock.js restInShed: straight into the stall, facing out of the shelter."""
    g, _ = pp.function(bp, "PlaceInStall")
    g.set("Spot", g.get("Stall"))
    g.set("Mode", MODES.index("in-cover"))
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.get("Bird"), NewLocation=g.item(g.get("SpotPoints"), g.get("Stall")),
          NewRotation=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.item(g.get("SpotYaws"), g.get("Stall"))),
          bSweep=False, bTeleport=True)


def choose(bp):
    """Choose: src/paddock.js shelterDecide. Winter: to the own stall and stay. A shower: after SeekDelay (pony 1 after
    pony 0, as the web's nudges) the pony seeks cover with SeekChance (at least one of the two does: both clients draw
    both ponies' numbers from the same key) and takes the best free place. Dry again / winter over: out of cover after
    ReleaseDelay, back to where its day is (StartBack)."""
    g, _ = pp.function(bp, "Choose")
    t = now(g)
    stall = g.branch(both(g, g.get("Winter"), op(g, "GreaterEqual_DoubleDouble", A=t, B=g.get("WinterAt"))))
    g.branch(op(g, "BooleanOR", A=op(g, "NotEqual_IntInt", A=g.get("Spot"), B=g.get("Stall")), B=mode_is(g, "patrol", "back")))
    g.set("Spot", g.get("Stall"))
    g.set("Mode", MODES.index("to-cover"))
    g.set("Covers", op(g, "Add_IntInt", A=g.get("Covers"), B=1))
    r = g.fork(stall, 500)
    t = now(r)
    rain = r.branch(both(r, op(r, "Not_PreBool", A=r.get("Winter")), r.get("Wanted"), op(r, "Not_PreBool", A=r.get("Decided")),
                         op(r, "GreaterEqual_DoubleDouble", A=t, B=op(r, "Add_DoubleDouble", A=r.get("ShowerAt"), B=r.get("SeekDelay")))))
    r.set("Decided", True)
    chance = r.get("SeekChance")
    first = op(r, "Less_DoubleDouble", A=hash01(r, 10.0), B=chance)
    second = op(r, "Less_DoubleDouble", A=hash01(r, 11.0), B=chance)
    zero = op(r, "EqualEqual_IntInt", A=r.get("Index"), B=0)
    mine = op(r, "BooleanOR", A=both(r, zero, op(r, "BooleanOR", A=first, B=op(r, "Not_PreBool", A=second))),
              B=both(r, op(r, "Not_PreBool", A=zero), second))
    r.set("Seek", mine)
    r.branch(r.get("Seek"))
    r.run(ME + "ReadOther")
    r.run(ME + "ChooseSpot")
    out = r.fork(rain, 900)
    t = now(out)
    covered_for_rain = both(out, out.get("Wanted"), out.get("Seek"))
    out.branch(both(out, mode_is(out, "in-cover"), op(out, "Not_PreBool", A=out.get("Winter")),
                    op(out, "Not_PreBool", A=covered_for_rain), op(out, "GreaterEqual_DoubleDouble", A=t, B=out.get("ReleaseAt"))))
    out.run(ME + "StartBack")


def claim(bp):
    """Claim -> Place, Busy: the place this pony took or walks to (asked by the other pony's ReadOther)."""
    g, _ = pp.function(bp, "Claim", outputs=[("Place", I), ("Busy", B)])
    g.ret(Place=g.get("Spot"), Busy=mode_is(g, "to-cover", "in-cover"))


def read_other(bp, own_class):
    """ReadOther: the place the other pony took or walks to (kept PADDOCK.pony.gap away from, as the web's `taken`)."""
    g, _ = pp.function(bp, "ReadOther")
    g.set("HasTaken", False)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Other")))
    other = g.cast(g.get("Other"), ("CastToActor",), u.Actor.static_class(), own_class)
    claim = g.node_of(ME + "Claim", target=other)
    spot = pp.out(claim, "Place")
    g.set("HasTaken", both(g, pp.out(claim, "Busy"), op(g, "GreaterEqual_IntInt", A=spot, B=0)))
    g.set("Taken", g.item(g.get("SpotPoints"), op(g, "Max", A=spot, B=0)))


def choose_spot(bp):
    """ChooseSpot: the web's best free place: distance + a random share of Choice m (here from the shower key), skipping
    places within Gap of the other pony's."""
    g, _ = pp.function(bp, "ChooseSpot")
    g.set("Best", -1)
    g.set("BestScore", 1.0e12)
    here = g.pure("Actor:K2_GetActorLocation", target=g.get("Bird"))
    point, index, done = g.loop(g.get("SpotPoints"))
    blocked = both(g, g.get("HasTaken"), op(g, "Less_DoubleDouble", A=op(g, "Vector_Distance2D", V1=point, V2=g.get("Taken")),
                                            B=g.get("Gap")))
    salt = op(g, "Add_DoubleDouble", A=op(g, "Add_DoubleDouble", A=20.0,
                                          B=op(g, "Multiply_DoubleDouble", A=op(g, "Conv_IntToDouble", InInt=g.get("Index")), B=20.0)),
              B=op(g, "Conv_IntToDouble", InInt=index))
    score = op(g, "Add_DoubleDouble", A=op(g, "Vector_Distance2D", V1=point, V2=here),
               B=op(g, "Multiply_DoubleDouble", A=hash01(g, salt), B=g.get("Choice")))
    better = both(g, op(g, "Not_PreBool", A=blocked), op(g, "Less_DoubleDouble", A=score, B=g.get("BestScore")))
    g.set("Best", op(g, "SelectInt", A=index, B=g.get("Best"), bPickA=better))
    g.set("BestScore", op(g, "SelectFloat", A=score, B=g.get("BestScore"), bPickA=better))
    d = g.fork(done, 700)
    d.branch(op(d, "GreaterEqual_IntInt", A=d.get("Best"), B=0))
    d.set("Spot", d.get("Best"))
    d.set("Mode", MODES.index("to-cover"))
    d.set("Covers", op(d, "Add_IntInt", A=d.get("Covers"), B=1))


def cell_of(bp):
    """CellOf(At) -> Cell: the route grid's cell under a point (clamped to the grid)."""
    g, p = pp.function(bp, "CellOf", [("At", V)], [("Cell", I)])
    x, y, _ = split(g, p["At"])
    i = op(g, "Clamp", Value=op(g, "FFloor", A=op(g, "Divide_DoubleDouble", A=op(g, "Subtract_DoubleDouble", A=x, B=g.get("GridX0")),
                                                   B=g.get("Cell"))), Min=0, Max=op(g, "Subtract_IntInt", A=g.get("GridNX"), B=1))
    j = op(g, "Clamp", Value=op(g, "FFloor", A=op(g, "Divide_DoubleDouble", A=op(g, "Subtract_DoubleDouble", A=y, B=g.get("GridY0")),
                                                   B=g.get("Cell"))), Min=0, Max=op(g, "Subtract_IntInt", A=g.get("GridNY"), B=1))
    g.ret(Cell=op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=j, B=g.get("GridNX")), B=i))


def route_point(bp):
    """RoutePoint(At) -> Point, Direct: where to walk next on the way from `At` to the chosen place: the route grid's
    next cell centre, or the place itself once it is in clear sight (Direct)."""
    g, p = pp.function(bp, "RoutePoint", [("At", V)], [("Point", V), ("Direct", B)])
    cell = pp.out(g.node_of(ME + "CellOf", At=p["At"]), "Cell")
    n = op(g, "Multiply_IntInt", A=g.get("GridNX"), B=g.get("GridNY"))
    t = g.item(g.get("Routes"), op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=op(g, "Max", A=g.get("Spot"), B=0), B=n), B=cell))
    direct = op(g, "Less_IntInt", A=t, B=0)
    k = op(g, "Max", A=t, B=0)
    _, _, z = split(g, p["At"])
    centre = op(g, "MakeVector",
                X=op(g, "Add_DoubleDouble", A=g.get("GridX0"), B=op(g, "Multiply_DoubleDouble", A=g.get("Cell"),
                     B=op(g, "Add_DoubleDouble", A=op(g, "Conv_IntToDouble", InInt=op(g, "Percent_IntInt", A=k, B=g.get("GridNX"))), B=0.5))),
                Y=op(g, "Add_DoubleDouble", A=g.get("GridY0"), B=op(g, "Multiply_DoubleDouble", A=g.get("Cell"),
                     B=op(g, "Add_DoubleDouble", A=op(g, "Conv_IntToDouble", InInt=op(g, "Divide_IntInt", A=k, B=g.get("GridNX"))), B=0.5))),
                Z=z)
    g.ret(Point=op(g, "SelectVector", A=g.item(g.get("SpotPoints"), op(g, "Max", A=g.get("Spot"), B=0)), B=centre, bPickA=direct),
          Direct=direct)


def start_back(bp):
    """StartBack: out of cover towards the place its day has reached by the time it gets there (the cursor plus the
    walk's estimated time), along the route grid's way from there to this place walked backwards (Back), so it goes
    round the shelter's walls and the trunks again. There it joins its day (Rejoin)."""
    g, _ = pp.function(bp, "StartBack")
    here = g.pure("Actor:K2_GetActorLocation", target=g.get("Bird"))
    g.set("Eta", op(g, "Divide_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=op(g, "Vector_Distance2D", V1=here, V2=sample_at(g, g.get("Cursor"))), B=1.3),
                    B=op(g, "FMax", A=g.get("WalkCm"), B=1.0)))
    g.set("BackCursor", op(g, "Add_DoubleDouble", A=g.get("Cursor"), B=op(g, "Multiply_DoubleDouble", A=g.get("Eta"), B=g.get("Rate"))))
    g.set("ChainP", sample_at(g, g.get("BackCursor")))
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("Back"))
    g.set("BackDone", False)
    _, done = g.count(0, 40)
    g.branch(op(g, "Not_PreBool", A=g.get("BackDone")))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Back"), NewItem=g.get("ChainP"))
    step = g.node_of(ME + "RoutePoint", At=g.get("ChainP"))
    g.set("BackDone", pp.out(step, "Direct"))
    g.set("ChainP", pp.out(step, "Point"))
    e = g.fork(done, 700)
    e.set("BackI", op(e, "Subtract_IntInt", A=e.pure("KismetArrayLibrary:Array_Length", TargetArray=e.get("Back")), B=1))
    e.set("Spot", -1)
    e.set("Mode", MODES.index("back"))


def rejoin(bp):
    """Rejoin: back at the sampled place: the day goes on from BackCursor; on the shared clock that is a Lag (positive:
    it catches up, negative: it waits), locally the cursor itself. Then it turns to the sample's heading (ReturnStep)."""
    g, _ = pp.function(bp, "Rejoin")
    length = op(g, "Conv_IntToDouble", InInt=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Positions")))
    d = op(g, "Subtract_DoubleDouble", A=g.get("Cursor"), B=g.get("BackCursor"))
    near = op(g, "Subtract_DoubleDouble", A=d, B=op(g, "Multiply_DoubleDouble", A=length,
              B=op(g, "Conv_IntToDouble", InInt=op(g, "Round", A=op(g, "Divide_DoubleDouble", A=d, B=length)))))
    g.set("Lag", op(g, "SelectFloat", A=op(g, "Add_DoubleDouble", A=g.get("Lag"), B=near), B=0.0, bPickA=g.get("ClockDriven")))
    g.set("Raw", op(g, "SelectFloat", A=g.get("Cursor"), B=g.get("BackCursor"), bPickA=g.get("ClockDriven")))
    g.run(ME + "WrapCursor")
    g.set("Mode", MODES.index("patrol"))
    g.set("Returning", True)


def walk_to(bp):
    """WalkTo(Delta, Target) -> Arrived: one step of a walk at PADDOCK.pony.speed along the ground (a line trace down
    from above the next step; the web's ground(x, z)), after turning towards the target at the pet turn rate (on the spot
    while it is more than 45 degrees off). The walk clip plays."""
    g, p = pp.function(bp, "WalkTo", [("Delta", R), ("Target", V)], [("Arrived", B)])
    here = g.pure("Actor:K2_GetActorLocation", target=g.get("Bird"))
    tx, ty, _ = split(g, p["Target"])
    hx, hy, hz = split(g, here)
    flat = op(g, "MakeVector", X=op(g, "Subtract_DoubleDouble", A=tx, B=hx), Y=op(g, "Subtract_DoubleDouble", A=ty, B=hy), Z=0.0)
    distance = op(g, "VSize", A=flat)
    arrived = op(g, "LessEqual_DoubleDouble", A=distance, B=g.get("Arrive"))
    g.set("Heading", op(g, "Subtract_DoubleDouble", A=pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=op(g, "Conv_VectorToRotator", InVec=flat)), "Yaw"),
                        B=90.0))
    want = op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.get("Heading"))
    current = g.pure("Actor:K2_GetActorRotation", target=g.get("Bird"))
    turned = op(g, "RInterpTo_Constant", Current=current, Target=want, DeltaTime=p["Delta"], InterpSpeed=g.get("TurnRate"))
    off = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=op(g, "NormalizedDeltaRotator", A=turned, B=want)), "Yaw")
    facing = op(g, "Less_DoubleDouble", A=op(g, "Abs", A=off), B=45.0)
    g.set("Step", op(g, "SelectFloat", A=op(g, "FMin", A=distance, B=op(g, "Multiply_DoubleDouble", A=g.get("WalkCm"), B=p["Delta"])),
                     B=0.0, bPickA=both(g, facing, op(g, "Not_PreBool", A=arrived))))
    g.set("ChainP", op(g, "Add_VectorVector", A=here, B=op(g, "Multiply_VectorFloat", A=op(g, "Normal", A=flat), B=g.get("Step"))))
    start = op(g, "Add_VectorVector", A=g.get("ChainP"), B=op(g, "MakeVector", X=0.0, Y=0.0, Z=200.0))
    end = op(g, "Subtract_VectorVector", A=g.get("ChainP"), B=op(g, "MakeVector", X=0.0, Y=0.0, Z=400.0))
    ignored = g.named("Utilities|Array|MakeArray")
    # The camera channel: the ground and walls block it, the ponies' pick boxes (view ray only) do not.
    trace = g.run("KismetSystemLibrary:LineTraceSingle", Start=start, End=end, TraceChannel="TraceTypeQuery2",
                  bTraceComplex=False, ActorsToIgnore=pp.out(ignored, "Array"), bIgnoreSelf=True)
    pp.link(g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0), pp.inp(ignored, "[0]"))
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    nx, ny, _ = split(g, g.get("ChainP"))
    _, _, ground = split(g, pp.out(hit, "ImpactPoint"))
    z = op(g, "SelectFloat", A=ground, B=hz, bPickA=pp.out(trace, "ReturnValue"))
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.get("Bird"), NewLocation=op(g, "MakeVector", X=nx, Y=ny, Z=z),
          NewRotation=turned, bSweep=False, bTeleport=True)
    g.run(ME + "PlayGait", Gait=GAITS.index("walk"))
    g.ret(Arrived=arrived)


def play_gait_fn(bp):
    """PlayGait(Gait): the clip of a gait, started only when it changes (a call that always returns)."""
    g, p = pp.function(bp, "PlayGait", [("Gait", I)])
    play_gait(g, p["Gait"])


def shelter_step(bp):
    """ShelterStep(Delta): away from the patrol. To cover: along the route grid to the place, then in cover. In cover:
    it stands (idle), in a stall facing out of the shelter (restInShed's yaw). Back: the Back points in reverse, then
    Rejoin. The hay keeps its own clock."""
    g, p = pp.function(bp, "ShelterStep", [("Delta", R)])
    g.run(ME + "StepHay", Delta=p["Delta"], Eating=False)
    moving = g.branch(mode_is(g, "in-cover"))
    g.run(ME + "PlayGait", Gait=GAITS.index("idle"))
    spot = op(g, "Max", A=g.get("Spot"), B=0)
    g.branch(g.item(g.get("SpotFaces"), spot))
    bird = g.get("Bird")
    turned = op(g, "RInterpTo_Constant", Current=g.pure("Actor:K2_GetActorRotation", target=bird),
                Target=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.item(g.get("SpotYaws"), spot)),
                DeltaTime=p["Delta"], InterpSpeed=g.get("TurnRate"))
    g.run("Actor:K2_SetActorRotation", target=g.get("Bird"), NewRotation=turned, bTeleportPhysics=True)
    w = g.fork(moving, 500)
    back = w.branch(mode_is(w, "to-cover"))
    here = w.pure("Actor:K2_GetActorLocation", target=w.get("Bird"))
    route = w.node_of(ME + "RoutePoint", At=here)
    walk = w.node_of(ME + "WalkTo", Delta=p["Delta"], Target=pp.out(route, "Point"))
    w.branch(both(w, pp.out(walk, "Arrived"), pp.out(route, "Direct")))
    w.set("Mode", MODES.index("in-cover"))
    w.run(ME + "PlayGait", Gait=GAITS.index("idle"))  # #3107: it stands the frame it arrives, not one frame later
    b = w.fork(back, 900)
    b.branch(op(b, "GreaterEqual_IntInt", A=b.get("BackI"), B=0))
    walk = b.node_of(ME + "WalkTo", Delta=p["Delta"], Target=b.item(b.get("Back"), op(b, "Max", A=b.get("BackI"), B=0)))
    b.branch(pp.out(walk, "Arrived"))
    b.set("BackI", op(b, "Subtract_IntInt", A=b.get("BackI"), B=1))
    b.branch(op(b, "Less_IntInt", A=b.get("BackI"), B=0))
    b.run(ME + "Rejoin")


def show_winter(bp):
    """ShowWinter: the rug (#1397) and the shelter's straw, garland and bulbs (#1345) while snow lies, as the web's
    registerSeasonal(snowLies)."""
    g, _ = pp.function(bp, "ShowWinter")
    part, _, done = g.loop(g.get("Decor"))
    g.run("Actor:SetActorHiddenInGame", target=part, bNewHidden=op(g, "Not_PreBool", A=g.get("Winter")))
    r = g.fork(done, 400)
    r.branch(r.pure("KismetSystemLibrary:IsValid", Object=r.get("Rug")))
    r.run("Actor:SetActorHiddenInGame", target=r.get("Rug"), bNewHidden=op(r, "Not_PreBool", A=r.get("Winter")))


def update_weather(bp):
    """UpdateWeather (every WEATHER_STEP s): snow lying and the sky's rain, the rain watch, winter, the decision."""
    g, _ = pp.function(bp, "UpdateWeather")
    snow = g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=SNOW, ParameterName="SnowLies")
    g.set("SnowNow", snow)
    g.set("Winter", op(g, "GreaterEqual_DoubleDouble", A=g.get("SnowNow"), B=0.5))
    g.run(ME + "ReadSky")
    g.run(ME + "RainWatch")
    g.run(ME + "WinterEdge")
    g.run(ME + "Choose")
    g.run(ME + "ShowWinter")
    g.run(ME + "CuriousCheck")  # #2950


def follow(bp):
    """Follow: the patrol actor (and its Pick box) stands where its pony stands."""
    g, _ = pp.function(bp, "Follow")
    bird = g.get("Bird")
    g.run("Actor:K2_SetActorLocationAndRotation", NewLocation=g.pure("Actor:K2_GetActorLocation", target=bird),
          NewRotation=g.pure("Actor:K2_GetActorRotation", target=bird), bSweep=False, bTeleport=True)


def install_tick(bp):
    """AdvancePatrol(Delta): hearts, the day's cursor (UpdateCursor), then a pat, the patrol (with the turn back after a
    pat or cover) or, away from the patrol (#2660), ShelterStep."""
    graph, parameters = pp.function(bp, "AdvancePatrol", [("Delta", pp.REAL)])
    dt = parameters["Delta"]
    graph.run(ME + "StepHearts")
    graph.run(ME + "UpdateCursor", Delta=dt)
    graph.set("GlobalAnimRateScale", 1.0, owner=ANIM_RATE, target=graph.get("Figure"))
    # #2962: a web leader's ponies instead of the day while its snapshots come (pony_share.py)
    graph.run(ME + "ReadShare")
    local = graph.branch(graph.get("Shared"))
    graph.run(ME + "FollowStep", Delta=dt)
    graph = graph.fork(local, 300)
    graph.run(ME + "Unshare")
    petted = graph.branch(op(graph, "Greater_DoubleDouble", A=graph.get("PetT"), B=0.0))
    graph.run(ME + "PetStep", Delta=dt)
    graph = graph.fork(petted, 500)
    away = graph.branch(mode_is(graph, "patrol"))
    walking = graph.branch(graph.get("Returning"))
    graph.run(ME + "ReturnStep", Delta=dt)
    graph = graph.fork(walking, 900)
    pos, rota, index = lerp_sample(graph)
    bird = graph.get("Bird")
    graph.run("Actor:K2_SetActorLocation", target=bird, NewLocation=pos, bSweep=False, bTeleport=True)
    graph.run("Actor:K2_SetActorRotation", target=bird, NewRotation=rota, bTeleportPhysics=True)
    graph.run(ME + "StepHay", Delta=dt, Eating=op(graph, "GreaterEqual_IntInt", A=graph.item(graph.get("Feeds"), index), B=0))
    gait = graph.item(graph.get("Gaits"), index)
    waiting = op(graph, "Less_DoubleDouble", A=graph.get("Lag"), B=0.0)
    graph.run(ME + "PlayGait", Gait=op(graph, "SelectInt", A=0, B=gait, bPickA=waiting))
    catching = both(graph, op(graph, "Greater_DoubleDouble", A=graph.get("Lag"), B=0.0),
                    op(graph, "EqualEqual_IntInt", A=gait, B=GAITS.index("walk")))
    graph.set("GlobalAnimRateScale", op(graph, "SelectFloat", A=op(graph, "Add_DoubleDouble", A=1.0, B=graph.get("CatchUp")), B=1.0,
                                         bPickA=catching), owner=ANIM_RATE, target=graph.get("Figure"))
    a = graph.fork(away, 1300)
    a.set("Returning", False)
    sheltering = a.branch(mode_is(a, "curious", "watch", "home"))  # #2950: the visitor's curiosity
    a.run(ME + "CuriousStep", Delta=dt)
    a.fork(sheltering, 1500).run(ME + "ShelterStep", Delta=dt)


def begin_play(graph):
    """The Pick box from the web's pick box (blocking only the view ray), the hay looked up."""
    pick = graph.get("Pick")
    graph.run("BoxComponent:SetBoxExtent", target=pick, InBoxExtent=graph.get("PickHalf"), bUpdateOverlaps=False)
    graph.run("SceneComponent:K2_SetRelativeLocation", target=pick,
              NewLocation=op(graph, "MakeVector", X=0.0, Y=graph.get("PickAhead"), Z=graph.get("PickLift")),
              bSweep=False, bTeleport=True)
    graph.run(ME + "Follow")
    graph.run(ME + "FindHay")
    graph.set("BornAt", now(graph))
    graph.set("Sky", graph.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY))
    # #3107: tick after the sky, so UpdateCursor reads this frame's Hour: ticking first, the cursor was a whole frame
    # behind on some runs (Rate x the frame's sky seconds, 0.7-1.7 samples at 5 fps under load)
    graph.run("Actor:AddTickPrerequisiteActor", PrerequisiteActor=graph.get("Sky"))
    graph.run(ME + "UpdateWeather")
    graph.run("KismetSystemLibrary:K2_SetTimer", FunctionName="UpdateWeather", Time=WEATHER_STEP, bLooping=True)
    graph.run("KismetSystemLibrary:K2_SetTimer", FunctionName="ReportShare", Time=pony_share.REPORT_EVERY, bLooping=True)  # #2962
    graph.run(ME + "FindGrass")  # #2951
    graph.run("KismetSystemLibrary:K2_SetTimer", FunctionName="Graze", Time=paddock_grass.GRAZE_STEP, bLooping=True)


def pick_box(bp):
    """The Pick BoxComponent: query only, blocks the Visibility channel (the hand's view ray) and nothing else."""
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    by_name = {str(lib.get_variable_name(sub.k2_find_subobject_data_from_handle(h))): h for h in handles}
    handle = by_name.get("Pick")
    if handle is None:
        handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=by_name.get("DefaultSceneRoot", handles[0]), new_class=u.BoxComponent, blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text("Pick")):
            raise RuntimeError(f"Could not add the pony's Pick box: {reason}")
    box = lib.get_object(sub.k2_find_subobject_data_from_handle(handle))
    box.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
    box.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
    box.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, u.CollisionResponseType.ECR_BLOCK)
    box.set_editor_property("can_character_step_up_on", u.CanBeCharacterBase.ECB_NO)
    box.set_editor_property("hidden_in_game", True)
    root = lib.get_object(sub.k2_find_subobject_data_from_handle(by_name.get("DefaultSceneRoot", handles[0])))
    root.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    box.set_editor_property("mobility", u.ComponentMobility.MOVABLE)


def patrol_class(motion, voice, grass):
    """#2950: `motion` (site.paddockPonies.motion without its waypoints) is folded into StepMotion's graph, so it is part
    of the signature."""
    rows = json.dumps({**{k: v for k, v in motion.items() if k != "curious"}, "voice": voice, "grass": {k: v for k, v in grass.items() if k != "tufts"}}, sort_keys=True).encode()
    signature = hashlib.sha256(b"".join(f.read_bytes().replace(b"\r\n", b"\n") for f in SOURCES) + rows).hexdigest()
    existing = ASSETS.load_asset(CONTROL) if ASSETS.does_asset_exist(CONTROL) else None
    if existing and ASSETS.get_metadata_tag(existing, GRAPH_TAG) == signature:
        return existing.generated_class()
    if existing:
        pp.events(existing)
        for name in FUNCTIONS:
            if BP.find_graph(existing, name):
                BP.remove_function_graph(existing, name)
        bp = existing
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor.static_class())
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(CONTROL.rsplit("/", 1)[1], DEST, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create the pony patrol")
    pick_box(bp)
    pony_voice.component(bp, pony_voice.material(voice, voice["puff"]))  # #2951
    wanted = {**VARS, **pony_share.variables(pony_share.room_type())}  # #2962
    pp.variables(bp, wanted)
    for prop in wanted:
        BP.set_blueprint_variable_instance_editable(bp, prop, True)
    pp.compiled(bp)
    sky_class = u.load_class(None, SKY)
    if not sky_class:
        raise RuntimeError("BP_LundenSky is required for the ponies' shared clock and rain (#2660)")
    own_class = bp.generated_class()
    play_gait_fn(bp)
    wrap_cursor(bp)
    show_winter(bp)
    find_hay(bp)
    show_hay(bp)
    step_hay(bp)
    burst(bp)
    step_hearts(bp)
    pony_share.find_room(bp)  # #2962
    pony_share.send_pet(bp, ME)
    pet(bp)
    pet_step(bp)
    return_step(bp)
    follow(bp)
    cell_of(bp)
    route_point(bp)
    walk_to(bp)
    rejoin(bp)
    start_back(bp)
    update_cursor(bp, sky_class)
    read_sky(bp, sky_class)
    rain_watch(bp)
    place_in_stall(bp)
    winter_edge(bp)
    claim(bp)
    read_other(bp, own_class)
    choose_spot(bp)
    choose(bp)
    shelter_step(bp)
    # #2950: curiosity and the live motion
    pony_motion.clear_way(bp, ME)
    pony_motion.hop(bp, ME)
    pony_motion.claim_goal(bp, mode_is)
    pony_motion.decide_from(bp, ME, MODES)
    pony_motion.decide(bp, ME, own_class)
    pony_motion.start_home(bp, ME, MODES, sample_at)
    pony_motion.curious_check(bp, ME, mode_is)
    pony_motion.curious_step(bp, ME, MODES, mode_is, GAITS)
    pony_motion.bones(bp)
    pony_motion.step_motion(bp, ME, motion, MODES, GAITS)
    # #2962: the web's shared paddock
    pony_share.read_pet(bp, ME)
    pony_share.read_share(bp, ME)
    pony_share.follow_step(bp, ME, PET)
    pony_share.unshare(bp, ME, mode_is)
    pony_share.report_share(bp, ME, mode_is, GAITS)
    pony_voice.functions(bp, ME, voice, SKY, sky_class, mode_is, GAITS)  # #2951
    paddock_grass.functions(bp, ME, grass, mode_is, GAITS)
    update_weather(bp)
    install_tick(bp)
    graph = pp.events(bp)
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    begin_play(graph)
    tick = pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    graph.run(ME + "AdvancePatrol", Delta=pp.out(tick, "DeltaSeconds"))
    graph.run(ME + "Follow")
    graph.run(ME + "StepMotion", Delta=pp.out(tick, "DeltaSeconds"))  # #2950
    graph.run(ME + "StepVoice", Delta=pp.out(tick, "DeltaSeconds"))  # #2951
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, GRAPH_TAG, signature)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the pony patrol")
    return bp.generated_class()


def heart_material():
    """M_LundenPonyHeart: a masked, two-sided pink heart on the plane's UVs (src/pingping.js heartTexture's shape), lit
    with a pink glow."""
    stamp = hashlib.sha256((HEART_CODE + repr(HEART_RGB) + repr(HEART_GLOW)).encode()).hexdigest()
    mat = ASSETS.load_asset(HEART) if ASSETS.does_asset_exist(HEART) else None
    if mat and ASSETS.get_metadata_tag(mat, GRAPH_TAG) == stamp:
        return mat
    if not mat:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(HEART.rsplit("/", 1)[1], GENERATED, u.Material,
                                                                  u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("two_sided", True)
    colour = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -400, 0)
    colour.set_editor_property("constant", u.LinearColor(*HEART_RGB, 1.0))
    MEL.connect_material_property(colour, "", u.MaterialProperty.MP_BASE_COLOR)
    glow = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -400, 100)
    glow.set_editor_property("constant", u.LinearColor(*(c * HEART_GLOW for c in HEART_RGB), 1.0))
    MEL.connect_material_property(glow, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    uv = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -600, 200)
    custom = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -300, 200)
    pin = u.CustomInput()
    pin.set_editor_property("input_name", "UV")
    custom.set_editor_property("inputs", [pin])
    custom.set_editor_property("code", HEART_CODE)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    if not MEL.connect_material_expressions(uv, "", custom, "UV"):
        raise RuntimeError("Could not wire the heart material")
    MEL.connect_material_property(custom, "", u.MaterialProperty.MP_OPACITY_MASK)
    errors = list(MEL.recompile_material(mat) or [])
    if errors:
        raise RuntimeError(f"Could not compile the heart material: {errors}")
    ASSETS.set_metadata_tag(mat, GRAPH_TAG, stamp)
    if not ASSETS.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + HEART)
    return mat


def hay_day(samples, feed, hz):
    """#2660: the hay in this pony's box at every sample of its patrol on the shared clock: src/paddockfeed.js's rules
    (rate a second while it eats, refilled refillSeconds after it ran empty) run over the patrol twice from a full box,
    the second round kept, so a client joining at any moment shows what one that played all along shows."""
    dt, amount, refill_at, t, out = 1.0 / hz, 1.0, -1.0, 0.0, []
    for lap in range(2):
        for frame in samples:
            if frame.get("feed", -1) >= 0 and amount > feed["empty"]:  # #2961: an empty box is not eaten from
                amount = max(0.0, amount - feed["rate"] * dt)
            if amount <= feed["empty"] and refill_at < 0:
                refill_at = t + feed["refillSeconds"]
            if refill_at >= 0 and t >= refill_at:
                amount, refill_at = 1.0, -1.0
            if lap:
                out.append(round(amount, 5))
            t += dt
    return out


def idle_at_empty(samples, hay_at, empty):
    """#2961: a feeding sample whose box the previous sample left empty stands idle at the box instead of grazing
    (src/paddockfeed.js step: run empty, the pony stops feeding and stands). The retraced way back and the second lap
    of the shared clock replay the web's feeding stretch, which the hay may no longer allow. `hay_at` is unchanged by
    this, since hay_day does not eat from an empty box."""
    return [{**frame, "gait": "idle", "feed": -1} if frame.get("feed", -1) >= 0 and hay_at[i - 1] <= empty else frame
            for i, frame in enumerate(samples)]


def build(spec, folder, spawner):
    if not spec:
        return
    feed, pat, weather = spec.get("feed"), spec.get("pet"), spec.get("weather")
    if not feed or not pat or not weather:
        raise RuntimeError("measurements.json site.paddockPonies lacks feed/pet/weather: re-export with this commit (#2660)")
    grid = weather["grid"]
    cells = grid["nx"] * grid["ny"]
    if any(len(route) != cells for route in weather["routes"]) or len(weather["routes"]) != len(weather["spots"]):
        raise RuntimeError("site.paddockPonies.weather routes do not match its grid and places")
    routes = [k for route in weather["routes"] for k in route]
    spot_points = [u.Vector(*spot["cm"]) for spot in weather["spots"]]
    spot_yaws = [(spot["yaw"] - 90.0) if spot["yaw"] is not None else 0.0 for spot in weather["spots"]]
    spot_faces = [spot["yaw"] is not None for spot in weather["spots"]]
    motion = spec.get("motion")
    if not motion:
        raise RuntimeError("measurements.json site.paddockPonies lacks motion: re-export with this commit (#2950)")
    voice = spec.get("voice")
    if not voice:
        raise RuntimeError("measurements.json site.paddockPonies lacks voice: re-export with this commit (#2951)")
    grass = spec.get("grass")
    if not grass:
        raise RuntimeError("measurements.json site.paddockPonies lacks grass: re-export with this commit (#2951)")
    paddock_grass.build(grass, spawner)  # (its class first: the patrol's Graze reads it)
    control = patrol_class(motion, voice, grass)
    heart = heart_material()
    plane = ASSETS.load_asset(PLANE)
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    whinnies = pony_audio.build(project, pat["pitch"])
    voices = pony_voice.build_sounds(project, pat["pitch"], voice["gain"], whinnies)  # #2951
    rigs = {model["name"]: clips_in("/Game/Lunden/Generated/" + model["zone"]) for model in spec["models"]}
    # #3202: the mane in the wind and the flies' skin twitch on each coat (pony_motion.py). #3270: the import puts it on
    # (import_model) and stamps it, so this only finds it current; a change here would leave the zone off its stamp.
    for model in spec["models"]:
        path = f"/Game/Lunden/Generated/{model['zone']}/{COAT}"
        master = ASSETS.load_asset(path)
        if not master:
            raise RuntimeError(f"{path} is missing: import the pony zone again")
        if pony_motion.coat_motion(master, motion) and not ASSETS.save_loaded_asset(master, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + path)
    hay_turn = math.ceil(180 / pat["turnDegrees"] * spec["sampleHz"])
    count = pat["hearts"]
    directions = [u.Vector(math.sin(i * 2.39996), math.cos(i * 2.39996), 0) for i in range(count)]
    patrols = []
    for n, row in enumerate(spec["ponies"]):
        rig, clips = rigs[row["name"]]
        slots = {frame["feed"] for frame in row["frames"] if frame["feed"] >= 0}
        if slots - {n}:
            raise RuntimeError(f"Pony {row['name']} feeds at hay box {sorted(slots)}, not its own {n}")
        # Out along the sampled stretch, a turn on the spot, back along it facing the way it walks (but its hay box
        # while it eats), and a turn again.
        samples = patrol_frames(row["frames"], spec["turnFrames"], hay_turn)
        points = [u.Vector(*frame["cm"]) for frame in samples]
        # Interchange points the web's source nose (+z) along local Unreal +Y, like the mallards.
        yaws = [u.Rotator(yaw=frame["yaw"] - 90) for frame in samples]
        pony = spawner.spawn_actor_from_class(u.SkeletalMeshActor, points[0], yaws[0])
        pony.set_actor_label(f"Pony {row['name']}")
        pony.tags = [u.Name(f"paddock-pony:{row['name']}")]
        figure = pony.skeletal_mesh_component
        figure.set_skeletal_mesh_asset(rig)
        figure.set_mobility(u.ComponentMobility.MOVABLE)
        figure.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        figure.set_cull_distance(spec["drawDistanceCm"])
        # #2950: the clips crossfade and the bones move in the pony's own Animation Blueprint (pony_motion.py)
        zone = next(model["zone"] for model in spec["models"] if model["name"] == row["name"])
        abp = pony_motion.anim_blueprint(f"{GENERATED}/ABP_LundenPony_{row['name']}", rig.get_editor_property("skeleton"), rig,
                                         clips, control, zone + "-", motion["fadeSeconds"], GAITS)
        figure.set_animation_mode(u.AnimationMode.ANIMATION_BLUEPRINT)
        figure.set_anim_instance_class(abp.generated_class())
        hearts = []
        for i in range(count):
            h = spawner.spawn_actor_from_class(u.StaticMeshActor, points[0], u.Rotator())
            h.set_actor_label(f"Pony hearts {row['name']} {i}")
            h.tags = [u.Name(f"paddock-pony-heart:{row['name']}")]
            c = h.static_mesh_component
            c.set_mobility(u.ComponentMobility.MOVABLE)
            c.set_static_mesh(plane)
            c.set_material(0, heart)
            c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            c.set_editor_property("cast_shadow", False)
            h.set_actor_scale3d(u.Vector(.001, .001, .001))
            h.set_actor_hidden_in_game(True)
            hearts.append(h)
        hay_at = hay_day(samples, feed, spec["sampleHz"])
        samples = idle_at_empty(samples, hay_at, feed["empty"])  # #2961
        patrol = spawner.spawn_actor_from_class(control, points[0], u.Rotator())
        patrol.set_actor_label(f"Pony patrol {row['name']}")
        patrol.tags = [u.Name(f"paddock-pony-patrol:{row['name']}")]
        patrol.set_editor_properties({
            "Bird": pony, "Figure": figure, "Positions": points, "Yaws": yaws,
            "Gaits": [GAITS.index(frame["gait"]) for frame in samples],
            "Clips": [clips[name] for name in GAITS], "Rate": spec["sampleHz"], "ActiveGait": -1,
            "Feeds": [frame.get("feed", -1) for frame in samples], "HayTag": u.Name(feed["slots"][n]["id"]),
            "HayAmount": 1.0, "HayRefillAt": -1.0, "HayRate": feed["rate"], "HayEmpty": feed["empty"],
            "HayRefill": float(feed["refillSeconds"]), "HayLook": 0.0,
            "PetT": 0.0, "PetSeconds": pat["seconds"], "TurnRate": pat["turnDegrees"], "Pets": 0, "Discovered": False,
            "DiscoveryId": pat["discovery"][n], "Whinny": whinnies[n], "HeadUp": pat["headCm"]["up"],
            "HeadAhead": pat["headCm"]["ahead"], "Hearts": hearts, "HeartDir": directions,
            "HeartFrom": [u.Vector() for _ in range(count)], "HeartVel": [u.Vector() for _ in range(count)],
            "HeartLife": pat["lifeSeconds"], "HeartStagger": pat["staggerSeconds"],
            "HeartDelay": [i * pat["staggerSeconds"] for i in range(count)], "HeartPhase": [float(i) for i in range(count)], "HeartCm": pat["heartCm"],
            "HeartScale": pat["heartScale"], "HeartsLive": False,
            "PickHalf": u.Vector(pat["pickCm"][0] / 2, pat["pickCm"][2] / 2, pat["pickCm"][1] / 2),
            "PickLift": float(pat["pickLiftCm"]), "PickAhead": float(pat["pickAheadCm"]),
            # #2660
            "ClockDriven": True, "Lag": 0.0, "CatchUp": weather["catchUp"], "HayAt": hay_at, "Index": n, "Mode": 0,
            "Spot": -1, "Stall": weather["stalls"][n], "SpotPoints": spot_points, "SpotYaws": spot_yaws,
            "SpotFaces": spot_faces, "Routes": routes, "GridX0": float(grid["x0Cm"]), "GridY0": float(grid["y0Cm"]),
            "Cell": float(grid["cellCm"]), "GridNX": grid["nx"], "GridNY": grid["ny"], "WalkCm": weather["walkCmS"],
            "Arrive": float(weather["arriveCm"]), "Gap": weather["gapCm"], "RainOn": weather["rain"]["on"],
            "RainOff": weather["rain"]["off"], "RainDry": float(weather["rain"]["dry"]),
            "SeekChance": weather["rain"]["chance"], "Choice": weather["rain"]["choice"] * 100.0,
            "SeekDelay": weather["seekDelay"][n], "ReleaseDelay": weather["releaseDelay"][n],
            "WinterDelay": weather["winterDelay"][n], "Wanted": False, "Winter": False, "WinterSeen": False,
            "Started": False, "Decided": False, "Seek": False, "BackI": -1, "Covers": 0,
            "RugTag": u.Name(weather["rugs"][n]), "RugYaw": 0.0, "DecorTags": [u.Name(tag) for tag in weather["decor"]],
            # #2950
            **pony_motion.defaults(motion, 7 + 12 * n), "ClearCells": [c == "1" for c in grid["clear"]],
            # #2962
            "ShareSeq": -1, "LastSharedState": -1, "PetSeen": 0, "SharedHay": -1.0, "RemotePat": False, "ShareReadAt": 0.0,
            # #2951
            "VoiceSounds": voices[n], "HeadBone": u.Name(f"{zone}-Joint_Head"), **pony_voice.defaults(n),
            **paddock_grass.defaults(grass)})
        patrols.append(patrol)
    for n, patrol in enumerate(patrols):
        patrol.set_editor_property("Other", patrols[1 - n] if len(patrols) == 2 else None)
    u.log(f"LUNDEN_PADDOCK_PONIES_OK {len(spec['ponies'])} ponies, {len(spec['ponies'][0]['frames'])} samples each "
          f"at {spec['sampleHz']} per second, hay {[slot['id'] for slot in feed['slots']]}")
