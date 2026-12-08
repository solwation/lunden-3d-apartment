"""The paddock's two ponies (#2658): the web's rigged pony per coat and its sampled day on the paddock's waypoints.

The export (tools/unreal-engine/export-paddock-ponies.js) writes one skeletal zone per pony (`paddock-pony-<name>`, the
web's models/pony-rigged.glb with that pony's palette as vertex colours and its idle/walk/graze/pet clips) and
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
Retraced, a feeding stretch keeps its heading to the box, with a turn on the spot before and after it.
"""

import hashlib
import json
import math
from pathlib import Path

import unreal as u

import player_parts as pp
import pony_audio

PREFIX = "paddock-pony-"
GAITS = ("idle", "walk", "graze", "pet")
PET = GAITS.index("pet")
COAT = "M_PonyCoat"
ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
MEL = u.MaterialEditingLibrary
DEST = "/Game/Lunden/Paddock"  # #2659: versioned, the hand names it
CONTROL = DEST + "/BP_LundenPaddockPony"
ME = pp.class_path(CONTROL) + ":"
GENERATED = "/Game/Lunden/Generated/Paddock"
HEART = GENERATED + "/M_LundenPonyHeart"
PLANE = "/Engine/BasicShapes/Plane.Plane"  # 100 x 100 cm, facing +Z
GRAPH_TAG = "Lunden.PaddockPonyGraph"
SOURCES = (Path(__file__), Path(pony_audio.__file__))
ACTOR = BP.get_object_reference_type(u.Actor.static_class())
FIGURE = BP.get_object_reference_type(u.SkeletalMeshComponent.static_class())
CLIP = BP.get_object_reference_type(u.AnimationAsset.static_class())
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
    "HeartsLive": B, "HeartNow": R, "HeartDelay": pp.array(R), "HeartPhase": pp.array(R), "HeartFade": R, "HeartT": R, "HeartWobble": R, "HeartOut": R, "HeartDrift": R, "PickHalf": V, "PickLift": R, "PickAhead": R,
}
FUNCTIONS = ("AdvancePatrol", "StepHay", "FindHay", "StepHearts", "Burst", "Pet", "PetStep", "ReturnStep", "Follow")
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


def import_model(glb, folder, model, overrides):
    """Keep glTF COLOR_0 (the coat palette) on the skeletal renderer, as for the mallards."""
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
    g.set("ActiveGait", gait)
    g.run("SkeletalMeshComponent:PlayAnimation", target=g.get("Figure"), NewAnimToPlay=g.item(g.get("Clips"), gait),
          bLooping=True)


def step_hay(bp):
    """StepHay(Delta, Eating): src/paddockfeed.js step/update: a bite of `rate` a second while it eats, refilled to 1
    `refillSeconds` after it ran empty; the hay actor's height follows the amount (the web's aAmount)."""
    g, p = pp.function(bp, "StepHay", [("Delta", R), ("Eating", B)])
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
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hay")))
    g.run("Actor:SetActorScale3D", target=g.get("Hay"),
          NewScale3D=op(g, "MakeVector", X=1.0, Y=1.0, Z=op(g, "FMax", A=g.get("HayAmount"), B=0.001)))
    f = g.fork(missing, 500)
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
    fresh = op(g, "LessEqual_DoubleDouble", A=g.get("PetT"), B=0.0)
    g.set("Returning", False)
    g.set("Face", p["From"])
    renewed = g.branch(fresh)
    g.set("PetT", g.get("PetSeconds"))
    g.set("Pets", op(g, "Add_IntInt", A=g.get("Pets"), B=1))
    g.set("Discovered", True)
    loc = g.pure("Actor:K2_GetActorLocation", target=g.get("Bird"))
    fx, fy, _ = split(g, op(g, "Subtract_VectorVector", A=p["From"], B=loc))
    towards = op(g, "Normal", A=op(g, "MakeVector", X=fx, Y=fy, Z=0.0))
    head = op(g, "Add_VectorVector", A=op(g, "Add_VectorVector", A=loc, B=op(g, "MakeVector", X=0.0, Y=0.0, Z=g.get("HeadUp"))),
              B=op(g, "Multiply_VectorFloat", A=towards, B=g.get("HeadAhead")))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("Whinny"), Location=head)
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


def follow(bp):
    """Follow: the patrol actor (and its Pick box) stands where its pony stands."""
    g, _ = pp.function(bp, "Follow")
    bird = g.get("Bird")
    g.run("Actor:K2_SetActorLocationAndRotation", NewLocation=g.pure("Actor:K2_GetActorLocation", target=bird),
          NewRotation=g.pure("Actor:K2_GetActorRotation", target=bird), bSweep=False, bTeleport=True)


def install_tick(bp):
    graph, parameters = pp.function(bp, "AdvancePatrol", [("Delta", pp.REAL)])
    dt = parameters["Delta"]
    graph.run(ME + "StepHearts")
    petted = graph.branch(op(graph, "Greater_DoubleDouble", A=graph.get("PetT"), B=0.0))
    graph.run(ME + "PetStep", Delta=dt)
    graph = graph.fork(petted, 500)
    walking = graph.branch(graph.get("Returning"))
    graph.run(ME + "ReturnStep", Delta=dt)
    graph = graph.fork(walking, 900)
    cursor = graph.op("Add_DoubleDouble", A=graph.get("Cursor"),
                      B=graph.op("Multiply_DoubleDouble", A=dt, B=graph.get("Rate")))
    count = graph.pure("KismetArrayLibrary:Array_Length", TargetArray=graph.get("Positions"))
    length = graph.op("Conv_IntToDouble", InInt=count)
    cycles = graph.op("FFloor", A=graph.op("Divide_DoubleDouble", A=cursor, B=length))
    removed = graph.op("Multiply_DoubleDouble", A=length, B=graph.op("Conv_IntToDouble", InInt=cycles))
    graph.set("Cursor", graph.op("Subtract_DoubleDouble", A=cursor, B=removed))
    pos, rota, index = lerp_sample(graph)
    bird = graph.get("Bird")
    graph.run("Actor:K2_SetActorLocation", target=bird, NewLocation=pos, bSweep=False, bTeleport=True)
    graph.run("Actor:K2_SetActorRotation", target=bird, NewRotation=rota, bTeleportPhysics=True)
    graph.run(ME + "StepHay", Delta=dt, Eating=op(graph, "GreaterEqual_IntInt", A=graph.item(graph.get("Feeds"), index), B=0))
    play_gait(graph, graph.item(graph.get("Gaits"), index))


def begin_play(graph):
    """The Pick box from the web's pick box (blocking only the view ray), the hay looked up."""
    pick = graph.get("Pick")
    graph.run("BoxComponent:SetBoxExtent", target=pick, InBoxExtent=graph.get("PickHalf"), bUpdateOverlaps=False)
    graph.run("SceneComponent:K2_SetRelativeLocation", target=pick,
              NewLocation=op(graph, "MakeVector", X=0.0, Y=graph.get("PickAhead"), Z=graph.get("PickLift")),
              bSweep=False, bTeleport=True)
    graph.run(ME + "Follow")
    graph.run(ME + "FindHay")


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


def patrol_class():
    signature = hashlib.sha256(b"".join(f.read_bytes().replace(b"\r\n", b"\n") for f in SOURCES)).hexdigest()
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
    pp.variables(bp, VARS)
    for prop in VARS:
        BP.set_blueprint_variable_instance_editable(bp, prop, True)
    pp.compiled(bp)
    find_hay(bp)
    step_hay(bp)
    burst(bp)
    step_hearts(bp)
    pet(bp)
    pet_step(bp)
    return_step(bp)
    follow(bp)
    install_tick(bp)
    graph = pp.events(bp)
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    begin_play(graph)
    tick = pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    graph.run(ME + "AdvancePatrol", Delta=pp.out(tick, "DeltaSeconds"))
    graph.run(ME + "Follow")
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


def build(spec, folder, spawner):
    if not spec:
        return
    feed, pat = spec.get("feed"), spec.get("pet")
    if not feed or not pat:
        raise RuntimeError("measurements.json site.paddockPonies lacks feed/pet: re-export with this commit (#2659)")
    control = patrol_class()
    heart = heart_material()
    plane = ASSETS.load_asset(PLANE)
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    whinnies = pony_audio.build(project, pat["pitch"])
    rigs = {model["name"]: clips_in("/Game/Lunden/Generated/" + model["zone"]) for model in spec["models"]}
    hay_turn = math.ceil(180 / pat["turnDegrees"] * spec["sampleHz"])
    count = pat["hearts"]
    directions = [u.Vector(math.sin(i * 2.39996), math.cos(i * 2.39996), 0) for i in range(count)]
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
        figure.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        figure.set_cull_distance(spec["drawDistanceCm"])
        figure.play_animation(clips[samples[0]["gait"]], True)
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
            "PickLift": float(pat["pickLiftCm"]), "PickAhead": float(pat["pickAheadCm"])})
    u.log(f"LUNDEN_PADDOCK_PONIES_OK {len(spec['ponies'])} ponies, {len(spec['ponies'][0]['frames'])} samples each "
          f"at {spec['sampleHz']} per second, hay {[slot['id'] for slot in feed['slots']]}")
