"""#3335: the river frame of Höje å's whole swim chain (measurements site.riverSwim.chain, export-river-swim.js).

The web swims anywhere in the river (src/farwalk.js swimWater against riverAt's nearest centre-line segment). The export
cuts the centre line into short straight pieces (two reaches, either side of the road and GC bridges), each with its water
line at both ends, its wet half-width and its dry exit straight across on each bank. `install` adds to a Blueprint:

  * the chain as array variables (class defaults written by `defaults`): ChainA / ChainB (the piece's ends, Z the water line),
    ChainWet / ChainBank (X across -, Y across +; a bank of 0 has no exit), ChainEnds (1 the reach's first piece, 2 its last);
  * `<name>(Point)`: the nearest piece in plan (riverAt), and Point's frame on it: Along (cm from A, unclamped), Across
    (+ along riverAt's normal), Water (the line between A and B), Origin (A), Down (downstream, flat), Cross, Length, the
    piece's WetNeg / WetPos / BankNeg / BankPos, Head / Tail, Inside (not past a reach's closed end, 1 cm of slack as #2358)
    and Wet (Inside and within the wet strip).

Used by river_swim.py (BP_LundenRiverSwim) and peer_swim.py (BP_LundenPeer); no web number is typed into the graph.
"""
import unreal as u

import build_stats
import player_parts as pp

VARIABLES = {"ChainA": pp.array(pp.VEC), "ChainB": pp.array(pp.VEC), "ChainWet": pp.array(pp.VEC), "ChainBank": pp.array(pp.VEC),
             "ChainEnds": pp.array(pp.INT)}
OUTPUTS = [("Found", pp.BOOL), ("Along", pp.REAL), ("Across", pp.REAL), ("Water", pp.REAL), ("Origin", pp.VEC), ("Down", pp.VEC),
           ("Cross", pp.VEC), ("Length", pp.REAL), ("WetNeg", pp.REAL), ("WetPos", pp.REAL), ("BankNeg", pp.REAL),
           ("BankPos", pp.REAL), ("Head", pp.BOOL), ("Tail", pp.BOOL), ("Inside", pp.BOOL), ("Wet", pp.BOOL)]
SLACK_CM = 1  # #2358's UpdateRiverSwim let a swimmer 1 cm past the reach's end still count as in it


def chain(data):
    rows = (data or {}).get("chain")
    if not rows:
        raise RuntimeError("site.riverSwim has no chain: export with export-river-swim.js v2 (#3335)")
    return rows


def defaults(target, data):
    """Writes the chain into `target` (a class default object)."""
    rows = chain(data)
    target.set_editor_property("ChainA", [u.Vector(*r["a"]) for r in rows])
    target.set_editor_property("ChainB", [u.Vector(*r["b"]) for r in rows])
    target.set_editor_property("ChainWet", [u.Vector(r["wetCm"][0], r["wetCm"][1], 0.0) for r in rows])
    target.set_editor_property("ChainBank", [u.Vector(r["bankCm"][0], r["bankCm"][1], 0.0) for r in rows])
    target.set_editor_property("ChainEnds", [(1 if r["head"] else 0) + (2 if r["tail"] else 0) for r in rows])


def install(bp, name="WaterFrame"):
    pp.variables(bp, VARIABLES)
    g, p = pp.function(bp, name, [("Point", pp.VEC)], OUTPUTS)
    build_stats.local(g, "Best", pp.REAL, "1e12")
    build_stats.local(g, "Index", pp.INT, "-1")
    count = g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("ChainA"))
    g.fork(g.branch(g.op("Greater_IntInt", A=count, B=0)), 300).ret(Found=False)
    flat = g.op("Multiply_VectorVector", A=p["Point"], B="1,1,0")
    i, done = g.count(0, g.op("Subtract_IntInt", A=count, B=1))
    a = g.op("Multiply_VectorVector", A=g.item(g.get("ChainA"), i), B="1,1,0")
    b = g.op("Multiply_VectorVector", A=g.item(g.get("ChainB"), i), B="1,1,0")
    d = g.op("GetPointDistanceToSegment", Point=flat, SegmentStart=a, SegmentEnd=b)
    # strictly nearer: equal distances keep the earlier piece, as riverAt keeps the earlier segment
    g.branch(g.op("Less_DoubleDouble", A=d, B=build_stats.lget(g, "Best")))
    build_stats.lset(g, "Best", d)
    build_stats.lset(g, "Index", i)

    t = g.fork(done, 700)
    k = build_stats.lget(t, "Index")
    a, b = t.item(t.get("ChainA"), k), t.item(t.get("ChainB"), k)
    span = t.op("Multiply_VectorVector", A=t.op("Subtract_VectorVector", A=b, B=a), B="1,1,0")
    length = t.op("VSizeXY", A=span)
    down = t.op("Vector_Normal2D", A=span)
    split = t.call("KismetMathLibrary:BreakVector")
    pp.link(down, pp.inp(split, "InVec"))
    cross = t.op("MakeVector", X=t.op("Multiply_DoubleDouble", A=pp.out(split, "Y"), B=-1.0), Y=pp.out(split, "X"), Z=0.0)
    offset = t.op("Multiply_VectorVector", A=t.op("Subtract_VectorVector", A=p["Point"], B=a), B="1,1,0")
    along = t.op("Dot_VectorVector", A=offset, B=down)
    across = t.op("Dot_VectorVector", A=offset, B=cross)
    alpha = t.op("FClamp", Value=t.op("Divide_DoubleDouble", A=along, B=t.op("FMax", A=length, B=1e-3)), Min=0.0, Max=1.0)
    z = lambda v: t.pure("KismetMathLibrary:BreakVector", result="Z", InVec=v)
    water = t.op("Lerp", A=z(a), B=z(b), Alpha=alpha)
    wet, bank = t.item(t.get("ChainWet"), k), t.item(t.get("ChainBank"), k)
    part = lambda v, axis: t.pure("KismetMathLibrary:BreakVector", result=axis, InVec=v)
    ends = t.item(t.get("ChainEnds"), k)
    head = t.op("NotEqual_IntInt", A=t.op("And_IntInt", A=ends, B=1), B=0)
    tail = t.op("NotEqual_IntInt", A=t.op("And_IntInt", A=ends, B=2), B=0)
    before = t.op("BooleanAND", A=head, B=t.op("Less_DoubleDouble", A=along, B=-SLACK_CM))
    after = t.op("BooleanAND", A=tail, B=t.op("Greater_DoubleDouble", A=along, B=t.op("Add_DoubleDouble", A=length, B=SLACK_CM)))
    inside = t.op("Not_PreBool", A=t.op("BooleanOR", A=before, B=after))
    strip = t.op("InRange_FloatFloat", Value=across, Min=t.op("Multiply_DoubleDouble", A=part(wet, "X"), B=-1.0), Max=part(wet, "Y"),
                 InclusiveMin=True, InclusiveMax=True)
    t.ret(Found=True, Along=along, Across=across, Water=water, Origin=a, Down=down, Cross=cross, Length=length,
          WetNeg=part(wet, "X"), WetPos=part(wet, "Y"), BankNeg=part(bank, "X"), BankPos=part(bank, "Y"), Head=head, Tail=tail,
          Inside=inside, Wet=t.op("BooleanAND", A=inside, B=strip))
