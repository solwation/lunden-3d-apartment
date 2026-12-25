"""#2823: two-arm first-person hand motions on BPC_LundenHand (bicycle handlebar grip, two-arm indoor cat hug, held item,
indoor cat petting, hand washing/drying rub, and reaching toward used objects), matching src/hand.js Hand.update.

Every numeric constant comes from tools/unreal-engine/hand-contract.json (verified against live src/hand.js by
tools/unreal-engine/tests/hand-contract.test.mjs). Called by hand_arm.py when building BPC_LundenHand.
"""
import math
import unreal as u

import player_parts as pp
import hand_look

PART = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
MESH = pp.BP.get_object_reference_type(u.StaticMesh.static_class())
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
COMP = pp.BP.get_object_reference_type(u.ActorComponent.static_class())

CAT_CLASS = "/Game/Lunden/Cats/BP_LundenIndoorCat"
HANDWASH_CLASS = "/Game/Lunden/HandWash/BPC_LundenHandWash"

# Motion pose indices into HandPoseMeshes and RingPoseLocs/Rots (each pose has 5 ring transforms, finger 0..4)
POSE_RELAXED = 0
POSE_PET = 1
POSE_RUB = 2
POSE_HUG = 3
POSE_BIKE = 4
POSE_SPREAD = 5
MOTION_POSES = (
    ("0.00", "curl"),
    ("0.15", "curl"),
    ("0.30", "curl"),
    ("0.45", "curl"),
    ("1.00", "curl"),
    ("spread", "spread"),
)

VARIABLES = {
    "HandLeftParts": pp.array(PART),
    "HandPoseMeshes": pp.array(MESH),
    "RingPoseLocs": pp.array(pp.VEC),
    "RingPoseRots": pp.array(pp.ROT),
    "ItemRingPose": pp.array(pp.INT),
    "ReachT": pp.REAL,
    "ReachTo": pp.VEC,
    "BikeActor": ACTOR,
    "IndoorCat": ACTOR,
    "HandWashComp": COMP,
    "ActiveHandMode": pp.INT,
    "HitPoint": pp.VEC,
}

FUNCTIONS = ("SetBike", "StartReach", "ShowSideAccessories", "HideSide", "PoseSide", "PoseBikeSide", "PoseHand")


def _local(g, name, kind, source):
    if not g.g.add_local_variable(name, kind, ""):
        raise RuntimeError("Could not add local " + name)
    setter = g.at(g.g.add_set_local_variable_node(name))
    g.step(setter)
    pp.feed(setter, name, source)
    return pp.out(g.at(g.g.add_get_local_variable_node(name)), name)


def _get(g, name):
    return pp.out(g.at(g.g.add_get_local_variable_node(name)), name)


def _vec_str(v):
    return f"{float(v[0])},{float(v[1])},{float(v[2])}"


def _split(g, vec):
    n = g.node_of("KismetMathLibrary:BreakVector", InVec=vec)
    return pp.out(n, "X"), pp.out(n, "Y"), pp.out(n, "Z")


def _mirror_vec(g, vec):
    x, y, z = _split(g, vec)
    return g.op("MakeVector", X=x, Y=g.op("Multiply_DoubleDouble", A=y, B=-1.0), Z=z)


def _mirror_neg_x_axis(g, vec):
    # Mirror across Y=0 and negate: (-vx, +vy, -vz)
    x, y, z = _split(g, vec)
    return g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=x, B=-1.0), Y=y,
                Z=g.op("Multiply_DoubleDouble", A=z, B=-1.0))


def _sel_bool(g, a, b, pick_a):
    return g.op("BooleanOR",
                A=g.op("BooleanAND", A=pick_a, B=a),
                B=g.op("BooleanAND", A=g.op("Not_PreBool", A=pick_a), B=b))


def _inv_dir(g, cam_t, cam_loc, world_dir):
    return g.op("InverseTransformLocation", T=cam_t, Location=g.op("Add_VectorVector", A=cam_loc, B=world_dir))


def _vmul(g, vec, scalar):
    """Scale a vector by a float pin or literal (avoids UE5 promotable Multiply_VectorFloat literal-zero quirk)."""
    return g.op("Multiply_VectorVector", A=vec, B=g.op("MakeVector", X=scalar, Y=scalar, Z=scalar))


def _set_side_transforms(g, part_arr_pin, mirrored_pin, hand_mesh_pin,
                         hand_loc, hand_x, hand_z,
                         cuff_loc, arm_loc, arm_x, arm_z, arm_scale_y):
    """Apply hand, cuff and arm transforms (mirroring across camera Y=0 when mirrored_pin is True)."""
    hl = g.op("SelectVector", A=_mirror_vec(g, hand_loc), B=hand_loc, bPickA=mirrored_pin)
    hx = g.op("SelectVector", A=_mirror_neg_x_axis(g, hand_x), B=hand_x, bPickA=mirrored_pin)
    hz = g.op("SelectVector", A=_mirror_vec(g, hand_z), B=hand_z, bPickA=mirrored_pin)
    hrot = g.op("MakeRotFromXZ", X=hx, Z=hz)
    sx = g.op("SelectFloat", A=-1.0, B=1.0, bPickA=mirrored_pin)
    hscale = g.op("MakeVector", X=sx, Y=1.0, Z=1.0)

    cl = g.op("SelectVector", A=_mirror_vec(g, cuff_loc), B=cuff_loc, bPickA=mirrored_pin)
    al = g.op("SelectVector", A=_mirror_vec(g, arm_loc), B=arm_loc, bPickA=mirrored_pin)
    ax = g.op("SelectVector", A=_mirror_neg_x_axis(g, arm_x), B=arm_x, bPickA=mirrored_pin)
    az = g.op("SelectVector", A=_mirror_vec(g, arm_z), B=arm_z, bPickA=mirrored_pin)
    arot = g.op("MakeRotFromXZ", X=ax, Z=az)
    ascale = g.op("MakeVector", X=sx, Y=arm_scale_y, Z=1.0)

    hand_c = g.item(part_arr_pin, 0)
    cuff_c = g.item(part_arr_pin, 1)
    arm_c = g.item(part_arr_pin, 2)

    g.run("StaticMeshComponent:SetStaticMesh", target=hand_c, NewMesh=hand_mesh_pin)
    g.run("PrimitiveComponent:SetMaterial", target=hand_c, ElementIndex=0, Material=g.get("SkinMID"))
    g.run("SceneComponent:K2_SetRelativeTransform", target=hand_c,
          NewTransform=g.op("MakeTransform", Location=hl, Rotation=hrot, Scale=hscale), bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetVisibility", target=hand_c, bNewVisibility=True, bPropagateToChildren=False)

    g.run("SceneComponent:K2_SetRelativeTransform", target=cuff_c,
          NewTransform=g.op("MakeTransform", Location=cl, Rotation=hrot, Scale=hscale), bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetVisibility", target=cuff_c, bNewVisibility=g.get("LookSleeved"), bPropagateToChildren=False)

    g.run("SceneComponent:K2_SetRelativeTransform", target=arm_c,
          NewTransform=g.op("MakeTransform", Location=al, Rotation=arot, Scale=ascale), bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetVisibility", target=arm_c, bNewVisibility=True, bPropagateToChildren=False)


def defaults(d, items, contract, meshes, curl_name_fn, rotator):
    """Write motion pose meshes and ring transform tables onto BPC_LundenHand defaults."""
    pose_meshes = [
        meshes[curl_name_fn(0.0)],
        meshes[curl_name_fn(0.15)],
        meshes[curl_name_fn(0.30)],
        meshes[curl_name_fn(0.45)],
        meshes[curl_name_fn(1.00)],
        meshes["spread"],
    ]
    ring_tbl = contract["ringTransforms"]
    by_curl = ring_tbl["byCurl"]

    def nearest_ring_key(curl):
        return min(by_curl.keys(), key=lambda k: abs(float(k) - float(curl)))

    ring_locs, ring_rots = [], []
    pose_index_by_key = {}

    def add_ring_pose(key, rows):
        idx = len(ring_locs) // 5
        pose_index_by_key[key] = idx
        for r in rows:
            ring_locs.append(u.Vector(*r["location"]))
            ring_rots.append(rotator(r["axes"]))
        return idx

    for key, kind in MOTION_POSES:
        add_ring_pose(key, ring_tbl["spread"] if kind == "spread" else by_curl[key])

    item_ring_pose = []
    for item in items:
        h = item.get("hand")
        if not h:
            item_ring_pose.append(POSE_RELAXED)
            continue
        k = nearest_ring_key(h["curl"])
        if k not in pose_index_by_key:
            add_ring_pose(k, by_curl[k])
        item_ring_pose.append(pose_index_by_key[k])

    d.set_editor_property("HandPoseMeshes", pose_meshes)
    d.set_editor_property("RingPoseLocs", ring_locs)
    d.set_editor_property("RingPoseRots", ring_rots)
    d.set_editor_property("ItemRingPose", item_ring_pose)
    d.set_editor_property("ReachT", 1.0)
    d.set_editor_property("ActiveHandMode", 0)


def build(bp, me, camera, contract):
    K = contract["constants"]
    shoulder_s = _vec_str(K["shoulder"])
    rest_s = _vec_str(K["rest"])
    low_s = _vec_str(K["low"])
    low_left_s = _vec_str([K["low"][0], -K["low"][1], K["low"][2]])
    c_grip = K["contacts"]["grip"]
    c_palm = K["contacts"]["palm"]
    c_reach = K["contacts"]["reach"]
    cuff_cm = float(K["cuffCm"])
    arm_shorten = float(K["armShorten"])
    arm_min = float(K["armMinScale"])
    reach_cm = float(K["reachCm"])
    reach_time = float(K["reachTime"])
    spread_thr = float(K["spreadThreshold"])
    cat_hug = K["catHug"]
    cat_pet = K["catPet"]
    rub_k = K["rub"]
    bike_g = K["bikeGrip"]
    wet_thr = float(K["wet"]["dropThreshold"])

    # 1. SetBike(Bike): called by BP_LundenYardBicycle on Mount / EndRide (not scooters)
    g, p = pp.function(bp, "SetBike", [("Bike", ACTOR)])
    g.set("BikeActor", p["Bike"])

    # 2. StartReach(WorldPoint): src/hand.js Hand.reach(p)
    g, p = pp.function(bp, "StartReach", [("WorldPoint", pp.VEC)])
    cam = camera(g)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=cam))
    local_p = _local(g, "LocalP", pp.VEC, g.op("InverseTransformLocation",
                                               T=g.pure("Actor:GetTransform", target=cam), Location=p["WorldPoint"]))
    rest_v = g.op("MakeVector", X=K["rest"][0], Y=K["rest"][1], Z=K["rest"][2])
    d = _local(g, "DeltaV", pp.VEC, g.op("Subtract_VectorVector", A=local_p, B=rest_v))
    dlen = _local(g, "DeltaLen", pp.REAL, g.op("VSize", A=d))
    clamped = g.op("SelectVector",
                   A=_vmul(g, _get(g, "DeltaV"), g.op("Divide_DoubleDouble", A=reach_cm, B=g.op("FMax", A=dlen, B=0.001))),
                   B=_get(g, "DeltaV"),
                   bPickA=g.op("Greater_DoubleDouble", A=_get(g, "DeltaLen"), B=reach_cm))
    g.set("ReachTo", g.op("Add_VectorVector", A=rest_v, B=clamped))
    g.set("ReachT", 0.0)

    # 3. ShowSideAccessories(Mirrored, RingPoseIdx, Visible)
    g, p = pp.function(bp, "ShowSideAccessories", [("Mirrored", pp.BOOL), ("RingPoseIdx", pp.INT), ("Visible", pp.BOOL)])
    g.branch(g.op("GreaterEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("HandExtraParts")), B=8))
    # HandExtraParts order: 0 RightDrops, 1 LeftDrops, 2 RightRing, 3 LeftRing, 4 RightBracelet, 5 LeftBracelet, 6 RightWatch, 7 LeftWatch
    side_i = _local(g, "SideI", pp.INT, g.op("SelectInt", A=1, B=0, bPickA=p["Mirrored"]))
    extra = g.get("HandExtraParts")
    drops_c = _local(g, "DropsC", PART, g.item(extra, side_i))
    ring_c = _local(g, "RingC", PART, g.item(extra, g.op("Add_IntInt", A=2, B=_get(g, "SideI"))))
    brac_c = _local(g, "BracC", PART, g.item(extra, g.op("Add_IntInt", A=4, B=_get(g, "SideI"))))
    watch_c = _local(g, "WatchC", PART, g.item(extra, g.op("Add_IntInt", A=6, B=_get(g, "SideI"))))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=drops_c))

    show_drops = g.op("BooleanAND", A=p["Visible"], B=g.op("Greater_DoubleDouble", A=g.get("HandWet"), B=wet_thr))
    g.run("SceneComponent:SetVisibility", target=_get(g, "DropsC"), bNewVisibility=show_drops, bPropagateToChildren=False)

    # Bracelet visibility
    brac_side = _sel_bool(g,
                          g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("LookBracelet"), B=1),
                               B=g.op("LessEqual_IntInt", A=g.get("LookBracelet"), B=3)),
                          g.op("GreaterEqual_IntInt", A=g.get("LookBracelet"), B=4),
                          p["Mirrored"])
    g.run("SceneComponent:SetVisibility", target=_get(g, "BracC"),
          bNewVisibility=g.op("BooleanAND", A=p["Visible"], B=brac_side), bPropagateToChildren=False)

    # Watch visibility
    watch_side = _sel_bool(g,
                           g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("LookWatch"), B=1),
                                B=g.op("LessEqual_IntInt", A=g.get("LookWatch"), B=3)),
                           g.op("GreaterEqual_IntInt", A=g.get("LookWatch"), B=4),
                           p["Mirrored"])
    g.run("SceneComponent:SetVisibility", target=_get(g, "WatchC"),
          bNewVisibility=g.op("BooleanAND", A=p["Visible"], B=watch_side), bPropagateToChildren=False)

    # Ring visibility + per-pose finger transform
    ring_side = _sel_bool(g,
                          g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("LookRing"), B=1),
                               B=g.op("LessEqual_IntInt", A=g.get("LookRing"), B=5)),
                          g.op("GreaterEqual_IntInt", A=g.get("LookRing"), B=6),
                          p["Mirrored"])
    show_ring = _local(g, "ShowRing", pp.BOOL, g.op("BooleanAND", A=p["Visible"], B=ring_side))
    g.run("SceneComponent:SetVisibility", target=_get(g, "RingC"), bNewVisibility=show_ring, bPropagateToChildren=False)
    g.branch(_get(g, "ShowRing"))
    fk = g.op("Clamp", Value=g.op("Subtract_IntInt", A=g.get("LookRing"),
                                  B=g.op("SelectInt", A=1, B=6, bPickA=p["Mirrored"])), Min=0, Max=4)
    ridx = _local(g, "RIdx", pp.INT, g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=p["RingPoseIdx"], B=5), B=fk))
    g.run("SceneComponent:K2_SetRelativeTransform", target=_get(g, "RingC"),
          NewTransform=g.op("MakeTransform",
                            Location=g.item(g.get("RingPoseLocs"), ridx),
                            Rotation=g.item(g.get("RingPoseRots"), _get(g, "RIdx")),
                            Scale="1,1,1"),
          bSweep=False, bTeleport=True)

    # 4. HideSide(Mirrored)
    g, p = pp.function(bp, "HideSide", [("Mirrored", pp.BOOL)])
    g.run(me + ":ShowSideAccessories", Mirrored=p["Mirrored"], RingPoseIdx=0, Visible=False)
    right = g.branch(p["Mirrored"])
    for k in range(3):
        g.run("SceneComponent:SetVisibility", target=g.item(g.get("HandLeftParts"), k), bNewVisibility=False, bPropagateToChildren=False)
    r = g.fork(right, 350)
    for k in range(3):
        r.run("SceneComponent:SetVisibility", target=r.item(r.get("HandParts"), k), bNewVisibility=False, bPropagateToChildren=False)

    # 5. PoseSide(At, Mode, Mirrored, HandMesh, RingPoseIdx): Mode 0=grip, 1=palm/hug, 2=pet, 3=reach
    g, p = pp.function(bp, "PoseSide",
                       [("At", pp.VEC), ("Mode", pp.INT), ("Mirrored", pp.BOOL),
                        ("HandMesh", MESH), ("RingPoseIdx", pp.INT)])
    at = _local(g, "AtWork", pp.VEC, g.op("SelectVector", A=_mirror_vec(g, p["At"]), B=p["At"], bPickA=p["Mirrored"]))
    shoulder = g.op("MakeVector", X=K["shoulder"][0], Y=K["shoulder"][1], Z=K["shoulder"][2])
    up_v = g.op("MakeVector", X=0.0, Y=0.0, Z=1.0)
    y_axis = _local(g, "YAxis", pp.VEC, g.op("Normal", A=g.op("Subtract_VectorVector", A=at, B=shoulder)))
    x0 = _local(g, "X0", pp.VEC, g.op("Normal", A=g.op("Cross_VectorVector", A=y_axis, B=up_v)))
    z0 = _local(g, "Z0", pp.VEC, g.op("Cross_VectorVector", A=x0, B=_get(g, "YAxis")))
    is_pet = g.op("EqualEqual_IntInt", A=p["Mode"], B=2)
    x_axis = _local(g, "XAxis", pp.VEC, g.op("SelectVector", A=_vmul(g, z0, -1.0), B=_get(g, "X0"), bPickA=is_pet))
    z_axis = _local(g, "ZAxis", pp.VEC, g.op("SelectVector", A=_get(g, "X0"), B=_get(g, "Z0"), bPickA=is_pet))

    is_grip = g.op("EqualEqual_IntInt", A=p["Mode"], B=0)
    is_reach = g.op("EqualEqual_IntInt", A=p["Mode"], B=3)
    cx = g.op("SelectFloat", A=c_grip[0], B=g.op("SelectFloat", A=c_reach[0], B=c_palm[0], bPickA=is_reach), bPickA=is_grip)
    cy = g.op("SelectFloat", A=c_grip[1], B=g.op("SelectFloat", A=c_reach[1], B=c_palm[1], bPickA=is_reach), bPickA=is_grip)
    cz = g.op("SelectFloat", A=c_grip[2], B=g.op("SelectFloat", A=c_reach[2], B=c_palm[2], bPickA=is_reach), bPickA=is_grip)
    off = g.op("Add_VectorVector",
               A=g.op("Add_VectorVector", A=_vmul(g, x_axis, cx), B=_vmul(g, _get(g, "YAxis"), cy)),
               B=_vmul(g, z_axis, cz))
    hand_loc = _local(g, "HandLoc", pp.VEC, g.op("Subtract_VectorVector", A=_get(g, "AtWork"), B=off))
    cuff_loc = _local(g, "CuffLoc", pp.VEC, g.op("Subtract_VectorVector", A=hand_loc, B=_vmul(g, _get(g, "YAxis"), cuff_cm)))
    arm_vec = _local(g, "ArmVec", pp.VEC, g.op("Subtract_VectorVector", A=cuff_loc, B=shoulder))
    arm_len = g.op("VSize", A=arm_vec)
    arm_y = _local(g, "ArmY", pp.VEC, g.op("Normal", A=_get(g, "ArmVec")))
    arm_x = _local(g, "ArmX", pp.VEC, g.op("Normal", A=g.op("Cross_VectorVector", A=arm_y, B=up_v)))
    arm_z = _local(g, "ArmZ", pp.VEC, g.op("Cross_VectorVector", A=arm_x, B=_get(g, "ArmY")))
    arm_sy = _local(g, "ArmSY", pp.REAL, g.op("FMax", A=arm_min, B=g.op("Subtract_DoubleDouble",
                                                                        A=g.op("Divide_DoubleDouble", A=arm_len, B=100.0), B=arm_shorten)))

    right_branch = g.branch(p["Mirrored"])
    _set_side_transforms(g, g.get("HandLeftParts"), True, p["HandMesh"],
                         _get(g, "HandLoc"), _get(g, "XAxis"), _get(g, "ZAxis"),
                         _get(g, "CuffLoc"), shoulder, _get(g, "ArmX"), _get(g, "ArmZ"), _get(g, "ArmSY"))
    g.run(me + ":ShowSideAccessories", Mirrored=True, RingPoseIdx=p["RingPoseIdx"], Visible=True)
    g.ret()

    r = g.fork(right_branch, 600)
    _set_side_transforms(r, r.get("HandParts"), False, p["HandMesh"],
                         _get(r, "HandLoc"), _get(r, "XAxis"), _get(r, "ZAxis"),
                         _get(r, "CuffLoc"), shoulder, _get(r, "ArmX"), _get(r, "ArmZ"), _get(r, "ArmSY"))
    r.run(me + ":ShowSideAccessories", Mirrored=False, RingPoseIdx=p["RingPoseIdx"], Visible=True)
    r.ret()

    # 6. PoseBikeSide(BikeLoc, BikeRot, CamT, CamLoc, Mirrored): src/hand.js Hand.bikeArms
    g, p = pp.function(bp, "PoseBikeSide",
                       [("BikeLoc", pp.VEC), ("BikeRot", pp.ROT), ("CamT", pp.BP.get_struct_type(u.Transform.static_struct())),
                        ("CamLoc", pp.VEC), ("Mirrored", pp.BOOL)])
    sign = _local(g, "Sign", pp.REAL, g.op("SelectFloat", A=-1.0, B=1.0, bPickA=p["Mirrored"]))
    bx = _local(g, "BX", pp.VEC, g.op("GetForwardVector", InRot=p["BikeRot"]))
    by = _local(g, "BY", pp.VEC, g.op("GetRightVector", InRot=p["BikeRot"]))
    bz = _local(g, "BZ", pp.VEC, g.op("GetUpVector", InRot=p["BikeRot"]))
    world_at = g.op("Add_VectorVector", A=p["BikeLoc"],
                    B=g.op("Add_VectorVector",
                           A=g.op("Add_VectorVector", A=_vmul(g, bx, bike_g[0]),
                                  B=_vmul(g, by, g.op("Multiply_DoubleDouble", A=sign, B=bike_g[1]))),
                           B=_vmul(g, bz, bike_g[2])))
    at_raw = g.op("InverseTransformLocation", T=p["CamT"], Location=world_at)
    fwd_raw = _inv_dir(g, p["CamT"], p["CamLoc"], _get(g, "BX"))
    in_raw = _inv_dir(g, p["CamT"], p["CamLoc"],
                      _vmul(g, _get(g, "BY"), g.op("Multiply_DoubleDouble", A=_get(g, "Sign"), B=-1.0)))

    at = _local(g, "AtB", pp.VEC, g.op("SelectVector", A=_mirror_vec(g, at_raw), B=at_raw, bPickA=p["Mirrored"]))
    fwd = _local(g, "FwdB", pp.VEC, g.op("SelectVector", A=_mirror_vec(g, fwd_raw), B=fwd_raw, bPickA=p["Mirrored"]))
    z_axis = _local(g, "ZB", pp.VEC, g.op("Normal", A=g.op("SelectVector", A=_mirror_vec(g, in_raw), B=in_raw, bPickA=p["Mirrored"])))
    y_axis = _local(g, "YB", pp.VEC, g.op("Normal", A=g.op("Subtract_VectorVector", A=fwd,
                                                           B=_vmul(g, z_axis, g.op("Dot_VectorVector", A=_get(g, "FwdB"), B=_get(g, "ZB"))))))
    x_axis = _local(g, "XB", pp.VEC, g.op("Normal", A=g.op("Cross_VectorVector", A=y_axis, B=_get(g, "ZB"))))

    off = g.op("Add_VectorVector",
               A=g.op("Add_VectorVector", A=_vmul(g, x_axis, c_grip[0]), B=_vmul(g, _get(g, "YB"), c_grip[1])),
               B=_vmul(g, _get(g, "ZB"), c_grip[2]))
    hand_loc = _local(g, "HLoc", pp.VEC, g.op("Subtract_VectorVector", A=at, B=off))
    cuff_loc = _local(g, "CLoc", pp.VEC, g.op("Subtract_VectorVector", A=hand_loc, B=_vmul(g, _get(g, "YB"), cuff_cm)))
    shoulder = g.op("MakeVector", X=K["shoulder"][0], Y=K["shoulder"][1], Z=K["shoulder"][2])
    up_v = g.op("MakeVector", X=0.0, Y=0.0, Z=1.0)
    arm_vec = _local(g, "AVec", pp.VEC, g.op("Subtract_VectorVector", A=cuff_loc, B=shoulder))
    arm_len = g.op("VSize", A=arm_vec)
    arm_y = _local(g, "AY", pp.VEC, g.op("Normal", A=_get(g, "AVec")))
    arm_x = _local(g, "AX", pp.VEC, g.op("Normal", A=g.op("Cross_VectorVector", A=arm_y, B=up_v)))
    arm_z = _local(g, "AZ", pp.VEC, g.op("Cross_VectorVector", A=arm_x, B=_get(g, "AY")))
    arm_sy = _local(g, "ASY", pp.REAL, g.op("FMax", A=arm_min, B=g.op("Subtract_DoubleDouble",
                                                                      A=g.op("Divide_DoubleDouble", A=arm_len, B=100.0), B=arm_shorten)))
    bike_mesh = g.item(g.get("HandPoseMeshes"), POSE_BIKE)

    right_branch = g.branch(p["Mirrored"])
    _set_side_transforms(g, g.get("HandLeftParts"), True, bike_mesh,
                         _get(g, "HLoc"), _get(g, "XB"), _get(g, "ZB"),
                         _get(g, "CLoc"), shoulder, _get(g, "AX"), _get(g, "AZ"), _get(g, "ASY"))
    g.run(me + ":ShowSideAccessories", Mirrored=True, RingPoseIdx=POSE_BIKE, Visible=True)
    g.ret()

    r = g.fork(right_branch, 600)
    _set_side_transforms(r, r.get("HandParts"), False, r.item(r.get("HandPoseMeshes"), POSE_BIKE),
                         _get(r, "HLoc"), _get(r, "XB"), _get(r, "ZB"),
                         _get(r, "CLoc"), shoulder, _get(r, "AX"), _get(r, "AZ"), _get(r, "ASY"))
    r.run(me + ":ShowSideAccessories", Mirrored=False, RingPoseIdx=POSE_BIKE, Visible=True)
    r.ret()

    # 7. PoseHand(Delta): unified priority state machine matching src/hand.js Hand.update
    g, p = pp.function(bp, "PoseHand", [("Delta", pp.REAL)])
    g.run(me + ":MakeHand")
    g.branch(g.op("GreaterEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("HandParts")), B=3))
    g.branch(g.op("GreaterEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("HandLeftParts")), B=3))
    g.run(me + ":SyncLook")
    cam = _local(g, "Cam", pp.BP.get_object_reference_type(u.PlayerCameraManager.static_class()), camera(g))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=cam))
    cam_t = _local(g, "CamT", pp.BP.get_struct_type(u.Transform.static_struct()), g.pure("Actor:GetTransform", target=cam))
    cam_loc = _local(g, "CamLoc", pp.VEC, g.pure("Actor:K2_GetActorLocation", target=_get(g, "Cam")))
    # #3000: a billiard cue in the hand (BP_LundenBilliards sets CueHeld) is held like a carry item, at its own pose
    # (cue_hand.py, the entry CueHandIndex after the carry items')
    _local(g, "PoseItem", pp.INT, g.op("SelectInt", A=g.get("Held"), B=g.op(
        "SelectInt", A=g.get("CueHandIndex"), B=-1, bPickA=g.get("CueHeld")), bPickA=g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0)))
    no_held = _local(g, "NoHeld", pp.BOOL, g.op("Less_IntInt", A=_get(g, "PoseItem"), B=0))

    # Cache IndoorCat and HandWashComp lazily if assets exist
    cat_cls = u.load_class(None, pp.class_path(CAT_CLASS)) if pp.ASSETS.does_asset_exist(CAT_CLASS) else None
    wash_cls = u.load_class(None, pp.class_path(HANDWASH_CLASS)) if pp.ASSETS.does_asset_exist(HANDWASH_CLASS) else None
    if cat_cls:
        have_cat = g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("IndoorCat"))))
        g.set("IndoorCat", g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CAT_CLASS)))
        m_c = g.at(g.g.add_branch_node())
        pp.feed(m_c, "Condition", True)
        g.step(m_c, exec_out="then")
        pp.link(have_cat, pp.inp(m_c, "execute"))
    if wash_cls:
        have_w = g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("HandWashComp"))))
        g.set("HandWashComp", g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"),
                                     ComponentClass=pp.class_path(HANDWASH_CLASS)))
        m_w = g.at(g.g.add_branch_node())
        pp.feed(m_w, "Condition", True)
        g.step(m_w, exec_out="then")
        pp.link(have_w, pp.inp(m_w, "execute"))

    # Priority 1: Bicycle handlebar grip
    not_bike = g.branch(g.op("BooleanAND", A=_get(g, "NoHeld"),
                             B=g.pure("KismetSystemLibrary:IsValid", Object=g.get("BikeActor"))))
    g.set("ReachT", 1.0)
    g.set("ActiveHandMode", 1)
    bloc = _local(g, "BLoc", pp.VEC, g.pure("Actor:K2_GetActorLocation", target=g.get("BikeActor")))
    brot = _local(g, "BRot", pp.ROT, g.pure("Actor:K2_GetActorRotation", target=g.get("BikeActor")))
    g.run(me + ":PoseBikeSide", BikeLoc=bloc, BikeRot=brot, CamT=_get(g, "CamT"), CamLoc=_get(g, "CamLoc"), Mirrored=False)
    g.run(me + ":PoseBikeSide", BikeLoc=_get(g, "BLoc"), BikeRot=_get(g, "BRot"), CamT=_get(g, "CamT"), CamLoc=_get(g, "CamLoc"), Mirrored=True)
    g.ret()

    # Priority 2: Indoor cat two-arm hug
    g = g.fork(not_bike, 450)
    if cat_cls:
        no_cat_h = g.branch(g.op("BooleanAND", A=_get(g, "NoHeld"),
                                 B=g.pure("KismetSystemLibrary:IsValid", Object=g.get("IndoorCat"))))
        cat_h = g.cast(g.get("IndoorCat"), ["CastToActor"], u.Actor.static_class(), cat_cls)
        not_hug = g.branch(g.get("Carried", pp.class_path(CAT_CLASS), cat_h))
        g.set("ReachT", 1.0)
        g.set("ActiveHandMode", 2)
        hug_mesh = g.item(g.get("HandPoseMeshes"), POSE_HUG)
        g.run(me + ":PoseSide", At=_vec_str(cat_hug["rightAt"]), Mode=1, Mirrored=False, HandMesh=hug_mesh, RingPoseIdx=POSE_HUG)
        g.run(me + ":PoseSide", At=_vec_str(cat_hug["leftAt"]), Mode=1, Mirrored=True,
              HandMesh=g.item(g.get("HandPoseMeshes"), POSE_HUG), RingPoseIdx=POSE_HUG)
        g.ret()
        m_h = g.at(g.g.add_branch_node())
        pp.feed(m_h, "Condition", True)
        pp.link(no_cat_h, pp.inp(m_h, "execute"))
        pp.link(not_hug, pp.inp(m_h, "execute"))
        g = g.fork(pp.out(m_h, "then"), 850)

    # Priority 3: Held carry item (right arm at exported pose, respecting avatar look/sleeves/accessories/wetness)
    not_held = g.branch(g.op("GreaterEqual_IntInt", A=_get(g, "PoseItem"), B=0))
    g.set("ReachT", 1.0)
    g.set("ActiveHandMode", 3)
    g.run(me + ":HideSide", Mirrored=True)
    base3 = _local(g, "Base3", pp.INT, g.op("Multiply_IntInt", A=_get(g, "PoseItem"), B=3))
    rh = g.item(g.get("HandParts"), 0)
    rc = g.item(g.get("HandParts"), 1)
    ra = g.item(g.get("HandParts"), 2)
    g.run("StaticMeshComponent:SetStaticMesh", target=rh, NewMesh=g.item(g.get("HandPartMeshes"), base3))
    g.run("PrimitiveComponent:SetMaterial", target=rh, ElementIndex=0, Material=g.get("SkinMID"))
    g.run("SceneComponent:K2_SetRelativeTransform", target=rh,
          NewTransform=g.item(g.get("HandPartTransforms"), _get(g, "Base3")), bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetVisibility", target=rh, bNewVisibility=True, bPropagateToChildren=False)

    g.run("StaticMeshComponent:SetStaticMesh", target=rc, NewMesh=g.item(g.get("HandPartMeshes"), g.op("Add_IntInt", A=_get(g, "Base3"), B=1)))
    g.run("PrimitiveComponent:SetMaterial", target=rc, ElementIndex=0, Material=g.get("SleeveMID"))
    g.run("SceneComponent:K2_SetRelativeTransform", target=rc,
          NewTransform=g.item(g.get("HandPartTransforms"), g.op("Add_IntInt", A=_get(g, "Base3"), B=1)), bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetVisibility", target=rc, bNewVisibility=g.get("LookSleeved"), bPropagateToChildren=False)

    # Arm mesh & material already set by RefreshAccessories() (sleeved vs bare); update transform & visibility
    g.run("SceneComponent:K2_SetRelativeTransform", target=ra,
          NewTransform=g.item(g.get("HandPartTransforms"), g.op("Add_IntInt", A=_get(g, "Base3"), B=2)), bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetVisibility", target=ra, bNewVisibility=True, bPropagateToChildren=False)

    for part in (rh, rc, ra):  # #2341: the arm follows the food to the mouth (hand_bite.py)
        g.run("SceneComponent:K2_AddRelativeLocation", target=part, DeltaLocation=g.get("BiteOffset"), bSweep=False, bTeleport=True)
    g.run(me + ":ShowSideAccessories", Mirrored=False, RingPoseIdx=g.item(g.get("ItemRingPose"), _get(g, "PoseItem")), Visible=True)
    g.ret()

    # Priority 4: Petting the indoor cat (src/cat.js petHand + src/hand.js 'pet')
    g = g.fork(not_held, 1300)
    if cat_cls:
        no_cat_p = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("IndoorCat")))
        cat_p = g.cast(g.get("IndoorCat"), ["CastToActor"], u.Actor.static_class(), cat_cls)
        cat_cp = pp.class_path(CAT_CLASS)
        pet_ok = g.op("BooleanAND",
                      A=g.op("BooleanAND", A=g.get("Visible", cat_cp, cat_p),
                             B=g.op("Not_PreBool", A=g.get("Carried", cat_cp, cat_p))),
                      B=g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=g.get("PetT", cat_cp, cat_p), B=float(cat_pet["minPetT"])),
                             B=g.op("GreaterEqual_IntInt", A=g.get("Figure", cat_cp, cat_p), B=0)))
        not_pet = g.branch(pet_ok)
        g.set("ReachT", 1.0)
        g.set("ActiveHandMode", 4)
        g.run(me + ":HideSide", Mirrored=True)
        phase = _local(g, "PetPhase", pp.REAL, g.op("Subtract_DoubleDouble",
                                                    A=g.get("PetSeconds", cat_cp, cat_p), B=g.get("PetT", cat_cp, cat_p)))
        ang = g.op("Multiply_DoubleDouble", A=phase, B=float(cat_pet["rate"]))
        rub_s = g.op("Sin", A=ang)
        stroke = _local(g, "Stroke", pp.REAL, g.op("Multiply_DoubleDouble",
                                                   A=g.op("Add_DoubleDouble", A=g.op("Sin", A=g.op("Subtract_DoubleDouble", A=ang, B=math.pi / 2)), B=1.0),
                                                   B=0.5))
        cat_local = g.op("MakeVector",
                         X=g.op("Multiply_DoubleDouble", A=float(cat_pet["sideAmpCm"]), B=rub_s),
                         Y=g.op("Subtract_DoubleDouble", A=float(cat_pet["yBaseCm"]), B=g.op("Multiply_DoubleDouble", A=float(cat_pet["yStrokeCm"]), B=stroke)),
                         Z=g.op("Subtract_DoubleDouble", A=float(cat_pet["zBaseCm"]), B=g.op("Multiply_DoubleDouble", A=float(cat_pet["zStrokeCm"]), B=_get(g, "Stroke"))))
        fig_actor = g.item(g.get("FigureActors", cat_cp, cat_p), g.get("Figure", cat_cp, cat_p))
        world_pet = g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=fig_actor), Location=cat_local)
        cam_pet = g.op("InverseTransformLocation", T=_get(g, "CamT"), Location=world_pet)
        g.run(me + ":PoseSide", At=cam_pet, Mode=2, Mirrored=False,
              HandMesh=g.item(g.get("HandPoseMeshes"), POSE_PET), RingPoseIdx=POSE_PET)
        g.ret()
        m_p = g.at(g.g.add_branch_node())
        pp.feed(m_p, "Condition", True)
        pp.link(no_cat_p, pp.inp(m_p, "execute"))
        pp.link(not_pet, pp.inp(m_p, "execute"))
        g = g.fork(pp.out(m_p, "then"), 1750)

    # Priority 5: Washing / drying hands (src/hand.js Hand.rub)
    if wash_cls:
        no_w = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("HandWashComp")))
        wash = g.cast(g.get("HandWashComp"), ["CastToActorComponent"], u.ActorComponent.static_class(), wash_cls)
        wash_cp = pp.class_path(HANDWASH_CLASS)
        not_rub = g.branch(g.op("Greater_IntInt", A=g.get("Job", wash_cp, wash), B=0))
        g.set("ReachT", 1.0)
        g.set("ActiveHandMode", 5)
        rub_local = _local(g, "RubL", pp.VEC, g.op("InverseTransformLocation", T=_get(g, "CamT"), Location=g.get("RubAt", wash_cp, wash)))
        rlen = g.op("VSize", A=rub_local)
        at_c = _local(g, "RubClamp", pp.VEC, _vmul(g, _get(g, "RubL"),
                                                  g.op("SelectFloat", A=g.op("Divide_DoubleDouble", A=float(rub_k["reachCm"]), B=g.op("FMax", A=rlen, B=0.01)),
                                                       B=1.0, bPickA=g.op("Greater_DoubleDouble", A=rlen, B=float(rub_k["reachCm"])))))
        ax, ay, az = _split(g, at_c)
        ahead = _local(g, "RubAhead", pp.REAL, g.op("FMax", A=ax, B=float(rub_k["aheadMinCm"])))
        up_r = g.op("FMin", A=float(rub_k["aboveMaxCm"]),
                    B=g.op("FMax", A=az, B=g.op("Multiply_DoubleDouble", A=ahead, B=-float(rub_k["belowRatio"]))))
        lim_s = g.op("Multiply_DoubleDouble", A=_get(g, "RubAhead"), B=float(rub_k["sideRatio"]))
        side_r = g.op("FClamp", Value=ay, Min=g.op("Multiply_DoubleDouble", A=lim_s, B=-1.0), Max=lim_s)
        center = _local(g, "RubCenter", pp.VEC, g.op("MakeVector", X=_get(g, "RubAhead"), Y=side_r, Z=up_r))

        j_dur = g.get("JobDuration", wash_cp, wash)
        j_left = g.get("JobLeft", wash_cp, wash)
        t_el = _local(g, "RubT", pp.REAL, g.op("Subtract_DoubleDouble", A=j_dur, B=j_left))
        ease = _local(g, "RubEase", pp.REAL, g.op("FMin", A=1.0,
                                                  B=g.op("FMin", A=g.op("Divide_DoubleDouble", A=t_el, B=float(rub_k["ease"])),
                                                         B=g.op("Divide_DoubleDouble", A=j_left, B=float(rub_k["ease"])))))
        w0, w1, w2 = rub_k["wobble"]
        wx = g.op("Multiply_DoubleDouble", A=g.op("Sin", A=g.op("Multiply_DoubleDouble", A=_get(g, "RubT"), B=float(w0[1]))), B=float(w0[0]))
        wy = g.op("Multiply_DoubleDouble", A=g.op("Cos", A=g.op("Multiply_DoubleDouble", A=_get(g, "RubT"), B=float(w1[1]))), B=float(w1[0]))
        wz = g.op("Multiply_DoubleDouble", A=g.op("Sin", A=g.op("Multiply_DoubleDouble", A=_get(g, "RubT"), B=float(w2[1]))), B=float(w2[0]))
        wob = _local(g, "RubWob", pp.VEC, g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=wz, B=-1.0), Y=wx, Z=wy))
        r_off = g.op("MakeVector", X=rub_k["rightOffset"][0], Y=rub_k["rightOffset"][1], Z=rub_k["rightOffset"][2])
        l_off = g.op("MakeVector", X=rub_k["leftOffset"][0], Y=rub_k["leftOffset"][1], Z=rub_k["leftOffset"][2])
        r_tgt = g.op("Add_VectorVector", A=g.op("Add_VectorVector", A=center, B=r_off), B=wob)
        l_tgt = g.op("Subtract_VectorVector", A=g.op("Add_VectorVector", A=_get(g, "RubCenter"), B=l_off), B=_get(g, "RubWob"))
        r_at = g.op("VLerp", A=low_s, B=r_tgt, Alpha=ease)
        l_at = g.op("VLerp", A=low_left_s, B=l_tgt, Alpha=_get(g, "RubEase"))
        g.run(me + ":PoseSide", At=r_at, Mode=2, Mirrored=False,
              HandMesh=g.item(g.get("HandPoseMeshes"), POSE_RUB), RingPoseIdx=POSE_RUB)
        g.run(me + ":PoseSide", At=l_at, Mode=3, Mirrored=True,
              HandMesh=g.item(g.get("HandPoseMeshes"), POSE_RUB), RingPoseIdx=POSE_RUB)
        g.ret()
        m_r = g.at(g.g.add_branch_node())
        pp.feed(m_r, "Condition", True)
        pp.link(no_w, pp.inp(m_r, "execute"))
        pp.link(not_rub, pp.inp(m_r, "execute"))
        g = g.fork(pp.out(m_r, "then"), 2250)

    # Priority 6: Reach toward used object (src/hand.js Hand.reach)
    no_reach = g.branch(g.op("Less_DoubleDouble", A=g.get("ReachT"), B=1.0))
    nxt_t = g.op("FMin", A=1.0, B=g.op("Add_DoubleDouble", A=g.get("ReachT"), B=g.op("Divide_DoubleDouble", A=p["Delta"], B=reach_time)))
    g.set("ReachT", nxt_t)
    reach_done = g.branch(g.op("Less_DoubleDouble", A=g.get("ReachT"), B=1.0))
    g.set("ActiveHandMode", 6)
    g.run(me + ":HideSide", Mirrored=True)
    rk = _local(g, "ReachK", pp.REAL, g.op("Sin", A=g.op("Multiply_DoubleDouble", A=math.pi, B=g.get("ReachT"))))
    r_at = g.op("VLerp", A=low_s, B=g.get("ReachTo"), Alpha=rk)
    is_open = g.op("Greater_DoubleDouble", A=g.op("FMin", A=1.0, B=g.op("Multiply_DoubleDouble", A=_get(g, "ReachK"), B=1.6)), B=spread_thr)
    rpose = _local(g, "ReachPose", pp.INT, g.op("SelectInt", A=POSE_SPREAD, B=POSE_RELAXED, bPickA=is_open))
    rmesh = g.item(g.get("HandPoseMeshes"), rpose)
    g.run(me + ":PoseSide", At=r_at, Mode=3, Mirrored=False, HandMesh=rmesh, RingPoseIdx=_get(g, "ReachPose"))
    g.ret()

    # Priority 7: Hidden
    hide_m = g.at(g.g.add_branch_node())
    pp.feed(hide_m, "Condition", True)
    pp.link(no_reach, pp.inp(hide_m, "execute"))
    pp.link(reach_done, pp.inp(hide_m, "execute"))
    h = g.fork(pp.out(hide_m, "then"), 2700)
    h.set("ActiveHandMode", 0)
    h.run(me + ":HideSide", Mirrored=False)
    h.run(me + ":HideSide", Mirrored=True)
    h.ret()
