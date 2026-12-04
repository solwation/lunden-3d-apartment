"""Remote footstep audio (#2335), driven by the existing snapshot receiver's rendered feet."""

import unreal as u

import player_parts as pp

PEER = "/Game/Lunden/Network/BP_LundenPeer"
RECEIVER = "/Game/Lunden/Network/BPC_LundenNetworkPeers"
ATTENUATION = "/Game/Lunden/Audio/ATT_LundenPeerStep"
FUNCTIONS = ("PeerStepGain", "PeerStepOrigin", "TakePeerStepVoice", "PlayPeerStep", "TrackPeerStep",
             "UpdatePeerSteps", "PrunePeerSteps")
MAP = "BlueprintMapLibrary:"
ARR = "KismetArrayLibrary:"
SOURCE_HEIGHT_CM = 5.0  # keep the sound origin just above walkable collision
PAN_AXIS_TOLERANCE = 0.000001
PAN_OFFSET_FRACTION = 0.001
STRIDE_IDLE_SECONDS = 0.45  # retain distance across a short gap between 200 ms snapshot intervals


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
        "enable_occlusion": True,
        "occlusion_trace_channel": u.CollisionChannel.ECC_VISIBILITY,
        "use_complex_collision_for_occlusion": False,
        "occlusion_low_pass_filter_frequency": float(S["door"]["hz"]),
        "occlusion_volume_attenuation": 10 ** (-S["door"]["db"] / 20),
        "occlusion_interpolation_time": 0.0,  # the onset of a short step must already be filtered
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
    spawned = g.node_of("GameplayStatics:SpawnSoundAtLocation", Sound=g.item(g.get("StepSounds"), index),
                        AttenuationSettings=g.get("PeerStepAttenuation"), Location=origin,
                        VolumeMultiplier=g.op("Multiply_DoubleDouble", A=gain, B=g.get("StepVolume")), bAutoDestroy=True)
    g.ret(Voice=pp.out(spawned, "ReturnValue"))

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
