"""#2341: the cooker hood's fan and the kitchen's smoke alarm, on BP_LundenOven (src/hood.js, src/main.js smokeAlarm).

E on the hood switches the fan: a click, the fan's sound (the air fryer's: both are sfx.fan) and the green LED. A running
hood pulls in the smoke of a chicken carried under it (src/chicken.js `drawn`: within SMOKE_ALARM.hoodReach of its middle,
up to 1.2 m below). The alarm goes off after SMOKE_ALARM.delay s of the air fryer's burnt-food smoke (src/fishfingers.js
fryerSmoke, src/fries.js smoke), deducting penalties.smokeAlarm once per ringing, with a beeping tone and a flashing red
LED; the hood does not draw that smoke, as on the web. (The web's third source, a chicken burning in the frying pan,
cannot happen: the pan refuses the bird.) Whether the fan runs is saved per player with the oven's state (#3381). Switched on, it counts `hood` in the statistics (#2876).

The export rows are export-oven.js hoodRows / smokeAlarmRows. The alarm's body and LED are built here (the web adds them
to its scene, not to the exported building).
"""
import hashlib
import math
from pathlib import Path

import unreal as u

import fryer_audio
import player_parts as pp
import river_material
from build_coffee import visibility_pick
from build_pilot_doors import attach
from lift_audio import SAMPLE_RATE, write

FOLDER = "/Game/Lunden/Generated/Kitchen"
STAMP = "Lunden.HoodSpec"
ACTOR = pp.BP.get_object_reference_type(u.Actor)
SOUND = pp.BP.get_object_reference_type(u.SoundBase)
VOICE = pp.BP.get_object_reference_type(u.AudioComponent)
FUNCTIONS = ("UseHood", "RunHood", "RestoreHood", "HoodDraws", "TickAlarm")
CLICK = "ClickSound"  # BP_LundenHob's (sfx.click)
# src/audio.js alarm(): a 3150 Hz square gated by a 2.2 Hz square between 0 and 0.12, through out(pos, 1.2). Eleven gate
# periods (5 s) hold a whole number of both waves, so the loop is seamless.
BEEP_HZ, GATE_HZ, GATE_GAIN, OUT_GAIN, LOOP_S = 3150, 2.2, 0.12, 1.2, 5.0


def variables():
    return {
        **{name: ACTOR for name in ("HoodBox", "HoodLed", "AlarmLed")},
        "HoodIntake": pp.VEC, "HoodReach": pp.REAL, "HoodDrop": pp.REAL, "HoodOn": pp.BOOL, "HoodDrawn": pp.BOOL,
        "HoodSound": SOUND, "HoodVoice": VOICE, "AlarmSound": SOUND, "AlarmVoice": VOICE, "AlarmPos": pp.VEC,
        "AlarmDelay": pp.REAL, "AlarmClock": pp.REAL, "SmokyFor": pp.REAL, "AlarmRinging": pp.BOOL,
        "AlarmRings": pp.INT, "FryerSmoky": pp.BOOL,
    }


def run_graph(bp):
    """RunHood(): the running fan, without the switch's click or statistic."""
    g, _ = pp.function(bp, "RunHood")
    g.set("HoodVoice", g.pure("GameplayStatics:SpawnSoundAtLocation", Sound=g.get("HoodSound"),
                              Location=g.get("HoodIntake"), bAutoDestroy=True))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("HoodVoice")))
    g.run("AudioComponent:FadeIn", target=g.get("HoodVoice"), FadeInDuration=fryer_audio.FAN_IN, FadeVolumeLevel=1.0,
          StartTime=0.0, FadeCurve="Linear")


def build(bp, me, names, oven):
    run_graph(bp)
    # RestoreHood(): #3381, after RestoreOven read HoodOn (src/keep.js `on`): the LED and the fan, no click
    g, _ = pp.function(bp, "RestoreHood")
    g.branch(g.get("HoodOn"))
    g.run("Actor:SetActorHiddenInGame", target=g.get("HoodLed"), bNewHidden=False)
    g.run(me + ":RunHood")

    g, p = pp.function(bp, "UseHood", [("Hit", ACTOR)], [("Used", pp.BOOL)])
    other = g.branch(oven.both(g, g.pure("KismetSystemLibrary:IsValid", Object=g.get("HoodBox")),
                               oven.same(g, p["Hit"], g.get("HoodBox"))))
    g.set("HoodOn", g.op("Not_PreBool", A=g.get("HoodOn")))
    g.run(me + ":SaveOven")  # #3381: saved at once, also before a quit
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=names.hob_get(g, CLICK), Location=g.get("HoodIntake"))
    g.run("Actor:SetActorHiddenInGame", target=g.get("HoodLed"), bNewHidden=g.op("Not_PreBool", A=g.get("HoodOn")))
    off = g.branch(g.get("HoodOn"))
    g.run(me + ":CountStat", Key="hood", Amount=1)  # #2876: main.js bump('hood') when the fan comes on
    g.run(me + ":RunHood")
    g.ret(Used=True)
    h = g.fork(off, 700)
    silent = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=h.get("HoodVoice")))
    h.run("AudioComponent:FadeOut", target=h.get("HoodVoice"), FadeOutDuration=fryer_audio.FAN_OUT, FadeVolumeLevel=0.0,
          FadeCurve="Linear")
    h.ret(Used=True)
    h.fork(silent, 900).ret(Used=True)
    g.fork(other, 1200).ret(Used=False)

    # HoodDraws(Point): src/hood.js draws: the running hood's reach, below its intake
    g, p = pp.function(bp, "HoodDraws", [("Point", pp.VEC)], [("Yes", pp.BOOL)], pure=True)
    away = g.node_of("KismetMathLibrary:BreakVector", InVec=g.op("Subtract_VectorVector", A=p["Point"], B=g.get("HoodIntake")))
    flat = g.op("VSize", A=g.op("MakeVector", X=pp.out(away, "X"), Y=pp.out(away, "Y"), Z=0))
    z = pp.out(away, "Z")
    g.ret(Yes=oven.both(g, g.get("HoodOn"), g.op("Less_DoubleDouble", A=flat, B=g.get("HoodReach")),
                        g.op("Less_DoubleDouble", A=z, B=0.0),
                        g.op("Greater_DoubleDouble", A=z, B=g.op("Subtract_DoubleDouble", A=0.0, B=g.get("HoodDrop")))))

    # TickAlarm(Delta): src/hood.js SmokeAlarm.update, main.js smokeAlarm.onRing
    g, p = pp.function(bp, "TickAlarm", [("Delta", pp.REAL)])
    g.set("AlarmClock", g.op("Add_DoubleDouble", A=g.get("AlarmClock"), B=p["Delta"]))
    g.set("SmokyFor", g.op("SelectFloat", bPickA=g.get("FryerSmoky"),
                           A=g.op("Add_DoubleDouble", A=g.get("SmokyFor"), B=p["Delta"]), B=0.0))
    ring = g.op("Greater_DoubleDouble", A=g.get("SmokyFor"), B=g.get("AlarmDelay"))
    same = g.branch(g.op("NotEqual_BoolBool", A=ring, B=g.get("AlarmRinging")))
    g.set("AlarmRinging", g.op("Greater_DoubleDouble", A=g.get("SmokyFor"), B=g.get("AlarmDelay")))
    quiet = g.branch(g.get("AlarmRinging"))
    g.set("AlarmRings", g.op("Add_IntInt", A=g.get("AlarmRings"), B=1))
    g.set("AlarmVoice", g.pure("GameplayStatics:SpawnSoundAtLocation", Sound=g.get("AlarmSound"),
                               Location=g.get("AlarmPos"), bAutoDestroy=True))
    g.run(me + ":PenalizeScore", Key="smokeAlarm")
    stop = g.fork(quiet, 500)
    silent = stop.branch(stop.pure("KismetSystemLibrary:IsValid", Object=stop.get("AlarmVoice")))
    stop.run("AudioComponent:Stop", target=stop.get("AlarmVoice"))
    oven.join(g, g.exec, stop.exec, silent, same)
    # a slow standby blink, fast red flashes while it rings
    clock = g.get("AlarmClock")
    def part(x):  # the fraction of x
        return g.op("Subtract_DoubleDouble", A=x, B=g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=x)))
    flash = g.op("Less_DoubleDouble", A=part(g.op("Multiply_DoubleDouble", A=clock, B=4.0)), B=0.5)
    blink = g.op("Less_DoubleDouble", A=part(g.op("Divide_DoubleDouble", A=clock, B=40.0)), B=0.002)
    lit = g.op("SelectFloat", bPickA=g.get("AlarmRinging"), A=g.op("SelectFloat", bPickA=flash, A=1.0, B=0.0),
               B=g.op("SelectFloat", bPickA=blink, A=1.0, B=0.0))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("AlarmLed")))
    g.run("Actor:SetActorHiddenInGame", target=g.get("AlarmLed"), bNewHidden=g.op("Less_DoubleDouble", A=lit, B=0.5))


def alarm_wave():
    harmonics = range(1, math.ceil(SAMPLE_RATE / (2 * BEEP_HZ)), 2)
    cycle = [4 / math.pi * sum(math.sin(math.tau * n * i / SAMPLE_RATE * BEEP_HZ) / n for n in harmonics)
             for i in range(round(SAMPLE_RATE * LOOP_S))]
    return [v * (GATE_GAIN if (i / SAMPLE_RATE * GATE_HZ) % 1 < 0.5 else 0.0) * OUT_GAIN for i, v in enumerate(cycle)]


def alarm_sound(project):
    import storage_audio
    from tap_audio import EFFECTS

    assets = u.EditorAssetLibrary
    spec = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    name = "SW_LundenSmokeAlarm"
    path = fryer_audio.FOLDER + "/" + name
    sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
    if sound and assets.get_metadata_tag(sound, STAMP) == spec:
        return sound
    stages = project / "Saved" / "LundenFryerAudio"
    stages.mkdir(parents=True, exist_ok=True)
    wav = stages / (name + ".wav")
    write(wav, alarm_wave())
    task = u.AssetImportTask()
    for prop, value in {"filename": str(wav), "destination_path": fryer_audio.FOLDER, "destination_name": name,
                        "automated": True, "replace_existing": True}.items():
        task.set_editor_property(prop, value)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sound = assets.load_asset(path)
    if not isinstance(sound, u.SoundWave):
        raise RuntimeError(f"Could not import {wav}")
    sound.set_editor_property("looping", True)
    sound.set_editor_property("virtualization_mode", u.VirtualizationMode.PLAY_WHEN_SILENT)
    sound.set_editor_property("sound_class_object", assets.load_asset(EFFECTS))
    sound.set_editor_property("attenuation_settings", assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage"))
    assets.set_metadata_tag(sound, STAMP, spec)
    if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {path}")
    return sound


def material(name, hex_, glows):
    """A plain colour: unlit (the web's MeshBasicMaterial LEDs) or a matt lit surface (the alarm's white body)."""
    assets, edit = u.EditorAssetLibrary, u.MaterialEditingLibrary
    path = f"{FOLDER}/{name}"
    gain = river_material.display_gain() if glows else 1.0  # the LEDs as bright as on the web at the locked exposure (#3097)
    key = f"{hex_} {glows} {gain}"
    mat = assets.load_asset(path) if assets.does_asset_exist(path) else None
    if mat and assets.get_metadata_tag(mat, STAMP) == key:
        return mat
    if mat:
        edit.delete_all_material_expressions(mat)
    else:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, FOLDER, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT if glows else u.MaterialShadingModel.MSM_DEFAULT_LIT)
    srgb = [int(hex_[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    colour = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in srgb]
    node = edit.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -350, 0)
    node.set_editor_property("constant", u.LinearColor(*[gain * c for c in colour], 1.0))
    edit.connect_material_property(node, "", u.MaterialProperty.MP_EMISSIVE_COLOR if glows else u.MaterialProperty.MP_BASE_COLOR)
    edit.recompile_material(mat)
    assets.set_metadata_tag(mat, STAMP, key)
    if not assets.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return mat


def place(actors, oven, hood, alarm, fan_sound, project):
    """The hood's E box and LED and the alarm in the ceiling; returns the Blueprint's values."""
    def mesh(label, shape, at, size, mat, hidden):
        actor = actors.spawn_actor_from_class(u.StaticMeshActor, at)
        actor.set_actor_label(label)
        comp = actor.static_mesh_component
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/" + shape))  # 100 cm
        comp.set_material(0, mat)
        comp.set_collision_profile_name("NoCollision")
        comp.set_editor_property("cast_shadow", False)
        actor.set_actor_scale3d(u.Vector(*[s / 100 for s in size]))
        actor.set_actor_hidden_in_game(hidden)
        attach(actor, oven)
        return actor

    pick = visibility_pick(actors, oven, "Cooker hood", "oven:hood", hood["pick"]["centre"], hood["pick"]["halfCm"])
    led = hood["led"]
    hood_led = mesh("Cooker hood LED", "Cube", u.Vector(*led["centre"]), [2 * h + 0.1 for h in led["halfCm"]],
                    material("M_LundenHoodLed", hood["ledOn"], True), True)
    at = u.Vector(*alarm["location"])
    body, lamp = alarm["body"], alarm["led"]
    height = body["heightCm"]
    mesh("Smoke alarm", "Cylinder", at - u.Vector(0, 0, height / 2), [2 * body["radiusCm"]] * 2 + [height],
         material("M_LundenSmokeAlarmBody", body["colour"], False), False)
    spot = at + u.Vector(*lamp["offset"])
    mesh("Smoke alarm LED", "Cylinder", spot, [2 * lamp["radiusCm"]] * 2 + [0.2],
         material("M_LundenSmokeAlarmOff", lamp["off"], True), False)
    red = mesh("Smoke alarm LED lit", "Cylinder", spot - u.Vector(0, 0, 0.1), [2 * lamp["radiusCm"] + 0.1] * 2 + [0.2],
               material("M_LundenSmokeAlarmOn", lamp["on"], True), True)
    return {
        "HoodBox": pick, "HoodLed": hood_led, "AlarmLed": red, "HoodIntake": u.Vector(*hood["intake"]),
        "HoodReach": float(hood["reachCm"]), "HoodDrop": float(hood["dropCm"]), "HoodSound": fan_sound,
        "AlarmSound": alarm_sound(project), "AlarmPos": at - u.Vector(0, 0, 5), "AlarmDelay": float(alarm["delay"]),
    }
