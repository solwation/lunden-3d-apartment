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
PINGPING_ID = "furn_pingping"  # #3348: export-home-things.js's carry id for Pingping
POSE_BIKE = 4
POSE_SPREAD = 5
POSE_WEB = 6  # #3233: the web shooter's hand (no ring under the suit's gloves: its ring rows are the spread pose's)
POSE_HALF = 3  # (curl 0.45)
POSE_FIST = 4  # (curl 1.00)
MOTION_POSES = (
    ("0.00", "curl"),
    ("0.15", "curl"),
    ("0.30", "curl"),
    ("0.45", "curl"),
    ("1.00", "curl"),
    ("spread", "spread"),
    ("web", "spread"),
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
    "HugRest": pp.BP.get_struct_type(u.Transform.static_struct()),  # #3097: the hugged thing in the view before any hug
    "HitPoint": pp.VEC,
    # #3233: the suit's arms (hand.js `suit`, fed by BP_LundenSpiderSuit FeedHand as spidersuit.js feedHand): climbing,
    # swinging (towards SuitAnchor), its façade's normal and its shot count (a new shot = Hand.webShot)
    "SuitClimb": pp.BOOL, "SuitSwing": pp.BOOL, "SuitAnchor": pp.VEC, "SuitWallN": pp.VEC, "SuitShots": pp.INT,
    "SuitShotsSeen": pp.INT, "SuitWebT": pp.REAL, "SuitMix": pp.REAL, "SuitPhase": pp.REAL, "SuitAmp": pp.REAL,
    "SuitDir": pp.VEC, "SuitLastEye": pp.VEC, "SuitHasLast": pp.BOOL, "SuitNearOn": pp.BOOL,
    "HandNear": pp.REAL,  # the arms' scale towards the eye (1, or constants.suit.near on a wall / a strand)
}

FUNCTIONS = ("SetBike", "StartReach", "ShowSideAccessories", "HideSide", "PoseSide", "PoseBikeSide", "SuitNearClip", "SuitArms", "HugGrip", "PoseHand")


def _local(g, name, kind, source):
    if not g.g.add_local_variable(name, kind, ""):
        raise RuntimeError("Could not add local " + name)
    setter = g.at(g.g.add_set_local_variable_node(name))
    g.step(setter)
    pp.feed(setter, name, source)
    return pp.out(g.at(g.g.add_get_local_variable_node(name)), name)


def _set_local_v(g, name, source):
    setter = g.at(g.g.add_set_local_variable_node(name))
    g.step(setter)
    pp.feed(setter, name, source)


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
    near = g.get("HandNear")  # #3233: scaled towards the eye, the same picture
    hl = _vmul(g, g.op("SelectVector", A=_mirror_vec(g, hand_loc), B=hand_loc, bPickA=mirrored_pin), near)
    hx = g.op("SelectVector", A=_mirror_neg_x_axis(g, hand_x), B=hand_x, bPickA=mirrored_pin)
    hz = g.op("SelectVector", A=_mirror_vec(g, hand_z), B=hand_z, bPickA=mirrored_pin)
    hrot = g.op("MakeRotFromXZ", X=hx, Z=hz)
    sx = g.op("SelectFloat", A=-1.0, B=1.0, bPickA=mirrored_pin)
    hscale = _vmul(g, g.op("MakeVector", X=sx, Y=1.0, Z=1.0), near)

    cl = _vmul(g, g.op("SelectVector", A=_mirror_vec(g, cuff_loc), B=cuff_loc, bPickA=mirrored_pin), near)
    al = _vmul(g, g.op("SelectVector", A=_mirror_vec(g, arm_loc), B=arm_loc, bPickA=mirrored_pin), near)
    ax = g.op("SelectVector", A=_mirror_neg_x_axis(g, arm_x), B=arm_x, bPickA=mirrored_pin)
    az = g.op("SelectVector", A=_mirror_vec(g, arm_z), B=arm_z, bPickA=mirrored_pin)
    arot = g.op("MakeRotFromXZ", X=ax, Z=az)
    ascale = _vmul(g, g.op("MakeVector", X=sx, Y=arm_scale_y, Z=1.0), near)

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
        meshes["web"],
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
    d.set_editor_property("HandNear", 1.0)
    d.set_editor_property("SuitDir", u.Vector(0, 1, 0))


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

    # 5. PoseSide(At, Mode, Mirrored, HandMesh, RingPoseIdx): Mode 0=grip, 1=hug, 2=pet, 3=reach, 4=wall (#3233: the
    # palm flat on a façade, a fixed basis), 5=palm (#3233: rolled palm up, pitched by HAND.palmPitch)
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
    # #3233: the suit's two poses (hand.js pose 'palm' and 'wall'); the fingers' axis then is no longer the arm's
    S = K["suit"]
    pc, ps = math.cos(S["palmPitch"]), math.sin(S["palmPitch"])
    is_palm = g.op("EqualEqual_IntInt", A=p["Mode"], B=5)
    is_wall = g.op("EqualEqual_IntInt", A=p["Mode"], B=4)
    palm_x = g.op("Subtract_VectorVector", A=_vmul(g, _get(g, "Z0"), pc), B=_vmul(g, _get(g, "YAxis"), ps))
    palm_y = g.op("Add_VectorVector", A=_vmul(g, _get(g, "Z0"), ps), B=_vmul(g, _get(g, "YAxis"), pc))
    palm_z = _vmul(g, _get(g, "X0"), -1.0)
    _set_local_v(g, "XAxis", g.op("SelectVector", A=_vec_str(S["wallX"]), B=g.op("SelectVector", A=palm_x, B=_get(g, "XAxis"), bPickA=is_palm), bPickA=is_wall))
    _set_local_v(g, "ZAxis", g.op("SelectVector", A=_vec_str(S["wallZ"]), B=g.op("SelectVector", A=palm_z, B=_get(g, "ZAxis"), bPickA=is_palm), bPickA=is_wall))
    _set_local_v(g, "YAxis", g.op("SelectVector", A=_vec_str(S["wallY"]), B=g.op("SelectVector", A=palm_y, B=_get(g, "YAxis"), bPickA=is_palm), bPickA=is_wall))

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

    _suit_arms(bp, me, K, low_s)

    hug_grip(bp)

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
    g.set("HandNear", 1.0)  # (#3233: only the suit's arms on a wall or a strand draw nearer)
    # #3000: a billiard cue in the hand (BP_LundenBilliards sets CueHeld) is held like a carry item, at its own pose
    # (cue_hand.py, the entry CueHandIndex after the carry items')
    # #3237: the New Year flute in the hand (BP_LundenNewYear sets FluteHeld; flute_hand.py, the entry FluteHandIndex)
    flute = g.op("BooleanAND", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("FluteHeld")),
                 B=g.op("GreaterEqual_IntInt", A=g.get("FluteHandIndex"), B=0))
    _local(g, "FluteOn", pp.BOOL, flute)
    _local(g, "PoseItem", pp.INT, g.op("SelectInt", A=g.get("Held"), B=g.op(
        "SelectInt", A=g.get("CueHandIndex"), B=g.op("SelectInt", A=g.get("FluteHandIndex"), B=-1, bPickA=_get(g, "FluteOn")),
        bPickA=g.get("CueHeld")), bPickA=g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0)))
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

    # #3348: Pingping in the hand: both arms round him (src/pingping.js handPose 'hug', hugGrips; src/hand.js), mode 8
    ping_hug = K.get("pingpingHug")
    if ping_hug:
        held_tag = g.item(g.get("ItemTags"), g.op("Max", A=g.get("Held"), B=0))
        not_ping = g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0),
                                 B=g.op("EqualEqual_NameName", A=held_tag, B=PINGPING_ID)))
        g.set("ReachT", 1.0)
        rested = g.branch(g.op("NotEqual_IntInt", A=g.get("ActiveHandMode"), B=8))
        g.set("HugRest", g.pure("SceneComponent:GetRelativeTransform", target=g.pure("Actor:K2_GetRootComponent", target=g.get("HeldActor"))))
        onward = g.at(g.g.add_branch_node())
        pp.feed(onward, "Condition", True)
        g.step(onward)
        pp.link(rested, pp.inp(onward, "execute"))
        g.set("ActiveHandMode", 8)
        g.run(me + ":PoseSide", At=g.pure(me + ":HugGrip", result="To", At=_vec_str(ping_hug["rightAt"])), Mode=1, Mirrored=False,
              HandMesh=g.item(g.get("HandPoseMeshes"), POSE_HUG), RingPoseIdx=POSE_HUG)
        g.run(me + ":PoseSide", At=g.pure(me + ":HugGrip", result="To", At=_vec_str(ping_hug["leftAt"])), Mode=1, Mirrored=True,
              HandMesh=g.item(g.get("HandPoseMeshes"), POSE_HUG), RingPoseIdx=POSE_HUG)
        g.ret()
        g = g.fork(not_ping, 900)

    # Priority 3: Held carry item (right arm at exported pose, respecting avatar look/sleeves/accessories/wetness)
    not_held = g.branch(g.op("GreaterEqual_IntInt", A=_get(g, "PoseItem"), B=0))
    g.set("ReachT", 1.0)
    g.set("ActiveHandMode", 3)
    g.run(me + ":HideSide", Mirrored=True)
    base3 = _local(g, "Base3", pp.INT, g.op("Multiply_IntInt", A=_get(g, "PoseItem"), B=3))
    # #3237: a flute out of its rest pose (a sip, a toast) carries the arm with it: the arm's camera-frame pose, taken to the
    # flute's rest frame (FluteRest) and back out at the flute's frame now; nothing else moves its pose (identity)
    on_flute = g.op("BooleanAND", A=_get(g, "FluteOn"), B=g.op("EqualEqual_IntInt", A=_get(g, "PoseItem"), B=g.get("FluteHandIndex")))
    _local(g, "ItemMove", pp.BP.get_struct_type(u.Transform.static_struct()), g.op("MakeTransform", Scale="1,1,1"))
    # #3379: the flute's transform is read only on the flute branch (a pure SelectTransform evaluates both inputs, so it
    # read FluteHeld's transform with no flute in the hand: "Accessed None" on every pose of an ordinary carry item)
    other = g.branch(on_flute)
    now = g.op("MakeRelativeTransform", A=g.pure("Actor:GetTransform", target=g.get("FluteHeld")), RelativeTo=_get(g, "CamT"))
    _set_local_v(g, "ItemMove", g.op("ComposeTransforms", A=g.op("InvertTransform", T=g.get("FluteRest")), B=now))
    join = g.at(g.g.add_branch_node())
    pp.feed(join, "Condition", True)
    pp.link(other, pp.inp(join, "execute"))
    pp.link(g.exec, pp.inp(join, "execute"))
    g = g.fork(pp.out(join, "then"), g.y)

    def posed(index):
        return g.op("ComposeTransforms", A=g.item(g.get("HandPartTransforms"), index), B=_get(g, "ItemMove"))
    rh = g.item(g.get("HandParts"), 0)
    rc = g.item(g.get("HandParts"), 1)
    ra = g.item(g.get("HandParts"), 2)
    g.run("StaticMeshComponent:SetStaticMesh", target=rh, NewMesh=g.item(g.get("HandPartMeshes"), base3))
    g.run("PrimitiveComponent:SetMaterial", target=rh, ElementIndex=0, Material=g.get("SkinMID"))
    g.run("SceneComponent:K2_SetRelativeTransform", target=rh,
          NewTransform=posed(_get(g, "Base3")), bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetVisibility", target=rh, bNewVisibility=True, bPropagateToChildren=False)

    g.run("StaticMeshComponent:SetStaticMesh", target=rc, NewMesh=g.item(g.get("HandPartMeshes"), g.op("Add_IntInt", A=_get(g, "Base3"), B=1)))
    g.run("PrimitiveComponent:SetMaterial", target=rc, ElementIndex=0, Material=g.get("SleeveMID"))
    g.run("SceneComponent:K2_SetRelativeTransform", target=rc,
          NewTransform=posed(g.op("Add_IntInt", A=_get(g, "Base3"), B=1)), bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetVisibility", target=rc, bNewVisibility=g.get("LookSleeved"), bPropagateToChildren=False)

    # Arm mesh & material already set by RefreshAccessories() (sleeved vs bare); update transform & visibility
    g.run("SceneComponent:K2_SetRelativeTransform", target=ra,
          NewTransform=posed(g.op("Add_IntInt", A=_get(g, "Base3"), B=2)), bSweep=False, bTeleport=True)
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

    # Priority 4b (#3233): the Spider-Man suit's arms (src/hand.js suitArms): climbing, the web shot, swinging
    suit = g.run(me + ":SuitArms", Delta=p["Delta"], CamT=_get(g, "CamT"), CamLoc=_get(g, "CamLoc"))
    not_suit = g.branch(pp.out(suit, "Active"))
    g.set("ReachT", 1.0)
    g.set("ActiveHandMode", 7)
    g.ret()
    g = g.fork(not_suit, 2000)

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


def hug_grip(bp):
    """HugGrip(At) -> To: a grip on the thing in both arms (in the view, as it rests there) where the thing is now: pulled in and
    squashed by a hug (src/hand.js reads the grips through the model; build_pingping.py Squash)."""
    g, p = pp.function(bp, "HugGrip", [("At", pp.VEC)], [("To", pp.VEC)], pure=True)
    now = g.pure("SceneComponent:GetRelativeTransform", target=g.pure("Actor:K2_GetRootComponent", target=g.get("HeldActor")))
    g.ret(To=g.op("TransformLocation", T=now, Location=g.op("InverseTransformLocation", T=g.get("HugRest"), Location=p["At"])))


def _suit_arms(bp, me, K, low_s):
    """SuitArms(Delta, CamT, CamLoc) -> Active (#3233): src/hand.js Hand.suitArms with spidersuit.js feedHand's climb speed,
    in Unreal camera space (cm; tests/hand-contract.test.mjs ueSuit is the same algorithm, checked against the live web
    hand). Poses both arms and returns True while the suit does something with them."""
    S = K["suit"]
    # SuitNearClip(On): the near clip plane follows the arms' scale (constants.suit.nearClipCm), only when it changes
    g, p = pp.function(bp, "SuitNearClip", [("On", pp.BOOL)])
    g.branch(g.op("NotEqual_BoolBool", A=p["On"], B=g.get("SuitNearOn")))
    g.set("SuitNearOn", p["On"])
    off = g.branch(p["On"])
    g.run("KismetSystemLibrary:ExecuteConsoleCommand", Command=f"r.SetNearClipPlane {float(S['nearClipCm']) * float(S['near']):g}")
    g.fork(off, 300).run("KismetSystemLibrary:ExecuteConsoleCommand", Command=f"r.SetNearClipPlane {float(S['nearClipCm']):g}")

    transform = pp.BP.get_struct_type(u.Transform.static_struct())
    g, p = pp.function(bp, "SuitArms", [("Delta", pp.REAL), ("CamT", transform), ("CamLoc", pp.VEC)], [("Active", pp.BOOL)])
    dt = p["Delta"]
    # a new shot (BP_LundenSpiderSuit's Shots moved on) = Hand.webShot: the web pose for webHold s
    shot = g.op("BooleanAND", A=g.get("SuitOn"), B=g.op("NotEqual_IntInt", A=g.get("SuitShots"), B=g.get("SuitShotsSeen")))
    g.set("SuitWebT", g.op("SelectFloat", A=float(S["webHold"]), B=g.get("SuitWebT"), bPickA=shot))
    g.set("SuitShotsSeen", g.get("SuitShots"))
    # feedHand: the climb's speed up and sideways along the façade (right of facing it = (ny, -nx)), m/s
    moved = _local(g, "Moved", pp.VEC, g.op("Subtract_VectorVector", A=p["CamLoc"], B=g.get("SuitLastEye")))
    fed = _local(g, "Fed", pp.BOOL, g.op("BooleanAND", A=g.op("BooleanAND", A=g.get("SuitOn"), B=g.get("SuitClimb")),
                                         B=g.op("BooleanAND", A=g.get("SuitHasLast"), B=g.op("Greater_DoubleDouble", A=dt, B=0.0))))
    per = _local(g, "Per", pp.REAL, g.op("Divide_DoubleDouble", A=1.0, B=g.op("Multiply_DoubleDouble", A=g.op("FMax", A=dt, B=1e-4), B=100.0)))
    mx, my, mz = _split(g, moved)
    nx, ny, _ = _split(g, g.get("SuitWallN"))
    along = g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=mx, B=ny),
                 B=g.op("Multiply_DoubleDouble", A=my, B=g.op("Multiply_DoubleDouble", A=nx, B=-1.0)))
    up = _local(g, "Up", pp.REAL, g.op("SelectFloat", A=g.op("Multiply_DoubleDouble", A=mz, B=per), B=0.0, bPickA=fed))
    side = _local(g, "Side", pp.REAL, g.op("SelectFloat", A=g.op("Multiply_DoubleDouble", A=along, B=_get(g, "Per")), B=0.0, bPickA=_get(g, "Fed")))
    g.set("SuitLastEye", p["CamLoc"])
    g.set("SuitHasLast", True)
    # off: nothing (and the timers back to rest)
    off = g.branch(g.get("SuitOn"))
    o = g.fork(off, 300)
    o.set("SuitWebT", 0.0)
    o.set("SuitMix", 0.0)
    o.run(me + ":SuitNearClip", On=False)
    o.ret(Active=False)
    web_on = _local(g, "WebOn", pp.BOOL, g.op("Greater_DoubleDouble", A=g.get("SuitWebT"), B=0.0))
    g.set("SuitWebT", g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=g.get("SuitWebT"), B=dt)))
    swing, climb = g.get("SuitSwing"), g.get("SuitClimb")
    want = _local(g, "Want", pp.BOOL, g.op("BooleanOR", A=_get(g, "WebOn"), B=g.op("BooleanOR", A=swing, B=climb)))
    slow = g.op("BooleanAND", A=g.op("Not_PreBool", A=_get(g, "WebOn")), B=g.op("Not_PreBool", A=g.get("SuitSwing")))
    rate = g.op("SelectFloat", A=float(S["climbFade"]), B=float(S["webEase"]), bPickA=slow)
    step = g.op("Divide_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.op("SelectFloat", A=1.0, B=-1.0, bPickA=_get(g, "Want")), B=dt), B=rate)
    g.set("SuitMix", g.op("FClamp", Value=g.op("Add_DoubleDouble", A=g.get("SuitMix"), B=step), Min=0.0, Max=1.0))
    gone = g.branch(g.op("BooleanOR", A=_get(g, "Want"), B=g.op("Greater_DoubleDouble", A=g.get("SuitMix"), B=0.0)))
    done = g.fork(gone, g.y + 300)
    done.run(me + ":SuitNearClip", On=False)
    done.ret(Active=False)
    mix = g.get("SuitMix")
    k = _local(g, "K", pp.REAL, g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=mix, B=g.get("SuitMix")),
                                     B=g.op("Subtract_DoubleDouble", A=3.0, B=g.op("Multiply_DoubleDouble", A=2.0, B=g.get("SuitMix")))))
    # the climb's rhythm: one cycle per climbStride m along the way you move (the hands alternate)
    speed = _local(g, "Speed", pp.REAL, g.op("Sqrt", A=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=_get(g, "Up"), B=_get(g, "Up")),
                                                             B=g.op("Multiply_DoubleDouble", A=_get(g, "Side"), B=_get(g, "Side")))))
    moving = _local(g, "Moving", pp.BOOL, g.op("BooleanAND", A=g.get("SuitClimb"), B=g.op("Greater_DoubleDouble", A=_get(g, "Speed"), B=0.05)))
    inv = g.op("Divide_DoubleDouble", A=1.0, B=g.op("FMax", A=_get(g, "Speed"), B=1e-4))
    g.set("SuitDir", g.op("SelectVector", A=g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=_get(g, "Side"), B=inv),
                                                  Y=g.op("Multiply_DoubleDouble", A=_get(g, "Up"), B=inv), Z=0.0),
                          B=g.get("SuitDir"), bPickA=_get(g, "Moving")))
    turn = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=_get(g, "Speed"), B=2 * math.pi / float(S["climbStride"])), B=dt)
    g.set("SuitPhase", g.op("Add_DoubleDouble", A=g.get("SuitPhase"), B=g.op("SelectFloat", A=turn, B=0.0, bPickA=_get(g, "Moving"))))
    aim = g.op("SelectFloat", A=g.op("FMin", A=1.0, B=g.op("Divide_DoubleDouble", A=_get(g, "Speed"), B=0.8)), B=0.0, bPickA=g.get("SuitClimb"))
    g.set("SuitAmp", g.op("Add_DoubleDouble", A=g.get("SuitAmp"), B=g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=aim, B=g.get("SuitAmp")),
                                                                            B=g.op("FMin", A=1.0, B=g.op("Multiply_DoubleDouble", A=dt, B=10.0)))))

    def hold(phase, mirror):
        """A hand on the wall at `phase` (the left one in its mirrored frame): (at, mesh index) - loose along the way,
        gripping on the pull."""
        sn, cs = g.op("Sin", A=phase), g.op("Cos", A=phase)
        a = g.op("Multiply_DoubleDouble", A=g.get("SuitAmp"), B=float(S["climbReachCm"]))
        dx, dy, _ = _split(g, g.get("SuitDir"))
        along_y = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=dx, B=a), B=g.op("Multiply_DoubleDouble", A=sn, B=-1.0 if mirror else 1.0))
        along_z = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=dy, B=a), B=sn)
        push = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.get("SuitAmp"), B=float(S["climbPushCm"])), B=g.op("FMax", A=0.0, B=cs))
        at = g.op("MakeVector", X=g.op("Subtract_DoubleDouble", A=float(S["climbAt"][0]), B=push),
                  Y=g.op("Add_DoubleDouble", A=float(S["climbAt"][1]), B=along_y), Z=g.op("Add_DoubleDouble", A=float(S["climbAt"][2]), B=along_z))
        grip = g.op("Subtract_DoubleDouble", A=1.0, B=g.op("Multiply_DoubleDouble", A=g.get("SuitAmp"),
                                                          B=g.op("Add_DoubleDouble", A=0.5, B=g.op("Multiply_DoubleDouble", A=0.5, B=cs))))
        # the morph blend in steps: spread (1 - grip) * 0.8 past the reach's threshold opens it, else the nearer curl
        open_at = 1 - float(K["spreadThreshold"]) / 0.8
        pose = g.op("SelectInt", A=POSE_SPREAD, B=g.op("SelectInt", A=POSE_HALF, B=POSE_FIST, bPickA=g.op("Less_DoubleDouble", A=grip, B=0.725)),
                    bPickA=g.op("Less_DoubleDouble", A=grip, B=open_at))
        return at, pose

    arms = _local(g, "Arms", pp.BOOL, g.op("BooleanOR", A=_get(g, "WebOn"), B=g.get("SuitSwing")))
    # the web hand: towards the anchor on a strand (within a comfortable pose), else at the palm spot with a small recoil
    toward = _local(g, "Toward", pp.VEC, g.op("Normal", A=g.op("InverseTransformLocation", T=p["CamT"], Location=g.get("SuitAnchor"))))
    swing_r = g.op("Add_VectorVector", A=_vec_str(S["swingAt"]), B=_vmul(g, _get(g, "Toward"), float(S["swingFollowCm"])))
    kick = g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=1.0, B=g.op("Divide_DoubleDouble", A=g.op(
        "Subtract_DoubleDouble", A=float(S["webHold"]), B=g.get("SuitWebT")), B=0.12)))
    web_r = g.op("Add_VectorVector", A=_vec_str(S["webAt"]), B=g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=kick, B=-float(S["webKickCm"])),
                                                                     Y=0.0, Z=g.op("Multiply_DoubleDouble", A=kick, B=0.5 * float(S["webKickCm"]))))
    hold_r, pose_r = hold(g.get("SuitPhase"), False)
    hold_l, pose_l = hold(g.op("Add_DoubleDouble", A=g.get("SuitPhase"), B=math.pi), True)
    right_at = _local(g, "RightAt", pp.VEC, g.op("SelectVector", A=g.op("SelectVector", A=swing_r, B=web_r, bPickA=g.get("SuitSwing")),
                                                 B=hold_r, bPickA=_get(g, "Arms")))
    right_mode = _local(g, "RightMode", pp.INT, g.op("SelectInt", A=g.op("SelectInt", A=3, B=5, bPickA=g.get("SuitSwing")), B=4, bPickA=_get(g, "Arms")))
    right_pose = _local(g, "RightPose", pp.INT, g.op("SelectInt", A=POSE_WEB, B=pose_r, bPickA=_get(g, "Arms")))
    # the other hand: open beside it on a strand (its own side, lower, softly curled), on the wall while climbing
    tx, ty, tz = _split(g, _get(g, "Toward"))
    swing_l = g.op("Add_VectorVector", A=_vec_str(S["swingLeftAt"]),
                   B=_vmul(g, g.op("MakeVector", X=tx, Y=g.op("Multiply_DoubleDouble", A=ty, B=-1.0), Z=tz), float(S["swingLeftFollowCm"])))
    left_m = g.op("SelectVector", A=swing_l, B=hold_l, bPickA=g.get("SuitSwing"))
    lx, ly, lz = _split(g, left_m)
    left_at = _local(g, "LeftAt", pp.VEC, g.op("MakeVector", X=lx, Y=g.op("Multiply_DoubleDouble", A=ly, B=-1.0), Z=lz))  # (camera space)
    left_mode = _local(g, "LeftMode", pp.INT, g.op("SelectInt", A=3, B=4, bPickA=g.get("SuitSwing")))
    left_pose = _local(g, "LeftPose", pp.INT, g.op("SelectInt", A=POSE_PET, B=pose_l, bPickA=g.get("SuitSwing")))
    left_shown = _local(g, "LeftShown", pp.BOOL, g.op("BooleanOR", A=g.op("BooleanOR", A=g.get("SuitSwing"), B=g.get("SuitClimb")),
                                                       B=g.op("Not_PreBool", A=_get(g, "WebOn"))))
    # on a wall or a strand the eyes are closer to the façade than the hands' reach: drawn nearer (the web: depthTest off)
    near = _local(g, "Near", pp.BOOL, g.op("BooleanOR", A=g.get("SuitClimb"), B=g.get("SuitSwing")))
    g.set("HandNear", g.op("SelectFloat", A=float(S["near"]), B=1.0, bPickA=near))
    g.run(me + ":SuitNearClip", On=_get(g, "Near"))
    low_left = g.op("MakeVector", X=float(K["low"][0]), Y=-float(K["low"][1]), Z=float(K["low"][2]))
    g.run(me + ":PoseSide", At=g.op("VLerp", A=low_s, B=right_at, Alpha=_get(g, "K")), Mode=right_mode, Mirrored=False,
          HandMesh=g.item(g.get("HandPoseMeshes"), right_pose), RingPoseIdx=_get(g, "RightPose"))
    hide = g.branch(left_shown)
    g.run(me + ":PoseSide", At=g.op("VLerp", A=low_left, B=left_at, Alpha=_get(g, "K")), Mode=left_mode, Mirrored=True,
          HandMesh=g.item(g.get("HandPoseMeshes"), left_pose), RingPoseIdx=_get(g, "LeftPose"))
    g.ret(Active=True)
    h = g.fork(hide, g.y + 300)
    h.run(me + ":HideSide", Mirrored=True)
    h.ret(Active=True)
