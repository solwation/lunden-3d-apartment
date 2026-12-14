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
START = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]["start"]
LOOKS = json.loads((REPO / "tools/unreal-engine/avatar-looks.json").read_text(encoding="utf-8"))
AVATAR = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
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


def setp(obj, name, value):
    """Set a Blueprint variable without PostEditChange: an editor-world actor reruns its construction script on a
    notified change and replaces its components, so a later call_method would run on the discarded old component."""
    obj.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)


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
setp(look, "BlinkWait", 0.05)
setp(look, "BlinkT", -1.0)
setp(look, "BlinkAgain", False)
setp(look, "BlinkSecond", False)
trace = LIFE["reference"]["blinkTrace"]
bvals = []
for dt in trace["steps"]:
    bvals.append(float(look.call_method("StepBlink", (float(dt),))))
# Close/hold/open shape matches web (last step may start double-blink wait, all values during blink identical)
blink_diff = [abs(bvals[i] - trace["values"][i]) for i in range(len(bvals))]
check("unit", "step_blink", max(blink_diff) < 1e-3, f"got={[round(x, 3) for x in bvals]} web={trace['values']}")

# Sunglasses suppression (glasses=3 -> BlinkValue & GazeX/Y zeroed)
look.call_method("ApplyLook", ("012340100177g3",))
setp(look, "BlinkValue", 0.9)
setp(look, "GazeX", 0.003)
look.call_method("StepGaze", (0.05,))
check("unit", "sunglasses_suppress_gaze",
      near(look.get_editor_property("BlinkValue"), 0.0) and near(look.get_editor_property("GazeX"), 0.0),
      f"blink={look.get_editor_property('BlinkValue')} gx={look.get_editor_property('GazeX')}")

# 1c. StepExpression vs web reference
look.call_method("ApplyLook", ("012340100177m3",))
expr_wrong = []
for c in LIFE["reference"]["exprCases"]:
    for prop in ("ExprSmile", "ExprSurprise", "ExprGrimace", "FlinchT", "CueRun"):
        setp(look, prop, 0.0)
    cues = c["cues"]
    look.call_method("SetExpressionCues", (
        float(cues.get("wave", 0)), float(cues.get("hug", 0)), float(cues.get("kiss", 0)),
        1.0 if cues.get("react") == "laugh" else 0.0,
        1.0 if cues.get("react") == "scream" else 0.0,
        1.0 if cues.get("react") == "cry" else 0.0,
        float(cues.get("gym", 0)),
    ))
    setp(look, "CueRun", float(cues.get("run", 0)))
    look.call_method("StepExpression", (0.25,))
    look.call_method("StepExpression", (0.25,))
    # Note: web reference used single dt=0.5 clamped to 0.25 inside stepFace! Compare against single 0.25 step:
    for prop in ("ExprSmile", "ExprSurprise", "ExprGrimace"):
        setp(look, prop, 0.0)
    look.call_method("StepExpression", (float(c["dt"]),))
    got = {"smile": look.get_editor_property("ExprSmile"),
           "surprise": look.get_editor_property("ExprSurprise"),
           "grimace": look.get_editor_property("ExprGrimace")}
    w = c["after"]
    if not all(near(got[k], w[k], 1e-3) for k in ("smile", "surprise", "grimace")):
        expr_wrong.append({"name": c["name"], "got": got, "web": w})
look.call_method("SetExpressionCues", (0.0,) * 7)
setp(look, "CueRun", 0.0)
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
    setp(look, "Wet", 0.0)
    setp(look, "Snow", 0.0)
    for st in c["steps"]:
        kind = st["kind"]
        setp(look, "Outdoors", bool(st["outdoors"]))
        setp(look, "WeatherRain", float(st["rain"]) if kind in ("rain", "hail") else 0.0)
        setp(look, "WeatherSnow", float(st["rain"]) if kind == "snow" else 0.0)
        setp(look, "WeatherHail", kind == "hail")
        setp(look, "WeatherTemp", float(st["temp"]))
        look.call_method("StepWeather", (float(st["dt"]),))
    gw, gs = float(look.get_editor_property("Wet")), float(look.get_editor_property("Snow"))
    if not (near(gw, c["out"]["wet"], 1e-3) and near(gs, c["out"]["snow"], 1e-3)):
        wet_wrong.append({"name": c["name"], "got": [gw, gs], "web": c["out"]})
check("unit", "step_weather_wet_snow", not wet_wrong, f"wrong={wet_wrong}")

# Outerwear automatic put-on outdoors in cold & take-off after 4s indoors
# The wet cases above wore the jacket (rain outdoors): start bare, so ApplyLook picks the base top
setp(look, "OuterWorn", False)
setp(look, "OuterIndoorT", 0.0)
look.call_method("ApplyLook", ("012340100177m6",))  # automatic coat
base_pieces = sorted(c.get_editor_property("skeletal_mesh_asset").get_name()
                     for c in [look.get_editor_property("Figure")] + list(look.get_editor_property("PieceComps"))
                     if c.get_editor_property("skeletal_mesh_asset"))
rgb = lambda c: [round(c.r, 4), round(c.g, 4), round(c.b, 4)]  # noqa: E731  (copies: the struct aliases the property)
base_rgb = rgb(look.get_editor_property("ColourTop"))
setp(look, "OuterWorn", False)
setp(look, "OuterIndoorT", 0.0)
setp(look, "Outdoors", True)
setp(look, "WeatherRain", 0.0)
setp(look, "WeatherSnow", 0.0)
setp(look, "WeatherTemp", 3.0)
look.call_method("StepWeather", (0.5,))
coat_worn = bool(look.get_editor_property("OuterWorn"))
coat_pieces = sorted(c.get_editor_property("skeletal_mesh_asset").get_name()
                     for c in [look.get_editor_property("Figure")] + list(look.get_editor_property("PieceComps"))
                     if c.get_editor_property("skeletal_mesh_asset"))
coat_rgb = rgb(look.get_editor_property("ColourTop"))
u_top = look.call_method("LookField", ("uTop",))  # ColourLook's top index: uTop, else the top digit
top_i = u_top if u_top >= 0 else look.call_method("LookField", ("topDigit",))
want_rgb = rgb(look.get_editor_property("CoatColours")[top_i])
# Step indoors 2s (stays on), then 3s more (takes off after 4s)
setp(look, "Outdoors", False)
look.call_method("StepWeather", (1.0,))
look.call_method("StepWeather", (1.0,))
still_on_2s = bool(look.get_editor_property("OuterWorn"))
for _ in range(3):
    look.call_method("StepWeather", (1.0,))
off_5s = not bool(look.get_editor_property("OuterWorn"))
check("unit", "outerwear_auto_coat",
      coat_worn and coat_pieces != base_pieces and coat_rgb == want_rgb and still_on_2s and off_5s,
      f"worn={coat_worn} piecesChanged={coat_pieces != base_pieces} top={base_rgb}->{coat_rgb} coat={want_rgb} "
      f"still2s={still_on_2s} off5s={off_5s}")

# 1f. StepBreath heat/flush/sheen/chest vs web 30s run
setp(look, "BreathPhase", 0.0)
setp(look, "BreathHeat", 0.0)
setp(look, "BreathPant", 0.0)
setp(look, "CueRun", 1.0)
setp(look, "Outdoors", False)
setp(look, "WeatherTemp", -6.0)
setp(look, "WeatherSnow", 0.0)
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


def wait_for(action, reason, timeout=30.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = action()
        if found:
            return found
        yield
    raise RuntimeError(reason)


def floor(x, y, z):
    """A 6 x 6 m test slab with its top at z (editor world, copied into PIE, never saved): a checkout without the
    imported world (#2245) has no floor, and the own body only stands with the player on the ground (#2669)."""
    slab = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(x, y, z - 5.0))
    slab.static_mesh_component.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube"))
    slab.set_actor_scale3d(u.Vector(6, 6, 0.1))
    return slab


floor(*LOOKS["mirror"]["view"]["unreal"])
floor(*START["unreal"])
if not u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, SKY)):
    # the sky lives in the generated Level_lighting (#2283); without the import, the test places the same class
    result["skyAddedForTheTest"] = True
    actors.spawn_actor_from_class(u.load_class(None, SKY), u.Vector(0, 0, 0))


def peer_row(frame, feet, yaw):
    """test_avatar_selfbody.py's packet: the local presence frame as another player's row at `feet`."""
    f = list(frame)
    f[2] = TEST_CODE
    f[3:6] = [f"{v:.2f}" for v in (feet.x, feet.y, feet.z)]
    f[6] = f"{yaw:.2f}"
    return "1\tself\n" + "\t".join(["other", "Avatarprov", *f[2:9], "0", *f[9:]])


@u.AutomationScheduler.add_latent_command
def run_pie():
    try:
        levels.editor_request_begin_play()
        game = yield from wait_for(editor.get_game_world, "PIE did not start", 60.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_pawn(game, 0), "No player pawn")
        mirror = yield from wait_for(
            lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, MIRROR))), None),
            "The hall mirror did not stream")
        check("pie", "has_mirror", mirror is not None)
        self_av = yield from wait_for(lambda: mirror.get_editor_property("Avatar"), "The mirror made no avatar")
        self_look = get_look(self_av)
        # The own body takes the mirror figure's code (BP_LundenMirror.DressRestBody); it appears once the player
        # stands in view of the mirror (#2669), so stand where test_avatar_selfbody.py stands.
        store = u.get_default_object(u.load_class(None, SAVE))
        check("pie", "look_saved", store.call_method("SetLookCode", (TEST_CODE, game)))
        self_look.call_method("ApplyLook", (TEST_CODE,))
        v = LOOKS["mirror"]["view"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(*v["unreal"]) + u.Vector(0, 0, half + 3), False, True)
        pawn.get_controller().set_control_rotation(u.Rotator(yaw=v["unrealYaw"], pitch=-5))
        own_av = yield from wait_for(lambda: mirror.get_editor_property("FirstPersonRest"), "No first-person body")
        yield from wait_for(lambda: own_av.get_editor_property("LookCode") == TEST_CODE, "The own body kept another look")
        own_look = get_look(own_av)
        ploc = pawn.get_actor_location()

        # A remote player with the same look through the production receiver (BPC_LundenNetworkPeers.ApplyPeers)
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        receiver = pawn.get_component_by_class(u.load_class(None, PEERS))
        bridge = PROJECT / "Saved/avatar-life-bridge"
        bridge.mkdir(parents=True, exist_ok=True)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(bridge).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        feet = pawn.get_nav_agent_location()
        ahead = u.Rotator(yaw=v["unrealYaw"]).get_forward_vector()
        receiver.call_method("ApplyPeers", (peer_row(frame, feet + ahead * 150.0, v["unrealYaw"] + 180.0),))
        peer = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, PEER))), None),
                                   "The peer receiver did not spawn a figure")
        peer_av = yield from wait_for(lambda: peer.get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor"),
                                      "The peer has no figure")
        yield from wait_for(lambda: peer_av.get_editor_property("LookCode") == TEST_CODE, "The peer kept another look")
        peer_look = get_look(peer_av)

        # Check identical look code across mirror, own body and remote peer
        codes = (self_av.get_editor_property("LookCode"), own_av.get_editor_property("LookCode"), peer_av.get_editor_property("LookCode"))
        check("pie", "same_look_code", codes == (TEST_CODE, TEST_CODE, TEST_CODE), f"codes={codes}")

        # A chat line from the peer makes its figure talk (BPC_LundenSharedRoom row m -> TalkPeer), and it looks at us
        receiver.call_method("TalkPeer", ("other", "Hej! Tittar du på mig?"))
        setp(peer_look, "GazeRetargetT", 0.0)
        # The line lasts 1.7 s of game time (22 letters at AVATAR_MOUTH.rate), 10 slow frames or 100 quick ones, so the
        # widest mouth while it talks counts and not the mouth after a set number of frames (#3106).
        peer_mouth, peer_has_gaze = 0.0, False
        for frame_no in range(600):
            yield
            peer_mouth = max(peer_mouth, float(peer_look.get_editor_property("MouthValue")))
            peer_has_gaze = peer_has_gaze or bool(peer_look.get_editor_property("HasGazeTarget"))
            if frame_no >= 24 and not peer_look.get_editor_property("Talking"):
                break
        peer_done = not peer_look.get_editor_property("Talking")
        check("pie", "peer_gaze_and_talk", peer_has_gaze and peer_mouth > 0.4 and peer_done,
              f"hasGaze={peer_has_gaze} widest={peer_mouth:.3f} done={peer_done} gazeYaw={peer_look.get_editor_property('GazeYaw'):.3f}")

        # Drive shared sky weather (BP_LundenSky): snowfall & -6 C, move outdoors (courtyard)
        skies = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, SKY))
        check("pie", "has_sky", len(skies) >= 1, f"count={len(skies)}")
        sky = skies[0] if skies else None

        def snowfall():  # the sky's own clock and manual weather would otherwise move on (test_avatar_selfbody.py)
            if sky:
                sky.set_editor_properties({"UseClock": False, "TimeScale": 0, "Rain": 0.0, "Snow": 1.0, "Hail": False,
                                           "Temperature": -6.0})
        snowfall()
        # Live weather (no override) on the mirror figure and the peer: the shared sky and the step surface's outdoors
        self_look.call_method("SetWeatherOverride", (False, False, 0.0, 0.0, False, 10.0))
        peer_look.call_method("SetWeatherOverride", (False, False, 0.0, 0.0, False, 10.0))
        # Move player + peer outdoors to the web's start spot (src/config.js START, measurements.json spawn.start)
        sx, sy, sz = START["unreal"]
        pawn.set_actor_location(u.Vector(sx, sy, sz + half + 3), False, True)
        receiver.call_method("ApplyPeers", (peer_row(frame, u.Vector(sx + 150.0, sy, sz), 180.0),))
        # Until the mirror figure (at the player's feet) and the peer stand outdoors (frame rate decides how soon:
        # the peer walks to its new spot), then several seconds of weather and breath
        outside = lambda: all(lk.get_editor_property("Outdoors") for lk in (self_look, peer_look))  # noqa: E731
        end = time.monotonic() + 30.0
        while not outside() and time.monotonic() < end:
            snowfall()
            yield
        check("pie", "outdoors_at_start", outside(),
              f"mirror={self_look.get_editor_property('Outdoors')} peer={peer_look.get_editor_property('Outdoors')}")
        # The figures' own ticks (BPC_LundenLook.StepLife) in game time, no manual stepping: snow settles on all three
        snowy = lambda: all(float(lk.get_editor_property("Snow")) > 0.03 for lk in (self_look, own_look, peer_look))  # noqa: E731
        end = time.monotonic() + 60.0
        while not snowy() and time.monotonic() < end:
            snowfall()
            yield
        for _ in range(10):
            snowfall()
            yield
        result["pie"]["weather_seen"] = {
            k: [float(lk.get_editor_property(p_)) if p_ != "Outdoors" else bool(lk.get_editor_property(p_))
                for p_ in ("Outdoors", "WeatherSnow", "WeatherTemp")]
            for k, lk in (("mirror", self_look), ("own", own_look), ("peer", peer_look))}
        u.log("LUNDEN_AVATAR_LIFE_TEST weather_seen " + json.dumps(result["pie"]["weather_seen"]))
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
        yield from save_isolation.restore_after_play(saved_slot, editor)
        out_path = PROJECT / "Saved/avatar-life-result.json"
        out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_AVATAR_LIFE_TEST_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_AVATAR_LIFE_TEST_OK")
