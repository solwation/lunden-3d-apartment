"""#2283: render the shared reference views (unreal/Lunden/Tests/views.json) of L_Lunden with its own lighting.

    UnrealEditor-Cmd.exe <uproject> -run=pythonscript "-script=<this file> <scene.json> <out dir> [shot,…]"
        -AllowCommandletRendering -RenderOffScreen -unattended -nosplash -nosound

scene.json comes from `node tools/unreal-engine/pilot-scene.mjs measurements.json scene.json` (cameras converted from
the web). The world's BP_LundenSky (Generated/Lighting/Level_lighting,
composed into L_Lunden) is set to views.json's date and each preset's hour with UseClock off, UpdateSky runs, and the
lamps are switched with their TurnOn / TurnOff events (views.json `lampsOn`). Weather shots switch Rain or Snow on and
set Wet to 1 (a soaked street). #2307 adds the shots of lighting-shots.json (their own date and hour; lamps `all`, `none`
or `dusk`: only the lamps tagged auto:dusk, on when the sky's DuskLight is below the middle of the web's dusk thresholds,
the lamp Blueprint's first reading, which test_lighting checks in play). Each shot takes the game's locked exposure
(#2313, game_bias); --exposure=manual keeps #2283's fixed bias (0 at 14:00 as the #2246/#2279 pairs, -0.7 otherwise). Nothing is saved; the zones' meshes render with Nanite off in memory (a one-shot
commandlet capture draws Nanite meshes as coarse loose panels otherwise, also with the full fallback of importer
version 5, #2279/#2298): a commandlet never ticks the engine, so Nanite streams no page beyond each mesh's coarse root
pages, however many captures it renders (#2547). Nanite kept (`nanite="keep"`, the game's geometry) is only for
capture_streamed.py, which streams the pages in a ticking hidden editor first. Virtual shadows on Hög are the default.
Use --shadows=cascades for a legacy comparison. Logs LUNDEN_LIGHTING_CAPTURE_OK.
"""
import json
import math
import os
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
from screenshot_level import render_view, spawn  # noqa: E402
from png_export import export_png  # noqa: E402
from prepare_nanite_materials import static_mesh_editor  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_shadows import DEFAULT_SHADOWS, apply_shadows  # noqa: E402
from capture_light import apply_coverings, game_bias, settle_furnishing_lights, update_sky_for_capture  # noqa: E402
from capture_world import CaptureSeasons  # noqa: E402
from capture_parasol import CaptureParasol  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
VIEWS = json.loads((Path(__file__).resolve().parents[3] / "unreal/Lunden/Tests/views.json").read_text(encoding="utf-8"))
# #2283: the five shared pairs, then rain and snow outside and through windows (views.json's date and lighting presets).
LEGACY = [("start", "start", "day", None), ("living-room", "living-room", "day", None), ("patio", "patio", "day", None),
          ("stairs", "stairs", "evening", None), ("upper-floor", "upper-floor", "evening", None),
          ("start-rain", "start", "day", "Rain"), ("living-room-rain", "living-room", "day", "Rain"),
          ("patio-snow", "patio", "day", "Snow"), ("upper-floor-rain", "upper-floor", "evening", "Rain")]
DATE = [VIEWS["date"][k] for k in ("year", "month", "day")]
SHOTS = [{"name": n, "camera": c, "date": DATE, "hour": VIEWS["lighting"][p]["hour"], "weather": (w or "clear").lower(),
          "lamps": "all" if VIEWS["lighting"][p]["lampsOn"] else "none"} for n, c, p, w in LEGACY]
SHOTS += json.loads((Path(__file__).resolve().parent / "lighting-shots.json").read_text(encoding="utf-8"))["shots"]


def render_game(world, out_dir, name, loc, rot, width, height, fov, excluded, histogram=None):
    """#2313: render_view (screenshot_level.py) with the game's exposure. Without `histogram` that is render_view at
    game_bias (pass it as the bias). With `histogram` = (min, max, bias) EV100 the capture meters each view with histogram
    auto exposure, as the game did until #2313 (a fresh capture has no exposure history, so it starts at the metered
    exposure): the comparison that rejected it."""
    cam = spawn(u.SceneCapture2D, loc, rot)
    comp = cam.capture_component2d
    rt = u.RenderingLibrary.create_render_target2d(world, width, height, u.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("target_gamma", 2.2)  # display-encoded as in the viewport (see screenshot_level.render_view)
    for actor in excluded:
        comp.hide_actor_components(actor)
    comp.set_editor_property("texture_target", rt)
    comp.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)  # the displayed picture (#2396)
    comp.set_editor_property("fov_angle", float(fov))
    comp.set_editor_property("capture_every_frame", False)
    comp.set_editor_property("always_persist_rendering_state", True)
    pp = comp.get_editor_property("post_process_settings")
    if histogram:
        for key, value in (("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM), ("auto_exposure_min_brightness", histogram[0]),
                           ("auto_exposure_max_brightness", histogram[1]), ("auto_exposure_bias", histogram[2]),
                           ("auto_exposure_speed_up", 100.0), ("auto_exposure_speed_down", 100.0)):
            pp.set_editor_property("override_" + key, True)
            pp.set_editor_property(key, value)
    for key, value in (("dynamic_global_illumination_method", u.DynamicGlobalIlluminationMethod.LUMEN),
                       ("reflection_method", u.ReflectionMethod.LUMEN)):
        pp.set_editor_property("override_" + key, True)
        pp.set_editor_property(key, value)
    comp.set_editor_property("post_process_settings", pp)
    comp.set_editor_property("post_process_blend_weight", 1.0)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        comp.capture_scene()
    export_png(u.RenderingLibrary.export_render_target, world, rt, out_dir, name, width, height)
    observed = {"xyz": list(cam.get_actor_location().to_tuple()), "yaw": cam.get_actor_rotation().yaw,
                "pitch": cam.get_actor_rotation().pitch, "roll": cam.get_actor_rotation().roll,
                "horizontalFov": comp.fov_angle, "width": rt.size_x, "height": rt.size_y}
    cam.destroy_actor()
    return observed


def _capture(scene_path, out_dir, names, exposure, trial, bias_offset, owner, nanite="off", shadows=DEFAULT_SHADOWS):
    scene = json.loads(Path(scene_path).read_text(encoding="utf-8"))
    cams = {c["id"]: c for c in scene["cameras"]}
    shots = scene.get("shots", SHOTS)
    wanted = names.split(",") if names else [s["name"] for s in shots]
    selected = [s for s in shots if s["name"] in wanted]
    if not selected:
        raise ValueError("No matching capture shots")
    loaded = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    # capture_streamed.py has loaded the map and streamed its Nanite pages: reloading would start over (#2547)
    world = loaded if nanite == "keep" and loaded and loaded.get_path_name().startswith(MAP + ".") else u.EditorLoadingAndSavingUtils.load_map(MAP)
    if not world:
        raise RuntimeError(f"Cannot load {MAP}: run compose_world.py first")
    owner["world"] = world
    if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world() != world:
        raise RuntimeError("Capture did not acquire the loaded editor world")
    seasons = CaptureSeasons(world)
    season_date = selected[0]["date"]
    hidden = seasons.apply(season_date)
    fallback = 0
    if nanite not in ("off", "keep") or shadows not in ("cascades", "virtual"):
        raise ValueError(f"nanite must be off or keep and shadows cascades or virtual, not {nanite}/{shadows}")
    for path in ([] if nanite == "keep" else u.EditorAssetLibrary.list_assets("/Game/Lunden/Generated", recursive=True, include_folder=False)):
        if "/StaticMeshes/" not in path:
            continue
        mesh = u.EditorAssetLibrary.load_asset(path)
        settings = mesh.get_editor_property("nanite_settings") if isinstance(mesh, u.StaticMesh) else None
        if settings and settings.get_editor_property("enabled"):
            settings.set_editor_property("enabled", False)
            static_mesh_editor().set_nanite_settings(mesh, settings, True)  # rebuilds the render data (#2297)
            fallback += 1
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    excluded = [a for a in actors if "kind:collision" in [str(t) for t in a.tags]]
    skies = [a for a in actors if "lunden:sky" in [str(t) for t in a.tags]]
    lamps = [a for a in actors if any(str(t).startswith("lamp:") for t in a.tags)]
    if len(skies) != 1 or not lamps:
        raise RuntimeError(f"L_Lunden has {len(skies)} skies and {len(lamps)} lamps: run build_lighting.py and compose_world.py")
    sky = skies[0]
    sun = [c for c in sky.get_components_by_class(u.DirectionalLightComponent) if c.get_name() == "Sun"][0]
    skylight = sky.get_component_by_class(u.SkyLightComponent)
    # A real-time sky capture is refreshed by the main view, which a commandlet capture does not render: capture the
    # sky (atmosphere and clouds) once per shot instead (in memory, never saved; the game keeps the real-time capture).
    skylight.set_editor_property("real_time_capture", False, u.PropertyAccessChangeNotifyMode.NEVER)
    shadow_cvars = apply_shadows(u.SystemLibrary, world, shadows)
    os.makedirs(out_dir, exist_ok=True)
    observed = []
    facade_actors = {}
    if scene.get("settleFacade"):
        facade_actors = {a.get_actor_label(): a for a in actors if any(str(t).startswith("facade:") for t in a.tags)}
        import build_facade
        facade_collection = u.load_asset(build_facade.LOCAL_MPC)
        if facade_collection is None:
            raise RuntimeError("The composed world needs its facade lighting collection")
    weather_collection = u.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    parasols = json.loads((project / "Import/measurements.json").read_text())["furnishing"]["parasols"]
    parasol = CaptureParasol(world, weather_collection, parasols)
    dusk_mid = (lamps[0].get_editor_property("DuskOn") + lamps[0].get_editor_property("DuskOff")) / 2
    for shot in selected:
        name, cam, weather = shot["name"], cams[shot["camera"]], shot["weather"]
        (year, month, day), hour = shot["date"], float(shot["hour"])
        for k, v in (("UseClock", False), ("TimeScale", 0.0), ("Year", year), ("Month", month), ("Day", day), ("Hour", hour),
                     ("Rain", 1.0 if weather == "rain" else 0.0), ("Snow", 1.0 if weather == "snow" else 0.0),
                     ("Wet", 1.0 if weather == "rain" else 0.0), ("Pool", 1.0 if weather == "rain" else 0.0),
                     ("Ripple", 1.0 if weather == "rain" else 0.0),  # #2799: rings and splashes while it rains (StepRipple settled)
                     *zip(("Wet", "Pool"), map(float, shot.get("wet") or ())),  # #2611: a shot's own film and puddles
                     # #2772: a shot's valley mist (the web's day.mist) and a forced fog's cloud (VALLEY_MIST.fogOvercast)
                     ("Mist", float(shot.get("mist", 0.0))), ("WeatherOvercast", 0.6 if weather == "fog" else -1.0),
                     ("CloudOffsetX", 0.0), ("CloudOffsetY", 0.0)):
            # NEVER notify: a property change in the editor world re-runs the construction script, which resets the lights
            sky.set_editor_property(k, v, u.PropertyAccessChangeNotifyMode.NEVER)
        for k, v in (trial or {}).items():
            sky.set_editor_property(k, v, u.PropertyAccessChangeNotifyMode.NEVER)
        # #2430: a shot's `power` 0 is a local power cut (MPC_LundenWeather.PowerAvailable, read by the facade and bollards)
        u.MaterialLibrary.set_scalar_parameter_value(world, weather_collection, "PowerAvailable", float(shot.get("power", 1)))
        apply_coverings(world, shot.get("coverings"), u.Vector(*cam["xyz"]))  # #2751: before UpdateSky reads RoomDim
        update_sky_for_capture(world, sky)
        frost = seasons.apply_frost(shot.get("frost"))
        dark = sky.get_editor_property("DuskLight") < dusk_mid
        enabled = []
        for lamp in lamps:
            on = shot["lamps"] == "all" or (shot["lamps"] == "dusk" and dark and "auto:dusk" in [str(t) for t in lamp.tags])
            lamp.call_method("TurnOn" if on else "TurnOff")
            if on:
                enabled.append(lamp)
        date = [int(sky.get_editor_property(k)) for k in ("Year", "Month", "Day")]
        hour = sky.get_editor_property("Hour")
        if date != season_date:
            hidden = seasons.apply(date)
            season_date = date
        settle_furnishing_lights(world, eye=u.Vector(*cam["xyz"]))
        parasol_state = parasol.snap()
        lit = sum(not lamp.get_editor_property("hidden") for lamp in enabled)
        # Isolate a measured additive layer without switching off the other fixtures on its circuit.
        shot_excluded = excluded + hidden + [facade_actors[label] for label in shot.get("hideFacade", [])]
        skylight.recapture_sky()
        direction = sky.get_editor_property("SunDirection")
        bias = 0.0 if hour == 14 else -0.7
        width, height = shot.get("viewport", (scene["width"], scene["height"]))
        if width * scene["height"] != height * scene["width"]:
            raise ValueError(f"{name} must keep the reference aspect ratio")
        where = (u.Vector(*cam["xyz"]), u.Rotator(roll=0, pitch=cam["pitch"], yaw=cam["yaw"]), width, height, scene["horizontalFov"])
        if exposure == "game":
            bias = game_bias(sky) + bias_offset
            obs = render_view(world, out_dir, name, *where, bias, shot_excluded, lumen=None)
        elif exposure == "histogram":
            bias = None
            obs = render_game(world, out_dir, name, *where, shot_excluded, (-4.0, 3.0, 0.0))
        else:
            obs = render_view(world, out_dir, name, *where, bias, shot_excluded, lumen=None)
        forward = u.MathLibrary.get_forward_vector(sun.get_world_rotation())
        off = math.degrees(math.acos(max(-1, min(1, -(forward.x * direction.x + forward.y * direction.y + forward.z * direction.z)))))
        if math.dist(obs["xyz"], cam["xyz"]) > 0.01 or any(abs(obs[k] - cam[k]) > 0.001 for k in ("pitch", "yaw")) or off > 0.01:
            raise RuntimeError(f"Camera or sun mismatch in {name}: sun {off:.3f}° off")
        if scene.get("settleFacade"):
            obs["facade"] = {key: u.MaterialLibrary.get_scalar_parameter_value(world, facade_collection, key)
                             for key in ("WallOn", "WallLevel")}
        observed.append({**obs, "name": name, "camera": shot["camera"], "date": date, "hour": hour, "weather": weather, "frostCover": frost,
                         "hiddenSeasonalActors": len(hidden), "lamps": shot["lamps"], "coverings": shot.get("coverings"),
                         "roomDim": u.MaterialLibrary.get_scalar_parameter_value(world, weather_collection, "RoomDim"), "power": shot.get("power", 1), "lampsLit": lit, "exposureBias": bias,
                         "sunElevation": sky.get_editor_property("SunElevation"), "sunLux": sun.intensity,
                         "daylight": sky.get_editor_property("Daylight"), "duskLight": sky.get_editor_property("DuskLight"),
                         "cloudOffset": [sky.get_editor_property(n) for n in ("CloudOffsetX", "CloudOffsetY")],
                         "parasol": parasol_state,
                         "cloudCover": sky.get_editor_property("CloudCover"), "moonIllumination": sky.get_editor_property("MoonIllumination")})
        u.log(f"LUNDEN_LIGHTING_CAPTURE {name}: sun elevation {sky.get_editor_property('SunElevation'):.3f}°, sun {sun.intensity:.3f} lux")
    (Path(out_dir) / "capture.json").write_text(json.dumps({"engine": u.SystemLibrary.get_engine_version(), "map": MAP, "loadedLevels": seasons.loaded_levels,
        "exposure": exposure, "trial": trial, "biasOffset": bias_offset, "nanite": nanite, "shadows": shadows, "naniteOffInMemory": fallback,
        "cvars": {name: u.SystemLibrary.get_console_variable_int_value(name) for name in ("r.Nanite", "r.Nanite.ProjectEnabled")} | shadow_cvars,
        "hiddenCollisionActors": len(excluded), "lamps": len(lamps),
        "parasolInitial": parasol.initial, "parasolRestorePolicy": "Require owned-map discard in finally; no live-UObject restore", "shots": observed}, indent=2) + "\n")
    return len(observed)


def run(scene_path, out_dir, names=None, exposure="game", trial=None, bias_offset=0.0, nanite="off", shadows=DEFAULT_SHADOWS):
    owner = {"world": None}
    try:
        count = _capture(scene_path, out_dir, names, exposure, trial, bias_offset, owner, nanite, shadows)
    finally:
        # Only a successfully loaded map owned by this invocation may be discarded.
        # AdvanceParasol's private fields and actual canopy pose return on the next package reload.
        if owner["world"] is not None:
            if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world() != owner["world"]:
                raise RuntimeError("Capture no longer owns the current editor world; refusing to discard another map")
            owned_path = owner["world"].get_path_name()
            if not u.EditorLoadingAndSavingUtils.new_blank_map(False):
                raise RuntimeError("Cannot discard the capture's own unsaved map")
            u.log(f"LUNDEN_CAPTURE_WORLD_DISCARDED {owned_path}")
    u.log(f"LUNDEN_LIGHTING_CAPTURE_OK {count} views")


# --exposure=game (default: the game's locked exposure, game_bias), manual (#2283's fixed bias) or histogram (#2283's auto
# exposure);
# --set=Name:value,... sets BP_LundenSky variables before UpdateSky and --bias=x shifts its exposure by x EV (calibration
# trials, nothing is saved); --shadows=cascades opts out of virtual shadows; --nanite=keep is
# capture_streamed.py's (#2547).
_args = [a for a in sys.argv[1:] if a]
_opt = dict(a[2:].split("=", 1) for a in _args if a.startswith("--") and "=" in a)
run(*[a for a in _args if not a.startswith("--")], exposure=_opt.get("exposure", "game"),
    trial={k: float(v) for k, v in (kv.split(":") for kv in _opt["set"].split(","))} if "set" in _opt else None,
    bias_offset=float(_opt.get("bias", 0)), nanite=_opt.get("nanite", "off"), shadows=_opt.get("shadows", DEFAULT_SHADOWS))
