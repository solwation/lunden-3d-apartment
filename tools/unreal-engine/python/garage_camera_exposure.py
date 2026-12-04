"""#2495: the garage's source feet test controls only the local sky exposure weight."""
import math

import unreal as u
import player_parts as pp

STEP = "/Game/Lunden/Player/BPC_LundenStepSurface"
TARGET = "GarageExposureTarget"
ADVANCE = "AdvanceGarageExposure"
UNDER = "GarageCameraUnder"
RECT_MIN, RECT_MAX = "GarageRectMin", "GarageRectMax"
CORE_MIN, CORE_MAX, CORE_INCLUDE = "GarageCoreMin", "GarageCoreMax", "GarageCoreIncludeMin"


def checked(row):
    """Old imports can run stock. A present contract must be complete and finite."""
    def number(x):
        return type(x) in (int, float) and math.isfinite(x)

    if not isinstance(row, dict) or type(row.get("version")) is not int or row["version"] != 1:
        raise RuntimeError("site.garageExposure needs version 1")
    if not all(number(row.get(k)) for k in ("feetBelowCm", "entranceXCm", "entranceLengthCm", "dim", "easePerSecond", "snap")):
        raise RuntimeError("site.garageExposure needs finite coordinates and easing")
    if (row["entranceLengthCm"] <= 0 or row["easePerSecond"] <= 0 or not 0 <= row["dim"] <= 1
            or not 0 < row["snap"] <= 1 or not row.get("source")):
        raise RuntimeError("site.garageExposure contains an invalid source exposure rule")

    def bounds(box, size):
        if not isinstance(box, dict):
            return False
        lo, hi = box.get("min"), box.get("max")
        return (isinstance(lo, list) and isinstance(hi, list) and len(lo) == len(hi) == size
                and all(number(a) and number(b) and a < b for a, b in zip(lo, hi)))

    garage, cores = row.get("garage"), row.get("cores")
    if not isinstance(garage, list) or not garage:
        raise RuntimeError("site.garageExposure missing the exact garage rectangles")
    if any(not bounds(box, 2) or not isinstance(box.get("id"), str) or not box["id"] for box in garage):
        raise RuntimeError("site.garageExposure invalid garage rectangle")
    if len({box["id"] for box in garage}) != len(garage):
        raise RuntimeError("site.garageExposure duplicate garage rectangle")
    if (not isinstance(cores, list) or len(cores) != 4 or any(not isinstance(c, dict) for c in cores)
            or sorted(str(c.get("house")) for c in cores) != ["Hus A", "Hus B", "Hus C", "Hus L"]):
        raise RuntimeError("site.garageExposure needs all four actual cores")
    for core in cores:
        boxes = core.get("boxes")
        if not isinstance(boxes, list) or not boxes:
            raise RuntimeError(f"site.garageExposure missing {core['house']} basement bounds")
        for box in boxes:
            if (not bounds(box, 3) or box["max"][2] > row["feetBelowCm"] or not isinstance(box.get("includeMin"), list)
                    or len(box["includeMin"]) != 3 or any(type(flag) is not bool for flag in box["includeMin"])):
                raise RuntimeError(f"site.garageExposure invalid {core['house']} basement bounds")
    return row


def split(g, vector, dims):
    n = g.node_of("KismetMathLibrary:BreakVector", InVec=vector)
    return [pp.out(n, axis) for axis in "XYZ"[:dims]]


def all_of(g, rules):
    result = rules[0]
    for rule in rules[1:]:
        result = g.op("BooleanAND", A=result, B=rule)
    return result


def target_graph(bp, row):
    g, p = pp.function(bp, TARGET, [("Feet", pp.VEC)], [("TargetUnder", pp.REAL)])
    point = split(g, p["Feet"], 3)
    x, _, z = point
    outside = g.branch(all_of(g, [
        g.op("Less_DoubleDouble", A=z, B=float(row["feetBelowCm"])),
        g.op("Greater_DoubleDouble", A=x, B=float(row["entranceXCm"])),
    ]))
    g.fork(outside, 700).ret(TargetUnder=0.0)

    share = g.op("FClamp", Value=g.op("Divide_DoubleDouble",
        A=g.op("Subtract_DoubleDouble", A=x, B=float(row["entranceXCm"])),
        B=float(row["entranceLengthCm"])), Min=0.0, Max=1.0)
    target = g.op("Multiply_DoubleDouble", A=share, B=float(row["dim"]))

    # Garage plan rectangles include both ends. The height constraint runs before either loop.
    low, index, done = g.loop(g.get(RECT_MIN))
    minimum = split(g, low, 2)
    maximum = split(g, g.item(g.get(RECT_MAX), index), 2)
    g.branch(all_of(g, [
        g.op("GreaterEqual_DoubleDouble", A=pos, B=bound) for pos, bound in zip(point[:2], minimum)
    ] + [g.op("LessEqual_DoubleDouble", A=pos, B=bound) for pos, bound in zip(point[:2], maximum)]))
    g.ret(TargetUnder=target)

    core = g.fork(done, 1000)
    low, index, done = core.loop(core.get(CORE_MIN))
    minimum = split(core, low, 3)
    maximum = split(core, core.item(core.get(CORE_MAX), index), 3)
    inclusive = split(core, core.item(core.get(CORE_INCLUDE), index), 3)
    rules = []
    for pos, lo, hi, include in zip(point, minimum, maximum, inclusive):
        starts = core.op("BooleanOR", A=core.op("Greater_DoubleDouble", A=pos, B=lo),
            B=core.op("BooleanAND", A=core.op("Greater_DoubleDouble", A=include, B=0.0),
                B=core.op("GreaterEqual_DoubleDouble", A=pos, B=lo)))
        rules.extend((starts, core.op("Less_DoubleDouble", A=pos, B=hi)))
    core.branch(all_of(core, rules))
    core.ret(TargetUnder=target)
    core.fork(done, 1500).ret(TargetUnder=0.0)


def advance_graph(bp, row):
    g, p = pp.function(bp, ADVANCE, [("DeltaSeconds", pp.REAL)])
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    empty = g.fork(missing, 700)
    empty.set(UNDER, 0.0)
    empty.ret()

    # Use the same capsule/clearance position as the normal player's step surface.
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(STEP))
    no_surface = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    fallback = g.fork(no_surface, 1000)
    fallback.set(UNDER, 0.0)
    fallback.ret()
    surface = pp.cast_component(g, found, STEP)
    feet = g.pure(pp.class_path(STEP) + ":FeetLocation", target=surface, result="Location")
    target = g.pure(bp.generated_class().get_path_name() + ":" + TARGET, Feet=feet, result="TargetUnder")
    under = g.get(UNDER)
    rate = g.op("FMin", A=1.0, B=g.op("Multiply_DoubleDouble", A=p["DeltaSeconds"], B=float(row["easePerSecond"])))
    moved = g.op("Add_DoubleDouble", A=under,
        B=g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=target, B=under), B=rate))
    remaining = g.op("Abs", A=g.op("Subtract_DoubleDouble", A=target, B=moved))
    snap = g.op("Less_DoubleDouble", A=remaining, B=float(row["snap"]))
    g.set(UNDER, g.op("SelectFloat", A=target, B=moved, bPickA=snap))
    g.ret()


def rebuild(bp, row):
    names = {str(n) for n in pp.BP.list_graph_names(bp)}
    for name in (ADVANCE, TARGET):
        if name in names:
            pp.BP.remove_function_graph(bp, name)
    if row is None:
        return
    arrays = (RECT_MIN, RECT_MAX, CORE_MIN, CORE_MAX, CORE_INCLUDE)
    pp.variables(bp, {UNDER: pp.REAL, **{name: pp.array(pp.VEC) for name in arrays}})
    target_graph(bp, row)
    advance_graph(bp, row)
    pp.compiled(bp)


def defaults(bp, row):
    if row is None:
        return
    d = u.get_default_object(bp.generated_class())
    d.set_editor_property(UNDER, 0.0)
    garage = row["garage"]
    cores = [box for core in row["cores"] for box in core["boxes"]]
    for key, name in (("min", RECT_MIN), ("max", RECT_MAX)):
        d.set_editor_property(name, [u.Vector(*box[key], 0.0) for box in garage])
    for key, name in (("min", CORE_MIN), ("max", CORE_MAX), ("includeMin", CORE_INCLUDE)):
        d.set_editor_property(name, [u.Vector(*(float(v) for v in box[key])) for box in cores])
