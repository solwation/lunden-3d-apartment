"""#2965: the weekly shark bites a swimmer (the web's #1947 shared bite: src/sharkhunt.js SharkHunt.update, src/shark.js near,
src/main.js onBite), installed into BP_LundenRiverSwim by river_swim.py.

The web: while somebody is in the water (player.swim and not climbing out a bank, so diving counts) and the weekly shark's fin is
up more than half within SHARK.attack.shared m, the shark bites once per swim (`bitten`, cleared out of the water): a splash, the
fatal fall's cover with the chew (sfx.chew(null, 1.6)), the wake on a checked outdoor spot and the badge "Hajen tog dig – du lever
igen". Unreal:
- SharkBite (every tick): Phase SURFACE (1; CLIMB is the web's swim.exit) and the shark's controller (river_shark.py PlaceTarget,
  tag `river-shark:controller`: at the biting shark's place, else far away) within `bite.sharedCm` of the pawn (flat): SharkBitten,
  SharkBites + 1, the baked splash and chew (2D, as main.js's chew; the splash is at the swimmer), BP_LundenPlayer.Die (the
  death's red and black cover and the wake point, as the drowning, #3035). Out of the water SharkBitten clears.
- SharkWake: once the death's wake point is reached (Revives counts on), the web's notice through Say (no emoji: the UI font
  has none).
Numbers and words from shark-contract.json (`node tools/unreal-engine/shark-contract.mjs`).
The swimmer's own attacking shark (sharkattack.js) is river_shark_attack.py, which bites through SharkBiteNow.
Not ported: the cover's text, the room's life request on the bite (combat.fall; the drowning does not send it either).
"""

import hashlib
import json
from pathlib import Path

import unreal as u

import dive_audio
import player_parts as pp
from lift_audio import write

CONTRACT_FILE = Path(__file__).resolve().parents[1] / "shark-contract.json"
PLAYER = "/Game/Lunden/Player/BP_LundenPlayer"  # Die() and Revives (player_parts.py)
SHARK_TAG = "river-shark:controller"
FOLDER = "/Game/Lunden/Generated/DiveAudio"
SPEC_TAG = "Lunden.SharkBiteAudio"
LOOK_EVERY = 2.0  # s between looks for the shark's controller while it is not there (the site level streaming in)
FUNCTIONS = ("FindShark", "SharkBiteNow", "SharkBite", "SharkWake")
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
SOUND = pp.BP.get_object_reference_type(u.SoundBase.static_class())


def contract():
    return json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))


def variables():
    return {"Shark": ACTOR, "SharkLookAt": pp.REAL, "SharkBitten": pp.BOOL, "SharkBites": pp.INT, "SharkDistCm": pp.REAL,
            "SharkBiteCm": pp.REAL, "SharkWaking": pp.BOOL, "SharkWakeFrom": pp.INT, "SharkWoke": pp.INT,
            "SharkSplash": SOUND, "SharkChew": SOUND}


EDITABLE = ("SharkBitten", "SharkBites", "SharkDistCm", "SharkBiteCm", "SharkWaking", "SharkWoke", "SharkSplash", "SharkChew")


def splash():
    """sfx.splash (src/audio.js): low-passed noise (1400 Hz, Q 0.7) over 0.7 s at 0.5, high-passed noise (3000 Hz) from 20 ms over
    0.35 s at 0.18, a sine 140 -> 55 Hz over 0.25 s at 0.5 and four rising blips from 0.25 s; out(pos, 1) (as build_harpoon.py)."""
    m = dive_audio.Voice(0.75, 30662)
    m.noise(0, 0.7, "lowpass", 1400, 0.7, 0.5, 0.02)
    m.noise(0.02, 0.35, "highpass", 3000, 1.0, 0.18, 0.01)
    m.tone(0, 0.25, 140, 55, 0.5)
    for i in range(4):
        m.tone(0.25 + i * 0.09 + m.rng.random() * 0.04, 0.08, 420 + m.rng.random() * 300, 900 + m.rng.random() * 500, 0.05)
    return m.out


def chew(k):
    """sfx.chew(null, k): a crunch (band-passed noise 2600 Hz, Q 0.7, 60 ms at 0.3), six tiny high-passed clicks, then three soft
    low-passed chews 0.22 s apart; out(null, 0.8 k)."""
    d = 0.8 * k
    m = dive_audio.Voice(0.8, 30663)
    m.noise(0, 0.06, "bandpass", 2600, 0.7, 0.3, 0.002, gain_out=d)
    for i in range(6):
        m.noise(0.03 + i * 0.012, 0.012, "highpass", 2200, 1.0, 0.25 * m.rng.random(), 0.001, gain_out=d)
    for i in range(3):
        m.noise(0.25 + i * 0.22, 0.09, "lowpass", 500, 1.0, 0.18, 0.02, gain_out=d)
    return m.out


def sounds(project, C):
    """The two waves (Effects class, 2D), as the station's defaults."""
    from tap_audio import EFFECTS
    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    spec = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + repr(C["bite"]).encode()).hexdigest()
    effects = assets.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    staging = project / "Saved" / "LundenSharkBite"
    staging.mkdir(parents=True, exist_ok=True)
    out = {}
    for key, samples in (("SharkSplash", splash), ("SharkChew", lambda: chew(C["bite"]["chewK"]))):
        name = "SW_Lunden" + key
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != spec:
            wav = staging / (name + ".wav")
            write(wav, samples())
            task = u.AssetImportTask()
            for k, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": name,
                         "automated": True, "replace_existing": True}.items():
                task.set_editor_property(k, v)
            tools.import_asset_tasks([task])
            sound = assets.load_asset(path)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("looping", False)
            sound.set_editor_property("sound_class_object", effects)
            assets.set_metadata_tag(sound, SPEC_TAG, spec)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        out[key] = sound
    return {**out, "SharkBiteCm": float(C["bite"]["sharedCm"])}


def player_cast(g):
    player = u.load_class(None, pp.class_path(PLAYER))
    cast = g.named("Utilities|Casting|CastToActor")
    if not g.g.retarget_node_class(cast, u.Actor.static_class(), player):
        raise RuntimeError("Could not cast to BP_LundenPlayer")
    g.step(cast)
    pp.link(g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0), pp.inp(cast, "Object"))
    return pp.cast_out(cast)


def install(bp, me, C):
    """After Say (river_dive.install). The event graph calls SharkBite and SharkWake every tick."""
    now = lambda g: g.pure("KismetSystemLibrary:GetGameTimeInSeconds")  # noqa: E731

    # FindShark: the shark's controller (once there; looked for every LOOK_EVERY s until then)
    g, _ = pp.function(bp, "FindShark")
    g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Shark"))))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now(g), B=g.get("SharkLookAt")))
    g.set("SharkLookAt", g.op("Add_DoubleDouble", A=now(g), B=LOOK_EVERY))
    found = g.node_of("GameplayStatics:GetAllActorsWithTag", Tag=SHARK_TAG)
    actors = pp.out(found, "OutActors")
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=actors), B=0))
    g.set("Shark", g.item(actors, 0))

    # SharkBiteNow: sharkhunt.js bite / main.js onBite, for the weekly shark and the attacking one (river_shark_attack.py)
    g, _ = pp.function(bp, "SharkBiteNow")
    g.set("SharkBitten", True)
    g.set("SharkBites", g.op("Add_IntInt", A=g.get("SharkBites"), B=1))
    g.run("GameplayStatics:PlaySound2D", Sound=g.get("SharkSplash"))
    g.run("GameplayStatics:PlaySound2D", Sound=g.get("SharkChew"))
    typed = player_cast(g)
    g.set("SharkWakeFrom", g.get("Revives", pp.class_path(PLAYER), typed))
    g.set("SharkWaking", True)
    g.run(pp.class_path(PLAYER) + ":Die", target=typed)
    g.set("DeathPlain", True, pp.class_path(PLAYER), typed)  # #3476: in the water the ordinary cover

    # SharkBite: in the water, the shark within reach: one bite per swim (sharkhunt.js update / bite)
    g, _ = pp.function(bp, "SharkBite")
    dry = g.branch(g.op("EqualEqual_IntInt", A=g.get("Phase"), B=1))
    g.fork(dry, g.y + 300).set("SharkBitten", False)
    g.branch(g.op("Not_PreBool", A=g.get("SharkBitten")))
    g.run(me + "FindShark")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Shark")))
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    g.set("SharkDistCm", g.op("Vector_Distance2D", V1=g.pure("Actor:K2_GetActorLocation", target=pawn),
                              V2=g.pure("Actor:K2_GetActorLocation", target=g.get("Shark"))))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("SharkDistCm"), B=g.get("SharkBiteCm")))
    g.run(me + "SharkBiteNow")

    # SharkWake: the wake point reached after the bite: the web's onWake badge
    g, _ = pp.function(bp, "SharkWake")
    g.branch(g.get("SharkWaking"))
    typed = player_cast(g)
    g.branch(g.op("Greater_IntInt", A=g.get("Revives", pp.class_path(PLAYER), typed), B=g.get("SharkWakeFrom")))
    g.set("SharkWaking", False)
    g.set("SharkWoke", g.op("Add_IntInt", A=g.get("SharkWoke"), B=1))
    g.run(me + "Say", Text=C["texts"]["wake"])
