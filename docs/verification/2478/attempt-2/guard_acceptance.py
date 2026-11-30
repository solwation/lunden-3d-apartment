"""Private #2542 hooks in the single #2478 attempt; no entrypoint, saves or pictures."""
import contextlib
import datetime
import hashlib
import importlib
import json
from pathlib import Path
import time

import unreal as u

GUARD_SHA256 = "d9456ada0190443782f81cb563344cc93273da7cd925d17756eb3811eb503996"


class GuardAcceptance:
    def __init__(self, source, output, contract):
        self.source, self.output, self.contract = Path(source).resolve(), Path(output).resolve(), contract
        assert self.source == Path(contract["sourceRoot"]).resolve()
        self.path = self.output / "guard-acceptance-2542.json"
        assert self.output.is_dir() and not self.path.exists(), "Never overwrite another acceptance attempt"
        self.capture = importlib.import_module("capture_light")
        imports = []
        for module, relative in ((self.capture, "tests/capture_light.py"),
                                 (self.capture.capture_pilot, "python/capture_pilot.py"),
                                 (importlib.import_module("capture_world"), "tests/capture_world.py")):
            path = Path(module.__file__).resolve()
            assert path == self.source / "tools/unreal-engine" / relative, path
            imports.append({"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        assert imports[0]["sha256"] == GUARD_SHA256, imports[0]
        self.result = {"issue": 2542, "completed": False, "beforeACompleted": False, "afterBCompleted": False,
                       "sourceBase": contract["sourceBase"], "worldSource": contract["worldSource"],
                       "worldFreshnessClaim": "Frozen historical a04 world; not current-main canonical import",
                       "imports": imports, "helperSha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                       "engine": u.SystemLibrary.get_engine_version(), "phases": [], "negativeControls": [],
                       "vegetationNegative": "Skipped: unrelated to #2542; avoid extra world mutation",
                       "budget": "Included in the same 900 s total; no extension or retry"}
        self.persist()

    def persist(self):
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.result, indent=2) + "\n")
        temporary.replace(self.path)

    @contextlib.contextmanager
    def phase(self, name):
        row = {"name": name, "startedUtc": datetime.datetime.now(datetime.timezone.utc).isoformat()}
        self.result["phases"].append(row)
        started = time.monotonic()
        self.persist()
        try:
            yield
        except BaseException as error:
            row["error"] = repr(error)
            raise
        finally:
            row["seconds"] = time.monotonic() - started
            row["finishedUtc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            self.persist()

    def snapshot(self, world, light):
        counts = self.capture.count_lights(world, light)
        bindings, _ = self.capture.light_roles(light)
        counts["componentReadbacks"] = [
            {"role": role, "owner": owner.get_path_name(), "component": component.get_path_name(),
             "actualOwner": component.get_owner().get_path_name(), "visible": bool(component.is_visible()),
             "intensity": float(component.intensity)} for role, owner, component in bindings]
        if isinstance(light, self.capture.MapLight):
            counts["mapSettings"] = {key: light.sky.get_editor_property(key) for key in
                                     ("UseClock", "TimeScale", "Year", "Month", "Day", "Hour", "Rain", "Snow",
                                      "Wet", "CloudOffsetX", "CloudOffsetY")}
        return counts

    def restore_day(self, world, rig):
        c = self.contract
        rig.use("day", self.capture.VIEWS["lighting"]["day"], date=c["date"])
        expected = {"UseClock": False, "TimeScale": 0.0, "Year": c["date"][0], "Month": c["date"][1],
                    "Day": c["date"][2], "Hour": c["hour"], **c["weather"]}
        assert set(c["weather"]) == {"Rain", "Snow", "Wet", "CloudOffsetX", "CloudOffsetY"}
        for key, value in expected.items():
            rig.sky.set_editor_property(key, value, u.PropertyAccessChangeNotifyMode.NEVER)
        self.capture.update_sky_for_capture(world, rig.sky)
        self.capture.settle_furnishing_lights(world)
        rig.skylight.recapture_sky()
        actual = {key: rig.sky.get_editor_property(key) for key in expected}
        self.result["restoredMapSettings"] = actual
        assert actual == expected, (actual, expected)
        self.result["restoredMapCounts"] = self.snapshot(world, rig)
        self.result["mapDayRestored"] = True

    def foreign_negative(self, world, rig, actor_class, component_class):
        actors = u.get_editor_subsystem(u.EditorActorSubsystem)
        row = {"requestedClass": actor_class.__name__, "rejected": False, "destroyed": False}
        self.result["negativeControls"].append(row)
        owned = None
        try:
            owned = actors.spawn_actor_from_class(actor_class, u.Vector(0, 0, 2000))
            assert owned is not None, "Failed to create owned negative-control actor"
            row["actor"] = owned.get_path_name()
            row["actualClass"] = owned.get_class().get_path_name()
            owned.set_actor_label(rig.sky.get_actor_label())
            row["label"] = owned.get_actor_label()
            assert row["label"] == rig.sky.get_actor_label() and owned != rig.sky
            component = owned.get_component_by_class(component_class)
            assert component is not None and component.get_owner() == owned
            component.set_intensity(1.0)
            component.set_visibility(True)
            row.update(component=component.get_path_name(), owner=component.get_owner().get_path_name(),
                       visible=bool(component.is_visible()), intensity=float(component.intensity))
            assert row["visible"] and row["intensity"] > 0
            assert owned in u.GameplayStatics.get_all_actors_of_class(world, u.Actor)
            try:
                self.capture.count_lights(world, rig)
            except RuntimeError as error:
                row["guardError"] = str(error)
                assert "extra components" in str(error) and f"{row['label']}.{component.get_name()}" in str(error)
                row["rejected"] = True
            else:
                raise AssertionError("Capture guard accepted a foreign emitting light")
        except BaseException as error:
            row["error"] = repr(error)
            raise
        finally:
            try:
                if owned is not None:
                    row["destroyReturned"] = bool(actors.destroy_actor(owned))
                    row["absentFromWorld"] = owned not in u.GameplayStatics.get_all_actors_of_class(world, u.Actor)
                    row["destroyed"] = row["destroyReturned"] and row["absentFromWorld"]
                    assert row["destroyed"], "Failed to destroy exact owned negative-control actor"
            except BaseException as error:
                row["cleanupError"] = repr(error)
                raise
            finally:
                self.persist()

    def before_a(self, world, rig):
        with self.phase("map-before-A"):
            assert not self.result["beforeACompleted"] and isinstance(rig, self.capture.MapLight)
            assert u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world() == world
            self.result["mapDayRestored"] = False
            try:
                self.result["mapPreUse"] = self.snapshot(world, rig)
                for preset in ("day", "evening"):
                    rig.use(preset, self.capture.VIEWS["lighting"][preset], date=self.contract["date"])
                    self.result["map" + preset.title()] = self.snapshot(world, rig)
                    self.persist()
                self.restore_day(world, rig)
                for actor_class, component_class in ((u.DirectionalLight, u.DirectionalLightComponent),
                                                     (u.SkyLight, u.SkyLightComponent)):
                    self.foreign_negative(world, rig, actor_class, component_class)
            finally:
                self.result["mapDayRestored"] = False
                self.restore_day(world, rig)
            self.result["beforeACompleted"] = True

    def after_b(self):
        with self.phase("pilot-after-B-and-geometry"):
            assert self.result["beforeACompleted"] and not self.result["afterBCompleted"]
            assert u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/Pilot_L1007")
            world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
            light = self.capture.light_for(world)
            assert isinstance(light, self.capture.PilotRig)
            for preset in ("day", "evening"):
                light.use(preset, self.capture.VIEWS["lighting"][preset])
                counts = self.snapshot(world, light)
                self.result["pilot" + preset.title()] = counts
                self.persist()
                assert (counts["directional"], counts["surfaceDirectional"],
                        counts["atmosphereDirectional"], counts["sky"]) == (1, 1, 0, 1)
            self.result["afterBCompleted"] = self.result["completed"] = True
            # The owning #2478 fixture's outer finally discards this unsaved map, even on failure.
