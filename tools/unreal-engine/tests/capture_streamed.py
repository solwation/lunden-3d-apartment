"""#2547: capture_lighting.py's views with the game's Nanite geometry, in a ticking hidden editor.

    UnrealEditor.exe <uproject> "-ExecCmds=py <this file> <scene.json> <out dir> [shot,…] [--exposure=…]
        [--shadows=virtual|cascades] [--max-ticks=N]" -RenderOffScreen -unattended -nosplash -nosound
    (tools/unreal-engine/capture-streamed.ps1 runs this hidden, waits and checks the markers.)

A commandlet (UnrealEditor-Cmd -run=pythonscript) never ticks the engine, so Nanite streams no page beyond each mesh's
coarse root pages: the patio's door and window reveals turn into large bright triangles, and small Nanite meshes
(benches, bollards, cushions) lose their shape or vanish, however many captures the script renders or waits between
them (#2547, also with the full fallback of #2298). capture_lighting.py therefore switches Nanite off in memory. This
script keeps Nanite instead. It renders every selected camera, with its shot's seasonal actors and sun, once per engine frame
(one SceneCapture2D capture per tick, as the game view renders) until the picture is stable. It then runs
capture_lighting.py with --nanite=keep in the same editor, whose streamed pages stay resident. The last per-frame
picture of each camera and date is saved as <camera>-<yyyy-mm-dd>-ticked.png, the ordinary rendering; streaming.json
records the convergence. Textures drawn by the captures are loaded in full (#3096).
Nothing is saved to the project. Logs LUNDEN_STREAMED_CAPTURE_OK, or
LUNDEN_STREAMED_CAPTURE_FAIL and quits.
"""
import json
import os
from pathlib import Path
import runpy
import sys
import time
import traceback

import unreal as u

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "python"))
sys.path.insert(0, str(HERE))
from screenshot_level import spawn  # noqa: E402
from png_export import export_png  # noqa: E402
from capture_world import CaptureSeasons  # noqa: E402
from capture_shadows import DEFAULT_SHADOWS, apply_shadows  # noqa: E402
from capture_light import game_bias, update_sky_for_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
SNOW_COLLECTION = "/Game/Lunden/Seasons/MPC_LundenVegetation"  # #2609: optional per-shot "snow" cover 0…1
SNOW_LIES = json.loads((HERE.parent / "snow-params.json").read_text(encoding="utf-8"))["lies"]
CHECK_EVERY = 30  # engine frames between two stability samples
MIN_TICKS = 240  # the first frames include shader and texture work; pages arrived after two still samples in #2547
STABLE = 0.3  # mean absolute RGB8 change between samples (a few temporal AA levels); streaming steps change far more
STABLE_PAIRS = 3


def _options(argv):
    args = [a for a in argv if a]
    opt = dict(a[2:].split("=", 1) for a in args if a.startswith("--") and "=" in a)
    return [a for a in args if not a.startswith("--")], opt


def _sample(world, rt):
    pixels = u.RenderingLibrary.read_render_target(world, rt)
    if pixels:
        return [(c.r, c.g, c.b) for c in list(pixels)[::7]]  # an unreal.Array slices only with step 1
    w, h = rt.size_x, rt.size_y  # fallback: a 32 x 18 grid of single reads
    return [tuple(getattr(u.RenderingLibrary.read_render_target_pixel(world, rt, (i + 0.5) * w // 32, (j + 0.5) * h // 18), k)
                  for k in ("r", "g", "b")) for j in range(18) for i in range(32)]


def _diff(a, b):
    return sum(abs(x - y) for p, q in zip(a, b) for x, y in zip(p, q)) / (3 * max(1, len(a)))


class Streamer:
    def __init__(self, argv):
        self.argv = argv
        positional, self.opt = _options(argv)
        if len(positional) < 2:
            raise ValueError("Usage: capture_streamed.py <scene.json> <out dir> [shot,…] [--options]")
        self.scene_path, self.out_dir = positional[0], positional[1]
        # -ExecCmds splits its value at commas, so a shot list on that command line is joined with "+"
        names = positional[2].replace("+", ",").split(",") if len(positional) > 2 else None
        if len(positional) > 2:
            self.argv = [a.replace("+", ",") if a == positional[2] else a for a in argv]
        scene = json.loads(Path(self.scene_path).read_text(encoding="utf-8"))
        self.scene = scene
        cams = {c["id"]: c for c in scene["cameras"]}
        shots = scene.get("shots")
        if shots is None:  # capture_lighting.py's own shot list: one module run without its command-line call
            raise ValueError("capture_streamed.py needs the shots in scene.json (with their camera and date)")
        selected = [s for s in shots if names is None or s["name"] in names]
        if not selected:
            raise ValueError("No matching capture shots")
        self.jobs = []
        for shot in selected:
            wet = tuple(shot["wet"]) if shot.get("wet") is not None else None
            key = (shot["camera"], tuple(shot["date"]), shot.get("snow"), shot.get("frost"), wet, shot.get("mist"))
            if key not in [(j["camera"]["id"], j["date"], j["snow"], j["frost"], j["wet"], j["mist"]) for j in self.jobs]:
                self.jobs.append({"camera": cams[shot["camera"]], "date": tuple(shot["date"]), "hour": float(shot["hour"]),
                                  "snow": shot.get("snow"), "frost": shot.get("frost"), "wet": wet,
                                  "mist": shot.get("mist"), "fog": shot.get("weather") == "fog"})
        self.max_ticks = int(self.opt.get("max-ticks", 3000))
        self.shadows = self.opt.get("shadows", DEFAULT_SHADOWS)
        self.report = {"engine": u.SystemLibrary.get_engine_version(), "checkEvery": CHECK_EVERY, "stable": STABLE, "jobs": []}
        self.world = None
        self.job = -1
        self.ticks = 0
        self.handle = None
        self.busy = False

    def start(self):
        # #3096: texture streaming follows the editor's own view, not a scene capture, so a texture near the capture camera
        # stayed at a coarse mip (the patio screen walls lost their board joints). Load every drawn texture in full.
        u.SystemLibrary.execute_console_command(None, "r.Streaming.FullyLoadUsedTextures 1")
        os.makedirs(self.out_dir, exist_ok=True)
        self.world = u.EditorLoadingAndSavingUtils.load_map(MAP)
        if not self.world:
            raise RuntimeError(f"Cannot load {MAP}: run compose_world.py first")
        apply_shadows(u.SystemLibrary, self.world, self.shadows)
        actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
        self.excluded = [a for a in actors if "kind:collision" in [str(t) for t in a.tags]]
        skies = [a for a in actors if "lunden:sky" in [str(t) for t in a.tags]]
        if len(skies) != 1:
            raise RuntimeError(f"L_Lunden has {len(skies)} skies: run build_lighting.py and compose_world.py")
        self.sky = skies[0]
        self.seasons = CaptureSeasons(self.world)
        self.handle = u.register_slate_post_tick_callback(self.tick)

    def next_job(self):
        self.job += 1
        if self.job >= len(self.jobs):
            return False
        job = self.jobs[self.job]
        cam = job["camera"]
        hidden = self.seasons.apply(list(job["date"]))
        (year, month, day) = job["date"]
        # the shot's sun, so the per-frame picture is lit as the capture (the sky's date does not change the geometry)
        for k, v in (("UseClock", False), ("TimeScale", 0.0), ("Year", year), ("Month", month), ("Day", day), ("Hour", job["hour"])):
            self.sky.set_editor_property(k, v, u.PropertyAccessChangeNotifyMode.NEVER)
        if job["wet"] is not None:  # #2611: a shot's wet film and puddles (the sky's StepWet state, published by UpdateSky)
            for k, v in zip(("Wet", "Pool"), job["wet"]):
                self.sky.set_editor_property(k, float(v), u.PropertyAccessChangeNotifyMode.NEVER)
        # #2772: a shot's valley mist and a forced fog's cloud (as capture_lighting.py sets them)
        for k, v in (("Mist", float(job["mist"] or 0.0)), ("WeatherOvercast", 0.6 if job["fog"] else -1.0)):
            self.sky.set_editor_property(k, v, u.PropertyAccessChangeNotifyMode.NEVER)
        update_sky_for_capture(self.world, self.sky)
        if job["snow"] is not None:  # #2609: a shot's snow cover (the web's &snow=): what BP_LundenRealWeather writes in play
            snow = u.load_asset(SNOW_COLLECTION)
            u.MaterialLibrary.set_scalar_parameter_value(self.world, snow, "SnowCover", float(job["snow"]))
            u.MaterialLibrary.set_scalar_parameter_value(self.world, snow, "SnowLies", float(float(job["snow"]) >= SNOW_LIES))
        frost = self.seasons.apply_frost(job["frost"])
        u.AutomationLibrary.finish_loading_before_screenshot()
        actor = spawn(u.SceneCapture2D, u.Vector(*cam["xyz"]), u.Rotator(roll=0, pitch=cam["pitch"], yaw=cam["yaw"]))
        comp = actor.capture_component2d
        rt = u.RenderingLibrary.create_render_target2d(self.world, self.scene["width"], self.scene["height"], u.TextureRenderTargetFormat.RTF_RGBA8)
        rt.set_editor_property("target_gamma", 2.2)
        for hide in self.excluded + hidden:
            comp.hide_actor_components(hide)
        comp.set_editor_property("texture_target", rt)
        comp.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        comp.set_editor_property("fov_angle", float(self.scene["horizontalFov"]))
        comp.set_editor_property("always_persist_rendering_state", True)
        comp.set_editor_property("capture_every_frame", False)
        pp = comp.get_editor_property("post_process_settings")
        for key, value in (("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL), ("auto_exposure_apply_physical_camera_exposure", False),
                           ("auto_exposure_bias", game_bias(self.sky))):
            pp.set_editor_property("override_" + key, True)
            pp.set_editor_property(key, value)
        comp.set_editor_property("post_process_settings", pp)
        comp.set_editor_property("post_process_blend_weight", 1.0)
        self.current = {"actor": actor, "rt": rt, "previous": None, "pairs": 0, "start": time.monotonic(),
                        "log": {"camera": cam["id"], "date": list(job["date"]), "snow": job["snow"], "frost": job["frost"], "wet": job["wet"],
                                "mist": job["mist"], "fog": job["fog"], "frostCover": frost, "horizontalFov": comp.fov_angle, "samples": []}}
        self.ticks = 0
        return True

    def finish_job(self, converged):
        cur = self.current
        date = "-".join(f"{v:02d}" for v in cur["log"]["date"])
        if cur["log"]["snow"] is not None:
            date += f"-snow{round(100 * float(cur['log']['snow'])):03d}"
        if cur["log"]["frost"] is not None:
            date += f"-frost{round(100 * float(cur['log']['frost'])):03d}"
        if cur["log"]["wet"] is not None:
            date += "-wet" + "-".join(f"{round(100 * float(x)):03d}" for x in cur["log"]["wet"])
        if cur["log"]["mist"] is not None:  # #2772: a shot's valley mist (and a forced fog)
            date += f"-mist{round(100 * float(cur['log']['mist'])):03d}" + ("-fog" if cur["log"]["fog"] else "")
        export_png(u.RenderingLibrary.export_render_target, self.world, cur["rt"], self.out_dir,
                   f"{cur['log']['camera']}-{date}-ticked", self.scene["width"], self.scene["height"])
        cur["actor"].destroy_actor()
        cur["log"].update(converged=converged, ticks=self.ticks, seconds=round(time.monotonic() - cur["start"], 2))
        self.report["jobs"].append(cur["log"])
        if not converged:
            raise RuntimeError(f"Nanite streaming did not settle for {cur['log']['camera']} {date} in {self.ticks} frames")

    def tick(self, _dt):
        # finish_loading_before_screenshot and the capture pump Slate, which calls this again: run one step at a time
        if self.busy:
            return
        self.busy = True
        try:
            self.step()
        finally:
            self.busy = False

    def step(self):
        try:
            if self.job < 0 or self.ticks < 0:
                if not self.next_job():
                    return self.capture()
                return
            self.ticks += 1
            cur = self.current
            cur["actor"].capture_component2d.capture_scene()  # one picture per engine frame, as the game view
            if self.ticks % CHECK_EVERY:
                return
            sample = _sample(self.world, cur["rt"])
            change = None if cur["previous"] is None else _diff(sample, cur["previous"])
            cur["previous"] = sample
            cur["log"]["samples"].append({"tick": self.ticks, "change": None if change is None else round(change, 3)})
            cur["pairs"] = cur["pairs"] + 1 if change is not None and change < STABLE else 0
            if self.ticks >= MIN_TICKS and cur["pairs"] >= STABLE_PAIRS:
                self.finish_job(True)
                self.ticks = -1
            elif self.ticks >= self.max_ticks:
                self.finish_job(False)
        except Exception:  # noqa: BLE001
            self.fail()

    def capture(self):
        u.unregister_slate_post_tick_callback(self.handle)
        self.report["cvars"] = {name: u.SystemLibrary.get_console_variable_int_value(name)
                                for name in ("r.Nanite", "r.Nanite.ProjectEnabled", "sg.ShadowQuality", "r.Shadow.Virtual.Enable")}
        (Path(self.out_dir) / "streaming.json").write_text(json.dumps(self.report, indent=2) + "\n")
        try:
            script = HERE / "capture_lighting.py"
            sys.argv = [str(script)] + [a for a in self.argv if not a.startswith("--max-ticks=")] + ["--nanite=keep"]
            runpy.run_path(str(script), run_name="__main__")
        except Exception:  # noqa: BLE001
            return self.fail(unregister=False)
        u.log(f"LUNDEN_STREAMED_CAPTURE_OK {len(self.report['jobs'])} streamed views")
        u.SystemLibrary.quit_editor()

    def fail(self, unregister=True):
        if unregister and self.handle is not None:
            u.unregister_slate_post_tick_callback(self.handle)
        u.log_error("LUNDEN_STREAMED_CAPTURE_FAIL " + traceback.format_exc().replace("\n", " | "))
        if self.report["jobs"] and self.out_dir:
            (Path(self.out_dir) / "streaming.json").write_text(json.dumps(self.report, indent=2) + "\n")
        if self.world is not None and u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world() == self.world:
            u.EditorLoadingAndSavingUtils.new_blank_map(False)  # discard: nothing of the capture is saved
        u.SystemLibrary.quit_editor()


try:
    STREAMER = Streamer(sys.argv[1:])
    STREAMER.start()
except Exception:  # noqa: BLE001
    u.log_error("LUNDEN_STREAMED_CAPTURE_FAIL " + traceback.format_exc().replace("\n", " | "))
    u.SystemLibrary.quit_editor()
