"""#2439: execute emitted Blueprint math against the actual web flash code, without UE.

The tiny arithmetic graph below evaluates the real Expr output, including its select
nodes at discontinuities. It does not stand in for native Blueprint compilation/PIE.
"""
import ast
import json
import math
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "tools/unreal-engine/python/build_lighting.py"


def constant_source(text, name):
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError("Missing source constant " + name)


# Inputs LIGHT got after the fixture was recorded, at the value that leaves its recorded outputs alone: no real cloud cover
# (#2608), no fill reflex (#2462), not under the garage (CameraUnder), no blinds drawn (#2751).
MIST = constant_source(SOURCE.read_text(), "MIST")
LATER = {"WeatherOvercast": -1.0, "FillOvercast": 0.0, "FillClear": 0.0, "CameraUnder": 0.0, "RoomDim": 0.0,
         "CameraZ": 162.0, "CloudTopCm": MIST["cloudTopCm"], "CloudFadeCm": MIST["cloudFadeCm"], "MistNearCm": MIST["nearCm"],
         "Mist": 0.0, "MistFog": 0.03, "MistTint": 0.55}  # (#2772: no valley mist)


class Node:
    def __init__(self, name, pins):
        self.name, self.pins = name.rsplit(":", 1)[-1], pins


class Graph:
    def call(self, name):
        return Node(name, {})


def resolve(value):
    if not isinstance(value, tuple):
        return value
    node, _ = value
    p = {k: resolve(v) for k, v in node.pins.items()}
    ops = {
        "Add_DoubleDouble": lambda: p["A"] + p["B"],
        "Subtract_DoubleDouble": lambda: p["A"] - p["B"],
        "Multiply_DoubleDouble": lambda: p["A"] * p["B"],
        "Divide_DoubleDouble": lambda: p["A"] / p["B"],
        "Greater_DoubleDouble": lambda: p["A"] > p["B"],
        "GreaterEqual_DoubleDouble": lambda: p["A"] >= p["B"],
        "Less_DoubleDouble": lambda: p["A"] < p["B"],
        "LessEqual_DoubleDouble": lambda: p["A"] <= p["B"],
        "SelectFloat": lambda: p["A"] if p["bPickA"] else p["B"],
        "FMin": lambda: min(p["A"], p["B"]),
        "FMax": lambda: max(p["A"], p["B"]),
        "FClamp": lambda: min(p["Max"], max(p["Min"], p["Value"])),
        "Loge": lambda: math.log(p["A"]),
        "Exp": lambda: math.exp(p["A"]),
        "MultiplyMultiply_FloatFloat": lambda: p["Base"] ** p["Exp"],
    }
    return ops[node.name]()


def emitter():
    node = next(n for n in ast.parse(SOURCE.read_text()).body if isinstance(n, ast.ClassDef) and n.name == "Expr")
    env = {"ast": ast, "math": math,
           "constant": lambda node, pin, text: node.pins.__setitem__(pin, float(text)),
           "connect": lambda src, output, node, pin: node.pins.__setitem__(pin, (src, output))}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), env)
    return env["Expr"]


class SkyWeatherSourceTests(unittest.TestCase):
    def test_emitted_envelope_matches_actual_weather_update(self):
        # Run the actual unchanged Weather.update fragment, including boundary choices.
        script = """
const fs=require('node:fs');
const text=fs.readFileSync('src/weather.js','utf8');
const start=text.indexOf('const ft = this.flashT;');
const end=text.indexOf('this.day.flash = this.flash;',start);
if(start<0||end<0)throw Error('Actual flash code not found');
const evaluate=new Function(text.slice(start,end)+'return this.flash;');
const times=[0,.069999,.07,.139999,.14,.219999,.22,.221,.5,1.5,1.50001,9];
console.log(JSON.stringify([.35,.675,1].flatMap(k=>times.map(t=>({t,k,flash:evaluate.call({flashT:t,flashK:k})})))));
"""
        rows = json.loads(subprocess.check_output(["node", "-e", script], cwd=ROOT, text=True))
        Expr = emitter()
        for row in rows:
            expression = Expr(Graph(), {"FlashT": row["t"], "FlashK": row["k"]})
            actual = resolve(expression.run(constant_source(SOURCE.read_text(), "FLASH"))["flash"])
            self.assertAlmostEqual(actual, row["flash"], places=14, msg=str(row))
        self.assertEqual(len(rows), 36)

    def test_flash_reaches_shared_diffuse_lighting(self):
        fixture = json.loads((Path(__file__).with_name("fixtures") / "sky-weather-no-flash.json").read_text())
        Expr = emitter()
        code = SOURCE.read_text()
        for row in fixture["cases"]:
            params = {**LATER, **row["inputs"]}
            base = Expr(Graph(), params).run(constant_source(code, "LIGHT"))
            day, exposure = resolve(base["day"]), resolve(base["expo"])
            hemi = 1 + (params["HemiNight"] - 1) * (1 - day)
            flash_gain = params["FlashLight"] * (0.4 + params["HemiShare"] * hemi) * exposure
            for strength in (.35, .675, 1.0):
                values = Expr(Graph(), {**params, "flash": strength}).run(constant_source(code, "LIGHT"))
                fill = resolve(values["fill"])
                self.assertGreater(fill, resolve(base["fill"]))
                self.assertAlmostEqual(fill - resolve(base["fill"]), flash_gain * strength)

    def test_no_flash_preserves_every_existing_light_output(self):
        fixture = json.loads((Path(__file__).with_name("fixtures") / "sky-weather-no-flash.json").read_text())
        Expr = emitter()
        for row in fixture["cases"]:
            after = Expr(Graph(), {**LATER, **row["inputs"]}).run(constant_source(SOURCE.read_text(), "LIGHT"))
            for key, expected in row["expected"].items():
                self.assertEqual(resolve(after[key]), expected, key)

    def test_fill_garage_camera_and_blinds(self):
        """The later inputs do what they say: the fill reflex follows the clear sky (#2462), the garage camera takes the
        daylight exposure away (CameraUnder) and drawn blinds take the room's daylight but not the sun outside (#2751)."""
        fixture = json.loads((Path(__file__).with_name("fixtures") / "sky-weather-no-flash.json").read_text())
        Expr, light = emitter(), constant_source(SOURCE.read_text(), "LIGHT")
        row = fixture["cases"][0]["inputs"]  # a clear day: day = clear = 1

        def run(**change):
            values = Expr(Graph(), {**LATER, **row, **change}).run(light)
            return {k: resolve(v) for k, v in values.items()}
        base = run()
        self.assertEqual((base["day"], base["clear"], base["fillLux"], base["cameraRatio"]), (1, 1, 0, row["ExpRatio"]))
        filled = run(FillOvercast=0.2, FillClear=0.5)
        self.assertAlmostEqual(filled["fillLux"], row["SunLux"] / row["SunClear"] * 0.5, places=12)
        self.assertAlmostEqual(run(FillOvercast=0.2, FillClear=0.5, Rain=1.0)["fillLux"], row["SunLux"] / row["SunClear"] * 0.2, places=12)
        garage = run(CameraUnder=1.0)
        self.assertAlmostEqual(garage["cameraRatio"], 1, places=12)
        self.assertAlmostEqual(garage["expoW"], 0, places=12)
        self.assertEqual(garage["fill"], base["fill"])
        drawn = run(RoomDim=1.0, FillClear=0.5)
        self.assertEqual(drawn["fillLux"], 0)
        self.assertAlmostEqual(drawn["hemi"], row["NightAmbient"], places=12)
        self.assertAlmostEqual(drawn["ambient"], row["NightAmbient"] * 0.5, places=12)
        self.assertEqual((drawn["sunOut"], drawn["windowSky"]), (base["sunOut"], base["windowSky"]))

    def test_valley_mist_pulls_the_fog_in(self):
        """#2772: daycycle.js with valleymist.js mistFog: the fog's far distance falls exponentially to VALLEY_MIST.fog.far by
        day.mist (Unreal: the density rises exponentially to MistFog, the 80 m density) and the fog greys towards the mist."""
        fixture = json.loads((Path(__file__).with_name("fixtures") / "sky-weather-no-flash.json").read_text())
        Expr, light = emitter(), constant_source(SOURCE.read_text(), "LIGHT")
        row = {**LATER, **fixture["cases"][0]["inputs"]}  # a clear day

        def run(**change):
            return {k: resolve(v) for k, v in Expr(Graph(), {**row, **change}).run(light).items()}
        base, half, full = run(), run(Mist=0.5), run(Mist=1.0)
        self.assertAlmostEqual(full["fog"], row["MistFog"], places=12)
        self.assertAlmostEqual(half["fog"], math.sqrt(base["fog"] * row["MistFog"]), places=12)
        self.assertAlmostEqual(full["grey"], row["FogGrey"] * (0.12 + 0.88 * base["day"]) * 0.55, places=9)
        source = """import {SKYLAYER, VALLEY_MIST} from './src/config.js';
console.log(JSON.stringify([VALLEY_MIST.fog.near, SKYLAYER.top, SKYLAYER.fade]))"""
        metres = json.loads(subprocess.check_output(["node", "--input-type=module", "-e", source], cwd=ROOT, text=True))
        self.assertEqual([MIST[k] for k in ("nearCm", "cloudTopCm", "cloudFadeCm")], [value * 100 for value in metres])
        for height, reference in ((19000, full), (20500, half), (22000, base), (30000, base)):
            high = run(Mist=1.0, CameraZ=height)
            for key in ("fog", "grey", "fogStart"):
                self.assertAlmostEqual(high[key], reference[key], places=9)
        self.assertEqual(full["fogStart"], 600.0)
        rainy = run(Rain=1.0, Mist=1.0, FogOvercast=row["MistFog"])
        self.assertAlmostEqual(rainy["fog"], row["MistFog"], places=12)  # (already at 80 m under rain: no closer)

    def test_real_cloud_cover_drives_the_sky_like_the_web(self):
        """#2608: the real hour's cloud cover (BP_LundenRealWeather writes WeatherOvercast) is the web's
        weather.overcast: day.overcast = it × 0.7 under snow (weather.js update), the lamps' dusk uses it unscaled
        (main.js), and −1 keeps the manual max(Rain, 0.7 × Snow)."""
        fixture = json.loads((Path(__file__).with_name("fixtures") / "sky-weather-no-flash.json").read_text())
        Expr = emitter()
        code = SOURCE.read_text()
        inputs = {**LATER, **fixture["cases"][0]["inputs"]}
        for overcast, rain, snow in ((0.55, 0.0, 0.0), (0.3, 0.0, 0.0), (1.0, 0.9, 0.0), (0.7085, 0.0, 0.545), (0.0, 0.0, 0.0)):
            env = {**inputs, "WeatherOvercast": overcast, "Rain": rain, "Snow": snow}
            light = Expr(Graph(), env).run(constant_source(code, "LIGHT"))
            web = overcast * (0.7 if snow > 0 else 1)
            self.assertAlmostEqual(resolve(light["oc"]), web, places=12)
            extra = Expr(Graph(), {**env, **{k: v for k, v in light.items()}}).run(
                constant_source(code, "EXTRA").split("ce =", 1)[0])
            self.assertAlmostEqual(resolve(extra["duskLight"]), resolve(light["day"]) * (1 - 0.6 * overcast), places=12)
        manual = Expr(Graph(), {**inputs, "WeatherOvercast": -1.0, "Rain": 0.4, "Snow": 0.8}).run(constant_source(code, "LIGHT"))
        self.assertAlmostEqual(resolve(manual["oc"]), max(0.4, 0.8 * 0.7), places=12)


if __name__ == "__main__":
    unittest.main()
