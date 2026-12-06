"""#2633. Remote steps through a wall, a slab, a facade and L1007's door (closed and open), and the room tail.

Run as Editor.Python.Lunden.test_peer_occlusion with test_audio_render.py's silent offscreen mixer flags (see
docs/development/unreal.md, "Listening without the speakers"). Saves WAV takes and their listener/source coordinates
to Saved/peer-occlusion for peer-occlusion-browser.cjs and peer-occlusion-compare.py. With `-nosound` it checks the
occlusion parts only. Optional `-LundenReverbSweep` also records transient ReverbEffects (calibration of #2633).
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402

GAIN_CVAR = "au.LinearGainScalarForFinalOutut"
LINE = u.SystemLibrary.get_command_line().lower().split()
SILENT = "-nosound" in LINE
SWEEP = "-lundenreverbsweep" in LINE


def guard_audio_endpoint():
    if not SILENT and u.SystemLibrary.get_console_variable_float_value(GAIN_CVAR) != 0.0:
        raise RuntimeError(f"Refusing audio playback unless the device output has {GAIN_CVAR}=0")


guard_audio_endpoint()
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
AUDIO = u.load_class(None, "/Game/Lunden/Audio/BPC_LundenAudio.BPC_LundenAudio_C")
STEP = u.load_class(None, "/Game/Lunden/Player/BPC_LundenStepSurface.BPC_LundenStepSurface_C")
DOOR = next(d for d in M["doors"] if d["id"] == "door_l0_x85_z305")
UPPER = 325.0  # src/config.js LEVELS[1].floor (3.25 m)
OUT = PROJECT / "Saved/peer-occlusion"
# (listener feet x, y, storey floor, yaw), (source feet x, y, storey floor), expected parts; plan cm (x east, y south)
CASES = {
    "wall": ((100, 230, UPPER, 0), (360, 230, UPPER), "wall"),          # Sovrum 3 -> Sovrum 1, upper storey
    "slab": ((360, 960, UPPER, 180), (260, 960, 0), "floor"),           # Sovrum 2 above the living room
    "facade": ((250, 150, 0, -90), (250, -200, 0), "facade"),           # kitchen <-> pavement, solid north wall
}
ZONES = ("Soft", "Bright", "Concrete", "Courtyard")
TAKES = 3
TAIL_BOOST = 64.0  # raised step volume on the room-tail takes only (Unreal caps it near +27 dB): the WAV export is 16-bit, and a matched web-like tail sits
                   # 40-60 dB under a step that is itself about -62 dBFS (ratios are unaffected; their levels are not compared)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose L_Lunden before testing remote audio")
EFFECTS = {z: u.EditorAssetLibrary.load_asset(f"/Game/Lunden/Audio/RE_Lunden{z}") for z in ZONES}  # not loadable in PIE
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def put(obj, name, value):
    obj.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)


def old_variants():
    """The room effects as they were before #2633 (decay = rt60, gain = wet): the 'before' tails."""
    R = json.loads((TOOLS / "audio-params.json").read_text(encoding="utf-8"))["reverb"]["profiles"]
    out = {}
    for zone in ZONES:
        p = R[zone.lower()]
        props = {"decay_time": p["rt60"], "gain": p["wet"], "late_delay": min(0.1, p.get("pre", 0)),
                 "decay_hf_ratio": max(0.1, min(2.0, p["damp"][1] / p["damp"][0]))}
        if p.get("taps"):
            props.update(reflections_delay=min(0.3, p["taps"][0][0]), reflections_gain=min(3.16, p["taps"][0][1]))
        out[f"old_{zone.lower()}"] = props
    return out


def scaled_variants():
    """Each saved zone at half and twice its gain: the local slope of tail energy against Gain (#2633 calibration)."""
    out = {}
    for zone in ZONES:
        effect = EFFECTS[zone]
        props = {k: effect.get_editor_property(k) for k in ("decay_time", "gain", "late_delay", "decay_hf_ratio",
                                                              "reflections_delay", "reflections_gain")}
        for scale in (0.5, 2.0):
            out[f"scale{scale:g}_{zone.lower()}"] = {**props, "gain": min(1.0, props["gain"] * scale)}
    return out


def sweep_variants():
    """Transient effects around RE_LundenBright's settings: how Unreal's plate reverb answers decay, gain and late gain."""
    base = {"decay_time": 0.75, "gain": 0.5, "late_delay": 0.003, "decay_hf_ratio": 0.5}
    out = {}
    for name, change in (("b_base", {}), ("b_gain0.125", {"gain": 0.125}), ("b_decay0.35", {"decay_time": 0.35}),
                         ("b_decay2.2", {"decay_time": 2.2}), ("b_late0.126", {"late_gain": 0.126}),
                         ("b_noer", {"bypass_early_reflections": True}), ("b_decay0.2", {"decay_time": 0.2}),
                         ("b_decay0.1", {"decay_time": 0.1})):
        out[name] = {**base, **change}
    return out


@u.AutomationScheduler.add_latent_command
def test_peer_occlusion():
    try:
        until = time.monotonic() + 420
        while time.monotonic() < until:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                doors = u.GameplayStatics.get_all_actors_with_tag(game, "interact:" + DOOR["id"])
                if len(doors) == 1:
                    break
            yield
        else:
            raise RuntimeError("Composed PIE did not yield a player and L1007's interior door")
        guard_audio_endpoint()
        component = pawn.get_component_by_class(AUDIO)
        sensor = pawn.get_component_by_class(STEP)
        camera = u.GameplayStatics.get_player_camera_manager(game, 0)
        controller = pawn.get_controller()
        pawn.get_component_by_class(u.CharacterMovementComponent).disable_movement()
        put(component, "StepsOn", False)
        put(component, "UseSky", False)
        for name in ("WindAudio", "BedAudio"):
            loop = component.get_editor_property(name)
            if loop:
                loop.stop()
        try:
            ported = component.get_editor_property("DoorwayA") is not None
        except Exception:
            ported = False  # before #2633: the stock occlusion trace

        def wait(seconds):
            guard_audio_endpoint()
            end = u.GameplayStatics.get_time_seconds(game) + seconds
            while u.GameplayStatics.get_time_seconds(game) < end:
                if time.monotonic() > until:
                    raise RuntimeError("Peer occlusion test timed out")
                yield

        def ground(x, y, floor):
            start, end = u.Vector(x, y, floor + 150), u.Vector(x, y, floor - 150)
            hit = u.SystemLibrary.line_trace_single(game, start, end, u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn],
                                                    u.DrawDebugTrace.NONE, True)
            return u.Vector(x, y, hit.to_tuple()[5].z if hit and hit.to_tuple()[0] else floor)

        def stand(feet, yaw):
            pawn.set_actor_location(u.Vector(feet.x, feet.y, feet.z + 100), False, True)
            controller.set_control_rotation(u.Rotator(yaw=yaw))
            yield from wait(0.8)

        def blocked(feet):
            hit = u.SystemLibrary.line_trace_single(game, camera.get_camera_location(), feet + u.Vector(0, 0, 5),
                                                    u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn],
                                                    u.DrawDebugTrace.NONE, True)
            actor = hit.to_tuple()[9] if hit and hit.to_tuple()[0] else None
            return actor.get_actor_label() if actor else ""

        def parameters(feet):
            at = feet + u.Vector(0, 0, 5)
            eye = camera.get_camera_location()
            values = sensor.call_method("StepInfo", (feet,))
            row = {"distanceCm": (at - eye).length(), "listenerCm": eye.to_tuple(), "sourceCm": at.to_tuple(),
                   "yaw": camera.get_camera_rotation().yaw, "profile": str(component.call_method("PickStep", tuple(values[:4]))),
                   "zone": str(component.get_editor_property("ReverbZone")), "sightline": blocked(feet)}
            return row

        def take(name, feet, seconds):
            u.AudioMixerLibrary.start_recording_output(game, seconds)
            component.call_method("PlayPeerStep", (feet,))
            yield from wait(seconds)
            u.AudioMixerLibrary.stop_recording_output(game, u.AudioRecordingExportType.WAV_FILE, name, str(OUT))
            yield from wait(0.25)

        def record(case, feet, row, takes=TAKES, seconds=1.0):
            if SILENT:
                component.call_method("PlayPeerStep", (feet,))
            else:
                for n in range(1, takes + 1):
                    yield from take(f"{case}_{n}", feet, seconds)
            if ported:  # the parts of the last played step
                row["parts"] = str(component.get_editor_property("LastPeerStepParts"))
                row["occlusionGain"] = component.get_editor_property("LastPeerStepOcclusionGain")
                row["occlusionHz"] = component.get_editor_property("LastPeerStepOcclusionHz")
            cases[case] = row

        OUT.mkdir(parents=True, exist_ok=True)
        cases = {}
        for name, ((lx, ly, lz, yaw), (sx, sy, sz), _) in CASES.items():
            listener, source = ground(lx, ly, lz), ground(sx, sy, sz)
            yield from stand(listener, yaw)
            yield from record(name, source, {**parameters(source), "case": name})

        radians = math.radians(DOOR["closed"]["unrealYaw"])
        along = u.Vector(math.cos(radians), math.sin(radians), 0)
        normal = u.Vector(-along.y, along.x, 0)
        centre = u.Vector(*DOOR["hinge"]["unreal"]) + along * (DOOR["width"] * 50)
        listener, source = centre + normal * 105, centre - normal * 105
        yield from stand(listener, -90)
        door = doors[0]
        for opened in (False, True):
            door.call_method("OpenDoor" if opened else "CloseDoor")
            yield from wait(DOOR["seconds"] + 0.4)
            name = "door_open" if opened else "door_closed"
            yield from record(name, source, {**parameters(source), "door": DOOR["id"], "case": name})

        tails = {}
        if not SILENT:
            # the same open-door step under each saved RE_Lunden* effect, the pre-#2633 settings and optionally the sweep
            variants = {f"zone_{z.lower()}": EFFECTS[z] for z in ZONES}
            extra = {**old_variants(), **scaled_variants(), **(sweep_variants() if SWEEP else {})}
            for vname, props in extra.items():
                effect = u.ReverbEffect()
                for key, value in props.items():
                    effect.set_editor_property(key, value)
                variants[vname] = effect
            volume = component.get_editor_property("StepVolume")
            put(component, "StepVolume", volume * TAIL_BOOST)
            for vname, effect in variants.items():
                u.GameplayStatics.deactivate_reverb_effect(game, "LundenRoom")
                yield from wait(0.3)
                u.GameplayStatics.activate_reverb_effect(game, effect, "LundenRoom", 0.0, 1.0, 0.0)
                yield from wait(0.8)
                row = {**parameters(source), "door": DOOR["id"], "case": vname, "zone": vname, "boost": TAIL_BOOST,
                       "reverb": {k: effect.get_editor_property(k) for k in ("decay_time", "gain", "decay_hf_ratio")}}
                if vname.startswith("b_"):
                    row["sweep"] = sweep_variants()[vname]
                if vname.startswith("old_"):
                    row["old"] = old_variants()[vname]
                yield from record(vname, source, row, takes=2, seconds=2.4)
                tails[vname] = row
            put(component, "StepVolume", volume)
            u.GameplayStatics.deactivate_reverb_effect(game, "LundenRoom")
            yield from wait(0.8)
            yield from record("door_open_dry", source, {**parameters(source), "door": DOOR["id"], "case": "door_open_dry",
                                                         "zone": "open"})
        (OUT / "render-params.json").write_text(json.dumps(cases, indent=2) + "\n", encoding="utf-8")
        summary = {k: (v.get("parts"), v["sightline"], v["zone"]) for k, v in cases.items()}
        u.log("LUNDEN_PEER_OCCLUSION " + json.dumps(summary))
        if ported:
            for name, (_, _, want) in CASES.items():
                assert cases[name]["parts"] == want, (name, cases[name])
            assert cases["door_closed"]["parts"] == "door", cases["door_closed"]
            assert cases["door_open"]["parts"] == "openDoor", cases["door_open"]
        u.log(f"LUNDEN_PEER_OCCLUSION_TEST_OK ported={ported} silent={SILENT} sweep={SWEEP}")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
