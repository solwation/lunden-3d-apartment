"""#3045: the bicycle bell (#1302, src/main.js ringBell, src/audio.js bell, ghosts.onPlayerSound).

- SW_LundenBikeBell   sfx.bell: a bright 'ding-ding', two pairs of sine partials (2090 -> 2080 Hz at 0.16 for 0.55 s and
                      3140 -> 3130 Hz at 0.07 for 0.3 s, 0.16 s apart) and a 15 ms high-passed tick (5 kHz, 0.06), through
                      out(pos, 0.9). Versioned in /Game/Lunden/Audio (the network Blueprints that play it are versioned too);
                      the Effects sound class, no attenuation of its own.
- Our own ring: B while riding a bicycle or an e-scooter (SOUNDS.bellKey; yard_bicycle_ride.py RideFrame -> RingBell):
  at most one every SOUNDS.every s, heard at once without a position (sfx.bell(null)), and sent to the room as the sound
  event "bell" (shared_mouth.py SendMouth, the same pace and channel as a sip or a bite; unreal/Launcher/SharedRoom.cs).
- Another player's ring: the launcher's row "snd", sender, "bell" (shared_mouth.py ReadMouth) -> BPC_LundenNetworkPeers
  .BellPeer(Id): the bell at the sender's head (sfx.playAt(g.head, 'bell')), faded with the squared distance to nothing
  at SOUNDS.range.bell (spatialsound.js distanceGain) times SOUNDS.gain.bell, through the remote footsteps' attenuation
  (ATT_LundenPeerStep: the web's out() panner, inverse from 1.2 m, rolloff 1.2).
*Deviations*: the web's voice cap (SOUNDS.maxVoices) and the one-shot occlusion low-pass are not applied to the bell.
Values: tools/unreal-engine/bicycle-contract.json `bell`.
"""
import hashlib
import json
from pathlib import Path

FOLDER = "/Game/Lunden/Audio"
NAME = "SW_LundenBikeBell"
SOUND = f"{FOLDER}/{NAME}"
ATTENUATION = "/Game/Lunden/Audio/ATT_LundenPeerStep"  # peer_audio.ATTENUATION
SPEC_TAG = "Lunden.BikeBellSpec"
CONTRACT = Path(__file__).resolve().parents[1] / "bicycle-contract.json"
FUNCTIONS = ("BellPeer",)


def spec():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))["bell"]


def bake():
    """The float samples (-1..1) of sfx.bell with out()'s 0.9."""
    from lift_audio import Mix
    m = Mix(0.75, 1302)
    for dt in (0.0, 0.16):
        m.tone(dt, 0.55, 2090, 2080, 0.16)
        m.tone(dt, 0.3, 3140, 3130, 0.07)
    m.noise(0, 0.015, "highpass", 5000, gain=0.06)
    return [v * 0.9 for v in m.out]


def stamp():
    return hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def build(project):
    """SW_LundenBikeBell, baked again when this file changed; returns the SoundWave."""
    import unreal as u
    from lift_audio import write
    from tap_audio import EFFECTS as EFFECTS_CLASS

    assets = u.EditorAssetLibrary
    digest = stamp()
    sound = assets.load_asset(SOUND) if assets.does_asset_exist(SOUND) else None
    if sound and assets.get_metadata_tag(sound, SPEC_TAG) == digest:
        return sound
    effects = assets.load_asset(EFFECTS_CLASS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
    staging = Path(project) / "Saved" / "LundenBikeBell"
    staging.mkdir(parents=True, exist_ok=True)
    wav = staging / (NAME + ".wav")
    write(wav, bake())
    task = u.AssetImportTask()
    for k, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": NAME,
                 "automated": True, "replace_existing": True}.items():
        task.set_editor_property(k, v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sound = assets.load_asset(SOUND)
    if not isinstance(sound, u.SoundWave):
        raise RuntimeError(f"Could not import {wav}")
    sound.set_editor_property("looping", False)
    sound.set_editor_property("sound_class_object", effects)
    assets.set_metadata_tag(sound, SPEC_TAG, digest)
    if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {SOUND}")
    return sound


def receiver_variables(bp):
    import unreal as u
    import player_parts as pp
    ref = pp.BP.get_object_reference_type
    pp.variables(bp, {"BellSound": ref(u.SoundBase.static_class()), "BellAttenuation": ref(u.SoundAttenuation.static_class()),
                      "BellRangeCm": pp.REAL, "BellGain": pp.REAL, "BellsHeard": pp.INT, "LastBellGain": pp.REAL,
                      "LastBellAt": pp.VEC})
    for name in ("BellsHeard", "LastBellGain", "LastBellAt"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)  # (test_peer_rides reads them)


def receiver_defaults(cdo, project):
    import unreal as u
    data = spec()
    cdo.set_editor_property("BellSound", build(project))
    cdo.set_editor_property("BellAttenuation", u.EditorAssetLibrary.load_asset(ATTENUATION))
    cdo.set_editor_property("BellRangeCm", float(data["rangeCm"]))
    cdo.set_editor_property("BellGain", float(data["gain"]))


def receiver_graph(bp, peer_path, peers_map="Peers"):
    """BellPeer(Id) on BPC_LundenNetworkPeers: the bell at that player's head (sfx.playAt(g.head, 'bell'))."""
    import player_parts as pp
    g, p = pp.function(bp, "BellPeer", [("Id", pp.STRING)])
    found = g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=g.get(peers_map), Key=p["Id"])
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    mesh = g.pure(pp.class_path(peer_path) + ":FigureMesh", figure, result="Mesh")
    head = g.pure("SceneComponent:GetSocketLocation", mesh, InSocketName="head")
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=camera))
    ear = g.pure("PlayerCameraManager:GetCameraLocation", camera)
    k = g.op("Subtract_DoubleDouble", A=1.0, B=g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Vector_Distance", V1=head, V2=ear),
                                                                          B=g.get("BellRangeCm")), Min=0.0, Max=1.0))
    gain = g.op("Multiply_DoubleDouble", A=g.get("BellGain"), B=g.op("Multiply_DoubleDouble", A=k, B=k))
    g.branch(g.op("Greater_DoubleDouble", A=gain, B=0.01))  # (audio.js playAt: k < 0.01 plays nothing)
    g.set("LastBellGain", gain)
    g.set("LastBellAt", head)
    g.set("BellsHeard", g.op("Add_IntInt", A=g.get("BellsHeard"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("BellSound"), Location=g.get("LastBellAt"),
          VolumeMultiplier=g.get("LastBellGain"), AttenuationSettings=g.get("BellAttenuation"))
