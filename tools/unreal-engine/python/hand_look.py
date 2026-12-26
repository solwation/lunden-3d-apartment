"""#2823: avatar look (skin tone, skin glow, sleeve colour, long/short sleeves, ring, metal, bracelet, watch) and wet
state (darkened glossy skin + glistening water drops) on BPC_LundenHand, matching src/hand.js handLook / setWet.

Called by hand_arm.py when building BPC_LundenHand. Reads BFL_LundenSave.GetLookCode() in SyncLook() each frame (cheap
string check) and exposes ApplyLook(Code) and SetWet(K) for direct updates and tests.
"""
import unreal as u

import player_parts as pp
import river_material

SAVE_LIB = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
PART = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
MESH = pp.BP.get_object_reference_type(u.StaticMesh.static_class())
MATERIAL_REF = pp.BP.get_object_reference_type(u.MaterialInterface.static_class())
MID = pp.BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class())
COLOR = pp.BP.get_struct_type(u.LinearColor.static_struct())
S = "KismetStringLibrary:"

VARIABLES = {
    "SkinMaterial": MATERIAL_REF, "SleeveMaterial": MATERIAL_REF, "MetalMaterial": MATERIAL_REF,
    "SkinMID": MID, "SleeveMID": MID, "MetalMID": MID,
    "AppliedLookCode": pp.STRING, "LastSavedLookCode": pp.STRING,
    "LookSkinIndex": pp.INT, "LookTopIndex": pp.INT, "LookSleeved": pp.BOOL,
    "LookRing": pp.INT, "LookMetal": pp.INT, "LookBracelet": pp.INT, "LookWatch": pp.INT,
    "HandWet": pp.REAL,
    "SkinPalette": pp.array(COLOR), "SkinGlowPalette": pp.array(COLOR),
    "TopPalette": pp.array(COLOR), "MetalPalette": pp.array(COLOR),
    "DefaultSkinColor": COLOR, "DefaultSkinGlow": COLOR, "DefaultSleeveColor": COLOR,
    "SleevedArmMesh": MESH, "BareArmMesh": MESH, "DropsMesh": MESH,
    "RingMeshes": pp.array(MESH), "BraceletMeshes": pp.array(MESH), "WatchMeshes": pp.array(MESH),
    "RightDrops": PART, "LeftDrops": PART,
    "RightRing": PART, "LeftRing": PART,
    "RightBracelet": PART, "LeftBracelet": PART,
    "RightWatch": PART, "LeftWatch": PART,
    "HandExtraParts": pp.array(PART),
    # #3233: the Spider-Man suit on (BP_LundenSpiderSuit FeedHand): red gloves, blue sleeves (hand.js suitHands)
    "SuitOn": pp.BOOL, "SuitLooked": pp.BOOL, "SuitRed": COLOR, "SuitBlue": COLOR,
}

FUNCTIONS = ("InitLookMaterials", "ParseTagInt", "RefreshAccessories", "SuitLook", "ApplyLook", "SyncLook", "SetWet")


def linear_from_list(rgb):
    return u.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0)


def _local(g, name, kind, source):
    if not g.g.add_local_variable(name, kind, ""):
        raise RuntimeError("Could not add local " + name)
    setter = g.at(g.g.add_set_local_variable_node(name))
    g.step(setter)
    pp.feed(setter, name, source)
    return pp.out(g.at(g.g.add_get_local_variable_node(name)), name)


def _set_local(g, name, source):
    setter = g.at(g.g.add_set_local_variable_node(name))
    g.step(setter)
    pp.feed(setter, name, source)


def _get_local(g, name):
    return pp.out(g.at(g.g.add_get_local_variable_node(name)), name)


def defaults(d, contract, materials, meshes):
    """Populate palette tables, default colours and accessory meshes from hand-contract.json."""
    gain = river_material.display_gain()
    cols = contract["colours"]
    defs = cols["defaults"]
    pal = cols["palettes"]
    glow_base = defs["skinGlowLinear"]

    def glow_color(scale):
        return u.LinearColor(glow_base[0] * scale * gain, glow_base[1] * scale * gain, glow_base[2] * scale * gain, 1.0)

    values = {
        "SkinMaterial": materials["skin"],
        "SleeveMaterial": materials["sleeve"],
        "MetalMaterial": materials["metal"],
        "AppliedLookCode": "__unset__",
        "LastSavedLookCode": "__unset__",
        "LookSkinIndex": -1,
        "LookTopIndex": -1,
        "LookSleeved": True,
        "LookRing": 0,
        "LookMetal": 0,
        "LookBracelet": 0,
        "LookWatch": 0,
        "HandWet": 0.0,
        "DefaultSkinColor": linear_from_list(defs["skinLinear"]),
        "DefaultSkinGlow": glow_color(1.0),
        "DefaultSleeveColor": linear_from_list(defs["sleeveLinear"]),
        "SkinPalette": [linear_from_list(s["linear"]) for s in pal["skin"]],
        "SkinGlowPalette": [glow_color(s["glowScale"]) for s in pal["skin"]],
        "TopPalette": [linear_from_list(t["linear"]) for t in pal["top"]],
        "MetalPalette": [linear_from_list(m["linear"]) for m in pal["metal"]],
        "SleevedArmMesh": meshes["arm"],
        "BareArmMesh": meshes["bareArm"],
        "DropsMesh": meshes["drops"],
        "RingMeshes": [meshes[f"ring_{k}"] for k in range(5)],
        "BraceletMeshes": [meshes[f"bracelet_{m}"] for m in (1, 2, 3)],
        "WatchMeshes": [meshes[f"watch_{m}"] for m in (1, 2, 3)],
        "SuitOn": False, "SuitLooked": False,
        "SuitRed": linear_from_list(cols["suit"]["red"]["linear"]),
        "SuitBlue": linear_from_list(cols["suit"]["blue"]["linear"]),
    }
    for name, val in values.items():
        d.set_editor_property(name, val)


def build(bp, me):
    """Build InitLookMaterials, ParseTagInt, RefreshAccessories, ApplyLook, SyncLook and SetWet on BPC_LundenHand."""
    # 1. InitLookMaterials(): create SkinMID, SleeveMID, MetalMID once when MakeHand runs
    g, _ = pp.function(bp, "InitLookMaterials")
    done = g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("SkinMID"))))
    for mid_var, mat_var in (("SkinMID", "SkinMaterial"), ("SleeveMID", "SleeveMaterial"), ("MetalMID", "MetalMaterial")):
        g.set(mid_var, g.pure("KismetMaterialLibrary:CreateDynamicMaterialInstance", Parent=g.get(mat_var)))
    g.fork(done, 300).ret()

    # 2. ParseTagInt(Ext, Tag, Fallback) -> Value: read 1-3 decimal digits right after single-letter Tag in Ext
    g, p = pp.function(bp, "ParseTagInt",
                       [("Ext", pp.STRING), ("Tag", pp.STRING), ("Fallback", pp.INT)],
                       [("Value", pp.INT)])
    idx = _local(g, "Idx", pp.INT, g.pure(S + "FindSubstring", SearchIn=p["Ext"], Substring=p["Tag"],
                                          bUseCase=True, bSearchFromEnd=False, StartPosition=0))
    missing = g.branch(g.op("GreaterEqual_IntInt", A=idx, B=0))
    g.fork(missing, 450).ret(Value=p["Fallback"])
    _local(g, "Acc", pp.INT, 0)
    _local(g, "Seen", pp.BOOL, False)
    _local(g, "Stop", pp.BOOL, False)
    k, finished = g.count(0, 2)
    g.branch(g.op("Not_PreBool", A=_get_local(g, "Stop")))
    ch = _local(g, "Ch", pp.STRING, g.pure(S + "GetSubstring", SourceString=p["Ext"],
                StartIndex=g.op("Add_IntInt", A=g.op("Add_IntInt", A=_get_local(g, "Idx"), B=1), B=k), Length=1))
    d = _local(g, "Digit", pp.INT, g.pure(S + "FindSubstring", SearchIn="0123456789", Substring=_get_local(g, "Ch"),
                                          bUseCase=True, bSearchFromEnd=False, StartPosition=0))
    # UE5 FindSubstring("0123456789", "") returns 0, so require Len(Ch) == 1 before accepting Digit >= 0.
    not_digit = g.branch(g.op("BooleanAND",
                              A=g.op("EqualEqual_IntInt", A=g.pure(S + "Len", S=_get_local(g, "Ch")), B=1),
                              B=g.op("GreaterEqual_IntInt", A=d, B=0)))
    _set_local(g, "Acc", g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=_get_local(g, "Acc"), B=10), B=_get_local(g, "Digit")))
    _set_local(g, "Seen", True)
    _set_local(g.fork(not_digit, 650), "Stop", True)
    tail = g.fork(finished, 850)
    tail.ret(Value=tail.op("SelectInt", A=_get_local(tail, "Acc"), B=p["Fallback"], bPickA=_get_local(tail, "Seen")))

    # 3. RefreshAccessories(): assign arm mesh/material (sleeved vs bare) and ring/bracelet/watch meshes + MIDs
    g, _ = pp.function(bp, "RefreshAccessories")
    g.branch(g.op("GreaterEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("HandParts")), B=3))
    g.branch(g.op("GreaterEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("HandLeftParts")), B=3))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("SkinMID")))
    # Right & left hand (skin), cuff (sleeve), arm (sleeved or bare)
    for arr in ("HandParts", "HandLeftParts"):
        parts = g.get(arr)
        g.run("PrimitiveComponent:SetMaterial", target=g.item(parts, 0), ElementIndex=0, Material=g.get("SkinMID"))
        g.run("PrimitiveComponent:SetMaterial", target=g.item(parts, 1), ElementIndex=0, Material=g.get("SleeveMID"))
        arm = g.item(parts, 2)
        long_arm = g.branch(g.get("LookSleeved"))
        g.run("StaticMeshComponent:SetStaticMesh", target=arm, NewMesh=g.get("SleevedArmMesh"))
        g.run("PrimitiveComponent:SetMaterial", target=arm, ElementIndex=0, Material=g.get("SleeveMID"))
        bare = g.fork(long_arm, g.y + 240)
        bare.run("StaticMeshComponent:SetStaticMesh", target=bare.item(bare.get(arr), 2), NewMesh=bare.get("BareArmMesh"))
        bare.run("PrimitiveComponent:SetMaterial", target=bare.item(bare.get(arr), 2), ElementIndex=0, Material=bare.get("SkinMID"))
        merge = g.at(g.g.add_branch_node())
        pp.feed(merge, "Condition", True)
        g.step(merge, exec_out="then")
        pp.link(bare.exec, pp.inp(merge, "execute"))
    # Ring: 1-5 left (k = ring - 1), 6-10 right (k = ring - 6)
    has_r = g.branch(g.op("GreaterEqual_IntInt", A=g.get("LookRing"), B=6))
    rk = g.op("Clamp", Value=g.op("Subtract_IntInt", A=g.get("LookRing"), B=6), Min=0, Max=4)
    g.run("StaticMeshComponent:SetStaticMesh", target=g.get("RightRing"), NewMesh=g.item(g.get("RingMeshes"), rk))
    g.run("PrimitiveComponent:SetMaterial", target=g.get("RightRing"), ElementIndex=0, Material=g.get("MetalMID"))
    merge_rr = g.at(g.g.add_branch_node())
    pp.feed(merge_rr, "Condition", True)
    g.step(merge_rr, exec_out="then")
    pp.link(has_r, pp.inp(merge_rr, "execute"))

    has_l = g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("LookRing"), B=1),
                          B=g.op("LessEqual_IntInt", A=g.get("LookRing"), B=5)))
    lk = g.op("Clamp", Value=g.op("Subtract_IntInt", A=g.get("LookRing"), B=1), Min=0, Max=4)
    g.run("StaticMeshComponent:SetStaticMesh", target=g.get("LeftRing"), NewMesh=g.item(g.get("RingMeshes"), lk))
    g.run("PrimitiveComponent:SetMaterial", target=g.get("LeftRing"), ElementIndex=0, Material=g.get("MetalMID"))
    merge_lr = g.at(g.g.add_branch_node())
    pp.feed(merge_lr, "Condition", True)
    g.step(merge_lr, exec_out="then")
    pp.link(has_l, pp.inp(merge_lr, "execute"))

    # Bracelet: 1-3 left, 4-6 right
    for comp_name, cond, offset in (
        ("RightBracelet", g.op("GreaterEqual_IntInt", A=g.get("LookBracelet"), B=4), 4),
        ("LeftBracelet", g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("LookBracelet"), B=1),
                              B=g.op("LessEqual_IntInt", A=g.get("LookBracelet"), B=3)), 1),
    ):
        no_b = g.branch(cond)
        idx_b = g.op("Clamp", Value=g.op("Subtract_IntInt", A=g.get("LookBracelet"), B=offset), Min=0, Max=2)
        g.run("StaticMeshComponent:SetStaticMesh", target=g.get(comp_name), NewMesh=g.item(g.get("BraceletMeshes"), idx_b))
        g.run("PrimitiveComponent:SetMaterial", target=g.get(comp_name), ElementIndex=0, Material=g.get("MetalMID"))
        m_b = g.at(g.g.add_branch_node())
        pp.feed(m_b, "Condition", True)
        g.step(m_b, exec_out="then")
        pp.link(no_b, pp.inp(m_b, "execute"))

    # Watch: 1-3 left, 4-6 right (slot 0 = strap, slot 1 = metal case -> MetalMID, slot 2 = dial/face)
    for comp_name, cond, offset in (
        ("RightWatch", g.op("GreaterEqual_IntInt", A=g.get("LookWatch"), B=4), 4),
        ("LeftWatch", g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("LookWatch"), B=1),
                           B=g.op("LessEqual_IntInt", A=g.get("LookWatch"), B=3)), 1),
    ):
        no_w = g.branch(cond)
        idx_w = g.op("Clamp", Value=g.op("Subtract_IntInt", A=g.get("LookWatch"), B=offset), Min=0, Max=2)
        g.run("StaticMeshComponent:SetStaticMesh", target=g.get(comp_name), NewMesh=g.item(g.get("WatchMeshes"), idx_w))
        g.run("PrimitiveComponent:SetMaterial", target=g.get(comp_name), ElementIndex=1, Material=g.get("MetalMID"))
        m_w = g.at(g.g.add_branch_node())
        pp.feed(m_w, "Condition", True)
        g.step(m_w, exec_out="then")
        pp.link(no_w, pp.inp(m_w, "execute"))

    # 3b. SuitLook() (#3233, hand.js suitHands): with the suit on, uniform red gloves without the glow, blue long
    # sleeves and no ring, bracelet or watch (handLook's own values come back when it is off: ApplyLook runs again)
    g, _ = pp.function(bp, "SuitLook")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("SkinMID")))
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=g.get("SkinMID"), ParameterName="Glove",
          Value=g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.get("SuitOn")))
    g.branch(g.get("SuitOn"))
    for name, value in (("LookSleeved", True), ("LookRing", 0), ("LookBracelet", 0), ("LookWatch", 0)):
        g.set(name, value)
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.get("SkinMID"), ParameterName="SkinColor", Value=g.get("SuitRed"))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.get("SkinMID"), ParameterName="SkinGlow",
          Value=g.op("MakeColor", R=0.0, G=0.0, B=0.0, A=1.0))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.get("SleeveMID"), ParameterName="SleeveColor", Value=g.get("SuitBlue"))

    # 4. ApplyLook(Code): parse look code (src/config.js + avatar-looks.json) and update MIDs + accessories
    g, p = pp.function(bp, "ApplyLook", [("Code", pp.STRING)])
    g.run(me + ":InitLookMaterials")
    g.set("AppliedLookCode", p["Code"])
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("SkinMID")))
    short_code = g.branch(g.op("GreaterEqual_IntInt", A=g.pure(S + "Len", S=p["Code"]), B=7))

    # Valid code: find first non-digit index to split digits vs extension tags
    code_len = _local(g, "CodeLen", pp.INT, g.pure(S + "Len", S=p["Code"]))
    _local(g, "SplitIdx", pp.INT, code_len)
    _local(g, "FoundSplit", pp.BOOL, False)
    i, split_done = g.count(0, g.op("Subtract_IntInt", A=_get_local(g, "CodeLen"), B=1))
    g.branch(g.op("Not_PreBool", A=_get_local(g, "FoundSplit")))
    ch = g.pure(S + "GetSubstring", SourceString=p["Code"], StartIndex=i, Length=1)
    is_dig = g.op("GreaterEqual_IntInt", A=g.pure(S + "FindSubstring", SearchIn="0123456789", Substring=ch,
                                                  bUseCase=True, bSearchFromEnd=False, StartPosition=0), B=0)
    g.branch(g.op("Not_PreBool", A=is_dig))
    _set_local(g, "SplitIdx", i)
    _set_local(g, "FoundSplit", True)

    t = g.fork(split_done, 520)
    ext = _local(t, "Ext", pp.STRING, t.pure(S + "GetSubstring", SourceString=p["Code"], StartIndex=_get_local(t, "SplitIdx"),
                                             Length=t.op("Subtract_IntInt", A=_get_local(t, "CodeLen"), B=_get_local(t, "SplitIdx"))))
    skin_d = _local(t, "SkinD", pp.INT, t.pure(S + "Conv_StringToInt", InString=t.pure(S + "GetSubstring", SourceString=p["Code"], StartIndex=0, Length=1)))
    top_d = _local(t, "TopD", pp.INT, t.pure(S + "Conv_StringToInt", InString=t.pure(S + "GetSubstring", SourceString=p["Code"], StartIndex=1, Length=1)))
    slv_d = _local(t, "SlvD", pp.INT, t.pure(S + "Conv_StringToInt", InString=t.pure(S + "GetSubstring", SourceString=p["Code"], StartIndex=6, Length=1)))
    u_val = _local(t, "UVal", pp.INT, t.pure(me + ":ParseTagInt", result="Value", Ext=ext, Tag="u", Fallback=-1))
    u_has = t.op("GreaterEqual_IntInt", A=u_val, B=0)
    skin_ext = t.op("SelectInt", A=t.op("Divide_IntInt", A=_get_local(t, "UVal"), B=16), B=0, bPickA=u_has)
    u_top = t.op("SelectInt", A=t.op("Percent_IntInt", A=_get_local(t, "UVal"), B=16), B=-1, bPickA=u_has)
    skin_idx = _local(t, "SkinIdx", pp.INT, t.op("Clamp", Value=t.op("SelectInt", A=t.op("Add_IntInt", A=4, B=skin_ext), B=skin_d,
                                                                     bPickA=t.op("Greater_IntInt", A=skin_ext, B=0)), Min=0, Max=9))
    top_idx = _local(t, "TopIdx", pp.INT, t.op("Clamp", Value=t.op("SelectInt", A=u_top, B=top_d,
                                                                   bPickA=t.op("GreaterEqual_IntInt", A=u_top, B=0)), Min=0, Max=10))
    ring_v = _local(t, "RingV", pp.INT, t.op("Clamp", Value=t.pure(me + ":ParseTagInt", result="Value", Ext=_get_local(t, "Ext"), Tag="i", Fallback=0), Min=0, Max=10))
    z_v = _local(t, "ZV", pp.INT, t.pure(me + ":ParseTagInt", result="Value", Ext=_get_local(t, "Ext"), Tag="z", Fallback=0))
    metal_v = _local(t, "MetalV", pp.INT, t.op("Clamp", Value=t.op("Percent_IntInt", A=z_v, B=4), Min=0, Max=3))
    brac_v = _local(t, "BracV", pp.INT, t.op("Clamp", Value=t.op("Percent_IntInt", A=t.op("Divide_IntInt", A=_get_local(t, "ZV"), B=4), B=7), Min=0, Max=6))
    watch_v = _local(t, "WatchV", pp.INT, t.op("Clamp", Value=t.op("Divide_IntInt", A=_get_local(t, "ZV"), B=28), Min=0, Max=6))

    t.set("LookSkinIndex", skin_idx)
    t.set("LookTopIndex", top_idx)
    t.set("LookSleeved", t.op("Greater_IntInt", A=slv_d, B=0))
    t.set("LookRing", ring_v)
    t.set("LookMetal", metal_v)
    t.set("LookBracelet", brac_v)
    t.set("LookWatch", watch_v)
    t.run("MaterialInstanceDynamic:SetVectorParameterValue", target=t.get("SkinMID"), ParameterName="SkinColor",
          Value=t.item(t.get("SkinPalette"), _get_local(t, "SkinIdx")))
    t.run("MaterialInstanceDynamic:SetVectorParameterValue", target=t.get("SkinMID"), ParameterName="SkinGlow",
          Value=t.item(t.get("SkinGlowPalette"), _get_local(t, "SkinIdx")))
    t.run("MaterialInstanceDynamic:SetVectorParameterValue", target=t.get("SleeveMID"), ParameterName="SleeveColor",
          Value=t.item(t.get("TopPalette"), _get_local(t, "TopIdx")))
    t.run("MaterialInstanceDynamic:SetVectorParameterValue", target=t.get("MetalMID"), ParameterName="MetalColor",
          Value=t.item(t.get("MetalPalette"), _get_local(t, "MetalV")))
    t.run(me + ":SuitLook")
    t.run(me + ":RefreshAccessories")
    t.ret()

    # Empty / short code -> default HAND colours and long sleeves, no accessories
    fb = g.fork(short_code, 1050)
    fb.set("LookSkinIndex", -1)
    fb.set("LookTopIndex", -1)
    fb.set("LookSleeved", True)
    fb.set("LookRing", 0)
    fb.set("LookMetal", 0)
    fb.set("LookBracelet", 0)
    fb.set("LookWatch", 0)
    fb.run("MaterialInstanceDynamic:SetVectorParameterValue", target=fb.get("SkinMID"), ParameterName="SkinColor", Value=fb.get("DefaultSkinColor"))
    fb.run("MaterialInstanceDynamic:SetVectorParameterValue", target=fb.get("SkinMID"), ParameterName="SkinGlow", Value=fb.get("DefaultSkinGlow"))
    fb.run("MaterialInstanceDynamic:SetVectorParameterValue", target=fb.get("SleeveMID"), ParameterName="SleeveColor", Value=fb.get("DefaultSleeveColor"))
    fb.run("MaterialInstanceDynamic:SetVectorParameterValue", target=fb.get("MetalMID"), ParameterName="MetalColor", Value=fb.item(fb.get("MetalPalette"), 0))
    fb.run(me + ":SuitLook")
    fb.run(me + ":RefreshAccessories")
    fb.ret()

    # 5. SyncLook(): check BFL_LundenSave.GetLookCode() and re-apply only when the saved code changes
    g, _ = pp.function(bp, "SyncLook")
    # #3233: the suit put on or taken off applies the look again (with the suit's colours over it while it is on)
    same = g.branch(g.op("NotEqual_BoolBool", A=g.get("SuitOn"), B=g.get("SuitLooked")))
    g.set("SuitLooked", g.get("SuitOn"))
    g.set("LastSavedLookCode", "__suit__")
    joined = g.at(g.g.add_branch_node())
    pp.feed(joined, "Condition", True)
    g.step(joined, exec_out="then")
    pp.link(same, pp.inp(joined, "execute"))
    saved = _local(g, "SavedCode", pp.STRING, g.pure(SAVE_LIB + ":GetLookCode", result="LookCode"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=saved, B=g.get("LastSavedLookCode")))
    g.set("LastSavedLookCode", _get_local(g, "SavedCode"))
    g.run(me + ":ApplyLook", Code=_get_local(g, "SavedCode"))

    # 6. SetWet(K): update skin wetness (0..1) and water drop bead scale (0.4 + 0.6*K, visible above 0.02)
    g, p = pp.function(bp, "SetWet", [("K", pp.REAL)])
    k = _local(g, "ClampedK", pp.REAL, g.op("FClamp", Value=p["K"], Min=0.0, Max=1.0))
    g.set("HandWet", k)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("SkinMID")))
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=g.get("SkinMID"), ParameterName="Wet", Value=_get_local(g, "ClampedK"))
    s = _local(g, "DropScale", pp.REAL, g.op("Add_DoubleDouble", A=0.4, B=g.op("Multiply_DoubleDouble", A=0.6, B=_get_local(g, "ClampedK"))))
    vec_s = g.op("MakeVector", X=s, Y=s, Z=s)
    for drop_var in ("RightDrops", "LeftDrops"):
        skip = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get(drop_var)))
        g.run("SceneComponent:SetRelativeScale3D", target=g.get(drop_var), NewScale3D=vec_s)
        m_d = g.at(g.g.add_branch_node())
        pp.feed(m_d, "Condition", True)
        g.step(m_d, exec_out="then")
        pp.link(skip, pp.inp(m_d, "execute"))
