"""Native material inputs for the desktop facade export. Distances in cm unless the HLSL uses metres."""
from math import ceil, sqrt, hypot, isclose, isfinite
from pathlib import Path
from string import Template

SHADERS = Path(__file__).resolve().parents[1] / "facade"
# Packed in UPrimitiveComponent.DefaultCustomPrimitiveData, shared by all faces using the material.
COMMON = "Cx Cy Cz Nx Ny".split()
NIGHT_SWITCH = "On LitR LitG LitB OffR OffG OffB".split()
PERGOLA_LOD = "Far MinX MinY MinZ MaxX MaxY MaxZ Start End".split()
GLOW = "Peak ColourR ColourG ColourB".split()
FIELDS = {
    "room": COMMON + "HalfW HalfH Depth FloorZ Ceiling Left Right Kind Cover Seed DuskLit WallR WallG WallB FloorR FloorG FloorB FabricR FabricG FabricB".split(),
    "window": COMMON + "Width Height Hall Home OnHour OffHour Morning Wake Leave LampR LampG LampB Rate Phase PhaseMillis GlowSeed LocalPower".split(),
    "lens": ["Direct"], "wash": GLOW, "spill": GLOW,  # #2397: each surface's own linear colour
    "band": NIGHT_SWITCH,  # #2430: the courtyard bollards' bands
    "pergola": NIGHT_SWITCH + PERGOLA_LOD,
}
INPUTS = {"room": ["PositionWS", "ViewDir", "Night", "PowerAvailable"],
          "window": ["PositionWS", "Hour", "Night", "PowerAvailable", "Seconds"],
          "spill": ["UV", "Hour", "Night", "PowerAvailable"],
          "lens": ["Night", "PowerAvailable", "WallOn"], "wash": ["UV", "WallLevel"], "band": ["Night", "PowerAvailable"],
          "pergola": ["Night", "PowerAvailable", "CameraWS", "ScreenPixel"]}
KINDS = ("open", "curtain", "blind", "sheer", "roller")


def linear_colour(packed):
    def linear(channel):
        s = (packed >> channel & 255) / 255
        return s / 12.92 if s <= .04045 else ((s + .055) / 1.055) ** 2.4
    return [linear(i) for i in (16, 8, 0)]


def spill_mesh(spec):
    """Tile the original UVs so every triangle carries its source opening in UV0."""
    spill = spec["windowSpill"]
    stride = ceil(sqrt(len(spill["pools"])))
    vertices, indices = [], []
    for index, pool in enumerate(spill["pools"]):
        base = len(vertices)
        indices.extend(base + i for i in pool["indices"])
        y, x = divmod(index, stride)
        vertices.extend([a, b, c, u + 2*x, v + 2*y] for a, b, c, u, v in pool["vertices"])
    return {"name": "windowSpillPools", "vertices": vertices, "indices": indices,
            "colour": spill["colour"], "peak": spill["peak"]}


def spill_index(spec):
    hours, flags = [], []
    for pool in spec["windowSpill"]["pools"]:
        w = spec["windows"][pool["pane"]]
        h = spec["schedule"]["routines"][w["routine"]]
        hours.append("float4(" + ",".join(str(float(h[k])) for k in ("on", "off", "wake", "leave")) + ")")
        flags.append(f"float3({int(w['hall'])},{int(h['home'])},{int(h['morning'])})")
    count = len(hours)
    return Template((SHADERS / "spill_index.hlsl").read_text()).substitute(
        count=count, stride=ceil(sqrt(count)), last=count-1, hours=", ".join(hours), flags=", ".join(flags))


def shader(kind, spec):
    levels, dusk, schedule = (spec[k] for k in ("roomLevels", "facadeGlow", "schedule"))
    tv, glow = schedule["tv"], schedule["glow"]

    def rgb(v):
        return "float3(" + ",".join(map(str, v)) + ")"

    code = (SHADERS / (("band" if kind == "pergola" else kind) + ".hlsl")).read_text()
    if kind in ("wash", "spill"):
        code = (SHADERS / "radial.hlsl").read_text() + code
    if kind in ("window", "spill"):
        code = (SHADERS / "schedule.hlsl").read_text() + code
    if kind == "spill":
        code = spill_index(spec) + code
    if kind == "pergola":
        code = (SHADERS / "pergola.hlsl").read_text() + code
    return Template(code).substitute(
        strength=levels["strength"], roomDay=levels["day"][0], fabricDay=levels["day"][1],
        roomNight=levels["night"][0], fabricNight=levels["night"][1], duskOn=dusk["on"],
        windowColour=rgb(linear_colour(dusk["window"])), windowIntensity=dusk["intensity"],
        lensOn=rgb(linear_colour(dusk["lampOn"])), lensOff=rgb(linear_colour(dusk["lampOff"])),
        fade=schedule["fade"],
        tvColour=rgb(tv["rgb"]), tvFrom=tv["from"], tvUntil=tv["until"], tvDepth=tv["depth"], tvStep=tv["step"],
        glowBase=glow["base"], glowLamp=glow["lamp"], glowFloor=glow["floor"], glowCurtain=glow["curtain"],
        switchOpacity="keepPixel" if kind == "pergola" else "1")


def display_shader(kind, spec, tone, encode):
    """Compose the original light and opacity over an opaque surface with the common Neutral curve."""
    body = shader(kind, spec)
    tail = "return float4(light*alpha,1);"
    if body.count(tail) != 1:
        raise ValueError(f"Missing {kind} output for display composition")
    transfer = (SHADERS / "additive_display.hlsl").read_text(encoding="utf-8")
    helpers = f"struct FacadeDisplay {{ float3 tone(float3 Exposed) {{ {tone} }} float3 encode(float3 Linear) {{ {encode} }} }};\n"
    return helpers + body.replace(tail, transfer)


def wash_values(surface):
    """#2397: a wash/pool mesh's custom primitive data (FIELDS["wash"])."""
    return [surface["peak"], *linear_colour(surface["colour"])]


def band_values(switch):
    """Threshold, lit and day colour (linear), shared by the bollards and pergolas."""
    return [switch["on"], *linear_colour(switch["lit"]), *linear_colour(switch["off"])]


def pergola_values(spec, variant, far):
    return band_values(spec) + [int(far), *variant["min"], *variant["max"], variant["start"], variant["end"]]


# Rooms also sit behind the garage box's park windows (G, #2456); it has no lit windows or lenses.
HOUSES = {"room": {"A", "B", "C", "L", "G"}, "window": {"A", "B", "C", "external"}, "lens": {"A", "B", "C", "L"}}


def planes(spec):
    def plane(kind, row, normal, offset, size, values):
        x, y, z = row["position"]
        nx, ny = normal
        if (row["house"] not in HOUSES[kind] or not isclose(hypot(nx, ny), 1, abs_tol=1e-4)
                or min(size) <= 0 or len(values) != len(FIELDS[kind]) or not all(map(isfinite, values))):
            raise ValueError(f"Invalid {kind} at {row['position']}")
        # Clear the coplanar imported glass/lens by one mm. Rooms start at their measured front surface.
        return {"kind": kind, "house": row["house"], "xyz": [x+nx*(offset+.1), y+ny*(offset+.1), z],
                "normal": normal, "size": size, "values": values}

    for r in spec["panes"]:
        dims = [r[k]/100 for k in ("halfWidth", "halfHeight", "depth", "floor", "ceiling", "left", "right")]
        dress = [KINDS.index(r["dressing"]), r["cover"], r["seed"], r["duskLit"]]
        colours = [c for k in ("wall", "floor", "fabric") for c in r["colours"][k]]
        for face in r["faces"]:
            n = face["normal"]
            yield plane("room", r, n, face["offset"], [r["halfWidth"]*2, r["halfHeight"]*2],
                        r["position"] + n + dims + dress + colours)
    for w in spec["windows"]:
        h = spec["schedule"]["routines"][w["routine"]]
        tv = h["tv"] or {"rate": 0, "phase": 0}
        size = [w["width"], w["height"]]
        params = [h[k] for k in ("home", "on", "off", "morning", "wake", "leave")]
        row = plane("window", w, w["normal"], 0, size, w["position"] + w["normal"] + size + [w["hall"]] + params
                    + h["rgb"] + [tv["rate"], tv["phase"], round(tv["phase"]*1000), w["glowSeed"], w["localPower"]])
        row["plainGlazing"] = w.get("plainGlazing", False)
        yield row
    for l in spec["fixtures"]:
        yield plane("lens", l, l["normal"], 0, [l["width"], l["height"]], [l["house"] == "L"])


def validate(spec):
    for key in ("panes", "windows", "fixtures"):
        want = set("ABC" if key == "windows" else "ABCL")
        got = {r["house"] for r in spec[key]}
        if got - {"external" if key == "windows" else "G" if key == "panes" else None} != want:
            raise ValueError(f"Export both hus-l and kvarteret for native facade {key}")
    for w in spec["windows"]:
        if type(w.get("localPower")) is not bool or w["localPower"] != (w["house"] != "external"):
            raise ValueError("Re-export facade windows with their source power scope (#2421)")
        if type(w.get("plainGlazing", False)) is not bool or (w.get("plainGlazing") and not w["localPower"]):
            raise ValueError(f"Invalid plain glazing for facade window {w['position']}")
    if not all(p.get("faces") for p in spec["panes"]):
        raise ValueError("Re-export facade surfaces and pane faces with the current desktop exporter")
    pools = spec.get("windowSpill", {}).get("pools", [])
    if not pools:
        raise ValueError("Re-export kvarteret with window spill pools (#2564)")
    for pool in pools:
        pane = pool["pane"]
        indices, vertices = pool["indices"], pool["vertices"]
        if (not 0 <= pane < len(spec["windows"]) or not spec["windows"][pane]["localPower"]
                or not indices or min(indices) < 0 or max(indices) >= len(vertices) or len(indices) % 3
                or any(len(v) != 5 or not all(0 <= x <= 1 for x in v[3:]) for v in vertices)):
            raise ValueError(f"Invalid ground pool for facade pane {pane}")
    surfaces = spec.get("surfaces", [])
    if {s["name"] for s in surfaces} != {"doorLampWash","doorLampPools","loggiaLampWash","loggiaLampPools","courtyardBollardPools"}:
        raise ValueError("Missing measured facade wash/pool geometry (export hus-l, kvarteret and gard)")
    for s in [*surfaces, spill_mesh(spec)]:
        v, i = s["vertices"], s["indices"]
        if not v or not i or len(i)%3 or min(i)<0 or max(i)>=len(v) or any(len(p)!=5 or not all(map(isfinite,p)) for p in v):
            raise ValueError("Invalid facade light geometry: " + s["name"])
        if not isinstance(s.get("colour"), int) or not 0 < s.get("peak", 0) <= 1:
            raise ValueError("Re-export the facade light colour and peak: " + s["name"])
    # #2397: the bollard pools share BP_LundenFacade's wall-light latch (the web fades both from the same night fraction)
    wall, bollard = spec["wallLight"], spec.get("bollardLight", {})
    if any(bollard.get(k) != wall[k] for k in ("on", "off", "fade")):
        raise ValueError("The courtyard bollard pools need their own latch: their on/off/fade differ from wallLight")
    bands = spec.get("bollardBands")
    if not bands or bands.get("name") != "courtyardBollardBands":
        raise ValueError("Missing the courtyard bollards' bands (#2430): export gard with hus-l and kvarteret")
    v, i = bands["vertices"], bands["indices"]
    if (not v or not i or len(i)%3 or min(i)<0 or max(i)>=len(v) or any(len(p)!=5 or not all(map(isfinite,p)) for p in v)
            or not 0 < bands["on"] < 1 or not all(isinstance(bands[k], int) for k in ("lit", "off"))):
        raise ValueError("Invalid courtyard bollard bands")
    pergolas = spec.get("pergolaBulbs")
    if not pergolas or not pergolas.get("sets"):
        raise ValueError("Re-export gard for the pergola bulb materials and near/far meshes (#2450)")
    if (not 0 < pergolas["on"] < 1
            or any(type(pergolas[key]) is not int or not 0 <= pergolas[key] <= 0xffffff for key in ("lit", "off"))):
        raise ValueError("Invalid pergola bulb thresholds or colours")
    for variant in pergolas["sets"]:
        bounds = variant["min"] + variant["max"]
        if (len(bounds) != 6 or not all(map(isfinite, bounds))
                or any(a >= b for a, b in zip(variant["min"], variant["max"]))
                or not 0 < variant["start"] < variant["end"] < float("inf")):
            raise ValueError("Invalid pergola near/far distance band")
        for lod in ("near", "far"):
            v, i = variant[lod]["vertices"], variant[lod]["indices"]
            if (not v or not i or len(i) % 3 or min(i) < 0 or max(i) >= len(v)
                    or any(len(p) != 5 or not all(map(isfinite, p)) for p in v)):
                raise ValueError("Invalid pergola bulb mesh: " + lod)
    return list(planes(spec))
