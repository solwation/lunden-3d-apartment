"""#2830: the rustle of sitting down, lying down and getting up (src/audio.js sfx.rustle), for BPC_LundenRest.

The web plays sfx.rustle(spot.pos) when src/main.js sitOrLie (and the picnic's seat) seats the player, and
sfx.rustle(camera.position) at the end of standUp: a soft fabric rustle (band-passed noise, 900 Hz, Q 0.7, 0.4 s, attack
0.1 s at 0.16) and a creak of the cushion (a triangle falling 140 -> 95 Hz from 0.15 s for 0.2 s at 0.04), through
out(pos, 0.8). bake() follows the Web Audio graph with lift_audio.py's primitives; the web draws fresh noise, so only
the noise's statistics can match (tests/rustle-audio-compare.py against the web's offline rendering).

build_sound() writes the versioned SW_LundenRestRustle (Effects class; ATT_LundenRest: inverse within 1.2 m like the
web's out() panner and the storage sounds, the room send after the distance loss). wire() is called by
build_rest_exit.py, which owns BPC_LundenRest's patches after a player rebuild: Rustle(At) counts (Rustles), remembers
the place (RustleAt) and plays the wave there through BFL_LundenAudio.PlayRoomSound (#2839); RustleSpot() plays it at the current spot's eye (spot.pos on the web).
BeginRest calls RustleSpot after it has taken the spot (spliced after its `Set Spot`, so the stock graph of
player_parts.py keeps its own nodes); StandUp (rebuilt by build_rest_exit.py) calls Rustle at the standing eye.
"""
import hashlib
from pathlib import Path

from lift_audio import Mix, write
from waste_audio import triangle

FOLDER = "/Game/Lunden/Audio/Rest"
WAVE = FOLDER + "/SW_LundenRestRustle"
ATTENUATION = FOLDER + "/ATT_LundenRest"
SPEC_TAG = "Lunden.RestRustleSpec"
# SHA-256 of src/audio.js `rustle(pos) { ... },` (LF): build_sound refuses when the web's body has changed
TRANSCRIBED = "26f060afd04767c47789999b829cdc5fe9a031c17ff31f2b078c9f5a97f30eaf"
REF_CM = 120.0  # out()'s refDistance 1.2 m
# cm: the standing rustle is played at the ear (camera.position on the web, where the panner leaves it centred and whole);
# a positioned Unreal source on the listener is silent, so within these distances it blends into a plain 2D voice
NON_SPATIAL = (40.0, 15.0)


def web_body(repo):
    """The text of sfx.rustle in src/audio.js (from its `rustle(pos) {` line to the closing `},`)."""
    lines = (Path(repo) / "src/audio.js").read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    start = next(i for i, line in enumerate(lines) if line.strip() == "rustle(pos) {")
    end = next(i for i in range(start, len(lines)) if lines[i].strip() == "},")
    return "\n".join(lines[start:end + 1])


def web_sha(repo):
    return hashlib.sha256(web_body(repo).encode()).hexdigest()


def bake():
    """sfx.rustle: the float samples (-1..1), out()'s 0.8 included (not the master gain or the room send)."""
    m = Mix(0.45, 2830)
    m.noise(0, 0.4, "bandpass", 900, 0.7, 0.16, 0.1)
    triangle(m, 0.15, 0.2, 140, 95, 0.04)
    return [v * 0.8 for v in m.out]


def spec():
    """What the saved wave and attenuation were made from: the bake and the attenuation's numbers (not the wiring)."""
    import inspect
    import waste_audio
    return hashlib.sha256(repr((inspect.getsource(bake), inspect.getsource(waste_audio.triangle), TRANSCRIBED, REF_CM,
                                5000.0, 1.0, NON_SPATIAL)).encode()).hexdigest()


def build_sound(project, repo, check=False):
    """The versioned wave and its attenuation; returns the SoundWave (with `check`, only verifies the saved ones)."""
    import unreal as u
    from tap_audio import EFFECTS

    if web_sha(repo) != TRANSCRIBED:
        raise RuntimeError("src/audio.js sfx.rustle changed: re-transcribe it in rest_rustle.py, then update TRANSCRIBED")
    assets, tools = u.EditorAssetLibrary, u.AssetToolsHelpers.get_asset_tools()
    made_from = spec()
    if check:
        sound = assets.load_asset(WAVE) if assets.does_asset_exist(WAVE) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != made_from:
            raise RuntimeError(f"{WAVE} is missing or of another rest_rustle.py: run build_rest_exit.py and commit it")
        return sound
    attenuation = assets.load_asset(ATTENUATION) if assets.does_asset_exist(ATTENUATION) else None
    if not attenuation:
        attenuation = tools.create_asset(ATTENUATION.rsplit("/", 1)[1], FOLDER, u.SoundAttenuation, u.SoundAttenuationFactory())
    if not attenuation:
        raise RuntimeError("Could not create " + ATTENUATION)
    if assets.get_metadata_tag(attenuation, SPEC_TAG) != made_from:
        settings = attenuation.get_editor_property("attenuation")
        settings.set_editor_property("distance_algorithm", u.AttenuationDistanceModel.INVERSE)
        settings.set_editor_property("attenuation_shape_extents", u.Vector(REF_CM, 0, 0))
        settings.set_editor_property("falloff_distance", 5000.0)
        settings.set_editor_property("enable_reverb_send", True)  # out(): the room after the distance fade (#2839)
        settings.set_editor_property("reverb_send_method", u.ReverbSendMethod.MANUAL)
        settings.set_editor_property("manual_reverb_send_level", 1.0)
        settings.set_editor_property("non_spatialized_radius_start", NON_SPATIAL[0])
        settings.set_editor_property("non_spatialized_radius_end", NON_SPATIAL[1])
        attenuation.set_editor_property("attenuation", settings)
        _save(assets, attenuation)
    sound = assets.load_asset(WAVE) if assets.does_asset_exist(WAVE) else None
    if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != made_from:
        effects = assets.load_asset(EFFECTS)
        if not effects:
            raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
        staging = project / "Saved" / "LundenRestRustle"
        staging.mkdir(parents=True, exist_ok=True)
        wav = staging / "SW_LundenRestRustle.wav"
        write(wav, bake())
        task = u.AssetImportTask()
        for k, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": "SW_LundenRestRustle",
                     "automated": True, "replace_existing": True}.items():
            task.set_editor_property(k, v)
        tools.import_asset_tasks([task])
        sound = assets.load_asset(WAVE)
        if not isinstance(sound, u.SoundWave):
            raise RuntimeError(f"Could not import {wav}")
        sound.set_editor_property("looping", False)
        sound.set_editor_property("sound_class_object", effects)
        sound.set_editor_property("attenuation_settings", attenuation)
        _save(assets, sound)
    return sound


def _save(assets, asset):
    assets.set_metadata_tag(asset, SPEC_TAG, spec())
    if not assets.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_path_name()}")


FUNCTIONS = ("Rustle", "RustleSpot")
ROOM_AUDIO = "/Game/Lunden/Audio/BFL_LundenAudio"  # room_audio.py LIBRARY


def variables(pp):
    import unreal as u
    return {"RustleSound": pp.BP.get_object_reference_type(u.SoundBase.static_class()), "Rustles": pp.INT, "RustleAt": pp.VEC}


def functions(pp, bp):
    """Rustle(At) and RustleSpot() (the helpers are recreated; their callers keep their entries)."""
    cls = pp.class_path(bp.get_path_name().split(".")[0])
    g, p = pp.function(bp, "Rustle", [("At", pp.VEC)], [])
    g.set("Rustles", g.op("Add_IntInt", A=g.get("Rustles"), B=1))
    g.set("RustleAt", p["At"])
    # #2839: the project's positioned one-shot, with out()'s wall and door losses (room_audio.py)
    g.run(pp.class_path(ROOM_AUDIO) + ":PlayRoomSound", Sound=g.get("RustleSound"), Location=p["At"])
    g, _ = pp.function(bp, "RustleSpot")
    spot = g.get("Spot")
    g.branch(g.op("GreaterEqual_IntInt", A=spot, B=0))
    g.run(cls + ":Rustle", At=g.item(g.get("SpotEye"), g.get("Spot")))


def _calls(pp, graph, name):
    return [n for n in graph.list_all_nodes()
            if str(pp.BP.get_node_title(n)).replace(" ", "").startswith(name) and n.get_class().get_name() == "K2Node_CallFunction"]


def unsplice(pp, bp):
    """Remove an earlier RustleSpot() call from BeginRest (before the helpers are recreated, so nothing calls a gone one)."""
    graph = pp.GRAPH.get_graph_editor_by_name(bp, "BeginRest")
    old = _calls(pp, graph, "RustleSpot") if graph else []
    if old:
        graph.remove_nodes(old)


def splice_begin(pp, bp):
    """BeginRest: RustleSpot() after its `Set Spot` (call unsplice first)."""
    graph = pp.GRAPH.get_graph_editor_by_name(bp, "BeginRest")
    sets = [n for n in graph.list_all_nodes()
            if n.get_class().get_name() == "K2Node_VariableSet" and "Spot" in pp.pins(n, pp.BP.list_input_pins)]
    if len(sets) != 1:
        raise RuntimeError(f"BeginRest has {len(sets)} `Set Spot` nodes: build the player (player_parts.build_rest) first")
    g = pp.Graph(graph, pp.out(sets[0], "then"), bp)
    g.y = 400
    g.run(pp.class_path(bp.get_path_name().split(".")[0]) + ":RustleSpot")


def wired(pp, bp):
    """Whether BeginRest and StandUp both call the rustle (a player rebuild drops both)."""
    names = {str(n) for n in pp.BP.list_graph_names(bp)}
    if not all(f in names for f in FUNCTIONS):
        return False
    begin = pp.GRAPH.get_graph_editor_by_name(bp, "BeginRest")
    stand = pp.GRAPH.get_graph_editor_by_name(bp, "StandUp")
    return bool(_calls(pp, begin, "RustleSpot")) and bool(_calls(pp, stand, "Rustle"))
