"""#2283: sun, moon, sky, fog, weather and the lamps of the world map (G05), built from the #2245 export.

    run-python.ps1 tools/unreal-engine/python/build_lighting.py [<measurements.json>] [--force | --check]

Versioned assets (one owner, #2283; take `git lfs lock` on each before a run that may save them):
  Lighting/BP_LundenSky            the day/time driver: sun and moon after src/daycycle.js and src/moon.js, sky
                                   atmosphere, real-time sky light, height fog, volumetric clouds, post process
                                   (exposure range and the precipitation blendable), rain/snow/wet/wind state
  Lighting/BP_LundenLamp           one lamp: a point light with TurnOn / TurnOff / Toggle events (#2285 calls them);
                                   a small lamp with Auto on follows the dusk like src/lights.js updateAuto (#2307)
  Lighting/MPC_LundenWeather       what the materials and lamps read: Rain, Snow, Wet, wind, light level, the indoor
                                   boxes and the web's drop/flake numbers; DuskLight, Night, CloudCover(age) and the sun and
                                   moon directions and the moon's phase (#2307)
  Lighting/M_LundenPrecipitation   post-process material: rain streaks and snowflakes on cylinders round the eye,
                                   hidden inside the buildings' boxes and behind opaque geometry (so they show outside
                                   and through windows), and wet outdoor surfaces (darker, with a sky sheen); on the sky
                                   itself the web's stars and the moon disc with its phase (#2307)
Generated level (rebuilt, not versioned, like build_l1007.py's): /Game/Lunden/Generated/Lighting/Level_lighting with one
BP_LundenSky and one BP_LundenLamp per measurements.json `lights` entry, tagged
[lamp:<id>, kind:<lamp|room>, level:<n>, room:<room>] and named `Lamp_<id>`.

Date and time: BP_LundenSky reads the PC's local clock at BeginPlay (UseClock, default on) and then runs at TimeScale
(1 = real time, as the web's DAY.minutes = 24 h). A test or capture switches UseClock off and sets Year, Month, Day,
Hour, then calls UpdateSky. #2287 reads WindSpeed (m/s) and WindFromDeg (the direction the wind comes FROM).

The sun formula is the web's (src/daycycle.js sunDirection: Cooper's declination, Spencer's equation of time, the doy
87-300 summer-time rule, DAY.lat/lon/planNorth from measurements.json site.sky) and the moon is src/moon.js moonState
turned into a direction the way DayCycle.update does it. They are written here as text and compiled into Blueprint
math nodes (Expr), so the graph is a literal transcription; tools/unreal-engine/check-sun.mjs compares the result with
the web's own functions.

A run whose inputs (export values, this script) match the hash stored on BP_LundenSky saves no asset; the level is
rebuilt when its stamp differs. --force rebuilds; --check verifies without saving. Ends with LUNDEN_LIGHTING_OK.
"""
import ast
import hashlib
import json
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from season_tags import season_tags
import player_parts as pp
import stair_lamp
import sky_clouds
import collection_ids  # noqa: E402
import patio_tone
import neutral_tonemap  # #2396: the web's NeutralToneMapping in place of Unreal's tonemapper
import patio_glass_geometry
import patio_glass_material
import window_light
import build_window_light
import parasol_control
import lamp_emissive
import garage_camera_exposure
import wet_ground  # #2611: the web's wet film and puddles (StepWet, the LundenWet material steps)

DIR = "/Game/Lunden/Lighting"
SKY = DIR + "/BP_LundenSky"
LAMP = DIR + "/BP_LundenLamp"
MPC = DIR + "/MPC_LundenWeather"
PRECIP = DIR + "/M_LundenPrecipitation"
LEVEL_FOLDER = "/Game/Lunden/Generated/Lighting"
LEVEL = LEVEL_FOLDER + "/Level_lighting"
CLOUD_SOURCE = "/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud"  # Epic's simple volumetric cloud material
CLOUDS = DIR + "/M_LundenClouds"  # its copy with Cloud_GlobalCoverage read from MPC_LundenWeather CloudCoverage (#2307)
SPEC_TAG = "Lunden.SpecHash"

TOOLS = u.AssetToolsHelpers.get_asset_tools()
ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
GRAPH = u.BlueprintGraphEditor
MEL = u.MaterialEditingLibrary

CONTENT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
LEVEL_DIR = CONTENT / "Lunden/Generated/Lighting"
STAMP = LEVEL_DIR / "build-stamp.json"

# Unreal calibration of the web's relative light units (assumptions, by eye against the web's reference pictures): the
# web's clear-day sun (LIGHTING.sky.clear.sun) is SUN_LUX in Unreal, every other web intensity scales with it. Lamps
# (#2307): candela = CANDELA_PER_WEB x the web intensity the export gives every light (the rooms' ceiling and pendant
# points from src/lights.js, the small lamps' pool lights from LIGHTING.floorLamp and their specs), attenuation radius =
# the web's range. CANDELA_PER_WEB is set by mean luminance and colour of matching wall/ceiling crops of the 22:00 pairs
# (docs/verification/2307/), *guess* (the web's lamps are four pool lights plus a shader wash, not 36 point lights).
# #2409 exception: the two exact literal patio string points preserve source-linear
# candela after the existing base exposure, via patio_tone.lamp_candela; all room
# calibration remains unchanged. No measured crop ratio sets that conversion.
# #2313 locked the exposure about 1.8 EV darker (EXPOSURE_BIAS) and took the web's night level out of the fill, so the lamps
# carry the evening rooms again: 2.8, the middle of the 2.66 ... 2.98 that keeps the 22:00 living room and upper floor
# within 0.8 ... 1.25 x the web's mean luminance (two-exposure trial, docs/verification/2313/), *guess*.
# #2732: every L1007 lamp's plan visibility mask now applies everywhere (stair_lamp.py), so the light that went through the
# flat's walls and carried part of the rooms' general level is gone; 2.9 is the middle of the 2.84 ... 2.95 that keeps
# the five saved 22:00 views (living room, living room at dusk, stairs, upper floor, START at night) within 0.85 ... 1.15
# x the web's full-frame luminance (two-candela trial 2.8 / 3.3, docs/verification/2732/), *guess*.
# FOG_GREY: the height fog's own inscattering under overcast, x overcast x
# (0.15 + 0.85 daylight). This matches START's rain sky at 14:00 (#2313, guess).
FOG_GREY = 10.0
# #2424: the hemisphere texture is sampled only for diffuse lighting.
AMBIENT_CUBE = DIR + "/T_LundenHemisphere"
# #2391: keep the full daylight-normalised railing within 10%, including the sunlit top face.
SUN_SPECULAR_SCALE = 0.50
# UE chooses one directional for forward translucency, water and volumetric fog.
# Start with the sun; UpdateSky swaps the two physical lights at the existing moon threshold.
FORWARD_DAY_PRIORITY = {"Sun": 2, "Moon": 1, "SunAtmosphere": 0, "Fill": 0}
# #2423: the web's sun shadow is a PCFSoft shadow map (4096 over about 28 m) with a fixed, texel-sized filter and no
# disc penumbra, so winter stems and fences fall sharp and dark on the patio brick. Unreal's default 0.5357 deg sun disc
# spreads virtual-shadow-map penumbrae over several cm at a few metres and left the stems' shadow at 0.73 x the web's
# brick contrast; a point sun (0 deg) gave 0.95/1.10 in the two December crops and left June unchanged
# (docs/verification/2423/windows-shadow-saved-map, windows-sun-angle).
SUN_SOURCE_ANGLE = 0.0
# #2462: the web's shadowless north-east fill (LIGHTING.sky.fill, main.js DirectionalLight, intensity
# lerp(overcast.fill, clear.fill, clear) x daylight) gives every glossy surface a cool reflex, e.g. the patio kettle grill's
# enamel. Its diffuse share is already carried by the calibrated ambient fill (CLEAR_FILL), so the Unreal Fill light is
# specular only, at the sun's specular calibration. One more shadowless directional light; the sun stays the only caster.
FILL_SPECULAR_SCALE = SUN_SPECULAR_SCALE
# #2386: the sun against the unshadowed fill. The fill (the ambient cubemap below) is added outside the exposure and the
# sun inside it, so at #2313's 8 lux a web unit of sun reached the screen about 11 x weaker than a web unit of fill: by day
# the fill carried the light and sun shadows on a wall vanished (lit/shaded brick 1.1 ... 1.4 against the web's about 2 at
# Christmas). SUN_LUX 20 with the clear-day fill x CLEAR_FILL shows them and keeps the 14:00 pairs within 0.8 ... 1.25 x the
# web (docs/verification/2386/). SKY_LUMINANCE and SKY_OVERCAST are divided by the same factor, so the sky the atmosphere
# scatters from the sun (and from the moon, which UpdateSky keeps at the web's Moonlight share of the sun) keeps its
# #2313/#2307 level; the moonlit ground gets the sun's new share against the fill too. *guess*
SUN_LUX = 20.0
CLEAR_FILL = 0.75
CANDELA_PER_WEB = 2.9
LAMP_COLOUR = "#ffd59a"  # LIGHTING.floorLamp colour, where the export has none
LAMP_RANGE = 5.0         # m, LIGHTING.floorLamp range, where the export has none
# weather.js: `day.overcast = overcast x (kind === 'snow' ? 0.7 : 1)`, snow clouds are lighter
SNOW_OVERCAST = 0.7
# The sky's stars and moon disc (#2307, daycycle.js skyFrag, transcribed in PRECIP_HLSL) are drawn in display units: their
# web value x EyeAdaptationInverse, so they read as on the web at any exposure. Hidden by (1 - 0.85 x CloudCover): the
# web mixes its clouds over them by 0.85 x the cloud's density, and Unreal's volumetric clouds cover the sky in
# proportion to CloudCover. Engine cloud material: its coverage parameter goes from CLOUD_RANGE[0] (the web's clear
# threshold) to CLOUD_RANGE[1] (overcast), *guess* by eye.
CLOUD_RANGE = (-1.0, 1.0)
# Exposure (#2313): locked, not eye adaptation. The web has no auto exposure: its tone-mapping exposure follows the sky
# (DayCycle: LIGHTING.sky overcast.exposure 1.0 -> clear.exposure 1.5 by daylight x (1 - overcast)). The world's post
# process is manual at EXPOSURE_BIAS (the web's overcast/night exposure 1.0) and a second component, Exposure, adds
# log2(clear / overcast) with the blend weight log(web exposure / overcast) / log(clear / overcast), so the game's
# exposure is the web's. Histogram auto exposure (EV100 -4 ... 3, #2283) was compared and rejected: metered on each view it
# made the 22:00 living room with only the dusk lamps 2.2 x and the night street 30 x the web's mean luminance
# (docs/verification/2313/). EXPOSURE_BIAS is a *guess* set by the 14:00 START and living-room pairs. #2396 replaced Unreal's
# tonemapper with the web's NeutralToneMapping (neutral_tonemap.py) and measured it again on #2386's lighting: the
# geometric mean of ten frame ratios (Unreal / web; living room, upper floor, stairs, START by day, rain and night, the
# fruit-bowl and basketball views) is 1.03, i.e. -0.05 EV, within the noise, so it stays (docs/verification/2396/).
EXPOSURE_BIAS = -2.55
# The web's hemisphere light (LIGHTING.sky overcast.hemi 2.0 -> clear.hemi 1.5, x daylight, + DAY.nightAmbient, x (1 - 0.3
# overcast)) reaches every surface, also deep in the rooms, unshadowed; Unreal's captured sky light reaches the rooms
# only through the windows. HEMI_SHARE of it is added to the unshadowed ambient cubemap (with the web's ambient), *guess*
# set by the living room at 14:00 (#2313). SKY_LUMINANCE scales the atmosphere's own sky luminance (the web paints a
# brighter sky, DAY_ZENITH/HORIZON, than a physical atmosphere next to an 8 lux sun), blended to SKY_OVERCAST at full
# overcast: a bright atmosphere behind the rain deck showed through it blue (trial with the factor divided by the sun's
# cut), so under rain the grey comes from the fog (FOG_GREY). Both *guess*, set by START's sky crop at 14:00, clear and
# under rain (#2313). The ambient cubemap is not scaled by the exposure (UE adds it outside the pre-exposure; trials at -1 EV
# left the night street, lit only by it, unchanged), so the fill reads in display terms like the web's flat hemisphere
# light, and EXPOSURE_BIAS only moves the sun, sky, sky light and lamps.
HEMI_SHARE = 0.72
# The fill is in display terms, so it carries the web's own exposure (expo = web exposure / clear.exposure: 1 by a clear
# day, 1/1.5 under rain and at night) and the hemisphere's night colour: daycycle.js blends the hemisphere's sky colour
# 0xeaf3ff to HEMI_NIGHT_SKY by night (1 - daylight) while its ground colour stays. The cubemap keeps the day colours and
# its weight takes the luminance ratio, averaged over the sky and ground halves (a wall sees both). Without the two terms
# the 22:00 rooms were lit mostly by a neutral fill and came out grey-white (R/B 1.11 against the web's 1.50).
HEMI_NIGHT_SKY = "6b7da8"
SKY_LUMINANCE = 9.0 * 8.0 / SUN_LUX
SKY_OVERCAST = 1.0 * 8.0 / SUN_LUX
# #2611: the wet film and puddles follow src/wetground.js wetStep on the game clock (python/wet_ground.py StepWet,
# tools/unreal-engine/wet-params.json); the ground masters draw them (LundenWet), so the precipitation pass no longer does.
# #2799: while it rains (not hail) StepRipple eases Ripple on real seconds; LundenWetSky draws the rings and splashes from it.
FOG = {"clear": 0.004, "overcast": 0.03}  # ExponentialHeightFog density (web: fog far 80 m under rain, WEATHER.fogFar)
# #2772: the valley mist (src/valleymist.js mistFog, pulled in by daycycle.js from day.mist, which BP_LundenRealWeather writes as
# the sky's Mist 0…1): the web pulls its linear fog's far distance exponentially to VALLEY_MIST.fog.far (80 m) by the density;
# Unreal raises the height fog's density exponentially towards MistFog by Mist and lerps the inscattering grey towards the
# mist grey by Mist × VALLEY_MIST.tint. MistFog 0.2 is our *guess* for the web's 6–80 m linear fog: the engine divides the
# density by 1000 per cm, so 0.2 hides ~55 % at 40 m, ~80 % at 80 m and ~95 % at 150 m (FOG overcast 0.03, #2283's rain
# guess, hides only ~20 % at 80 m and would leave a full mist barely visible).
# VALLEY_MIST.fog.near, SKYLAYER.top and SKYLAYER.fade from src/config.js, in Unreal centimetres.
MIST = {"fog": 0.2, "tint": 0.55, "nearCm": 600.0, "cloudTopCm": 19000.0, "cloudFadeCm": 3000.0}


# ------------------------------------------------------------------------------------------------------- data ----

def load_measurements(path):
    m = json.loads(Path(path).read_text(encoding="utf-8"))
    if m.get("formatVersion") != 1:
        raise RuntimeError(f"{path}: formatVersion {m.get('formatVersion')} is not 1")
    sky = (m.get("site") or {}).get("sky")
    if not sky or "hemiGround" not in sky.get("light", {}) or "rain" not in sky:
        raise RuntimeError("measurements.json site.sky is missing: re-export with this commit (export-scene.js #2283)")
    if "hemiOvercast" not in sky["light"]:
        raise RuntimeError("measurements.json lacks the hemisphere light: re-export with this commit (export-scene.js #2313)")
    if "duskOn" not in sky["light"] or "clouds" not in sky or any("auto" not in l for l in m["lights"] if l["kind"] == "lamp"):
        raise RuntimeError("measurements.json lacks the dusk, cloud and lamp numbers: re-export with this commit (export-scene.js #2307)")
    ids = [l.get("id") for l in m["lights"]]
    if not all(ids) or len(set(ids)) != len(ids):
        raise RuntimeError("measurements.json lights need unique ids: re-export with this commit")
    return m


def indoor_boxes(m):
    """Boxes (cm, Unreal axes) round the buildings, from the exporter's measurement rays (measurements.json
    `buildings`): x between the gables/side façades, y between north and south façades, z from the garage deck's
    soffit to the roof. Rain and snow are hidden inside them; Hus L's box holds L1007."""
    hits = {r["id"]: r["hit"]["unreal"] for r in m.get("buildings", []) if r.get("hit")}
    soffit = hits["garage_soffit"][2]
    spec = {"L": ("husl_west_gable", "husl_east_gable", "husl_street_facade", "husl_court_facade", "husl_roof")}
    for h in "abc":
        spec[h.upper()] = tuple(f"hus{h}_{k}" for k in ("west_facade", "east_facade", "north_facade", "south_facade", "roof"))
    boxes = []
    for house, (west, east, north, south, roof) in spec.items():
        boxes.append({"house": house, "min": [hits[west][0], hits[north][1], soffit], "max": [hits[east][0], hits[south][1], hits[roof][2]]})
    return boxes, soffit


def visit_candela(l):
    """#2634: a visit flat's lamp is only the web's shader wash (src/lampwash.js): three's inverse-square point light
    with the same range window, Lambert, unshadowed, inside its plan visibility polygon (the lamp's light function).
    That is the exact point-light energy, so it keeps source-linear candela after the locked base exposure, as the patio
    points (patio_tone.lamp_candela, #2409), not CANDELA_PER_WEB's pool-light-plus-wash calibration of L1007's lamps. The
    measured 20:00 visit halls/living rooms were 0.46 ... 0.57 x the web at 2.8 (docs/verification/2606/)."""
    if l["kind"] != "room" or not l.get("unit"):
        raise ValueError("Only a visit flat's room lamp has a wash visibility profile: " + l["id"])
    intensity = l.get("intensity") or 0.0
    if not math.isfinite(intensity) or intensity < 0:
        raise ValueError("Invalid visit lamp intensity: " + l["id"])
    return intensity / (2.0 ** EXPOSURE_BIAS)


def lamp_rows(m):
    rows = []
    for l in m["lights"]:
        if l.get("patioBulbs"):
            patio_tone.validate_source(l["patioBulbs"])
        if l.get("sourceEmissive"):
            lamp_emissive.validate(l["sourceEmissive"])
        rows.append({"id": l["id"], "kind": l["kind"], "level": l["level"], "room": l.get("room"), "name": l.get("name"), **({"unit": l["unit"]} if "unit" in l else {}),
                     "stairVisibility": l.get("stairVisibility"), "washVisibility": l.get("washVisibility"), **({"beams": l["beams"]} if "beams" in l else {}), "seasonTags": season_tags({}, l), "patioBulbs": l.get("patioBulbs"), "patioDusk": l.get("patioDusk"),
                     "sourceEmissive": l.get("sourceEmissive"),
                     "xyz": l["position"]["unreal"], "candela": visit_candela(l) if l.get("washVisibility") else patio_tone.lamp_candela(l, EXPOSURE_BIAS, CANDELA_PER_WEB) * stair_lamp.candela_scale(l),
                     "radius": 100.0 * (l.get("distance") or LAMP_RANGE), "colour": l.get("color") or LAMP_COLOUR,
                     # the ceiling lamps (the room switches) are by hand only; a small lamp follows the dusk unless `auto: false`
                     "auto": l["kind"] == "lamp" and l.get("auto", True)})
    return rows


def spec_of(m):
    sky = m["site"]["sky"]
    garage = garage_camera_exposure.checked(m["site"]["garageExposure"]) if "garageExposure" in m["site"] else None
    daylight = m["site"].get("windowDaylight")
    if not daylight or not daylight.get("runtimeColors"):
        raise RuntimeError("Re-export L1007 window daylight and source runtime colours before building shared lighting (#2394)")
    window_light.validate(daylight)
    boxes, soffit = indoor_boxes(m)
    parasols = (m.get("furnishing") or {}).get("parasols", [])
    parasol_control.validate(parasols)
    fill_source = m["site"]["sourceAmbient"]
    fill = {"color": fill_source["colors"]["fill"], "direction": fill_source["fillDirection"],
            "clear": fill_source["clear"]["fill"], "overcast": fill_source["overcast"]["fill"]}
    return {"sky": sky, "fill": fill, "boxes": boxes, "soffit": soffit, "lamps": lamp_rows(m), "sunLux": SUN_LUX,
            **({"garageExposure": garage, "garageCameraBuilder": hashlib.sha256(
                Path(garage_camera_exposure.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()} if garage is not None else {}),
            "windowDaylight": daylight, "parasols": parasols,
            "flashLight": float(m["site"]["sourceAmbient"]["flashLight"]),
            "patioGlass": patio_glass_geometry.lighting_signature(m),
            "patioTone": hashlib.sha256(Path(patio_tone.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
            "parasolController": hashlib.sha256(Path(parasol_control.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
            "lampEmissive": hashlib.sha256(Path(lamp_emissive.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
            "windowShader": hashlib.sha256(Path(window_light.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
            "windowBuilder": hashlib.sha256(Path(build_window_light.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
            "exposureBias": EXPOSURE_BIAS, "hemiShare": HEMI_SHARE, "hemiNightSky": HEMI_NIGHT_SKY, "skyLuminance": SKY_LUMINANCE, "skyOvercast": SKY_OVERCAST,
            "wet": {"params": wet_ground.PARAMS, "builder": hashlib.sha256(Path(wet_ground.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()}, "sunSpecularScale": SUN_SPECULAR_SCALE, "sunSourceAngle": SUN_SOURCE_ANGLE, "fillSpecularScale": FILL_SPECULAR_SCALE, "worldEnvironmentReflection": "none", "fogGrey": FOG_GREY, "fog": FOG, "mist": MIST,
            "snowOvercast": SNOW_OVERCAST, "cloudRange": CLOUD_RANGE,
            "stairBounds": m["stair"].get("lightBounds"),
            "skyShader": hashlib.sha256(Path(sky_clouds.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
            "stairShader": hashlib.sha256(Path(stair_lamp.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
            "tonemap": hashlib.sha256(Path(neutral_tonemap.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
            "script": hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()}


def spec_hash(spec):
    return hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()


# ------------------------------------------------------------------------------------------------- helpers -----

def save(asset):
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_path_name()} (is its .uasset locked with git lfs lock?)")


def create(path, kind, factory):
    folder, name = path.rsplit("/", 1)
    asset = TOOLS.create_asset(name, folder, kind, factory)
    if not asset:
        raise RuntimeError(f"Could not create {path}")
    return asset


def load_or_create_blueprint(path, parent):
    if ASSETS.does_asset_exist(path):
        return ASSETS.load_asset(path)
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", parent)
    return create(path, u.Blueprint, factory)


def pin_out(node, name):
    p = BP.find_output_pin(node, name)
    if not p.is_valid():
        raise RuntimeError(f"{node.get_name()} has no output {name}: {[str(x.get_pin_name()) for x in BP.list_output_pins(node)]}")
    return p


def connect(src, output, dst, input_name):
    out = pin_out(src, output)
    inp = BP.find_input_pin(dst, input_name)
    if not inp.is_valid() or not out.try_create_connection(inp):
        raise RuntimeError(f"Could not connect {src.get_name()}.{output} to {dst.get_name()}.{input_name} "
                           f"{[str(p.get_pin_name()) for p in BP.list_input_pins(dst)]}")


def constant(node, pin, value):
    p = BP.find_input_pin(node, pin)
    if not p.is_valid() or not p.set_pin_value(str(value)):
        raise RuntimeError(f"Could not set {node.get_name()}.{pin} to {value}")


def components(bp, wanted):
    """Add the SCS components `wanted` ({name: class}) under the root; return their templates by name."""
    subsystem = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = subsystem.k2_gather_subobject_data_for_blueprint(bp)
    by_name = {}
    for handle in handles:
        data = subsystem.k2_find_subobject_data_from_handle(handle)
        if data is not None:
            by_name[str(lib.get_variable_name(data))] = handle
    templates = {}
    for name, cls in wanted.items():
        handle = by_name.get(name)
        if handle is None:
            params = u.AddNewSubobjectParams(parent_handle=handles[0], new_class=cls, blueprint_context=bp)
            handle, reason = subsystem.add_new_subobject(params)
            if not lib.is_handle_valid(handle):
                raise RuntimeError(f"Could not add {name} to {bp.get_name()}: {reason}")
            if not subsystem.rename_subobject(handle, u.Text(name)):
                raise RuntimeError(f"Could not name the component {name}")
        templates[name] = lib.get_object(subsystem.k2_find_subobject_data_from_handle(handle))
    return templates


def variables(bp, wanted):
    """Member variables {name: (type, default)}; types: real, int, bool, vector."""
    have = {str(n) for n in BP.list_member_variable_names(bp)}
    for name, (kind, _) in wanted.items():
        if name in have:
            continue
        typ = BP.get_struct_type(u.Vector.static_struct()) if kind == "vector" else BP.get_basic_type_by_name(kind)
        if not BP.add_member_variable(bp, name, typ):
            raise RuntimeError("Could not add the variable " + name)
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    BP.compile_blueprint(bp)
    default = u.get_default_object(bp.generated_class())
    for name, (kind, value) in wanted.items():
        if value is not None:
            default.set_editor_property(name, value)


class Graph:
    """A thin layer over the event graph: placed nodes, function calls, getters, setters and an exec chain."""

    def __init__(self, bp):
        self.bp = bp
        self.g = GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        self.g.remove_nodes(list(self.g.list_all_nodes()))
        self.y = 0
        self.x = 0

    def place(self, node, x=None, y=None):
        if not node:
            raise RuntimeError("node creation failed")
        if x is None:
            self.x += 260
            x, y = self.x, self.y
        BP.set_node_pos(node, u.IntPoint(int(x), int(y)))
        return node

    def call(self, path, **consts):
        full = path if path.startswith("/") else "/Script/Engine." + path
        node = self.g.add_call_function_node(full)
        if not node:
            raise RuntimeError("Could not create a call to " + full)
        self.place(node)
        for pin, value in consts.items():
            constant(node, pin, value)
        return node

    def get(self, name):
        return self.place(self.g.add_get_member_variable_node(name))

    def event(self, name, override=None):
        self.x, self.y = 0, self.y + 900
        node = self.g.create_node_from_name("AddEvent|Event" + name, u.Vector2D(0, self.y), [])
        if not node and override:
            node = BP.add_event_override(self.bp, override, u.IntPoint(0, self.y))
        if not node:
            raise RuntimeError("Could not create the event " + name)
        return self.place(node, 0, self.y)

    def custom(self, name):
        self.x, self.y = 0, self.y + 900
        return self.place(self.g.add_custom_event_node(name), 0, self.y)


class Chain:
    """Exec wiring: each step's `execute` follows the previous step's `then` (or a named exec output)."""

    def __init__(self, node, pin="then"):
        self.node, self.pin = node, pin

    def then(self, node, pin="then", into="execute"):
        connect(self.node, self.pin, node, into)
        self.node, self.pin = node, pin
        return node


class Expr:
    """Compile `name = expression` lines into pure KismetMathLibrary nodes (degrees, doubles).

    Values are Python floats (folded) or (node, pin). Functions: sind cosd tand asind acosd atan2d sqrt min max clamp
    wrap(x, lo, hi) pow select(cond, a, b) smooth(a, b, x); comparisons and `and` give booleans."""

    BIN = {ast.Add: "Add_DoubleDouble", ast.Sub: "Subtract_DoubleDouble", ast.Mult: "Multiply_DoubleDouble",
           ast.Div: "Divide_DoubleDouble"}
    CMP = {ast.Gt: "Greater_DoubleDouble", ast.GtE: "GreaterEqual_DoubleDouble", ast.Lt: "Less_DoubleDouble",
           ast.LtE: "LessEqual_DoubleDouble"}
    FN1 = {"sind": "DegSin", "cosd": "DegCos", "tand": "DegTan", "asind": "DegAsin", "acosd": "DegAcos", "sqrt": "Sqrt", "loge": "Loge", "exp": "Exp"}
    PY = {ast.Add: float.__add__, ast.Sub: float.__sub__, ast.Mult: float.__mul__, ast.Div: float.__truediv__}

    def __init__(self, graph, env):
        self.G, self.env = graph, dict(env)

    def k(self, name, **pins):
        node = self.G.call("KismetMathLibrary:" + name)
        # Connections first: the arithmetic and comparison operators are promotable (wildcard pins until something
        # typed is connected), so a literal can only be set once a connected pin has fixed the type.
        for pin, value in sorted(pins.items(), key=lambda kv: not isinstance(kv[1], tuple)):
            self.feed(node, pin, value)
        return node

    def feed(self, node, pin, value):
        if isinstance(value, tuple):
            connect(value[0], value[1], node, pin)
        elif isinstance(value, bool):
            constant(node, pin, "true" if value else "false")
        else:
            constant(node, pin, repr(float(value)))

    def run(self, text):
        for line in [l.split("#", 1)[0].strip() for l in text.strip().splitlines()]:
            if not line:
                continue
            name, expr = (s.strip() for s in line.split("=", 1))
            self.env[name] = self.ev(ast.parse(expr, mode="eval").body)
        return self.env

    def ev(self, n):
        if isinstance(n, ast.Constant):
            return float(n.value)
        if isinstance(n, ast.Name):
            if n.id not in self.env:
                raise RuntimeError("Expr: unknown name " + n.id)
            return self.env[n.id]
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            v = self.ev(n.operand)
            return -v if isinstance(v, float) else (self.k("Multiply_DoubleDouble", A=v, B=-1.0), "ReturnValue")
        if isinstance(n, ast.BinOp):
            a, b = self.ev(n.left), self.ev(n.right)
            if isinstance(a, float) and isinstance(b, float):
                return self.PY[type(n.op)](a, b)
            return self.k(self.BIN[type(n.op)], A=a, B=b), "ReturnValue"
        if isinstance(n, ast.Compare):
            a, b = self.ev(n.left), self.ev(n.comparators[0])
            return self.k(self.CMP[type(n.ops[0])], A=a, B=b), "ReturnValue"
        if isinstance(n, ast.BoolOp) and isinstance(n.op, ast.And):
            vals = [self.ev(v) for v in n.values]
            out = vals[0]
            for v in vals[1:]:
                out = (self.k("BooleanAND", A=out, B=v), "ReturnValue")
            return out
        if isinstance(n, ast.Call):
            f, args = n.func.id, [self.ev(a) for a in n.args]
            if f in self.FN1:
                if isinstance(args[0], float):
                    return {"sind": lambda x: math.sin(math.radians(x)), "cosd": lambda x: math.cos(math.radians(x)),
                            "tand": lambda x: math.tan(math.radians(x)), "asind": lambda x: math.degrees(math.asin(x)),
                            "acosd": lambda x: math.degrees(math.acos(x)), "sqrt": math.sqrt, "loge": math.log, "exp": math.exp}[f](args[0])
                return self.k(self.FN1[f], A=args[0]), "ReturnValue"
            if f == "atan2d":
                return self.k("DegAtan2", Y=args[0], X=args[1]), "ReturnValue"
            if f in ("min", "max"):
                return self.k("FMin" if f == "min" else "FMax", A=args[0], B=args[1]), "ReturnValue"
            if f == "clamp":
                return self.k("FClamp", Value=args[0], Min=args[1], Max=args[2]), "ReturnValue"
            if f == "wrap":
                return self.k("FWrap", Value=args[0], Min=args[1], Max=args[2]), "ReturnValue"
            if f == "pow":
                return self.k("MultiplyMultiply_FloatFloat", Base=args[0], Exp=args[1]), "ReturnValue"
            if f == "select":
                return self.k("SelectFloat", A=args[1], B=args[2], bPickA=args[0]), "ReturnValue"
            if f == "smooth":  # three.js MathUtils.smoothstep(x, a, b) as daycycle.js `smooth(a, b, x)`
                a, b, x = args
                t = self.k("FClamp", Value=(self.k("Divide_DoubleDouble", A=(self.k("Subtract_DoubleDouble", A=x, B=a), "ReturnValue"),
                                                    B=float(b) - float(a)), "ReturnValue"), Min=0.0, Max=1.0)
                tt = self.k("Multiply_DoubleDouble", A=(t, "ReturnValue"), B=(t, "ReturnValue"))
                three = self.k("Subtract_DoubleDouble", A=3.0, B=(self.k("Multiply_DoubleDouble", A=(t, "ReturnValue"), B=2.0), "ReturnValue"))
                return self.k("Multiply_DoubleDouble", A=(tt, "ReturnValue"), B=(three, "ReturnValue")), "ReturnValue"
            raise RuntimeError("Expr: unknown function " + f)
        raise RuntimeError("Expr: unsupported syntax " + ast.dump(n))


# The web's formulas, transcribed. Inputs: Year Month Day (int → real), Hour, Latitude Longitude PlanNorth, doy, days
# (days from 2000-01-01 12:00 to local midnight of the date), Rain Snow and the light numbers.
SUN = """
dec = 23.44 * sind(360 * (284 + doy) / 365)            # daycycle.js declination (Cooper)
summer = select(doy >= 87 and doy < 300, 2, 1)          # daycycle.js summerTime: CEST by day of year
eb = 360 * (doy - 81) / 364
eot = 9.87 * sind(2 * eb) - 7.53 * cosd(eb) - 1.5 * sind(eb)   # equationOfTime (Spencer's short form), minutes
ha = (Hour - summer + Longitude / 15 + eot / 60 - 12) * 15     # solarHour → hour angle, degrees
"""
SKYDIR = """
{p}sinEl = sind(Latitude) * sind({dec}) + cosd(Latitude) * cosd({dec}) * cosd({ha})
{p}cosEl = sqrt(max(0, 1 - {p}sinEl * {p}sinEl))
{p}az = atan2d(sind({ha}), cosd({ha}) * sind(Latitude) - tand({dec}) * cosd(Latitude))
{p}e = 0 - {p}cosEl * sind({p}az)
{p}s = {p}cosEl * cosd({p}az)
{p}X = {p}e * cosd(PlanNorth) + {p}s * sind(PlanNorth)
{p}Y = {p}s * cosd(PlanNorth) - {p}e * sind(PlanNorth)
"""
MOON = """
md = days + (Hour - summer) / 24
T = md / 36525
lm = 218.32 + 481267.881 * T + 6.29 * sind(135.0 + 477198.87 * T) - 1.27 * sind(259.3 - 413335.36 * T) + 0.66 * sind(235.7 + 890534.22 * T) + 0.21 * sind(269.9 + 954397.74 * T) - 0.19 * sind(357.5 + 35999.05 * T) - 0.11 * sind(186.5 + 966404.03 * T)
bm = 5.13 * sind(93.3 + 483202.02 * T) + 0.28 * sind(228.2 + 960400.89 * T) - 0.28 * sind(318.3 + 6003.15 * T) - 0.17 * sind(217.6 - 407332.21 * T)
g = 357.528 + 35999.05 * T
ls = 280.46 + 36000.771 * T + 1.915 * sind(g) + 0.02 * sind(2 * g)
eps = 23.439 - 0.013 * T
mx = cosd(bm) * cosd(lm)
my = cosd(eps) * cosd(bm) * sind(lm) - sind(eps) * sind(bm)
mz = sind(eps) * cosd(bm) * sind(lm) + cosd(eps) * sind(bm)
ra = wrap(atan2d(my, mx), 0, 360)
mdec = asind(clamp(mz, -1, 1))
gmst = 280.46061837 + 360.98564736629 * md
mha = wrap(gmst + Longitude - ra + 180, 0, 360) - 180
dl = wrap(lm - ls, 0, 360)
illum = (1 - cosd(bm) * cosd(dl)) / 2
"""
# #2439: src/weather.js Weather.update, driven by the SAME audio Strike's near draw.
# A tick integrates real seconds, independent of accelerated calendar TimeScale.
FLASH = """
flash = select(FlashT > 1.5, 0, select(FlashT < 0.07, FlashK, select(FlashT < 0.14, 0.25 * FlashK, select(FlashT < 0.22, 0.8 * FlashK, FlashK * exp((0 - (FlashT - 0.22)) * 9) * 0.8))))
"""
LIGHT = """
day = smooth(-0.08, 0.18, sunsinEl)
oc = select(WeatherOvercast >= 0, WeatherOvercast * select(Snow > 0, SnowOvercast, 1), max(Rain, Snow * SnowOvercast))   # weather.js: day.overcast, snow clouds are lighter; #2608: the real hour's own cloud cover when given
clear = day * (1 - oc)
inDay = day * (1 - RoomDim)   # #2751: daycycle.js inDay, the share the visitor's room's blinds and curtains leave (Blinds.update)
ambient = ((AmbientOvercast + (AmbientClear - AmbientOvercast) * clear) * inDay + NightAmbient * 0.5) * (1 - 0.25 * oc) + FlashLight * 0.4 * flash
sunRel = SunOvercast + (SunClear - SunOvercast) * clear
cut = 1 - SunCut * oc
useMoon = sunsinEl < -0.02
sunLux = SunLux / SunClear * sunRel * smooth(-0.02, 0.12, sunsinEl) * cut
moonLux = SunLux / SunClear * Moonlight * (MoonFloor + (1 - MoonFloor) * pow(illum, MoonExp)) * smooth(0.0, 0.2, moonsinEl) * cut
sunOut = select(useMoon, 0, sunLux)
moonOut = select(useMoon, moonLux, 0)
fillLux = SunLux / SunClear * (FillOvercast + (FillClear - FillOvercast) * clear) * inDay
fogBase = FogClear + (FogOvercast - FogClear) * oc
viewMist = Mist * (1 - smooth(CloudTopCm, CloudTopCm + CloudFadeCm, CameraZ))
fogStart = MistNearCm * viewMist
fog = fogBase * pow(max(MistFog / fogBase, 1), viewMist)   # #2772: valleymist.js mistFog (far → 80 m exponentially by the density)
skyLum = SkyLuminance + (SkyOvercast - SkyLuminance) * oc
hemi = ((HemiOvercast + (HemiClear - HemiOvercast) * clear) * inDay + NightAmbient) * (1 - 0.3 * oc) + FlashLight * flash
expo = (1 + (ExpRatio - 1) * clear) / ExpRatio
fill = (ambient + HemiShare * hemi * (1 + (HemiNight - 1) * (1 - day))) * expo
windowSky = (RawHemiOvercast + (RawHemiClear - RawHemiOvercast) * clear) * day * (1 - 0.3 * oc)
windowSun = (sunOut + moonOut) * SunClear / max(SunLux, 0.0001)
cameraRatio = expo * ExpRatio - (ExpRatio - 1) * clear * CameraUnder
expoW = loge(cameraRatio) / loge(ExpRatio)
grey = FogGrey * oc * (0.15 + 0.85 * day) + (FogGrey * (0.12 + 0.88 * day) - FogGrey * oc * (0.15 + 0.85 * day)) * viewMist * MistTint   # #2772: daycycle.js mist grey
streak = 0.06 + 0.54 * day
windX = 0 - WindSpeed * sind(WindFromDeg - PlanNorth)
windY = WindSpeed * cosd(WindFromDeg - PlanNorth)
"""
# #2307: what the small lamps follow (main.js: lights.updateAuto(day.daylight x (1 - 0.6 x weather.overcast)), the weather's
# own overcast, before the snow's 0.7), the night (daycycle.js uNight), the moon's phase vector for the disc (uMoonPh: sin e,
# -cos e, lit fraction; e = elongation, moon.js) and the sky's cloud threshold (cloudshadow.js skyCloudState) as a cover
# 0 (clear) ... 1 (overcast) and the engine cloud material's coverage for it.
EXTRA = """
duskLight = day * (1 - 0.6 * select(WeatherOvercast >= 0, WeatherOvercast, max(Rain, Snow)))
night = 1 - day
ce = cosd(bm) * cosd(dl)
sinE = sqrt(max(0, 1 - ce * ce))
negCosE = 0 - ce
ocl = min(oc, 1)
cthr = ThrA + (ThrB - ThrA) * ocl
skyThr = ClearThr + (cthr - ClearThr) * smooth(0, Ramp, ocl)
cover = (ClearThr - skyThr) / (ClearThr - ThrB)
coverage = CloudLo + (CloudHi - CloudLo) * cover
"""


# ------------------------------------------------------------------------------------------------- assets -----

def build_mpc(spec):
    mpc = ASSETS.load_asset(MPC) if ASSETS.does_asset_exist(MPC) else create(MPC, u.MaterialParameterCollection, u.MaterialParameterCollectionFactoryNew())
    r, s = spec["sky"]["rain"], spec["sky"]["snow"]
    scalars = {"Rain": 0.0, "Snow": 0.0, "Flash": 0.0, "Wet": 0.0, "WindX": 0.0, "WindY": 0.0, "Streak": 0.6, "Soffit": spec["soffit"],
               "RainSpeed": r["speed"] * 100, "RainLength": r["len"] * 100, "RainRadius": r["radius"] * 100,
               "RainHeight": r["height"] * 100, "SlantPerMs": r["slantPerMs"], "SlantMax": r["slantMax"],
               "SnowSpeed": s["speed"] * 100, "SnowSway": s["sway"] * 100, "SnowSize": s["size"] * 100,
               "DriftPerMs": s["driftPerMs"], "DriftMax": s["driftMax"] * 100,
               # #2307: DuskLight (what the small lamps follow) -1 = the sky has not run yet (the lamps wait); the clouds; the moon disc
               "DuskLight": -1.0, "Daylight": -1.0, "Hour": 14.0, "PowerAvailable": 1.0,
               "WindowSkyStrength": 0.0, "WindowSunStrength": 0.0, "WindowAmbientFill": 0.0,
               "CloudOffsetX": 0.0, "CloudOffsetY": 0.0, "SkyThreshold": spec["sky"]["clouds"]["clearThr"], "Overcast": 0.0,
               "Night": 0.0, "CloudCover": 0.0, "CloudCoverage": 0.0,
               "MoonRadius": spec["sky"]["light"]["moonRadius"], "Earthshine": spec["sky"]["light"]["moonEarthshine"],
               # Append: preserve all existing scalar packed indices as well as their GUIDs.
               "Month": 6.0,
               "WetPool": 0.0,  # #2611: the puddles (src/wetground.js pool), beside Wet (the film)
               "Ripple": 0.0,  # #2799: the rain that rings the puddles (src/wetground.js uGroundWet.z, StepRipple)
               "RoomDim": 0.0}  # #2751: Blinds.update's eased daylight cut in the visitor's room (BP_LundenBlindLight)
    vectors = {"SunDir": u.LinearColor(0, 0, 1, 0), "MoonDir": u.LinearColor(0, 0, -1, 0), "MoonPh": u.LinearColor(0, 1, 1, 0)}
    for i, box in enumerate(spec["boxes"]):
        vectors[f"Box{i}Min"] = u.LinearColor(*box["min"], 1)
        vectors[f"Box{i}Max"] = u.LinearColor(*box["max"], 1)
    # Append only: existing vector packed indices/GUIDs remain unchanged.
    vectors[patio_tone.EXPECTED_PARAMETER] = u.LinearColor(0, 0, 0, 1)
    # #2751: every L1007 blind's and curtain's cover (window_light.covering_ids), four per vector; the defaults are the
    # export pose until BP_LundenBlindLight writes the live ones
    snap = spec["windowDaylight"]["snapshot"]
    covers = [b["cover"] for b in snap["blinds"]] + [c["cover"] for c in snap["curtains"]]
    covers += [0.0] * (window_light.COVER_SLOTS - len(covers))
    for i in range(window_light.COVER_SLOTS // 4):
        vectors[f"WindowCovers{i}"] = u.LinearColor(*covers[4 * i:4 * i + 4])
    def entries(prop, kind, values):
        # #2381: keep each existing parameter struct (and so its GUID) by name; materials that read the collection
        # (M_LundenClouds, M_LundenFoliage, the facade) resolve their parameters by that GUID, so new structs on every
        # rebuild left them pointing at nothing
        old = {str(e.get_editor_property("parameter_name")): e for e in mpc.get_editor_property(prop)}
        out = []
        for name, value in values.items():
            e = old.get(name) or kind()
            e.set_editor_property("parameter_name", name)
            e.set_editor_property("default_value", value)
            out.append(e)
        mpc.set_editor_property(prop, out)

    entries("scalar_parameters", u.CollectionScalarParameter, {k: float(v) for k, v in scalars.items()})
    entries("vector_parameters", u.CollectionVectorParameter, vectors)
    return mpc


# HLSL of the precipitation post process (UE units: cm). Cylinders of radius R round the eye carry the drops in their
# own (u = arc length, v = height + fall) coordinates, so they stay put as the view turns; a sample is drawn only in
# front of the opaque scene, outside every indoor box and above the garage deck's soffit.
# #3096: RAIN_CUBIC and SNOW_CUBIC are the web's drops and flakes per cm3 at full strength (DROPS / (pi RADIUS^2 HEIGHT)). Each cylinder
# stands for the air halfway to its neighbours (sqrt(1.42) = 1.1916), so a cell is filled as often as a drop hangs in its share of that air.
# A fixed share per cell put 19 times too many drops at 1.2 m.
PRECIP_HLSL = r"""
float3 col = Scene.rgb;
float3 d = WPos - Cam; float depth = length(d); float3 v = d / max(depth, 1e-3);
float3 mn[4] = { B0n.xyz, B1n.xyz, B2n.xyz, B3n.xyz }; float3 mx[4] = { B0x.xyz, B1x.xyz, B2x.xyz, B3x.xyz };
// #2611: wet surfaces are drawn by the ground masters' LundenWet step (python/wet_ground.py), per web material class
// #2307: the web's moon disc with its phase, its halo and the stars (daycycle.js skyFrag, transcribed in the web's axes: x
// east, y up, z south) on the sky itself, in display units (x EAI); the clouds cover them as the web mixes its clouds in
if (depth >= 1e6) {
  float3 dw = float3(v.x, v.z, v.y), sw = float3(SunDir.x, SunDir.z, SunDir.y), mw = float3(MoonDir.x, MoonDir.z, MoonDir.y);
  WebClouds clouds;
  col = clouds.daylight(col, dw, sw, Cam*0.01, float2(CloudOffsetX,CloudOffsetY), SkyThreshold, Overcast, EAI, Flash);
  float clear = 1.0 - 0.85 * CloudCover, sR = sin(MoonRadius);
  float m = max(dot(dw, mw), 0.0);
  if (m > cos(MoonRadius * 1.6)) {
    float3 pd = dw - mw * m, su = sw - mw * dot(sw, mw);
    float3 uu = su / max(length(su), 1e-4), vv = cross(mw, uu);
    float2 xy = float2(dot(pd, uu), dot(pd, vv)) / sR;
    float rr = length(xy), z = sqrt(max(1.0 - rr * rr, 0.0));
    float lit = smoothstep(-0.04, 0.08, xy.x * MoonPh.x + z * MoonPh.y);
    float3 e1 = normalize(cross(float3(0.0, 1.0, 0.0), mw));
    float2 mp = float2(dot(pd, e1), dot(pd, cross(mw, e1))) / sR;
    float mare = 0.80 + 0.20 * smoothstep(-0.5, 0.6, sin(mp.x * 2.6 + 1.1) * sin(mp.y * 2.1 - 0.4) + 0.5 * sin(mp.x * 5.0 - mp.y * 3.5));
    float disc = (1.0 - smoothstep(0.9, 1.0, rr)) * step(-0.05, mw.y);
    float3 surf = float3(0.92, 0.94, 1.0) * mare * (0.85 + 0.15 * z) * EAI;
    col = lerp(col, surf, disc * lit * (0.3 + 0.7 * Night) * clear);
    col = lerp(col, float3(0.92, 0.94, 1.0) * Earthshine * EAI, disc * (1.0 - lit) * Night * 0.9 * clear);
  }
  col += float3(0.25, 0.28, 0.35) * pow(m, 400.0) * Night * MoonPh.z * MoonPh.z * EAI * clear;
  float3 q = floor(dw * 260.0);
  float star = step(0.9975, frac(sin(dot(q, float3(12.9898, 78.233, 37.719))) * 43758.5453)) * Night * smoothstep(0.02, 0.2, dw.y);
  col += star * (0.6 + 0.4 * frac(sin(dot(q + 1.0, float3(12.9898, 78.233, 37.719))) * 43758.5453)) * EAI * clear;
  // #2421: full-night source composition includes celestial objects BEFORE
  // clouds and the COMPLETE Neutral inverse. The retained day/twilight path
  // above is the fallback and must not add the moon a second time afterwards.
  col = clouds.night(col, dw, sw, Cam*0.01, float2(CloudOffsetX,CloudOffsetY), SkyThreshold, Overcast, EAI, Flash,
                     mw, MoonPh.xyz, MoonRadius, Earthshine);
}
float hv = length(v.xy);
float amt = max(Rain, Snow);
if (amt > 0.001 && hv > 0.02) {
  float a = 0.0;
  float ang = atan2(v.y, v.x);
  for (int i = 0; i < 8; i++) {
    float R = 120.0 * pow(1.42, (float)i);           // 1.2 m … 14.1 m, the web's drops lie within WEATHER.radius
    if (R > Radius * 1.1) break;
    float t = R / hv;
    if (t > depth) break;
    float shell = min(1.1916 * R, Radius) - 0.8392 * R;  // the air between this cylinder and its neighbours, within the web's radius
    float3 p = Cam + v * t;
    if (p.z < Soffit || p.z > Cam.z + Height) continue;
    bool inside = false;
    for (int b = 0; b < 4; b++) inside = inside || (all(p > mn[b]) && all(p < mx[b]));
    if (inside) continue;
    float px = 0.0018 * t;                           // about one pixel at this distance
    float2 tang = float2(-sin(ang), cos(ang));
    float u0 = ang * R;
    if (Rain > 0.001) {
      float slant = clamp(dot(Wind, tang) * SlantPerMs, -SlantMax, SlantMax);
      float2 uv = float2(u0 + slant * p.z + (float)i * 37.0, p.z + Speed * Time + (float)i * 113.0);
      float2 cell = float2(22.0, Length * 2.2);
      uv.y += cell.y * frac(sin(floor(uv.x / cell.x) * 127.1 + (float)i * 4.1) * 43758.5453);  // no columns in step: they read as storeys
      float2 c = floor(uv / cell); float2 f = uv / cell - c;
      float h = frac(sin(dot(c, float2(12.9898, 78.233)) + (float)i * 4.1) * 43758.5453);
      float h2 = frac(h * 91.17 + 0.31);
      if (h < Rain * RAIN_CUBIC * shell * cell.x * cell.y) {
        float dx = abs(f.x - (0.15 + 0.7 * h2)) * cell.x;
        float w = max(0.25, px);
        float along = saturate((f.y - 0.1) / max(Length / cell.y, 0.01));
        float streakA = saturate(1.0 - dx / w) * step(f.y, 0.1 + Length / cell.y) * step(0.1, f.y) * (0.4 + 0.6 * along);
        a = max(a, streakA * (0.18 + 0.3 * Rain));    // weather.js mat.opacity: a line one pixel wide at any distance
      }
    }
    if (Snow > 0.001) {
      float drift = clamp(dot(Wind, tang) * DriftPerMs * 100.0, -DriftMax, DriftMax) * Time;
      float2 uv = float2(u0 - drift + (float)i * 53.0, p.z + SnowSpeed * Time + (float)i * 71.0);
      float2 cell = float2(30.0, 30.0);
      float2 c = floor(uv / cell);
      float h = frac(sin(dot(c, float2(39.346, 11.135)) + (float)i * 2.7) * 43758.5453);
      float h2 = frac(h * 57.31 + 0.17), h3 = frac(h * 13.73 + 0.71);
      if (h < Snow * SNOW_CUBIC * shell * cell.x * cell.y) {
        float2 centre = (c + float2(0.2 + 0.6 * h2, 0.2 + 0.6 * h3)) * cell;
        centre.x += sin(Time * (0.8 + h) + h * 6.283) * Sway;
        float r = max(Size * 0.5, px * 0.7);
        float dd = length(uv - centre);
        a = max(a, saturate(1.0 - dd / r) * 0.9);
      }
    }
  }
  float level = Rain >= Snow ? Light : Light * 1.4;
  col = lerp(col, float3(level, level, level * 1.03), saturate(a));
}
return float4(col, 1.0);
"""


SKY_CLOUD_PARAMETERS = ("CloudOffsetX", "CloudOffsetY", "SkyThreshold", "Overcast")


def precip_code(spec):
    rain, snow = spec["sky"]["rain"], spec["sky"]["snow"]
    air = math.pi * (rain["radius"] * 100) ** 2 * rain["height"] * 100  # cm3; the flakes fall in the same cylinder
    code = PRECIP_HLSL.strip().replace("RAIN_CUBIC", f"{rain['drops'] / air:.5e}").replace("SNOW_CUBIC", f"{snow['flakes'] / air:.5e}")
    return sky_clouds.shader(spec["sky"]["clouds"]) + code


def precip_matches(spec):
    mat = ASSETS.load_asset(PRECIP)
    if collection_ids.unresolved(mat):  # #2408: a weather parameter whose GUID the collection no longer has
        return False
    node = MEL.get_material_property_input_node(mat, u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not isinstance(node, u.MaterialExpressionCustom) or node.get_editor_property("code") != precip_code(spec):
        return False
    params = {str(source.get_editor_property("parameter_name"))
              for source in MEL.get_inputs_for_material_expression(mat, node)
              if isinstance(source, u.MaterialExpressionCollectionParameter)}
    return all(name in params for name in SKY_CLOUD_PARAMETERS)


def build_precip_material(spec, mpc):
    if ASSETS.does_asset_exist(PRECIP):
        mat = ASSETS.load_asset(PRECIP)
        collection_ids.clear_graph(mat)  # #2408: no orphaned collection expression survives a rebuild
    else:
        mat = create(PRECIP, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_POST_PROCESS)
    mat.set_editor_property("blendable_location", u.BlendableLocation.BL_SCENE_COLOR_BEFORE_DOF)
    custom = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -400, 0)
    names = ["Scene", "WPos", "Cam", "N", "Time", "Light", "Rain", "Snow", "Wet", "Wind", "Soffit", "Radius", "Height",
             "Speed", "Length", "SlantPerMs", "SlantMax", "SnowSpeed", "Sway", "Size", "DriftPerMs", "DriftMax",
             "B0n", "B0x", "B1n", "B1x", "B2n", "B2x", "B3n", "B3x",
             "EAI", "SunDir", "MoonDir", "MoonPh", "Night", "CloudCover", "MoonRadius", "Earthshine", "Flash", *SKY_CLOUD_PARAMETERS]
    inputs = []
    for name in names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", name)
        inputs.append(ci)
    custom.set_editor_property("inputs", inputs)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("description", "LundenPrecipitation")
    custom.set_editor_property("code", precip_code(spec))
    y = [0]

    def expr(cls, **props):
        e = MEL.create_material_expression(mat, cls, -900, y[0])
        y[0] += 60
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def wire(src, name, output=""):
        if not MEL.connect_material_expressions(src, output, custom, name):
            raise RuntimeError("Could not connect the precipitation input " + name)

    def param(name):
        return expr(u.MaterialExpressionCollectionParameter, collection=mpc, parameter_name=name)

    wire(expr(u.MaterialExpressionSceneTexture, scene_texture_id=u.SceneTextureId.PPI_POST_PROCESS_INPUT0), "Scene", "Color")
    wire(expr(u.MaterialExpressionWorldPosition), "WPos")
    wire(expr(u.MaterialExpressionCameraPositionWS), "Cam")
    wire(expr(u.MaterialExpressionSceneTexture, scene_texture_id=u.SceneTextureId.PPI_WORLD_NORMAL), "N", "Color")
    wire(expr(u.MaterialExpressionTime), "Time")
    light = expr(u.MaterialExpressionMultiply)
    MEL.connect_material_expressions(param("Streak"), "", light, "A")
    MEL.connect_material_expressions(expr(u.MaterialExpressionEyeAdaptationInverse), "", light, "B")
    wire(light, "Light")
    for name, source in (("Rain", "Rain"), ("Snow", "Snow"), ("Flash", "Flash"), ("Wet", "Wet"), ("Soffit", "Soffit"), ("Radius", "RainRadius"),
                         ("Height", "RainHeight"), ("Speed", "RainSpeed"), ("Length", "RainLength"), ("SlantPerMs", "SlantPerMs"),
                         ("SlantMax", "SlantMax"), ("SnowSpeed", "SnowSpeed"), ("Sway", "SnowSway"), ("Size", "SnowSize"),
                         ("DriftPerMs", "DriftPerMs"), ("DriftMax", "DriftMax")):
        wire(param(source), name)
    wind = expr(u.MaterialExpressionAppendVector)
    MEL.connect_material_expressions(param("WindX"), "", wind, "A")
    MEL.connect_material_expressions(param("WindY"), "", wind, "B")
    wire(wind, "Wind")
    for i in range(4):
        for suffix, short in (("Min", "n"), ("Max", "x")):
            wire(param(f"Box{i}{suffix}"), f"B{i}{short}")
    wire(expr(u.MaterialExpressionEyeAdaptationInverse), "EAI")
    for name in ("SunDir", "MoonDir", "MoonPh", "Night", "CloudCover", "MoonRadius", "Earthshine", *SKY_CLOUD_PARAMETERS):
        wire(param(name), name)
    MEL.connect_material_property(custom, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(mat)
    return mat


def build_clouds(mpc):
    """M_LundenClouds: a copy of Epic's simple volumetric cloud material whose global coverage (a scalar parameter, -0.2 by
    default) is the weather collection's CloudCoverage, which UpdateSky sets from the web's cloud rule. A copy, because the
    sky's cloud cover must follow the weather at run time without a dynamic material instance (captures and tests call
    UpdateSky in an editor world, where BeginPlay never ran)."""
    if ASSETS.does_asset_exist(CLOUDS):
        # #2381: keep a copy that already reads CloudCoverage from this collection; an unattended editor refuses to delete
        # and re-create it (a read-only or referenced package), and its graph depends only on Epic's material and the MPC
        kept = ASSETS.load_asset(CLOUDS)
        if clouds_match(kept, mpc):
            u.log("LUNDEN_LIGHTING clouds: kept " + CLOUDS)
            return kept, False
        if not ASSETS.delete_asset(CLOUDS):
            raise RuntimeError(f"Could not replace the stale {CLOUDS} (lock it with git lfs lock)")
    source = u.load_asset(CLOUD_SOURCE)  # (engine content is not in a commandlet's asset registry: copy the loaded object)
    mat = TOOLS.duplicate_asset(CLOUDS.rsplit("/", 1)[1], DIR, source) if source else None
    if not mat:
        raise RuntimeError("Could not copy " + CLOUD_SOURCE)
    exprs = list(MEL.get_material_expressions(mat))
    old = [e for e in exprs if isinstance(e, u.MaterialExpressionScalarParameter)
           and str(e.get_editor_property("parameter_name")) == "Cloud_GlobalCoverage"]
    if len(old) != 1:
        raise RuntimeError(f"{CLOUD_SOURCE}: expected one Cloud_GlobalCoverage parameter, found {len(old)}")
    x, y = MEL.get_material_expression_node_position(old[0])
    new = MEL.create_material_expression(mat, u.MaterialExpressionCollectionParameter, x, y + 80)
    new.set_editor_property("collection", mpc)
    new.set_editor_property("parameter_name", "CloudCoverage")
    moved = 0
    for e in exprs:
        if e == old[0]:
            continue
        for name, src in zip(MEL.get_material_expression_input_names(e), MEL.get_inputs_for_material_expression(mat, e)):
            if src == old[0]:
                if not MEL.connect_material_expressions(new, "", e, str(name)):
                    raise RuntimeError(f"Could not rewire {e.get_name()}.{name} to CloudCoverage")
                moved += 1
    if not moved:
        raise RuntimeError("Cloud_GlobalCoverage feeds nothing in " + CLOUD_SOURCE)
    MEL.delete_material_expression(mat, old[0])
    MEL.recompile_material(mat)
    u.log(f"LUNDEN_LIGHTING clouds: Cloud_GlobalCoverage -> MPC CloudCoverage on {moved} input(s)")
    return mat, True


def clouds_match(mat, mpc):
    """M_LundenClouds as build_clouds leaves it: no Cloud_GlobalCoverage scalar, and a CloudCoverage collection parameter
    of this MPC that feeds at least one input."""
    if not isinstance(mat, u.Material) or collection_ids.unresolved(mat):  # #2408
        return False
    exprs = list(MEL.get_material_expressions(mat))
    if any(isinstance(e, u.MaterialExpressionScalarParameter) and str(e.get_editor_property("parameter_name")) == "Cloud_GlobalCoverage"
           for e in exprs):
        return False
    coverage = [e for e in exprs if isinstance(e, u.MaterialExpressionCollectionParameter)
                and str(e.get_editor_property("parameter_name")) == "CloudCoverage"
                and e.get_editor_property("collection") and e.get_editor_property("collection").get_path_name() == mpc.get_path_name()]
    return any(src in coverage for e in exprs for src in MEL.get_inputs_for_material_expression(mat, e))


def hemi_night(spec):
    """The hemisphere light's luminance at night ÷ by day, averaged over its sky and ground colours (see HEMI_NIGHT_SKY)."""
    light = spec["sky"]["light"]
    lum = lambda c: sum(w * (((v / 255 + 0.055) / 1.055) ** 2.4 if v / 255 > 0.04045 else v / 255 / 12.92)
                        for w, v in zip((0.2126, 0.7152, 0.0722), bytes.fromhex(c.lstrip("#"))))
    return (lum(HEMI_NIGHT_SKY) + lum(light["hemiGround"])) / (lum(light["hemiSky"]) + lum(light["hemiGround"]))


def hemisphere_cube(spec):
    """T_LundenHemisphere: a 64 x 32 lat-long HDR, the web's HemisphereLight colours blended by height (three.js mixes
    ground → sky by 0.5 + 0.5 x up), imported as a TextureCube."""
    light = spec["sky"]["light"]
    lin = lambda c: [((v / 255 + 0.055) / 1.055) ** 2.4 if v / 255 > 0.04045 else v / 255 / 12.92 for v in bytes.fromhex(c.lstrip("#"))]
    sky, ground = lin(light["hemiSky"]), lin(light["hemiGround"])
    hdr = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_intermediate_dir())) / "T_LundenHemisphere.hdr"
    with hdr.open("wb") as f:
        f.write(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 32 +X 64\n")
        for row in range(32):
            k = 0.5 + 0.5 * math.cos(math.pi * (row + 0.5) / 32)
            rgb = [g + (s - g) * k for s, g in zip(sky, ground)]
            _, exponent = math.frexp(max(rgb))
            pixel = [int(value * 256 / 2 ** exponent) for value in rgb] + [exponent + 128]
            f.write(bytes((2, 2, 0, 64)))
            for value in pixel:
                f.write(bytes((128 + 64, value)))
    task = u.AssetImportTask()
    task.filename = str(hdr.resolve())
    task.destination_path = DIR
    task.replace_existing = True
    task.automated = True
    task.save = False
    TOOLS.import_asset_tasks([task])
    cube = u.load_asset(AMBIENT_CUBE)
    if not isinstance(cube, u.TextureCube):
        raise RuntimeError("Could not import " + AMBIENT_CUBE + " as a TextureCube")
    return cube


def patio_string_function(bp, mpc):
    """Share one glTF unlit MID across the tagged bulbs. Only the designated lamp writes its fade."""
    if BP.find_graph(bp, "ApplyPatioBulbs"):
        # An earlier build has event nodes calling this function. Clear them before recompiling.
        events = GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        events.remove_nodes(list(events.list_all_nodes()))
        BP.remove_function_graph(bp, "ApplyPatioBulbs")
    pp.variables(bp, {"StringMaterial": BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class())})
    g, _ = pp.function(bp, "ApplyPatioBulbs")
    g.branch(g.pure("Actor:ActorHasTag", Tag="patio:string-driver"))
    needs_material = g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("StringMaterial")))
    existing = g.branch(needs_material)
    found = g.node_of("GameplayStatics:GetAllActorsWithTag", Tag="patio:string-bulb")
    bulbs = pp.out(found, "OutActors")
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=bulbs), B=0))

    def bulb_component(graph, actor):
        return graph.pure("Actor:GetComponentByClass", target=actor, ComponentClass="/Script/Engine.StaticMeshComponent")

    first = bulb_component(g, g.item(bulbs, 0))
    mid = g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=first, ElementIndex=0)
    g.set("StringMaterial", mid)
    actor, _, done = g.loop(bulbs)
    mesh = bulb_component(g, actor)
    g.run("PrimitiveComponent:SetMaterial", target=mesh, ElementIndex=0, Material=g.get("StringMaterial"))
    # Source MeshBasicMaterial toneMapped:false; preserve exact source colour in the tonemapper.
    g.run("PrimitiveComponent:SetCustomDepthStencilWriteMask", target=mesh, WriteMaskBit="ERSM_Default")
    g.run("PrimitiveComponent:SetCustomDepthStencilValue", target=mesh, Value=patio_tone.STENCIL)
    g.run("PrimitiveComponent:SetRenderCustomDepth", target=mesh, bValue=True)
    tail = g.fork(done, 650)
    live = tail.op("Multiply_DoubleDouble", A=tail.get("K"), B=tail.get("Supply"))
    amount = tail.op("Add_DoubleDouble", A=tail.get("BulbIdle"),
                     B=tail.op("Multiply_DoubleDouble", A=tail.get("BulbBoost"), B=live))
    rgb = tail.op("Multiply_VectorFloat", A=tail.get("BulbColour"), B=amount)
    color = tail.pure("KismetMathLibrary:Conv_VectorToLinearColor", InVec=rgb)
    update = tail.run("MaterialInstanceDynamic:SetVectorParameterValue", target=tail.get("StringMaterial"),
                      ParameterName="BaseColorFactor", Value=color)
    pp.link(existing, pp.inp(update, "execute"))
    tail.run("KismetMaterialLibrary:SetVectorParameterValue", Collection=mpc.get_path_name(),
             ParameterName=patio_tone.EXPECTED_PARAMETER, ParameterValue=color)
    BP.compile_blueprint(bp)


def build_lamp(spec, mpc):
    """BP_LundenLamp: IsOn and the events #2285's switches call, plus the web's small-lamp behaviour (src/lights.js
    FloorLamp / Lights.updateAuto, #2307): K is how far on it is (the light's intensity is Candela x K); TurnOn, TurnOff and
    Toggle set it at once. Tick reads the sky's DuskLight from MPC_LundenWeather (-1 until the sky has run) and keeps Dusk
    (-1 unknown, 0 light, 1 dark) with the web's hysteresis: dark below DuskOn, light again above DuskOff, the first
    reading split at their middle. Only a change of Dusk switches a lamp with Auto, so one switched by hand stays until
    the next dusk or dawn; the first reading sets it at once, later ones fade over DuskFade seconds."""
    bp = load_or_create_blueprint(LAMP, u.Actor)
    comps = components(bp, {"Light": u.PointLightComponent})
    light = comps["Light"]
    light.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
    light.set_editor_property("attenuation_radius", 100.0 * LAMP_RANGE)
    light.set_editor_property("cast_shadows", False)  # one shadow-casting light (the sun/moon), as the web
    # #2381: full light where light functions are switched off (stair masks). On the template: an instance override did
    # not survive the level's save and reload, and set_light_function_disabled_brightness does nothing in the editor
    light.set_editor_property("disabled_brightness", 1.0)
    sky = spec["sky"]["light"]
    variables(bp, {"IsOn": ("bool", False), "Auto": ("bool", False), "Candela": ("real", 0.0), "K": ("real", 0.0),
                   "Dusk": ("real", -1.0), "DuskOn": ("real", sky["duskOn"]), "DuskOff": ("real", sky["duskOff"]),
                   "DuskFade": ("real", sky["duskFade"]), "PatioDusk": ("bool", False), "Supply": ("real", 1.0),
                   "LampColour": ("vector", u.Vector(1, 1, 1)),
                   "BulbIdle": ("real", 0.0),
                   "BulbBoost": ("real", 0.0), "BulbColour": ("vector", u.Vector(0, 0, 0))})
    patio_string_function(bp, mpc)
    lamp_emissive.build(bp)
    parasol_control.build(bp, spec["parasols"], mpc, LAMP)
    G = Graph(bp)

    def show(chain):
        """K at once from IsOn, then the light's intensity and visibility."""
        env = Expr(G, {"IsOn": (G.get("IsOn"), "IsOn")})
        k = G.place(G.g.add_set_member_variable_node("K"))
        env.feed(k, "K", env.run("k = select(IsOn, 1, 0)")["k"])
        chain.then(k)
        apply_k(chain)

    def apply_k(chain):
        env = Expr(G, {n: (G.get(n), n) for n in ("K", "Candela", "Supply")})
        power = G.call("LightComponent:SetIntensity")
        connect(G.get("Light"), "Light", power, "self")
        env.feed(power, "NewIntensity", env.run("c = Candela * K * Supply")["c"])
        chain.then(power)
        # #2384: component-only colour was lost on later reconstruction/reload.
        # Keep the exported linear colour on the actor and reapply on the same
        # TurnOn/TurnOff/BeginPlay/Tick path that already restores intensity.
        rgb = G.call("KismetMathLibrary:Conv_VectorToLinearColor")
        connect(G.get("LampColour"), "LampColour", rgb, "InVec")
        colour = G.call("LightComponent:SetLightColor", bSRGB=True)
        connect(G.get("Light"), "Light", colour, "self")
        connect(rgb, "ReturnValue", colour, "NewLightColor")
        chain.then(colour)
        vis = G.call("SceneComponent:SetVisibility")
        connect(G.get("Light"), "Light", vis, "self")
        env.feed(vis, "bNewVisibility", env.run("v = K * Supply > 0.0001")["v"])
        chain.then(vis)
        chain.then(G.call(LAMP + ".BP_LundenLamp_C:ApplyPatioBulbs"))
        chain.then(G.call(LAMP + ".BP_LundenLamp_C:" + lamp_emissive.APPLY))

    for name, value in (("TurnOn", True), ("TurnOff", False), ("Toggle", None)):
        start = G.custom(name)
        chain = Chain(start)
        setter = G.place(G.g.add_set_member_variable_node("IsOn"))
        if value is None:
            flip = G.call("KismetMathLibrary:Not_PreBool")
            connect(G.get("IsOn"), "IsOn", flip, "A")
            connect(flip, "ReturnValue", setter, "IsOn")
        else:
            constant(setter, "IsOn", "true" if value else "false")
        chain.then(setter)
        show(chain)
    show(Chain(G.event("BeginPlay", "ReceiveBeginPlay")))

    # Tick: the dusk (Lights.updateAuto), then the fade (FloorLamp.update)
    tick = G.event("Tick", "ReceiveTick")
    # The patio reads raw daylight. The other automatic lamps also respond to cloud cover.
    source = G.call("KismetMathLibrary:SelectName", A="Daylight", B="DuskLight")
    connect(G.get("PatioDusk"), "PatioDusk", source, "bPickA")
    daylight = G.call("KismetMaterialLibrary:GetScalarParameterValue")
    connect(source, "ReturnValue", daylight, "ParameterName")
    constant(daylight, "Collection", mpc.get_path_name())
    env = {n: (G.get(n), n) for n in ("Dusk", "DuskOn", "DuskOff", "K", "IsOn", "DuskFade", "PatioDusk")}
    env.update({"day": (daylight, "ReturnValue"), "dt": (tick, "DeltaSeconds")})
    E = Expr(G, env)
    v = E.run("""
stillDark = select(PatioDusk, select(day <= DuskOff, 1, 0), select(day < DuskOff, 1, 0))
d = select(Dusk >= 0, select(Dusk > 0.5, stillDark, select(day < DuskOn, 1, 0)), select(day < (DuskOn + DuskOff) / 2, 1, 0))
valid = day >= 0
changed = (d - Dusk) * (d - Dusk) > 0.25
first = Dusk < 0
""")
    fade = E.run("""
kNew = select(IsOn, min(1, K + dt / DuskFade), max(0, K - dt / DuskFade))
moving = (kNew - K) * (kNew - K) > 0.0000000001
""")
    b_valid, b_changed, b_auto, b_first, b_moving = (G.place(G.g.add_branch_node()) for _ in range(5))
    for branch, cond in ((b_valid, v["valid"]), (b_changed, v["changed"]), (b_first, v["first"]), (b_moving, fade["moving"])):
        E.feed(branch, "Condition", cond)
    connect(G.get("Auto"), "Auto", b_auto, "Condition")
    previous = tick
    if spec["parasols"]:
        parasol = G.call(LAMP + ".BP_LundenLamp_C:UpdatePatioParasol")
        connect(tick, "DeltaSeconds", parasol, "Elapsed")
        connect(tick, "then", parasol, "execute")
        previous = parasol
    # Geometry can stream in after the lighting BeginPlay. Retry unresolved exact shade nodes
    # even while K is stationary; already-bound slots reuse their original MID.
    shade_tick = G.call(LAMP + ".BP_LundenLamp_C:" + lamp_emissive.APPLY)
    connect(previous, "then", shade_tick, "execute")
    previous = shade_tick
    grid = G.call("KismetMaterialLibrary:GetScalarParameterValue", ParameterName="PowerAvailable")
    constant(grid, "Collection", mpc.get_path_name())
    connect(previous, "then", grid, "execute")
    supply = Expr(G, {"grid": (grid, "ReturnValue"), "previous": (G.get("Supply"), "Supply")})
    changed = G.place(G.g.add_branch_node())
    supply.feed(changed, "Condition", supply.run("changed = (grid - previous) * (grid - previous) > 0.00000001")["changed"])
    connect(grid, "then", changed, "execute")
    connect(changed, "else", daylight, "execute")
    store = G.place(G.g.add_set_member_variable_node("Supply"))
    connect(grid, "ReturnValue", store, "Supply")
    connect(changed, "then", store, "execute")
    refreshed = Chain(store)
    apply_k(refreshed)
    connect(refreshed.node, refreshed.pin, daylight, "execute")
    connect(daylight, "then", b_valid, "execute")
    connect(b_valid, "then", b_changed, "execute")
    connect(b_changed, "then", b_auto, "execute")
    # Auto: on with the dark; the first reading also sets K at once (web: `f.set(dark)`), later ones fade (`f.room.on = dark`)
    on = G.place(G.g.add_set_member_variable_node("IsOn"))
    E.feed(on, "IsOn", E.run("dk = d > 0.5")["dk"])
    connect(b_auto, "then", on, "execute")
    connect(on, "then", b_first, "execute")
    at_once = G.place(G.g.add_set_member_variable_node("K"))
    E.feed(at_once, "K", v["d"])
    connect(b_first, "then", at_once, "execute")
    record = G.place(G.g.add_set_member_variable_node("Dusk"))  # after the lamp: `d` and `first` read the old Dusk
    E.feed(record, "Dusk", v["d"])
    for src, pin in ((b_auto, "else"), (b_first, "else"), (at_once, "then")):
        connect(src, pin, record, "execute")
    shown = Chain(record)  # the light follows a K set at once
    apply_k(shown)
    for src, pin in ((b_valid, "else"), (b_changed, "else"), (shown.node, shown.pin)):
        connect(src, pin, b_moving, "execute")
    step = G.place(G.g.add_set_member_variable_node("K"))
    E.feed(step, "K", fade["kNew"])
    connect(b_moving, "then", step, "execute")
    apply_k(Chain(step))
    pp.compiled(bp)  # inspect both the event graph and the bulb material function
    return bp


def mist_camera_height(bp):
    name = "MistCameraHeight"
    if name in {str(n) for n in BP.list_graph_names(bp)}:
        BP.remove_function_graph(bp, name)
    graph, _ = pp.function(bp, name, outputs=[("HeightCm", pp.REAL)])
    # Before a view exists, and in clear weather, use the ordinary ground-level fog.
    dry = graph.branch(graph.op("Greater_DoubleDouble", A=graph.get("Mist"), B=0.0))
    graph.fork(dry, 600).ret(HeightCm=0.0)
    camera = graph.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    missing = graph.branch(graph.pure("KismetSystemLibrary:IsValid", Object=camera))
    graph.fork(missing, 1000).ret(HeightCm=0.0)
    eye = graph.pure("PlayerCameraManager:GetCameraLocation", target=camera)
    graph.ret(HeightCm=pp.out(graph.node_of("KismetMathLibrary:BreakVector", InVec=eye), "Z"))


def build_sky(spec, mpc, precip, clouds, tonemap, window_material):
    bp = load_or_create_blueprint(SKY, u.Actor)
    comps = components(bp, {"Sun": u.DirectionalLightComponent, "SunAtmosphere": u.DirectionalLightComponent,
                            "Moon": u.DirectionalLightComponent, "Fill": u.DirectionalLightComponent,
                            "Atmosphere": u.SkyAtmosphereComponent, "SkyLight": u.SkyLightComponent,
                            "Fog": u.ExponentialHeightFogComponent, "Clouds": u.VolumetricCloudComponent,
                            "Weather": u.PostProcessComponent, "Ambient": u.PostProcessComponent, "Exposure": u.PostProcessComponent})
    for name, priority in FORWARD_DAY_PRIORITY.items():
        comps[name].set_editor_property("forward_shading_priority", priority)
    for name in ("Sun", "SunAtmosphere", "Moon"):
        c = comps[name]
        c.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        c.set_editor_property("atmosphere_sun_light", name != "Sun")
        c.set_editor_property("atmosphere_sun_light_index", 1 if name == "Moon" else 0)
        c.set_editor_property("cast_shadows", name != "SunAtmosphere")
    # #2398: the web already supplies the surface Sun tint. Its direct light
    # bypasses atmosphere transmission; the original atmosphere/fog illumination
    # remains on a separate visual component with no surface/GI/reflection/shadow contribution.
    # Volumetric fog uses the selected physical forward light, so retain the original
    # Sun scattering/shadow role; the visual proxy only supplies sky and ordinary height fog.
    comps["Sun"].set_editor_property("volumetric_scattering_intensity", 1.0)
    comps["Sun"].set_editor_property("specular_scale", SUN_SPECULAR_SCALE)
    comps["Sun"].set_editor_property("light_source_angle", SUN_SOURCE_ANGLE)
    atmosphere_sun = comps["SunAtmosphere"]
    for prop, value in (("affects_world", True), ("diffuse_scale", 0.0), ("specular_scale", 0.0),
                        ("affect_translucent_lighting", False), ("affect_global_illumination", False),
                        ("affect_reflection", False), ("indirect_lighting_intensity", 0.0),
                        ("volumetric_scattering_intensity", 0.0), ("cast_volumetric_shadow", False),
                        ("cast_shadows_on_clouds", False), ("cast_shadows_on_atmosphere", False),
                        ("cast_cloud_shadows", False)):
        atmosphere_sun.set_editor_property(prop, value)
    fill = comps["Fill"]
    # web direction (x east, y up, z south) -> Unreal (x, z, y); the light travels from the fill position to the origin
    fx, fy, fz = spec["fill"]["direction"]
    for prop, value in (("mobility", u.ComponentMobility.MOVABLE), ("cast_shadows", False), ("atmosphere_sun_light", False),
                        ("diffuse_scale", 0.0), ("specular_scale", FILL_SPECULAR_SCALE), ("affect_global_illumination", False),
                        ("indirect_lighting_intensity", 0.0), ("volumetric_scattering_intensity", 0.0),
                        ("cast_volumetric_shadow", False), ("intensity", 0.0),
                        ("relative_rotation", u.MathLibrary.make_rot_from_x(u.Vector(-fx, -fz, -fy)))):
        fill.set_editor_property(prop, value)
    fill.set_editor_property("light_color", u.LinearColor(*spec["fill"]["color"], 1.0).to_color(True))
    atmosphere_sun.set_editor_property("lighting_channels", u.LightingChannels(channel0=False, channel1=False, channel2=False))
    moon_colour = u.LinearColor(*spec["windowDaylight"]["runtimeColors"]["moon"], 1.0)
    comps["Moon"].set_editor_property("light_color", moon_colour.to_color(True))
    # the moon's disc is the post process's (with its phase, #2307), not the atmosphere's round light disk
    comps["Moon"].set_editor_property("atmosphere_sun_disk_color_scale", u.LinearColor(0, 0, 0, 1))
    sky = comps["SkyLight"]
    sky.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    sky.set_editor_property("real_time_capture", False)
    sky.set_editor_property("intensity", 0.0)
    fog = comps["Fog"]
    fog.set_editor_property("fog_density", FOG["clear"])
    comps["Clouds"].set_editor_property("material", clouds)
    weather = comps["Weather"]
    weather.set_editor_property("unbound", True)
    pp = weather.get_editor_property("settings")
    # #2396: the rain/snow/sky pass (before the tonemapper) and the web's tone mapping (in place of Unreal's)
    pp.set_editor_property("weighted_blendables", u.WeightedBlendables(array=[u.WeightedBlendable(weight=1.0, object=window_material),
                                                                              u.WeightedBlendable(weight=1.0, object=precip),
                                                                              u.WeightedBlendable(weight=1.0, object=tonemap)]))
    for key, value in (("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL), ("auto_exposure_apply_physical_camera_exposure", False),
                       ("auto_exposure_bias", EXPOSURE_BIAS)):
        pp.set_editor_property("override_" + key, True)
        pp.set_editor_property(key, value)
    for key in ("auto_exposure_min_brightness", "auto_exposure_max_brightness"):  # (#2283's histogram range, unused now)
        pp.set_editor_property("override_" + key, False)
    for key, mode in (("dynamic_global_illumination_method", u.DynamicGlobalIlluminationMethod.NONE),
                      ("reflection_method", u.ReflectionMethod.NONE)):
        pp.set_editor_property("override_" + key, True)
        pp.set_editor_property(key, mode)
    weather.set_editor_property("settings", pp)
    light = spec["sky"]["light"]
    exposure = comps["Exposure"]  # the web's clear-sky exposure on top, weighted by UpdateSky
    exposure.set_editor_property("unbound", True)
    exposure.set_editor_property("priority", 1.0)
    pp = exposure.get_editor_property("settings")
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", EXPOSURE_BIAS + math.log2(light["exposureClear"] / light["exposureOvercast"]))
    exposure.set_editor_property("settings", pp)
    ambient = comps["Ambient"]
    ambient.set_editor_property("unbound", True)
    pp = ambient.get_editor_property("settings")
    # Clear the legacy cubemap on warm Blueprints. Weather supplies the diffuse pass.
    pp.set_editor_property("ambient_cubemap", None)
    pp.set_editor_property("override_ambient_cubemap_intensity", False)
    ambient.set_editor_property("settings", pp)
    ambient.set_editor_property("blend_weight", 0.0)

    sky_data, light = spec["sky"], spec["sky"]["light"]
    clouds = sky_data["clouds"]
    wx, wy = clouds.get("wind", (1, 0))  # older exports have no independently moving sky field
    length = math.hypot(wx, wy)
    variables(bp, {
        "CloudOffsetX": ("real", 0), "CloudOffsetY": ("real", 0),
        "CloudDirectionX": ("real", wx / length), "CloudDirectionY": ("real", wy / length),
        "Latitude": ("real", sky_data["lat"]), "Longitude": ("real", sky_data["lon"]), "PlanNorth": ("real", sky_data["planNorthDeg"]),
        "UseClock": ("bool", True), "TimeScale": ("real", 1.0),
        "Year": ("int", 2026), "Month": ("int", 6), "Day": ("int", 21), "Hour": ("real", 14.0),
        "Hail": ("bool", False), "Storm": ("bool", False),
        "FlashT": ("real", 9.0), "FlashK": ("real", 0.0), "Flash": ("real", 0.0),
        "Rain": ("real", 0.0), "Snow": ("real", 0.0), "Wet": ("real", 0.0), "Pool": ("real", 0.0), "Ripple": ("real", 0.0), "Temperature": ("real", 10.0), "WindSpeed": ("real", 0.0), "WindFromDeg": ("real", 245.0),
        # #2800: the catch-up after a clock jump (wet_ground.clock_functions): the last step's game hours (none yet: a spin-up),
        # this call's, the ticks waited for the real weather's history and the history's first hour (-1 none, -2 no real history)
        "WetT": ("real", -1e9), "WetNow": ("real", 0.0), "WetWait": ("int", 0), "HistWant": ("int", -1), "HistBase": ("int", -1),
        "WeatherOvercast": ("real", -1.0),
        "SunLux": ("real", spec["sunLux"]), "SunOvercast": ("real", light["sunOvercast"]), "SunClear": ("real", light["sunClear"]),
        "Moonlight": ("real", light["moonlight"]), "MoonFloor": ("real", light["moonFloor"]), "MoonExp": ("real", light["moonExp"]),
        "SunCut": ("real", light["sunCut"]), "FogClear": ("real", FOG["clear"]), "FogOvercast": ("real", FOG["overcast"]),
        "FogGrey": ("real", FOG_GREY), "Mist": ("real", 0.0), "MistFog": ("real", MIST["fog"]), "MistTint": ("real", MIST["tint"]),
        "HemiShare": ("real", HEMI_SHARE), "SkyLuminance": ("real", SKY_LUMINANCE), "SkyOvercast": ("real", SKY_OVERCAST),
        "HemiOvercast": ("real", light["hemiOvercast"]), "HemiClear": ("real", light["hemiClear"] * CLEAR_FILL), "HemiNight": ("real", hemi_night(spec)),
        "AmbientOvercast": ("real", light["ambientOvercast"]), "AmbientClear": ("real", light["ambientClear"] * CLEAR_FILL),
        "NightAmbient": ("real", light["nightAmbient"]),
        "FillOvercast": ("real", spec["fill"]["overcast"]), "FillClear": ("real", spec["fill"]["clear"]),
        "SunDirection": ("vector", None), "MoonDirection": ("vector", None),
        "SunElevation": ("real", 0.0), "MoonIllumination": ("real", 0.0), "Daylight": ("real", 0.0),
        "CloudCover": ("real", 0.0), "DuskLight": ("real", 0.0),
    })
    G = Graph(bp)
    garage = spec.get("garageExposure")
    mist_camera_height(bp)
    garage_camera_exposure.rebuild(bp, garage)
    wet_ground.step_function(bp)  # #2611: StepWet, called from Tick below
    wet_ground.ripple_function(bp)  # #2799: StepRipple, called from Tick below
    wet_ground.clock_functions(bp)  # #2800: WetClock (StepWet or the catch-up after a clock jump), called from Tick below
    G = Graph(bp)

    # UpdateSky: the web's sun and moon for Year/Month/Day/Hour, then lights, fog and the weather collection
    start = G.custom("UpdateSky")
    chain = Chain(start)
    getters = {n: (G.get(n), n) for n in ("Hour", "Month", "Latitude", "Longitude", "PlanNorth", "Rain", "Snow", "Wet", "Pool", "Ripple", "WindSpeed", "WeatherOvercast",
                                          "WindFromDeg", "SunLux", "SunOvercast", "SunClear", "Moonlight", "MoonFloor",
                                          "MoonExp", "SunCut", "FogClear", "FogOvercast", "FogGrey", "Mist", "MistFog", "MistTint", "AmbientOvercast", "AmbientClear", "NightAmbient",
                                          "HemiShare", "SkyLuminance", "SkyOvercast", "HemiOvercast", "HemiClear", "HemiNight",
                                          "FillOvercast", "FillClear")}
    date = G.call("KismetMathLibrary:MakeDateTime", Hour=0, Minute=0, Second=0, Millisecond=0)
    for n in ("Year", "Month", "Day"):
        connect(G.get(n), n, date, n)
    doy_int = G.call("KismetMathLibrary:GetDayOfYear")
    connect(date, "ReturnValue", doy_int, "A")
    doy = G.call("KismetMathLibrary:Conv_IntToDouble")
    connect(doy_int, "ReturnValue", doy, "InInt")
    j2000 = G.call("KismetMathLibrary:MakeDateTime", Year=2000, Month=1, Day=1, Hour=12, Minute=0, Second=0, Millisecond=0)
    span = G.call("KismetMathLibrary:Subtract_DateTimeDateTime")
    connect(date, "ReturnValue", span, "A")
    connect(j2000, "ReturnValue", span, "B")
    days = G.call("KismetMathLibrary:GetTotalDays")
    connect(span, "ReturnValue", days, "A")
    room_dim = G.call("KismetMaterialLibrary:GetScalarParameterValue")  # #2751, written by BP_LundenBlindLight
    constant(room_dim, "Collection", mpc.get_path_name())
    constant(room_dim, "ParameterName", "RoomDim")
    chain.then(room_dim)  # an impure call: it must run in UpdateSky's chain before its value is read
    view = G.call(bp.generated_class().get_path_name() + ":MistCameraHeight")
    chain.then(view)
    E = Expr(G, {**getters, "CameraZ": (view, "HeightCm"), "MistNearCm": MIST["nearCm"],
                 "CloudTopCm": MIST["cloudTopCm"], "CloudFadeCm": MIST["cloudFadeCm"], "doy": (doy, "ReturnValue"), "days": (days, "ReturnValue"), "SnowOvercast": SNOW_OVERCAST,
                 "RoomDim": (room_dim, "ReturnValue"),
                 "ClearThr": float(clouds["clearThr"]), "ThrA": float(clouds["thr"][0]), "ThrB": float(clouds["thr"][1]),
                 "Ramp": float(clouds["ramp"]), "CloudLo": float(CLOUD_RANGE[0]), "CloudHi": float(CLOUD_RANGE[1]),
                 "ExpRatio": float(light["exposureClear"] / light["exposureOvercast"]),
                 "CameraUnder": (G.get(garage_camera_exposure.UNDER), garage_camera_exposure.UNDER) if garage is not None else 0.0,
                 "RawHemiClear": float(light["hemiClear"]), "RawHemiOvercast": float(light["hemiOvercast"]),
                 "FlashT": (G.get("FlashT"), "FlashT"), "FlashK": (G.get("FlashK"), "FlashK"),
                 "FlashLight": float(spec["flashLight"])})
    E.run(SUN)
    E.run(SKYDIR.format(p="sun", dec="dec", ha="ha"))
    E.run(MOON)
    E.run(SKYDIR.format(p="moon", dec="mdec", ha="mha"))
    E.run(FLASH)
    E.run(LIGHT)
    env = E.run(EXTRA)
    # #2398: the same linear source colours and sun-height blend as daycycle.js.
    # This is the Sun component only; its intensity is zero on the moon branch.
    colours = spec["windowDaylight"]["runtimeColors"]
    for i, channel in enumerate("RGB"):
        E.env["SunLow" + channel] = float(colours["sunLow"][i])
        E.env["SunHigh" + channel] = float(colours["sunHigh"][i])
    E.run("sunColourBlend = smooth(0.05, 0.4, sunsinEl)")
    for channel in "RGB":
        E.run(f"sunColour{channel} = SunLow{channel} + (SunHigh{channel} - SunLow{channel}) * sunColourBlend")

    def vector(prefix):
        node = G.call("KismetMathLibrary:MakeVector")
        for axis, key in (("X", prefix + "X"), ("Y", prefix + "Y"), ("Z", prefix + "sinEl")):
            E.feed(node, axis, env[key])
        return node

    sun_vec, moon_vec = vector("sun"), vector("moon")
    for name, node, pin in (("SunDirection", sun_vec, "ReturnValue"), ("MoonDirection", moon_vec, "ReturnValue")):
        s = G.place(G.g.add_set_member_variable_node(name))
        connect(node, pin, s, name)
        chain.then(s)
    elevation = E.k("DegAsin", A=env["sunsinEl"])
    for name, value in (("SunElevation", (elevation, "ReturnValue")), ("MoonIllumination", env["illum"]), ("Daylight", env["day"])):
        s = G.place(G.g.add_set_member_variable_node(name))
        E.feed(s, name, value)
        chain.then(s)
    for comp, vec, lux in (("Sun", sun_vec, env["sunOut"]), ("SunAtmosphere", sun_vec, env["sunOut"]),
                           ("Moon", moon_vec, env["moonOut"])):
        neg = G.call("KismetMathLibrary:NegateVector")
        connect(vec, "ReturnValue", neg, "A")
        rot = G.call("KismetMathLibrary:MakeRotFromX")
        connect(neg, "ReturnValue", rot, "X")
        turn = G.call("SceneComponent:K2_SetWorldRotation")
        connect(G.get(comp), comp, turn, "self")
        connect(rot, "ReturnValue", turn, "NewRotation")
        chain.then(turn)
        power = G.call("LightComponent:SetIntensity")
        connect(G.get(comp), comp, power, "self")
        E.feed(power, "NewIntensity", lux)
        chain.then(power)
    for name, other in (("Sun", "Moon"), ("Moon", "Sun")):
        priority = G.call("KismetMathLibrary:SelectInt", A=FORWARD_DAY_PRIORITY[other], B=FORWARD_DAY_PRIORITY[name])
        E.feed(priority, "bPickA", env["useMoon"])
        apply_priority = G.call("DirectionalLightComponent:SetForwardShadingPriority")
        connect(G.get(name), name, apply_priority, "self")
        connect(priority, "ReturnValue", apply_priority, "NewValue")
        chain.then(apply_priority)
    fill_power = G.call("LightComponent:SetIntensity")
    connect(G.get("Fill"), "Fill", fill_power, "self")
    E.feed(fill_power, "NewIntensity", env["fillLux"])
    chain.then(fill_power)
    sun_colour = G.call("KismetMathLibrary:MakeColor", A=1.0)
    for channel in "RGB":
        E.feed(sun_colour, channel, env["sunColour" + channel])
    for comp in ("Sun", "SunAtmosphere"):
        tint = G.call("LightComponent:SetLightColor", bSRGB=True)
        connect(G.get(comp), comp, tint, "self")
        connect(sun_colour, "ReturnValue", tint, "NewLightColor")
        chain.then(tint)
    expo = G.place(G.g.add_set_member_variable_node("BlendWeight", "/Script/Engine.PostProcessComponent"))
    connect(G.get("Exposure"), "Exposure", expo, "self")
    E.feed(expo, "BlendWeight", env["expoW"])
    chain.then(expo)
    lum = G.call("KismetMathLibrary:MakeColor", A=1.0)
    for ch in "RGB":
        E.feed(lum, ch, env["skyLum"])
    sky_lum = G.call("SkyAtmosphereComponent:SetSkyLuminanceFactor")
    connect(G.get("Atmosphere"), "Atmosphere", sky_lum, "self")
    connect(lum, "ReturnValue", sky_lum, "NewValue")
    chain.then(sky_lum)
    tint = G.call("KismetMathLibrary:MakeColor", A=1.0)
    E.feed(tint, "R", env["grey"])
    E.feed(tint, "G", (E.k("Multiply_DoubleDouble", A=env["grey"], B=1.03), "ReturnValue"))
    E.feed(tint, "B", (E.k("Multiply_DoubleDouble", A=env["grey"], B=1.08), "ReturnValue"))
    inscatter = G.call("ExponentialHeightFogComponent:SetFogInscatteringColor")
    connect(G.get("Fog"), "Fog", inscatter, "self")
    connect(tint, "ReturnValue", inscatter, "Value")
    chain.then(inscatter)
    density = G.call("ExponentialHeightFogComponent:SetFogDensity")
    connect(G.get("Fog"), "Fog", density, "self")
    E.feed(density, "Value", env["fog"])
    chain.then(density)
    fog_start = G.call("ExponentialHeightFogComponent:SetStartDistance")
    connect(G.get("Fog"), "Fog", fog_start, "self")
    E.feed(fog_start, "Value", env["fogStart"])
    chain.then(fog_start)
    for name, value in (("CloudOffsetX", (G.get("CloudOffsetX"), "CloudOffsetX")),
                        ("CloudOffsetY", (G.get("CloudOffsetY"), "CloudOffsetY")),
                        ("Flash", env["flash"]), ("SkyThreshold", env["skyThr"]), ("Overcast", env["ocl"]), ("Rain", env["Rain"]), ("Snow", env["Snow"]), ("Wet", env["Wet"]), ("WetPool", env["Pool"]), ("Ripple", env["Ripple"]), ("WindX", env["windX"]),
                        ("WindY", env["windY"]), ("Streak", env["streak"]), ("DuskLight", env["duskLight"]),
                        ("Daylight", env["day"]), ("Hour", env["Hour"]), ("Month", env["Month"]), ("Night", env["night"]), ("CloudCover", env["cover"]), ("CloudCoverage", env["coverage"]),
                        ("WindowSkyStrength", env["windowSky"]), ("WindowSunStrength", env["windowSun"]), ("WindowAmbientFill", env["fill"])):
        setp = G.call("KismetMaterialLibrary:SetScalarParameterValue", ParameterName=name)
        constant(setp, "Collection", mpc.get_path_name())
        E.feed(setp, "ParameterValue", value)
        chain.then(setp)
    phase = G.call("KismetMathLibrary:MakeVector")
    for axis, key in (("X", "sinE"), ("Y", "negCosE"), ("Z", "illum")):
        E.feed(phase, axis, env[key])
    for name, node in (("SunDir", sun_vec), ("MoonDir", moon_vec), ("MoonPh", phase)):
        colour = G.call("KismetMathLibrary:Conv_VectorToLinearColor")
        connect(node, "ReturnValue", colour, "InVec")
        setv = G.call("KismetMaterialLibrary:SetVectorParameterValue", ParameterName=name)
        constant(setv, "Collection", mpc.get_path_name())
        connect(colour, "ReturnValue", setv, "ParameterValue")
        chain.then(setv)
    for name, key in (("CloudCover", "cover"), ("DuskLight", "duskLight"), ("Flash", "flash")):
        s = G.place(G.g.add_set_member_variable_node(name))
        E.feed(s, name, env[key])
        chain.then(s)
    BP.compile_blueprint(bp)
    update = bp.generated_class().get_path_name() + ":UpdateSky"

    # #2439: explicit sky states, matching the existing manual rain/snow controls.
    # Date-driven real/simulated weather is a separate after-R1 feature (#2331).
    # Storm is rain, hail uses the rain amount for the EXISTING hail audio mix.
    for name, own in (("ToggleRain", "Rain"), ("ToggleSnow", "Snow"),
                      ("ToggleHail", "Hail"), ("ToggleStorm", "Storm")):
        start = G.custom(name)
        c = Chain(start)
        toggle = (E.k("Not_PreBool", A=(G.get(own), own)) if own in ("Hail", "Storm") else
                  E.k("LessEqual_DoubleDouble", A=(G.get(own), own), B=0.001))
        value = (toggle, "ReturnValue")
        # Store the toggle once; later resets must not re-evaluate its getter.
        if own in ("Hail", "Storm"):
            setter = G.place(G.g.add_set_member_variable_node(own))
            E.feed(setter, own, value)
            c.then(setter)
            value = (G.get(own), own)
        for field in ("Hail", "Storm"):
            if field != own:
                setter = G.place(G.g.add_set_member_variable_node(field))
                constant(setter, field, "false")
                c.then(setter)
        rain_on = value if own != "Snow" else False
        snow_on = value if own == "Snow" else False
        for field, enabled in (("Rain", rain_on), ("Snow", snow_on)):
            setter = G.place(G.g.add_set_member_variable_node(field))
            if isinstance(enabled, tuple):
                E.feed(setter, field, (E.k("SelectFloat", A=1.0, B=0.0, bPickA=enabled), "ReturnValue"))
            else:
                constant(setter, field, "0.0")
            c.then(setter)
        c.then(G.call(update))

    # BeginPlay: the PC's local date and time (UseClock), else the instance's Year/Month/Day/Hour (a test override)
    begin = G.event("BeginPlay", "ReceiveBeginPlay")
    branch = G.place(G.g.add_branch_node())
    connect(G.get("UseClock"), "UseClock", branch, "Condition")
    connect(begin, "then", branch, "execute")
    now = G.call("KismetMathLibrary:Now")
    brk = G.call("KismetMathLibrary:BreakDateTime")
    connect(now, "ReturnValue", brk, "InDateTime")
    c = Chain(branch, "then")
    for n in ("Year", "Month", "Day"):
        s = G.place(G.g.add_set_member_variable_node(n))
        connect(brk, n, s, n)
        c.then(s)
    hours = {}
    for n in ("Hour", "Minute", "Second"):
        conv = G.call("KismetMathLibrary:Conv_IntToDouble")
        connect(brk, n, conv, "InInt")
        hours[n] = (conv, "ReturnValue")
    E3 = Expr(G, hours)
    s = G.place(G.g.add_set_member_variable_node("Hour"))
    E3.feed(s, "Hour", E3.run("h = Hour + Minute / 60 + Second / 3600")["h"])
    c.then(s)
    after_clock = G.call(update)
    c.then(after_clock)
    Chain(branch, "else").then(G.call(update))

    # Tick: the clock runs at TimeScale (past midnight to the next date) and the wetness follows the rain
    tick = G.event("Tick", "ReceiveTick")
    env4 = {n: (G.get(n), n) for n in ("Hour", "TimeScale", "Rain", "Snow", "WeatherOvercast", "Daylight")}
    env4["SnowOvercast"] = SNOW_OVERCAST
    env4["dt"] = (tick, "DeltaSeconds")
    env4["FlashT"] = (G.get("FlashT"), "FlashT")
    for key in ("WindSpeed", "WindFromDeg", "PlanNorth", "CloudDirectionX", "CloudDirectionY", "CloudOffsetX", "CloudOffsetY"):
        env4[key] = (G.get(key), key)
    drift_min, drift_max = clouds.get("drift", (0, 0))
    env4.update(DriftMin=float(drift_min), DriftMax=float(drift_max),
                WindScale=float(clouds.get("windScale", 0)), Tile=float(clouds.get("cell", 1) * clouds.get("cells", 1)))
    E4 = Expr(G, env4)
    v = E4.run("""
directionX = select(WindSpeed > 0.001, 0 - sind(WindFromDeg - PlanNorth), CloudDirectionX)
directionY = select(WindSpeed > 0.001, cosd(WindFromDeg - PlanNorth), CloudDirectionY)
speed = clamp(WindSpeed * WindScale, DriftMin, DriftMax)
offsetX = wrap(CloudOffsetX - dt * speed * directionX, 0, Tile)
offsetY = wrap(CloudOffsetY - dt * speed * directionY, 0, Tile)
flashAge = FlashT + dt
h = Hour + dt * TimeScale / 3600
dh = dt * TimeScale / 3600
oc = select(WeatherOvercast >= 0, WeatherOvercast * select(Snow > 0, SnowOvercast, 1), max(Rain, Snow * SnowOvercast))
wetOc = min(select(WeatherOvercast >= 0, WeatherOvercast, max(Rain, Snow)), 1)
""")
    c = Chain(tick)
    if garage is not None:
        advance = G.call(bp.generated_class().get_path_name() + ":" + garage_camera_exposure.ADVANCE)
        connect(tick, "DeltaSeconds", advance, "DeltaSeconds")
        c.then(advance)
    for name, key in (("CloudDirectionX", "directionX"), ("CloudDirectionY", "directionY"),
                      ("CloudOffsetX", "offsetX"), ("CloudOffsetY", "offsetY")):
        setter = G.place(G.g.add_set_member_variable_node(name))
        E4.feed(setter, name, v[key])
        c.then(setter)
    age = G.place(G.g.add_set_member_variable_node("FlashT"))
    E4.feed(age, "FlashT", v["flashAge"])
    c.then(age)
    # #2611: src/wetground.js wetStep on the game clock: rain or hail wets (the sky's Rain carries both), sun and warmth dry.
    # #2800: WetClock is GroundWetness.update: one step of the clock's own difference (also when the shared clock or a test
    # moved it), or the catch-up from the weather history after a jump; the overcast is the weather's own (weather.overcast:
    # the real hour's, else 1 while something falls), not the sky's (× 0.7 under snow)
    step = G.call(bp.generated_class().get_path_name() + ":" + wet_ground.CLOCK_FUNCTION)
    E4.feed(step, "Dh", v["dh"])
    E4.feed(step, "Overcast", v["wetOc"])
    c.then(step)
    # #2799: src/wetground.js rippleStep on real seconds: the rain (not hail) eased, 0 at once on dry ground (Wet just set)
    ring = G.call(bp.generated_class().get_path_name() + ":" + wet_ground.RIPPLE_FUNCTION)
    for pin, value in (("Ripple", (G.get("Ripple"), "Ripple")), ("Rain", (G.get("Rain"), "Rain")), ("Hail", (G.get("Hail"), "Hail")),
                       ("On", (E4.k("Greater_DoubleDouble", A=(G.get("Wet"), "Wet"), B=0.0), "ReturnValue")), ("Dt", (tick, "DeltaSeconds"))):
        E4.feed(ring, pin, value)
    c.then(ring)
    s = G.place(G.g.add_set_member_variable_node("Ripple"))
    connect(ring, "NewRipple", s, "Ripple")
    c.then(s)
    s = G.place(G.g.add_set_member_variable_node("Hour"))
    E4.feed(s, "Hour", v["h"])
    c.then(s)
    midnight = G.place(G.g.add_branch_node())
    over = E4.k("GreaterEqual_DoubleDouble", A=(G.get("Hour"), "Hour"), B=24.0)
    connect(over, "ReturnValue", midnight, "Condition")
    c.then(midnight, "then", "execute")
    back = G.place(G.g.add_set_member_variable_node("Hour"))
    E4.feed(back, "Hour", (E4.k("Subtract_DoubleDouble", A=(G.get("Hour"), "Hour"), B=24.0), "ReturnValue"))
    c.then(back)
    today = G.call("KismetMathLibrary:MakeDateTime", Hour=0, Minute=0, Second=0, Millisecond=0)
    for n in ("Year", "Month", "Day"):
        connect(G.get(n), n, today, n)
    oneday = G.call("KismetMathLibrary:FromDays", Days=1.0)
    nextday = G.call("KismetMathLibrary:Add_DateTimeTimespan")
    connect(today, "ReturnValue", nextday, "A")
    connect(oneday, "ReturnValue", nextday, "B")
    brk2 = G.call("KismetMathLibrary:BreakDateTime")
    connect(nextday, "ReturnValue", brk2, "InDateTime")
    for n in ("Year", "Month", "Day"):
        s = G.place(G.g.add_set_member_variable_node(n))
        connect(brk2, n, s, n)
        c.then(s)
    c.then(G.call(update))
    Chain(midnight, "else").then(G.call(update))

    BP.compile_blueprint(bp)
    broken = G.g.list_nodes_with_errors()
    if broken:
        raise RuntimeError("BP_LundenSky failed to compile: " + ", ".join(n.get_name() for n in broken))
    garage_camera_exposure.defaults(bp, garage)
    return bp


# -------------------------------------------------------------------------------------------------- level ------

def assign_light_function(lamp, row, mask):
    """#2381: set the stair mask on the lamp's PointLight after every Blueprint property of the lamp is set (each
    set_editor_property on the actor reruns its construction script and remakes the component), through the property
    itself, and read it back by path."""
    light = lamp.get_component_by_class(u.PointLightComponent)
    light.set_editor_property("light_function_material", mask)
    got = light.get_editor_property("light_function_material")
    if not got or got.get_path_name() != mask.get_path_name():
        raise RuntimeError(f"Stair light function was not assigned to {row['id']} (have {got.get_path_name() if got else None})")
    if abs(light.get_editor_property("disabled_brightness") - 1.0) > 1e-6:
        raise RuntimeError(f"{row['id']}: the lamp's disabled brightness is not 1 (rebuild BP_LundenLamp)")


def build_level(spec, sky_bp, lamp_bp):
    # #2381: build (and save) every stair mask before the map and its lamps exist; saving a material while the spawned
    # lamps were alive left their component handles dead ("ObjectInstance is null")
    masks = {row["id"]: stair_lamp.build(row, spec["stairBounds"]) for row in spec["lamps"] if stair_lamp.mask_of(row, spec["stairBounds"])}
    parasol_control.validate_import(spec["parasols"])
    levels = u.EditorLoadingAndSavingUtils
    world = levels.new_blank_map(False)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    sky = actors.spawn_actor_from_class(sky_bp.generated_class(), u.Vector(0, 0, 0))
    sky.set_actor_label("Lunden Sky")
    sky.tags = [u.Name("lunden:sky"), u.Name("kind:sky")]
    for row in spec["lamps"]:
        lamp = actors.spawn_actor_from_class(lamp_bp.generated_class(), u.Vector(*row["xyz"]))
        lamp.set_actor_label("Lamp_" + row["id"])
        lamp.rename("Lamp_" + row["id"])
        tags = [f"lamp:{row['id']}", f"kind:{row['kind']}", f"level:{row['level']}"]
        if row["room"]:
            tags.append(f"room:{row['room']}")
        if row.get("unit"):
            tags.append(f"unit:{row['unit']}")
        if row["auto"]:
            tags.append("auto:dusk")
        if row["patioBulbs"]:
            tags.append("patio:string-driver")
        lamp.tags = [u.Name(t) for t in tags + row["seasonTags"]]
        lamp.set_editor_property("Candela", row["candela"])
        lamp.set_editor_property("Auto", row["auto"])
        if rule := row["patioDusk"]:
            lamp.set_editor_property("PatioDusk", True)
            lamp.set_editor_property("Dusk", 0.0)  # web strings start off and fade in from zero
            for prop, key in (("DuskOn", "on"), ("DuskOff", "off"), ("DuskFade", "fade")):
                lamp.set_editor_property(prop, rule[key])
        r, g, b = bytes.fromhex(row["colour"].lstrip("#"))
        colour = u.LinearColor()
        colour.set_from_srgb(u.Color(r=r, g=g, b=b, a=255))
        lamp.set_editor_property("LampColour", u.Vector(colour.r, colour.g, colour.b))
        if row["patioBulbs"]:
            lamp.set_editor_property("BulbColour", u.Vector(colour.r, colour.g, colour.b))
            lamp.set_editor_property("BulbIdle", row["patioBulbs"]["idle"])
            lamp.set_editor_property("BulbBoost", row["patioBulbs"]["boost"])
        lamp_emissive.configure(lamp, row["sourceEmissive"])
        # Every actor property above can reconstruct its component. Persist all
        # component fields only after the final actor-property write.
        light = lamp.get_component_by_class(u.PointLightComponent)
        light.set_intensity(row["candela"])
        light.set_editor_property("attenuation_radius", row["radius"])
        if row["id"] in masks:
            assign_light_function(lamp, row, masks[row["id"]])
        light = lamp.get_component_by_class(u.PointLightComponent)
        light.set_editor_property("light_color", u.Color(r=r, g=g, b=b, a=255))
        got = light.get_editor_property("light_color")
        if (got.r, got.g, got.b) != (r, g, b):
            raise RuntimeError("Could not persist the exported lamp colour: " + row["id"])
    if not levels.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)
    u.log(f"LUNDEN_LIGHTING_LEVEL {LEVEL}: 1 sky, {len(spec['lamps'])} lamps")


def level_files():
    return sorted(p for p in LEVEL_DIR.rglob("*") if p.suffix in (".umap", ".uasset"))


def file_hashes():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in level_files()}


def sky_lighting_matches(bp, material):
    """Verify the saved diffuse pass and world lighting on the actual SCS templates."""
    if not bp or not material:
        return False
    subsystem = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    templates = {}
    for handle in subsystem.k2_gather_subobject_data_for_blueprint(bp):
        data = subsystem.k2_find_subobject_data_from_handle(handle)
        if data is not None:
            templates[str(lib.get_variable_name(data))] = lib.get_object(data)
    if not all(templates.get(name) for name in ("Weather", "Ambient", "SkyLight", "Sun")):
        return False
    for name, priority in FORWARD_DAY_PRIORITY.items():
        if not templates.get(name) or templates[name].get_editor_property("forward_shading_priority") != priority:
            return False
    weather = templates["Weather"].get_editor_property("settings")
    blends = weather.get_editor_property("weighted_blendables").array
    matches = [b for b in blends if b.object == material]
    ambient = templates["Ambient"]
    sky = templates["SkyLight"]
    sun = templates["Sun"]
    return (len(matches) == 1 and abs(matches[0].weight - 1) < 1e-6
            and weather.get_editor_property("override_dynamic_global_illumination_method")
            and weather.get_editor_property("dynamic_global_illumination_method") == u.DynamicGlobalIlluminationMethod.NONE
            and weather.get_editor_property("override_reflection_method")
            and weather.get_editor_property("reflection_method") == u.ReflectionMethod.NONE
            and ambient.get_editor_property("blend_weight") == 0.0
            and not ambient.get_editor_property("settings").get_editor_property("ambient_cubemap")
            and not sky.get_editor_property("real_time_capture") and sky.get_editor_property("intensity") == 0.0
            and abs(sun.get_editor_property("specular_scale") - SUN_SPECULAR_SCALE) < 1e-6
            and abs(sun.get_editor_property("light_source_angle") - SUN_SOURCE_ANGLE) < 1e-6
            and bool(templates.get("Fill")) and not templates["Fill"].get_editor_property("cast_shadows")
            and templates["Fill"].get_editor_property("diffuse_scale") == 0.0
            and abs(templates["Fill"].get_editor_property("specular_scale") - FILL_SPECULAR_SCALE) < 1e-6)


def main(argv):
    force, check = "--force" in argv, "--check" in argv
    rest = [a for a in argv if not a.startswith("--")]
    m = load_measurements(rest[0] if rest else PROJECT / "Import/measurements.json")
    spec = spec_of(m)
    patio_site = m['site'] if 'patioGlass' in m['site'] else None
    movable = patio_glass_geometry.movable_ids(m) if patio_site else set()
    # Loading the sky also loads its versioned tonemap and Generated texture inputs.
    # Bootstrap those inputs before the first authored asset load, without saving it.
    patio_glass_material.prepare_textures(patio_site, check_only=check)
    want = spec_hash(spec)
    assets = (SKY, LAMP, MPC, PRECIP, CLOUDS, AMBIENT_CUBE, neutral_tonemap.MATERIAL, build_window_light.PATH)
    stair_assets = [stair_lamp.path_for(row) for row in spec["lamps"] if stair_lamp.mask_of(row, spec["stairBounds"])]
    have = ASSETS.does_asset_exist(SKY) and ASSETS.get_metadata_tag(ASSETS.load_asset(SKY), SPEC_TAG) == want
    cloud_material_ok = ASSETS.does_asset_exist(PRECIP) and precip_matches(spec)
    # #2408: M_LundenClouds reads CloudCoverage by GUID; one the collection no longer has rebuilds the copy
    clouds_unresolved = collection_ids.unresolved(ASSETS.load_asset(CLOUDS)) if ASSETS.does_asset_exist(CLOUDS) else []
    window_material = ASSETS.load_asset(build_window_light.PATH) if ASSETS.does_asset_exist(build_window_light.PATH) else None
    def window_matches():
        try:
            return build_window_light.graph_matches(window_material, spec["windowDaylight"], ASSETS.load_asset(MPC))
        except ValueError:  # a collection without the newest window parameters (#2751's WindowCovers) is rebuilt below
            return False
    window_ok = bool(window_material and ASSETS.does_asset_exist(MPC) and window_matches()
                     and ASSETS.does_asset_exist(SKY) and sky_lighting_matches(ASSETS.load_asset(SKY), window_material))
    tone_path = neutral_tonemap.MATERIAL
    tone = ASSETS.load_asset(tone_path) if ASSETS.does_asset_exist(tone_path) else None
    patio_ok = patio_glass_material.matches(tone, patio_site, movable)
    complete = (all(ASSETS.does_asset_exist(p) for p in assets) and cloud_material_ok and
                not clouds_unresolved and window_ok and patio_ok)
    stamp = json.loads(STAMP.read_text(encoding="utf-8")) if STAMP.exists() else {}
    level_ok = (stamp.get("spec") == want and stamp.get("files") == file_hashes() and bool(stamp.get("files"))
                and all(ASSETS.does_asset_exist(path) for path in stair_assets))
    u.log("LUNDEN_LIGHTING_REUSE " + json.dumps({"have": have, "complete": complete,
          "precipMatch": cloud_material_ok, "cloudUnresolved": clouds_unresolved,
          "windowMatch": window_ok, "patioMatch": patio_ok, "levelMatch": level_ok,
          "force": force, "checkOnly": check}, sort_keys=True))
    if check:
        problems = [p for p in assets if not ASSETS.does_asset_exist(p)]
        for row in spec["lamps"]:
            if stair_lamp.mask_of(row, spec["stairBounds"]):
                path = stair_lamp.path_for(row)
                material = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
                if not stair_lamp.graph_matches(material, stair_lamp.row_shader(row, spec["stairBounds"])):
                    problems.append(f"{path}: missing or stale lamp visibility graph")
        if not cloud_material_ok:
            problems.append(f"{PRECIP} cloud shader or weather inputs missing or stale")
        if not window_ok:
            problems.append(f"{build_window_light.PATH} window shader, weather inputs or sky binding missing or stale")
        if not patio_ok:
            problems.append(f"{tone_path}: source patio glass inputs or graph differ")
        problems += [f"{CLOUDS}: {e}" for e in clouds_unresolved]
        if not have:
            problems.append(f"{SKY} spec hash differs (run build_lighting.py)")
        if not level_ok:
            problems.append(f"{LEVEL} missing or stale (run build_lighting.py)")
        if problems:
            raise RuntimeError("LUNDEN_LIGHTING_CHECK failed: " + "; ".join(problems))
        u.log(f"LUNDEN_LIGHTING_OK check passed ({len(stair_assets)} lamp light functions)")
        return
    if have and complete and not force:
        u.log("LUNDEN_LIGHTING assets unchanged, nothing saved")
        sky_bp, lamp_bp = ASSETS.load_asset(SKY), ASSETS.load_asset(LAMP)
    else:
        mpc = build_mpc(spec)
        precip = build_precip_material(spec, mpc)
        lamp_bp = build_lamp(spec, mpc)
        clouds, clouds_built = build_clouds(mpc)
        tonemap = neutral_tonemap.build(patio_site=patio_site, movable=movable)
        cube = hemisphere_cube(spec)
        window_material = build_window_light.build(spec["windowDaylight"], mpc)
        sky_bp = build_sky(spec, mpc, precip, clouds, tonemap, window_material)
        if not sky_lighting_matches(sky_bp, window_material):
            raise RuntimeError("The built sky does not contain its source window daylight blendable")
        ASSETS.set_metadata_tag(sky_bp, SPEC_TAG, want)
        saved = [mpc, precip, tonemap, window_material, lamp_bp, sky_bp, cube] + ([clouds] if clouds_built else [])
        for asset in saved:
            save(asset)
        u.log("LUNDEN_LIGHTING assets saved: " + ", ".join(a.get_path_name().split(".")[0] for a in saved))
    if level_ok and not force:
        u.log(f"LUNDEN_LIGHTING_LEVEL {LEVEL} unchanged, nothing saved")
    else:
        build_level(spec, sky_bp, lamp_bp)
        LEVEL_DIR.mkdir(parents=True, exist_ok=True)
        STAMP.write_text(json.dumps({"spec": want, "files": file_hashes()}, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log("LUNDEN_LIGHTING_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
