"""Run with python3 under WSL. Exercise capture state, including descriptors which exist without a loaded ULevel."""
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

with patch.dict(sys.modules, {"unreal": Mock()}):
    import capture_world as capture


def object_in_package(package):
    obj = Mock()
    obj.get_outermost.return_value.get_name.return_value = package
    return obj


class CaptureWorldTest(unittest.TestCase):
    def setUp(self):
        self.unreal = capture.u
        self.world = object_in_package(capture.MANIFEST["map"])
        self.packages = [e["package"] for e in capture.MANIFEST["levels"]]
        self.streams = {}
        self.levels = []
        for package in self.packages:
            level = object_in_package(package)
            stream = Mock()
            stream.get_world_asset_package_f_name.return_value = package
            stream.get_loaded_level.return_value = level
            stream.is_level_visible.return_value = True
            self.streams[package] = stream
            self.levels.append(level)
        self.unreal.EditorLevelUtils.get_levels.side_effect = lambda world: self.levels if world is self.world else []
        self.unreal.GameplayStatics.get_streaming_level.side_effect = lambda world, p: self.streams.get(p)
        self.vegetation = next(p for p in self.packages if "VegetationWorld" in p)

    def test_requires_visible_loaded_objects_in_the_capture_world(self):
        self.assertEqual(capture.loaded_capture_levels(self.world), self.packages)
        for missing in self.packages:
            with self.subTest(package=missing):
                stream = self.streams.pop(missing)
                with self.assertRaisesRegex(RuntimeError, missing):
                    capture.loaded_capture_levels(self.world)
                self.streams[missing] = stream

        stream = self.streams[self.vegetation]
        real = stream.get_loaded_level.return_value
        for invalid, reason in [(None,"not loaded"), (object_in_package(self.vegetation),"not loaded")]:
            with self.subTest(reason=reason):
                stream.get_loaded_level.return_value = invalid
                with self.assertRaisesRegex(RuntimeError, reason):
                    capture.loaded_capture_levels(self.world)
        stream.get_loaded_level.return_value = real
        stream.is_level_visible.return_value = False
        with self.assertRaisesRegex(RuntimeError, "hidden"):
            capture.loaded_capture_levels(self.world)
        stream.is_level_visible.return_value = True
        stream.get_world_asset_package_f_name.return_value = "/Game/Elsewhere/" + self.vegetation.rsplit("/",1)[1]
        with self.assertRaisesRegex(RuntimeError, "missing streaming level"):
            capture.loaded_capture_levels(self.world)

    def test_all_composed_capture_entry_points_reject_stale_vegetation(self):
        self.streams[self.vegetation].get_loaded_level.return_value = None
        sky = Mock(tags=["lunden:sky"])
        subsystem = self.unreal.get_editor_subsystem.return_value
        subsystem.get_editor_world.return_value = self.world
        self.unreal.EditorLoadingAndSavingUtils.load_map.return_value = self.world
        subsystem.get_all_level_actors.return_value = [sky]
        render = Mock()
        stubs = {"unreal": self.unreal, "capture_world": capture, "capture_pilot": Mock(),
                 "screenshot_level": render, "prepare_nanite_materials": Mock()}
        with tempfile.TemporaryDirectory() as folder, patch.dict(sys.modules, stubs):
            scene = Path(folder) / "scene.json"
            scene.write_text('{"cameras":[]}')
            output = Path(folder) / "shots"
            for script in ("capture_lighting", "capture_l1007", "capture_exterior", "capture_vegetation",
                           "capture_entrances", "capture_seasons"):
                path = Path(__file__).with_name(script+".py")
                args = [str(output)] if script == "capture_entrances" else [str(scene),str(output)]
                with self.subTest(script=script), patch.object(sys, "argv", [str(path),*args]):
                    with self.assertRaisesRegex(RuntimeError, self.vegetation):
                        runpy.run_path(str(path))
            self.assertFalse(output.exists())
            render.render_view.assert_not_called()

    def test_applies_each_date_and_preserves_other_lamp_visibility(self):
        # Model only editor state here. The real Blueprint owns the date/hour
        # predicates; these independent boundary answers check their arguments
        # and the capture's use of them, without invoking gameplay ApplySeason.
        def actor(name, window=None, *, lamp=False, editor_hidden=False, hidden=False):
            tags = ["seasonal"]
            if window:
                tags += [f"seasonFrom:{window[0]}", f"seasonTo:{window[1]}"]
            obj = Mock(name=name, tags=tags)
            state = {"hidden": hidden}
            obj.get_editor_property.side_effect = state.__getitem__
            obj.set_actor_hidden_in_game.side_effect = lambda value: state.update(hidden=value)
            obj.get_component_by_class.return_value = object() if lamp else None
            obj.is_temporarily_hidden_in_editor.return_value = editor_hidden
            return obj

        winter, summer = (1201, 106), (501, 930)
        tree = actor("tree", winter)
        bulb = actor("bulb", winter, lamp=True)
        hidden_bulb = actor("already hidden bulb", winter, lamp=True, editor_hidden=True)
        armchair = actor("armchair", summer)
        beers = actor("timed beers", summer)
        beers.tags += ["seasonHourFrom:17", "seasonHourTo:23"]
        untagged = actor("missing window", hidden=True)
        actors = [tree, bulb, hidden_bulb, armchair, beers, untagged]
        self.unreal.GameplayStatics.get_all_actors_with_tag.return_value = actors
        component = self.unreal.new_object.return_value
        properties = {"Hour": 14}
        component.get_editor_property.side_effect = properties.__getitem__
        component.set_editor_property.side_effect = lambda key, value: properties.update({key: value})
        winter_dates = {(12, 1), (12, 24), (1, 6)}
        known_dates = winter_dates | {(11, 30), (1, 7), (6, 21)}
        hour_answers = {16: False, 17: True, 18: True, 22: True, 23: False}
        predicate_calls = []

        def predicate(event, args):
            if event == "TagValue":
                obj, prefix = args
                values = [int(tag[len(prefix):]) for tag in obj.tags if tag.startswith(prefix)]
                return (values[0], True) if values else (0, False)
            predicate_calls.append((event, args))
            if event == "InSeason":
                year, month, day, first, last = args
                self.assertEqual(year, 2026)
                self.assertIn((month, day), known_dates)
                self.assertIn((first, last), (winter, summer))
                return (month, day) in winter_dates if (first, last) == winter else (month, day) == (6, 21)
            self.assertEqual(event, "InHours")  # rejects ApplySeason/ApplySeasonAt and other gameplay calls
            hour, first, last = args
            self.assertEqual((first, last), (17, 23))
            self.assertIs(type(hour), int)
            return hour_answers[hour]

        component.call_method.side_effect = predicate
        seasons = capture.CaptureSeasons(self.world)
        for month, day, hour in [(6, 21, 16.9), (12, 24, 22), (1, 6, 22), (1, 7, 22),
                                 (11, 30, 22), (12, 1, 22), (6, 21, 17.9), (6, 21, 22.9),
                                 (6, 21, 23), (6, 21, None), (6, 21, 18), (6, 21, 16)]:
            with self.subTest(month=month, day=day, hour=hour):
                predicate_calls.clear()
                writes = component.set_editor_property.call_count
                winter_hidden = (month, day) not in winter_dates
                summer_hidden = (month, day) != (6, 21)
                expected = ([tree, bulb, hidden_bulb] if winter_hidden else [])
                if summer_hidden:
                    expected += [armchair, beers]
                elif hour is None or int(hour) in (16, 23):
                    expected += [beers]
                expected += [untagged]
                self.assertEqual(seasons.apply([2026, month, day], hour), expected)
                self.unreal.MaterialLibrary.set_scalar_parameter_value.assert_called_with(
                    self.world, seasons.calendar, "Month", float(month))
                bulb.set_is_temporarily_hidden_in_editor.assert_called_with(winter_hidden)
                hidden_bulb.set_is_temporarily_hidden_in_editor.assert_called_with(True)
                self.assertEqual(component.set_editor_property.call_count, writes + (hour is not None))
                effective_hour = 23 if hour is None else int(hour)
                self.assertEqual([args for event, args in predicate_calls if event == "InHours"],
                                 [] if summer_hidden else [(effective_hour, 17, 23)])
                self.assertIn(("InSeason", (2026, month, day, *winter)), predicate_calls)
                self.assertIn(("InSeason", (2026, month, day, *summer)), predicate_calls)
        untagged.set_actor_hidden_in_game.assert_not_called()
        for obj in actors:
            obj.call_method.assert_not_called()
            obj.set_actor_enable_collision.assert_not_called()
            obj.set_editor_property.assert_not_called()


if __name__ == "__main__":
    unittest.main()
