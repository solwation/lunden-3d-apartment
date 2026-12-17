"""CPU checks of real capture code and ownership; stubs establish no native canopy pose."""
import ast
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
ROW = json.loads((HERE.parents[2] / "docs/verification/2403/parasol-contract.json").read_text())["parasols"][0]
sys.path.insert(0, str(HERE.parent / "python"))


def load_helper(unreal, name="capture_parasol"):
    with patch.dict(sys.modules, {"unreal": unreal}):
        spec = importlib.util.spec_from_file_location(f"{name}_under_test", HERE / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        self.u = Mock()
        self.driver, self.canopy, parent, component = [Mock() for _ in range(4)]
        self.component = component
        self.driver.get_path_name.return_value = "actual-driver"
        self.canopy.get_path_name.return_value = "actual-canopy"
        self.canopy.root_component = component
        component.get_owner.return_value = self.canopy
        self.canopy.get_component_by_class.return_value = component
        self.canopy.get_attach_parent_actor.return_value = parent
        parent.tags = [ROW["id"]]
        parent.get_path_name.return_value = "actual-parent"
        component.get_path_name.return_value = "actual-component"
        component.static_mesh.get_path_name.return_value = "original-mesh"
        component.get_editor_property.side_effect = {
            "relative_location": types.SimpleNamespace(x=1, y=2, z=3),
            "relative_scale3d": types.SimpleNamespace(x=4, y=5, z=6),
            "relative_rotation": types.SimpleNamespace(roll=7, pitch=8, yaw=9),
            "mobility": "original-mobility"}.__getitem__
        self.state = {"ParasolCanopy": None, "ParasolOpen": .37, "ParasolAuto": False, "ParasolReady": False,
                      "ParasolManual": False, "ParasolManualTarget": True, "ParasolManualAuto": False}
        self.driver.get_editor_property.side_effect = self.state.__getitem__
        self.driver.call_method.side_effect = lambda *args: self.state.update(ParasolCanopy=self.canopy)
        self.by_tag = {"patio:string-driver": [self.driver], ROW["mesh"]: [self.canopy]}
        self.u.GameplayStatics.get_all_actors_with_tag.side_effect = lambda world, tag: self.by_tag[tag]
        self.scalars = {"Month": 12.0, "Daylight": .5, "Overcast": .2}
        self.u.MaterialLibrary.get_scalar_parameter_value.side_effect = lambda world, collection, key: self.scalars[key]
        self.u.MaterialLibrary.get_vector_parameter_value.return_value = types.SimpleNamespace(r=8, g=9, b=.4)
        self.module = load_helper(self.u)

    def fixture(self):
        return self.module.CaptureParasol(object(), object(), copy.deepcopy([ROW]))

    def test_winter_summer_return_forwards_real_mpc_to_production_first_snap(self):
        capture = self.fixture()
        for month, height, cloud in [(12, .4, .2), (6, .7, 0), (12, .1, .9)]:
            self.scalars.update(Month=float(month), Overcast=cloud)
            self.u.MaterialLibrary.get_vector_parameter_value.return_value.b = height
            observed = capture.snap()
            self.driver.call_method.assert_called_with("AdvanceParasol", (0.0, month, height, cloud, True))
            self.assertEqual(observed["actual"]["controller"]["ParasolOpen"], .37)  # actual getter, no guessed target
            self.assertEqual(observed["actual"]["relativeScale"], [4, 5, 6])
            self.assertEqual(observed["actual"]["relativeRotationRollPitchYaw"], [7, 8, 9])
            self.assertEqual(observed["actual"]["mesh"], "original-mesh")
        self.assertIsNone(capture.initial["controller"]["ParasolCanopy"])
        self.assertFalse(capture.initial["controller"]["ParasolReady"])
        self.driver.set_editor_property.assert_not_called()
        self.component.set_editor_property.assert_not_called()

    def test_missing_duplicate_parent_and_mesh_bindings_are_rejected(self):
        for tag in self.by_tag:
            original = self.by_tag[tag]
            for value in ([], original * 2):
                self.by_tag[tag] = value
                with self.subTest(tag=tag, count=len(value)), self.assertRaises(RuntimeError): self.fixture()
            self.by_tag[tag] = original
        parent = self.canopy.get_attach_parent_actor.return_value
        parent.tags = ["foreign-parent"]
        with self.assertRaisesRegex(RuntimeError, "exported furniture parent"): self.fixture()
        parent.tags = [ROW["id"]]
        self.canopy.root_component = Mock()
        with self.assertRaisesRegex(RuntimeError, "mesh root"): self.fixture()

    def test_manual_uninitialized_inputs_and_wrong_resolved_canopy_fail(self):
        self.state["ParasolManual"] = True
        with self.assertRaisesRegex(RuntimeError, "manual parasol override"): self.fixture()
        self.state["ParasolManual"] = False
        capture = self.fixture()
        for key, value in [("Month", 0), ("Daylight", -1), ("Overcast", float("nan"))]:
            old = self.scalars[key];self.scalars[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(RuntimeError, "initialized UpdateSky"): capture.snap()
            self.scalars[key] = old
        self.driver.call_method.assert_not_called()
        self.driver.call_method.side_effect = lambda *args: self.state.update(ParasolCanopy=Mock())
        with self.assertRaisesRegex(RuntimeError, "different canopy"): capture.snap()


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name);(self.root / "Import").mkdir()
        (self.root / "Import/measurements.json").write_text(json.dumps({"furnishing": {"parasols": [ROW]}}))
        self.world, self.collection, self.events = Mock(), object(), []
        self.world.get_path_name.return_value = "owned-world"
        self.u = Mock()
        self.editor = self.u.get_editor_subsystem.return_value
        self.editor.get_editor_world.return_value = self.world
        self.u.EditorLoadingAndSavingUtils.load_map.return_value = self.world
        self.u.Paths.convert_relative_path_to_full.return_value = str(self.root)
        self.u.EditorAssetLibrary.list_assets.return_value = []
        self.u.SystemLibrary.get_engine_version.return_value = "CPU stub, no Unreal process"
        self.cvars = {}
        def set_cvar(world, command):
            name, value = command.split()
            self.cvars[name] = int(value)
        self.u.SystemLibrary.execute_console_command.side_effect = set_cvar
        self.u.SystemLibrary.get_console_variable_int_value.side_effect = lambda name: self.cvars.get(name, 0)
        self.u.load_asset.return_value = self.collection
        self.u.MaterialLibrary.get_scalar_parameter_value.return_value = 0.0  # (the shot report's RoomDim)
        sky, lamp, sun, skylight = [Mock() for _ in range(4)]
        self.sky, self.skylight = sky, skylight
        sky.tags, lamp.tags = ["lunden:sky"], ["lamp:test"]
        self.editor.get_all_level_actors.return_value = [sky, lamp]
        sun.get_name.return_value = "Sun"
        sun.intensity = 20
        sky.get_components_by_class.return_value = [sun]
        sky.get_component_by_class.return_value = skylight
        self.properties = {"DuskLight": .1, "SunDirection": types.SimpleNamespace(x=0, y=0, z=1)}
        sky.set_editor_property.side_effect = lambda key, value, *args: self.properties.update({key: value})
        sky.get_editor_property.side_effect = lambda key: self.properties.get(key, 0.0)
        lamp.get_editor_property.side_effect = lambda key: {"DuskOn": .3, "DuskOff": .4, "hidden": False}[key]
        self.u.MathLibrary.get_forward_vector.return_value = types.SimpleNamespace(x=0, y=0, z=-1)
        self.u.Vector.side_effect = lambda *args: args
        self.u.Rotator.side_effect = lambda **kwargs: kwargs
        self.seasons = Mock(loaded_levels=["complete-world-stub"])
        self.seasons.apply.side_effect = lambda date: self.event("season", list(date)) or []
        seasons_class = load_helper(self.u, "capture_world").CaptureSeasons
        frost_seasons = seasons_class.__new__(seasons_class)
        frost_seasons.world, frost_seasons.calendar = self.world, self.collection
        self.seasons.apply_frost.side_effect = frost_seasons.apply_frost
        self.parasol = Mock(initial={"controller": "initial readbacks"})
        self.parasol.snap.side_effect = lambda: self.event("parasol", self.properties["Month"]) or {"month": self.properties["Month"]}
        skylight.recapture_sky.side_effect = lambda: self.event("recapture", self.properties["Month"])
        self.render = Mock(side_effect=self.render_view)
        stubs = {"unreal": self.u,
                 "screenshot_level": types.SimpleNamespace(render_view=self.render, spawn=Mock()),
                 "prepare_nanite_materials": types.SimpleNamespace(static_mesh_editor=Mock()),
                 "capture_light": types.SimpleNamespace(game_bias=lambda sky: 0.0,
                     update_sky_for_capture=lambda *args: self.event("sky", self.properties["Month"]),
                     # (the real signatures, capture_light.py)
                     apply_coverings=lambda world, coverings, eye: self.event("coverings", self.properties["Month"]),
                     settle_furnishing_lights=lambda world, eye=None: self.event("lights", self.properties["Month"])),
                 "capture_world": types.SimpleNamespace(CaptureSeasons=lambda world: self.seasons),
                 "capture_parasol": types.SimpleNamespace(CaptureParasol=lambda *args: self.parasol)}
        # Execute the real module definitions; omit only its unconditional command-line invocation.
        tree = ast.parse((HERE / "capture_lighting.py").read_text())
        self.assertIsInstance(tree.body[-1], ast.Expr)
        self.assertEqual(tree.body[-1].value.func.id, "run")
        tree.body.pop()
        self.capture = types.ModuleType("capture_lighting_under_test")
        self.capture.__file__ = str(HERE / "capture_lighting.py")
        with patch.dict(sys.modules, stubs), patch.object(sys, "argv", ["capture_lighting.py"]):
            exec(compile(tree, self.capture.__file__, "exec"), self.capture.__dict__)
        self.scene = self.root / "scene.json"
        self.scene.write_text(json.dumps({"width": 640, "height": 360, "horizontalFov": 90,
            "cameras": [{"id": "patio", "xyz": [0, 0, 0], "pitch": 0, "yaw": 0}],
            "shots": [{"name": name, "camera": "patio", "date": date, "hour": 14,
                       "weather": "clear", "lamps": "none"} for name, date in
                      [("winter", [2026, 12, 24]), ("summer", [2026, 6, 21]), ("winter-return", [2026, 12, 24])]]}))

    def event(self, name, value): self.events.append((name, value))

    def render_view(self, *args, **kwargs):
        self.event("render", self.properties["Month"])
        return {"xyz": [0, 0, 0], "pitch": 0, "yaw": 0}

    def run_capture(self): self.capture.run(str(self.scene), str(self.root / "images"))

    def test_real_capture_orders_sky_season_snap_recapture_render_for_all_three_snapshots(self):
        self.run_capture()
        order = [name for name, month in self.events]
        for position, event in enumerate(order):
            if event == "render": self.assertEqual(order[position-3:position], ["lights", "parasol", "recapture"])
            if event == "sky": self.assertEqual(order[position-1], "coverings")  # #2751: before UpdateSky reads RoomDim
        self.assertEqual([month for name, month in self.events if name == "parasol"], [12, 6, 12])
        report = json.loads((self.root / "images/capture.json").read_text())
        self.assertEqual([shot["parasol"]["month"] for shot in report["shots"]], [12, 6, 12])
        self.assertEqual(report["parasolInitial"], self.parasol.initial)
        self.u.EditorLoadingAndSavingUtils.new_blank_map.assert_called_once_with(False)

    def test_shadow_profile_matches_game_and_cascades_are_explicit(self):
        # Read the same level number the settings menu passes to SetOverallScalabilityLevel.
        ui = ast.parse((HERE.parent / "python/build_ui.py").read_text(encoding="utf-8"))
        levels = next(ast.literal_eval(n.value) for n in ui.body if isinstance(n, ast.Assign)
                      and getattr(n.targets[0], "id", None) == "QUALITY_NAMES")
        ini = (HERE.parents[2] / "unreal/Lunden/Config/DefaultEngine.ini").read_text(encoding="utf-8")
        self.assertIn("r.Shadow.Virtual.Enable=1", ini.splitlines())
        for options, virtual in [({}, 1), ({"shadows": "cascades"}, 0)]:
            self.cvars.clear()
            self.capture.run(str(self.scene), str(self.root / "images"), **options)
            report = json.loads((self.root / "images/capture.json").read_text())
            self.assertEqual(report["cvars"]["sg.ShadowQuality"], levels.index("Hög"))
            self.assertEqual(report["cvars"]["r.Shadow.Virtual.Enable"], virtual)

    def test_rejected_shadow_setting_stops_before_render(self):
        self.u.SystemLibrary.get_console_variable_int_value.side_effect = lambda name: 0
        with self.assertRaisesRegex(RuntimeError, "shadow settings"):
            self.run_capture()
        self.render.assert_not_called()
        self.u.EditorLoadingAndSavingUtils.new_blank_map.assert_called_once_with(False)

    def test_final_capture_sets_frost_per_shot_before_rendering(self):
        scene = json.loads(self.scene.read_text())
        initial = scene["shots"][0]
        scene["shots"] = [{**initial, "name": name, **setting} for name, setting in
                          [("full", {"frost": 1}), ("half", {"frost": 0.5}), ("clear", {"frost": 0}), ("plain", {})]]
        self.scene.write_text(json.dumps(scene))
        current_frost, captured = 1.0, []

        def set_scalar(world, collection, name, value):
            nonlocal current_frost
            if name == "FrostCover":
                self.assertIs(world, self.world)
                self.assertIs(collection, self.collection)
                current_frost = value

        def render(*args, **kwargs):
            captured.append(current_frost)
            return self.render_view(*args, **kwargs)

        self.u.MaterialLibrary.set_scalar_parameter_value.side_effect = set_scalar
        self.render.side_effect = render
        self.run_capture()
        self.assertEqual(captured, [1.0, 0.5, 0.0, 0.0])
        report = json.loads((self.root / "images/capture.json").read_text())
        self.assertEqual([shot["frostCover"] for shot in report["shots"]], captured)

    def test_capture_failure_still_discards_only_its_loaded_world_and_never_logs_success(self):
        self.render.side_effect = RuntimeError("actual capture failure")
        with self.assertRaisesRegex(RuntimeError, "actual capture failure"): self.run_capture()
        self.u.EditorLoadingAndSavingUtils.new_blank_map.assert_called_once_with(False)
        self.assertFalse(any("LUNDEN_LIGHTING_CAPTURE_OK" in call.args[0] for call in self.u.log.call_args_list))

    def test_failed_map_load_never_discards_a_preexisting_world(self):
        self.u.EditorLoadingAndSavingUtils.load_map.return_value = None
        with self.assertRaisesRegex(RuntimeError, "Cannot load"): self.run_capture()
        self.u.EditorLoadingAndSavingUtils.new_blank_map.assert_not_called()

    def test_changed_world_and_failed_discard_are_explicit_errors(self):
        def changed_world(*args, **kwargs):
            self.editor.get_editor_world.return_value = object()
            return self.render_view(*args, **kwargs)
        self.render.side_effect = changed_world
        with self.assertRaisesRegex(RuntimeError, "refusing to discard another map"): self.run_capture()
        self.u.EditorLoadingAndSavingUtils.new_blank_map.assert_not_called()
        self.editor.get_editor_world.return_value = self.world
        self.render.side_effect = self.render_view
        self.u.EditorLoadingAndSavingUtils.new_blank_map.return_value = None
        with self.assertRaisesRegex(RuntimeError, "Cannot discard"): self.run_capture()


if __name__ == "__main__":
    unittest.main()
