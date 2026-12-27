"""#3239: Santa's living figure for build_santa.py (src/santa.js Santa.update / updateHead / updateBlush and livingBodyMaterial,
src/santalife.js; constants from santa-contract.json `life`).

The export writes his parts in their own frames (export-santa.js `parts`): the body in the torso's frame, the legs in the
figure's, each arm in its shoulder pivot's and the glass in its own. build_santa.py puts them on empty anchor actors in the
web's hierarchy (figure → torso → shoulders and glass) and LifeTick moves the anchors every frame as Santa.update does:
  * the figure on his seat, or in the sofa corner while asleep (the torso leans back and rolls, sleepPose);
  * the head (in M_LundenSantaBody, as livingBodyMaterial: the head region turns about the neck pivot, Euler YXZ) towards
    the visitor during a greeting and SANTA.life.head.watchPause after it, else towards the living-room TV while it is on,
    with the slow drift; asleep it sags and nods (sleepPose);
  * the belly breathes (awake/asleep), and bounces and shakes with the laugh (laughShake);
  * every SANTA.sip.every s a sip: the right arm lifts the glass from the lap to the mouth and tilts it; each completed sip
    reddens the cheeks one step (SANTA.blush, fullAfterSips), kept per Christmas Eve in KitchenValues (keepState/loadState);
  * the left arm waves during a greeting; the glass is put away while he sleeps.
A turn by a about a web axis is a turn by -a about the same Unreal axis (x → X, y → Z, z → Y; the swap mirrors the sense).
"""
import math

import unreal as u

import player_parts as pp
import asset_reuse
from avatar_life import FnExpr
from build_network_peers import local_value
import river_fishing_input as inputs

MEL = u.MaterialEditingLibrary
ASSETS = u.EditorAssetLibrary
BODY = "/Game/Lunden/Generated/ChristmasEve/M_LundenSantaBody"
PAPER = "/Game/Lunden/Generated/ChristmasEve/M_LundenSantaBubble"
SAVE_SIPS = "l1007.santa.sips"    # SANTA keepState: { date, sips } (Återställ hemmet clears KitchenValues)
SAVE_VISIT = "l1007.santa.visit"  # the visit's civil date (year * 10000 + month * 100 + day)
DEG = 180.0 / math.pi
VARIABLES = ("HeadYaw", "HeadPitch", "HeadRoll", "Belly", "Shake", "Lingers", "PrevT", "Sip", "LeftX", "LeftZ", "RightX", "RightZ",
             "TorsoX", "TorsoZ", "GlassTilt", "Greeting")


# the body's material ------------------------------------------------------------------------------------------------------

def mapping(xf):
    """(ToLocal, ToWeb): 3x3 rows taking web metres in the body's frame to the mesh's local centimetres and back, from the
    zone actor's transform (the import corrects its axes on the actor, #2245)."""
    cols = []
    origin = u.MathLibrary.inverse_transform_location(xf, u.Vector(0, 0, 0))
    for wx, wy, wz in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        v = u.MathLibrary.inverse_transform_location(xf, u.Vector(wx * 100.0, wz * 100.0, wy * 100.0)) - origin
        cols.append((v.x, v.y, v.z))
    a = [[cols[c][r] for c in range(3)] for r in range(3)]
    det = (a[0][0] * (a[1][1] * a[2][2] - a[1][2] * a[2][1]) - a[0][1] * (a[1][0] * a[2][2] - a[1][2] * a[2][0])
           + a[0][2] * (a[1][0] * a[2][1] - a[1][1] * a[2][0]))
    if abs(abs(det) - 1e6) > 1e3:
        raise RuntimeError(f"santa_life: the body's zone transform is not a plain axis change (det {det})")
    inv = [[(a[(c + 1) % 3][(r + 1) % 3] * a[(c + 2) % 3][(r + 2) % 3] - a[(c + 1) % 3][(r + 2) % 3] * a[(c + 2) % 3][(r + 1) % 3]) / det
            for c in range(3)] for r in range(3)]
    return a, inv


def _m3(rows):
    return "float3x3(" + ", ".join(f"{v:.9f}" for row in rows for v in row) + ")"


def _rot():
    """three's Euler order YXZ (x pitch, y yaw, z roll): R = Ry Rx Rz, in the web frame."""
    return """float cx = cos(Pitch), sx = sin(Pitch), cy = cos(Yaw), sy = sin(Yaw), cz = cos(Roll), sz = sin(Roll);
float3x3 Rx = float3x3(1, 0, 0, 0, cx, -sx, 0, sx, cx);
float3x3 Ry = float3x3(cy, 0, sy, 0, 1, 0, -sy, 0, cy);
float3x3 Rz = float3x3(cz, -sz, 0, sz, cz, 0, 0, 0, 1);
float3x3 R = mul(Ry, mul(Rx, Rz));
"""


def bend_hlsl(L, to_local, to_web):
    """livingBodyMaterial's vertex shader: region weights from the rest position (santalife.js regionWeights), the head
    turned about the pivot, the belly pushed out radially and lifted by the shake. Returns the local offset (cm)."""
    G, P, B = L["region"], L["pivot"], L["bellyCentre"]
    return f"""float3 p = mul({_m3(to_web)}, Local);
float h = smoothstep({G['neckLow']}, {G['neckHigh']}, p.y);
float b = smoothstep({G['bellyLow']}, {G['bellyLow'] + G['bellyRamp']}, p.y) * (1.0 - smoothstep({G['bellyHigh'] - G['bellyRamp']}, {G['bellyHigh']}, p.y))
  * smoothstep({G['bellyZ0']}, {G['bellyZ1']}, p.z);
{_rot()}float3 pivot = float3({P[0]}, {P[1]}, {P[2]});
float3 t = lerp(p, mul(R, p - pivot) + pivot, h);
float2 radial = t.xz - float2({B[0]}, {B[1]});
t.xz += normalize(radial + float2(1e-5, 1e-5)) * Belly * b;
t.y += Shake * b;
return mul({_m3(to_local)}, t - p);
"""


def region_hlsl(L, to_web):
    """Per vertex: x the head weight (for the normal), y the cheek mask (updateBlush's rule on the rest position)."""
    G, K = L["region"], L["cheek"]
    return f"""float3 p = mul({_m3(to_web)}, Local);
float h = smoothstep({G['neckLow']}, {G['neckHigh']}, p.y);
float cheek = length(float3(abs(p.x) - {K['at'][0]}, p.y - {K['at'][1]}, p.z - {K['at'][2]})) < {K['radius']} ? 1.0 : 0.0;
return float2(h, cheek);
"""


def normal_hlsl(to_local, to_web):
    """beginnormal_vertex: objectNormal = normalize(mix(n, R n, head)), in the web frame, back to the mesh's local axes."""
    return f"""float3 n = normalize(mul({_m3(to_web)}, N));
{_rot()}float3 r = normalize(lerp(n, mul(R, n), Head));
return normalize(mul({_m3(to_local)}, r));
"""


def _expr(m, cls, x, y, **props):
    e = MEL.create_material_expression(m, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def _custom(m, x, y, name, code, inputs_, out_type):
    c = _expr(m, u.MaterialExpressionCustom, x, y)
    ins = []
    for n in inputs_:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", n)
        ins.append(ci)
    c.set_editor_property("inputs", ins)
    c.set_editor_property("output_type", out_type)
    c.set_editor_property("description", name)
    c.set_editor_property("code", code)
    return c


def _link(m, a, b, pin=""):
    if not MEL.connect_material_expressions(a, "", b, pin):
        raise RuntimeError(f"santa_life: could not connect {a.get_name()} to {b.get_name()}.{pin}")


def body_material(L, xf):
    """M_LundenSantaBody: the figure's vertex colours (roughness as the web's material), the cheeks lerped to Blush, and
    livingBodyMaterial's bend as World Position Offset with the head's normal turned with it."""
    to_local, to_web = mapping(xf)
    m = asset_reuse.fresh_material(BODY)
    m.set_editor_property("tangent_space_normal", False)
    params = {}
    y = 0
    for name in ("Yaw", "Pitch", "Roll", "Belly", "Shake"):
        params[name] = _expr(m, u.MaterialExpressionScalarParameter, -1400, y, parameter_name="Head" + name if name in ("Yaw", "Pitch", "Roll") else name,
                             default_value=0.0)
        y += 80
    blush = _expr(m, u.MaterialExpressionVectorParameter, -600, -300, parameter_name="Blush",
                  default_value=u.LinearColor(*L["blush"]["base"], 1.0))
    local = _expr(m, u.MaterialExpressionLocalPosition, -1400, 500)
    local.set_editor_property("included_offsets", u.PositionIncludedOffsets.EXCLUDE_OFFSETS)
    # World Position Offset
    bend = _custom(m, -1000, 300, "LundenSantaBend", bend_hlsl(L, to_local, to_web), ("Local", "Yaw", "Pitch", "Roll", "Belly", "Shake"),
                   u.CustomMaterialOutputType.CMOT_FLOAT3)
    _link(m, local, bend, "Local")
    for name in ("Yaw", "Pitch", "Roll", "Belly", "Shake"):
        _link(m, params[name], bend, name)
    to_world = _expr(m, u.MaterialExpressionTransform, -700, 300, transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                     transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    _link(m, bend, to_world)
    if not MEL.connect_material_property(to_world, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET):
        raise RuntimeError("santa_life: could not connect the bend")
    # per vertex: the head weight and the cheek mask
    region = _custom(m, -1000, 600, "LundenSantaRegion", region_hlsl(L, to_web), ("Local",), u.CustomMaterialOutputType.CMOT_FLOAT2)
    _link(m, local, region, "Local")
    vertex = _expr(m, u.MaterialExpressionVertexInterpolator, -800, 600)
    _link(m, region, vertex)
    head = _expr(m, u.MaterialExpressionComponentMask, -600, 600, r=True, g=False, b=False, a=False)
    cheek = _expr(m, u.MaterialExpressionComponentMask, -600, 700, r=False, g=True, b=False, a=False)
    _link(m, vertex, head)
    _link(m, vertex, cheek)
    # base colour: the vertex colour, the cheeks the blush colour
    vc = _expr(m, u.MaterialExpressionVertexColor, -600, -150)
    colour = _expr(m, u.MaterialExpressionLinearInterpolate, -300, -150)
    _link(m, vc, colour, "A")
    _link(m, blush, colour, "B")
    _link(m, cheek, colour, "Alpha")
    if not MEL.connect_material_property(colour, "", u.MaterialProperty.MP_BASE_COLOR):
        raise RuntimeError("santa_life: could not connect the colour")
    rough = _expr(m, u.MaterialExpressionConstant, -300, 0, r=float(L["roughness"]))
    MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    # the normal, turned with the head (world space)
    to_local_n = _expr(m, u.MaterialExpressionTransform, -1000, 900, transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
                       transform_type=u.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
    _link(m, _expr(m, u.MaterialExpressionVertexNormalWS, -1200, 900), to_local_n)
    turned = _custom(m, -700, 900, "LundenSantaNormal", normal_hlsl(to_local, to_web), ("N", "Head", "Yaw", "Pitch", "Roll"),
                     u.CustomMaterialOutputType.CMOT_FLOAT3)
    _link(m, to_local_n, turned, "N")
    _link(m, head, turned, "Head")
    for name in ("Yaw", "Pitch", "Roll"):
        _link(m, params[name], turned, name)
    normal_ws = _expr(m, u.MaterialExpressionTransform, -400, 900, transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                      transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    _link(m, turned, normal_ws)
    if not MEL.connect_material_property(normal_ws, "", u.MaterialProperty.MP_NORMAL):
        raise RuntimeError("santa_life: could not connect the normal")
    MEL.set_base_material_usage(m, u.MaterialUsage.MATUSAGE_NANITE, True)  # (the imported body may be a Nanite mesh)
    if errors := list(MEL.recompile_material(m) or []):
        raise RuntimeError(f"{BODY} failed to compile: {errors}")
    return m


def paper():
    """The bubble's white, unlit (greet.js: the page's bubble is white at any hour), as build_olof.py's."""
    m = asset_reuse.fresh_material(PAPER)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    white = _expr(m, u.MaterialExpressionConstant3Vector, -300, 0, constant=u.LinearColor(.85, .85, .85, 1))
    steady = _expr(m, u.MaterialExpressionMultiply, -100, 0)  # (the same white at any exposure)
    _link(m, white, steady, "A")
    _link(m, _expr(m, u.MaterialExpressionEyeAdaptationInverse, -300, 200), steady, "B")
    MEL.connect_material_property(steady, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    return m


# graphs ------------------------------------------------------------------------------------------------------------------

class _Fn:
    """FnExpr's graph interface on a player_parts Graph."""

    def __init__(self, g):
        self.g = g

    def f(self, path, pin="ReturnValue", **ins):
        return self.g.pure(path, result=pin, **ins)


def save_sips(bp, save_lib, save_class, maps):
    """SaveSips(): Santa.keepState ({ date, sips }) into the profile's KitchenValues, as SaveGifts does for the gifts."""
    g, _ = pp.function(bp, "SaveSips")
    g.branch(g.get("Loaded"))
    sg = u.load_class(None, save_class)
    saved = local_value(g, "Saved", pp.BP.get_object_reference_type(sg), g.pure(save_lib + ":LoadSave", result="Save"))
    g.branch(inputs.valid(g, saved))
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("PlayerId", save_class, saved), B=g.get("Profile")))
    g.run(maps + "Map_Add", TargetMap=g.get("KitchenValues", save_class, saved), Key=SAVE_SIPS, Value=g.op("Conv_IntToDouble", InInt=g.get("Sips")))
    g.run(maps + "Map_Add", TargetMap=g.get("KitchenValues", save_class, saved), Key=SAVE_VISIT, Value=g.op("Conv_IntToDouble", InInt=g.get("VisitDate")))
    g.run(save_lib + ":WriteSave", Save=saved)
    g.set("Saves", g.op("Add_IntInt", A=g.get("Saves"), B=1))


def restore_sips(g, saved, save_class, maps):
    """Santa.loadState, in RestoreGifts' chain: the sips and the visit's date (a stale date is reset by LifeTick)."""
    for key, var in ((SAVE_SIPS, "Sips"), (SAVE_VISIT, "VisitDate")):
        found = g.node_of(maps + "Map_Find", TargetMap=g.get("KitchenValues", save_class, saved), Key=key)
        g.set(var, g.op("Round", A=pp.out(found, "Value")))


def _rotator(g, rx_deg_web, rz_deg_web):
    """three's Euler XYZ (x, 0, z) as a Unreal rotator: Rz first, then Rx, each about the matching Unreal axis, mirrored."""
    rz = g.op("RotatorFromAxisAndAngle", Axis="0,1,0", Angle=rz_deg_web)
    rx = g.op("RotatorFromAxisAndAngle", Axis="1,0,0", Angle=rx_deg_web)
    return g.op("ComposeRotators", A=rz, B=rx)


def _relative_rotation(g, actor, rot):
    g.run("Actor:K2_SetActorRelativeRotation", g.get(actor), NewRelativeRotation=rot, bSweep=False, bTeleport=True)


def life_tick(bp, L, me):
    """LifeTick(Dt): Santa.update's pose after the state and the clock (T, PrevT) of this frame."""
    g, p = pp.function(bp, "LifeTick", [("Dt", pp.REAL)])
    g.branch(g.op("Greater_IntInt", A=g.get("State"), B=0))
    # a new Christmas Eve: the sips start again (Santa.update: visitKey !== dateKey)
    same = g.fork(g.branch(g.op("NotEqual_IntInt", A=g.get("VisitDate"), B=g.get("CivilDate"))), g.y + 300)
    g.set("VisitDate", g.get("CivilDate"))
    g.set("Sips", 0)
    g.set("SipInProgress", False)
    g.run(me + "SaveSips")
    _join(g, same)
    sleeping = local_value(g, "Asleep", pp.BOOL, g.op("EqualEqual_IntInt", A=g.get("State"), B=2))
    greeting = g.op("SelectFloat", A=g.op("FMax", A=g.get("Delivery"), B=0.0), B=0.0, bPickA=g.get("Delivering"))
    g.set("Greeting", greeting)
    greeting = g.get("Greeting")
    S = L["sip"]
    T, prev = g.get("T"), g.get("PrevT")
    phase = local_value(g, "Phase", pp.REAL, g.op("Multiply_DoubleDouble", A=g.op("Fraction", A=g.op("Divide_DoubleDouble", A=T, B=float(S["every"]))),
                                                   B=float(S["every"])))
    # the sips (Santa.update: a sip counts once it has passed its middle and ended)
    active = g.op("BooleanAND", A=g.op("Not_PreBool", A=sleeping), B=g.op("LessEqual_DoubleDouble", A=greeting, B=0.0))
    off = g.fork(g.branch(active), g.y + 300)
    off.set("SipInProgress", False)
    cycle = lambda v: g.op("FFloor", A=g.op("Divide_DoubleDouble", A=v, B=float(S["every"])))  # noqa: E731
    ended = g.op("BooleanOR", A=g.op("GreaterEqual_DoubleDouble", A=phase, B=float(S["seconds"])),
                 B=g.op("Greater_IntInt", A=cycle(T), B=cycle(prev)))
    nothing = g.fork(g.branch(g.op("BooleanAND", A=g.get("SipInProgress"), B=ended)), g.y + 300)
    g.set("SipInProgress", False)
    g.set("Sips", g.op("Min", A=g.op("Add_IntInt", A=g.get("Sips"), B=1), B=int(L["blush"]["fullAfterSips"])))
    g.set("SipsTaken", g.op("Add_IntInt", A=g.get("SipsTaken"), B=1))
    g.run(me + "SaveSips")
    _join(g, nothing)
    later = g.fork(g.branch(g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=phase, B=S["seconds"] / 2),
                                 B=g.op("Less_DoubleDouble", A=phase, B=float(S["seconds"])))), g.y + 300)
    g.set("SipInProgress", True)
    _join(g, later)
    _join(g, off)
    # where he looks (lookTarget): the visitor during and just after a greeting, else the TV while it is on
    H = L["head"]
    lingers = g.op("SelectFloat", A=float(H["watchPause"]), B=g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=g.get("Lingers"), B=p["Dt"])),
                   bPickA=g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=greeting, B=0.0), B=g.op("Not_PreBool", A=sleeping)))
    g.set("Lingers", lingers)
    viewer = g.op("BooleanOR", A=g.op("Greater_DoubleDouble", A=greeting, B=0.0), B=g.op("Greater_DoubleDouble", A=g.get("Lingers"), B=0.0))
    tv = g.get("Tv")
    tv_on = local_value(g, "TvOn", pp.BOOL, False)
    has_tv = g.fork(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=tv)), g.y + 300)
    setter = g.at(g.g.add_set_local_variable_node("TvOn"))
    g.step(setter)
    pp.feed(setter, "TvOn", g.get("Powered", pp.class_path("/Game/Lunden/Generated/LoungeTV/BP_LundenLoungeTV"), g.get("Tv")))
    _join(g, has_tv)
    eye = inputs.eye(g)
    target = g.op("SelectVector", A=eye, B=g.get("TvGaze"), bPickA=viewer)
    local = g.op("InverseTransformLocation", T=g.pure("Actor:GetTransform", g.get("Torso")), Location=target)
    lx, ly, lz = (pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=local), k) for k in ("X", "Y", "Z"))
    has = g.op("BooleanOR", A=viewer, B=tv_on)
    env = {"lx": lx, "ly": ly, "lz": lz, "has": has, "S": sleeping, "T": T, "Dt": p["Dt"], "G": greeting, "Phase": phase,
           "HY": g.get("HeadYaw"), "HP": g.get("HeadPitch"), "HR": g.get("HeadRoll")}
    Z, B, Q = L["sleep"], L["breath"], L["laugh"]
    consts = {"MY": H["maxYaw"], "MP": H["maxPitch"], "DRIFT": H["drift"], "RATE": H["rate"], "NE": Z["nodEvery"], "NS": Z["nodSnap"],
              "LEAN": Z["lean"], "ROLL": Z["roll"], "HD": Z["headDown"], "SD": Z["sagDrop"], "SHR": Z["headRoll"], "SHY": Z["headYaw"],
              "LS": Q["seconds"], "LHZ": Q["hz"], "BA": Q["bellyAmp"], "BOUNCE": Q["bounce"], "PI": math.pi,
              "AHZ": B["asleep"]["hz"], "AREST": B["asleep"]["rest"], "AAMP": B["asleep"]["amp"],
              "WHZ": B["awake"]["hz"], "WREST": B["awake"]["rest"], "WAMP": B["awake"]["amp"],
              "SE": S["seconds"], "ARM": S["arm"], "INWARD": S["inward"], "TILT": S["tilt"], "REST": L["armRest"],
              "WAVEX": L["wave"]["x"], "SWING": L["wave"]["swing"], "WHZW": L["wave"]["hz"], "DEG": DEG}
    for i, axis in enumerate("xyz"):
        consts["GR" + axis] = S["glassRest"][i]
        consts["GM" + axis] = S["glassMouth"][i]
    env.update(consts)
    v = FnExpr(_Fn(g), env).run("""
x = lx / 100
y = lz / 100
z = ly / 100
ty = select(has, clamp(atan2(x, z), 0 - MY, MY), 0)
tp = select(has, clamp(0 - atan2(y - 0.84, max(sqrt(x * x + z * z), 0.05)), 0 - MP, MP), 0)
ty2 = ty + sin(T * 0.37) * DRIFT
tp2 = tp + sin(T * 0.53 + 1) * DRIFT * 0.5
c = fmod(T, NE)
sagT = NE - NS
u = (c - sagT) / NS
us = clamp(u, 0, 1)
sm = us * us * (3 - 2 * us)
sag = select(c < sagT, (c / sagT) * (c / sagT), (1 - sm) - 0.12 * sin(PI * u))
lean = LEAN + 0.015 * sin(T * 0.31)
spitch = HD + SD * sag + 0.03 * sin(T * 0.47)
sroll = SHR + 0.05 * sin(T * 0.23)
wy = select(S, SHY, ty2)
wp = select(S, spitch, tp2)
wr = select(S, sroll, 0)
rate = select(S, 1.2, RATE)
k = 1 - exp(0 - max(0, Dt) * rate)
k2 = 1 - exp(0 - max(0, Dt) * 1.2)
ny = HY + (wy - HY) * k
np = HP + (wp - HP) * k
nr = HR + (wr - HR) * k2
lt = LS - G
lon = (not S) and G > 0 and G <= LS
shk = select(lon, sin(2 * PI * LHZ * lt) * sin(PI * lt / LS), 0)
bhz = select(S, AHZ, WHZ)
brest = select(S, AREST, WREST)
bamp = select(S, AAMP, WAMP)
bp = 2 * PI * bhz * T
wave = 0.5 + 0.5 * (sin(bp) + 0.22 * sin(2 * bp - 0.6)) / 1.22
belly = brest + bamp * wave + abs(shk) * BA
shake = shk * BOUNCE
on = (not S) and G <= 0 and Phase < SE
sp = sin(PI * Phase / SE)
sip = select(on, sp * sp, 0)
rx = REST - sip * ARM
rz = sip * INWARD
waving = (not S) and G > 0
lxr = select(waving, WAVEX, REST)
lzr = select(waving, sin(T * WHZW) * SWING, 0)
gx = GRx + (GMx - GRx) * sip
gy = GRy + (GMy - GRy) * sip
gz = GRz + (GMz - GRz) * sip
gt = sip * TILT
tx = select(S, 0 - lean, 0)
tz = select(S, ROLL, 0)
""")
    for var, key in (("HeadYaw", "ny"), ("HeadPitch", "np"), ("HeadRoll", "nr"), ("Belly", "belly"), ("Shake", "shake"), ("Sip", "sip"),
                     ("LeftX", "lxr"), ("LeftZ", "lzr"), ("RightX", "rx"), ("RightZ", "rz"), ("TorsoX", "tx"), ("TorsoZ", "tz"), ("GlassTilt", "gt")):
        g.set(var, v[key])
    deg = lambda name: g.op("Multiply_DoubleDouble", A=g.get(name), B=-DEG)  # noqa: E731  (mirrored: -a about the Unreal axis)
    # the figure on the sofa, the torso, the shoulders and the glass
    place = g.op("SelectVector", A=g.get("SleepAt"), B=g.get("SitAt"), bPickA=sleeping)
    yaw = g.op("SelectFloat", A=g.get("SleepYaw"), B=g.get("SitYaw"), bPickA=sleeping)
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Figure"), NewLocation=place, NewRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=yaw),
          bSweep=False, bTeleport=True)
    _relative_rotation(g, "Torso", _rotator(g, deg("TorsoX"), deg("TorsoZ")))
    _relative_rotation(g, "LeftArm", _rotator(g, deg("LeftX"), deg("LeftZ")))
    _relative_rotation(g, "RightArm", _rotator(g, deg("RightX"), deg("RightZ")))
    at = g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=v["gx"], B=100.0), Y=g.op("Multiply_DoubleDouble", A=v["gz"], B=100.0),
              Z=g.op("Multiply_DoubleDouble", A=v["gy"], B=100.0))
    g.run("Actor:K2_SetActorRelativeLocation", g.get("Glass"), NewRelativeLocation=at, bSweep=False, bTeleport=True)
    _relative_rotation(g, "Glass", g.op("RotatorFromAxisAndAngle", Axis="1,0,0", Angle=deg("GlassTilt")))
    hp = L["headPoint"]
    g.set("Head", g.op("TransformLocation", T=g.pure("Actor:GetTransform", g.get("Torso")),
                       Location=g.op("MakeVector", X=hp[0] * 100.0, Y=hp[2] * 100.0, Z=hp[1] * 100.0)))
    # the body's material (livingBodyMaterial's uniforms) and the cheeks (updateBlush)
    made = g.fork(g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("BodyMat")))), g.y + 300)
    node = g.node_of("PrimitiveComponent:CreateDynamicMaterialInstance", g.get("BodyMesh"), ElementIndex=0, SourceMaterial=g.get("BodyBase"))
    g.set("BodyMat", pp.out(node, "ReturnValue"))
    _join(g, made)
    mat = g.get("BodyMat")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=mat))
    for param, var in (("HeadYaw", "HeadYaw"), ("HeadPitch", "HeadPitch"), ("HeadRoll", "HeadRoll"), ("Belly", "Belly"), ("Shake", "Shake")):
        g.run("MaterialInstanceDynamic:SetScalarParameterValue", g.get("BodyMat"), ParameterName=param, Value=g.get(var))
    K = L["blush"]
    frac = g.op("FMin", A=1.0, B=g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("Sips")), B=float(K["fullAfterSips"])))
    rgb = [g.op("Add_DoubleDouble", A=float(K["base"][i]), B=g.op("Multiply_DoubleDouble", A=frac, B=float(K["red"][i] - K["base"][i]))) for i in range(3)]
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", g.get("BodyMat"), ParameterName="Blush",
          Value=g.op("MakeColor", R=rgb[0], G=rgb[1], B=rgb[2], A=1.0))


def _join(g, other):
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    pp.link(other.exec, pp.inp(node, "execute"))
