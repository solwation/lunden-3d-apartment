"""#2394/#2606: web window and sun-bounce irradiance from the export snapshot.

No Unreal import or native lighting/exposure conversion. Sources are src/windowlight.js
and src/sunbounce.js; config, geometry, transmission and ray reach come from the export.
"""
import math


def validate(data):
    """Validate measurements.site.windowDaylight; return it without mutation."""
    def number(value, name, low=None, high=None):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("windowDaylight: finite number required: " + name)
        if (low is not None and value < low) or (high is not None and value > high):
            raise ValueError("windowDaylight: out of range: " + name)
        return value

    def vector(value, name, size, low=None, high=None):
        if not isinstance(value, (list, tuple)) or len(value) != size:
            raise ValueError("windowDaylight: wrong vector size: " + name)
        for i, value_i in enumerate(value):
            number(value_i, name + "." + str(i), low, high)

    try:
        if data["version"] != 1 or data["region"] != "L1007" or data["runtimeCoverage"] != "export-snapshot":
            raise ValueError("windowDaylight: expected L1007 export-snapshot version 1")
        if data["coordinates"] != {"units": "metres", "axes": "x east, y up, z south"}:
            raise ValueError("windowDaylight: expected web metres and axes")
        cfg = data["config"]
        if cfg["rays"] != 32:
            raise ValueError("windowDaylight: expected the web's 32 visibility rays")
        if isinstance(cfg["max"], bool) or not isinstance(cfg["max"], int) or cfg["max"] < 1:
            raise ValueError("windowDaylight: positive integer max required")
        for name in ("base", "skyWarm", "well", "sunClip", "sunBeyond"):
            number(cfg[name], name, 0, 1)
        for name in ("gain", "wrap", "glassWrap", "bounceWrap", "sunGain", "sunWrap", "near", "sunMinHeight"):
            number(cfg[name], name, 0)
        for name in ("spread", "sunMaxArea"):
            number(cfg[name], name, 1e-12)
        number(cfg["warm"], "warm", 0, 0xFFFFFF)
        if int(cfg["warm"]) != cfg["warm"]:
            raise ValueError("windowDaylight: packed sRGB warm colour must be an integer")
        vector(cfg["tint"], "tint", 3, 0)
        vector(cfg["floor"], "floor", 3, 0, 255)
        if "stairDiffuse" in data:
            stair = data["stairDiffuse"]
            vector(stair["shaft"], "stairDiffuse.shaft", 5)
            x0, x1, _, y0, y1 = stair["shaft"]
            if x1 <= x0 or y1 <= y0:
                raise ValueError("windowDaylight: empty stair shaft face")
            number(stair["floor"], "stairDiffuse.floor")
            number(stair["riser"], "stairDiffuse.riser", 1e-12)
            flights = stair["flights"]
            if not isinstance(flights, list) or len(flights) != 3:
                raise ValueError("windowDaylight: expected three stair flights")
            next_tread = 1
            for flight in flights:
                vector(flight, "stairDiffuse.flight", 6)
                x0, z0, x1, z1, first, last = flight
                if x1 <= x0 or z1 <= z0 or first != next_tread or last < first or int(last) != last:
                    raise ValueError("windowDaylight: invalid stair flight bounds or tread range")
                next_tread = int(last) + 1
        visits = data.get("visitRegions", [])
        if not isinstance(visits, list):
            raise ValueError("windowDaylight: expected a list of visit regions")
        regions = [data, *visits]
        names = [row["region"] for row in regions]
        if any(not isinstance(name, str) or not name for name in names) or len(set(names)) != len(names):
            raise ValueError("windowDaylight: missing/duplicate region")
        for region in regions:
            box, sources = region["box"], region["sources"]
            for axis in ("x", "y", "z"):
                lo, hi = number(box[axis + "0"], axis + "0"), number(box[axis + "1"], axis + "1")
                if hi <= lo:
                    raise ValueError("windowDaylight: empty region box")
            if not isinstance(sources, list) or not sources:
                raise ValueError("windowDaylight: nonempty sources required")
            ids = set()
            for s in sources:
                if not isinstance(s["id"], str) or not s["id"] or s["id"] in ids:
                    raise ValueError("windowDaylight: missing/duplicate source id")
                ids.add(s["id"])
                if s["kind"] not in ("window", "well") or s["facade"] not in ("north", "south", "well"):
                    raise ValueError("windowDaylight: unsupported source kind/facade")
                if (s["kind"] == "well") != (s["facade"] == "well"):
                    raise ValueError("windowDaylight: inconsistent well source")
                if isinstance(s["level"], bool) or s["level"] not in (0, 1):
                    raise ValueError("windowDaylight: unsupported region level")
                for key in ("x", "y", "z", "nx", "nz", "ox", "oz", "y0", "y1"):
                    number(s[key], key)
                if abs(s["nx"] ** 2 + s["nz"] ** 2 - 1) > 1e-6:
                    raise ValueError("windowDaylight: source normal must be unit length")
                for key in ("hw", "hh"):
                    number(s[key], key, 1e-12)
                number(s["pass"], "pass", 0, 1)
                number(s["share"], "share", 0, 1)
                if s["y1"] <= s["y0"]:
                    raise ValueError("windowDaylight: empty source band")
                vector(s["reach"], "reach", 32, 0)
    except (KeyError, TypeError) as exc:
        raise ValueError("windowDaylight: missing or invalid contract field: " + str(exc)) from exc
    return data


def hlsl(data, include_visits=False, live=False):
    """Return a WebWindowDaylight struct definition, with no globals or instance.

    live (#2751): the home sources' pass comes from the member live[], which the caller fills from the
    current covers (live_pass_hlsl) before calling irradiance; visits keep their export-snapshot pass.

    irradiance returns only ADDED linear web sky/warm/sun irradiance. Call active()
    before applying base_factor()/tint() to an existing ambient contribution.
    Static reach/pass are export-snapshot inputs. The opaque postprocess also opts in
    to visit receivers, scoped to a player camera inside that apartment.
    Runtime skyRgb/sunRgb must be linear; sunDirWeb and nWeb must be unit vectors.
    """
    validate(data)
    cfg, box = data["config"], data["box"]
    visits = data.get("visitRegions", []) if include_visits else []
    sources = [*data["sources"], *(source for region in visits for source in region["sources"])]

    def f(value):
        result = format(float(value), ".17g")
        return result if any(c in result for c in ".eE") else result + ".0"

    def v(values):
        return "float" + str(len(values)) + "(" + ", ".join(f(x) for x in values) + ")"

    def array(rows):
        return ",\n            ".join(v(row) for row in rows)

    def bounds(box, end):
        return v([box[axis + end] for axis in "xyz"])

    visit_ranges = []
    first = len(data["sources"])
    for region in visits:
        last = first + len(region["sources"])
        lo, hi = (bounds(region["box"], end) for end in ("0", "1"))
        visit_ranges.append(f"        if (in_box(cameraWeb,{lo},{hi}) && in_box(pWeb,{lo},{hi})) return int2({first},{last});")
        first = last

    def linear(value):
        value /= 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    warm = [linear((int(cfg["warm"]) >> shift) & 255) for shift in (16, 8, 0)]
    floor = [(component / 255) ** 2.2 * cfg["sunGain"] for component in cfg["floor"]]
    replacements = {
        "COUNT": str(len(sources)), "MAX": str(min(cfg["max"], max(len(region["sources"]) for region in [data, *visits]))),
        "HOMECOUNT": str(len(data["sources"])), "VISITRANGES": "\n".join(visit_ranges),
        "BOXMIN": bounds(box, "0"), "BOXMAX": bounds(box, "1"),
        "CENTRES": array([[s["x"], s["y"], s["z"], s["pass"]] for s in sources]),
        "GLASS": array([[s["nx"], s["nz"], s["hw"], s["hh"]] for s in sources]),
        "BANDS": array([[s["ox"], s["oz"], s["y0"], s["y1"]] for s in sources]),
        "SHARES": array([[s["share"], int(s["kind"] == "well")] for s in sources]),
        "REACH": ", ".join(f(r) for s in sources for r in s["reach"]),
        "WARM": v(warm), "FLOOR": v(floor), "TINT": v(cfg["tint"]),
    }
    replacements["LIVEMEMBER"] = f"    float live[{len(data['sources'])}];" if live else ""
    replacements["LIVEPASS"] = f"            if (i < {len(data['sources'])}) a.w = live[i];" if live else ""
    for name in ("base", "near", "gain", "skyWarm", "wrap", "glassWrap", "bounceWrap", "sunWrap",
                 "sunMinHeight", "sunClip", "sunMaxArea", "sunBeyond"):
        replacements[name] = f(cfg[name])
    replacements["SPREAD_PI"] = f(math.pi / cfg["spread"] ** 2)
    template = r"""// Generated from the export snapshot; web metres/axes, linear irradiance.
// src/windowlight.js WindowLight.update/windowLight and src/sunbounce.js.
struct WebWindowDaylight
{
@@LIVEMEMBER@@
    float base_factor(float dayShare)
    {
        return 1.0 - (1.0 - @@base@@) * saturate(dayShare);
    }
    float3 tint(float dayShare)
    {
        // (1-base_factor)/(1-config.base) simplifies to dayShare, including base=1.
        return lerp(float3(1,1,1), @@TINT@@, saturate(dayShare));
    }
    bool in_box(float3 p, float3 lo, float3 hi)
    {
        return all(p >= lo) && all(p <= hi);
    }
    int2 source_range(float3 pWeb, float3 cameraWeb, float dayShare)
    {
        if (dayShare <= 0.001) return int2(0,0);
        // Apply visit lighting only while looking at that apartment from inside it.
@@VISITRANGES@@
        float3 lo = @@BOXMIN@@, hi = @@BOXMAX@@;
        float3 outside = max(max(lo - cameraWeb, cameraWeb - hi), 0.0);
        // L1007 also receives its existing window light when viewed from nearby outside.
        if (length(outside) <= @@near@@ && in_box(pWeb,lo,hi)) return int2(0,@@HOMECOUNT@@);
        return int2(0,0);
    }
    bool active(float3 pWeb, float3 cameraWeb, float dayShare)
    {
        return source_range(pWeb,cameraWeb,dayShare).y > 0;
    }
    float ray_reach(int i, float angle, float reaches[@@COUNT@@ * 32])
    {
        float t = clamp((angle / 3.14159265358979323846 + 0.5) * 31.0, 0.0, 31.0);
        int k = (int)min(floor(t), 30.0);
        return lerp(reaches[i * 32 + k], reaches[i * 32 + k + 1], t - (float)k);
    }
    float3 irradiance(float3 pWeb, float3 nWeb, float3 cameraWeb, float dayShare,
                      float skyStrength, float3 skyRgb, float3 sunDirWeb,
                      float sunIntensity, float3 sunRgb)
    {
        return region_irradiance(source_range(pWeb,cameraWeb,dayShare),pWeb,nWeb,cameraWeb,
                                 skyStrength,skyRgb,sunDirWeb,sunIntensity,sunRgb);
    }
    float3 region_irradiance(int2 range, float3 pWeb, float3 nWeb, float3 cameraWeb,
                             float skyStrength, float3 skyRgb, float3 sunDirWeb,
                             float sunIntensity, float3 sunRgb)
    {
        if (range.y == 0) return float3(0,0,0);
        const float4 centres[@@COUNT@@] = { @@CENTRES@@ };
        const float4 glass[@@COUNT@@] = { @@GLASS@@ };
        const float4 bands[@@COUNT@@] = { @@BANDS@@ };
        const float2 shares[@@COUNT@@] = { @@SHARES@@ };
        const float reaches[@@COUNT@@ * 32] = { @@REACH@@ };
        // Stable nearest-source selection (ties retain original export order).
        int selected[@@MAX@@];
        float distances[@@MAX@@];
        for (int j = 0; j < @@MAX@@; ++j) { selected[j] = -1; distances[j] = 3.402823466e+38; }
        for (int i = range.x; i < range.y; ++i)
        {
            if (range.y - range.x <= @@MAX@@) { selected[i - range.x] = i; continue; }
            float dist = dot(centres[i].xyz-cameraWeb, centres[i].xyz-cameraWeb);
            for (int j = 0; j < @@MAX@@; ++j)
            {
                if (dist < distances[j])
                {
                    for (int k = @@MAX@@ - 1; k > j; --k)
                    { distances[k] = distances[k-1]; selected[k] = selected[k-1]; }
                    distances[j] = dist; selected[j] = i; break;
                }
            }
        }
        float sky = 0, bounce = 0, sunB = 0;
        for (int slot = 0; slot < @@MAX@@; ++slot)
        {
            int i = selected[slot];
            if (i < 0) continue;
            float4 a = centres[i], b = glass[i], c = bands[i];
@@LIVEPASS@@
            float share = shares[i].x;
            if (a.w <= 0 || pWeb.y < c.z || pWeb.y > c.w) continue;
            float2 N = b.xy, T = float2(-N.y, N.x);
            float3 rel = pWeb - a.xyz;
            if (dot(rel.xz,N) < -0.01) continue;
            float2 s = clamp(float2(dot(rel.xz,T),rel.y), -b.zw, b.zw);
            float3 d = float3(T.x*s.x,s.y,T.y*s.x) - rel;
            float r2 = max(dot(d,d),1e-4);
            float3 l = d * rsqrt(r2);
            float cosW = (max(-dot(l.xz,N),0.0)+@@glassWrap@@)/(1.0+@@glassWrap@@);
            float nl = dot(nWeb,l);
            float cosR = max(nl+@@wrap@@,0.0)/(1.0+@@wrap@@);
            float area = 4.0*b.z*b.w;
            float e = a.w*area/(@@SPREAD_PI@@*r2+area);
            if (e < 1e-4) continue;
            float eb = e*share*(nl+@@bounceWrap@@)/(1.0+@@bounceWrap@@);
            e *= (1.0-share)*cosW*cosR;
            float2 o = pWeb.xz-c.xy;
            float fo = dot(o,N);
            if (fo > 0)
            {
                float reach = ray_reach(i,atan2(dot(o,T),fo),reaches);
                float visibility = 1.0-smoothstep(reach+0.02,reach+0.2,length(o));
                e *= visibility; eb *= visibility;
                // The sun patch is computed at the same floorY=y0+.1 as the web.
                float cosine = -dot(sunDirWeb.xz,N);
                if (shares[i].y < 0.5 && sunDirWeb.y >= @@sunMinHeight@@
                    && cosine > 1e-3 && sunIntensity > 0 && a.w > 0)
                {
                    float travel = (a.y-(c.z+0.1))/sunDirWeb.y;
                    if (travel > 0)
                    {
                        float3 patch = a.xyz-sunDirWeb*travel;
                        patch.y = c.z+0.1;
                        float flux = sunIntensity*area*cosine*@@sunClip@@*a.w;
                        float patchArea = min(@@sunMaxArea@@,area*cosine*@@sunClip@@/sunDirWeb.y);
                        float2 po = patch.xz-c.xy;
                        float patchReach = ray_reach(i,atan2(dot(po,T),dot(po,N)),reaches);
                        float pd = length(po);
                        if (patchReach > 0 && pd > patchReach)
                        { patch.xz = c.xy+po*(patchReach/pd); flux *= @@sunBeyond@@; }
                        float3 dp = patch-pWeb;
                        float rp = max(dot(dp,dp),1e-3);
                        float3 lp = dp*rsqrt(rp);
                        sunB += flux*max(-lp.y,0.0)*max(dot(nWeb,lp)+@@sunWrap@@,0.0)
                            /(1.0+@@sunWrap@@)/(3.14159265358979323846*rp+patchArea)*visibility;
                    }
                }
            }
            sky += e; bounce += eb;
        }
        float3 warm = @@WARM@@;
        float strength = @@gain@@*skyStrength;
        return lerp(skyRgb,warm,@@skyWarm@@)*strength*sky
             + warm*strength*bounce + sunRgb*@@FLOOR@@*sunB;
    }
};
"""
    for key, value in replacements.items():
        template = template.replace("@@" + key + "@@", value)
    if "@@" in template:
        raise RuntimeError("Unexpanded window daylight HLSL token")
    return template


# #2751: the home sources' pass from the current covers (src/windowlight.js windowPass and WindowLight.update's well rule).
COVER_SLOTS = 16  # four MPC vectors WindowCovers0..3; L1007 has fewer coverings


def covering_ids(data):
    """The cover order: the snapshot's blinds, then its curtains (world.blinds.list, world.blinds.curtains)."""
    snap = data["snapshot"]
    ids = [b["id"] for b in snap["blinds"]] + [c["id"] for c in snap["curtains"]]
    if len(ids) > COVER_SLOTS:
        raise ValueError("windowDaylight: more coverings than cover slots")
    return ids


def pass_terms(data):
    """Per home source: None for a well, else (blind terms, curtain terms) as [(cover index, weight)] so that
    pass = max(0, (1 - sum(w * cover)) * (1 - min(1, sum(w * cover))))."""
    snap, dim = data["snapshot"], data["blindDimming"]
    index = {i: n for n, i in enumerate(covering_ids(data))}
    terms = []
    for s in data["sources"]:
        if s["kind"] == "well":
            terms.append(None)
            continue
        glass = s["x1"] - s["x0"]
        rows, w = [], 0.0
        for b in snap["blinds"]:
            if b["level"] != s["level"] or (b["out"] is not None and b["out"] != -s["nz"]) or b["x1"] <= s["x0"] or b["x0"] >= s["x1"]:
                continue
            ww = min(b["x1"], s["x1"]) - max(b["x0"], s["x0"])
            w += ww
            rows.append((index[b["id"]], ww * (dim["dark"] if b["dark"] else dim["light"])))
        blind = [(i, k / max(w, glass)) for i, k in rows]
        cloth = []
        for c in snap["curtains"]:
            g0, g1 = c["glass"]
            if c["level"] != s["level"] or (c["facade"] and c["facade"] != s["facade"]) or g1 <= s["x0"] or g0 >= s["x1"]:
                continue
            cloth.append((index[c["id"]], c["daylightCut"] * (min(g1, s["x1"]) - max(g0, s["x0"])) / glass))
        terms.append((blind, cloth))
    return terms


def live_passes(data, covers):
    """Python twin of live_pass_hlsl, for tests: covers in covering_ids order."""
    terms, out = pass_terms(data), []
    for t in terms:
        if t is None:
            out.append(None)
            continue
        blind, cloth = t
        out.append(max(0.0, (1 - sum(k * covers[i] for i, k in blind)) * (1 - min(1.0, sum(k * covers[i] for i, k in cloth)))))
    lower = [p for p, s in zip(out, data["sources"]) if p is not None and s["level"] == 0]
    well = data["config"]["well"] * (sum(lower) / len(lower) if lower else 0.0)
    return [well if p is None else p for p in out]


def live_pass_hlsl(data, instance="win", covers="cov"):
    """HLSL statements filling instance.live[] from a float covers[COVER_SLOTS] array."""
    def f(value):
        result = format(float(value), ".17g")
        return result if any(c in result for c in ".eE") else result + ".0"

    def total(rows):
        return " + ".join(f"{f(k)}*{covers}[{i}]" for i, k in rows) or "0.0"

    lines, lower = [], []
    for n, (t, s) in enumerate(zip(pass_terms(data), data["sources"])):
        if t is None:
            continue
        blind, cloth = t
        lines.append(f"{instance}.live[{n}] = max(0.0, (1.0 - ({total(blind)})) * (1.0 - min(1.0, {total(cloth)})));")
        if s["level"] == 0:
            lower.append(n)
    mean = (" + ".join(f"{instance}.live[{n}]" for n in lower) + f") / {f(len(lower))}") if lower else None
    for n, s in enumerate(data["sources"]):
        if s["kind"] == "well":
            lines.append(f"{instance}.live[{n}] = " + (f"{f(data['config']['well'])} * ({mean};" if mean else "0.0;"))
    return "\n".join(lines)
