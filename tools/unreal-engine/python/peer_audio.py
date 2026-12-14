"""Remote footstep audio (#2335), driven by the existing snapshot receiver's rendered feet."""

import math

import unreal as u

import player_parts as pp

PEER = "/Game/Lunden/Network/BP_LundenPeer"
RECEIVER = "/Game/Lunden/Network/BPC_LundenNetworkPeers"
ATTENUATION = "/Game/Lunden/Audio/ATT_LundenPeerStep"
FUNCTIONS = ("PeerStepGain", "PeerStepOrigin", "TakePeerStepVoice", "IsDoorActor", "CrossesDoorway", "OpenDoorwayOnLine",
             "PeerStepOcclusion", "PlayPeerStep", "TrackPeerStep", "UpdatePeerSteps", "PrunePeerSteps")
MAP = "BlueprintMapLibrary:"
ARR = "KismetArrayLibrary:"
SOURCE_HEIGHT_CM = 5.0  # keep the sound origin just above walkable collision
PAN_AXIS_TOLERANCE = 0.000001
PAN_OFFSET_FRACTION = 0.001
STRIDE_IDLE_SECONDS = 0.45  # retain distance across a short gap between 200 ms snapshot intervals
NO_FILTER_HZ = 20000.0  # the cut-off that stands for "no low-pass" while the parts are combined
DOOR_TAG = "interact:door"  # build_interaction.py / build_pilot_doors.py tag every door actor "interact:<door id>"


def doorways(measurements):
    """#2633: the doorway of every swing and sliding door in the export as (bottom end, top end) in Unreal cm. The bottom
    end carries the threshold height, the top end the head height; soundocclusion.js doorsOnLine uses the same leaves'
    closed segments. Wardrobe fronts and the garage gate are not doorways between acoustic cells."""
    ways = []
    for d in measurements["doors"]:
        if d["kind"] == "swing":
            x, y, z = d["hinge"]["unreal"]
            yaw = math.radians(d["closed"]["unrealYaw"])
            w = 100.0 * d["width"]
            a, b = (x, y), (x + w * math.cos(yaw), y + w * math.sin(yaw))
            top = z + 100.0 * d["height"]
        elif d["kind"] == "sliding":
            x, y, z = d["closedCentre"]["unreal"]
            sx, sy, sz = d["size"]  # web x, y (height), z
            half = 50.0 * max(sx, sz)
            a, b = ((x - half, y), (x + half, y)) if sx >= sz else ((x, y - half), (x, y + half))
            z, top = z - 50.0 * sy, z + 50.0 * sy
        else:
            continue
        ways.append(([round(a[0], 3), round(a[1], 3), round(z, 3)], [round(b[0], 3), round(b[1], 3), round(top, 3)]))
    return ways


def defaults(d, ways):
    d.set_editor_property("DoorwayA", [u.Vector(*a) for a, _ in ways])
    d.set_editor_property("DoorwayB", [u.Vector(*b) for _, b in ways])


def attenuation_settings(P):
    S = P["peerSteps"]
    # UE inverse is clamp((0.02 * falloff) / (distance - radius), 0, 1).
    # At the web's reference distance, numerator equals distance - radius.
    numerator = 100.0 * S["refDistance"] / S["rolloff"]
    return {
        "spatialize": True,
        "distance_algorithm": u.AttenuationDistanceModel.INVERSE,
        "attenuation_shape_extents": u.Vector(100.0 * S["refDistance"] - numerator, 0, 0),
        "falloff_distance": numerator / 0.02,
        # #2633: PeerStepOcclusion applies soundocclusion.js's parts once per step instead of the stock trace
        "enable_occlusion": False,
        "enable_reverb_send": True,
        "reverb_send_method": u.ReverbSendMethod.MANUAL,
        "manual_reverb_send_level": 1.0,
    }


def build_asset(P, load_or_create, save):
    att = load_or_create(ATTENUATION, u.SoundAttenuation, u.SoundAttenuationFactory())
    settings = att.get_editor_property("attenuation")
    for name, value in attenuation_settings(P).items():
        settings.set_editor_property(name, value)
    att.set_editor_property("attenuation", settings)
    save(att)
    return att


def variables(bp):
    ref = u.BlueprintEditorLibrary.get_object_reference_type
    map_type = u.BlueprintEditorLibrary.get_map_type
    kind = ref(u.load_class(None, pp.class_path(PEER)))
    pp.variables(bp, {
        "PeerStepAttenuation": ref(u.SoundAttenuation.static_class()),
        "PeerStepFeet": map_type(kind, pp.VEC),
        "PeerStepStrides": map_type(kind, pp.REAL),
        "PeerLastWalkingTime": map_type(kind, pp.REAL),
        "PeerStepVoiceEnds": pp.array(pp.REAL),
        "PeerStepCount": pp.INT,
        "LastPeerStepGain": pp.REAL,
        "LastPeerStepLocation": pp.VEC,
        "DoorwayA": pp.array(pp.VEC), "DoorwayB": pp.array(pp.VEC),
        "LastPeerStepParts": pp.STRING, "LastPeerStepOcclusionGain": pp.REAL, "LastPeerStepOcclusionHz": pp.REAL,
    })
    return kind


def local_value(g, name, kind, source):
    if not g.g.add_local_variable(name, kind, ""):
        raise RuntimeError("Could not add local " + name)
    node = g.at(g.g.add_set_local_variable_node(name))
    g.step(node)
    pp.feed(node, name, source)
    return pp.out(g.at(g.g.add_get_local_variable_node(name)), name)


def graphs(bp, me, P, peer_type, surface):
    S = P["peerSteps"]
    g, p = pp.function(bp, "PeerStepGain", [("DistCm", pp.REAL)], [("Gain", pp.REAL)], pure=True)
    t = g.op("Divide_DoubleDouble", A=p["DistCm"], B=100.0 * S["range"])
    k = g.op("Subtract_DoubleDouble", A=1.0, B=g.op("FClamp", Value=t, Min=0.0, Max=1.0))
    gain = g.op("Multiply_DoubleDouble", A=S["gain"], B=g.op("Multiply_DoubleDouble", A=k, B=k))
    valid = g.op("GreaterEqual_DoubleDouble", A=p["DistCm"], B=0.0)
    g.ret(Gain=g.op("SelectFloat", A=gain, B=0.0, bPickA=valid))

    g, p = pp.function(bp, "PeerStepOrigin", [("Source", pp.VEC), ("Eye", pp.VEC), ("Facing", pp.ROT)],
                       [("Origin", pp.VEC)], pure=True)
    # UE 5.8.4 GetAzimuth treats a zero forward projection as +90 degrees, even to the left.
    # Shift a directly left source forward by 0.1% of its distance, or about 0.057 degrees.
    at, facing = p["Source"], p["Facing"]
    offset = g.op("Subtract_VectorVector", A=at, B=p["Eye"])
    distance = g.op("VSize", A=offset)
    forward = g.op("GetForwardVector", InRot=facing)
    right = g.op("GetRightVector", InRot=facing)
    projection = g.op("Abs", A=g.op("Dot_VectorVector", A=offset, B=forward))
    tolerance = g.op("Multiply_DoubleDouble", A=distance, B=PAN_AXIS_TOLERANCE)
    on_axis = g.op("LessEqual_DoubleDouble", A=projection, B=tolerance)
    on_left = g.op("Less_DoubleDouble", A=g.op("Dot_VectorVector", A=offset, B=right), B=0.0)
    nudge = g.op("BooleanAND", A=on_axis, B=on_left)
    shift = g.op("Multiply_DoubleDouble", A=distance, B=PAN_OFFSET_FRACTION)
    adjusted = g.op("Add_VectorVector", A=at, B=g.op("Multiply_VectorFloat", A=forward, B=shift))
    g.ret(Origin=g.op("SelectVector", A=adjusted, B=at, bPickA=nudge))

    g, p = pp.function(bp, "TakePeerStepVoice", [("Now", pp.REAL)], [("Taken", pp.BOOL)])
    voices = g.get("PeerStepVoiceEnds")
    end, index, done = g.loop(voices)
    g.branch(g.op("LessEqual_DoubleDouble", A=end, B=p["Now"]))
    g.run(ARR + "Array_Set", TargetArray=voices, Index=index,
          Item=g.op("Add_DoubleDouble", A=p["Now"], B=S["duration"]))
    g.ret(Taken=True)
    g.fork(done, 550).ret(Taken=False)

    occlusion_graphs(bp, me, S["occlusion"])

    voice_type = u.BlueprintEditorLibrary.get_object_reference_type(u.AudioComponent.static_class())
    g, p = pp.function(bp, "PlayPeerStep", [("Feet", pp.VEC)], [("Voice", voice_type)])
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=camera))
    at = g.op("Add_VectorVector", A=p["Feet"], B=f"0,0,{SOURCE_HEIGHT_CM}")
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=camera)
    offset = g.op("Subtract_VectorVector", A=at, B=eye)
    dist = g.op("VSize", A=offset)
    gain = g.pure(me + ":PeerStepGain", result="Gain", DistCm=dist)
    g.branch(g.op("GreaterEqual_DoubleDouble", A=gain, B=S["minGain"]))
    pr = g.node_of(me + ":TakePeerStepVoice", Now=g.pure("KismetSystemLibrary:GetGameTimeInSeconds"))
    g.branch(pp.out(pr, "Taken"))
    owner = g.pure("ActorComponent:GetOwner")
    surface_cls = pp.class_path(surface)
    found = g.pure("Actor:GetComponentByClass", target=owner, ComponentClass=surface_cls)
    sensor = pp.cast_component(g, found, surface)
    info = g.node_of(surface_cls + ":StepInfo", target=sensor, Location=p["Feet"])
    profile = g.pure(me + ":PickStep", result="Profile", **{n: pp.out(info, n) for n in ("Surface", "Where", "Road", "Stairs")})
    index = g.pure(ARR + "Array_Find", TargetArray=g.get("Profiles"), ItemToFind=profile)
    g.set("LastPeerStepLocation", at)
    g.set("LastPeerStepGain", gain)
    g.set("PeerStepCount", g.op("Add_IntInt", A=g.get("PeerStepCount"), B=1))
    rotation = g.pure("PlayerCameraManager:GetCameraRotation", target=camera)
    origin = g.pure(me + ":PeerStepOrigin", result="Origin", Source=at, Eye=eye, Facing=rotation)
    # #2633: soundocclusion.js occlusionFor, once when the step starts: one low-pass and a gain on an obscured voice
    here = g.node_of(surface_cls + ":FeetInfo", target=sensor)
    occ = g.node_of(me + ":PeerStepOcclusion", Eye=eye, Source=origin, EyeOutdoor=pp.out(here, "Outdoor"),
                    SourceOutdoor=pp.out(info, "Outdoor"))
    g.set("LastPeerStepParts", pp.out(occ, "Parts"))
    g.set("LastPeerStepOcclusionGain", pp.out(occ, "Gain"))
    g.set("LastPeerStepOcclusionHz", pp.out(occ, "Hz"))
    level = g.op("Multiply_DoubleDouble", A=gain, B=g.get("StepVolume"))
    spawned = g.node_of("GameplayStatics:SpawnSoundAtLocation", Sound=g.item(g.get("StepSounds"), index),
                        AttenuationSettings=g.get("PeerStepAttenuation"), Location=origin,
                        VolumeMultiplier=g.op("Multiply_DoubleDouble", A=level, B=pp.out(occ, "Gain")), bAutoDestroy=True)
    voice = pp.out(spawned, "ReturnValue")
    silent = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=voice))  # #2973: none without an audio device (-nosound)
    clear = g.branch(pp.out(occ, "Occluded"))
    g.run("AudioComponent:SetLowPassFilterEnabled", target=voice, InLowPassFilterEnabled=True)
    g.run("AudioComponent:SetLowPassFilterFrequency", target=voice, InLowPassFilterFrequency=pp.out(occ, "Hz"))
    g.ret(Voice=voice)
    g.fork(clear, 700).ret(Voice=voice)
    g.fork(silent, 900).ret(Voice=voice)

    g, p = pp.function(bp, "TrackPeerStep", [("Peer", peer_type), ("Seconds", pp.REAL)])
    peer = p["Peer"]
    peer_class = pp.class_path(PEER)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=peer))
    g.branch(g.get("HasTarget", peer_class, target=peer))
    feet = g.pure("Actor:K2_GetActorLocation", target=peer)
    last = g.node_of(MAP + "Map_Find", TargetMap=g.get("PeerStepFeet"), Key=peer)
    had = local_value(g, "HadFeet", pp.BOOL, pp.out(last, "ReturnValue"))
    delta = local_value(g, "Delta", pp.VEC, g.op("Subtract_VectorVector", A=feet, B=pp.out(last, "Value")))
    g.run(MAP + "Map_Add", TargetMap=g.get("PeerStepFeet"), Key=peer, Value=feet)
    g.branch(had)
    elapsed = g.op("FMax", A=p["Seconds"], B=0.001)
    distance = g.op("VSizeXY", A=delta)
    speed = g.op("Divide_DoubleDouble", A=distance, B=elapsed)
    parts = g.node_of("KismetMathLibrary:BreakVector", InVec=delta)
    climb = g.op("Divide_DoubleDouble", A=g.op("Abs", A=pp.out(parts, "Z")), B=elapsed)
    stride = S["stride"]
    posture = g.op("BooleanOR", A=g.get("Crouch", peer_class, target=peer), B=g.get("Away", peer_class, target=peer))
    posture = g.op("BooleanOR", A=posture, B=g.op("NotEqual_IntInt", A=g.get("Pose", peer_class, target=peer), B=0))
    speed_ok = g.op("LessEqual_DoubleDouble", A=speed, B=100.0 * stride["maxSpeed"])
    climb_ok = g.op("LessEqual_DoubleDouble", A=climb, B=100.0 * stride["maxClimb"])
    allowed = g.op("BooleanAND", A=g.op("Not_PreBool", A=posture), B=g.op("BooleanAND", A=speed_ok, B=climb_ok))
    reset_pin = g.branch(allowed)
    idle_pin = g.branch(g.op("GreaterEqual_DoubleDouble", A=speed, B=100.0 * stride["minSpeed"]))
    now = g.pure("KismetSystemLibrary:GetGameTimeInSeconds")
    movement = g.get("PeerLastWalkingTime")
    steps = g.get("PeerStepStrides")
    g.run(MAP + "Map_Add", TargetMap=movement, Key=peer, Value=now)
    last_stride = g.node_of(MAP + "Map_Find", TargetMap=steps, Key=peer)
    total = g.op("Add_DoubleDouble", A=pp.out(last_stride, "Value"), B=distance)
    running = g.op("GreaterEqual_DoubleDouble", A=speed, B=100.0 * stride["runSpeed"])
    limit = g.op("SelectFloat", A=100.0 * stride["run"], B=100.0 * stride["walk"], bPickA=running)
    below = g.branch(g.op("GreaterEqual_DoubleDouble", A=total, B=limit))
    g.run(MAP + "Map_Remove", TargetMap=steps, Key=peer)
    g.run(me + ":PlayPeerStep", Feet=feet)
    g.fork(below, 780).run(MAP + "Map_Add", TargetMap=steps, Key=peer, Value=total)
    reset = g.fork(reset_pin, 1120)
    reset.run(MAP + "Map_Remove", TargetMap=steps, Key=peer)
    reset.run(MAP + "Map_Remove", TargetMap=movement, Key=peer)
    idle = g.fork(idle_pin, 1450)
    last_walk = idle.node_of(MAP + "Map_Find", TargetMap=movement, Key=peer)
    idle.branch(pp.out(last_walk, "ReturnValue"))
    stopped = idle.op("Subtract_DoubleDouble", A=now, B=pp.out(last_walk, "Value"))
    idle.branch(idle.op("Greater_DoubleDouble", A=stopped, B=STRIDE_IDLE_SECONDS))
    idle.run(MAP + "Map_Remove", TargetMap=steps, Key=peer)
    idle.run(MAP + "Map_Remove", TargetMap=movement, Key=peer)

    g, p = pp.function(bp, "UpdatePeerSteps", [("Seconds", pp.REAL)])
    owner = g.pure("ActorComponent:GetOwner")
    listener = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.op("EqualEqual_ObjectObject", A=listener, B=owner))
    recv_class = pp.class_path(RECEIVER)
    found = g.pure("Actor:GetComponentByClass", target=owner, ComponentClass=recv_class)
    recv = pp.cast_component(g, found, RECEIVER)
    peers = g.node_of(MAP + "Map_Values", TargetMap=g.get("Peers", recv_class, target=recv))
    peer, _, _ = g.loop(pp.out(peers, "Values"))
    g.run(me + ":TrackPeerStep", Peer=peer, Seconds=p["Seconds"])

    g, _ = pp.function(bp, "PrunePeerSteps")
    keys = g.node_of(MAP + "Map_Keys", TargetMap=g.get("PeerStepFeet"))
    old = local_value(g, "Tracked", pp.array(peer_type), pp.out(keys, "Keys"))
    peer, _, _ = g.loop(old)
    g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=peer)))
    for field in ("PeerStepFeet", "PeerStepStrides", "PeerLastWalkingTime"):
        g.run(MAP + "Map_Remove", TargetMap=g.get(field), Key=peer)


def losses(g, O, flags):
    """soundocclusion.js: the parts' losses add up to `maxDb`, the lowest cut-off wins (not below `minHz`).
    Returns the pins (occluded, gain, cut-off, the parts' names)."""
    db, hz, names, any_part = 0.0, NO_FILTER_HZ, "", False
    for name in ("floor", "wall", "door", "openDoor", "facade"):  # soundocclusion.js pushes floor first, then one of the rest
        on = flags[name]
        db = g.op("Add_DoubleDouble", A=db, B=g.op("SelectFloat", A=float(O[name]["db"]), B=0.0, bPickA=on))
        hz = g.op("FMin", A=hz, B=g.op("SelectFloat", A=float(O[name]["hz"]), B=NO_FILTER_HZ, bPickA=on))
        names = g.pure("KismetStringLibrary:Concat_StrStr", A=names,
                       B=g.pure("KismetMathLibrary:SelectString", A=name + " ", B="", bPickA=on))
        any_part = on if any_part is False else g.op("BooleanOR", A=any_part, B=on)
    db = g.op("FMin", A=db, B=float(O["maxDb"]))
    gain = g.op("MultiplyMultiply_FloatFloat", Base=10.0, Exp=g.op("Divide_DoubleDouble", A=db, B=-20.0))
    hz = g.op("SelectFloat", A=g.op("FMax", A=hz, B=float(O["minHz"])), B=NO_FILTER_HZ, bPickA=any_part)
    return any_part, gain, hz, g.pure("KismetStringLibrary:TrimTrailing", SourceString=names)


def occlusion_graphs(bp, me, O):
    """#2633: src/soundocclusion.js occlusionFor for a remote step. Unreal has no acoustic cells, so the sightline decides
    what lies between: a closed door leaf hit on the way = `door`; a clear line through a doorway = `openDoor`; any other
    hit = `wall`, or `facade` when one end is outdoors (StepInfo's Outdoor); indoor <-> outdoor with a clear line and no
    doorway (an open window) = `facade`; both indoors and more than `floorGap` apart in height = `floor`. As on the web,
    losses add up to `maxDb` and the lowest cut-off wins (not below `minHz`). *Approximation:* furniture in the sightline
    counts as a wall, where the web ignores it within a room."""
    actor = u.BlueprintEditorLibrary.get_object_reference_type(u.Actor.static_class())
    g, p = pp.function(bp, "IsDoorActor", [("Thing", actor)], [("Door", pp.BOOL)])
    # the hit actor itself or the actor it is attached to (a leaf under its hinge) carries the door's tag
    valid = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=p["Thing"]))
    tag, _, done = g.loop(g.get("Tags", "/Script/Engine.Actor", target=p["Thing"]))
    g.branch(g.pure("KismetStringLibrary:StartsWith", SourceString=g.pure("KismetStringLibrary:Conv_NameToString", InName=tag),
                    InPrefix=DOOR_TAG))
    g.ret(Door=True)
    g.fork(valid, 1000).ret(Door=False)
    tail = g.fork(done, 500)
    parent = tail.pure("Actor:GetAttachParentActor", target=p["Thing"])
    alone = tail.branch(tail.pure("KismetSystemLibrary:IsValid", Object=parent))
    tag, _, done = tail.loop(tail.get("Tags", "/Script/Engine.Actor", target=parent))
    tail.branch(tail.pure("KismetStringLibrary:StartsWith",
                          SourceString=tail.pure("KismetStringLibrary:Conv_NameToString", InName=tag), InPrefix=DOOR_TAG))
    tail.ret(Door=True)
    tail.fork(done, 1300).ret(Door=False)
    tail.fork(alone, 1600).ret(Door=False)

    # CrossesDoorway: soundocclusion.js crosses() in plan view, and the line's height at the crossing within the doorway
    g, p = pp.function(bp, "CrossesDoorway", [("Eye", pp.VEC), ("Source", pp.VEC), ("A", pp.VEC), ("B", pp.VEC)],
                       [("Crosses", pp.BOOL)], pure=True)
    parts = {}
    for key in ("Eye", "Source", "A", "B"):
        parts[key] = g.node_of("KismetMathLibrary:BreakVector", InVec=p[key])
    X = lambda k: pp.out(parts[k], "X")
    Y = lambda k: pp.out(parts[k], "Y")
    Z = lambda k: pp.out(parts[k], "Z")
    sub = lambda a, b: g.op("Subtract_DoubleDouble", A=a, B=b)
    mul = lambda a, b: g.op("Multiply_DoubleDouble", A=a, B=b)
    bx, bz = sub(X("Source"), X("Eye")), sub(Y("Source"), Y("Eye"))
    dx, dz = sub(X("B"), X("A")), sub(Y("B"), Y("A"))
    cx, cz = sub(X("A"), X("Eye")), sub(Y("A"), Y("Eye"))
    d = sub(mul(bx, dz), mul(bz, dx))
    t = g.op("SafeDivide", A=sub(mul(cx, dz), mul(cz, dx)), B=d)
    s = g.op("SafeDivide", A=sub(mul(cx, bz), mul(cz, bx)), B=d)
    inside = lambda v: g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=v, B=0.0), B=g.op("Less_DoubleDouble", A=v, B=1.0))
    height = g.op("Add_DoubleDouble", A=Z("Eye"), B=mul(t, sub(Z("Source"), Z("Eye"))))
    within = g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=height, B=Z("A")),
                  B=g.op("LessEqual_DoubleDouble", A=height, B=Z("B")))
    ok = g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=g.op("Abs", A=d), B=0.000001), B=inside(t))
    g.ret(Crosses=g.op("BooleanAND", A=ok, B=g.op("BooleanAND", A=inside(s), B=within)))

    g, p = pp.function(bp, "OpenDoorwayOnLine", [("Eye", pp.VEC), ("Source", pp.VEC)], [("Crosses", pp.BOOL)])
    a, index, done = g.loop(g.get("DoorwayA"))
    g.branch(g.pure(me + ":CrossesDoorway", result="Crosses", Eye=p["Eye"], Source=p["Source"], A=a,
                    B=g.item(g.get("DoorwayB"), index)))
    g.ret(Crosses=True)
    g.fork(done, 500).ret(Crosses=False)

    g, p = pp.function(bp, "PeerStepOcclusion", [("Eye", pp.VEC), ("Source", pp.VEC), ("EyeOutdoor", pp.BOOL),
                                                 ("SourceOutdoor", pp.BOOL)],
                       [("Occluded", pp.BOOL), ("Gain", pp.REAL), ("Hz", pp.REAL), ("Parts", pp.STRING)])
    trace = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=p["Eye"], End=p["Source"], TraceChannel="TraceTypeQuery1",
                      bTraceComplex=False, DrawDebugType="None", bIgnoreSelf=True)
    hit = pp.out(trace, "ReturnValue")
    struck = g.pure("GameplayStatics:BreakHitResult", result="HitActor", Hit=pp.out(trace, "OutHit"))
    leaf = g.node_of(me + ":IsDoorActor", Thing=struck)
    doorway = g.node_of(me + ":OpenDoorwayOnLine", Eye=p["Eye"], Source=p["Source"])
    AND = lambda a, b: g.op("BooleanAND", A=a, B=b)
    NOT = lambda a: g.op("Not_PreBool", A=a)
    is_door = pp.out(leaf, "Door")
    eye_in, src_in = NOT(p["EyeOutdoor"]), NOT(p["SourceOutdoor"])
    heights = [pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=p[k]), "Z") for k in ("Eye", "Source")]
    rise = g.op("Abs", A=g.op("Subtract_DoubleDouble", A=heights[0], B=heights[1]))
    floor = AND(AND(eye_in, src_in), g.op("Greater_DoubleDouble", A=rise, B=100.0 * O["floorGap"]))
    door = AND(hit, is_door)
    other = AND(hit, NOT(is_door))
    clear_way = AND(NOT(hit), pp.out(doorway, "Crosses"))
    mixed = g.op("NotEqual_BoolBool", A=eye_in, B=src_in)
    facade = AND(AND(mixed, NOT(floor)), g.op("BooleanOR", A=other, B=AND(NOT(hit), NOT(pp.out(doorway, "Crosses")))))
    wall = AND(AND(NOT(mixed), eye_in), AND(NOT(floor), other))
    flags = {"floor": floor, "door": door, "openDoor": clear_way, "wall": wall, "facade": facade}
    occluded, gain, hz, names = losses(g, O, flags)
    g.ret(Occluded=occluded, Gain=gain, Hz=hz, Parts=names)
