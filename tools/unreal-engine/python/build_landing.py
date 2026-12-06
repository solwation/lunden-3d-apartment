"""#2719: what a landing looks and sounds like, /Game/Lunden/Player/BPC_LundenLanding (player-extensions.json row Landing).

    run-python.ps1 tools/unreal-engine/python/build_landing.py [--check | --force]

src/fall.js land / hurt / update and src/player.js settleEye, from tools/unreal-engine/landing-params.json
(export-landing.mjs reads them from the web's own modules). Every frame the component looks at the pawn it sits on:

- A landing (Falling -> walking) measures the drop as #2284's OnLanded does (BP_LundenPlayer.FallFromZ minus the capsule
  height now). Unreal only falls in free drops, so the web's gap under the feet is at least the drop.
  - drop <= FALL.soft: an ordinary jump or small step down: from cameraDip.min the eye dips by min(max, per x drop).
  - soft < drop <= FALL.hurt: the thud sfx.landing(min(1, (drop - soft) / (hurt - soft)) x 0.5) and the eye dips FALL.dip.
  - drop > FALL.hurt: the damage request is #2284's / #2293's; the component waits up to FALL.ackMs for its answer (Lives
    down or Deaths up on BP_LundenPlayer, offline at once, online when the room confirms) and then plays the hurt:
    sfx.landing(1) and sfx.ouch(), the jolt (the eye down FALL.jolt over red / 2), and for a survived hurt the red cover
    (src/fall.js paint: alpha 0 -> hurtCover.alpha over red, back to 0 over back) with SetManualCameraFade. A death's
    blackout stays #2300's UpdateBlackout (the cover yields to it). While a hurt is pending no other landing counts.
- The eye: the dip is an offset on the pawn's BaseEyeHeight that eases back at eyeEase per second (settleEye). Only the
  offset the component added is ever taken back; when something else writes BaseEyeHeight (crouch, swimming, rest) the
  component forgets what it had applied.

Test log (tests/test_landing.py): LastDrop, LastKind (0 none, 1 dip, 2 soft, 3 hurt pending), LastDip, LowestOffset,
Heard (every sound played), HurtCount, LastFatal, MaxCover, CoverNow (the fade alpha given to the camera). Run before build_player.py (its row loads this class).
Logs LUNDEN_LANDING_OK.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import player_parts as pp  # noqa: E402
import landing_audio as audio  # noqa: E402

PATH = "/Game/Lunden/Player/BPC_LundenLanding"
SOUNDS = "/Game/Lunden/Audio/Landing"
EFFECTS = "/Game/Lunden/Audio/SC_LundenEffects"
PLAYER = pp.class_path("/Game/Lunden/Player/BP_LundenPlayer")
PAWN = "/Script/Engine.Pawn"
SPEC_TAG = "Lunden.SpecHash"
SOUND_TAG = "Lunden.LandingAudioSpec"
REPO = Path(__file__).resolve().parents[3]
PARAMS = REPO / "tools/unreal-engine/landing-params.json"
AUDIO_PARAMS = REPO / "tools/unreal-engine/audio-params.json"
FUNCTIONS = ("Detect", "Land", "Struck", "Confirm", "Forget", "Move", "Eye", "Cover", "Play")
SETTLED = 0.05  # cm: an offset this small counts as gone (keeps BaseEyeHeight exact once the dip is over)
SOUND_TYPE = pp.BP.get_object_reference_type(u.SoundBase.static_class())
VARIABLES = {
    "Soft": pp.REAL, "Hurt": pp.REAL, "DipMin": pp.REAL, "DipPer": pp.REAL, "DipMax": pp.REAL, "SoftDip": pp.REAL,
    "Jolt": pp.REAL, "JoltTime": pp.REAL, "Red": pp.REAL, "Back": pp.REAL, "CoverAlpha": pp.REAL, "CoverRed": pp.REAL,
    "EyeEase": pp.REAL, "AckSeconds": pp.REAL, "Volume": pp.REAL, "KSteps": pp.array(pp.REAL),
    "LandingSounds": pp.array(SOUND_TYPE), "HurtSound": SOUND_TYPE, "OuchSound": SOUND_TYPE,
    # state
    "WasFalling": pp.BOOL, "Landed": pp.BOOL, "Offset": pp.REAL, "Applied": pp.REAL, "Written": pp.REAL, "JoltT": pp.REAL,
    "CoverT": pp.REAL, "Pending": pp.BOOL, "PendingAt": pp.REAL, "PrevLives": pp.INT, "PrevDeaths": pp.INT,
    "Hit": pp.BOOL, "Died": pp.BOOL, "PrevBlackout": pp.REAL,
    # test log
    "LastDrop": pp.REAL, "LastKind": pp.INT, "LastDip": pp.REAL, "LowestOffset": pp.REAL, "Heard": pp.array(SOUND_TYPE),
    "HurtCount": pp.INT, "LastFatal": pp.BOOL, "MaxCover": pp.REAL, "CoverNow": pp.REAL,
}


def params():
    P = json.loads(PARAMS.read_text(encoding="utf-8"))
    if P.get("formatVersion") != 1 or P.get("kind") != "lunden-landing-params":
        raise RuntimeError(f"{PARAMS}: not a version 1 landing-params.json (run export-landing.mjs)")
    for key, sha in audio.TRANSCRIBED.items():
        if P["sounds"][key]["sha256"] != sha:
            raise RuntimeError(f"src/audio.js sfx.{key} changed: re-transcribe it in landing_audio.py, then update TRANSCRIBED")
    return P


def defaults(P, master):
    F, D = P["fall"], P["cameraDip"]
    return {"Soft": 100 * F["soft"], "Hurt": 100 * F["hurt"], "DipMin": 100 * D["min"], "DipPer": D["per"],
            "DipMax": 100 * D["max"], "SoftDip": 100 * F["dip"], "Jolt": 100 * F["jolt"], "JoltTime": F["red"] * 0.5,
            "Red": F["red"], "Back": F["back"], "CoverAlpha": P["hurtCover"]["alpha"],
            # the cover is sRGB 150/255 on the web; a camera fade colour is linear (as #2300's RedLinear)
            "CoverRed": ((P["hurtCover"]["red"] + 0.055) / 1.055) ** 2.4, "EyeEase": P["eyeEase"],
            "AckSeconds": F["ackMs"] / 1000, "Volume": master / audio.WAVE_SCALE,
            "KSteps": [k for k in audio.K_STEPS if k <= 0.5], "JoltT": -1.0, "CoverT": -1.0, "PrevBlackout": -1.0}


def sounds(project):
    """SoundWaves for each K step and the ouch (Effects class, 2D: the web's out(null))."""
    assets, tools = u.EditorAssetLibrary, u.AssetToolsHelpers.get_asset_tools()
    effects = assets.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    spec = hashlib.sha256(Path(audio.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    staging = project / "Saved" / "LundenLandingAudio"
    staging.mkdir(parents=True, exist_ok=True)
    made = {}
    for key, wave_name in [(k, audio.name(k)) for k in audio.K_STEPS] + [("ouch", "SW_LundenOuch")]:
        path = f"{SOUNDS}/{wave_name}"
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SOUND_TAG) != spec:
            wav = staging / (wave_name + ".wav")
            audio.write(wav, audio.ouch() if key == "ouch" else audio.landing(key))
            task = u.AssetImportTask()
            for field, value in {"filename": str(wav), "destination_path": SOUNDS, "destination_name": wave_name,
                                 "automated": True, "replace_existing": True}.items():
                task.set_editor_property(field, value)
            tools.import_asset_tasks([task])
            sound = assets.load_asset(path)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("sound_class_object", effects)
            assets.set_metadata_tag(sound, SOUND_TAG, spec)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError("Could not save " + path)
        made[key] = sound
    return made


def falling_call(g, what, movement):
    for owner in ("NavMovementComponent", "PawnMovementComponent", "MovementComponent", "CharacterMovementComponent"):
        try:
            return g.pure(f"{owner}:{what}", target=movement)
        except RuntimeError:
            continue
    raise RuntimeError("Could not create " + what)


def player(g):
    return g.cast(g.pure("ActorComponent:GetOwner"), ["CastToCharacter"], u.Character.static_class(), u.load_class(None, PLAYER))


def build():
    bp = pp.fresh_component(PATH, FUNCTIONS)
    pp.variables(bp, VARIABLES)
    me = pp.class_path(PATH)

    # Play(Sound): 2D at the web's out() gain x master (baked) and logged
    g, p = pp.function(bp, "Play", [("Sound", SOUND_TYPE)])
    g.run("GameplayStatics:PlaySound2D", Sound=p["Sound"], VolumeMultiplier=g.get("Volume"),
          OwningActor=g.pure("ActorComponent:GetOwner"))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Heard"), NewItem=p["Sound"])

    # Struck(Fatal): src/fall.js hurt: the thud at full strength, the ouch, the jolt, and the red cover unless fatal
    g, p = pp.function(bp, "Struck", [("Fatal", pp.BOOL)])
    g.set("Pending", False)
    g.set("HurtCount", g.op("Add_IntInt", A=g.get("HurtCount"), B=1))
    g.set("LastFatal", p["Fatal"])
    g.run(me + ":Play", Sound=g.get("HurtSound"))
    g.run(me + ":Play", Sound=g.get("OuchSound"))
    g.set("JoltT", 0.0)
    g.branch(g.pure("KismetMathLibrary:Not_PreBool", A=p["Fatal"]))
    g.set("CoverT", 0.0)

    # Land(Drop): src/fall.js land for a free drop of Drop cm
    g, p = pp.function(bp, "Land", [("Drop", pp.REAL)])
    who = player(g)
    g.set("LastDrop", p["Drop"])
    g.set("LastKind", 0)
    g.set("LowestOffset", 0.0)  # (the test log covers one landing at a time)
    g.set("MaxCover", 0.0)
    calm = g.op("BooleanAND", A=g.pure("KismetMathLibrary:Not_PreBool", A=g.get("Pending")),
                B=g.op("Less_DoubleDouble", A=g.get("PrevBlackout"), B=0))  # (a blackout from before, not this landing's own death)
    g.branch(calm)
    bigger = g.branch(g.op("LessEqual_DoubleDouble", A=p["Drop"], B=g.get("Soft")))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=p["Drop"], B=g.get("DipMin")))
    dip = g.op("FMin", A=g.get("DipMax"), B=g.op("Multiply_DoubleDouble", A=g.get("DipPer"), B=p["Drop"]))
    g.set("LastDip", dip)
    g.set("Offset", g.op("Subtract_DoubleDouble", A=g.get("Offset"), B=dip))
    g.set("LastKind", 1)
    h = g.fork(bigger, 700)
    soft = h.branch(h.op("Greater_DoubleDouble", A=p["Drop"], B=h.get("Hurt")))
    h.set("Pending", True)
    h.set("PendingAt", h.pure("KismetSystemLibrary:GetGameTimeInSeconds"))
    h.set("LastKind", 3)
    s = h.fork(soft, 1100)
    k = s.op("Multiply_DoubleDouble", B=0.5, A=s.op("FMin", A=1, B=s.op("Divide_DoubleDouble",
             A=s.op("Subtract_DoubleDouble", A=p["Drop"], B=s.get("Soft")),
             B=s.op("Subtract_DoubleDouble", A=s.get("Hurt"), B=s.get("Soft")))))
    count = s.pure("KismetArrayLibrary:Array_Length", TargetArray=s.get("KSteps"))
    step = s.op("Divide_DoubleDouble", A=0.5, B=s.op("Conv_IntToDouble", InInt=s.op("Subtract_IntInt", A=count, B=1)))
    index = s.op("Clamp", Value=s.op("Round", A=s.op("Divide_DoubleDouble", A=k, B=step)), Min=0,
                 Max=s.op("Subtract_IntInt", A=count, B=1))
    s.run(me + ":Play", Sound=s.item(s.get("LandingSounds"), index))
    s.set("LastDip", s.get("SoftDip"))
    s.set("Offset", s.op("Subtract_DoubleDouble", A=s.get("Offset"), B=s.get("SoftDip")))
    s.set("LastKind", 2)

    # Detect(): Falling -> on the ground is a landing; the drop as #2284's OnLanded measures it
    g, _ = pp.function(bp, "Detect")
    who = player(g)
    movement = g.get("CharacterMovement", "/Script/Engine.Character", who)
    falling = falling_call(g, "IsFalling", movement)
    ground = falling_call(g, "IsMovingOnGround", movement)
    g.set("Landed", g.op("BooleanAND", A=g.get("WasFalling"),
                         B=g.op("BooleanAND", A=g.pure("KismetMathLibrary:Not_PreBool", A=falling), B=ground)))
    g.set("WasFalling", falling_call(g, "IsFalling", g.get("CharacterMovement", "/Script/Engine.Character", who)))
    g.branch(g.get("Landed"))
    z = pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=g.pure("Actor:K2_GetActorLocation", target=who)), "Z")
    g.run(me + ":Land", Drop=g.op("Subtract_DoubleDouble", A=g.get("FallFromZ", PLAYER, who), B=z))

    # Confirm(): a pending hurt is confirmed by the life it cost (Lives down, or Deaths up: a death refills Lives)
    g, _ = pp.function(bp, "Confirm")
    who = player(g)
    g.set("Died", g.op("Greater_IntInt", A=g.get("Deaths", PLAYER, who), B=g.get("PrevDeaths")))
    g.set("Hit", g.op("BooleanOR", A=g.get("Died"), B=g.op("Less_IntInt", A=g.get("Lives", PLAYER, who), B=g.get("PrevLives"))))
    g.set("PrevLives", g.get("Lives", PLAYER, who))
    g.set("PrevDeaths", g.get("Deaths", PLAYER, who))
    g.set("PrevBlackout", g.get("BlackoutT", PLAYER, who))
    g.branch(g.get("Pending"))
    later = g.branch(g.get("Hit"))
    g.run(me + ":Struck", Fatal=g.get("Died"))
    h = g.fork(later, 600)
    waited = h.op("Subtract_DoubleDouble", A=h.pure("KismetSystemLibrary:GetGameTimeInSeconds"), B=h.get("PendingAt"))
    h.branch(h.op("Greater_DoubleDouble", A=waited, B=h.get("AckSeconds")))
    h.set("Pending", False)

    # Forget(): something else wrote BaseEyeHeight since the last frame; the offset applied before is gone with it
    g, _ = pp.function(bp, "Forget")
    who = player(g)
    moved = g.op("Greater_DoubleDouble", B=0.01, A=g.op("Abs", A=g.op("Subtract_DoubleDouble",
                 A=g.get("BaseEyeHeight", PAWN, who), B=g.get("Written"))))
    g.branch(g.op("BooleanAND", A=moved, B=g.op("NotEqual_DoubleDouble", A=g.get("Applied"), B=0)))
    g.set("Applied", 0.0)

    # Move(Delta): the jolt down onto the ground over JoltTime, else the dip eases back (settleEye)
    g, p = pp.function(bp, "Move", [("Delta", pp.REAL)])
    easing = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("JoltT"), B=0))
    g.set("JoltT", g.op("Add_DoubleDouble", A=g.get("JoltT"), B=p["Delta"]))
    k = g.op("FMin", A=1, B=g.op("Divide_DoubleDouble", A=g.get("JoltT"), B=g.get("JoltTime")))
    g.set("Offset", g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.get("Jolt"), B=-1),
                         B=g.op("Multiply_DoubleDouble", A=k, B=k)))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("JoltT"), B=g.get("JoltTime")))
    g.set("JoltT", -1.0)
    h = g.fork(easing, 600)
    keep = h.op("Subtract_DoubleDouble", A=1, B=h.op("FMin", A=1, B=h.op("Multiply_DoubleDouble", A=p["Delta"], B=h.get("EyeEase"))))
    h.set("Offset", h.op("Multiply_DoubleDouble", A=h.get("Offset"), B=keep))
    h.set("Offset", h.op("SelectFloat", A=0, B=h.get("Offset"),
                         bPickA=h.op("Less_DoubleDouble", A=h.op("Abs", A=h.get("Offset")), B=SETTLED)))

    # Eye(Delta): apply only the change of the offset to BaseEyeHeight
    g, p = pp.function(bp, "Eye", [("Delta", pp.REAL)])
    who = player(g)
    g.run(me + ":Forget")
    g.run(me + ":Move", Delta=p["Delta"])
    g.set("LowestOffset", g.op("FMin", A=g.get("LowestOffset"), B=g.get("Offset")))
    g.branch(g.op("NotEqual_DoubleDouble", A=g.get("Offset"), B=g.get("Applied")))
    g.set("BaseEyeHeight", g.op("Add_DoubleDouble", A=g.get("BaseEyeHeight", PAWN, who),
                                B=g.op("Subtract_DoubleDouble", A=g.get("Offset"), B=g.get("Applied"))), PAWN, who)
    g.set("Applied", g.get("Offset"))
    g.set("Written", g.get("BaseEyeHeight", PAWN, who))

    # Cover(Delta): src/fall.js paint of a survived hurt; a death's blackout (BlackoutT >= 0) owns the fade
    g, p = pp.function(bp, "Cover", [("Delta", pp.REAL)])
    who = player(g)
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("CoverT"), B=0))
    alive = g.branch(g.op("Less_DoubleDouble", A=g.get("BlackoutT", PLAYER, who), B=0))
    g.set("CoverT", g.op("Add_DoubleDouble", A=g.get("CoverT"), B=p["Delta"]))
    t, red, back, top = g.get("CoverT"), g.get("Red"), g.get("Back"), g.get("CoverAlpha")
    rise = g.op("Divide_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=top, B=t), B=red)
    fade = g.op("Multiply_DoubleDouble", A=top, B=g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=1,
                B=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=t, B=red), B=back))))
    alpha = g.op("SelectFloat", A=rise, B=fade, bPickA=g.op("Less_DoubleDouble", A=t, B=red))
    g.set("CoverNow", alpha)  # (stored: the pure alpha would be read again after CoverT changes)
    g.set("MaxCover", g.op("FMax", A=g.get("MaxCover"), B=g.get("CoverNow")))
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.run("PlayerCameraManager:SetManualCameraFade", target=camera, InFadeAmount=g.get("CoverNow"),
          Color=g.op("MakeColor", R=g.get("CoverRed"), G=0, B=0, A=1), bInFadeAudio=False)
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("CoverT"), B=g.op("Add_DoubleDouble", A=red, B=back)))
    g.set("CoverT", -1.0)
    g.set("CoverNow", 0.0)
    g.run("PlayerCameraManager:StopCameraFade", target=g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    d = g.fork(alive, 900)
    d.set("CoverT", -1.0)

    g = pp.events(bp)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    delta = pp.out(tick, "DeltaSeconds")
    g.run(me + ":Detect")
    g.run(me + ":Confirm")
    g.run(me + ":Eye", Delta=delta)
    g.run(me + ":Cover", Delta=delta)
    pp.compiled(bp)
    return bp


def spec(P, master):
    parts = [Path(__file__), Path(pp.__file__), Path(audio.__file__)]
    blob = b"".join(p.read_bytes().replace(b"\r\n", b"\n") for p in parts)
    return hashlib.sha256(blob + json.dumps({"params": P, "master": master}, sort_keys=True).encode()).hexdigest()


def main(argv):
    P = params()
    master = json.loads(AUDIO_PARAMS.read_text(encoding="utf-8"))["masterGain"]
    want = spec(P, master)
    exists = pp.ASSETS.does_asset_exist(PATH)
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), SPEC_TAG) if exists else ""
    if "--check" in argv:
        if stored != want:
            raise RuntimeError(f"{PATH} is not built from these inputs (stored {stored[:16]}, want {want[:16]})")
        u.log(f"LUNDEN_LANDING {PATH}: check passed, spec {want[:16]}")
    elif stored == want and "--force" not in argv:
        u.log(f"LUNDEN_LANDING {PATH}: unchanged, nothing saved")
    else:
        project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
        made = sounds(project)
        bp = build()
        cdo = u.get_default_object(bp.generated_class())
        for name, value in defaults(P, master).items():
            cdo.set_editor_property(name, value)
        cdo.set_editor_property("LandingSounds", [made[k] for k in audio.K_STEPS if k <= 0.5])
        cdo.set_editor_property("HurtSound", made[1.0])
        cdo.set_editor_property("OuchSound", made["ouch"])
        pp.ASSETS.set_metadata_tag(bp, SPEC_TAG, want)
        if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + PATH)
        u.log(f"LUNDEN_LANDING {PATH}: saved, spec {want[:16]}, {len(made)} sounds")
    u.log("LUNDEN_LANDING_OK")


main(sys.argv[1:])
