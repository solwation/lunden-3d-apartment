"""#2671: verify avatar gaze, blinking, facial expressions, talking, breathing/exertion, cold breath puffs,
wetness/snow and outerwear against the web contract (tools/unreal-engine/avatar-life.json), across own body,
hall mirror (BP_LundenMirror) and remote multiplayer avatar (BP_LundenPeer) with the same look code.

Run headless:
    copy tools\\unreal-engine\\tests\\test_avatar_gaze_weather.py unreal\\Lunden\\Content\\Python\\
    run-tests.ps1 -Filter Editor.Python.Lunden.test_avatar_gaze_weather
Logs LUNDEN_AVATAR_LIFE_TEST_OK and writes Saved/avatar-life-result.json.
"""
import json
import sys
import time
from pathlib import Path

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
LIFE = json.loads((REPO / "tools/unreal-engine/avatar-life.json").read_text(encoding="utf-8"))
AVATAR = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"

sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

result = {"engine": u.SystemLibrary.get_engine_version(), "unit": {}, "pie": {}, "failures": []}
failures = result["failures"]


def check(section, name, ok, detail=""):
    result[section][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_AVATAR_LIFE_TEST {section}.{name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{section}.{name}: {detail}")


def near(a, b, tol=1e-3):
    return abs(float(a) - float(b)) <= tol


def get_look(avatar):
    found = [c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look"]
    if len(found) != 1:
        raise RuntimeError(f"Expected 1 Look component on {avatar.get_name()}, got {len(found)}")
    return found[0]


# 1. Pure unit checks against avatar-life.json web reference vectors -----------------------------------------------
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
av = actors.spawn_actor_from_class(u.load_class(None, AVATAR), u.Vector(0, 0, 0))
look = get_look(av)
look.call_method("ApplyLook", ("012340100177m3",))  # plain + automatic jacket

# 1a. SolveGaze exact match
gaze_wrong = []
for c in LIFE["reference"]["gazeCases"]:
    res = look.call_method("SolveGaze", (float(c["yaw"]), float(c["pitch"]), float(c["turn"]), float(c["headPitch"])))
    oy, op, oex, oey, _ = res
    w = c["out"]
    if not (near(oy, w["yaw"], 1e-4) and near(op, w["pitch"], 1e-4) and near(oex, w["ex"], 1e-4) and near(oey, w["ey"], 1e-4)):
        gaze_wrong.append({"in": c, "got": [oy, op, oex, oey], "web": w})
check("unit", "solve_gaze", not gaze_wrong, f"4 cases, wrong={gaze_wrong}")

# 1b. StepBlink curve + sunglasses suppression
look.set_editor_property("BlinkWait", 0.05)
look.set_editor_property("BlinkT", -1.0)
look.set_editor_property("BlinkAgain", False)
look.set_editor_property("BlinkSecond", False)
trace = LIFE["reference"]["blinkTrace"]
bvals = []
for dt in trace["steps"]:
    bvals.append(float(look.call_method("StepBlink", (float(dt),))))
# Close/hold/open shape matches web (last step may start double-blink wait, all values during blink identical)
blink_diff = [abs(bvals[i] - trace["values"][i]) for i in range(len(bvals))]
check("unit", "step_blink", max(blink_diff) < 1e-3, f"got={[round(x, 3) for x in bvals]} web={trace['values']}")

# Sunglasses suppression (glasses=3 -> BlinkValue & GazeX/Y zeroed)
look.call_method("ApplyLook", ("012340100177g3",))
look.set_editor_property("BlinkValue", 0.9)
look.set_editor_property("GazeX", 0.003)
look.call_method("StepGaze", (0.05,))
check("unit", "sunglasses_suppress_gaze",
      near(look.get_editor_property("BlinkValue"), 0.0) and near(look.get_editor_property("GazeX"), 0.0),
      f"blink={look.get_editor_property('BlinkValue')} gx={look.get_editor_property('GazeX')}")

# 1c. StepExpression vs web reference
look.call_method("ApplyLook", ("012340100177m3",))
expr_wrong = []
for c in LIFE["reference"]["exprCases"]:
    for prop in ("ExprSmile", "ExprSurprise", "ExprGrimace", "FlinchT", "CueRun"):
        look.set_editor_property(prop, 0.0)
    cues = c["cues"]
    look.call_method("SetExpressionCues", (
        float(cues.get("wave", 0)), float(cues.get("hug", 0)), float(cues.get("kiss", 0)),
        1.0 if cues.get("react") == "laugh" else 0.0,
        1.0 if cues.get("react") == "scream" else 0.0,
        1.0 if cues.get("react") == "cry" else 0.0,
        float(cues.get("gym", 0)),
    ))
    look.set_editor_property("CueRun", float(cues.get("run", 0)))
    look.call_method("StepExpression", (0.25,))
    look.call_method("StepExpression", (0.25,))
    # Note: web reference used single dt=0.5 clamped to 0.25 inside stepFace! Compare against single 0.25 step:
    for prop in ("ExprSmile", "ExprSurprise", "ExprGrimace"):
        look.set_editor_property(prop, 0.0)
    look.call_method("StepExpression", (float(c["dt"]),))
    got = {"smile": look.get_editor_property("ExprSmile"),
           "surprise": look.get_editor_property("ExprSurprise"),
           "grimace": look.get_editor_property("ExprGrimace")}
    w = c["after"]
    if not all(near(got[k], w[k], 1e-3) for k in ("smile", "surprise", "grimace")):
        expr_wrong.append({"name": c["name"], "got": got, "web": w})
look.call_method("SetExpressionCues", (0.0,) * 7)
look.set_editor_property("CueRun", 0.0)
look.call_method("TriggerFlinch", ())
look.call_method("StepExpression", (0.2,))
flinch_gr = float(look.get_editor_property("ExprGrimace"))
check("unit", "step_expression", not expr_wrong and flinch_gr > 0.5, f"wrong={expr_wrong} flinch_grimace={flinch_gr:.3f}")

# 1d. StepTalking mouth opening & nod/tilt
look.call_method("SetTalking", (True, "Hej! Det regnar ute idag."))
mouth_max = 0.0
for _ in range(20):
    look.call_method("StepTalking", (0.05,))
    mouth_max = max(mouth_max, float(look.get_editor_property("MouthValue")))
talk_amt = float(look.get_editor_property("TalkAmt"))
look.call_method("SetTalking", (False, ""))
for _ in range(40):
    look.call_method("StepTalking", (0.1,))
mouth_end = float(look.get_editor_property("MouthValue"))
check("unit", "step_talking", mouth_max > 0.4 and talk_amt > 0.5 and mouth_end < 0.01,
      f"max={mouth_max:.3f} amt={talk_amt:.3f} end={mouth_end:.4f}")

# 1e. StepWeather (wet/snow rates vs web) & outerwear (jacket m3 / coat m6)
wet_wrong = []
for c in LIFE["reference"]["wetCases"]:
    look.set_editor_property("Wet", 0.0)
    look.set_editor_property("Snow", 0.0)
    for st in c["steps"]:
        kind = st["kind"]
        look.set_editor_property("Outdoors", bool(st["outdoors"]))
        look.set_editor_property("WeatherRain", float(st["rain"]) if kind in ("rain", "hail") else 0.0)
        look.set_editor_property("WeatherSnow", float(st["rain"]) if kind == "snow" else 0.0)
        look.set_editor_property("WeatherHail", kind == "hail")
        look.set_editor_property("WeatherTemp", float(st["temp"]))
        look.call_method("StepWeather", (float(st["dt"]),))
    gw, gs = float(look.get_editor_property("Wet")), float(look.get_editor_property("Snow"))
    if not (near(gw, c["out"]["wet"], 1e-3) and near(gs, c["out"]["snow"], 1e-3)):
        wet_wrong.append({"name": c["name"], "got": [gw, gs], "web": c["out"]})
check("unit", "step_weather_wet_snow", not wet_wrong, f"wrong={wet_wrong}")

# Outerwear automatic put-on outdoors in cold & take-off after 4s indoors
look.call_method("ApplyLook", ("012340100177m6",))  # automatic coat
base_pieces = sorted(c.get_editor_property("skeletal_mesh_asset").get_name()
                     for c in [look.get_editor_property("Figure")] + list(look.get_editor_property("PieceComps"))
                     if c.get_editor_property("skeletal_mesh_asset"))
base_top = look.get_editor_property("ColourTop")
look.set_editor_property("OuterWorn", False)
look.set_editor_property("OuterIndoorT", 0.0)
look.set_editor_property("Outdoors", True)
look.set_editor_property("WeatherRain", 0.0)
look.set_editor_property("WeatherSnow", 0.0)
look.set_editor_property("WeatherTemp", 3.0)
look.call_method("StepWeather", (0.5,))
coat_worn = bool(look.get_editor_property("OuterWorn"))
coat_pieces = sorted(c.get_editor_property("skeletal_mesh_asset").get_name()
                     for c in [look.get_editor_property("Figure")] + list(look.get_editor_property("PieceComps"))
                     if c.get_editor_property("skeletal_mesh_asset"))
coat_top = look.get_editor_property("ColourTop")
# Step indoors 2s (stays on), then 3s more (takes off after 4s)
look.set_editor_property("Outdoors", False)
look.call_method("StepWeather", (1.0,))
look.call_method("StepWeather", (1.0,))
still_on_2s = bool(look.get_editor_property("OuterWorn"))
for _ in range(3):
    look.call_method("StepWeather", (1.0,))
off_5s = not bool(look.get_editor_property("OuterWorn"))
check("unit", "outerwear_auto_coat",
      coat_worn and coat_pieces != base_pieces and abs(coat_top.r - base_top.r) + abs(coat_top.g - base_top.g) > 0.05
      and still_on_2s and off_5s,
      f"worn={coat_worn} piecesChanged={coat_pieces != base_pieces} still2s={still_on_2s} off5s={off_5s}")

# 1f. StepBreath heat/flush/sheen/chest vs web 30s run
look.set_editor_property("BreathPhase", 0.0)
look.set_editor_property("BreathHeat", 0.0)
look.set_editor_property("BreathPant", 0.0)
look.set_editor_property("CueRun", 1.0)
look.set_editor_property("Outdoors", False)
look.set_editor_property("WeatherTemp", -6.0)
look.set_editor_property("WeatherSnow", 0.0)
for _ in range(120):
    look.call_method("StepBreath", (0.25,))
bref = LIFE["reference"]["breathCases"]["after30sRun"]
b_ok = (near(look.get_editor_property("BreathHeat"), bref["heat"], 0.02)
        and near(look.get_editor_property("BreathFlush"), bref["flush"], 0.02)
        and near(look.get_editor_property("BreathSheen"), bref["sheen"], 0.02)
        and near(look.get_editor_property("Coldness"), 1.0, 1e-3)
        and float(look.get_editor_property("BreathChest")) >= 0.0)
check("unit", "step_breath_30s_run", b_ok,
      f"heat={look.get_editor_property('BreathHeat'):.3f} flush={look.get_editor_property('BreathFlush'):.3f} sheen={look.get_editor_property('BreathSheen'):.3f}")

av.destroy_actor()

# 2. PIE test on L_Lunden: own body, hall mirror, remote peer with identical code + live sky weather ---------------
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
world = editor.get_editor_world()
if not u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, MIRROR)):
    u.EditorLevelUtils.add_level_to_world(world, "/Game/Lunden/Avatar/Looks/Level_LundenMirror", u.LevelStreamingAlwaysLoaded)
saved_slot = save_isolation.isolate()
TEST_CODE = "012340100177m6"  # automatic coat + clear eyes


@u.AutomationScheduler.add_latent_command
def run_pie():
    try:
        levels.editor_request_begin_play()
        deadline = time.monotonic() + 60
        game = None
        while not game:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not start")
            game = editor.get_game_world()
            yield
        for _ in range(15):
            yield

        mirrors = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, MIRROR))
        check("pie", "has_mirror", len(mirrors) >= 1, f"count={len(mirrors)}")
        mirror = mirrors[0]
        self_av = mirror.get_editor_property("Avatar")
        own_av = mirror.get_editor_property("FirstPersonRest")
        self_look = get_look(self_av)
        self_look.call_method("ApplyLook", (TEST_CODE,))
        for _ in range(5):
            yield
        own_av = mirror.get_editor_property("FirstPersonRest")
        own_look = get_look(own_av)

        # Spawn a remote peer 2 m in front of the player with the same look code
        pawn = u.GameplayStatics.get_player_pawn(game, 0)
        ploc = pawn.get_actor_location()
        peer = game.spawn_actor_from_class(u.load_class(None, PEER), u.Vector(ploc.x + 200.0, ploc.y, ploc.z - 88.0), u.Rotator(0, 0, 180))
        peer.call_method("ApplyState", ([
            "peer-2671", "TestKompis", TEST_CODE,
            str(ploc.x + 200.0), str(ploc.y), str(ploc.z - 88.0),
            "180", "5", "0", "0", "0", "0",
        ],))
        for _ in range(5):
            yield
        peer_av = peer.get_editor_property("Figure").get_editor_property("child_actor")
        peer_look = get_look(peer_av)

        # Check identical look code across mirror, own body and remote peer
        codes = (self_av.get_editor_property("LookCode"), own_av.get_editor_property("LookCode"), peer_av.get_editor_property("LookCode"))
        check("pie", "same_look_code", codes == (TEST_CODE, TEST_CODE, TEST_CODE), f"codes={codes}")

        # Check peer talking & gaze onto player camera
        peer.call_method("StartTalking", ("Hej! Tittar du på mig?",))
        peer_look.set_editor_property("GazeRetargetT", 0.0)
        for _ in range(25):
            yield
        peer_has_gaze = bool(peer_look.get_editor_property("HasGazeTarget"))
        peer_mouth = float(peer_look.get_editor_property("MouthValue"))
        check("pie", "peer_gaze_and_talk", peer_has_gaze and peer_mouth > 0.05,
              f"hasGaze={peer_has_gaze} mouth={peer_mouth:.3f} gazeYaw={peer_look.get_editor_property('GazeYaw'):.3f}")

        # Drive shared sky weather (BP_LundenSky): snowfall & -6 C, move outdoors (courtyard)
        skies = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, SKY))
        check("pie", "has_sky", len(skies) >= 1, f"count={len(skies)}")
        if skies:
            sky = skies[0]
            sky.set_editor_property("Rain", 0.0)
            sky.set_editor_property("Snow", 1.0)
            sky.set_editor_property("Temperature", -6.0)
        # Override outdoors on mirror avatar and peer (or stand in courtyard) to test shared sky read + sync
        self_look.call_method("SetWeatherOverride", (False, False, 0.0, 0.0, False, 10.0))
        peer_look.call_method("SetWeatherOverride", (False, False, 0.0, 0.0, False, 10.0))
        # Teleport player + peer to courtyard outdoors (x=0, y=-1500, z=100 in Unreal cm)
        pawn.set_actor_location(u.Vector(0.0, -1500.0, 120.0), False, True)
        peer.set_actor_location(u.Vector(200.0, -1500.0, 30.0), False, True)
        # Advance weather & breath for several seconds
        for _ in range(30):
            self_look.call_method("StepLife", (0.2,))
            peer_look.call_method("StepLife", (0.2,))
            yield
        self_ow = bool(self_look.get_editor_property("OuterWorn"))
        own_ow = bool(own_look.get_editor_property("OuterWorn"))
        peer_ow = bool(peer_look.get_editor_property("OuterWorn"))
        self_sn = float(self_look.get_editor_property("Snow"))
        own_sn = float(own_look.get_editor_property("Snow"))
        peer_sn = float(peer_look.get_editor_property("Snow"))
        peer_puffs = int(peer_look.get_editor_property("PuffCount"))
        check("pie", "shared_sky_snow_outerwear_sync",
              self_ow and own_ow and peer_ow and self_sn > 0.03 and near(self_sn, own_sn, 0.02) and peer_sn > 0.03 and peer_puffs >= 1,
              f"ow={(self_ow, own_ow, peer_ow)} snow=({self_sn:.3f},{own_sn:.3f},{peer_sn:.3f}) puffs={peer_puffs}")
    finally:
        levels.editor_request_end_play()
        save_isolation.restore(saved_slot)
        out_path = PROJECT / "Saved/avatar-life-result.json"
        out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_AVATAR_LIFE_TEST_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_AVATAR_LIFE_TEST_OK")
