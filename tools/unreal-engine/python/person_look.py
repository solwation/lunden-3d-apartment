"""#3530: BPC_LundenLook wears Foundry's shared person (build_avatar_person.py's assets) for every look that it can show; the others keep the
earlier figure whole. The rules are avatar_person.py wear()'s, read from avatar-person.json and avatar-person-pieces.json: a look's values choose
boxes (PersonNeed*: one allowed value set per box and field), those choose pieces, and the pieces and the sliders give morph weights by name.
The meshes are soft references: a figure and its pieces load when somebody wears them.

build_avatar_looks.py build_component() calls install(); ApplyLook runs PersonPick and PersonDress before the earlier steps and PersonWear after
them, and TickFigure runs PersonFace after StepLife.
"""
import hashlib
from pathlib import Path

import unreal as u

import avatar_person

HERE = Path(__file__).resolve()
BP = u.BlueprintEditorLibrary
M, A, MAP, SYS = "KismetMathLibrary:", "KismetArrayLibrary:", "BlueprintMapLibrary:", "KismetSystemLibrary:"
SMC = "SkeletalMeshComponent:"
FOLDER = "/Game/Lunden/Generated/AvatarPerson"
FIGURES = ("man", "woman", "child")  # PersonFigure 0, 1, 2; -1 = the earlier figure
MID = 4  # of the sliders' 0 .. 8
EYE = 0.0144  # m, the earlier eye's radius: GazeX / GazeY over it is the angle (src/avatarhuman.js express)
STRIDE = 1.1611  # avatar-person-bake.mjs STRIDE: sin 0.75 + sin 0.5, how far apart the thighs point there
DROP_SPEED = 6.0  # 1/s, how fast a figure that sits down takes its lower seat (*guess*: with the sitting animation)
HAT, NOTHING = 4, 3  # indices of the materials a piece can wear: Mat, HairMat, the skin, the lenses (also on a piece without a second slot), the hat
SLOTS = {"M_LundenLook": 0, "M_LundenHair": 1, "M_LundenPersonSkin": 2, "M_LundenLookLens": 3}
FUNCTIONS = ("PersonPick", "PersonDress", "PersonWeights", "PersonColours", "PersonWear", "PersonFace")
MORE = ("extras", "portrait", "child")  # the fields after the axes of LookValues


def stamp_bytes():
    return b"".join(p.read_bytes().replace(b"\r\n", b"\n") for p in (HERE, Path(avatar_person.__file__), avatar_person.DATA, avatar_person.PIECES))


def spec():
    return hashlib.sha256(stamp_bytes()).hexdigest()


def ready():
    """The person's assets, which the component's defaults point at (they need the looks' skeleton and materials, so they come between)."""
    import build_avatar_looks  # (not the running script, which the editor runs outside sys.modules: the copy build_avatar_person.py imports)
    import build_avatar_person
    pieces = build_avatar_looks.PIECES
    build_avatar_person.main([])
    build_avatar_looks.PIECES = pieces


def soft(cls, listed=True):
    """The pin type of a (list of) soft reference(s), which BlueprintEditorLibrary has no maker for."""
    kind = BP.get_object_reference_type(cls)
    text = kind.export_text()
    if 'PinCategory="object"' not in text:
        raise RuntimeError("An object pin type reads " + text)
    if not kind.import_text(text.replace('PinCategory="object"', 'PinCategory="softobject"')):
        raise RuntimeError("Could not make a soft reference to " + cls.get_name())
    return BP.get_array_type(kind) if listed else kind


def member_types(L):
    name, obj = BP.get_basic_type_by_name("name"), BP.get_object_reference_type
    names, dynamic = BP.get_array_type(name), obj(u.MaterialInstanceDynamic)
    return {
        "PersonFigure": L.INT, "PersonWorn": L.INT, "PersonOff": L.BOOL, "PersonRise": L.REAL, "PersonDrop": L.REAL,
        "PersonFields": L.INTS, "PersonRuleOn": L.BOOLS, "PersonMorphs": BP.get_map_type(name, L.REAL), "PiecesUsed": L.INT,
        "PersonSkin": dynamic, "PersonEyes": dynamic, "PersonHat": dynamic, "PersonMats": BP.get_array_type(obj(u.MaterialInterface)),
        "PersonBeard": L.INT, "PersonSocks": L.BOOL,
        "PersonBodies": soft(u.SkeletalMesh), "PersonSkins": soft(u.MaterialInterface), "PersonPieces": soft(u.SkeletalMesh),
        "PersonBoxRule": L.INTS, "PersonNeedBox": L.INTS, "PersonNeedField": L.INTS, "PersonNeedMask": L.INTS, "PersonPow": L.INTS,
        "PersonPieceRule": L.INTS, "PersonPieceFigure": L.INTS, "PersonPieceFirst": L.INTS, "PersonPieceSecond": L.INTS, "PersonPieceBeard": L.INTS,
        "PersonPieceSocks": L.BOOLS, "PersonPieceMorphA": names, "PersonPieceMorphB": names,
        "PersonAxis": L.REALS, "PersonAxisLow": names, "PersonAxisHigh": names,
        "PersonCorner": names, "PersonCornerFigure": L.INTS, "PersonCornerA": names, "PersonCornerB": names,
        "PersonRiseBase": L.REALS, "PersonRiseFigure": L.INTS, "PersonRiseMorph": names, "PersonRiseBy": L.REALS,
        "PersonSkinTones": L.COLOURS, "PersonIris": L.COLOURS, "PersonHairs": L.COLOURS, "PersonLips": L.COLOURS, "PersonSockColours": L.COLOURS, "PersonBeards": L.COLOURS,
    }


def tables(parts, data, pieces):
    """Every rule as flat lists (the component's defaults, without Unreal's types; tests/person_look_test.py walks them as the graph does)."""
    fields = list(parts["axes"]) + list(parts["shown"]) + list(MORE)
    lacks = [r for r in pieces["lacks"] if r["any"]]
    over = [r["over"] for r in pieces["lacks"] if r.get("over")]
    if len(over) != 1:
        raise RuntimeError(f"one height no child passes, not {over}")
    rules = lacks + pieces["wears"]
    box_rule, need = [], []
    for i, rule in enumerate(rules):
        for box in rule["any"]:
            for field, values in box.items():
                if not all(0 <= v < 31 for v in values):
                    raise RuntimeError(f"{field} has values outside 0 .. 30: {values}")
                need.append((len(box_rule), fields.index(field), sum(1 << v for v in values)))
            box_rule.append(i)
    beards = list(pieces["beardPaint"])
    rows, at = [], {(r["kind"], r["name"]): i for i, r in enumerate(rules) if "kind" in r}
    for p in sorted(pieces["pieces"], key=lambda p: at[p["kind"], p["name"]]):  # in the rules' order, as wear()
        i = at[p["kind"], p["name"]]
        morphs, slots = list(rules[i].get("morphs", ())), [HAT if p["kind"] == "hat" and s == "M_LundenLook" else SLOTS["M_LundenPersonSkin" if s.startswith("M_LundenPersonSkin") else s] for s in p["slots"]]
        if len(morphs) > 2 or len(slots) > 2:
            raise RuntimeError(f"{p['mesh']} needs {morphs} and {slots}: two of each at most")
        rows.append({"mesh": p["mesh"], "rule": i, "figure": FIGURES.index(p["figure"]), "first": slots[0], "second": (slots + [NOTHING])[1],
                     "beard": beards.index(p["name"]) if p["kind"] == "beard" else 0, "socks": p["kind"] == "socks", "morphs": (morphs + ["None", "None"])[:2]})
    axis, corner, rise = [], [], []
    for f, name in enumerate(FIGURES):
        figure = data["figures"][name]
        if [a["field"] for a in figure["axes"]] != ["height", "bodyBuild", "years"]:
            raise RuntimeError("the person's axes changed")
        for k, a in enumerate(figure["axes"]):
            points = a["at"]
            axis += [((f, k, points[0]["v"], points[-1]["v"], low["v"], high["v"]), low["morph"] or "None", high["morph"] or "None") for low, high in zip(points, points[1:])]
        corner += [(f, c["name"], *c["of"]) for c in figure["corners"]]
        rise += [(f, m, by) for m, by in figure["rise"].items() if m != "base"]
    first = data["figures"]["man"]
    if any(data["figures"][f]["sliders"] != first["sliders"] or data["figures"][f]["noseForms"] != first["noseForms"] for f in FIGURES):
        raise RuntimeError("the figures have different sliders")
    return {"fields": fields, "rules": rules, "lacks": len(lacks), "over": over[0], "boxRule": box_rule, "need": need, "pieces": rows, "axis": axis, "corner": corner, "rise": rise,
            "riseBase": [data["figures"][f]["rise"]["base"] for f in FIGURES], "sliders": first["sliders"] + pieces["sliders"], "noseForms": first["noseForms"],
            "beards": list(pieces["beardPaint"].values()), "stubble": beards.index("stubble")}


def defaults(parts):
    data, pieces = avatar_person.load(), avatar_person.load(avatar_person.PIECES)
    t, paint, palette = tables(parts, data, pieces), pieces["makeup"], data["palette"]
    load = lambda name: u.EditorAssetLibrary.load_asset(FOLDER + "/" + name)  # noqa: E731
    colours = lambda rows: [u.LinearColor(*(list(c) + [1.0])[:4]) for c in rows]  # noqa: E731
    col = lambda rows, i: [r[i] for r in rows]  # noqa: E731
    of = lambda key: [p[key] for p in t["pieces"]]  # noqa: E731
    return {
        "PersonFigure": -1, "PersonWorn": -1,
        "PersonBodies": [load(data["figures"][f]["meshes"]["body"]["name"]) for f in FIGURES], "PersonSkins": [load("MI_LundenPersonSkin_" + f) for f in FIGURES],
        "PersonPieces": [load(name) for name in of("mesh")],
        "PersonBoxRule": t["boxRule"], "PersonNeedBox": col(t["need"], 0), "PersonNeedField": col(t["need"], 1), "PersonNeedMask": col(t["need"], 2), "PersonPow": [1 << v for v in range(31)],
        "PersonPieceRule": of("rule"), "PersonPieceFigure": of("figure"), "PersonPieceFirst": of("first"), "PersonPieceSecond": of("second"), "PersonPieceBeard": of("beard"),
        "PersonPieceSocks": of("socks"), "PersonPieceMorphA": col(of("morphs"), 0), "PersonPieceMorphB": col(of("morphs"), 1),
        "PersonAxis": [float(v) for row in t["axis"] for v in row[0]], "PersonAxisLow": col(t["axis"], 1), "PersonAxisHigh": col(t["axis"], 2),
        "PersonCornerFigure": col(t["corner"], 0), "PersonCorner": col(t["corner"], 1), "PersonCornerA": col(t["corner"], 2), "PersonCornerB": col(t["corner"], 3),
        "PersonRiseBase": t["riseBase"], "PersonRiseFigure": col(t["rise"], 0), "PersonRiseMorph": col(t["rise"], 1), "PersonRiseBy": col(t["rise"], 2),
        "PersonSkinTones": colours(palette["skin"]), "PersonIris": colours(palette["iris"]), "PersonHairs": colours(palette["brow"]), "PersonLips": colours(paint["lips"]),
        "PersonSockColours": colours(pieces["sockColours"]), "PersonBeards": [u.LinearColor(*row) for row in t["beards"]],
    }


def install(bp, L, parts, data_looks):
    """The functions, after BP_LundenLook's LookValues, NextPiece and SparePieces. `L` is build_avatar_looks (its graph helpers)."""
    data, pieces = avatar_person.load(), avatar_person.load(avatar_person.PIECES)
    t, paint = tables(parts, data, pieces), pieces["makeup"]
    Fn, mine, out, cast, get_at = L.Fn, L.mine, L.out, L.cast, L.get_at

    def loop(fn, array):
        node = fn.macro("ForEachLoop", Array=array)
        fn.cur = out(node, "LoopBody")
        return out(node, "Array Element"), out(node, "Array Index"), out(node, "Completed")

    def graph(name, inputs=(), outputs=()):
        BP.compile_blueprint(bp)
        fn = Fn(bp, name, list(inputs), list(outputs))
        math = lambda kind: lambda a, b: fn.f(M + kind, A=a, B=b)  # noqa: E731
        fn.eq, fn.ge, fn.le, fn.lt, fn.plus, fn.times = (math(k + "_IntInt") for k in ("EqualEqual", "GreaterEqual", "LessEqual", "Less", "Add", "Multiply"))
        fn.add, fn.sub, fn.mul, fn.div = (math(k + "_DoubleDouble") for k in ("Add", "Subtract", "Multiply", "Divide"))
        fn.no, fn.real = lambda a: fn.f(M + "Not_PreBool", A=a), lambda v: fn.f(M + "Conv_IntToDouble", InInt=v)
        fn.pick, fn.pickf = (lambda c, a, b: fn.f(M + "SelectInt", A=a, B=b, bPickA=c)), (lambda c, a, b: fn.f(M + "SelectFloat", A=a, B=b, bPickA=c))
        fn.field = lambda n: fn.f(mine("LookField"), pin="Value", Name=n)
        fn.at = lambda array, i: get_at(fn, fn.get(array), i)
        fn.chosen = lambda name: fn.at("PersonFields", t["fields"].index(name))  # as LookValues reads it
        fn.valid = lambda obj: fn.f(SYS + "IsValid", Object=obj)
        # an unknown value reads as `other`
        fn.known = lambda v, count, other=0: fn.pick(fn.all(fn.ge(v, 0), fn.lt(v, count)), v, other)
        return fn

    def weigh(fn, name, value):
        fn.exec_call(MAP + "Map_Add", TargetMap=fn.get("PersonMorphs"), Key=name, Value=value)

    def weight_of(fn, name):
        node = fn.call(MAP + "Map_Find", TargetMap=fn.get("PersonMorphs"), Key=name)
        return out(node, "Value")  # (0 when absent)

    def loaded(fn, reference, cls):
        return cast(fn, out(fn.exec_call(SYS + "LoadAsset_Blocking", Asset=reference)), cls)

    # PersonPick(): PersonFigure for the parsed look: -1 when something in it only exists on the earlier figure
    fn = graph("PersonPick")
    fn.local("Fails", L.BOOLS)
    fn.set("PersonFigure", -1)
    slots = out(fn.exec_call(mine("LookValues")), "Slots")
    fn.exec_call(A + "Array_Clear", TargetArray=fn.get("PersonFields"))
    slot, i, done = loop(fn, slots)
    fn.exec_call(A + "Array_Add", TargetArray=fn.get("PersonFields"), NewItem=fn.f(M + "Subtract_IntInt", A=slot, B=fn.at("AxisOffset", i)))
    fn.cur = done
    for test in (fn.f("KismetStringLibrary:Contains", SearchIn=fn.get("LookCode"), Substring="_"), fn.eq(fn.field("tallIndex"), 9), L.is_child(fn)):  # MORE's order
        fn.exec_call(A + "Array_Add", TargetArray=fn.get("PersonFields"), NewItem=fn.f(M + "Conv_BoolToInt", InBool=test))
    fn.exec_call(A + "Array_Clear", TargetArray=fn.get("PersonRuleOn"))
    fn.exec_call(A + "Array_Resize", TargetArray=fn.get("PersonRuleOn"), Size=len(t["rules"]))
    fn.exec_call(A + "Array_Resize", TargetArray=fn.lget("Fails"), Size=len(t["boxRule"]))
    box, i, done = loop(fn, fn.get("PersonNeedBox"))
    value = fn.at("PersonFields", fn.at("PersonNeedField", i))
    safe = fn.f(M + "Clamp", Value=value, Min=0, Max=30)
    fits = fn.all(fn.eq(value, safe), fn.f(M + "NotEqual_IntInt", A=fn.f(M + "And_IntInt", A=fn.at("PersonNeedMask", i), B=fn.at("PersonPow", safe)), B=0))
    fn.cur, _ = fn.branch(fn.no(fits))
    fn.exec_call(A + "Array_Set", TargetArray=fn.lget("Fails"), Index=box, Item=True, bSizeToFit=False)
    fn.cur = done
    rule, i, done = loop(fn, fn.get("PersonBoxRule"))
    fn.cur, _ = fn.branch(fn.no(get_at(fn, fn.lget("Fails"), i)))
    fn.exec_call(A + "Array_Set", TargetArray=fn.get("PersonRuleOn"), Index=rule, Item=True, bSizeToFit=False)
    fn.cur = done
    on, i, done = loop(fn, fn.get("PersonRuleOn"))
    fn.cur, _ = fn.branch(fn.all(on, fn.lt(i, t["lacks"])))
    fn.finish(fresh=True)  # it lacks something
    fn.cur = done
    child = fn.eq(fn.chosen("child"), 1)
    tall = fn.all(child, fn.f(M + "Greater_IntInt", A=fn.field("height"), B=t["over"]))
    _, fn.cur = fn.branch(fn.any(tall, fn.get("PersonOff")))
    fn.set("PersonFigure", fn.pick(child, 2, fn.pick(fn.eq(fn.chosen("gender"), 1), 1, 0)))
    fn.finish(fresh=True)

    # PersonDress(): the body that Figure is, and its materials. Every follower is led anew: the meshes have their bones in other orders.
    fn = graph("PersonDress")
    fig = fn.get("Figure")
    _, fn.cur = fn.branch(fn.eq(fn.get("PersonWorn"), fn.get("PersonFigure")))
    fn.set("PersonWorn", fn.get("PersonFigure"))
    person, earlier = fn.branch(fn.ge(fn.get("PersonFigure"), 0))
    fn.cur = earlier
    fn.exec_call(SMC + "SetSkeletalMeshAsset", self_=fig, NewMesh=fn.get("CoreMesh"))
    fn.exec_call("PrimitiveComponent:SetMaterial", self_=fig, ElementIndex=0, Material=fn.get("Mat"))
    for index in (1, 2):
        fn.exec_call("PrimitiveComponent:SetMaterial", self_=fig, ElementIndex=index)
    fn.set("PersonDrop", 0.0)
    fn.exec_call("SceneComponent:K2_SetRelativeLocation", self_=fig, NewLocation="0,0,0", bSweep=False, bTeleport=True)
    ends = [fn.cur]
    fn.cur = person
    fn.exec_call(SMC + "SetSkeletalMeshAsset", self_=fig, NewMesh=loaded(fn, fn.at("PersonBodies", fn.get("PersonFigure")), u.SkeletalMesh.static_class()))
    for name, index, source in (("PersonSkin", 0, loaded(fn, fn.at("PersonSkins", fn.get("PersonFigure")), u.MaterialInterface.static_class())), ("PersonEyes", 1, FOLDER + "/M_LundenPersonEyes.M_LundenPersonEyes")):
        fn.set(name, out(fn.exec_call("PrimitiveComponent:CreateDynamicMaterialInstance", self_=fig, ElementIndex=index, SourceMaterial=source, OptionalName="None")))
    fn.exec_call("PrimitiveComponent:SetMaterial", self_=fig, ElementIndex=2, Material=FOLDER + "/M_LundenPersonPlain.M_LundenPersonPlain")
    have, need = fn.branch(fn.valid(fn.get("PersonHat")))
    ends.append(have)
    fn.cur = need
    fn.set("PersonHat", out(fn.exec_call("KismetMaterialLibrary:CreateDynamicMaterialInstance", Parent=L.MATERIAL + "." + L.MATERIAL.rsplit("/", 1)[1], OptionalName="None")))
    ends.append(fn.cur)
    L.join(fn, ends, SMC + "ClearMorphTargets", self_=fig)
    comp, _, done = loop(fn, fn.get("PieceComps"))
    fn.exec_call("SkinnedMeshComponent:SetLeaderPoseComponent", self_=comp, NewLeaderBoneComponent=fig, bForceUpdate=True, bInFollowerShouldTickPose=False)
    fn.cur = done
    fn.finish()

    # PersonWeights(): PersonMorphs from height, build, years, sliders and nose (avatar_person.py weights()), and PersonRise
    fn = graph("PersonWeights")
    fn.local("At", L.REALS)
    fn.local("Row", L.INT)
    fn.local("Rise", L.REAL)
    here = lambda: fn.get("PersonFigure")  # noqa: E731
    cm, tall_i = fn.field("height"), fn.field("tallIndex")
    seeded = fn.all(fn.ge(tall_i, 0), fn.lt(tall_i, fn.f(A + "Array_Length", TargetArray=fn.get("SeededTall"))))
    tall = fn.pickf(seeded, fn.at("SeededTall", fn.pick(seeded, tall_i, 0)), 1.0)
    unchosen = fn.real(fn.f(M + "Round", A=fn.mul(tall, float(data_looks["height"]["base"]))))  # config.js avatarHeightCm
    for value in (fn.pickf(fn.ge(cm, 0), fn.real(cm), unchosen), fn.real(L.build_step(fn, fn.field)), fn.real(L.age_years(fn))):
        fn.exec_call(A + "Array_Add", TargetArray=fn.lget("At"), NewItem=value)
    low_name, i, done = loop(fn, fn.get("PersonAxisLow"))
    fn.set("Row", fn.times(i, 6), local=True)
    cell = lambda k: fn.at("PersonAxis", fn.plus(fn.lget("Row"), k))  # noqa: E731
    whole = lambda v: fn.f(M + "Round", A=v)  # noqa: E731
    fn.cur, _ = fn.branch(fn.eq(whole(cell(0)), here()))
    value = fn.f(M + "FClamp", Value=get_at(fn, fn.lget("At"), whole(cell(1))), Min=cell(2), Max=cell(3))
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "GreaterEqual_DoubleDouble", A=value, B=cell(4)), fn.f(M + "LessEqual_DoubleDouble", A=value, B=cell(5))))
    share = fn.div(fn.sub(value, cell(4)), fn.sub(cell(5), cell(4)))
    weigh(fn, low_name, fn.sub(1.0, share))
    weigh(fn, fn.at("PersonAxisHigh", i), share)
    fn.cur = done
    name, i, done = loop(fn, fn.get("PersonCorner"))
    fn.cur, _ = fn.branch(fn.eq(fn.at("PersonCornerFigure", i), here()))
    weigh(fn, name, fn.mul(weight_of(fn, fn.at("PersonCornerA", i)), weight_of(fn, fn.at("PersonCornerB", i))))
    fn.cur = done
    for s in t["sliders"]:
        step = fn.known(fn.f(mine("FaceStep"), pin="Value", Name=s["field"]), 2 * MID + 1, MID)
        off = fn.div(fn.real(fn.f(M + "Subtract_IntInt", A=step, B=MID)), float(MID))
        for morph, amount in ((s["min"], fn.sub(0.0, off)), (s["max"], off)):
            if morph:
                weigh(fn, morph, fn.f(M + "FMax", A=amount, B=0.0))
    nose = fn.field("noseForm")
    for k, morph in enumerate(t["noseForms"]):
        if morph:
            weigh(fn, morph, fn.pickf(fn.eq(nose, k), 1.0, 0.0))
    fn.set("Rise", fn.at("PersonRiseBase", here()), local=True)
    name, i, done = loop(fn, fn.get("PersonRiseMorph"))
    fn.cur, _ = fn.branch(fn.eq(fn.at("PersonRiseFigure", i), here()))
    fn.set("Rise", fn.add(fn.lget("Rise"), fn.mul(weight_of(fn, name), fn.at("PersonRiseBy", i))), local=True)
    fn.cur = done
    fn.set("PersonRise", fn.lget("Rise"))
    fn.finish()

    # PersonColours(): the person's own palette on the skin, the eyes, the hair, the socks and the hat (after ColourLook)
    fn = graph("PersonColours")
    child = lambda: fn.eq(here(), 2)  # noqa: E731
    here = lambda: fn.get("PersonFigure")  # noqa: E731

    def vector(mat, name, value):
        fn.exec_call("MaterialInstanceDynamic:SetVectorParameterValue", self_=fn.get(mat), ParameterName=name, Value=value)

    def scalar(mat, name, value):
        fn.exec_call("MaterialInstanceDynamic:SetScalarParameterValue", self_=fn.get(mat), ParameterName=name, Value=value)

    skin_ext = fn.field("skinExt")
    tone = fn.known(fn.pick(fn.f(M + "Greater_IntInt", A=skin_ext, B=0), fn.plus(fn.f(M + "Subtract_IntInt", A=fn.get("SkinBase"), B=1), skin_ext), fn.field("skinDigit")), len(data["palette"]["skin"]))
    hairs = len(data["palette"]["brow"])
    hair = fn.known(fn.field("hair"), hairs)
    brow = fn.known(fn.field("brows"), hairs, hair)
    beard = fn.known(fn.f(M + "Subtract_IntInt", A=fn.field("beardColour"), B=1), hairs, hair)
    grey = fn.div(fn.real(fn.pick(child(), 0, fn.f(M + "Clamp", Value=fn.field("grey"), Min=0, Max=pieces["greySteps"]))), float(pieces["greySteps"]))
    silver = "(R=%f,G=%f,B=%f,A=1.0)" % tuple(pieces["silver"]["picture"])
    greyed = lambda i: fn.f(M + "LinearColorLerp", A=fn.at("PersonHairs", i), B=silver, Alpha=fn.mul(grey, 0.8))  # noqa: E731
    skin = fn.at("PersonSkinTones", tone)
    vector("PersonSkin", "Skin", skin)
    vector("PersonSkin", "Brow", greyed(brow))
    vector("PersonSkin", "Beard", greyed(beard))
    stubble = fn.all(fn.no(child()), fn.eq(fn.get("PersonBeard"), 0), fn.eq(fn.chosen("beardCut"), 1))
    vector("PersonSkin", "BeardPaint", fn.at("PersonBeards", fn.pick(stubble, t["stubble"], fn.get("PersonBeard"))))
    young, old = pieces["old"]
    aged = fn.f(M + "FClamp", Value=fn.div(fn.sub(fn.real(L.age_years(fn)), float(young)), float(old - young)), Min=0.0, Max=1.0)
    scalar("PersonSkin", "Old", fn.pickf(child(), 0.0, fn.mul(fn.mul(aged, aged), fn.sub(3.0, fn.mul(aged, 2.0)))))
    freckles = fn.field("freckles")
    dots = [fn.pickf(fn.eq(freckles, k), 1.0, 0.0) for k in (1, 2, 3)] + [fn.pickf(fn.f(M + "Greater_IntInt", A=fn.field("marks"), B=0), 1.0, 0.0)]
    vector("PersonSkin", "Marks", fn.f(M + "MakeColor", R=dots[0], G=dots[1], B=dots[2], A=dots[3]))
    grown = lambda name, count: fn.pick(child(), 0, fn.known(fn.field(name), count))  # noqa: E731
    stick, eye, blush = grown("lipstick", len(paint["lips"])), grown("eyeMakeup", len(paint["liner"])), grown("blush", len(paint["blush"]))

    def chosen(index, values):
        """values[index], as nested selections of the few that are not 0."""
        got = 0.0
        for k, v in enumerate(values):
            if v:
                got = fn.pickf(fn.eq(index, k), float(v), got)
        return got

    vector("PersonSkin", "Lips", fn.at("PersonLips", stick))
    lashes = chosen(eye, paint["mascara"])
    vector("PersonSkin", "Makeup", fn.f(M + "MakeColor", R=fn.pickf(fn.f(M + "Greater_IntInt", A=stick, B=0), 1.0, 0.0), G=chosen(eye, paint["liner"]), B=chosen(blush, paint["blush"]), A=lashes))
    weigh(fn, "mascara", lashes)
    vector("PersonEyes", "Iris", fn.at("PersonIris", fn.known(fn.field("eyes"), len(data["palette"]["iris"]))))
    for name, value in (("Hair", fn.at("PersonHairs", hair)), ("Brow", fn.at("PersonHairs", brow)), ("Beard", fn.at("PersonHairs", beard)), ("Skin", skin)):
        vector("HairMat", name, value)
    scalar("HairMat", "Grey", fn.f(M + "MultiplyMultiply_FloatFloat", Base=grey, Exp=L.HAIR_GREY_POWER))
    vector("Mat", "Skin", skin)
    # Two regions of the clothes mean something else here: Leather the socks, Lips the shirt under a jacket
    u_top = fn.field("uTop")
    own = fn.at("TopColours", fn.pick(fn.ge(u_top, 0), u_top, fn.field("topDigit")))
    vector("Mat", "Lips", own)
    vector("Mat", "Leather", fn.at("PersonSockColours", fn.pick(fn.get("PersonSocks"), fn.known(fn.field("socks"), len(pieces["sockColours"])), 0)))
    fn.exec_call("MaterialInstanceDynamic:K2_CopyMaterialInstanceParameters", self_=fn.get("PersonHat"), Source=fn.get("Mat"), bQuickParametersOnly=False)
    vector("PersonHat", "Top", own)
    vector("PersonHat", "ClothMetal", "(R=0.0,G=0.0,B=0.0,A=0.0)")
    fn.finish()

    # PersonWear(): the pieces, the morph weights and the colours of a look that the person can wear
    fn = graph("PersonWear")
    fig = fn.get("Figure")
    fn.exec_call(MAP + "Map_Clear", TargetMap=fn.get("PersonMorphs"))
    fn.exec_call(A + "Array_Clear", TargetArray=fn.get("HairComps"))
    fn.exec_call(A + "Array_Clear", TargetArray=fn.get("PersonMats"))
    for mat in ("Mat", "HairMat", "PersonSkin", None, "PersonHat"):  # SLOTS and HAT
        fn.exec_call(A + "Array_Add", TargetArray=fn.get("PersonMats"), NewItem=fn.get(mat) if mat else L.LENS_MATERIAL + "." + L.LENS_MATERIAL.rsplit("/", 1)[1])
    fn.set("PiecesUsed", 0)
    fn.set("PersonBeard", 0)
    fn.set("PersonSocks", False)
    rule, i, done = loop(fn, fn.get("PersonPieceRule"))
    fn.cur, _ = fn.branch(fn.all(fn.eq(fn.at("PersonPieceFigure", i), fn.get("PersonFigure")), fn.at("PersonRuleOn", rule)))
    mesh = loaded(fn, fn.at("PersonPieces", i), u.SkeletalMesh.static_class())
    comp = out(fn.exec_call(mine("NextPiece"), Mesh=mesh), "Comp")
    for index, kinds in ((0, "PersonPieceFirst"), (1, "PersonPieceSecond")):
        fn.exec_call("PrimitiveComponent:SetMaterial", self_=comp, ElementIndex=index, Material=fn.at("PersonMats", fn.at(kinds, i)))
    for morphs in ("PersonPieceMorphA", "PersonPieceMorphB"):
        weigh(fn, fn.at(morphs, i), 1.0)
    fn.set("PersonBeard", fn.f(M + "Max", A=fn.get("PersonBeard"), B=fn.at("PersonPieceBeard", i)))
    fn.set("PersonSocks", fn.any(fn.get("PersonSocks"), fn.at("PersonPieceSocks", i)))
    fn.cur, _ = fn.branch(fn.eq(fn.at("PersonPieceFirst", i), SLOTS["M_LundenHair"]))
    fn.exec_call(A + "Array_Add", TargetArray=fn.get("HairComps"), NewItem=comp)
    fn.cur = done
    fn.exec_call(mine("SparePieces"))
    fn.exec_call(mine("PersonWeights"))
    fn.exec_call(mine("PersonColours"))
    fn.exec_call(SMC + "ClearMorphTargets", self_=fig)  # (ShapeLook has just set the earlier figure's; the live ones come back on the next tick)
    names = out(fn.exec_call(MAP + "Map_Keys", TargetMap=fn.get("PersonMorphs")), "Keys")
    name, _, done = loop(fn, names)
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "Greater_DoubleDouble", A=weight_of(fn, name), B=0.0001), fn.f(M + "NotEqual_NameName", A=name, B="None")))
    fn.exec_call(SMC + "SetMorphTarget", self_=fig, MorphTargetName=name, Value=weight_of(fn, name), bRemoveZeroWeight=False)
    fn.cur = done
    fn.cur, _ = fn.branch(fn.valid(fn.get("PortraitMesh")))
    fn.exec_call("SceneComponent:SetVisibility", self_=fn.get("PortraitMesh"), bNewVisibility=False, bPropagateToChildren=False)
    fn.finish()

    # PersonFace(Delta): what lives in the face, by Foundry's names, and the lower seat
    fn = graph("PersonFace", [("Delta", L.REAL)])
    fn.cur, _ = fn.branch(fn.all(fn.ge(fn.get("PersonWorn"), 0), fn.valid(fn.get("Figure"))))
    fig = fn.get("Figure")
    unit = lambda v: fn.f(M + "FClamp", Value=v, Min=0.0, Max=1.0)  # noqa: E731
    live = [("blink", fn.get("BlinkValue")), ("pucker", fn.get("CueKiss"))]
    for morph, reach in data["gaze"].items():
        axis = 0 if reach[0] else 1
        live.append((morph, fn.div(fn.get(("GazeX", "GazeY")[axis]), EYE * reach[axis])))
    for morph, weight in live:
        fn.exec_call(SMC + "SetMorphTarget", self_=fig, MorphTargetName=morph, Value=unit(weight), bRemoveZeroWeight=False)
    # A hem goes round both legs (stride_l, stride_r): by how much further ahead one thigh points than the other, standing. The torso's +Y is
    # the figure's forward (avatar_life.py StepSkirt).
    place = lambda name: fn.f(M + "BreakTransform", pin="Location", InTransform=fn.f("SceneComponent:GetSocketTransform", self_=fig, InSocketName=name))  # noqa: E731
    ahead = fn.f(M + "TransformDirection", T=fn.f("SceneComponent:GetSocketTransform", self_=fig, InSocketName="torso"), Direction="0,1,0")
    left, right = (fn.f(M + "Dot_VectorVector", A=ahead, B=fn.f(M + "Normal", A=fn.f(M + "Subtract_VectorVector", A=place("knee" + side), B=place("thigh" + side)), Tolerance=0.0001)) for side in "LR")
    apart = fn.div(fn.sub(left, right), STRIDE)
    for morph, amount in (("stride_l", apart), ("stride_r", fn.sub(0.0, apart))):
        fn.exec_call(SMC + "SetMorphTarget", self_=fig, MorphTargetName=morph, Value=unit(amount), bRemoveZeroWeight=False)
    avatar = cast(fn, fn.f("ActorComponent:GetOwner"), u.load_class(None, L.AVATAR_CLASS))
    sits = fn.eq(L.other_get(fn, avatar, "Pose", L.AVATAR_CLASS), 1)
    height = fn.f(M + "BreakVector", pin="Z", InVec=fn.get("FigureScale"))
    fn.set("PersonDrop", fn.f(M + "FInterpTo", Current=fn.get("PersonDrop"), Target=fn.pickf(sits, fn.mul(fn.get("PersonRise"), fn.mul(height, -100.0)), 0.0), DeltaTime=fn.params["Delta"], InterpSpeed=DROP_SPEED))
    fn.exec_call("SceneComponent:K2_SetRelativeLocation", self_=fig, NewLocation=fn.f(M + "MakeVector", X=0.0, Y=0.0, Z=fn.get("PersonDrop")), bSweep=False, bTeleport=True)
    fn.finish()
    BP.compile_blueprint(bp)
