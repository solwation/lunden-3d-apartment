"""CPU regression checks of the actual capture-light guard; no Unreal/editor startup."""
import ast
import copy
import importlib.util
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DIRECTIONAL, SKY = object(), object()
u = types.SimpleNamespace(Actor=object, DirectionalLightComponent=DIRECTIONAL, SkyLightComponent=SKY)
u.GameplayStatics = types.SimpleNamespace(get_all_actors_of_class=lambda world, cls: world.actors)
with patch.dict(sys.modules, {"unreal": u, "capture_pilot": types.SimpleNamespace(LABEL="Lunden Pilot "),
                              "capture_world": types.SimpleNamespace(CaptureSeasons=object)}):
    spec = importlib.util.spec_from_file_location("capture_light_under_test", HERE / "capture_light.py")
    capture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(capture)

# Independent published real-component readbacks, not constants copied from the new guard.
REAL_ATMOSPHERE = json.loads((ROOT / "docs/verification/2398/linux-split/canonical-lighting-result.json").read_text())["sun"][0]["sunAtmosphere"]


class Component:
    def __init__(self, owner, name, kind, intensity=1.0, properties=None):
        self.owner, self.name, self.kind, self.intensity = owner, name, kind, intensity
        self.properties = copy.deepcopy(properties or {})
        self.visible = True
        owner.components.append(self)

    def get_name(self): return self.name
    def get_owner(self): return self.owner
    def get_path_name(self): return self.owner.get_path_name() + "." + self.name
    def is_visible(self): return self.visible
    def get_editor_property(self, name): return self.properties[name]


class Actor:
    def __init__(self, label, object_path):
        self.label, self.path, self.components = label, object_path, []

    def get_actor_label(self): return self.label
    def get_path_name(self): return self.path
    def get_components_by_class(self, cls): return [c for c in self.components if c.kind is cls]


class World:
    def __init__(self, name, actors): self.name, self.actors = name, actors
    def get_name(self): return self.name


def map_fixture(sun=20.0, moon=0.0):
    owner = Actor("Lunden Sky", "/Game/Lighting.RealSky")
    properties = {k: v for k, v in REAL_ATMOSPHERE.items()
                  if k not in ("lightingChannels", "linearRGB", "intensity", "directionVsDirectDeg")}
    properties["lighting_channels"] = types.SimpleNamespace(**dict(zip(("channel0", "channel1", "channel2"), REAL_ATMOSPHERE["lightingChannels"])))
    components = {"Sun": Component(owner, "Sun", DIRECTIONAL, sun),
                  "Moon": Component(owner, "Moon", DIRECTIONAL, moon),
                  "SunAtmosphere": Component(owner, "SunAtmosphere", DIRECTIONAL, sun, properties),
                  # #2462: the shadowless specular-only fill; off in these fixtures, so the counts stay as before
                  "Fill": Component(owner, "Fill", DIRECTIONAL, 0.0, {"cast_shadows": False, "diffuse_scale": 0.0}),
                  "SkyLight": Component(owner, "SkyLight", SKY)}
    light = capture.MapLight.__new__(capture.MapLight)
    light.sky = owner
    return World("L_Lunden", [owner]), light, components


def pilot_fixture():
    sun, sky, ambient = [Actor("Lunden Pilot " + n, "/Game/Pilot." + n) for n in ("Sun", "Sky", "Ambient")]
    Component(sun, "LightComponent0", DIRECTIONAL, 8.0)
    Component(sky, "SkyLightComponent0", SKY, 0.8)
    world = World("Pilot_L1007", [sun, sky, ambient])
    return world, capture.PilotRig(world.actors)


class CaptureLightTest(unittest.TestCase):
    def test_published_atmosphere_role_still_matches_canonical_function_contract(self):
        tree = ast.parse((HERE / "test_lighting.py").read_text())
        function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "sun_roles")
        expected = next(ast.literal_eval(n.value) for n in function.body if isinstance(n, ast.Assign)
                        and any(isinstance(t, ast.Name) and t.id == "expected" for t in n.targets))
        self.assertEqual(capture.ATMOSPHERE_ONLY, expected)
        self.assertTrue(all(REAL_ATMOSPHERE[key] == value for key, value in expected.items()))

    def test_pre_use_overlap_and_day_evening_keep_honest_total_and_role_counts(self):
        for label, sun, moon, total, surface, atmosphere in [
                ("pre-use overlap", 20, .25, 3, 2, 1), ("day", 20, 0, 2, 1, 1), ("evening", 0, .25, 1, 1, 0)]:
            with self.subTest(phase=label):
                world, light, components = map_fixture(sun, moon)
                result = capture.count_lights(world, light)
                self.assertEqual((result["directional"], result["surfaceDirectional"], result["atmosphereDirectional"], result["sky"]),
                                 (total, surface, atmosphere, 1))
                self.assertEqual(result["roles"]["SunAtmosphere"]["component"], components["SunAtmosphere"].get_path_name())
                self.assertEqual(result["atmosphereRole"]["lightingChannels"], [False, False, False])

    def test_every_unsafe_atmosphere_property_is_rejected(self):
        for key, original in capture.ATMOSPHERE_ONLY.items():
            with self.subTest(property=key):
                world, light, components = map_fixture()
                components["SunAtmosphere"].properties[key] = not original if isinstance(original, bool) else 1
                with self.assertRaisesRegex(RuntimeError, "not atmosphere-only"):
                    capture.count_lights(world, light)
        for channel in ("channel0", "channel1", "channel2"):
            with self.subTest(channel=channel):
                world, light, components = map_fixture()
                setattr(components["SunAtmosphere"].properties["lighting_channels"], channel, True)
                with self.assertRaisesRegex(RuntimeError, "not atmosphere-only"):
                    capture.count_lights(world, light)

    def test_foreign_emitters_are_rejected_even_with_matching_actor_component_labels(self):
        for kind, name in [(DIRECTIONAL, "Sun"), (DIRECTIONAL, "SunAtmosphere"), (SKY, "SkyLight")]:
            with self.subTest(component=name):
                world, light, _ = map_fixture()
                foreign = Actor("Lunden Sky", "/Game/Lighting.ForeignSky")
                Component(foreign, name, kind)
                world.actors.append(foreign)
                with self.assertRaisesRegex(RuntimeError, "extra components"):
                    capture.count_lights(world, light)

    def test_duplicate_or_renamed_components_on_the_allowed_sky_are_rejected(self):
        for kind, name in [(DIRECTIONAL, "Sun"), (DIRECTIONAL, "SunAtmosphere"),
                           (DIRECTIONAL, "ExtraSun"), (SKY, "SkyLight")]:
            with self.subTest(component=name):
                world, light, _ = map_fixture()
                Component(light.sky, name, kind)
                with self.assertRaises(RuntimeError): capture.count_lights(world, light)
        world, light, components = map_fixture()
        components["SunAtmosphere"].name = "RenamedProxy"
        with self.assertRaisesRegex(RuntimeError, "directional roles"):
            capture.count_lights(world, light)

    def test_actual_component_owner_is_checked_even_if_listing_actor_is_allowed(self):
        world, light, components = map_fixture()
        components["SunAtmosphere"].owner = Actor("Lunden Sky", "/Game/Lighting.ForeignOwner")
        with self.assertRaisesRegex(RuntimeError, "UObject owner"):
            capture.count_lights(world, light)

    def test_missing_or_nonemitting_required_lights_do_not_pass(self):
        for role in ("SunAtmosphere", "SkyLight"):
            world, light, components = map_fixture()
            light.sky.components.remove(components[role])
            with self.subTest(missing=role), self.assertRaises(RuntimeError): capture.count_lights(world, light)
        for hidden in (False, True):
            world, light, components = map_fixture(0, 0)
            if hidden: components["SkyLight"].visible = False
            with self.assertRaisesRegex(RuntimeError, "unexpected lighting"):
                capture.count_lights(world, light)

    def test_inactive_foreign_components_keep_the_existing_emission_rule(self):
        world, light, _ = map_fixture()
        foreign = Actor("Unused", "/Game/Lighting.Unused")
        Component(foreign, "Zero", DIRECTIONAL, 0)
        Component(foreign, "Hidden", SKY).visible = False
        world.actors.append(foreign)
        self.assertEqual(capture.count_lights(world, light)["directional"], 2)

    def test_pilot_day_evening_still_have_exactly_its_original_sun_and_sky(self):
        for sun_power, sky_power in [(8.0, .8), (.25, .06)]:
            world, light = pilot_fixture()
            light.rig["Sun"].components[0].intensity = sun_power
            light.rig["Sky"].components[0].intensity = sky_power
            result = capture.count_lights(world, light)
            self.assertEqual((result["directional"], result["surfaceDirectional"], result["atmosphereDirectional"], result["sky"]), (1, 1, 0, 1))
            self.assertNotIn("atmosphereRole", result)

    def test_pilot_has_no_atmosphere_exception_or_cross_owner_light_allowance(self):
        for kind, same_label in [(DIRECTIONAL, "Sun"), (SKY, "Sky")]:
            world, light = pilot_fixture()
            duplicate = Actor("Lunden Pilot " + same_label, "/Game/Pilot.Foreign")
            Component(duplicate, "LightComponent0", kind)
            world.actors.append(duplicate)
            with self.subTest(foreign=kind), self.assertRaisesRegex(RuntimeError, "extra components"):
                capture.count_lights(world, light)
        world, light = pilot_fixture()
        Component(light.rig["Sky"], "SunAtmosphere", DIRECTIONAL)
        with self.assertRaisesRegex(RuntimeError, "extra components"):
            capture.count_lights(world, light)
        world, light = pilot_fixture()
        Component(light.rig["Sun"], "SecondSun", DIRECTIONAL)
        with self.assertRaisesRegex(RuntimeError, "exactly one"):
            capture.count_lights(world, light)


if __name__ == "__main__":
    unittest.main()
