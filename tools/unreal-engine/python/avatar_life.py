"""#2671: avatar gaze, blinking, facial expressions, talking mouth & head motion, breathing, exertion flush/sheen,
cold breath vapour puffs, wetness/snow and outerwear on M_LundenLook, BPC_LundenLook and ABP_LundenLook.

All parameters come from tools/unreal-engine/avatar-life.json (generated from src/config.js and src/avatar*.js by
tools/unreal-engine/avatar-life.mjs). Imported by build_avatar_looks.py.
"""
import ast
import json
import math
from pathlib import Path

import unreal as u
import asset_reuse

M = "KismetMathLibrary:"
S = "KismetStringLibrary:"
A = "KismetArrayLibrary:"
SYS = "/Script/Engine.KismetSystemLibrary:"
MATS = u.MaterialEditingLibrary
ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()

SKY_CLASS = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
STEP_CLASS = "/Game/Lunden/Player/BPC_LundenStepSurface.BPC_LundenStepSurface_C"
PUFF_MATERIAL = "/Game/Lunden/Avatar/Looks/M_LundenBreathPuff"
PUFF_POOL = 4

# Axis mapping from web glTF (+X left, +Y up, +Z forward, metres) to SK_LundenLook bone space (cm).
# Interchange glTF import maps glTF (X, Y, Z) -> UE (X, -Z, Y) * 100 cm; verified in test_avatar_gaze_weather.py.
WEB_TO_BONE_X = "(X=100,Y=0,Z=0)"
WEB_TO_BONE_Y = "(X=0,Y=0,Z=100)"
WEB_TO_BONE_Z = "(X=0,Y=-100,Z=0)"


def load_life(repo: Path) -> dict:
    return json.loads((repo / "tools/unreal-engine/avatar-life.json").read_text(encoding="utf-8"))


class FnExpr:
    """Compile Python-like arithmetic lines into pure KismetMathLibrary nodes on a build_avatar_looks.Fn graph."""

    BIN = {ast.Add: "Add_DoubleDouble", ast.Sub: "Subtract_DoubleDouble",
           ast.Mult: "Multiply_DoubleDouble", ast.Div: "Divide_DoubleDouble"}
    CMP = {ast.Gt: "Greater_DoubleDouble", ast.GtE: "GreaterEqual_DoubleDouble",
           ast.Lt: "Less_DoubleDouble", ast.LtE: "LessEqual_DoubleDouble"}
    PYBIN = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
             ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b}
    PYCMP = {ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
             ast.Lt: lambda a, b: a < b, ast.LtE: lambda a, b: a <= b}

    def __init__(self, fn, env):
        self.fn, self.env = fn, dict(env)

    @staticmethod
    def const(v):
        return not hasattr(v, "try_create_connection")

    def k(self, name, **ins):
        return self.fn.f(M + name, **ins)

    def run(self, text):
        for line in [ln.split("#", 1)[0].strip() for ln in text.strip().splitlines()]:
            if line:
                name, expr = (s.strip() for s in line.split("=", 1))
                self.env[name] = self.ev(ast.parse(expr, mode="eval").body)
        return self.env

    def num(self, v):
        return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v

    def ev(self, n):
        if isinstance(n, ast.Constant):
            return n.value if isinstance(n.value, bool) else float(n.value)
        if isinstance(n, ast.Name):
            if n.id not in self.env:
                raise RuntimeError("FnExpr: unknown name " + n.id)
            return self.num(self.env[n.id])
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            v = self.ev(n.operand)
            return -v if self.const(v) else self.k("Multiply_DoubleDouble", A=v, B=-1.0)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            v = self.ev(n.operand)
            return (not v) if self.const(v) else self.k("Not_PreBool", A=v)
        if isinstance(n, ast.BinOp):
            a, b = self.ev(n.left), self.ev(n.right)
            if self.const(a) and self.const(b):
                return self.PYBIN[type(n.op)](a, b)
            return self.k(self.BIN[type(n.op)], A=a, B=b)
        if isinstance(n, ast.Compare):
            a, b = self.ev(n.left), self.ev(n.comparators[0])
            if self.const(a) and self.const(b):
                return self.PYCMP[type(n.ops[0])](a, b)
            return self.k(self.CMP[type(n.ops[0])], A=a, B=b)
        if isinstance(n, ast.BoolOp):
            vals = [self.ev(v) for v in n.values]
            op = "BooleanAND" if isinstance(n.op, ast.And) else "BooleanOR"
            acc = vals[0]
            for v in vals[1:]:
                acc = self.k(op, A=acc, B=v)
            return acc
        if isinstance(n, ast.Call):
            f, args = n.func.id, [self.ev(a) for a in n.args]
            folded = all(self.const(a) for a in args)
            if f in ("min", "max"):
                return (min if f == "min" else max)(*args) if folded else self.k("FMin" if f == "min" else "FMax", A=args[0], B=args[1])
            if f == "clamp":
                return min(max(args[0], args[1]), args[2]) if folded else self.k("FClamp", Value=args[0], Min=args[1], Max=args[2])
            if f == "pow":
                return args[0] ** args[1] if folded else self.k("MultiplyMultiply_FloatFloat", Base=args[0], Exp=args[1])
            if f == "exp":
                return math.exp(args[0]) if folded else self.k("Exp", A=args[0])
            if f == "sin":
                return math.sin(args[0]) if folded else self.k("Sin", A=args[0])
            if f == "cos":
                return math.cos(args[0]) if folded else self.k("Cos", A=args[0])
            if f == "sqrt":
                return math.sqrt(max(0.0, args[0])) if folded else self.k("Sqrt", A=args[0])
            if f == "abs":
                return abs(args[0]) if folded else self.k("Abs", A=args[0])
            if f == "atan2":
                return math.atan2(args[0], args[1]) if folded else self.k("Multiply_DoubleDouble", A=self.k("DegAtan2", Y=args[0], X=args[1]), B=math.pi / 180.0)
            if f == "fmod":
                return (args[0] % args[1]) if folded else self.k("FWrap", Value=args[0], Min=0.0, Max=args[1])
            if f == "wrap":
                return self.k("FWrap", Value=args[0], Min=args[1], Max=args[2])
            if f == "select":
                c, a, b = args
                if self.const(c):
                    return a if c else b
                return self.k("SelectFloat", A=a, B=b, bPickA=c)
            if f == "smooth":
                a, b, x = args
                inner = FnExpr(self.fn, {"a": a, "b": b, "x": x})
                return inner.run("t = clamp((x - a) / (b - a), 0, 1)\nr = t * t * (3 - 2 * t)")["r"]
            raise RuntimeError("FnExpr: unknown function " + f)
        raise RuntimeError("FnExpr: unsupported syntax " + ast.dump(n))


# Materials: M_LundenLook (color + roughness + WPO) and M_LundenBreathPuff ------------------------------------------

def _f(v):
    return f"{float(v):.6f}"


def _f3(arr):
    return f"float3({_f(arr[0])}, {_f(arr[1])}, {_f(arr[2])})"


def _custom_inputs(custom, names):
    ins = []
    for n in names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", n)
        ins.append(ci)
    custom.set_editor_property("inputs", ins)


def _age_look():
    """#2348: age's look constants (config.js AVATAR_AGE through avatar-parts.json `shape.ageLook`)."""
    parts = json.loads((Path(__file__).resolve().parents[1] / "avatar-parts.json").read_text(encoding="utf-8"))
    return parts["shape"]["ageLook"]


def _skin():
    """#2348: the skin's details (avatar-parts.json `skin`: src/avatarskinvar.js, src/avatarmakeup.js)."""
    parts = json.loads((Path(__file__).resolve().parents[1] / "avatar-parts.json").read_text(encoding="utf-8"))
    return parts["skin"]


def _look():
    """#2348: the top's pattern, the metal and the clear lenses (avatar-parts.json `look`)."""
    parts = json.loads((Path(__file__).resolve().parents[1] / "avatar-parts.json").read_text(encoding="utf-8"))
    return parts["look"]


def pattern_code():
    """#2348 src/avatarpattern.js patternShade on the top (region 1, not bare): stripes, checks, marl, two-tone sleeves as a
    function of the bind position, faded over the pixel footprint. ClothMetal.x = the pattern (src/avatarpattern.js
    effectivePattern: 0 under a worn jacket or coat, set by ColourLook); Torso = the vertex colour's red (suitRole 1).
    avatar-parts.mjs checks these formulas against the web's patternAt."""
    P = _look()["pattern"]
    ST, CK, MA, AL = P["stripe"], P["check"], P["marl"], P["alt"]
    return f"""int pat = (int)round(ClothMetal.x);
if (r == 1 && bare < 0.5 && pat >= 1 && pat <= 4) {{
  float3 pp = bindPos;
  float fp = max(length(ddx(pp)), length(ddy(pp)));
  float torso = Torso > 0.5 ? 1.0 : 0.0;
  float sx = pp.x >= 0.0 ? 1.0 : -1.0, rad = torso > 0.5 ? {_f(P['radius']['torso'])} : {_f(P['radius']['sleeve'])};
  float cxx = torso > 0.5 ? 0.0 : sx * {_f(P['shoulderX'])}, ang = atan2(pp.x - cxx, pp.z);
  float pw = 0.0, pk = 1.0;
  if (pat == 1) {{
    float per = {_f(ST['period'])}, du = {_f(ST['duty'])};
    float fd = 1.0 - smoothstep({_f(P['fade'][0])}, {_f(P['fade'][1])}, fp / per), sf = clamp(0.06 + 1.2 * fp / per, 0.0, 0.8), t0 = cos(3.14159265 * du);
    float a = smoothstep(t0 - sf, t0 + sf, cos(6.2831853 * pp.y / per));
    pw = (du + (a - du) * fd) * {_f(ST['strength'])};
  }} else if (pat == 2) {{
    float per = {_f(CK['period'])}, du = {_f(CK['duty'])};
    float n = max(1.0, floor(6.2831853 * rad / per + 0.5));
    float fd = 1.0 - smoothstep({_f(P['fade'][0])}, {_f(P['fade'][1])}, fp / per), sf = clamp(0.06 + 1.2 * fp / per, 0.0, 0.8), t0 = cos(3.14159265 * du);
    float a = smoothstep(t0 - sf, t0 + sf, cos(6.2831853 * pp.y / per)), b = smoothstep(t0 - sf, t0 + sf, cos(ang * n));
    pw = ({_f(CK['mean'])} + (max(a, b) - {_f(CK['mean'])}) * fd) * {_f(CK['strength'])};
    pk = 1.0 - {_f(CK['cross'])} * a * b * fd;
  }} else if (pat == 3) {{
    float a = sin({_f(MA['freq'][0][0])} * (0.8 * pp.x + 0.6 * pp.z) + 1.3) * sin({_f(MA['freq'][0][1])} * pp.y + 0.4);
    float b = sin({_f(MA['freq'][1][0])} * (0.6 * pp.x - 0.8 * pp.z) + 2.1) * sin({_f(MA['freq'][1][1])} * pp.y + 1.1);
    float nn = clamp({_f(MA['gain'])} * (0.6 * a + 0.4 * b), -1.0, 1.0) * (1.0 - smoothstep({_f(MA['fade'][0])}, {_f(MA['fade'][1])}, fp * {_f(max(MA['freq'][1]) / (2 * math.pi))}));
    pk = 1.0 + {_f(MA['contrast'])} * nn;
    c = lerp(c, dot(c, float3(0.3, 0.55, 0.15)).xxx, {_f(MA['desat'])});
  }} else {{
    pw = torso > 0.5 ? 0.0 : 1.0;
  }}
  float pl = dot(c, float3(0.3, 0.55, 0.15));
  float3 alt = pl > {_f(AL['split'])} ? c * {_f(AL['darker'])} : lerp(c, {_f3(AL['light'])}, {_f(AL['lightMix'])});
  c = lerp(c, alt, pw) * pk;
}}"""


def metal_code():
    """#2348 src/avatar.js: rings, bracelets and watch cases (facePart ring .. watchStrap - 1) in the look's metal
    (uRingColor = AVATAR_RING.colours[metal], linear; ClothMetal.y, out of range the first)."""
    M = _look()["metal"]
    lin = M["linear"]
    return f"""if (facePart > {M['parts'][0] - 0.5:.1f} && facePart < {M['parts'][1] + 0.5:.1f}) {{
  int mi = (int)round(ClothMetal.y);
  c = mi == 1 ? {_f3(lin[1])} : mi == 2 ? {_f3(lin[2])} : mi == 3 ? {_f3(lin[3])} : {_f3(lin[0])};
}}"""


def age_fold_code(out, p, smile, forms=None, scale="AgeA.x"):
    """#2348 src/avatarsculpt.js scAge (the face's folds, ageHeight): `out` = fold strength AgeA.x times the sum of the
    forms (soft ridges / grooves round a segment, avatarsculpt.js scSeg) at head-local `p` (x already |x|), deepening
    with the smile. Declares the forms' table in its own block. #2348: `forms` / `scale` for the other sculpted forms
    (the cheekbone and fine forms of scHeight, scale 1)."""
    forms = _age_look()["forms"] if forms is None else forms
    f0 = ", ".join(f"float4({_f(d)}, {_f(ax)}, {_f(ay)}, {_f(bx)})" for d, ax, ay, bx, by, s, g, s2 in forms)
    f1 = ", ".join(f"float4({_f(by)}, {_f(s)}, {_f(g)}, {_f(s2)})" for d, ax, ay, bx, by, s, g, s2 in forms)
    return f"""float {out} = 0.0;
{{
  static const float4 {out}F0[{len(forms)}] = {{{f0}}};
  static const float4 {out}F1[{len(forms)}] = {{{f1}}};
  float2 agp = {p};
  for (int agi = 0; agi < {len(forms)}; agi++) {{
    float2 pa = agp - {out}F0[agi].yz, ba = float2({out}F0[agi].w, {out}F1[agi].x) - {out}F0[agi].yz;
    float l = length(ba), sx = {out}F1[agi].y;
    float e;
    if (l < 1e-6) e = exp(-dot(pa, pa) / (sx * sx));
    else {{
      float t = dot(pa, ba) / (l * l), along = (t - saturate(t)) * l, n = (ba.x * pa.y - ba.y * pa.x) / l, w = n > 0.0 ? {out}F1[agi].w : sx;
      e = exp(-along * along / (sx * sx) - n * n / (w * w));
    }}
    {out} += {out}F0[agi].x * (1.0 + {out}F1[agi].z * {smile}) * e;
  }}
  {out} *= {scale};
}}"""


def age_local_code(hb):
    """#2348 src/avatarsculpt.js scLocal: the head-local bind position before the face's width warp (its x squeeze
    undone): agL = (x / k, y, z), agK = k."""
    W = _age_look()["warp"]
    y0, y1 = W["y"]
    z0, z1 = W["z"]
    fall = f"(1.0 - smoothstep({_f(y1)}, {_f(y0)}, agR.y))" if y0 > y1 else f"smoothstep({_f(y0)}, {_f(y1)}, agR.y)"
    return f"""float3 agR = bindPos - {_f3(hb)};
float agK = {_f(W['width'])} * (1.0 - {_f(W['narrow'])} * {fall} * smoothstep({_f(z0)}, {_f(z1)}, agR.z));
float3 agL = float3(agR.x / agK, agR.y, agR.z);"""


def skin_color_code(hb, fp, portrait=False):
    """#2348 the skin's details on the base colour, in the web's order (src/avatar.js: the eyeliner in the vertex colour,
    then skinShading's blush, the mascara, skinVarColor). SkinVar = (skin seed, skin tone, freckles, marks),
    SkinMake = (blotch, eye make-up, blush); Liner the eyeliner's weight per vertex (LundenAvatarLiner). Out-of-range
    values read as none, as the web's skinVarOf / makeupOf. #2348: with the web's skinShading (skin_shading_code) and
    the lip outline's colour edge (lip_blend_code)."""
    K = _skin()
    B, L, MS, SL = K["blush"], K["liner"], K["mascara"], K["slots"]
    rows = K["spots"]
    if portrait:  # The atlas mesh carries its own lid, socket, lip and nostril masks.
        lip_edge = shade_before = shade_after = ""
    else:
        shade_before, shade_after = skin_shading_code(hb)
        lip_edge = lip_blend_code(hb, fp)
    n = len(rows) * len(rows[0]) // 4
    table = ",\n".join(", ".join(f"float4({_f(row[i])}, {_f(row[i + 1])}, {_f(row[i + 2])}, {_f(row[i + 3])})"
                                  for i in range(0, len(row), 4)) for row in rows)
    counts = ", ".join(str(int(c)) for c in K["counts"])
    fs, ms, total = SL["freckles"], SL["marks"], SL["freckles"] + SL["marks"] + SL["flush"]
    ux, uy, uw, uh, uk = K["under"]
    bx, by = B["at"]
    brx, bry = B["r"]
    strength = ", ".join(_f(s) for s in B["strength"])
    return f"""int svEye = (int)round(SkinMake.y);
svEye = svEye > 0 && svEye < 4 ? svEye : 0;
int svBlush = (int)round(SkinMake.z);
svBlush = svBlush > 0 && svBlush < {len(B['strength'])} ? svBlush : 0;
float3 svQ = bindPos - {_f3(hb)};
if (svEye >= 2 && r == 0) c *= 1.0 - Liner * {_f(1 - L['colour'])}; // the eyeliner (src/avatarmakeup.js linerShade)
{lip_edge}
{shade_before}
if (svBlush > 0 && bare > 0.5 && headRole > 0.5) {{ // src/avatarmakeup.js blushGLSL
  static const float svStrength[{len(B['strength'])}] = {{{strength}}};
  float2 svB = float2((abs(svQ.x) - {_f(bx)}) / {_f(brx)}, (svQ.y - {_f(by)}) / {_f(bry)});
  float svA = exp(-dot(svB, svB)) * step({_f(B['z'])}, svQ.z);
  float3 svBl = c * {_f3(B['mul'])} + {_f3(B['linear'])} * {_f(B['tint'])};
  c = lerp(c, svBl, saturate(svA * svStrength[svBlush]));
}}
{shade_after}
if ((svEye == 1 || svEye == 3) && r == 9 && abs(facePart - {fp['eye']}.0) < 0.5) c = lerp(c, float3(0.012, 0.012, 0.012), {_f(MS['dark'])}); // mascara
int svSeed = (int)round(SkinVar.x);
svSeed = svSeed >= 0 && svSeed < {K['seeds']} ? svSeed : 0;
int svTone = clamp((int)round(SkinVar.y), 0, {K['tones'] - 1});
int svF = (int)round(SkinVar.z);
svF = svF > 0 && svF < {len(K['counts'])} ? svF : 0;
bool svM = SkinVar.w > 0.5 && SkinVar.w < 1.5, svBt = SkinMake.x > 0.5 && SkinMake.x < 1.5;
float svFp = length(fwidth(bindPos.xy)); // bind metres per pixel (src/avatarskinvar.js skinVarColor)
if ((svF > 0 || svM || svBt) && bare > 0.5 && headRole > 0.5 && abs(facePart - {fp['head']}.0) < 0.5 && r != 6) {{
  float svFront = smoothstep(0.02, 0.06, svQ.z);
  if (svFront > 0.0) {{
    static const int svCounts[{len(K['counts'])}] = {{{counts}}};
    static const float4 svSpots[{n}] = {{
{table}}};
    int svN = svCounts[svF], svRow = (svSeed * {K['tones']} + svTone) * {total};
    float3 svPig = float3(1.0, 1.0, 1.0), svTint = float3(1.0, 1.0, 1.0);
    for (int svI = 0; svI < {total}; svI++) {{
      float4 s = svSpots[svRow + svI];
      bool on = s.z > 0.0 && (svI < {fs} ? svI < svN : svI < {fs + ms} ? svM : svBt);
      if (!on) continue;
      float d = length(svQ.xy - s.xy);
      if (svI >= {fs + ms}) {{ // a soft flush zone
        svTint *= lerp(float3(1.0, 1.0, 1.0), {_f3(K['flushTint'])}, s.w * exp(-d * d / (s.z * s.z)));
      }} else {{ // a pigment spot: the edge widens to the pixel footprint, the strength keeps its area
        float mark = svI >= {fs} ? 1.0 : 0.0, w = max(s.z, svFp);
        float a = s.w * (s.z * s.z) / (w * w) * (1.0 - smoothstep(0.45 * w, w * 1.15, d));
        svPig *= lerp(float3(1.0, 1.0, 1.0), lerp({_f3(K['freckleTint'])}, {_f3(K['markTint'])}, mark), a);
      }}
    }}
    float2 svU = float2((abs(svQ.x) - {_f(ux)}) / {_f(uw)}, (svQ.y - {_f(uy)}) / {_f(uh)});
    svTint *= lerp(float3(1.0, 1.0, 1.0), {_f3(K['underTint'])}, (svBt ? {_f(uk)} : 0.0) * exp(-dot(svU, svU)));
    c *= lerp(float3(1.0, 1.0, 1.0), svPig * svTint, svFront);
  }}
}}"""


def liner_code(hb, fp):
    """#2348 the eyeliner's weight per vertex (src/avatarmakeup.js linerWeight about each eye's anchor, as the web darkens
    the lid margin's vertex colours; avatar-parts.mjs checks this formula against them): a vertex interpolator's input,
    so it runs per vertex and interpolates as the web's colours do."""
    L = _skin()["liner"]
    ax, ay = L["anchor"]
    R = L["r"]
    return f"""float m = floor(UV2.y + 0.001);
m -= step(511.5, m) * 512.0;
float facePart = m - step(255.5, m) * 256.0;
if ((int)round(UV0.x) != 0 || abs(facePart - {fp['eye']}.0) > 0.5) return 0.0;
float side = UV3.x >= {_f(hb[0])} ? 1.0 : -1.0;
float x = (UV3.x - side * {_f(ax)}) / {_f(L['warpWidth'])} * side, y = UV3.y - {_f(ay)};
float open = max(0.0, 1.0 - (x / {_f(R)}) * (x / {_f(R)}));
float inner = smoothstep({_f(-R)}, {_f(-R * L['inner'])}, x);
if (y >= 0.0) {{
  float wing = x > {_f(R)} ? x - {_f(R)} : 0.0, d = y - {_f(L['upperEdge'])} * open - {_f(L['rise'])} * wing;
  return inner * (1.0 - smoothstep(0.0, {_f(L['wing'])}, wing)) * (1.0 - smoothstep({_f(L['upper'][0])}, {_f(L['upper'][1])}, d));
}}
if (x > {_f(R)}) return 0.0;
return inner * {_f(L['lowerK'])} * (1.0 - smoothstep({_f(L['lower'][0])}, {_f(L['lower'][1])}, -y - {_f(L['lowerEdge'])} * open));"""


def _ss(e0, e1, x):
    """GLSL / JS smoothstep that also takes a falling edge (e0 > e1), written out so HLSL gets the same."""
    return f"smoothstep({_f(e0)}, {_f(e1)}, {x})" if e0 < e1 else f"(1.0 - smoothstep({_f(e1)}, {_f(e0)}, {x}))"


def lip_code(p):
    """#2348 src/avatarsculpt.js scLip: lpL = (signed distance outside the lip outline, the outline's edge weight) at
    head-local `p` (signed x)."""
    M = _age_look()["sculpt"]["mouth"]
    return f"""float2 lpP = {p};
float lpU = lpP.x / {_f(M['halfWidth'])}, lpE = max(0.0, 1.0 - lpU * lpU), lpSeam = {_f(M['seamY'])} + 0.0012 * lpU * lpU, lpK = pow(lpE, 0.7), lpAx = abs(lpP.x) - 0.007;
float lpUp = {_f(M['upper'])} * (0.75 + 0.3 * exp(-lpAx * lpAx / 0.000016)) * lpK, lpLo = {_f(M['lower'])} * lpK;
float2 lpL = float2(lpP.y > lpSeam ? lpP.y - lpSeam - lpUp : lpSeam - lpLo - lpP.y, lpE);"""


def sculpt_height_code(out, p, smile):
    """#2348 src/avatarsculpt.js scHeight at head-local `p` (signed x): `out` = (the cheekbone forms, the fine forms + the
    age folds + the lip border's roll)."""
    K = _age_look()["sculpt"]
    r, rs, off = K["lip"]["roll"]
    return f"""float2 {out};
{{
  {lip_code(p)}
  float2 shP = float2(abs({p}.x), {p}.y);
  {age_fold_code('shForm', 'shP', smile, K['form'], '1.0')}
  {age_fold_code('shFine', 'shP', smile, K['fine'], '1.0')}
  {age_fold_code('shAge', 'shP', smile)}
  float shRoll = (lpL.x - {_f(off)}) / {_f(rs)};
  {out} = float2(shForm, shFine + shAge + {_f(r)} * exp(-shRoll * shRoll) * smoothstep(0.0, 0.25, lpL.y));
}}"""


def age_bump_code(hb, fp):
    """#2348 src/avatarsculpt.js: the sculpted forms bend the shading normal (an analytic height, forward differences in
    bind metres, faded by the pixel footprint and towards the face's sides): the cheekbone forms (faded by fade.form),
    the fine forms, the lip border's roll and age's folds (faded by fade.fine). Sets agOn, agBumpG (the height's slope
    along the head's x / y), agH (the fine height) and agBumpW (its weight) for the cavity."""
    A = _age_look()
    c0, c1 = A["fadeFine"]
    d0, d1 = A["sculpt"]["fadeForm"]
    f0, f1 = A["front"]
    e = 0.0003
    return f"""float agBumpW = 0.0, agH = 0.0;
bool agOn = false;
float2 agBumpG = float2(0.0, 0.0);
if (bare > 0.5 && headRole > 0.5 && (abs(facePart - {fp['head']}.0) < 0.5 || abs(facePart - {fp['cowlHide']}.0) < 0.5)) {{
  {age_local_code(hb)}
  float agFp = max(length(ddx(bindPos)), length(ddy(bindPos)));
  float agFront = smoothstep({_f(f0)}, {_f(f1)}, agL.z / max(0.001, length(agL.xz)));
  float2 agW = float2(1.0 - smoothstep({_f(d0)}, {_f(d1)}, agFp), 1.0 - smoothstep({_f(c0)}, {_f(c1)}, agFp)) * agFront;
  if (agW.x > 0.0) {{
    float agS = saturate(ExprSmile);
    {sculpt_height_code('agH0', 'agL.xy', 'agS')}
    {sculpt_height_code('agHx', f'(agL.xy + float2({_f(e)}, 0.0))', 'agS')}
    {sculpt_height_code('agHy', f'(agL.xy + float2(0.0, {_f(e)}))', 'agS')}
    agOn = true;
    agH = agH0.y;
    agBumpW = agW.y;
    agBumpG = float2(dot(agHx - agH0, agW) / agK, dot(agHy - agH0, agW)) / {_f(e)};
  }}
}}"""


def nose_cavity_code(hb):
    """#2348 src/avatarnose.js noseCavity: nsC = (0 … 1 in the nostrils, in the alar crease) at the bind position."""
    K = _skin()["shading"]["nostril"]
    W = _age_look()["warp"]
    _, ax, ay, bx, by, ra, rb = K["ala"][:7]
    O = K["nostril"]
    _, cr, cw = K["crease"]
    y0 = min(O[2] - O[4], by - rb, ay - ra) - 0.003
    y1 = max(ay + ra, by + rb) + 0.004
    x1 = ax + ra + 0.004
    return f"""float2 nsC = float2(0.0, 0.0);
{{
  float3 nq = bindPos - {_f3(hb)};
  if (!(nq.z < 0.0 || nq.y < {_f(y0)} || nq.y > {_f(y1)} || abs(nq.x) > {_f(x1)})) {{
    nq.x /= {_f(W['width'])} * (1.0 - {_f(W['narrow'])} * (1.0 - {_ss(W['y'][1], W['y'][0], 'nq.y')}) * {_ss(W['z'][0], W['z'][1], 'nq.z')});
    float2 p = float2(abs(nq.x), nq.y), a = float2({_f(ax)}, {_f(ay)}), ab = float2({_f(bx - ax)}, {_f(by - ay)});
    float t = clamp(dot(p - a, ab) / dot(ab, ab), 0.0, 1.0), rad = lerp({_f(ra)}, {_f(rb)}, t);
    float2 d = p - a - ab * t;
    float rr = length(d) / rad, up = smoothstep(-0.2, 0.6, (d.x + d.y) / (rad * 1.414214));
    float rn = length(float2((p.x - {_f(O[1])}) / {_f(O[3])}, (p.y - {_f(O[2])}) / {_f(O[4])}));
    float nostril = rn < 1.0 ? (1.0 - rn * rn) * (1.0 - rn * rn) : 0.0;
    float cz = (rr - {_f(cr)}) / {_f(cw)};
    nsC = float2(nostril, exp(-cz * cz) * up);
  }}
}}"""


def skin_shading_code(hb):
    """#2348 src/avatar.js skinShading on bare skin: returns (before, after) the make-up's blush. The face: warm cheeks,
    nose tip, lip surround and ears in the tone's undertone (avatartone.js uSkBlush, by SkinVar.y), the nostrils'
    hollow, darker eye sockets; after the blush the shadow under the jaw and in the ears. Hands (vertex colour g, the
    suit's red hands and knees, above `handFrom` m of bind height: a *guess* that parts the hands from the knees and
    feet) and the other bare limbs get their small tints."""
    K = _skin()["shading"]
    S = K["nostril"]["shade"]
    blush = ", ".join(_f3(b) for b in K["blush"])

    def area(name, a):
        x, y, z, r, k = a[:5]
        wide = a[5] if len(a) > 5 else 1
        dx = f"(abs(skQ.x) - {_f(x)})" if x else "skQ.x"
        return f"float2 {name}D = float2({dx} / {_f(wide)}, skQ.y - {_f(y)});\nfloat {name} = {_f(k)} * exp(-dot({name}D, {name}D) / {_f(r * r)}) * step({_f(z)}, skQ.z);"
    u0, u1, u2 = K["under"]
    e0, e1, e2 = K["ear"]
    before = f"""float3 skUnder = float3(1.0, 1.0, 1.0);
if (bare > 0.5) {{
  float3 skTone = float3(1.0, 1.0, 1.0);
  if (headRole > 0.5) {{
    static const float3 skBlush[{len(K['blush'])}] = {{{blush}}};
    float3 skQ = bindPos - {_f3(hb)};
    {area('skCheek', K['cheek'])}
    {area('skNose', K['nose'])}
    {area('skLip', K['lipRim'])}
    {area('skSocket', K['eye'])}
    {nose_cavity_code(hb)}
    skTone *= 1.0 - {_f(S['nostril'])} * pow(nsC.x, {_f(S['nostrilPower'])});
    float skUnderK = {_f(u2)} * (1.0 - smoothstep({_f(u0)}, {_f(u1)}, skQ.y));
    float skEar = {_f(e2)} * smoothstep({_f(e0)}, {_f(e1)}, abs(skQ.x)) * (1.0 - smoothstep(0.0, 0.03, skQ.z));
    skTone *= lerp(float3(1.0, 1.0, 1.0), skBlush[clamp((int)round(SkinVar.y), 0, {len(K['blush']) - 1})], saturate(skCheek + skNose + skLip + skEar * 0.5));
    skTone *= lerp(float3(1.0, 1.0, 1.0), {_f3(K['socket'])}, saturate(skSocket));
    skUnder = lerp(float3(1.0, 1.0, 1.0), {_f3(K['underTint'])}, saturate(skUnderK + skEar * 0.4));
  }} else skTone = VColor.g > 0.5 && bindPos.y > {_f(HAND_FROM)} ? {_f3(K['hand'])} : {_f3(K['limb'])};
  c *= skTone;
}}"""
    return before, "c *= skUnder;"


def lip_blend_code(hb, fp):
    """#2348 src/avatarsculpt.js: the lip outline's soft colour edge (part skin colour on the lip's edge, part lip colour
    on the skin round it), before the skin shading."""
    K = _age_look()["sculpt"]["lip"]
    sk, sk_in, lp, lp_out = K["blend"]
    T = _skin()["shading"]["lipTint"]
    return f"""if (headRole > 0.5 && abs(facePart - {fp['cowlHide']}.0) < 0.5 && (bare > 0.5 || r == 6)) {{
  {age_local_code(hb)}
  {lip_code('agL.xy')}
  float lbE = smoothstep(0.0, 0.3, lpL.y);
  float3 lbT = {_f3(T)};
  if (bare > 0.5) c = lerp(c, (c * 0.65 + lbT * 0.35) * 0.92, {_f(lp)} * lbE * (1.0 - smoothstep(0.0, {_f(lp_out)}, lpL.x)));
  else c = lerp(c, max((c / 0.92 - lbT * 0.35) / 0.65, float3(0.0, 0.0, 0.0)), {_f(sk)} * lbE * smoothstep({_f(-sk_in)}, 0.0, lpL.x));
}}"""


HAND_FROM = 0.6  # m of bind height: the hands (0.7 … 0.95) above, the knees and feet (below 0.55) under it (*guess*)


def age_color_code(hb, fp_head):
    """#2348 src/avatarage.js ageColor: the face's folds darken the skin a little (their grooves, src/avatarsculpt.js
    scAge), the bag under the eyes is faintly tinted, and the hair, beard and brows get grey and white strands (more at
    the temples and round the mouth). AgeA = (fold, grey, matte), AgeB = (bag, white, temple), AgeSeed the strands'
    phase; all 0 is young. The folds also bend the normal (LundenAvatarFlyawayNormal) and take ambient light from their
    hollows (LundenAvatarCavity)."""
    A = _age_look()
    bx, by, bw, bh = A["bag"]
    _, t0, t1, ty, tw = A["temple"]
    cell = A["cell"]
    return f"""float agFp = length(fwidth(bindPos));
if (AgeB.z > 0.0) {{
  float3 agQ = bindPos - {_f3(hb)};
  if (bare > 0.5 && headRole > 0.5 && abs(facePart - {fp_head}.0) < 0.5 && r != 6) {{
    {age_local_code(hb)}
    float agFront = smoothstep(0.02, 0.06, agL.z) * (1.0 - smoothstep(0.0015, 0.006, agFp));
    float2 agP = float2(abs(agL.x), agL.y);
    {age_fold_code('agHc', 'agP', 'saturate(ExprSmile)')}
    float agG = saturate(-agHc / {_f(A['shadeDepth'])}); // groove depth 0 … 1
    float2 agB = float2((agP.x - {_f(bx)}) / {_f(bw)}, (agP.y - {_f(by)}) / {_f(bh)});
    float3 agTone = lerp(float3(1.0, 1.0, 1.0), float3(1.0, 1.0, 1.0) - {_f(A['shade'])} * float3(0.55, 0.7, 0.62) * agG, agFront);
    agTone *= lerp(float3(1.0, 1.0, 1.0), {_f3(A['bagTint'])}, {_f(A['bagK'])} * AgeB.x * exp(-dot(agB, agB)) * agFront);
    c *= agTone;
  }} else if (AgeA.y + AgeB.z > 0.0 && (r == 3 || r == 8 || r == 9)) {{
    bool agBeard = r == 8, agBrow = r == 9;
    float agTy = (agQ.y - {_f(ty)}) / {_f(tw)}, agMy = (agQ.y - 0.04) / 0.035; // (squared by hand: HLSL pow of a negative base is NaN)
    float agTemple = smoothstep({_f(t0)}, {_f(t1)}, abs(agQ.x)) * exp(-agTy * agTy);
    float agMouth = agBeard ? {_f(A['mouth'])} * exp(-agMy * agMy) : 0.0;
    float3 agC = floor((bindPos + {_f(cell * 0.3)} * sin(bindPos.yzx * {_f(1.0 / cell * 0.9)})) / float3({_f(cell)}, {_f(cell * A['stretch'])}, {_f(cell)}));
    float agN = frac(sin(dot(agC, float3(12.9898, 78.233, 37.719)) + AgeSeed * 91.7) * 43758.5453);
    float agN2 = frac(sin(dot(agC, float3(39.346, 11.135, 83.155)) + AgeSeed * 53.1) * 24634.6345);
    float agFrac = saturate(AgeA.y * (agBrow ? {_f(A['brow'])} : 1.0) + AgeB.z * agTemple + agMouth * AgeA.y);
    float agFar = smoothstep({_f(cell * 0.4)}, {_f(cell * 1.2)}, agFp);
    float agGrey = lerp(1.0 - smoothstep(agFrac - 0.12, agFrac + 0.12, agN), agFrac, agFar);
    float agW = saturate(AgeB.y * 1.4 - 0.2 + (agN2 - 0.5) * 0.7);
    float3 agTone = {_f3(A['warm'])} * lerp({_f(A['tone'][0])}, {_f(A['tone'][1])}, agW) * (0.9 + 0.2 * agN2);
    c = lerp(c, agTone, agGrey * {_f(A['strength'])} * (agBrow ? 0.9 : 1.0));
  }}
}}"""


def _scalar_param(mat, name, default, x, y):
    p = MATS.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
    p.set_editor_property("parameter_name", name)
    p.set_editor_property("default_value", float(default))
    return p


def _vector_param(mat, name, rgba, x, y):
    p = MATS.create_material_expression(mat, u.MaterialExpressionVectorParameter, x, y)
    p.set_editor_property("parameter_name", name)
    p.set_editor_property("default_value", u.LinearColor(*rgba))
    return p


def wind_code(life):
    """#2348: the sway of long hair, the bun and the hem, at the end of the WPO node: the springs' offsets
    (SwayHair / SwayBun / SwayHem, the figure's own motion: BPC_LundenLook.StepSway, src/avatarsway.js) plus the wind's
    target per group (src/avatarwind.js stepWind: src/sitewind.js siteWindOffset at the bone, the steady push and the
    lift), in the bone's bind frame, held between the springs' walls (AVATAR_SWAY min / max) and laid on the vertices as
    src/avatarsway.js swayGLSL does: only outwards, so nothing goes into the body.
    WindState = (downwind x, downwind z (Unreal Y), power), WindHead = (head x, z in m, 1 without a hat),
    WindTorso = (torso x, z in m)."""
    W, HB, TB = life["wind"], life["bind"]["head"], life["bind"]["torso"]
    K, SH = life["skirt"], life["bind"]["hips"][1]
    S, groups = W["site"], W["groups"]
    rows = [groups[n] for n in ("hair", "bun", "hem")]
    column = lambda key: "{" + ", ".join(_f(g[key]) for g in rows) + "}"  # noqa: E731
    walls = [life["sway"][n] for n in ("hair", "bun", "hem")]
    wall = lambda key: "{" + ", ".join(_f3(g[key]) for g in walls) + "}"  # noqa: E731
    return f"""float3 wo[3] = {{SwayHair.xyz, SwayBun.xyz, SwayHem.xyz}};
float3 wMin[3] = {wall('min')}; float3 wMax[3] = {wall('max')};
if (WindState.z > 0.0001) {{
  float wW[3] = {column('weight')}; float wF[3] = {column('flutter')}; float wQ[3] = {column('freq')};
  float wS[3] = {column('steady')}; float wL[3] = {column('lift')}; float wM[3] = {column('max')}; float wD[3] = {column('seed')};
  float2 dir = WindState.xy;
  float power = WindState.z;
  for (int i = 0; i < 3; i++) {{
    float2 a2 = i == 2 ? WindTorso.xy : WindHead.xy;
    float3 bx = i == 2 ? TorsoX.xyz : HeadX.xyz;
    float3 bz = i == 2 ? TorsoZ.xyz : HeadZ.xyz;
    float ph = a2.x * {_f(S['phase'][0])} + a2.y * {_f(S['phase'][1])};
    float gust = {_f(1 - S['gust']['depth'])} + {_f(S['gust']['depth'])} * sin(Time * {_f(S['gust']['freq'])} - dot(a2, dir) * {_f(S['gust']['wave'])});
    float s = sin(Time * wQ[i] + ph) + {_f(S['harmonic'])} * sin(Time * wQ[i] * 2.37 + ph * 1.7);
    float c = sin(Time * wQ[i] * 0.71 + ph + 1.3);
    float al = ({_f(S['lean'])} + s) * wW[i] * gust;
    float sd = {_f(S['side'])} * c * wW[i] * gust;
    float fp = min(power, {_f(S['flutterCap'])});
    float seed = wD[i] + a2.x * 0.7;
    float2 o = float2(dir.x * al - dir.y * sd, dir.y * al + dir.x * sd) * power
      + wF[i] * fp * float2(sin(Time * {_f(S['flutterFreq'])} + seed), cos(Time * {_f(S['flutterFreq'])} * 1.13 + seed * 1.31));
    float l = length(o);
    if (l > {_f(S['max'])}) o *= {_f(S['max'])} / l;
    o += dir * wS[i] * power;
    l = length(o);
    if (l > wM[i]) o *= wM[i] / l;
    float3 w3 = float3(o, 0.0);
    wo[i] += float3(dot(w3, normalize(bx)), min(wM[i], wL[i] * length(o)), dot(w3, normalize(bz)));
  }}
}}
for (int j = 0; j < 3; j++) wo[j] = clamp(wo[j], wMin[j], wMax[j]);
if (dot(wo[0], wo[0]) + dot(wo[1], wo[1]) + dot(wo[2], wo[2]) > 1e-10) {{
  if (abs(facePart - {life['bind']['faceParts']['hair']}.0) < 0.5) {{
    float sy = p0.y - {_f(HB[1] + W['hairY'])};
    float sw = pow(saturate(-sy / {_f(W['hairDepth'])}), 1.6) * WindHead.z;
    float3 bc = float3({_f(HB[0])}, {_f(HB[1] + W['bun'][0])}, {_f(HB[2] + W['bun'][1])});
    float bw = 1.0 - smoothstep({_f(W['bunRadius'][0])}, {_f(W['bunRadius'][1])}, distance(p0, bc));
    float2 hn = normalize(p0.xz - float2({_f(HB[0])}, {_f(HB[2])}) + float2(0.0, -0.0001));
    float2 bn = normalize(p0.xz - bc.xz + float2(0.0, -0.0001));
    float3 hs = wo[0] * sw;
    float3 bs = wo[1] * bw * WindHead.z;
    dHead.xz += hn * max(0.0, dot(hn, hs.xz)) + bn * max(0.0, dot(bn, bs.xz));
    dHead.y += max(0.0, hs.y) + max(0.0, bs.y);
  }}
  if (Hem > 0.9) {{
    float2 en = normalize(p0.xz + float2(0.0, 0.0001));
    float hw = 1.0 - smoothstep({_f(W['hemFade'][0])}, {_f(W['hemFade'][1])}, p0.y - {_f(TB[1])});
    dTorso.xz += en * max(0.0, dot(en, wo[2].xz)) * hw;
  }} else if (Hem > 0.2) {{
    // the skirt / dress (avatar-parts.mjs: b 0.5) flares with the hem's spring as src/avatarskirt.js skirtGLSL: by the
    // square of the thighs' share (0 at the waist, 1 from the hip crease down; lower at the back), only outwards
    float2 kn = normalize(p0.xz + float2(0.0, 0.0001));
    float kFront = 0.5 + 0.5 * p0.z / max(length(p0.xz), 0.0001);
    float kS = 1.0 - smoothstep(lerp({_f(SH + K['ramp']['back'])}, {_f(SH + K['ramp']['front'])}, kFront), {_f(SH + K['ramp']['start'])}, p0.y);
    dTorso.xz += kn * max(0.0, dot(kn, wo[2].xz)) * {_f(K['sway'])} * kS * kS;
  }}
}}"""


FLY_SIGN = -1.0  # which way the ribbon's sides open (the triangles face the camera): checked by test_peer_flyaway.py


def _fly_head(life):
    """The hair centre's bind (src/avatar.js flyBind: bindAt('head') + AVATAR_HAIR.centre), web metres."""
    HB, c = life["bind"]["head"], life["flyaway"]["centre"]
    return [HB[0] + c[0], HB[1] + c[1], HB[2] + c[2]]


def _fly_test(life):
    FP = life["bind"]["faceParts"]
    return f"""float flyCode = round(UV1.y / 8.0);
bool isFly = flyCode > 0.5 && (abs(facePart - {FP['hair']}.0) < 0.5 || abs(facePart - {FP['cowlHide']}.0) < 0.5);"""


def fly_code(life):
    """#2348: the flyaway hairs (src/avatarflyaway.js flyBind / flyProject). avatar-parts.mjs packs UV1.y = 8 * (kind +
    4 * axis) + side * (1 + width jitter) and UV2.x = t + 2 * strand, and stands each side `bake` m off the centre line
    (UV3 / UV0.y keep it); here the sides go back onto it, the tips follow the hair's spring (SwayHair plus the wind)
    outwards only, and the ribbon opens towards the camera to the strand's real half-width, which Unreal's temporal AA
    resolves as the web's alpha-to-coverage does (the web's least drawn width of ~1 px is not carried). Head strands
    (kind 1) close under a hat (WindHead.z 0), every strand beyond `fade` m; FlyOn 0 closes them all (tests).
    Returns code that sets flyOpen (world cm, added to the WPO)."""
    F = life["flyaway"]
    w0, w1 = F["width"]
    f0, f1 = F["fade"]
    return f"""float3 flyOpen = float3(0.0, 0.0, 0.0);
{_fly_test(life)}
if (isFly) {{
  float flyAxis = step(3.5, flyCode);
  float flyK = flyCode - 4.0 * flyAxis;
  float fa = UV1.y - 8.0 * flyCode;
  float fSide = fa < 0.0 ? -1.0 : 1.0;
  float fJit = abs(fa) - 1.0;
  dHead -= flyAxis > 0.5 ? float3(0.0, fSide * {_f(F['bake'])}, 0.0) : float3(fSide * {_f(F['bake'])}, 0.0, 0.0);
  float fk = floor(UV2.x * 0.5);
  float ft = UV2.x - 2.0 * fk;
  float3 rn = normalize(p0 + dHead - {_f3(_fly_head(life))} + float3(0.0, 0.0, 0.0001));
  float3 fd = wo[0] * ft * ft * {_f(F['flutter'])} * (0.6 + 0.8 * frac(fk * 0.618034)) * (flyK > 2.5 ? 0.3 : 1.0);
  dHead += fd - rn * min(0.0, dot(fd, rn));
  float dist = length(CamRel);
  float on = FlyOn * (flyK < 1.5 ? step(0.5, WindHead.z) : 1.0) * (1.0 - smoothstep({_f(f0 * 100)}, {_f(f1 * 100)}, dist));
  float hw = lerp({_f(w0)}, {_f(w1)}, ft) * (0.7 + 0.6 * fJit);
  float3 fT = normalize(TangentWS + float3(0.0, 0.0, 0.000001));
  float3 fS = cross(fT, CamRel / max(dist, 0.001));
  float sl = length(fS);
  fS = sl > 0.0001 ? fS / sl : float3(0.0, 0.0, 1.0);
  flyOpen = fS * (fSide * {_f(FLY_SIGN)} * hw * 100.0 * on);
}}"""


def fly_normal_code(life):
    """#2348: a flyaway is lit like the hair it leaves (src/avatarflyaway.js flyProject's vNormal): out from the hair
    centre, a quarter towards the viewer across the strand; the tangent-space normal for M_LundenLook's Normal (the
    strand's own NORMAL is its tangent). #2348: age's folds bend the face's normal (age_bump_code); everything else
    keeps (0, 0, 1)."""
    HB, FP = life["bind"]["head"], life["bind"]["faceParts"]
    return f"""float m = floor(UV2.y + 0.001);
float headRole = step(511.5, m);
m -= headRole * 512.0;
float bare = step(255.5, m);
float facePart = m - bare * 256.0;
float3 bindPos = float3(UV3.x, UV3.y, UV0.y);
{_fly_test(life)}
if (!isFly) {{
  {age_bump_code(HB, FP)}
  if (!agOn) return float3(0.0, 0.0, 1.0);
  float3 agG = agBumpG.x * normalize(HeadX.xyz) + agBumpG.y * normalize(HeadY.xyz);
  float3 agT = mul(Parameters.TangentToWorld, agG); // (world to tangent space, as below)
  return normalize(float3(-agT.xy, 1.0));
}}
float3 o = float3(UV3.x, UV3.y, UV0.y) - {_f3(_fly_head(life))};
float3 fR = normalize(HeadX.xyz * o.x + HeadY.xyz * o.y + HeadZ.xyz * o.z + float3(0.0, 0.0, 0.0001));
float3 fT = normalize(TangentWS + float3(0.0, 0.0, 0.000001));
float3 fV = normalize(CamVec);
float3 n = normalize(fR + normalize(fV - fT * dot(fV, fT) + float3(0.0, 0.0, 0.00001)) * 0.25);
return normalize(mul(Parameters.TangentToWorld, n));"""


def cavity_code(life):
    """#2348 src/avatarsculpt.js scCav for age's folds: 1 − clamp(cavity · 1000 · groove depth · weight, 0, 0.5) as the
    ambient occlusion (the web takes that share of the indirect diffuse light)."""
    HB, FP = life["bind"]["head"], life["bind"]["faceParts"]
    return f"""float m = floor(UV2.y + 0.001);
float headRole = step(511.5, m);
m -= headRole * 512.0;
float bare = step(255.5, m);
float facePart = m - bare * 256.0;
float3 bindPos = float3(UV3.x, UV3.y, UV0.y);
{age_bump_code(HB, FP)}
float ao = 1.0 - clamp({_f(_age_look()['cavity'] * 1000)} * max(-agH, 0.0) * agBumpW, 0.0, 0.5);
if (bare > 0.5 && headRole > 0.5 && abs(facePart - {FP['head']}.0) < 0.5) {{ // #2348 src/avatarnose.js: less ambient light in the nostrils and the crease
  {nose_cavity_code(HB)}
  ao *= 1.0 - {_f(_skin()['shading']['nostril']['shade']['ambient'][0])} * nsC.x - {_f(_skin()['shading']['nostril']['shade']['ambient'][1])} * nsC.y;
}}
return ao;"""


def build_look_material(mat_path, region_params, life, social_kiss):
    """M_LundenLook: region colours + wet/snow/exertion BaseColor & Roughness + blink/gaze/mouth/expr/chest WPO."""
    mat = ASSETS.load_asset(mat_path) if ASSETS.does_asset_exist(mat_path) else None
    if mat is None:  # (an existing one is filled anew: the pieces and the component keep their reference)
        folder, name = mat_path.rsplit("/", 1)
        mat = TOOLS.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    else:
        MATS.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    # #2348: the pieces' morph targets (grips, body build, hair length); without the flag a cooked game and a test
    # editor draw every piece with the default material
    mat.set_editor_property("used_with_morph_targets", True)

    # #3100: four UV sets at most. A skeletal mesh keeps MAX_TEXCOORDS = 4 and the GPU-skin vertex factory refuses a
    # material reading a fifth, which left this material without shaders and hung the cook. avatar-parts.mjs packs
    # UV0 = (region, bind z), UV1 = (red, green), UV2 = (blue, packed meta + mouth / 2), UV3 = (bind x, bind y).
    uvs = []
    for idx in range(4):
        tc = MATS.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1200, idx * 70)
        tc.set_editor_property("coordinate_index", idx)
        uvs.append(tc)

    world_n = MATS.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -1200, 400)

    reg_nodes = {}
    for i, n in enumerate(region_params):
        reg_nodes[n] = _vector_param(mat, n, (0.5, 0.5, 0.5, 1.0), -1000, i * 70)

    # Scalar life parameters
    s_names = [
        "Wet", "Snow", "ExertFlush", "ExertSheen",
        "Blink", "GazeX", "GazeY", "Mouth",
        "ExprSmile", "ExprSurprise", "ExprGrimace",
        "BreathChest", "BreathBelly", "BreathShoulder",
        "Kiss",  # #3207: the kiss's pout (src/avatar.js uKiss), CueKiss
    ]
    s_nodes = {n: _scalar_param(mat, n, 0.0, -1000, 800 + i * 60) for i, n in enumerate(s_names)}

    # Basis vector parameters (world-space cm per web metre, set by PushLifeMaterial from head/torso socket transforms)
    basis_defaults = {
        "HeadX": (100.0, 0.0, 0.0, 0.0), "HeadY": (0.0, 0.0, 100.0, 0.0), "HeadZ": (0.0, -100.0, 0.0, 0.0),
        "TorsoX": (100.0, 0.0, 0.0, 0.0), "TorsoY": (0.0, 0.0, 100.0, 0.0), "TorsoZ": (0.0, -100.0, 0.0, 0.0),
    }
    b_nodes = {n: _vector_param(mat, n, rgba, -1000, 1750 + i * 70) for i, (n, rgba) in enumerate(basis_defaults.items())}

    W = life["wet"]
    B = life["breath"]
    L = life["lids"]
    X = life["expr"]
    C = life["chest"]
    HB = life["bind"]["head"]
    TB = life["bind"]["torso"]
    FP = life["bind"]["faceParts"]
    MT = _look()["metal"]

    unpack_meta = """float m = floor(UV2.y + 0.001);
float mouthW = saturate((UV2.y - m) * 2.0);
float headRole = step(511.5, m);
m -= headRole * 512.0;
float bare = step(255.5, m);
float facePart = m - bare * 256.0;
float3 bindPos = float3(UV3.x, UV3.y, UV0.y);"""

    snow_mask_code = f"""float wetSnow = 0.0;
if (Snow > 0.001) {{
  float up = smoothstep({_f(W['snowUp'][0])}, {_f(W['snowUp'][1])}, WorldN.z) * step({_f(TB[1] + W['snowFrom'])}, bindPos.y);
  float n = frac(sin(dot(floor(bindPos * 140.0), float3(12.9898, 78.233, 37.719))) * 43758.5453);
  wetSnow = smoothstep(0.0, 0.3, up * Snow * 1.5 - n * {_f(W['snowPatch'])});
}}"""

    # 1. BaseColor Custom node
    cx, cy, cz, cr = B["cheek"]
    color_code = f"""{unpack_meta}
int r = (int)round(UV0.x);
float3 c = r == 0 ? Skin.rgb : r == 1 ? Top.rgb : r == 2 ? Pants.rgb : r == 3 ? Hair.rgb : r == 5 ? Shoes.rgb : r == 6 ? Lips.rgb
  : r == 7 ? Iris.rgb : r == 8 ? Beard.rgb : r == 9 ? Brow.rgb : r == 10 ? Leather.rgb : float3(UV1.xy, UV2.x);
c = r == 4 ? float3(UV1.xy, UV2.x) : c * UV1.x;
{pattern_code()}
{metal_code()}
{skin_color_code(HB, FP)}
{age_color_code(HB, FP['head'])}
{snow_mask_code}
if (ExertFlush > 0.001 && bare > 0.5) {{
  float exFlush = {_f(B['flushBody'])};
  if (headRole > 0.5) {{
    float3 q = bindPos - {_f3(HB)};
    float2 ch = float2(abs(q.x) - {_f(cx)}, q.y - {_f(cy)});
    float front = smoothstep({_f(cz - 0.03)}, {_f(cz)}, q.z);
    exFlush = lerp({_f(B['flushFace'])}, 1.0, exp(-dot(ch, ch) / {_f(cr * cr)}) * front);
  }}
  c *= lerp(float3(1.0, 1.0, 1.0), {_f3(B['flushColor'])}, ExertFlush * exFlush * (1.0 - wetSnow));
}}
if (Wet > 0.001) {{
  float soak = Wet * lerp(1.0, {_f(W['skin'])}, bare);
  c *= lerp(1.0, {_f(W['darken'])}, soak);
}}
c = lerp(c, {_f3(W['snowColorLinear'])}, wetSnow * 0.92);
return c;"""

    c_node = MATS.create_material_expression(mat, u.MaterialExpressionCustom, -400, 0)
    c_node.set_editor_property("description", "LundenAvatarColor")
    c_node.set_editor_property("code", color_code)
    c_node.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_inputs = ["UV0", "UV1", "UV2", "UV3", "WorldN"] + list(region_params) + ["Wet", "Snow", "ExertFlush", "AgeA", "AgeB", "AgeSeed",
                                                                            "SkinVar", "SkinMake", "Liner", "ExprSmile",
                                                                            "ClothMetal", "Torso", "VColor"]
    _custom_inputs(c_node, c_inputs)
    for i in range(4):
        MATS.connect_material_expressions(uvs[i], "", c_node, f"UV{i}")
    MATS.connect_material_expressions(world_n, "", c_node, "WorldN")
    for n in region_params:
        MATS.connect_material_expressions(reg_nodes[n], "", c_node, n)
    for n in ("Wet", "Snow", "ExertFlush"):
        MATS.connect_material_expressions(s_nodes[n], "", c_node, n)
    # #2348 the skin's base shading tells the hands by the vertex colour's g (the suit's red hands and knees)
    c_vc = MATS.create_material_expression(mat, u.MaterialExpressionVertexColor, -1200, 420)
    MATS.connect_material_expressions(c_vc, "", c_node, "VColor")
    # #2348: age (BPC_LundenLook ShapeLook)
    age_a = _vector_param(mat, "AgeA", (0.0, 0.0, 0.0, 0.0), -1000, 2300)
    age_b = _vector_param(mat, "AgeB", (0.0, 0.0, 0.0, 0.0), -1000, 2370)
    age_seed = _scalar_param(mat, "AgeSeed", 0.0, -1000, 2440)
    MATS.connect_material_expressions(age_a, "", c_node, "AgeA")
    MATS.connect_material_expressions(age_b, "", c_node, "AgeB")
    MATS.connect_material_expressions(age_seed, "", c_node, "AgeSeed")
    # #2348 the skin's details (BPC_LundenLook ColourLook): SkinVar = (seed, tone, freckles, marks), SkinMake = (blotch,
    # eye make-up, blush); the eyeliner's weight per vertex through a vertex interpolator
    skin_var = _vector_param(mat, "SkinVar", (0.0, 0.0, 0.0, 0.0), -1000, 3100)
    skin_make = _vector_param(mat, "SkinMake", (0.0, 0.0, 0.0, 0.0), -1000, 3170)
    for node, name in ((skin_var, "SkinVar"), (skin_make, "SkinMake")):  # (all four: the default output is RGB)
        if not MATS.connect_material_expressions(node, "RGBA", c_node, name):
            raise RuntimeError(f"M_LundenLook: could not connect {name}'s RGBA")
    MATS.connect_material_expressions(s_nodes["ExprSmile"], "", c_node, "ExprSmile")
    # #2348 the top's pattern and the metal (BPC_LundenLook ColourLook): ClothMetal = (pattern, metal); the torso flag
    # (suitRole 1) is the vertex colour's red
    cloth_metal = _vector_param(mat, "ClothMetal", (0.0, 0.0, 0.0, 0.0), -1000, 3400)
    MATS.connect_material_expressions(cloth_metal, "", c_node, "ClothMetal")
    vc_torso = MATS.create_material_expression(mat, u.MaterialExpressionVertexColor, -1200, 3400)
    MATS.connect_material_expressions(vc_torso, "R", c_node, "Torso")
    liner = MATS.create_material_expression(mat, u.MaterialExpressionCustom, -800, 3250)
    liner.set_editor_property("description", "LundenAvatarLiner")
    liner.set_editor_property("code", liner_code(HB, FP))
    liner.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    _custom_inputs(liner, ["UV0", "UV2", "UV3"])
    for i in (0, 2, 3):
        MATS.connect_material_expressions(uvs[i], "", liner, f"UV{i}")
    liner_vi = MATS.create_material_expression(mat, u.MaterialExpressionVertexInterpolator, -600, 3250)
    MATS.connect_material_expressions(liner, "", liner_vi, "")
    MATS.connect_material_expressions(liner_vi, "", c_node, "Liner")
    MATS.connect_material_property(c_node, "", u.MaterialProperty.MP_BASE_COLOR)

    # 2. Roughness Custom node
    fy0, fy1, fz = B["forehead"]
    nx, ny, nz, nr = B["nose"]
    rough_code = f"""{unpack_meta}
float rough = 0.8;
if ((abs(facePart - {FP['eye']}.0) < 0.5 || abs(facePart - {FP['iris']}.0) < 0.5) && bare < 0.5) rough = 0.15;
if (AgeA.z > 0.0 && bare > 0.5) rough = min(1.0, rough + AgeA.z); // #2348 src/avatarage.js ageRoughness: bare skin a little matter
if (facePart > {MT['parts'][0] - 0.5:.1f} && facePart < {MT['parts'][1] + 0.5:.1f}) rough = {_f(MT['roughness'])}; // #2348 the metal (src/avatar.js metalRoughness on vRing)
{snow_mask_code}
if (ExertSheen > 0.001 && bare > 0.5) {{
  float exSheen = {_f(B['sheenBody'])};
  if (headRole > 0.5) {{
    float3 q = bindPos - {_f3(HB)};
    float3 nq = q - float3({_f(nx)}, {_f(ny)}, {_f(nz)});
    exSheen = max({_f(B['sheenFace'])}, max(smoothstep({_f(fy0)}, {_f(fy1)}, q.y) * smoothstep({_f(fz - 0.03)}, {_f(fz)}, q.z), exp(-dot(nq, nq) / {_f(nr * nr)})));
  }}
  rough = lerp(rough, {_f(B['sheenRough'])}, ExertSheen * exSheen);
}}
if (Wet > 0.001) {{
  rough = lerp(rough, {_f(W['rough'])}, Wet * lerp(1.0, {_f(W['skin'])}, bare));
}}
rough = lerp(rough, {_f(W['snowRough'])}, wetSnow);
return rough;"""

    r_node = MATS.create_material_expression(mat, u.MaterialExpressionCustom, -400, 420)
    r_node.set_editor_property("description", "LundenAvatarRoughness")
    r_node.set_editor_property("code", rough_code)
    r_node.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    r_inputs = ["UV0", "UV2", "UV3", "WorldN", "Wet", "Snow", "ExertSheen", "AgeA"]
    _custom_inputs(r_node, r_inputs)
    MATS.connect_material_expressions(age_a, "", r_node, "AgeA")
    for i in (0, 2, 3):
        MATS.connect_material_expressions(uvs[i], "", r_node, f"UV{i}")
    MATS.connect_material_expressions(world_n, "", r_node, "WorldN")
    for n in ("Wet", "Snow", "ExertSheen"):
        MATS.connect_material_expressions(s_nodes[n], "", r_node, n)
    MATS.connect_material_property(r_node, "", u.MaterialProperty.MP_ROUGHNESS)

    # #2348 the metal of rings, bracelets and watch cases (src/avatar.js metalnessFactor = vRing * finish.metalness). The
    # web's faint emissive stand-in for the reflection (AVATAR_RING.shine) is left out: Unreal reflects the room (#2952)
    m_node = MATS.create_material_expression(mat, u.MaterialExpressionCustom, -400, 600)
    m_node.set_editor_property("description", "LundenAvatarMetal")
    m_node.set_editor_property("code", f"""{unpack_meta}
return facePart > {MT['parts'][0] - 0.5:.1f} && facePart < {MT['parts'][1] + 0.5:.1f} ? {_f(MT['metalness'])} : 0.0;""")
    m_node.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    _custom_inputs(m_node, ["UV0", "UV2", "UV3"])
    for i in (0, 2, 3):
        MATS.connect_material_expressions(uvs[i], "", m_node, f"UV{i}")
    MATS.connect_material_property(m_node, "", u.MaterialProperty.MP_METALLIC)

    # 3. World Position Offset Custom node (gaze, blink, talking mouth, facial expressions, visible chest breathing)
    er = L["eyeRadius"]
    zs = er * L["eyeScale"][2]
    ecx, ecy, ecsx, ecsy = X["corner"]
    kx, ky, ksx, ksy = X["cheek"]
    b0, b1, b2, b3 = X["band"]
    ch_y, ch_x, ch_r = C["chestAt"]
    be_y, be_x, be_r = C["bellyAt"]
    sh_x, sh_y, sh_r = C["shoulderAt"]
    wpo_code = f"""{unpack_meta}
// Collapse only the procedural head triangles onto the camera's near-clipped centre.
bool fixedHead = OlofPortrait < 1.5;
if (OlofPortrait > 0.5 && (facePart == 1 || (facePart >= 3 && facePart <= 6) || facePart == 26 ||
    (facePart == 7 && fixedHead) || (facePart == 11 && (fixedHead || round(UV0.x) != 8)))) return CamRel;
float3 p0 = bindPos;
float3 dHead = float3(0.0, 0.0, 0.0);
float3 dTorso = float3(0.0, 0.0, 0.0);
if (headRole > 0.5 || facePart > 0.5) {{
  float3 p = p0;
  bool isEye = abs(facePart - {FP['eye']}.0) < 0.5 || abs(facePart - {FP['iris']}.0) < 0.5;
  float sx = p0.x >= 0.0 ? 1.0 : -1.0;
  float3 eyeAnc = float3(sx * {_f(L['eyeAt'][0])}, {_f(HB[1] + L['eyeAt'][1])}, {_f(HB[2] + L['eyeAt'][2])});
  if (isEye) {{
    if (facePart > {FP['iris']}.0 - 0.5) {{
      float2 gd = p.xy - eyeAnc.xy + float2(GazeX, GazeY) / EyeScale.xy; // (#2348: the web's gaze in the scaled eye)
      float er = {_f(er)};
      gd.x = clamp(gd.x, -er * 0.98, er * 0.98);
      float gh = max(1.0 - (gd.x / er) * (gd.x / er), 0.0);
      gd.y = clamp(gd.y, -gh * {_f(L['lower'])}, gh * {_f(L['upper'])});
      p.xy = eyeAnc.xy + gd;
    }}
    int mkEye = (int)round(SkinMake.y);
    if ((mkEye == 1 || mkEye == 3) && abs(UV0.x - 9.0) < 0.5) {{
      // #2348 mascara lengthens the lashes about their roots (src/avatarlids.js lidBlink, uMake.x), about the web's own
      // eye anchor (src/avatar.js faceAnchor: the eye centre after the head's width warp)
      float3 mq = p - float3(sx * {_f(L['eyeAt'][0] * L['warpWidth'])}, {_f(HB[1] + L['eyeAt'][1])}, {_f(HB[2] + L['eyeAt'][2])});
      float mx = mq.x / {_f(L['warpWidth'] * er)}, ml = max(1.0 - mx * mx, 0.0);
      bool mw = mq.y < 0.0;
      float2 mB = float2(mw ? -{_f(L['lower'])} * ml + {_f(L['lashRoot'])} : {_f(L['upper'])} * ml - {_f(L['lashRoot'])},
        {_f(zs)} * ({_f(L['scleraBase'])} + {_f(L['scleraRound'])} * ml) + (mw ? {_f(L['lidThick'][1])} : {_f(L['lidThick'][0])}) * ({_f(L['lidCorner'])} + {_f(1 - L['lidCorner'])} * sqrt(ml)) - 0.00008);
      p.yz += (mB + (mq.yz - mB) * {_f(_skin()['mascara']['lash'])}) - mq.yz;
    }}
    if (Blink > 0.001) {{
      float3 lq = p - eyeAnc;
      float lx = lq.x / {_f(L['warpWidth'] * er)};
      float le = max(1.0 - lx * lx, 0.0);
      float yU = {_f(L['upper'])} * le;
      float yL = -{_f(L['lower'])} * le;
      float yC = -{_f(L['close'] * L['lower'])} * le;
      float lb = Blink;
      if (abs(UV0.x - 9.0) < 0.5) {{
        bool lw = lq.y < 0.0;
        float yB = lw ? (yL + {_f(L['lashRoot'])}) : (yU - {_f(L['lashRoot'])});
        if (lw) lq.y = yB + (yC - yL) * lb + (lq.y - yB) * (1.0 - {_f(L['lashDown'])} * lb);
        else lq.y = yB + (yC - yU) * lb + (lq.y - yB) * (1.0 - {_f(L['lashFlip'])} * lb);
      }} else if (UV0.x < 0.5) {{
        if (lq.y > yC) lq.y += (yC - yU) * lb * (lq.y < yU ? 1.0 : max(0.0, 1.0 - (lq.y - yU) / {_f(L['fold'])}));
        else lq.y += (yC - yL) * lb * (lq.y > yL ? 1.0 : max(0.0, 1.0 - (yL - lq.y) / {_f(L['foldLower'])}));
      }} else {{
        lq.y = yC + (lq.y - yC) * (1.0 - lb * {_f(life['blink']['depth'])});
        lq.z -= {_f(L['push'])} * smoothstep(0.4, 1.0, lb);
      }}
      p = eyeAnc + lq;
    }}
    // #2348 the eye sliders: the morph targets scale the eye about its centre; the web's gaze and blink work in the
    // eye's own unscaled frame and scale back (src/avatarlids.js lidBlink), so their offset scales with it
    p = p0 + (p - p0) * EyeScale.xyz;
  }}
  if (Mouth > 0.001) {{
    p.y -= Mouth * mouthW * {_f(life['mouth']['drop'])};
  }}
  if (ExprSmile + ExprSurprise + ExprGrimace > 0.0005 && (abs(facePart - {FP['head']}.0) < 0.5 || isEye || abs(facePart - {FP['nose']}.0) < 0.5 || abs(facePart - {FP['brow']}.0) < 0.5 || abs(facePart - {FP['cowlHide']}.0) < 0.5)) {{
    float3 q = p0 - {_f3(HB)};
    float ax = abs(q.x);
    float front = smoothstep({_f(X['front'][0])}, {_f(X['front'][1])}, q.z);
    float out1 = q.x / {_f(ecx)};
    float wc = exp(-pow((ax - {_f(ecx)}) / {_f(ecsx)}, 2.0) - pow((q.y - {_f(ecy)}) / {_f(ecsy)}, 2.0)) * front;
    float wk = exp(-pow((ax - {_f(kx)}) / {_f(ksx)}, 2.0) - pow((q.y - {_f(ky)}) / {_f(ksy)}, 2.0)) * front;
    float wb = smoothstep({_f(b0)}, {_f(b1)}, q.y) * (1.0 - smoothstep({_f(b2)}, {_f(b3)}, q.y)) * front;
    float arch = exp(-pow((ax - {_f(X['arch'][0])}) / {_f(X['arch'][1])}, 2.0));
    float inner = 1.0 - smoothstep({_f(X['inner'][0])}, {_f(X['inner'][1])}, ax);
    float3 exprV = float3(ExprSmile, ExprSurprise, ExprGrimace);
    float3 cc = ExprSmile * {_f3(X['smile'])} + ExprSurprise * {_f3(X['surprise'])} + ExprGrimace * {_f3(X['grimace'])};
    float3 de = wc * float3(cc.x * out1, cc.y, cc.z);
    de.y += wk * dot(exprV, {_f3(X['cheekLift'])});
    de.z += wk * ExprSmile * {_f(X['cheekPuff'])};
    de.y += wb * (ExprSurprise * {_f(X['browUp'])} * arch - ExprGrimace * {_f(X['browDown'])} * (0.25 + 0.75 * inner));
    de.x -= wb * ExprGrimace * {_f(X['browIn'])} * inner * q.x;
    p += de;
    p.y -= ExprSurprise * mouthW * {_f(X['jaw'])};
    if (isEye) {{
      float ey = eyeAnc.y + de.y;
      p.y = ey + (p.y - ey) * (1.0 - dot(exprV, {_f3(X['squint'])})) * (1.0 + ExprSurprise * {_f(X['widen'])});
    }}
  }}
  if (Kiss > 0.001) {{
    // #3207 the pout (src/avatar.js uKiss): the lips and the muzzle skin with them narrowed and pushed forward by the
    // vertex weight `pucker` (avatar-parts.mjs: one less the vertex colour's alpha)
    float pk = Kiss * saturate(1.0 - Pout);
    p.x *= 1.0 - pk * {_f(social_kiss['narrow'])};
    p.z += pk * {_f(social_kiss['pucker'])};
  }}
  dHead = p - p0;
}}
if (headRole < 0.5 && BreathChest + BreathBelly + BreathShoulder > 0.00001) {{
  float brF = smoothstep({_f(C['front'][0])}, {_f(C['front'][1])}, p0.z);
  float2 brC = float2(p0.x / {_f(ch_x)}, (p0.y - {_f(ch_y)}) / {_f(ch_r)});
  float2 brB = float2(p0.x / {_f(be_x)}, (p0.y - {_f(be_y)}) / {_f(be_r)});
  float brCw = exp(-dot(brC, brC)) * brF;
  float brBw = exp(-dot(brB, brB)) * brF;
  float3 brS = float3(abs(p0.x) - {_f(sh_x)}, p0.y - {_f(sh_y)}, p0.z) / {_f(sh_r)};
  dTorso.z = BreathChest * brCw + BreathBelly * brBw;
  dTorso.y = BreathChest * brCw * {_f(C['chestUp'])} + BreathShoulder * exp(-dot(brS, brS));
}}
{wind_code(life)}
{fly_code(life)}
return HeadX.xyz * dHead.x + HeadY.xyz * dHead.y + HeadZ.xyz * dHead.z
     + TorsoX.xyz * dTorso.x + TorsoY.xyz * dTorso.y + TorsoZ.xyz * dTorso.z + flyOpen;"""

    w_node = MATS.create_material_expression(mat, u.MaterialExpressionCustom, -400, 900)
    w_node.set_editor_property("description", "LundenAvatarWPO")
    w_node.set_editor_property("code", wpo_code)
    w_node.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    w_inputs = ["OlofPortrait", "UV0", "UV2", "UV3", "Blink", "GazeX", "GazeY", "Mouth",
                "ExprSmile", "ExprSurprise", "ExprGrimace", "BreathChest", "BreathBelly", "BreathShoulder",
                "HeadX", "HeadY", "HeadZ", "TorsoX", "TorsoY", "TorsoZ", "Kiss", "Pout",
                "Time", "WindState", "WindHead", "WindTorso", "Hem", "SwayHair", "SwayBun", "SwayHem",
                "UV1", "FlyOn", "CamRel", "TangentWS",  # #2348: the flyaway hairs
                "EyeScale",  # #2348: the eye sliders (BPC_LundenLook ShapeLook: eyeSize, eyeSize · eyeShape, 1)
                "SkinMake"]  # #2348: mascara (its y: the eye make-up)
    _custom_inputs(w_node, w_inputs)
    portrait = _scalar_param(mat, "OlofPortrait", 0.0, -1000, 2830)
    MATS.connect_material_expressions(portrait, "", w_node, "OlofPortrait")
    # #2348 the flyaways: the camera from the vertex (world cm, before any offset) and the strand's tangent (its normal)
    fly_on = _scalar_param(mat, "FlyOn", 1.0, -1000, 2800)
    cam = MATS.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -1400, 2900)
    wpos = MATS.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1400, 2980)
    wpos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    cam_rel = MATS.create_material_expression(mat, u.MaterialExpressionSubtract, -1200, 2940)
    MATS.connect_material_expressions(cam, "", cam_rel, "A")
    MATS.connect_material_expressions(wpos, "", cam_rel, "B")
    MATS.connect_material_expressions(uvs[1], "", w_node, "UV1")
    MATS.connect_material_expressions(fly_on, "", w_node, "FlyOn")
    MATS.connect_material_expressions(cam_rel, "", w_node, "CamRel")
    MATS.connect_material_expressions(world_n, "", w_node, "TangentWS")
    n_node = MATS.create_material_expression(mat, u.MaterialExpressionCustom, -400, 1400)
    n_node.set_editor_property("description", "LundenAvatarFlyawayNormal")
    n_node.set_editor_property("code", fly_normal_code(life))
    n_node.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    _custom_inputs(n_node, ["UV0", "UV1", "UV2", "UV3", "HeadX", "HeadY", "HeadZ", "TangentWS", "CamVec", "AgeA", "ExprSmile"])
    MATS.connect_material_expressions(age_a, "", n_node, "AgeA")  # #2348 the age folds' bump
    MATS.connect_material_expressions(s_nodes["ExprSmile"], "", n_node, "ExprSmile")
    # #2348 src/avatarsculpt.js scCav: the folds' hollows take a little ambient light (cavity · depth in mm)
    cav = MATS.create_material_expression(mat, u.MaterialExpressionCustom, -400, 1800)
    cav.set_editor_property("description", "LundenAvatarCavity")
    cav.set_editor_property("code", cavity_code(life))
    cav.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    _custom_inputs(cav, ["UV0", "UV2", "UV3", "AgeA", "ExprSmile"])
    for i in (0, 2, 3):
        MATS.connect_material_expressions(uvs[i], "", cav, f"UV{i}")
    MATS.connect_material_expressions(age_a, "", cav, "AgeA")
    MATS.connect_material_expressions(s_nodes["ExprSmile"], "", cav, "ExprSmile")
    MATS.connect_material_property(cav, "", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    for i in range(4):
        MATS.connect_material_expressions(uvs[i], "", n_node, f"UV{i}")
    for n in ("HeadX", "HeadY", "HeadZ"):
        MATS.connect_material_expressions(b_nodes[n], "", n_node, n)
    MATS.connect_material_expressions(world_n, "", n_node, "TangentWS")
    cam_vec = MATS.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1200, 3060)
    MATS.connect_material_expressions(cam_vec, "", n_node, "CamVec")
    MATS.connect_material_property(n_node, "", u.MaterialProperty.MP_NORMAL)
    vc = MATS.create_material_expression(mat, u.MaterialExpressionVertexColor, -1200, 520)  # #3207: alpha = 1 - pucker
    MATS.connect_material_expressions(vc, "A", w_node, "Pout")
    MATS.connect_material_expressions(vc, "B", w_node, "Hem")  # #2348: the torso garment's hem (1) and the skirt (0.5)
    clock = MATS.create_material_expression(mat, u.MaterialExpressionTime, -1200, 620)
    MATS.connect_material_expressions(clock, "", w_node, "Time")
    for i, n in enumerate(("WindState", "WindHead", "WindTorso", "SwayHair", "SwayBun", "SwayHem")):
        node = _vector_param(mat, n, (0.0, 0.0, 0.0, 0.0), -1000, 2250 + i * 70)
        MATS.connect_material_expressions(node, "", w_node, n)
    MATS.connect_material_expressions(s_nodes["Kiss"], "", w_node, "Kiss")
    eye_scale = _vector_param(mat, "EyeScale", (1.0, 1.0, 1.0, 0.0), -1000, 2700)  # #2348
    MATS.connect_material_expressions(eye_scale, "", w_node, "EyeScale")
    MATS.connect_material_expressions(skin_make, "", w_node, "SkinMake")
    for i in (0, 2, 3):
        MATS.connect_material_expressions(uvs[i], "", w_node, f"UV{i}")
    for n in ("Blink", "GazeX", "GazeY", "Mouth", "ExprSmile", "ExprSurprise", "ExprGrimace",
              "BreathChest", "BreathBelly", "BreathShoulder"):
        MATS.connect_material_expressions(s_nodes[n], "", w_node, n)
    for n in ("HeadX", "HeadY", "HeadZ", "TorsoX", "TorsoY", "TorsoZ"):
        MATS.connect_material_expressions(b_nodes[n], "", w_node, n)
    MATS.connect_material_property(w_node, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    MATS.recompile_material(mat)
    return mat


def build_puff_material(life):
    """M_LundenBreathPuff: soft wispy vapour disc for cold outdoor exhales (src/avatarbreath.js BreathPuffs)."""
    mat = asset_reuse.fresh_material(PUFF_MATERIAL)  # #3161: emptied in place, BPC_LundenLook keeps its reference
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)

    uv = MATS.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -800, 0)
    alpha = _scalar_param(mat, "Alpha", 0.0, -800, 100)
    bright = _scalar_param(mat, "Brightness", 1.0, -800, 180)
    seed = _scalar_param(mat, "Seed", 0.5, -800, 260)
    col = life["breath"]["color"]
    tint = _vector_param(mat, "Tint", (col[0], col[1], col[2], 1.0), -800, 340)

    em = MATS.create_material_expression(mat, u.MaterialExpressionMultiply, -400, 300)
    MATS.connect_material_expressions(tint, "", em, "A")
    MATS.connect_material_expressions(bright, "", em, "B")
    MATS.connect_material_property(em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    op = MATS.create_material_expression(mat, u.MaterialExpressionCustom, -400, 0)
    op.set_editor_property("description", "LundenBreathPuffOpacity")
    op.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    op.set_editor_property("code", """float2 c = UV * 2.0 - 1.0;
float r2 = dot(c, c);
float mask = saturate(1.0 - r2);
float lump = 0.8 + 0.2 * sin(c.x * 4.7 + Seed * 6.283185) * sin(c.y * 3.9 - Seed * 4.1);
return saturate(Alpha * exp(-r2 * 2.6) * mask * lump);""")
    _custom_inputs(op, ["UV", "Alpha", "Seed"])
    MATS.connect_material_expressions(uv, "", op, "UV")
    MATS.connect_material_expressions(alpha, "", op, "Alpha")
    MATS.connect_material_expressions(seed, "", op, "Seed")
    MATS.connect_material_property(op, "", u.MaterialProperty.MP_OPACITY)

    MATS.recompile_material(mat)
    return mat


def build_lens_material(mat_path):
    """#2348 M_LundenLookLens: the clear lenses of the round and square glasses (src/avatarenv.js envShade, glasses kinds 1
    and 2), the second section of their rim's piece. The web draws them by alpha-to-coverage: the room's reflection,
    tinted, over head + (graze - head) * (1 - |cos|)^power of the eye. Here a lit translucent film with the same tint and
    coverage, which takes Unreal's own reflections and lamp glints (#2952) instead of the painted room; the web's glare
    term (bright reflections cover more) is left to the specular highlight."""
    L = _look()["lens"]
    mat = ASSETS.load_asset(mat_path) if ASSETS.does_asset_exist(mat_path) else None
    if mat is None:  # (an existing one is filled anew: the pieces keep their reference)
        folder, name = mat_path.rsplit("/", 1)
        mat = TOOLS.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    else:
        MATS.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_morph_targets", True)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    mat.set_editor_property("two_sided", False)
    tint = MATS.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -400, 0)
    tint.set_editor_property("constant", u.LinearColor(L["tint"][0], L["tint"][1], L["tint"][2], 1.0))
    MATS.connect_material_property(tint, "", u.MaterialProperty.MP_BASE_COLOR)
    rough = MATS.create_material_expression(mat, u.MaterialExpressionConstant, -400, 120)
    rough.set_editor_property("r", 0.08)  # *guess*: polished glass
    MATS.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    spec = MATS.create_material_expression(mat, u.MaterialExpressionConstant, -400, 180)
    spec.set_editor_property("r", 1.0)  # (F0 0.08, a coated lens)
    MATS.connect_material_property(spec, "", u.MaterialProperty.MP_SPECULAR)
    op = MATS.create_material_expression(mat, u.MaterialExpressionCustom, -400, 260)
    op.set_editor_property("description", "LundenLensCoverage")
    op.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    op.set_editor_property("code", f"""float c = abs(dot(normalize(N), normalize(V)));
return saturate({_f(L['head'])} + {_f(L['graze'] - L['head'])} * pow(1.0 - saturate(c), {_f(L['power'])}));""")
    _custom_inputs(op, ["N", "V"])
    n = MATS.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -700, 260)
    v = MATS.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -700, 330)
    MATS.connect_material_expressions(n, "", op, "N")
    MATS.connect_material_expressions(v, "", op, "V")
    MATS.connect_material_property(op, "", u.MaterialProperty.MP_OPACITY)
    MATS.recompile_material(mat)
    return mat


# BPC_LundenLook: life variables, defaults and functions ---------------------------------------------------------------

LIFE_FUNCTIONS = (
    "GetSyncState",
    "SolveGaze", "StepBlink", "StepGaze", "StepExpression", "StepTalking",
    "ReadWeather", "StepWeather", "StepWind", "StepSway", "StepSkirt", "EmitPuff", "StepBreath", "PushLifeMaterial", "StepLife",
    "SetWeatherOverride", "SetExpressionCues", "TriggerFlinch", "SetTalking",
    "SetGazeOverride", "SetLookAngles", "SyncSelfState",
)


def life_vars():
    INT = BP.get_basic_type_by_name("int")
    BOOL = BP.get_basic_type_by_name("bool")
    REAL = BP.get_basic_type_by_name("real")
    STRING = BP.get_basic_type_by_name("string")
    VECTOR = BP.get_struct_type(u.Vector.static_struct())
    ROTATOR = BP.get_struct_type(u.Rotator.static_struct())
    COLOUR = BP.get_struct_type(u.LinearColor.static_struct())
    return {
        "JacketColours": BP.get_array_type(COLOUR),
        "CoatColours": BP.get_array_type(COLOUR),
        "CutAxis": INT, "SleevesAxis": INT,
        "LifeInit": BOOL, "LifeFrozen": BOOL, "IsSelfMirror": BOOL, "IsOwnBody": BOOL,
        # Blink & Gaze
        "BlinkWait": REAL, "BlinkT": REAL, "BlinkAgain": BOOL, "BlinkSecond": BOOL, "BlinkValue": REAL,
        "SaccadeWait": REAL, "SaccadeTargetX": REAL, "SaccadeTargetY": REAL, "SaccadeX": REAL, "SaccadeY": REAL,
        "GazeYaw": REAL, "GazePitch": REAL, "GazeEx": REAL, "GazeEy": REAL, "GazeX": REAL, "GazeY": REAL,
        "GazeRetargetT": REAL, "HasGazeTarget": BOOL, "GazeTarget": VECTOR,
        "UseGazeOverride": BOOL, "GazeOverrideTarget": VECTOR,
        "BaseHeadYaw": REAL, "BaseHeadPitch": REAL, "HeadRot": ROTATOR, "TorsoRot": ROTATOR,
        # Expressions
        "CueWave": REAL, "CueHug": REAL, "CueKiss": REAL, "CueLaugh": REAL,
        "CueScream": REAL, "CueCry": REAL, "CueGym": REAL, "CueRun": REAL, "FlinchT": REAL,
        "ExprSmile": REAL, "ExprSurprise": REAL, "ExprGrimace": REAL,
        # Talking
        "Talking": BOOL, "TalkText": STRING, "TalkElapsed": REAL, "TalkDuration": REAL,
        "MouthValue": REAL, "TalkAmt": REAL, "TalkTime": REAL, "TalkPhase": REAL,
        "TalkWait": REAL, "TalkNodT": REAL, "TalkNodAmp": REAL, "TalkHeadPitch": REAL, "TalkHeadRoll": REAL,
        # Breathing & Exertion & Cold Puffs
        "BreathPhase": REAL, "BreathHeat": REAL, "BreathFlush": REAL, "BreathSheen": REAL,
        "BreathPant": REAL, "BreathDrive": REAL, "BreathWaveVal": REAL,
        "BreathChest": REAL, "BreathBelly": REAL, "BreathShoulder": REAL, "BreathLeanDeg": REAL,
        "PuffCount": INT,
        "PuffComps": BP.get_array_type(BP.get_object_reference_type(u.StaticMeshComponent)),
        "PuffMats": BP.get_array_type(BP.get_object_reference_type(u.MaterialInstanceDynamic)),
        "PuffPos": BP.get_array_type(VECTOR), "PuffVel": BP.get_array_type(VECTOR),
        "PuffAge": BP.get_array_type(REAL), "PuffLife": BP.get_array_type(REAL),
        "PuffSize": BP.get_array_type(REAL), "PuffAlpha": BP.get_array_type(REAL),
        "PuffSeed": BP.get_array_type(REAL), "PuffActive": BP.get_array_type(BOOL),
        "PuffCursor": INT,
        # Weather & Outerwear
        "Wet": REAL, "Snow": REAL, "Outdoors": BOOL, "Coldness": REAL,
        "WeatherRain": REAL, "WeatherSnow": REAL, "WeatherHail": BOOL, "WeatherTemp": REAL,
        "UseWeatherOverride": BOOL, "OverrideOutdoors": BOOL, "OverrideRain": REAL,
        # #2348: the sky's wind (m/s and where it blows from, deg), its eased power and the indoor fade (src/sitewind.js,
        # src/avatarwind.js), 1 without a hat, and the downwind direction with the power for the material
        "WindSpeed": REAL, "WindFrom": REAL, "WindPow": REAL, "WindOn": REAL, "WindSeen": BOOL, "WindHat": REAL,
        "WindState": VECTOR,
        # #2348: the hair's, the bun's and the hem's springs, driven by the figure's own motion (src/avatarsway.js): the
        # offsets and velocities in the bone's frame (m, m/s) and each bone's last sample (world, m; its axes)
        **{f"Sway{g}{k}": VECTOR for g in ("Hair", "Bun", "Hem") for k in ("", "V")},
        **{f"Sway{b}{k}": t for b in ("Head", "Torso") for k, t in (
            ("Pos", VECTOR), ("Vel", VECTOR), ("Acc", VECTOR), ("Ax", VECTOR), ("Az", VECTOR),
            ("Rate", REAL), ("Alpha", REAL), ("Has", BOOL), ("Seen", BOOL))},
        "OverrideSnow": REAL, "OverrideHail": BOOL, "OverrideTemp": REAL,
        "OuterWorn": BOOL, "OuterIndoorT": REAL,
        # #2348: the look menu is open (src/main.js Ghost.outerPreview): the own mirror figure wears the chosen layer
        "OuterPreview": BOOL,
        "SkyRef": BP.get_object_reference_type(u.Actor),
        "StepRef": BP.get_object_reference_type(u.ActorComponent),
    }


def life_defaults(life, parts, srgb_linear):
    axes = list(parts["axes"]) + list(parts["shown"].keys())
    return {
        "JacketColours": [srgb_linear(h) for h in life["outer"]["jacketColours"]],
        "CoatColours": [srgb_linear(h) for h in life["outer"]["coatColours"]],
        "CutAxis": axes.index("cut"),
        "SleevesAxis": axes.index("sleeves"),
        "BlinkWait": -1.0,
        "BlinkT": -1.0,
        "TalkWait": 0.5,
        "TalkNodT": 9.0,
        "WeatherTemp": 10.0,
        "OverrideTemp": 10.0,
        "PuffPos": [u.Vector(0, 0, 0)] * PUFF_POOL,
        "PuffVel": [u.Vector(0, 0, 0)] * PUFF_POOL,
        "PuffAge": [0.0] * PUFF_POOL,
        "PuffLife": [1.0] * PUFF_POOL,
        "PuffSize": [10.0] * PUFF_POOL,
        "PuffAlpha": [0.0] * PUFF_POOL,
        "PuffSeed": [0.5] * PUFF_POOL,
        "PuffActive": [False] * PUFF_POOL,
    }


def build_life_functions(bp, life, helpers, social=None):
    """Build all gaze, blink, expression, talking, breathing, cold puff and weather functions on BPC_LundenLook."""
    helpers = dict(helpers, gestures=bool(social))  # (#2672: the head also bows by GestureHeadPitch)
    Fn = helpers["Fn"]
    out = helpers["out"]
    inp = helpers["inp"]
    link = helpers["link"]
    cast = helpers["cast"]
    other_get = helpers["other_get"]
    other_set = helpers["other_set"]
    get_at = helpers["get_at"]
    mine = helpers["mine"]
    AVATAR_CLASS = helpers["AVATAR_CLASS"]
    COMPONENT_CLASS = helpers["COMPONENT_CLASS"]
    BOOL, INT, REAL, STRING, VECTOR = helpers["BOOL"], helpers["INT"], helpers["REAL"], helpers["STRING"], helpers["VECTOR"]
    avatar_cls = u.load_class(None, AVATAR_CLASS)
    sky_cls = u.load_class(None, SKY_CLASS)
    step_cls = u.load_class(None, STEP_CLASS)
    comp_cls = u.load_class(None, COMPONENT_CLASS)

    G = life["gaze"]
    BL = life["blink"]
    EX = life["expr"]
    MO = life["mouth"]
    TK = life["talk"]
    BR = life["breath"]
    CH = life["chest"]
    WT = life["wet"]
    OW = life["outer"]

    # 0. GetSyncState() -> (...) (pure helper called from BP_LundenMirror to read mirror's BPC_LundenLook)
    fn = Fn(bp, "GetSyncState", [], [
        ("OutWet", REAL), ("OutSnow", REAL), ("OutOutdoors", BOOL), ("OutOuterWorn", BOOL),
        ("OutHeat", REAL), ("OutFlush", REAL), ("OutSheen", REAL), ("OutPhase", REAL), ("OutDrive", REAL),
        ("OutChest", REAL), ("OutBelly", REAL), ("OutShoulder", REAL), ("OutLeanDeg", REAL),
    ], pure=True)
    fn.finish(
        OutWet=fn.get("Wet"), OutSnow=fn.get("Snow"), OutOutdoors=fn.get("Outdoors"), OutOuterWorn=fn.get("OuterWorn"),
        OutHeat=fn.get("BreathHeat"), OutFlush=fn.get("BreathFlush"), OutSheen=fn.get("BreathSheen"),
        OutPhase=fn.get("BreathPhase"), OutDrive=fn.get("BreathDrive"),
        OutChest=fn.get("BreathChest"), OutBelly=fn.get("BreathBelly"),
        OutShoulder=fn.get("BreathShoulder"), OutLeanDeg=fn.get("BreathLeanDeg"),
    )
    BP.compile_blueprint(bp)

    # 1. SolveGaze (pure, matches src/avatargaze.js solveGaze)
    fn = Fn(bp, "SolveGaze",
            [("TargetYaw", REAL), ("TargetPitch", REAL), ("Turn", REAL), ("HeadPitch", REAL)],
            [("OutYaw", REAL), ("OutPitch", REAL), ("OutEx", REAL), ("OutEy", REAL), ("InCone", BOOL)],
            pure=True)
    e = FnExpr(fn, {
        "yaw": fn.params["TargetYaw"], "pitch": fn.params["TargetPitch"],
        "turn": fn.params["Turn"], "hp0": fn.params["HeadPitch"],
        "pi": math.pi, "cone": G["cone"], "share": G["headShare"],
        "maxY": G["maxYaw"], "maxP": G["maxPitch"], "eyeY": G["eyeYaw"], "eyeP": G["eyePitch"],
    }).run("""
        dy = wrap(yaw - turn, -pi, pi)
        dp = pitch - hp0
        ok = abs(dy) <= cone
        hy = select(ok, clamp(dy * share, -maxY, maxY), 0)
        hp = select(ok, clamp(dp * share, -maxP, maxP), 0)
        ex = select(ok, clamp((dy - hy) / eyeY, -1, 1), 0)
        ey = select(ok, clamp((dp - hp) / eyeP, -1, 1), 0)
    """)
    fn.finish(OutYaw=e["hy"], OutPitch=e["hp"], OutEx=e["ex"], OutEy=e["ey"], InCone=e["ok"])
    BP.compile_blueprint(bp)

    # 2. StepBlink(Delta) -> Blink (matches src/avatargaze.js stepBlink)
    fn = Fn(bp, "StepBlink", [("Delta", REAL)], [("Blink", REAL)])
    fn.local("Dt", REAL)
    fn.set("Dt", fn.f(M + "FClamp", Value=fn.params["Delta"], Min=0.0, Max=0.25), local=True)
    bseq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(bseq))
    # Then_0: random initial wait on first tick
    fn.cur = out(bseq, "Then_0")
    need_init, _ = fn.branch(fn.f(M + "Less_DoubleDouble", A=fn.get("BlinkWait"), B=0.0))
    fn.cur = need_init
    fn.set("BlinkWait", fn.f(M + "RandomFloatInRange", Min=0.0, Max=float(BL["interval"][1])))
    # Then_1: waiting vs active blink
    fn.cur = out(bseq, "Then_1")
    waiting, active = fn.branch(fn.f(M + "Less_DoubleDouble", A=fn.get("BlinkT"), B=0.0))
    fn.cur = waiting
    w_next = fn.f(M + "Subtract_DoubleDouble", A=fn.get("BlinkWait"), B=fn.lget("Dt"))
    fn.set("BlinkWait", w_next)
    still_wait, start_blink = fn.branch(fn.f(M + "Greater_DoubleDouble", A=fn.get("BlinkWait"), B=0.0))
    fn.cur = still_wait
    fn.set("BlinkValue", 0.0)
    fn.finish(Blink=0.0)
    fn.cur = start_blink
    fn.set("BlinkT", 0.0)
    sseq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(sseq))
    fn.cur = out(sseq, "Then_0")
    not_second, _ = fn.branch(fn.f(M + "Not_PreBool", A=fn.get("BlinkSecond")))
    fn.cur = not_second
    fn.set("BlinkAgain", fn.f(M + "Less_DoubleDouble", A=fn.f(M + "RandomFloat"), B=float(BL["double"])))
    fn.cur = out(sseq, "Then_1")
    fn.set("BlinkValue", 0.0)
    fn.finish(fresh=True, Blink=0.0)
    # Active branch
    fn.cur = active
    t_next = fn.f(M + "Add_DoubleDouble", A=fn.get("BlinkT"), B=fn.lget("Dt"))
    fn.set("BlinkT", t_next)
    total = float(BL["close"] + BL["hold"] + BL["open"])
    done, mid = fn.branch(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("BlinkT"), B=total))
    fn.cur = done
    fn.set("BlinkT", -1.0)
    do_double, do_normal = fn.branch(fn.all(fn.get("BlinkAgain"), fn.f(M + "Not_PreBool", A=fn.get("BlinkSecond"))))
    fn.cur = do_double
    fn.set("BlinkWait", fn.f(M + "RandomFloatInRange", Min=float(BL["doubleGap"][0]), Max=float(BL["doubleGap"][1])))
    fn.set("BlinkSecond", True)
    fn.set("BlinkValue", 0.0)
    fn.finish(fresh=True, Blink=0.0)
    fn.cur = do_normal
    fn.set("BlinkWait", fn.f(M + "RandomFloatInRange", Min=float(BL["interval"][0]), Max=float(BL["interval"][1])))
    fn.set("BlinkSecond", False)
    fn.set("BlinkAgain", False)
    fn.set("BlinkValue", 0.0)
    fn.finish(fresh=True, Blink=0.0)
    fn.cur = mid
    bv = FnExpr(fn, {"t": fn.get("BlinkT"), "c": BL["close"], "h": BL["hold"], "o": BL["open"]}).run("""
        val = select(t < c, smooth(0, c, t), select(t < c + h, 1, 1 - smooth(c + h, c + h + o, t)))
    """)["val"]
    fn.set("BlinkValue", bv)
    fn.finish(fresh=True, Blink=bv)
    BP.compile_blueprint(bp)

    # 3. StepGaze(Delta): retarget nearest talking/nearby avatar or player camera within AVATAR_GAZE.range, solve & ease
    _build_step_gaze(bp, life, helpers, avatar_cls)

    # 4. StepExpression(Delta)
    _build_step_expression(bp, life, helpers, avatar_cls)

    # 5. StepTalking(Delta)
    _build_step_talking(bp, life, helpers)

    # 6. ReadWeather() and StepWeather(Delta)
    _build_weather(bp, life, helpers, sky_cls, step_cls)

    # 6b. #2348: StepSway(Delta), the springs of long hair, the bun and the hem
    _build_sway(bp, life, helpers)
    _build_skirt(bp, helpers)  # #2348: the skirt on the lap

    # 7. EmitPuff + StepBreath(Delta)
    _build_breath(bp, life, helpers, avatar_cls)

    # 8. PushLifeMaterial()
    _build_push_material(bp, life, helpers)

    # 8b. #2672: the greeter's wave (avatar_social.py), stepped by StepLife before the face reads its cue
    if social:
        import avatar_social
        avatar_social.build_social_functions(bp, social, helpers)
        import avatar_idle  # #2348: StepIdle (after the gestures and dances, which it gives way to)
        avatar_idle.build_idle_functions(bp, social, helpers)
        import avatar_sleep  # #2348: StepSleep (lying down, getting up, sleep)
        avatar_sleep.build_sleep_functions(bp, helpers)

    # 9. StepLife(Delta) + public setters + SyncSelfState
    _build_step_life_and_setters(bp, life, helpers, comp_cls, gestures=bool(social))


def _build_step_gaze(bp, life, helpers, avatar_cls):
    Fn, out, inp, link = helpers["Fn"], helpers["out"], helpers["inp"], helpers["link"]
    cast, other_get, mine = helpers["cast"], helpers["other_get"], helpers["mine"]
    AVATAR_CLASS, COMPONENT_CLASS = helpers["AVATAR_CLASS"], helpers["COMPONENT_CLASS"]
    BOOL, REAL, VECTOR = helpers["BOOL"], helpers["REAL"], helpers["VECTOR"]
    G = life["gaze"]
    max_d2 = float((G["range"] * 100.0) ** 2)

    fn = Fn(bp, "StepGaze", [("Delta", REAL)])
    fn.local("Dt", REAL)
    fn.local("BestDist", REAL, str(max_d2))
    fn.local("BestTalk", BOOL, "false")
    fn.local("BestPos", VECTOR)
    fn.local("FoundAny", BOOL, "false")
    fn.local("WantYaw", REAL, "0")
    fn.local("WantPitch", REAL, "0")
    fn.local("WantEx", REAL, "0")
    fn.local("WantEy", REAL, "0")
    fn.local("GotTarget", BOOL, "false")
    fn.set("Dt", fn.f(M + "FClamp", Value=fn.params["Delta"], Min=0.0, Max=0.25), local=True)

    glasses = fn.f(mine("LookField"), pin="Value", Name="glasses")
    hidden, visible = fn.branch(fn.f(M + "GreaterEqual_IntInt", A=glasses, B=3))
    fn.cur = hidden
    for name in ("BlinkValue", "GazeYaw", "GazePitch", "GazeEx", "GazeEy", "GazeX", "GazeY"):
        fn.set(name, 0.0)
    fn.finish()

    fn.cur = visible
    seq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(seq))
    # Sequence Then_0: update HasGazeTarget / GazeTarget
    fn.cur = out(seq, "Then_0")
    use_ovr, auto_branch = fn.branch(fn.get("UseGazeOverride"))
    fn.cur = use_ovr
    fn.set("HasGazeTarget", True)
    fn.set("GazeTarget", fn.get("GazeOverrideTarget"))

    fn.cur = auto_branch
    skip_auto, do_auto = fn.branch(fn.any(fn.get("IsSelfMirror"), fn.get("IsOwnBody")))
    fn.cur = skip_auto
    fn.set("HasGazeTarget", False)

    fn.cur = do_auto
    fn.set("GazeRetargetT", fn.f(M + "Subtract_DoubleDouble", A=fn.get("GazeRetargetT"), B=fn.lget("Dt")))
    retarget, _ = fn.branch(fn.f(M + "LessEqual_DoubleDouble", A=fn.get("GazeRetargetT"), B=0.0))
    fn.cur = retarget
    fn.set("GazeRetargetT", float(G["retarget"]))
    fn.set("BestDist", max_d2, local=True)
    fn.set("BestTalk", False, local=True)
    fn.set("FoundAny", False, local=True)
    owner = fn.f("ActorComponent:GetOwner")
    my_loc = fn.f("Actor:K2_GetActorLocation", self_=owner)

    # Sub-sequence for candidates: player camera then other avatars
    cseq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(cseq))
    fn.cur = out(cseq, "Then_0")
    cam = fn.f("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    has_cam, _ = fn.branch(fn.f(SYS + "IsValid", Object=cam))
    fn.cur = has_cam
    cam_pos = fn.f("PlayerCameraManager:GetCameraLocation", self_=cam)
    dx = fn.f(M + "Subtract_DoubleDouble", A=fn.f(M + "BreakVector", pin="X", InVec=cam_pos), B=fn.f(M + "BreakVector", pin="X", InVec=my_loc))
    dy = fn.f(M + "Subtract_DoubleDouble", A=fn.f(M + "BreakVector", pin="Y", InVec=cam_pos), B=fn.f(M + "BreakVector", pin="Y", InVec=my_loc))
    d2 = fn.f(M + "Add_DoubleDouble", A=fn.f(M + "Multiply_DoubleDouble", A=dx, B=dx), B=fn.f(M + "Multiply_DoubleDouble", A=dy, B=dy))
    cam_ok, _ = fn.branch(fn.all(fn.f(M + "LessEqual_DoubleDouble", A=d2, B=max_d2), fn.f(M + "Greater_DoubleDouble", A=d2, B=1.0)))
    fn.cur = cam_ok
    fn.set("BestDist", d2, local=True)
    fn.set("BestPos", cam_pos, local=True)
    fn.set("FoundAny", True, local=True)

    fn.cur = out(cseq, "Then_1")
    all_av = fn.exec_call("GameplayStatics:GetAllActorsOfClass", ActorClass=AVATAR_CLASS)
    loop = fn.macro("ForEachLoop", Array=out(all_av, "OutActors"))
    fn.cur = out(loop, "LoopBody")
    cand = out(loop, "Array Element")
    not_me, _ = fn.branch(fn.f(M + "Not_PreBool", A=fn.f(M + "EqualEqual_ObjectObject", A=cand, B=owner)))
    fn.cur = not_me
    typed = cast(fn, cand, avatar_cls)
    not_self, _ = fn.branch(fn.f(M + "Not_PreBool", A=fn.f("Actor:ActorHasTag", self_=typed, Tag="avatar:self")))
    fn.cur = not_self
    c_loc = fn.f("Actor:K2_GetActorLocation", self_=typed)
    c_eye = fn.f(M + "Add_VectorVector", A=c_loc,
                 B=fn.f(M + "MakeVector", X=0.0, Y=0.0, Z=fn.f(M + "Multiply_DoubleDouble", A=160.0, B=other_get(fn, typed, "HeightScale", AVATAR_CLASS))))
    adx = fn.f(M + "Subtract_DoubleDouble", A=fn.f(M + "BreakVector", pin="X", InVec=c_loc), B=fn.f(M + "BreakVector", pin="X", InVec=my_loc))
    ady = fn.f(M + "Subtract_DoubleDouble", A=fn.f(M + "BreakVector", pin="Y", InVec=c_loc), B=fn.f(M + "BreakVector", pin="Y", InVec=my_loc))
    ad2 = fn.f(M + "Add_DoubleDouble", A=fn.f(M + "Multiply_DoubleDouble", A=adx, B=adx), B=fn.f(M + "Multiply_DoubleDouble", A=ady, B=ady))
    in_range, _ = fn.branch(fn.all(fn.f(M + "LessEqual_DoubleDouble", A=ad2, B=max_d2), fn.f(M + "Greater_DoubleDouble", A=ad2, B=1.0)))
    fn.cur = in_range
    c_talk = fn.f("Actor:ActorHasTag", self_=typed, Tag="avatar:talking")
    better = fn.any(
        fn.f(M + "Not_PreBool", A=fn.lget("FoundAny")),
        fn.all(c_talk, fn.f(M + "Not_PreBool", A=fn.lget("BestTalk"))),
        fn.all(fn.f(M + "EqualEqual_BoolBool", A=c_talk, B=fn.lget("BestTalk")), fn.f(M + "Less_DoubleDouble", A=ad2, B=fn.lget("BestDist"))),
    )
    take, _ = fn.branch(better)
    fn.cur = take
    fn.set("BestDist", ad2, local=True)
    fn.set("BestTalk", c_talk, local=True)
    fn.set("BestPos", c_eye, local=True)
    fn.set("FoundAny", True, local=True)
    fn.cur = out(loop, "Completed")
    fn.set("HasGazeTarget", fn.lget("FoundAny"))
    fn.set("GazeTarget", fn.lget("BestPos"))

    # Sequence Then_1: solve gaze + ease + saccades
    fn.cur = out(seq, "Then_1")
    seq2 = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(seq2))
    fn.cur = out(seq2, "Then_0")
    has_t, _ = fn.branch(fn.all(fn.get("HasGazeTarget"), fn.f(SYS + "IsValid", Object=fn.get("Figure"))))
    fn.cur = has_t
    # Vector from head world position to GazeTarget, expressed in actor local frame (+X forward, +Y right, +Z up)
    head_t = fn.f("SceneComponent:GetSocketTransform", self_=fn.get("Figure"), InSocketName="head")
    head_pos = fn.f(M + "BreakTransform", pin="Location", InTransform=head_t)
    owner_t = fn.f("Actor:GetTransform", self_=owner)
    loc_v = fn.f(M + "Subtract_VectorVector",
                 A=fn.f(M + "InverseTransformLocation", T=owner_t, Location=fn.get("GazeTarget")),
                 B=fn.f(M + "InverseTransformLocation", T=owner_t, Location=head_pos))
    # Web avatar frame: +z forward = loc_v.X, +x left = -loc_v.Y, +y up = loc_v.Z
    lx = fn.f(M + "BreakVector", pin="X", InVec=loc_v)
    ly = fn.f(M + "BreakVector", pin="Y", InVec=loc_v)
    lz = fn.f(M + "BreakVector", pin="Z", InVec=loc_v)
    ang = FnExpr(fn, {"fx": lx, "ry": ly, "uz": lz, "deg2rad": math.pi / 180.0,
                      "byaw": fn.get("BaseHeadYaw"), "bpitch": fn.get("BaseHeadPitch")}).run("""
        tyaw = atan2(-ry, fx)
        tpitch = atan2(uz, sqrt(fx * fx + ry * ry))
        turn = -byaw * deg2rad
        hpitch = bpitch * deg2rad
    """)
    solved = fn.call(mine("SolveGaze"), TargetYaw=ang["tyaw"], TargetPitch=ang["tpitch"], Turn=ang["turn"], HeadPitch=ang["hpitch"])
    fn.set("WantYaw", out(solved, "OutYaw"), local=True)
    fn.set("WantPitch", out(solved, "OutPitch"), local=True)
    fn.set("WantEx", out(solved, "OutEx"), local=True)
    fn.set("WantEy", out(solved, "OutEy"), local=True)
    fn.set("GotTarget", out(solved, "InCone"), local=True)

    # Sequence Then_1 of seq2: saccade timer + exponential ease
    fn.cur = out(seq2, "Then_1")
    fn.set("SaccadeWait", fn.f(M + "Subtract_DoubleDouble", A=fn.get("SaccadeWait"), B=fn.lget("Dt")))
    sac_seq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(sac_seq))
    fn.cur = out(sac_seq, "Then_0")
    new_sac, _ = fn.branch(fn.f(M + "LessEqual_DoubleDouble", A=fn.get("SaccadeWait"), B=0.0))
    fn.cur = new_sac
    fn.set("SaccadeWait", fn.f(M + "RandomFloatInRange", Min=float(G["saccade"]["interval"][0]), Max=float(G["saccade"]["interval"][1])))
    fn.set("SaccadeTargetX", fn.f(M + "RandomFloatInRange", Min=float(-G["saccade"]["amp"][0]), Max=float(G["saccade"]["amp"][0])))
    fn.set("SaccadeTargetY", fn.f(M + "RandomFloatInRange", Min=float(-G["saccade"]["amp"][1]), Max=float(G["saccade"]["amp"][1])))

    fn.cur = out(sac_seq, "Then_1")
    e = FnExpr(fn, {
        "dt": fn.lget("Dt"), "fol": G["follow"], "sfol": G["saccadeFollow"],
        "wy": fn.lget("WantYaw"), "wp": fn.lget("WantPitch"), "wex": fn.lget("WantEx"), "wey": fn.lget("WantEy"),
        "gy": fn.get("GazeYaw"), "gp": fn.get("GazePitch"), "gex": fn.get("GazeEx"), "gey": fn.get("GazeEy"),
        "stx": fn.get("SaccadeTargetX"), "sty": fn.get("SaccadeTargetY"), "sx": fn.get("SaccadeX"), "sy": fn.get("SaccadeY"),
        "got": fn.lget("GotTarget"), "wt": G["saccade"]["withTarget"],
        "eyex": G["eye"][0], "eyey": G["eye"][1],
    }).run("""
        k = 1 - exp(-dt * fol)
        ks = 1 - exp(-dt * sfol)
        ny = gy + (wy - gy) * k
        np = gp + (wp - gp) * k
        nex = gex + (wex - gex) * k
        ney = gey + (wey - gey) * k
        nsx = sx + (stx - sx) * ks
        nsy = sy + (sty - sy) * ks
        sa = select(got, wt, 1)
        gx = nex * eyex + nsx * sa
        gy_m = ney * eyey + nsy * sa
    """)
    for var, key in (("GazeYaw", "ny"), ("GazePitch", "np"), ("GazeEx", "nex"), ("GazeEy", "ney"),
                     ("SaccadeX", "nsx"), ("SaccadeY", "nsy"), ("GazeX", "gx"), ("GazeY", "gy_m")):
        fn.set(var, e[key])
    fn.finish()
    BP.compile_blueprint(bp)


def _build_step_expression(bp, life, helpers, avatar_cls):
    Fn, cast, other_get = helpers["Fn"], helpers["cast"], helpers["other_get"]
    AVATAR_CLASS, REAL = helpers["AVATAR_CLASS"], helpers["REAL"]
    EX = life["expr"]
    C = EX["cues"]

    fn = Fn(bp, "StepExpression", [("Delta", REAL)])
    # Read owner run speed -> CueRun (AVATAR_GAIT.run: 210..300 cm/s)
    avatar = cast(fn, fn.f("ActorComponent:GetOwner"), avatar_cls)
    spd = other_get(fn, avatar, "Speed", AVATAR_CLASS)
    run_auto = FnExpr(fn, {"spd": spd}).run("r = clamp((spd - 210) / 90, 0, 1)")["r"]
    run_eff = fn.f(M + "FMax", A=run_auto, B=fn.get("CueRun"))
    e = FnExpr(fn, {
        "dt": fn.params["Delta"], "rise": EX["rise"], "fall": EX["fall"],
        "wave": fn.get("CueWave"), "hug": fn.get("CueHug"), "kiss": fn.get("CueKiss"),
        "laugh": fn.get("CueLaugh"), "scream": fn.get("CueScream"), "cry": fn.get("CueCry"),
        "gym": fn.get("CueGym"), "run": run_eff, "flinch": fn.get("FlinchT"),
        "cw": C["wave"], "ch": C["hug"], "ck": C["kiss"], "cl": C["laugh"],
        "cs": C["scream"], "cc": C["cry"], "chit": C["hit"], "cg": C["gym"], "cr": C["run"],
        "sm": fn.get("ExprSmile"), "su": fn.get("ExprSurprise"), "gr": fn.get("ExprGrimace"),
    }).run("""
        d = clamp(dt, 0, 0.25)
        g_gr = max(max(select(flinch > 0, chit, 0), clamp(cry, 0, 1) * cc), max(clamp(gym, 0, 1) * cg, clamp(run, 0, 1) * cr))
        g_sm0 = max(max(clamp(wave, 0, 1) * cw, clamp(hug, 0, 1) * ch), max(clamp(kiss, 0, 1) * ck, clamp(laugh, 0, 1) * cl))
        g_sm = g_sm0 * (1 - g_gr)
        g_su = clamp(scream, 0, 1) * cs * (1 - g_gr)
        nfl = max(0, flinch - d)
        r_sm = select(g_sm > sm, rise, fall)
        r_su = select(g_su > su, rise, fall)
        r_gr = select(g_gr > gr, rise, fall)
        nsm0 = sm + (g_sm - sm) * (1 - exp(-r_sm * d))
        nsu0 = su + (g_su - su) * (1 - exp(-r_su * d))
        ngr0 = gr + (g_gr - gr) * (1 - exp(-r_gr * d))
        nsm = select(nsm0 < 0.001 and g_sm <= 0, 0, nsm0)
        nsu = select(nsu0 < 0.001 and g_su <= 0, 0, nsu0)
        ngr = select(ngr0 < 0.001 and g_gr <= 0, 0, ngr0)
    """)
    for var, key in (("FlinchT", "nfl"), ("ExprSmile", "nsm"), ("ExprSurprise", "nsu"), ("ExprGrimace", "ngr")):
        fn.set(var, e[key])
    fn.finish()
    BP.compile_blueprint(bp)


def _build_step_talking(bp, life, helpers):
    Fn, out, link = helpers["Fn"], helpers["out"], helpers["link"]
    REAL = helpers["REAL"]
    MO, TK = life["mouth"], life["talk"]

    fn = Fn(bp, "StepTalking", [("Delta", REAL)])
    fn.local("Dt", REAL)
    fn.local("TargetMouth", REAL, "0")
    fn.set("Dt", fn.f(M + "FClamp", Value=fn.params["Delta"], Min=0.0, Max=0.25), local=True)

    seq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(seq))

    # Then_0: advance talking clock & compute target mouth opening from Swedish speech cadence
    fn.cur = out(seq, "Then_0")
    is_talk, _ = fn.branch(fn.get("Talking"))
    fn.cur = is_talk
    fn.set("TalkElapsed", fn.f(M + "Add_DoubleDouble", A=fn.get("TalkElapsed"), B=fn.lget("Dt")))
    over, talking_now = fn.branch(fn.all(fn.f(M + "Greater_DoubleDouble", A=fn.get("TalkDuration"), B=0.0),
                                         fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("TalkElapsed"), B=fn.get("TalkDuration"))))
    fn.cur = over
    fn.set("Talking", False)
    fn.exec_call(A + "Array_RemoveItem", TargetArray=helpers["other_get"](fn, fn.f("ActorComponent:GetOwner"), "Tags", "/Script/Engine.Actor"), Item="avatar:talking")
    fn.cur = talking_now
    # Syllable rhythm matching AVATAR_MOUTH.rate (~13 letters/s ≈ 5 syllables/s)
    m_goal = FnExpr(fn, {"t": fn.get("TalkElapsed"), "rate": MO["rate"], "v": MO["vowel"], "c": MO["consonant"]}).run("""
        s1 = 0.5 + 0.5 * sin(t * rate * 2.4)
        s2 = 0.5 + 0.5 * sin(t * rate * 1.13 + 1.7)
        goal = c * 0.5 + (v - c * 0.5) * s1 * (0.45 + 0.55 * s2)
    """)["goal"]
    fn.set("TargetMouth", m_goal, local=True)

    # Then_1: ease MouthValue + AVATAR_TALK head nod & tilt
    fn.cur = out(seq, "Then_1")
    e = FnExpr(fn, {
        "dt": fn.lget("Dt"), "m": fn.get("MouthValue"), "mg": fn.lget("TargetMouth"), "mfol": MO["follow"],
        "talking": fn.get("Talking"), "amt": fn.get("TalkAmt"), "rise": TK["rise"], "fall": TK["fall"],
        "time": fn.get("TalkTime"), "phase": fn.get("TalkPhase"), "wait": fn.get("TalkWait"),
        "nodT": fn.get("TalkNodT"), "nodAmp": fn.get("TalkNodAmp"),
        "nod": TK["nod"], "nodDur": TK["nodDur"], "tilt": TK["tilt"], "tiltHz": TK["tiltHz"],
        "rad2deg": 180.0 / math.pi, "twopi": 2.0 * math.pi, "pi": math.pi,
    }).run("""
        nm0 = m + (mg - m) * min(1, dt * mfol)
        nm = select(nm0 < 0.002, 0, nm0)
        goal = select(talking, 1, 0)
        rate = select(goal > amt, rise, fall)
        na0 = amt + (goal - amt) * (1 - exp(-rate * dt))
        na = select(goal <= 0 and na0 < 0.004, 0, na0)
        nt = time + dt
        nw = wait - dt
        nnT = nodT + dt
        nodWave = select(nnT < nodDur, sin(pi * nnT / nodDur) * nodAmp, 0)
        hp = -nod * nodWave * na * rad2deg
        hr = tilt * na * sin(twopi * tiltHz * nt + phase) * rad2deg
    """)
    for var, key in (("MouthValue", "nm"), ("TalkAmt", "na"), ("TalkTime", "nt"),
                     ("TalkWait", "nw"), ("TalkNodT", "nnT"), ("TalkHeadPitch", "hp"), ("TalkHeadRoll", "hr")):
        fn.set(var, e[key])
    # Trigger a new nod every TalkWait <= 0 while talking
    nod_due, _ = fn.branch(fn.all(fn.get("Talking"), fn.f(M + "LessEqual_DoubleDouble", A=fn.get("TalkWait"), B=0.0)))
    fn.cur = nod_due
    fn.set("TalkWait", fn.f(M + "RandomFloatInRange", Min=float(TK["gap"][0]), Max=float(TK["gap"][1])))
    fn.set("TalkNodT", 0.0)
    fn.set("TalkNodAmp", fn.f(M + "RandomFloatInRange", Min=float(TK["amp"][0]), Max=float(TK["amp"][1])))
    fn.finish()
    BP.compile_blueprint(bp)


def _build_weather(bp, life, helpers, sky_cls, step_cls):
    Fn, out, link = helpers["Fn"], helpers["out"], helpers["link"]
    cast, other_get, mine = helpers["cast"], helpers["other_get"], helpers["mine"]
    REAL = helpers["REAL"]
    WT, OW = life["wet"], life["outer"]

    # ReadWeather(): populate Outdoors, WeatherRain, WeatherSnow, WeatherHail, WeatherTemp
    fn = Fn(bp, "ReadWeather", [])
    ovr, live = fn.branch(fn.get("UseWeatherOverride"))
    fn.cur = ovr
    for dst, src in (("Outdoors", "OverrideOutdoors"), ("WeatherRain", "OverrideRain"), ("WeatherSnow", "OverrideSnow"),
                     ("WeatherHail", "OverrideHail"), ("WeatherTemp", "OverrideTemp")):
        fn.set(dst, fn.get(src))
    fn.finish()

    fn.cur = live
    seq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(seq))

    # Then_0: read BP_LundenSky (cached on SkyRef)
    fn.cur = out(seq, "Then_0")
    sseq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(sseq))
    fn.cur = out(sseq, "Then_0")
    no_sky, _ = fn.branch(fn.f(M + "Not_PreBool", A=fn.f(SYS + "IsValid", Object=fn.get("SkyRef"))))
    fn.cur = no_sky
    found_sky = fn.exec_call("GameplayStatics:GetActorOfClass", ActorClass=SKY_CLASS)  # impure in UE 5.8: on the chain
    fn.set("SkyRef", out(found_sky, "ReturnValue"))
    fn.cur = out(sseq, "Then_1")
    has_sky, _ = fn.branch(fn.f(SYS + "IsValid", Object=fn.get("SkyRef")))
    fn.cur = has_sky
    sky = cast(fn, fn.get("SkyRef"), sky_cls)
    fn.set("WeatherRain", other_get(fn, sky, "Rain", SKY_CLASS))
    fn.set("WeatherSnow", other_get(fn, sky, "Snow", SKY_CLASS))
    fn.set("WeatherHail", other_get(fn, sky, "Hail", SKY_CLASS))
    fn.set("WeatherTemp", other_get(fn, sky, "Temperature", SKY_CLASS))
    fn.set("WindSpeed", other_get(fn, sky, "WindSpeed", SKY_CLASS))
    fn.set("WindFrom", other_get(fn, sky, "WindFromDeg", SKY_CLASS))

    # Then_1: check Outdoors via player's BPC_LundenStepSurface.StepInfo(OwnerLocation)
    fn.cur = out(seq, "Then_1")
    pseq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(pseq))
    fn.cur = out(pseq, "Then_0")
    no_step, _ = fn.branch(fn.f(M + "Not_PreBool", A=fn.f(SYS + "IsValid", Object=fn.get("StepRef"))))
    fn.cur = no_step
    pawn = fn.f("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    has_p, _ = fn.branch(fn.f(SYS + "IsValid", Object=pawn))
    fn.cur = has_p
    fn.set("StepRef", fn.f("Actor:GetComponentByClass", self_=pawn, ComponentClass=STEP_CLASS))
    fn.cur = out(pseq, "Then_1")
    has_st, _ = fn.branch(fn.f(SYS + "IsValid", Object=fn.get("StepRef")))
    fn.cur = has_st
    st = cast(fn, fn.get("StepRef"), step_cls)
    loc = fn.f("Actor:K2_GetActorLocation", self_=fn.f("ActorComponent:GetOwner"))
    info = fn.exec_call(STEP_CLASS + ":StepInfo", self_=st, Location=loc)
    fn.set("Outdoors", out(info, "Outdoor"))
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)

    # StepWind(Delta): #2348 src/windsim.js windPower eased (src/sitewind.js), faded indoors (src/avatarwind.js)
    W = life["wind"]
    fn = Fn(bp, "StepWind", [("Delta", REAL)])
    e = FnExpr(fn, {"dt": fn.params["Delta"], "v": fn.get("WindSpeed"), "out": fn.get("Outdoors"),
                    "seen": fn.get("WindSeen"), "pw": fn.get("WindPow"), "on": fn.get("WindOn"), "wf": fn.get("WindFrom"),
                    "full": W["power"]["full"], "gamma": W["power"]["gamma"], "knee": W["power"]["knee"],
                    "span": W["power"]["top"] - W["power"]["knee"], "tau": W["powerEase"], "fade": W["ease"],
                    "rad": math.pi / 180.0}).run("""
        lin = pow(clamp(v / full, 0, 1), gamma)
        goal = select(lin <= knee, lin, knee + span * (1 - exp(0 - (lin - knee) / span)))
        np = select(seen, pw + (goal - pw) * (1 - exp(0 - dt / tau)), goal)
        target = select(out, 1, 0)
        o = select(seen, on + (target - on) * (1 - exp(0 - dt / fade)), target)
        no = select(o < 0.03 and not out, 0, o)
        dx = 0 - sin(wf * rad)
        dz = cos(wf * rad)
    """)
    fn.set("WindState", fn.f(M + "MakeVector", X=e["dx"], Y=e["dz"], Z=fn.f(M + "Multiply_DoubleDouble", A=e["np"], B=e["no"])))
    fn.set("WindPow", e["np"])
    fn.set("WindOn", e["no"])
    fn.set("WindSeen", True)
    fn.set("WindHat", fn.f(M + "SelectFloat", A=0.0, B=1.0, bPickA=fn.f(
        M + "Greater_IntInt", A=fn.f(mine("LookField"), pin="Value", Name="hat"), B=0)))
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)

    # StepWeather(Delta): exact src/avatarweather.js stepWet + src/avataroutwear.js stepOuter
    fn = Fn(bp, "StepWeather", [("Delta", REAL)])
    e = FnExpr(fn, {
        "dt0": fn.params["Delta"], "maxGap": WT["maxGap"],
        "out": fn.get("Outdoors"), "rain": fn.get("WeatherRain"), "snow": fn.get("WeatherSnow"),
        "hail": fn.get("WeatherHail"), "temp": fn.get("WeatherTemp"),
        "wet": fn.get("Wet"), "sn": fn.get("Snow"),
        "wetRate": WT["wetRate"], "snowRate": WT["snowRate"], "hailK": WT["hail"],
        "meltIn": WT["meltIndoor"], "meltOut": WT["meltOutdoor"], "meltWet": WT["meltToWet"],
        "dryIn": WT["dryIndoor"], "dryOut": WT["dryOutdoor"],
    }).run("""
        dt = clamp(dt0, 0, maxGap)
        r_fall = select(snow > 0.001, 0, select(hail, rain * hailK, rain))
        f_fall = select(snow > 0.001, snow, 0)
        r = select(out, r_fall, 0)
        f = select(out, f_fall, 0)
        w1 = wet + r * wetRate * dt
        s1 = sn + f * snowRate * dt
        melt = select(not out, meltIn * dt, select(f <= 0 and temp > 0, meltOut * temp * dt, 0))
        m = select(melt > 0, min(melt, s1), 0)
        s2 = s1 - m
        w2 = w1 + m * meltWet
        w3 = select(r <= 0 and m <= 0, w2 - select(out, dryOut, dryIn) * dt, w2)
        nw = clamp(w3, 0, 1)
        ns = clamp(s2, 0, 1)
    """)
    fn.set("Wet", e["nw"])
    fn.set("Snow", e["ns"])

    # Outerwear state machine (src/avataroutwear.js stepOuter)
    outer_choice = fn.f(mine("LookField"), pin="Value", Name="outer")
    outer_mode = fn.f(mine("LookField"), pin="Value", Name="outerMode")
    has_outer = fn.f(M + "Greater_IntInt", A=outer_choice, B=0)
    # stepOuter's `preview` (#2348: WBP_LundenLookMenu sets OuterPreview on the own mirror figure while it is open) counts
    # as mode 'always'
    always_on = fn.f(M + "BooleanOR", A=fn.f(M + "EqualEqual_IntInt", A=outer_mode, B=1), B=fn.get("OuterPreview"))
    ow = FnExpr(fn, {
        "dt": fn.params["Delta"], "out": fn.get("Outdoors"),
        "rain": fn.get("WeatherRain"), "snow": fn.get("WeatherSnow"), "temp": fn.get("WeatherTemp"),
        "was": fn.get("OuterWorn"), "ind": fn.get("OuterIndoorT"),
        "hasO": has_outer, "alw": always_on,
        "coldB": OW["coldBelow"], "warmA": OW["warmAbove"], "rMin": OW["rainMin"], "delay": OW["takeOffDelay"],
    }).run("""
        d = clamp(dt, 0, 1)
        ind_next = select(not hasO or alw or out, 0, ind + d)
        fall = rain > rMin or snow > rMin
        ask = fall or temp < select(was, warmA, coldB)
        worn_auto = select(out, ask, select(ind_next >= delay, 0, select(was, 1, 0)))
        worn_f = select(not hasO, 0, select(alw, 1, worn_auto))
        want_worn = worn_f > 0.5
    """)
    fn.set("OuterIndoorT", ow["ind_next"])
    changed, _ = fn.branch(fn.f(M + "NotEqual_BoolBool", A=ow["want_worn"], B=fn.get("OuterWorn")))
    fn.cur = changed
    fn.set("OuterWorn", ow["want_worn"])
    has_fig, _ = fn.branch(fn.f(SYS + "IsValid", Object=fn.get("Figure")))
    fn.cur = has_fig
    fn.exec_call(mine("ChoosePieces"))
    fn.exec_call(mine("ColourLook"))
    fn.finish()
    BP.compile_blueprint(bp)


def _build_sway(bp, life, helpers):
    """StepSway(Delta): src/avatarsway.js stepSway without the wind (M_LundenLook adds the wind's target itself, see
    wind_code). Each bone's drive (`drive`): its acceleration in its own axes and its yaw acceleration, from the rendered
    head and torso (finite differences, low-passed, reset after a jump of the figure or a long gap); each group's damped
    spring (`stepSpring`) relaxes to -gain * a / omega^2 and overshoots by its damping, held between its walls. The spring
    is stepped exactly (the damped oscillator's closed form over the frame) instead of the web's fixed 1/120 s sub-steps:
    the same motion without a loop, stable at any frame time; the walls are applied once per frame."""
    Fn = helpers["Fn"]
    BOOL, REAL, VECTOR = helpers["BOOL"], helpers["REAL"], helpers["VECTOR"]
    SW = life["sway"]
    fn = Fn(bp, "StepSway", [("Delta", REAL)])
    zero = "0,0,0"
    xyz = lambda v: [fn.f(M + "BreakVector", pin=c, InVec=v) for c in "XYZ"]  # noqa: E731
    make = lambda c: fn.f(M + "MakeVector", X=c[0], Y=c[1], Z=c[2])  # noqa: E731
    dot = lambda a, b: fn.f(M + "Dot_VectorVector", A=a, B=b)  # noqa: E731
    fig = fn.get("Figure")
    dt = fn.params["Delta"]
    k = FnExpr(fn, {"dt": dt, "f": SW["accelFilter"]}).run("k = 1 - exp(0 - max(dt, 0) / f)")["k"]
    for bone, B in (("head", "Head"), ("torso", "Torso")):
        for name, kind in (("P", VECTOR), ("AX", VECTOR), ("AY", VECTOR), ("AZ", VECTOR), ("Reset", BOOL), ("Has", BOOL),
                           ("NV", VECTOR), ("NRate", REAL), ("NAcc", VECTOR), ("NAlpha", REAL),
                           ("A0", REAL), ("A1", REAL), ("A2", REAL), ("AL", REAL)):
            fn.local(B + name, kind)
        L = lambda n: fn.lget(B + n)  # noqa: E731
        T = fn.f("SceneComponent:GetSocketTransform", self_=fig, InSocketName=bone)
        fn.set(B + "P", fn.f(M + "Multiply_VectorFloat", A=fn.f(M + "BreakTransform", pin="Location", InTransform=T),
                                    B=fn.f(SYS + "MakeLiteralDouble", Value=0.01)), local=True)  # (#3208: a typed B)
        # the web bone's axes (x left, y up, z forward) in the world: WEB_TO_BONE_*
        for axis, d in (("AX", "1,0,0"), ("AY", "0,0,1"), ("AZ", "0,-1,0")):
            T = fn.f("SceneComponent:GetSocketTransform", self_=fig, InSocketName=bone)
            fn.set(B + axis, fn.f(M + "Normal", A=fn.f(M + "TransformDirection", T=T, Direction=d), Tolerance=0.0001), local=True)
        jump = fn.f(M + "VSize", A=fn.f(M + "Subtract_VectorVector", A=L("P"), B=fn.get(f"Sway{B}Pos")))
        e = FnExpr(fn, {"dt": dt, "seen": fn.get(f"Sway{B}Seen"), "jump": jump, "gap": SW["maxDt"] * 4,
                        "far": SW["resetDistance"]}).run("r = not seen or dt <= 0 or dt > gap or jump > far")
        fn.set(B + "Reset", e["r"], local=True)
        fn.set(B + "Has", fn.f(M + "BooleanAND", A=fn.get(f"Sway{B}Has"), B=fn.f(M + "Not_PreBool", A=L("Reset"))), local=True)
        h = fn.f(M + "FMax", A=dt, B=0.0001)
        nv = fn.f(M + "Divide_VectorFloat", A=fn.f(M + "Subtract_VectorVector", A=L("P"), B=fn.get(f"Sway{B}Pos")), B=h)
        fn.set(B + "NV", fn.f(M + "SelectVector", A=zero, B=nv, bPickA=L("Reset")), local=True)
        # the yaw turned since the last sample: forward towards the last left (+) about the bone's up, as the web's
        # atan2(az.x, az.z) grows towards the bone's +x; the same in a mirrored figure
        e = FnExpr(fn, {"dt": h, "rs": L("Reset"), "s": dot(L("AZ"), fn.get(f"Sway{B}Ax")), "c": dot(L("AZ"), fn.get(f"Sway{B}Az"))}).run(
            "r = select(rs, 0, atan2(s, c) / dt)")
        fn.set(B + "NRate", e["r"], local=True)
        target = fn.f(M + "Divide_VectorFloat", A=fn.f(M + "Subtract_VectorVector", A=L("NV"), B=fn.get(f"Sway{B}Vel")), B=h)
        fn.set(B + "NAcc", fn.f(M + "SelectVector", A=fn.f(M + "VLerp", A=fn.get(f"Sway{B}Acc"), B=target, Alpha=k), B=zero,
                                bPickA=L("Has")), local=True)
        e = FnExpr(fn, {"dt": h, "has": L("Has"), "al": fn.get(f"Sway{B}Alpha"), "nr": L("NRate"), "r": fn.get(f"Sway{B}Rate"),
                        "k": k}).run("n = select(has, al + ((nr - r) / dt - al) * k, 0)")
        fn.set(B + "NAlpha", e["n"], local=True)
        for var, src in (("Pos", L("P")), ("Vel", L("NV")), ("Acc", L("NAcc")), ("Ax", L("AX")), ("Az", L("AZ")),
                         ("Rate", L("NRate")), ("Alpha", L("NAlpha")), ("Has", fn.f(M + "Not_PreBool", A=L("Reset"))), ("Seen", True)):
            fn.set(f"Sway{B}{var}", src)
        top = SW["accelMax"]
        for i, axis in enumerate(("AX", "AY", "AZ")):
            fn.set(f"{B}A{i}", fn.f(M + "FClamp", Value=dot(L("NAcc"), L(axis)), Min=-top, Max=top), local=True)
        fn.set(B + "AL", fn.f(M + "FClamp", Value=L("NAlpha"), Min=-3 * top, Max=3 * top), local=True)

    for group, G, B in (("hair", "Hair", "Head"), ("bun", "Bun", "Head"), ("hem", "Hem", "Torso")):
        g = SW[group]
        w, z = g["omega"], g["zeta"]
        wd = w * math.sqrt(1 - z * z)
        fn.local(G + "P", VECTOR)
        fn.local(G + "V", VECTOR)
        p, v = xyz(fn.get(f"Sway{G}")), xyz(fn.get(f"Sway{G}V"))
        env = {"dt": dt, "maxdt": SW["maxDt"], "zw": z * w, "w2": w * w, "wd": wd, "gain": g["gain"], "r": g["r"],
               "al": fn.lget(B + "AL")}
        lines = ["h = clamp(dt, 0, maxdt)", "E = exp(0 - zw * h)", "C = cos(wd * h)", "Sn = sin(wd * h)"]
        for i in range(3):
            env.update({f"p{i}": p[i], f"v{i}": v[i], f"a{i}": fn.lget(f"{B}A{i}"), f"lo{i}": g["min"][i], f"hi{i}": g["max"][i]})
            push = f"gain * (0 - a{i} + al * r)" if i == 0 else f"gain * (0 - a{i})"
            lines += [f"e{i} = {push} / w2", f"x{i} = p{i} - e{i}",
                      f"q{i} = e{i} + E * (x{i} * C + (v{i} + zw * x{i}) / wd * Sn)",
                      f"u{i} = E * (v{i} * C - (zw * v{i} + w2 * x{i}) / wd * Sn)",
                      f"P{i} = clamp(q{i}, lo{i}, hi{i})",
                      f"V{i} = select((q{i} < lo{i} and u{i} < 0) or (q{i} > hi{i} and u{i} > 0), 0, u{i})"]
        e = FnExpr(fn, env).run("\n".join(lines))
        if g["min"][1] == g["max"][1]:  # (the hem has no height of its own)
            e["P1"], e["V1"] = float(g["min"][1]), 0.0
        fn.set(G + "P", make([e["P0"], e["P1"], e["P2"]]), local=True)
        fn.set(G + "V", make([e["V0"], e["V1"], e["V2"]]), local=True)
        fn.set(f"Sway{G}", fn.lget(G + "P"))
        fn.set(f"Sway{G}V", fn.lget(G + "V"))
    fn.finish()
    BP.compile_blueprint(bp)


def _build_breath(bp, life, helpers, avatar_cls):
    Fn, out, inp, link = helpers["Fn"], helpers["out"], helpers["inp"], helpers["link"]
    cast, other_get, get_at, mine = helpers["cast"], helpers["other_get"], helpers["get_at"], helpers["mine"]
    REAL, INT, VECTOR = helpers["REAL"], helpers["INT"], helpers["VECTOR"]
    AVATAR_CLASS = helpers["AVATAR_CLASS"]
    BR, CH = life["breath"], life["chest"]

    # EmitPuff(Origin, Dir, Alpha, Effort, Brightness): lazily creates up to PUFF_POOL planes and activates next slot
    fn = Fn(bp, "EmitPuff", [("Origin", VECTOR), ("Dir", VECTOR), ("Alpha", REAL), ("Effort", REAL), ("Brightness", REAL)])
    fn.local("Idx", INT, "0")
    fn.local("Comp", BP.get_object_reference_type(u.StaticMeshComponent))
    fn.local("Mid", BP.get_object_reference_type(u.MaterialInstanceDynamic))
    ok, _ = fn.branch(fn.all(fn.f(M + "Greater_DoubleDouble", A=fn.params["Alpha"], B=0.002),
                             fn.f(M + "Not_PreBool", A=fn.get("IsOwnBody"))))
    fn.cur = ok
    seq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(seq))

    # Then_0: ensure PUFF_POOL plane components & MIDs exist
    fn.cur = out(seq, "Then_0")
    need_pool, _ = fn.branch(fn.f(M + "Less_IntInt", A=fn.f(A + "Array_Length", TargetArray=fn.get("PuffComps")), B=PUFF_POOL))
    fn.cur = need_pool
    owner = fn.f("ActorComponent:GetOwner")
    loop = fn.macro("ForLoop", FirstIndex=0, LastIndex=PUFF_POOL - 1)
    fn.cur = out(loop, "LoopBody")
    add = fn.exec_call("Actor:AddComponentByClass", self_=owner, Class="/Script/Engine.StaticMeshComponent",
                       bManualAttachment=False, RelativeTransform=fn.f(M + "MakeTransform", Scale="1,1,1"))
    comp = cast(fn, out(add, "ReturnValue"), u.StaticMeshComponent.static_class())
    fn.exec_call("StaticMeshComponent:SetStaticMesh", self_=comp, NewMesh="/Engine/BasicShapes/Plane.Plane")
    fn.exec_call("PrimitiveComponent:SetCollisionEnabled", self_=comp, NewType="NoCollision")
    fn.exec_call("PrimitiveComponent:SetCastShadow", self_=comp, NewCastShadow=False)
    fn.exec_call("PrimitiveComponent:SetVisibleInSceneCaptureOnly", self_=comp, bValue=fn.get("CaptureOnly"))
    fn.exec_call("SceneComponent:SetVisibility", self_=comp, bNewVisibility=False, bPropagateToChildren=False)
    mid = fn.exec_call("PrimitiveComponent:CreateDynamicMaterialInstance", self_=comp, ElementIndex=0,
                       SourceMaterial=PUFF_MATERIAL + "." + PUFF_MATERIAL.rsplit("/", 1)[1], OptionalName="None")
    fn.exec_call(A + "Array_Add", TargetArray=fn.get("PuffComps"), NewItem=comp)
    fn.exec_call(A + "Array_Add", TargetArray=fn.get("PuffMats"), NewItem=out(mid))

    # Then_1: fill next ring-buffer slot
    fn.cur = out(seq, "Then_1")
    fn.set("Idx", fn.f(M + "Percent_IntInt", A=fn.get("PuffCursor"), B=PUFF_POOL), local=True)
    fn.set("PuffCursor", fn.f(M + "Add_IntInt", A=fn.get("PuffCursor"), B=1))
    e = FnExpr(fn, {
        "ef": fn.params["Effort"],
        "sp0": BR["speed"][0] * 100.0, "sp1": BR["speed"][1] * 100.0,
        "lf0": BR["life"][0], "lf1": BR["life"][1],
        "sz0": BR["size"][0] * 100.0, "sz1": BR["size"][1] * 100.0,
    }).run("""
        spd = sp0 + (sp1 - sp0) * ef
        life = lf0 + (lf1 - lf0) * ef
        sz = sz0 + (sz1 - sz0) * ef
    """)
    vel = fn.f(M + "Add_VectorVector",
               A=fn.f(M + "Multiply_VectorFloat", A=fn.params["Dir"], B=e["spd"]),
               B=fn.f(M + "MakeVector", X=0.0, Y=0.0, Z=float(BR["rise"] * 100.0)))
    idx = fn.lget("Idx")
    seed = fn.f(M + "RandomFloat")
    for arr, val in (("PuffPos", fn.params["Origin"]), ("PuffVel", vel), ("PuffAge", 0.0), ("PuffLife", e["life"]),
                     ("PuffSize", e["sz"]), ("PuffAlpha", fn.params["Alpha"]), ("PuffSeed", seed), ("PuffActive", True)):
        fn.exec_call(A + "Array_Set", TargetArray=fn.get(arr), Index=idx, Item=val, bSizeToFit=True)
    fn.set("Mid", get_at(fn, fn.get("PuffMats"), idx), local=True)
    fn.exec_call("MaterialInstanceDynamic:SetScalarParameterValue", self_=fn.lget("Mid"), ParameterName="Seed", Value=seed)
    fn.exec_call("MaterialInstanceDynamic:SetScalarParameterValue", self_=fn.lget("Mid"), ParameterName="Brightness", Value=fn.params["Brightness"])
    fn.set("Comp", get_at(fn, fn.get("PuffComps"), idx), local=True)
    fn.exec_call("SceneComponent:SetVisibility", self_=fn.lget("Comp"), bNewVisibility=True, bPropagateToChildren=False)
    fn.set("PuffCount", fn.f(M + "Add_IntInt", A=fn.get("PuffCount"), B=1))
    fn.finish()
    BP.compile_blueprint(bp)

    # StepBreath(Delta): exact src/avatarbreath.js + src/avatarchest.js + puff integration
    fn = Fn(bp, "StepBreath", [("Delta", REAL)])
    avatar = cast(fn, fn.f("ActorComponent:GetOwner"), avatar_cls)
    spd = other_get(fn, avatar, "Speed", AVATAR_CLASS)
    e = FnExpr(fn, {
        "dt0": fn.params["Delta"], "maxDt": BR["maxDt"],
        "spd": spd, "cueRun": fn.get("CueRun"), "gym": fn.get("CueGym"), "gymK": BR["gym"],
        "heat": fn.get("BreathHeat"), "pant": fn.get("BreathPant"), "phase": fn.get("BreathPhase"),
        "build": BR["build"], "cool": BR["cool"], "fl0": BR["flushAt"][0], "fl1": BR["flushAt"][1],
        "sh0": BR["sheenAt"][0], "sh1": BR["sheenAt"][1], "p0": BR["pant"][0], "p1": BR["pant"][1],
        "r0": BR["rate"][0], "r1": BR["rate"][1], "hb": BR["heatBreath"], "ex": BR["exhale"],
        "temp": fn.get("WeatherTemp"), "snow": fn.get("WeatherSnow"),
        "coldT": BR["cold"], "warmT": BR["warm"], "snowMin": BR["snowMin"],
        "pause": CH["pause"], "pi": math.pi,
        "ch0": CH["chest"][0], "ch1": CH["chest"][1], "be0": CH["belly"][0], "be1": CH["belly"][1],
        "shd0": CH["shoulder"][0], "shd1": CH["shoulder"][1], "ln0": CH["lean"][0], "ln1": CH["lean"][1],
        "rad2deg": 180.0 / math.pi,
        # #2348: slower breathing asleep (src/avatarsleep.js, AVATAR_SLEEP.breath)
        "sleep": fn.get("SleepDepth") if helpers.get("gestures") else 0.0,
        "slow": 1.0 - json.loads((Path(__file__).resolve().parents[1] / "avatar-sleep.json").read_text(encoding="utf-8"))["sleep"]["breath"],
    }).run("""
        dt = clamp(dt0, 0, maxDt)
        run = max(clamp((spd - 210) / 90, 0, 1), clamp(cueRun, 0, 1))
        ef = max(run, select(gym > 0, gymK, 0))
        nh = clamp(select(ef > 0, heat + ef * dt / build, heat - dt / cool), 0, 1)
        fl = smooth(fl0, fl1, nh)
        sh = smooth(sh0, sh1, nh)
        ptau = select(ef > pant, p0, p1)
        npant = clamp(pant + (ef - pant) * (1 - exp(-dt / ptau)), 0, 1)
        k = max(ef, npant)
        drv = max(k, nh * hb)
        rate = (r0 + (r1 - r0) * drv) * (1 - slow * sleep)
        nph = fmod(phase + rate * dt, 1)
        crossed = select(phase < ex, select(nph >= ex or nph < phase, 1, 0), select(nph >= ex and nph < phase, 1, 0))
        exhaled = crossed > 0.5
        cold = max(1 - smooth(coldT, warmT, temp), select(snow > 0.001, snowMin, 0))
        wave = select(nph < ex, 0.5 - 0.5 * cos(pi * nph / ex), 0.5 + 0.5 * cos(pi * min(1, (nph - ex) / ((1 - ex) * (1 - pause)))))
        b_ch = (ch0 + (ch1 - ch0) * drv) * wave
        b_be = (be0 + (be1 - be0) * drv) * wave
        b_sh = (shd0 + (shd1 - shd0) * drv) * wave
        b_ln = (ln0 + (ln1 - ln0) * drv) * wave * rad2deg
        dens = cold * (0.5 + 0.25 * drv)
    """)
    for var, key in (("BreathHeat", "nh"), ("BreathFlush", "fl"), ("BreathSheen", "sh"),
                     ("BreathPant", "npant"), ("BreathDrive", "drv"), ("BreathPhase", "nph"),
                     ("Coldness", "cold"), ("BreathWaveVal", "wave"), ("BreathChest", "b_ch"),
                     ("BreathBelly", "b_be"), ("BreathShoulder", "b_sh"), ("BreathLeanDeg", "b_ln")):
        fn.set(var, e[key])

    seq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(seq))

    # Then_0: emit a cold breath puff on exhale outdoors
    fn.cur = out(seq, "Then_0")
    do_emit, _ = fn.branch(fn.all(e["exhaled"], fn.get("Outdoors"),
                                  fn.f(M + "Greater_DoubleDouble", A=fn.get("Coldness"), B=0.01),
                                  fn.f(SYS + "IsValid", Object=fn.get("Figure"))))
    fn.cur = do_emit
    head_t = fn.f("SceneComponent:GetSocketTransform", self_=fn.get("Figure"), InSocketName="head")
    # Mouth offset in bone space (glTF mouth [0, 0.042, 0.12] -> UE bone (0, -12, 4.2) cm)
    mx, my, mz = BR["mouth"]
    mouth_bone = f"(X={mx * 100.0:.3f},Y={-mz * 100.0:.3f},Z={my * 100.0:.3f})"
    mouth_w = fn.f(M + "TransformLocation", T=head_t, Location=mouth_bone)
    head_o = fn.f(M + "BreakTransform", pin="Location", InTransform=head_t)
    fwd_raw = fn.f(M + "Subtract_VectorVector",
                   A=fn.f(M + "TransformLocation", T=head_t, Location=WEB_TO_BONE_Z), B=head_o)
    fwd_w = fn.f(M + "Divide_VectorFloat", A=fwd_raw, B=fn.f(M + "FMax", A=fn.f(M + "VSize", A=fwd_raw), B=0.0001))
    fn.exec_call(mine("EmitPuff"), Origin=mouth_w, Dir=fwd_w, Alpha=e["dens"], Effort=fn.get("BreathDrive"), Brightness=0.95)

    # Then_1: update live puffs (drag, buoyancy, size growth, alpha fade, face camera)
    fn.cur = out(seq, "Then_1")
    has_puffs, _ = fn.branch(fn.f(M + "Greater_IntInt", A=fn.f(A + "Array_Length", TargetArray=fn.get("PuffComps")), B=0))
    fn.cur = has_puffs
    cam = fn.f("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    cam_pos = fn.f("PlayerCameraManager:GetCameraLocation", self_=cam)
    loop = fn.macro("ForLoop", FirstIndex=0, LastIndex=PUFF_POOL - 1)
    fn.cur = out(loop, "LoopBody")
    i = out(loop, "Index")
    alive, _ = fn.branch(get_at(fn, fn.get("PuffActive"), i))
    fn.cur = alive
    dt_p = fn.f(M + "FClamp", Value=fn.params["Delta"], Min=0.0, Max=0.1)
    age_n = fn.f(M + "Add_DoubleDouble", A=get_at(fn, fn.get("PuffAge"), i), B=dt_p)
    life_i = get_at(fn, fn.get("PuffLife"), i)
    comp_i = get_at(fn, fn.get("PuffComps"), i)
    expired, running = fn.branch(fn.f(M + "GreaterEqual_DoubleDouble", A=age_n, B=life_i))
    fn.cur = expired
    fn.exec_call(A + "Array_Set", TargetArray=fn.get("PuffActive"), Index=i, Item=False, bSizeToFit=False)
    fn.exec_call("SceneComponent:SetVisibility", self_=comp_i, bNewVisibility=False, bPropagateToChildren=False)
    fn.cur = running
    fn.exec_call(A + "Array_Set", TargetArray=fn.get("PuffAge"), Index=i, Item=age_n, bSizeToFit=False)
    vel_i = get_at(fn, fn.get("PuffVel"), i)
    pos_i = get_at(fn, fn.get("PuffPos"), i)
    pe = FnExpr(fn, {
        "dt": dt_p, "dragK": BR["drag"], "buoy": BR["buoyancy"] * 100.0,
        "vx": fn.f(M + "BreakVector", pin="X", InVec=vel_i),
        "vy": fn.f(M + "BreakVector", pin="Y", InVec=vel_i),
        "vz": fn.f(M + "BreakVector", pin="Z", InVec=vel_i),
        "age": age_n, "lf": life_i, "sz": get_at(fn, fn.get("PuffSize"), i),
        "alp": get_at(fn, fn.get("PuffAlpha"), i),
        "g0": BR["grow"][0], "g1": BR["grow"][1], "fi": BR["fadeIn"],
    }).run("""
        dr = exp(-dragK * dt)
        nvx = vx * dr
        nvy = vy * dr
        nvz = vz * dr + buoy * dt
        t = clamp(age / max(lf, 0.01), 0, 1)
        scale = (sz * (g0 + (g1 - g0) * sqrt(t))) / 100
        a_out = alp * smooth(0, fi, t) * pow(max(0, 1 - t), 1.2)
    """)
    nvel = fn.f(M + "MakeVector", X=pe["nvx"], Y=pe["nvy"], Z=pe["nvz"])
    npos = fn.f(M + "Add_VectorVector", A=pos_i, B=fn.f(M + "Multiply_VectorFloat", A=nvel, B=dt_p))
    fn.exec_call(A + "Array_Set", TargetArray=fn.get("PuffVel"), Index=i, Item=nvel, bSizeToFit=False)
    fn.exec_call(A + "Array_Set", TargetArray=fn.get("PuffPos"), Index=i, Item=npos, bSizeToFit=False)
    # Plane normal is +Z: align Z towards camera via MakeRotFromZ
    to_cam = fn.f(M + "Subtract_VectorVector", A=cam_pos, B=npos)
    rot_cam = fn.f(M + "MakeRotFromZ", Z=to_cam)
    fn.exec_call("SceneComponent:K2_SetWorldLocationAndRotation", self_=comp_i, NewLocation=npos, NewRotation=rot_cam, bSweep=False, bTeleport=True)
    fn.exec_call("SceneComponent:SetWorldScale3D", self_=comp_i, NewScale=fn.f(M + "MakeVector", X=pe["scale"], Y=pe["scale"], Z=1.0))
    mid_i = get_at(fn, fn.get("PuffMats"), i)
    fn.exec_call("MaterialInstanceDynamic:SetScalarParameterValue", self_=mid_i, ParameterName="Alpha", Value=pe["a_out"])
    fn.finish()
    BP.compile_blueprint(bp)


def _build_skirt(bp, helpers):
    """#2348 StepSkirt(): the skirt / dress on the lap (avatar-parts.mjs SKIRT_MORPHS, src/avatarskirt.js skirtGLSL). The
    pose signal as src/avatarcloth.js clothSignal: per side the knee's offset from the thigh joint in the hips' frame (here
    the torso's, see below; web axes: x left, y up, z forward), swing = smooth(hip, atan2(dz, -dy)), spread = smooth(spread,
    outward x / length); then the morphs' weights on Figure (the pieces follow their leader's curves)."""
    Fn = helpers["Fn"]
    K = json.loads((Path(__file__).resolve().parents[1] / "avatar-parts.json").read_text(encoding="utf-8"))["shape"]["forms"]["skirt"]
    fn = Fn(bp, "StepSkirt", [])
    fig = fn.get("Figure")
    ok, _ = fn.branch(fn.f(SYS + "IsValid", Object=fig))
    fn.cur = ok
    sock = lambda name: fn.f("SceneComponent:GetSocketTransform", self_=fig, InSocketName=name)  # noqa: E731
    loc = lambda name: fn.f(M + "BreakTransform", pin="Location", InTransform=sock(name))  # noqa: E731
    # (the torso's frame stands in for the hips': the hips are SK_LundenLook's root, whose bone frame carries the import's axis
    # turn; the torso leans a little on a seat, well inside the swing's ramp. Its up is bone +Z and the figure's forward bone
    # +Y, measured in PIE on a seated figure (capture_avatar_looks.py kneeFromThigh). Outward is from the other thigh joint.)
    axis = lambda d: fn.f(M + "Normal", A=fn.f(M + "TransformDirection", T=sock("torso"), Direction=d), Tolerance=0.0001)  # noqa: E731
    dot = lambda a, b: fn.f(M + "Dot_VectorVector", A=a, B=b)  # noqa: E731
    ay, az = axis("0,0,1"), axis("0,1,0")
    out_l = fn.f(M + "Normal", A=fn.f(M + "Subtract_VectorVector", A=loc("thighL"), B=loc("thighR")), Tolerance=0.0001)
    env = {"h0": K["hip"][0], "h1": K["hip"][1], "p0": K["spread"][0], "p1": K["spread"][1],
           "s0": K["sag"][0], "s1": K["sag"][1], "boost": K["backBoost"]}
    for side, sign in (("L", 1.0), ("R", -1.0)):
        d = fn.f(M + "Subtract_VectorVector", A=loc("knee" + side), B=loc("thigh" + side))
        env.update({"dx" + side: dot(d, out_l), "dy" + side: dot(d, ay), "dz" + side: dot(d, az), "sg" + side: sign})
    e = FnExpr(fn, env).run("""
lL = max(sqrt(dxL * dxL + dyL * dyL + dzL * dzL), 0.0001)
lR = max(sqrt(dxR * dxR + dyR * dyR + dzR * dzR), 0.0001)
wL = smooth(h0, h1, atan2(dzL, 0 - dyL))
wR = smooth(h0, h1, atan2(dzR, 0 - dyR))
pL = smooth(p0, p1, sgL * dxL / lL)
pR = smooth(p0, p1, sgR * dxR / lR)
bL = min(1, wL * boost)
bR = min(1, wR * boost)
gL = smooth(s0, s1, wL)
gR = smooth(s0, s1, wR)
tk = smooth(s0, s1, min(wL, wR)) * min(pL, pR)
""")
    for name, w in zip(K["morphs"], ("wL", "wR", "bL", "bR", "gL", "gR", "tk")):
        fn.exec_call("SkeletalMeshComponent:SetMorphTarget", self_=fig, MorphTargetName=name, Value=e[w], bRemoveZeroWeight=False)
    fn.finish()
    BP.compile_blueprint(bp)


def _build_push_material(bp, life, helpers):
    Fn = helpers["Fn"]
    fn = Fn(bp, "PushLifeMaterial", [])
    ok, _ = fn.branch(fn.all(fn.f(SYS + "IsValid", Object=fn.get("Mat")), fn.f(SYS + "IsValid", Object=fn.get("Figure"))))
    fn.cur = ok
    mat = fn.get("Mat")
    fig = fn.get("Figure")

    for pname, vname in (
        ("Wet", "Wet"), ("Snow", "Snow"),
        ("ExertFlush", "BreathFlush"), ("ExertSheen", "BreathSheen"),
        ("Blink", "BlinkValue"), ("GazeX", "GazeX"), ("GazeY", "GazeY"), ("Mouth", "MouthValue"),
        ("ExprSmile", "ExprSmile"), ("ExprSurprise", "ExprSurprise"), ("ExprGrimace", "ExprGrimace"),
        ("BreathChest", "BreathChest"), ("BreathBelly", "BreathBelly"), ("BreathShoulder", "BreathShoulder"),
        ("Kiss", "CueKiss"),  # #3207
    ):
        fn.exec_call("MaterialInstanceDynamic:SetScalarParameterValue", self_=mat, ParameterName=pname, Value=fn.get(vname))

    # #2348: the wind (downwind and power), and where the head and the torso are in it (m)
    fn.exec_call("MaterialInstanceDynamic:SetVectorParameterValue", self_=mat, ParameterName="WindState",
                 Value=fn.f(M + "Conv_VectorToLinearColor", InVec=fn.get("WindState")))
    for bone_name, name, third in (("head", "WindHead", fn.get("WindHat")), ("torso", "WindTorso", 0.0)):
        at = fn.f(M + "BreakTransform", pin="Location",
                  InTransform=fn.f("SceneComponent:GetSocketTransform", self_=fig, InSocketName=bone_name))
        vec = fn.f(M + "Add_VectorVector", A=fn.f(M + "Multiply_VectorVector", A=at, B="0.01,0.01,0.0"),
                   B=fn.f(M + "MakeVector", X=0.0, Y=0.0, Z=third))
        fn.exec_call("MaterialInstanceDynamic:SetVectorParameterValue", self_=mat, ParameterName=name,
                     Value=fn.f(M + "Conv_VectorToLinearColor", InVec=vec))

    for name in ("SwayHair", "SwayBun", "SwayHem"):  # #2348: the springs' offsets (bone frame, m)
        fn.exec_call("MaterialInstanceDynamic:SetVectorParameterValue", self_=mat, ParameterName=name,
                     Value=fn.f(M + "Conv_VectorToLinearColor", InVec=fn.get(name)))

    # Push world-space bone basis vectors (cm per web metre) for head and torso
    for bone_name, prefix in (("head", "Head"), ("torso", "Torso")):
        bt = fn.f("SceneComponent:GetSocketTransform", self_=fig, InSocketName=bone_name)
        bo = fn.f(M + "BreakTransform", pin="Location", InTransform=bt)
        for suffix, loc_str in (("X", WEB_TO_BONE_X), ("Y", WEB_TO_BONE_Y), ("Z", WEB_TO_BONE_Z)):
            vec = fn.f(M + "Subtract_VectorVector", A=fn.f(M + "TransformLocation", T=bt, Location=loc_str), B=bo)
            col = fn.f(M + "Conv_VectorToLinearColor", InVec=vec)
            fn.exec_call("MaterialInstanceDynamic:SetVectorParameterValue", self_=mat, ParameterName=prefix + suffix, Value=col)

    # HeadRot for ABP_LundenLook (additive bone-space rotation on head: yaw + pitch + roll)
    # In SK_LundenLook bone space (+X left, -Y forward, +Z up):
    #   +Yaw (about +Z up) turns left -> GazeYaw > 0 turns left (in web +x left, +z fwd -> atan2(x, z) > 0 is left!)
    #   Wait: BaseHeadYaw from PlayerRoom.cs is UE yaw (+right), so negate BaseHeadYaw to match left-positive, OR keep consistent:
    #   Pitch about +X (left axis): rotating -Y (fwd) toward +Z (up) is +Pitch in left-handed UE? Wait: verified in PIE probe!
    # (#3207: GestureHeadPitch, + bows, is added: a positive pitch here tips the head down, measured on the bones in PIE)
    hr = FnExpr(fn, {
        "gy": fn.get("GazeYaw"), "gp": fn.get("GazePitch"),
        "by": fn.get("BaseHeadYaw"), "bp": fn.get("BaseHeadPitch"),
        "tp": fn.get("TalkHeadPitch"), "tr": fn.get("TalkHeadRoll"),
        "bln": fn.get("BreathLeanDeg"), "rad2deg": 180.0 / math.pi,
        "gh": fn.get("GestureHeadPitch") if helpers.get("gestures") else 0.0,
        # #2348: the living rest's glance and stretch
        "it": fn.get("IdleTurn") if helpers.get("gestures") else 0.0,
        "ih": fn.get("IdleHead") if helpers.get("gestures") else 0.0,
        # #2348: looking down at the phone
        "ph": fn.get("PhoneHeadDeg") if helpers.get("gestures") else 0.0,
        "rh": fn.get("ReachHeadDeg") if helpers.get("gestures") else 0.0,  # #2348: looking down at a low target
    }).run("""
        yaw = by - (gy + it) * rad2deg
        pitch = clamp(bp + gp * rad2deg + tp - bln + gh + ih + ph + rh, -65, 65)
        roll = tr
    """)
    # In SK_LundenLook bone space (facing -Y, +Z up, +X left): FRotator(Pitch=about Y, Yaw=about Z, Roll=about X)
    # So head nod (about X) is Roll, head tilt (about -Y) is Pitch, head turn (about Z) is Yaw!
    fn.set("HeadRot", fn.f(M + "MakeRotator", Roll=hr["pitch"], Pitch=hr["roll"], Yaw=hr["yaw"]))
    # (#2995: the kiss leans the torso forward by GestureLeanDeg as well: on the torso bone a positive roll leans forward,
    # measured in PIE, test_player_kiss's head position)
    roll = fn.f(M + "Multiply_DoubleDouble", A=fn.get("BreathLeanDeg"), B=-1.0)
    if helpers.get("gestures"):
        roll = fn.f(M + "Add_DoubleDouble", A=roll, B=fn.get("GestureLeanDeg"))
        roll = fn.f(M + "Add_DoubleDouble", A=roll, B=fn.get("IdleLean"))  # #2348
        roll = fn.f(M + "Add_DoubleDouble", A=roll, B=fn.get("PhoneLeanDeg"))  # #2348
        roll = fn.f(M + "Add_DoubleDouble", A=roll, B=fn.get("ReachLeanDeg"))  # #2348
        roll = fn.f(M + "Add_DoubleDouble", A=roll, B=fn.get("AimLeanDeg"))  # #2348
        roll = fn.f(M + "Add_DoubleDouble", A=roll, B=fn.get("CarryLeanDeg"))  # #2348
    fn.set("TorsoRot", fn.f(M + "MakeRotator", Roll=roll, Pitch=0.0, Yaw=0.0))
    present, _ = fn.branch(fn.f(SYS + "IsValid", Object=fn.get("PortraitMesh")))
    fn.cur = present
    normal = fn.f(M + "EqualEqual_ObjectObject", A=fn.f("PrimitiveComponent:GetMaterial", self_=fn.get("Figure"), ElementIndex=0), B=fn.get("Mat"))
    fn.exec_call("SceneComponent:SetVisibility", self_=fn.get("PortraitMesh"), bNewVisibility=normal, bPropagateToChildren=False)
    for target, weight in (("speech", fn.get("MouthValue")), ("smile", fn.get("ExprSmile")), ("blink", fn.get("BlinkValue")),
                           ("gaze_right", fn.f(M + "Divide_DoubleDouble", A=fn.get("GazeX"), B=.0042)),
                           ("gaze_up", fn.f(M + "Divide_DoubleDouble", A=fn.get("GazeY"), B=.0026))):
        fn.exec_call("SkeletalMeshComponent:SetMorphTarget", self_=fn.get("PortraitMesh"), MorphTargetName=target,
                     Value=weight, bRemoveZeroWeight=True)
        if target in ("speech", "smile"):  # #3482: the beard's hairs follow the mouth (a piece of its own, led by Figure)
            fn.exec_call("SkeletalMeshComponent:SetMorphTarget", self_=fn.get("Figure"), MorphTargetName=target,
                         Value=weight, bRemoveZeroWeight=True)
    fn.finish()
    BP.compile_blueprint(bp)


def _build_step_life_and_setters(bp, life, helpers, comp_cls, gestures=False):
    Fn, mine = helpers["Fn"], helpers["mine"]
    other_get, cast = helpers["other_get"], helpers["cast"]
    BOOL, REAL, STRING, VECTOR = helpers["BOOL"], helpers["REAL"], helpers["STRING"], helpers["VECTOR"]
    COMPONENT_CLASS = helpers["COMPONENT_CLASS"]
    MO = life["mouth"]

    # StepLife(Delta)
    fn = Fn(bp, "StepLife", [("Delta", REAL)])
    go, _ = fn.branch(fn.all(fn.f(M + "Not_PreBool", A=fn.get("LifeFrozen")),
                             fn.f(SYS + "IsValid", Object=fn.get("Figure"))))
    fn.cur = go
    # Random breath phase & talk phase on first live tick so avatars don't breathe in unison
    seq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    helpers["link"](fn.cur, BP.find_execute_pin(seq))
    fn.cur = helpers["out"](seq, "Then_0")
    first, _ = fn.branch(fn.f(M + "Not_PreBool", A=fn.get("LifeInit")))
    fn.cur = first
    fn.set("LifeInit", True)
    fn.set("BreathPhase", fn.f(M + "RandomFloat"))
    fn.set("TalkPhase", fn.f(M + "RandomFloatInRange", Min=0.0, Max=float(2.0 * math.pi)))
    # The player's own figures (hall mirror, first-person body) are never gaze targets for each other: tag the owner
    # here, because an Actor Blueprint (BP_LundenMirror) cannot reach another actor's inherited Tags variable.
    own_fig, _ = fn.branch(fn.any(fn.get("IsSelfMirror"), fn.get("IsOwnBody")))
    fn.cur = own_fig
    fn.exec_call(A + "Array_AddUnique", NewItem="avatar:self",
                 TargetArray=other_get(fn, fn.f("ActorComponent:GetOwner"), "Tags", "/Script/Engine.Actor"))

    fn.cur = helpers["out"](seq, "Then_1")
    d = fn.params["Delta"]
    fn.exec_call(mine("ReadWeather"))
    fn.exec_call(mine("StepWeather"), Delta=d)
    fn.exec_call(mine("StepWind"), Delta=d)
    fn.exec_call(mine("StepSway"), Delta=d)  # #2348
    fn.exec_call(mine("StepSkirt"))  # #2348
    fn.exec_call(mine("StepBlink"), Delta=d)
    fn.exec_call(mine("StepGaze"), Delta=d)
    if gestures:
        fn.exec_call(mine("StepSleep"), Delta=d)  # #2348 (after StepBlink: the lids stay shut)
        fn.exec_call(mine("StepGesture"), Delta=d)
        fn.exec_call(mine("StepReact"), Delta=d)  # #2996: a BIO reaction over the gestures, before the face reads its cue
        fn.exec_call(mine("StepMouth"), Delta=d)  # #3224: another player's sip / bite, the arm to the mouth
        fn.exec_call(mine("StepDance"), Delta=d)  # #3026: the floss / Gangnam Style
        fn.exec_call(mine("StepIdle"), Delta=d)  # #2348: the living rest of a standing figure
        for side in "RL":  # #2348: knocked out, the arms hang slack (src/ghosts.js: hands = armTarget.rest)
            fn.set(f"Hand{side}Alpha", fn.f(M + "SelectFloat", A=0.0, B=fn.get(f"Hand{side}Alpha"), bPickA=fn.get("ArmsSlack")))
    fn.exec_call(mine("StepExpression"), Delta=d)
    fn.exec_call(mine("StepTalking"), Delta=d)
    if gestures:
        fn.exec_call(mine("ReactMouthStep"))  # #2996: the reaction's open mouth over the talking one
    fn.exec_call(mine("StepBreath"), Delta=d)
    fn.exec_call(mine("PushLifeMaterial"))
    fn.finish()
    BP.compile_blueprint(bp)

    # SetWeatherOverride(Enable, Outdoors, Rain, Snow, Hail, Temp)
    fn = Fn(bp, "SetWeatherOverride", [
        ("Enable", BOOL), ("InOutdoors", BOOL), ("InRain", REAL), ("InSnow", REAL), ("InHail", BOOL), ("InTemp", REAL),
    ])
    for var, pin in (("UseWeatherOverride", "Enable"), ("OverrideOutdoors", "InOutdoors"),
                     ("OverrideRain", "InRain"), ("OverrideSnow", "InSnow"),
                     ("OverrideHail", "InHail"), ("OverrideTemp", "InTemp")):
        fn.set(var, fn.params[pin])
    fn.finish()
    BP.compile_blueprint(bp)

    # SetExpressionCues(Wave, Hug, Kiss, Laugh, Scream, Cry, Gym)
    fn = Fn(bp, "SetExpressionCues", [
        ("Wave", REAL), ("Hug", REAL), ("Kiss", REAL), ("Laugh", REAL), ("Scream", REAL), ("Cry", REAL), ("Gym", REAL),
    ])
    for name in ("Wave", "Hug", "Kiss", "Laugh", "Scream", "Cry", "Gym"):
        fn.set("Cue" + name, fn.params[name])
    fn.finish()
    BP.compile_blueprint(bp)

    # TriggerFlinch()
    fn = Fn(bp, "TriggerFlinch", [])
    fn.set("FlinchT", float(life["expr"]["flinch"]))
    fn.finish()
    BP.compile_blueprint(bp)

    # SetTalking(Active, Text)
    fn = Fn(bp, "SetTalking", [("Active", BOOL), ("Text", STRING)])
    fn.set("Talking", fn.params["Active"])
    fn.set("TalkText", fn.params["Text"])
    fn.set("TalkElapsed", 0.0)
    nchars = fn.f(M + "Conv_IntToDouble", InInt=fn.f(S + "Len", S=fn.params["Text"]))
    dur = FnExpr(fn, {"n": nchars, "rate": MO["rate"], "mx": MO["maxSecs"]}).run(
        "d = select(n > 0, clamp(n / rate, 0.8, mx), 0)"
    )["d"]
    fn.set("TalkDuration", dur)
    otags = other_get(fn, fn.f("ActorComponent:GetOwner"), "Tags", "/Script/Engine.Actor")
    add_t, rem_t = fn.branch(fn.params["Active"])
    fn.cur = add_t
    fn.exec_call(A + "Array_AddUnique", TargetArray=otags, NewItem="avatar:talking")
    fn.finish()
    fn.cur = rem_t
    fn.exec_call(A + "Array_RemoveItem", TargetArray=otags, Item="avatar:talking")
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)

    # SetGazeOverride(Enable, TargetWorld)
    fn = Fn(bp, "SetGazeOverride", [("Enable", BOOL), ("TargetWorld", VECTOR)])
    fn.set("UseGazeOverride", fn.params["Enable"])
    fn.set("GazeOverrideTarget", fn.params["TargetWorld"])
    fn.finish()
    BP.compile_blueprint(bp)

    # SetLookAngles(BaseYawDeg, BasePitchDeg)
    fn = Fn(bp, "SetLookAngles", [("InYaw", REAL), ("InPitch", REAL)])
    fn.set("BaseHeadYaw", fn.params["InYaw"])
    fn.set("BaseHeadPitch", fn.params["InPitch"])
    fn.finish()
    BP.compile_blueprint(bp)

    # SyncSelfState(...): mirror -> own body exact weather/outerwear/breath sync (called from BP_LundenMirror)
    fn = Fn(bp, "SyncSelfState", [
        ("InWet", REAL), ("InSnow", REAL), ("InOutdoors", BOOL), ("InOuterWorn", BOOL),
        ("InHeat", REAL), ("InFlush", REAL), ("InSheen", REAL), ("InPhase", REAL), ("InDrive", REAL),
        ("InChest", REAL), ("InBelly", REAL), ("InShoulder", REAL), ("InLeanDeg", REAL),
    ])
    for var, pin in (("Wet", "InWet"), ("Snow", "InSnow"), ("Outdoors", "InOutdoors"),
                     ("BreathHeat", "InHeat"), ("BreathFlush", "InFlush"), ("BreathSheen", "InSheen"),
                     ("BreathPhase", "InPhase"), ("BreathDrive", "InDrive"),
                     ("BreathChest", "InChest"), ("BreathBelly", "InBelly"),
                     ("BreathShoulder", "InShoulder"), ("BreathLeanDeg", "InLeanDeg")):
        fn.set(var, fn.params[pin])
    changed, same = fn.branch(fn.f(M + "NotEqual_BoolBool", A=fn.params["InOuterWorn"], B=fn.get("OuterWorn")))
    fn.cur = changed
    fn.set("OuterWorn", fn.params["InOuterWorn"])
    has_f, _ = fn.branch(fn.f(SYS + "IsValid", Object=fn.get("Figure")))
    fn.cur = has_f
    fn.exec_call(mine("ChoosePieces"))
    fn.exec_call(mine("ColourLook"))
    fn.exec_call(mine("PushLifeMaterial"))
    fn.finish()
    fn.cur = same
    fn.exec_call(mine("PushLifeMaterial"))
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)
