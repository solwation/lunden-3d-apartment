"""#3066: the harpoon gun in its cushion box on the south shore of Höje å (#1953; the web's src/harpoon.js Harpoon, a Holdable,
src/harpoonflight.js, patio.js dynbox with `inside: 'harpoon'`).

    run-python.ps1 tools/unreal-engine/python/build_harpoon.py [--check]

Inputs: tools/unreal-engine/harpoon-contract.json (harpoon-contract.mjs, from the web's own modules: the gun's, the spear's and
the box's triangles, the lid's storage row, the home pose, the carry row, HARPOON's numbers) and audio-params.json (the master
gain). Committed (Git LFS, Content/Lunden/Harpoon; BPC_LundenHand calls the controller): BP_LundenHarpoon.
Generated (Content/Lunden/Generated/Harpoon): the meshes, their materials and the two baked sounds. In Level_l1007_interaction
(tag harpoon:3066): the box, its lid (a storage row `furn_harpoon_lid`, so E opens and shuts it like a cupboard's front), the
gun (the carry thing `furn_harpoon`, its grab box `carry:furn_harpoon`), the spear docked on it, the line, the fish the spear
brings back and the controller.

The hand (build_hand.py, harpoon_hand.py) takes, pockets and puts it back as a carry item. BP_LundenHarpoon follows the web:
  - in the box it is seen and can be taken only while the lid is open (Harpoon.target / idle: the gun and its grab box);
  - taken (Holdable.take, Harpoon.onTake) the click; put down, back or pocketed (Harpoon.onPut / abort) the spear is back;
  - a click or the pad's RT with it in the hand (ShootHeld, `clickIsUse`: the click never puts it down) shoots the spear
    (Harpoon.shoot: from HARPOON ahead/down in front of the eye along the view, at `speed`, the thwip, bubbles under water),
    unless the spear is out (harpoonflight.js fireSpear);
  - the spear's flight (stepSpear): in Höje å's water (BP_LundenRiverFishing.RiverProject: within the river's half width and
    under its water line) slowed by `drag` and sinking `sink`, in the air falling with `gravity`; tied to the gun: at `line`
    from the muzzle or after `flight` s it turns back; its point's step meets a river fish (spearHit against each fish's
    place, radius hit.fish + hit.len x its length) or something solid (a Camera-channel trace past Höje å's surface; the
    web's ray test and the terrain): a fish is struck (Harpoon.strike: it comes back on the spear, it leaves the river as the
    rod's catch does, the splash), a solid surface holds it `stuck` s (stickSpear, the splat), then it is reeled back at
    `reel` (reelSpear, its point away from the gun); back in the gun (Harpoon.landed) a fish is laid at the player's feet as
    a kept catch (BP_LundenRiverFishing.KeepLaid, Fishing.landSpeared) with the web's words, counted as the rod's catch
    (BP_LundenRiverFishing.CountCatch, main.js onCatch, #2355: the statistics, the fishing quest, its Djurbok card);
  - the line from the muzzle to the spear while it is out.
#2355: the weekly shark's fin is a target too (Harpoon.collect: radius hit.shark round its controller, 0.3 m under the water
line): struck, the spear comes back empty and BP_LundenRiverFishing.SpearShark asks the room; back in the gun SpearSharkBack
lets the station lay the fin at the feet ("Du harpunerade hajen! …", onSharkCatch) or say it tore loose.
#2355: the swimmer's attacking shark (#1947, BP_LundenRiverSwim's AttackPhase from river_shark_attack.py) is a target while it
is on its way (Harpoon.collect, sharkHunt.target: phase warn and its fin more than half up; the target 0.3 m under the water
line at its place, radius hit.shark). Struck (HunterStruck, SharkHunt.harpooned) the attack is over: it sinks away (AttackPhase
2) with the usual pause before the next one (attack.again, test.again with AttackTest); no room is asked, and back in the gun
the fin lies at the feet as the weekly shark's harpooned fin does (BP_LundenRiverFishing.LandSpearedShark).
#3343: the room's verdict (Harpoon.landed, HARPOON.verdict): river_fish_catch.py asks the room for our catch and the launcher
writes its answer as `rf-verdict <seq> <fish> <1|0>` (SharedRiverFish.cs). Back in the gun a fish catch waits (Waiting, Step
asks again) while joined and no answer is heard, up to VerdictWait s from the strike; a slip (0) says "Fisken slet sig från
harpunen" and lays nothing. Intended deviation: the launcher calls a refusal a slip only while the room lists that fish as
caught (somebody else had it first); a refusal by the room's reach check (the baked fish need not swim where the web's do),
no answer within the wait and offline play are believed, where the web calls the catch lost. A swimmer's catch (BP_LundenRiverSwim
Phase not dry) lies ashore (Fishing.spearSpot, BankSpot): on the swim chain's dry exit straight across their side of the river
(river_frame's BankNeg / BankPos, where the climb out goes) when it is within HARPOON.bank and its ground (FloorAt) is more than
0.3 m over the water, "Den ligger på stranden."; else at the feet. (The web searches that line outward in 0.5 m steps.)
Not ported: the second fish target just over the surface (the web draws its fish there; Unreal
draws them where they swim, #2952) and the box as a seat or a put-down surface.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import basket_flight as v  # noqa: E402
import lift_audio  # noqa: E402
import player_parts as pp  # noqa: E402
import tracked_assets  # noqa: E402
from build_interaction import DOOR, GRAB_MIN, attach, build_storage, visibility_pick  # noqa: E402
from build_jetpack import build_mesh, fresh_material, wire  # noqa: E402
from build_nerf import import_file  # noqa: E402
from build_network_peers import local_value  # noqa: E402
from river_fish import expr, linear  # noqa: E402

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
CONTRACT_FILE = PROJECT.parents[1] / "tools/unreal-engine/harpoon-contract.json"
AUDIO_PARAMS = PROJECT.parents[1] / "tools/unreal-engine/audio-params.json"
ACTOR = "/Game/Lunden/Harpoon/BP_LundenHarpoon"
GEN = "/Game/Lunden/Generated/Harpoon"
SURFACE = GEN + "/M_LundenHarpoonSurface"
GUN_MESH, SPEAR_MESH = GEN + "/SM_LundenHarpoonGun", GEN + "/SM_LundenHarpoonSpear"
BOX_MESH, LID_MESH = GEN + "/SM_LundenHarpoonBox", GEN + "/SM_LundenHarpoonLid"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
FISHING = "/Game/Lunden/Generated/RiverFishing/BP_LundenRiverFishing"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
EFFECTS = "/Game/Lunden/Audio/SC_LundenEffects"
ATTENUATION = "/Game/Lunden/Audio/ATT_LundenWindowWind"  # (window_audio.py: the web panner's inverse model, ref 1.2 m)
CLICK, SPLAT = "/Game/Lunden/Nerf/Audio/SW_LundenNerfClick", "/Game/Lunden/Nerf/Audio/SW_LundenNerfSplat"  # (sfx.click, sfx.splat)
BUBBLES = "/Game/Lunden/Generated/DiveAudio/SW_LundenDiveBubbles3"  # sfx.bubbles(3, …) (dive_audio.py)
RIVER_MATERIALS = "/Game/Lunden/Generated/RiverMaterials/"  # Höje å's surface (build_bestiary.py: a ray passes it)
FLAG = "Lunden.Harpoon"
TAG = "harpoon:3066"
ITEM = "furn_harpoon"
LID = "furn_harpoon_lid"
LINE_COLOUR = "#f2f0e2"  # the web's LineBasicMaterial
LINE_RADIUS = 0.15  # cm: the line's thickness (the web draws a 1 px line; *guess*)
BUBBLE_LEVEL = 0.5  # Harpoon.shoot: sfx.bubbles(3, 0.5)
SHARK_HIT = -2  # #2355: BestFish / Catch for the weekly shark's fin (a fish is its index, none -1)
HUNTER_HIT = -3  # #2355: BestFish / Catch for the swimmer's attacking shark (#1947)
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"  # #3343: the launcher's Shared table (rf-verdict)
SWIM = "/Game/Lunden/Generated/SiteWorld/BP_LundenRiverSwim"  # river_swim.py (built by build_site.py): the attacking shark's state
SHARK_FILE = PROJECT.parents[1] / "tools/unreal-engine/shark-contract.json"  # attack.again / attack.test.again
WARN = 1  # river_shark_attack.py AttackPhase: 0 idle, 1 on its way (the web's 'warn'), 2 leaving
SOLID_PASSES = 3  # traces past Höje å's surface per step (Unreal only: the web leaves the water mesh out of its ray test)
ASSETS, BP, MEL = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.MaterialEditingLibrary
K, A = "KismetSystemLibrary:", "KismetArrayLibrary:"
OBJECT = BP.get_object_reference_type(u.Actor.static_class())
MESH_ACTOR = BP.get_object_reference_type(u.StaticMeshActor.static_class())
SR = lift_audio.SAMPLE_RATE

# the web bodies this file transcribes (harpoon-contract.json transcribed); a changed body fails the build until re-transcribed
TRANSCRIBED = {}


def contract():
    C = json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))
    if C.get("issue") != 3066:
        raise RuntimeError(f"{CONTRACT_FILE}: not the #3066 harpoon contract (run harpoon-contract.mjs)")
    for key, sha in TRANSCRIBED.items():
        if C["transcribed"].get(key) != sha:
            raise RuntimeError(f"The web's {key} changed: re-transcribe it in build_harpoon.py, then update TRANSCRIBED")
    return C


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


def along_x(axes):
    """The spear's mesh lies along +X here (the web's along +z, Unreal Y): its frame turned so X' = Y, Y' = -X."""
    return {"x": axes["y"], "y": [-c for c in axes["x"]], "z": axes["z"]}


def spear_tris(tris):
    turn = lambda p: [p[1], -p[0], p[2]]  # noqa: E731 (a rotation: det 1)
    return [[*map(turn, t[:3]), *map(turn, t[3:6])] for t in tris]


# ---------- the sounds (src/audio.js sfx.thwip / sfx.splash; the click, the splat and the bubbles are baked already) ----------

def thwip():
    """sfx.thwip: band-passed noise (2600 Hz, Q 2.5) over 0.12 s at 0.3 (attack 4 ms) and a sine 900 -> 2200 Hz over 0.1 s at
    0.05; out(pos, 0.7)."""
    m = lift_audio.Mix(0.16, 3066)
    m.noise(0, 0.12, "bandpass", 2600, 2.5, 0.3, attack=0.004)
    m.tone(0, 0.1, 900, 2200, 0.05)
    return [x * 0.7 for x in m.out]


def splash():
    """sfx.splash: low-passed noise (1400 Hz, Q 0.7) over 0.7 s at 0.5 (attack 20 ms), high-passed noise (3000 Hz) from 20 ms
    over 0.35 s at 0.18 (attack 10 ms), a sine 140 -> 55 Hz over 0.25 s at 0.5 and four rising blips (420 + r300 -> 900 + r500
    Hz, 80 ms at 0.05) from 0.25 s, 90 ms apart (+ r40 ms); out(pos, 1). The random numbers baked once (seed 30661)."""
    m = lift_audio.Mix(0.75, 30661)
    m.noise(0, 0.7, "lowpass", 1400, 0.7, 0.5, attack=0.02)
    m.noise(0.02, 0.35, "highpass", 3000, 1.0, 0.18, attack=0.01)
    m.tone(0, 0.25, 140, 55, 0.5)
    for i in range(4):
        m.tone(0.25 + i * 0.09 + m.rng.random() * 0.04, 0.08, 420 + m.rng.random() * 300, 900 + m.rng.random() * 500, 0.05)
    return m.out


def sounds(stamp):
    effects = ASSETS.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    staging = PROJECT / "Saved" / "LundenHarpoon"
    staging.mkdir(parents=True, exist_ok=True)
    made = {}
    for key, samples in (("Thwip", thwip), ("Splash", splash)):
        name = "SW_LundenHarpoon" + key
        path = f"{GEN}/{name}"
        sound = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
        if not sound or ASSETS.get_metadata_tag(sound, FLAG) != stamp:
            wav = staging / (name + ".wav")
            lift_audio.write(wav, samples())
            sound = import_file(wav, GEN, name)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("sound_class_object", effects)
            _save(sound, stamp)
        made[key] = sound
    for key, path in (("Click", CLICK), ("Splat", SPLAT), ("Bubbles", BUBBLES)):
        made[key] = ASSETS.load_asset(path)
        if not made[key]:
            raise RuntimeError(f"Missing {path} (build_nerf.py / build_site.py first)")
    return made


# ---------- materials and meshes ----------

def _stamped(path, stamp):
    return ASSETS.does_asset_exist(path) and ASSETS.get_metadata_tag(ASSETS.load_asset(path), FLAG) == stamp


def _save(asset, stamp):
    ASSETS.set_metadata_tag(asset, FLAG, stamp)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def materials(C, stamp):
    """M_LundenHarpoonSurface (lit: Colour, Roughness, Metallic) and an instance per colour: the gun's and the spear's
    parts (the web's one vertex-coloured MeshStandardMaterial, roughness .55, metalness .15), the box's two tones and the line."""
    if not _stamped(SURFACE, stamp):
        m = fresh_material(SURFACE)
        wire(expr(m, u.MaterialExpressionVectorParameter, -500, 0, parameter_name="Colour", default_value=u.LinearColor(1, 1, 1, 1)),
             u.MaterialProperty.MP_BASE_COLOR, "RGB")
        wire(expr(m, u.MaterialExpressionScalarParameter, -500, 200, parameter_name="Roughness", default_value=0.5), u.MaterialProperty.MP_ROUGHNESS)
        wire(expr(m, u.MaterialExpressionScalarParameter, -500, 300, parameter_name="Metallic", default_value=0.0), u.MaterialProperty.MP_METALLIC)
        MEL.recompile_material(m)
        _save(m, stamp)
    surface = ASSETS.load_asset(SURFACE)
    look = C["model"]["look"]
    looks = {c: {"colour": c, "roughness": look["roughness"], "metalness": look["metalness"]}
             for c in {*C["model"]["gun"], *C["model"]["spear"]}}
    looks.update({k: dict(l) for k, l in C["box"]["looks"].items()})
    looks["line"] = {"colour": LINE_COLOUR, "roughness": 0.9, "metalness": 0}
    made = {}
    for key, l in looks.items():
        name = "MI_LundenHarpoon" + key.lstrip("#").capitalize()
        path = f"{GEN}/{name}"
        if _stamped(path, stamp):
            made[key] = ASSETS.load_asset(path)
            continue
        mi = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else u.AssetToolsHelpers.get_asset_tools().create_asset(
            name, GEN, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mi.set_editor_property("parent", surface)
        MEL.set_material_instance_vector_parameter_value(mi, "Colour", linear(l["colour"]))
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", float(l["roughness"]))
        MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", float(l["metalness"]))
        _save(mi, stamp)
        made[key] = mi
    return made


def meshes(C, mats, stamp):
    M, B = C["model"], C["box"]
    return {
        "gun": build_mesh(GUN_MESH, [(c.lstrip("#"), mats[c], tris) for c, tris in M["gun"].items()], stamp),
        "spear": build_mesh(SPEAR_MESH, [(c.lstrip("#"), mats[c], spear_tris(tris)) for c, tris in M["spear"].items()], stamp),
        "box": build_mesh(BOX_MESH, [(k, mats[k], tris) for k, tris in B["body"].items()], stamp),
        "lid": build_mesh(LID_MESH, [(k, mats[k], tris) for k, tris in B["lid"]["triangles"].items()], stamp),
    }


# ---------- BP_LundenHarpoon ----------

def variables(hand_class, fishing_class, door_class, swim_class):
    snd = BP.get_object_reference_type(u.SoundBase.static_class())
    return {
        # constants (instance-editable, set by place from the contract)
        "Gun": OBJECT, "GunPick": OBJECT, "Spear": MESH_ACTOR, "Line": MESH_ACTOR, "Carried": MESH_ACTOR,
        "Lid": BP.get_object_reference_type(door_class), "HomeLocation": pp.VEC, "Muzzle": pp.VEC, "SpearHome": pp.VEC,
        "SpearHomeRot": pp.ROT, "CarriedLocation": pp.VEC, "CarriedRot": pp.ROT, "SpearLen": pp.REAL, "Speed": pp.REAL,
        "Drag": pp.REAL, "Sink": pp.REAL, "Gravity": pp.REAL, "LineLen": pp.REAL, "FlightMax": pp.REAL, "StuckTime": pp.REAL,
        "Reel": pp.REAL, "HitFish": pp.REAL, "HitLen": pp.REAL, "HitShark": pp.REAL, "Ahead": pp.REAL, "Down": pp.REAL, "UseGap": pp.REAL,
        "Depth": pp.REAL, "LineRadius": pp.REAL, "SayFirst": pp.STRING, "SayLast": pp.STRING,
        "ClickSound": snd, "ThwipSound": snd, "BubblesSound": snd, "SplashSound": snd, "SplatSound": snd, "Volume": pp.REAL,
        "Attenuation": BP.get_object_reference_type(u.SoundAttenuation.static_class()),
        # state
        "Hand": BP.get_object_reference_type(hand_class), "Fishing": BP.get_object_reference_type(fishing_class),
        "Held": pp.BOOL, "Shown": pp.BOOL, "Phase": pp.INT, "P": pp.VEC, "Vel": pp.VEC, "PT": pp.REAL, "FiredAt": pp.REAL,
        "Catch": pp.INT, "BestFish": pp.INT, "BestK": pp.REAL, "SharkHits": pp.INT, "HunterHits": pp.INT,
        "Swim": BP.get_object_reference_type(swim_class),
        # #3343: the room's verdict on a fish catch (rf-verdict) and the swimmer's bank spot (Fishing.spearSpot)
        "Room": BP.get_object_reference_type(u.load_class(None, pp.class_path(ROOM))), "VerdictSeen": pp.INT, "StruckAt": pp.REAL,
        "Waiting": pp.BOOL, "VerdictWait": pp.REAL, "Bank": pp.REAL, "AshoreLift": pp.REAL, "SayLost": pp.STRING,
        "SayFeet": pp.STRING, "SayShore": pp.STRING, "VSeq": pp.INT, "VFish": pp.INT, "VOk": pp.BOOL, "VFound": pp.BOOL,
        "SpotAshore": pp.BOOL, "SpotAt": pp.VEC, "SpotYaw": pp.REAL, "Slips": pp.INT, "Ashores": pp.INT, "LastSpot": pp.VEC,
        # test log
        "Shots": pp.INT, "Hits": pp.INT, "Sticks": pp.INT, "Landings": pp.INT, "Takes": pp.INT, "Puts": pp.INT, "Asks": pp.INT,
        "Wets": pp.INT, "LastStick": pp.VEC, "LastCatchCm": pp.INT,
    }


READY, OUT, STUCK, BACK = range(4)


def play(g, sound, at, k=1.0):
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get(sound), Location=at,
          VolumeMultiplier=v.f(g, "Multiply", A=g.get("Volume"), B=k), AttenuationSettings=g.get("Attenuation"))


def side(g, y):
    """A Sequence: returns the branch run first (then_0, drawn on row y); `g` goes on after it (then_1)."""
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    return g.fork(pp.out(seq, "then_0"), y)


def phase_is(g, value):
    return g.op("EqualEqual_IntInt", A=g.get("Phase"), B=value)


def location(g, name):
    return g.pure("Actor:K2_GetActorLocation", target=g.get(name))


def hunter_graphs(bp, base):
    """#2355: the swimmer's attacking shark as the spear's target (Harpoon.collect's `hunter`, SharkHunt.target / harpooned)."""
    swim_cp = pp.class_path(SWIM)
    again = json.loads(SHARK_FILE.read_text(encoding="utf-8"))["attack"]
    # FindSwim(): the local swim reach's actor (it holds the attacking shark)
    g, _ = pp.function(bp, "FindSwim")
    g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("Swim"))))
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=swim_cp)
    g.branch(g.pure(K + "IsValid", Object=found))
    g.set("Swim", g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, swim_cp)))

    # HunterHit(From, To): sharkHunt.target(): while it is on its way with its fin more than half up, 0.3 m under the water
    # line at its place (AttackPos's Z is the water line there), radius hit.shark: BestFish HUNTER_HIT when met first
    g, p = pp.function(bp, "HunterHit", [("From", pp.VEC), ("To", pp.VEC)])
    g.run(base + "FindSwim")
    g.branch(g.pure(K + "IsValid", Object=g.get("Swim")))
    g.branch(g.op("EqualEqual_IntInt", A=g.get("AttackPhase", swim_cp, g.get("Swim")), B=WARN))
    g.branch(g.op("Greater_DoubleDouble", A=g.get("AttackShow", swim_cp, g.get("Swim")), B=0.5))
    seg = local_value(g, "HSeg", pp.VEC, v.sub(g, p["To"], p["From"]))
    l2 = local_value(g, "HL2", pp.REAL, v.dot(g, seg, seg))
    w = v.sub(g, v.sub(g, g.get("AttackPos", swim_cp, g.get("Swim")), v.vec(g, 0.0, 0.0, 30.0)), p["From"])
    k = local_value(g, "Kh", pp.REAL, g.op("SelectFloat", A=g.op("FClamp", Value=v.f(g, "Divide", A=v.dot(g, w, seg), B=g.op("FMax", A=l2, B=1e-6)), Min=0.0, Max=1.0),
                                            B=0.0, bPickA=g.op("Greater_DoubleDouble", A=l2, B=0.0)))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.op("VSize", A=v.sub(g, w, v.mul(g, seg, k))), B=g.get("HitShark")))
    g.branch(g.op("Less_DoubleDouble", A=k, B=g.get("BestK")))
    g.set("BestFish", HUNTER_HIT)
    g.set("BestK", k)

    # HunterStruck() -> Struck: SharkHunt.harpooned: on its way, the attack is over (it leaves, sinking) with the usual pause
    g, _ = pp.function(bp, "HunterStruck", [], [("Struck", pp.BOOL)])
    g.run(base + "FindSwim")
    g.fork(g.branch(g.pure(K + "IsValid", Object=g.get("Swim"))), g.y + 300).ret(Struck=False)
    g.fork(g.branch(g.op("EqualEqual_IntInt", A=g.get("AttackPhase", swim_cp, g.get("Swim")), B=WARN)), g.y + 450).ret(Struck=False)
    g.set("AttackPhase", 2, swim_cp, g.get("Swim"))
    g.set("AttackCool", g.op("SelectFloat", A=float(again["test"]["again"]), B=float(again["again"]),
                             bPickA=g.get("AttackTest", swim_cp, g.get("Swim"))), swim_cp, g.get("Swim"))
    g.set("HunterHits", g.op("Add_IntInt", A=g.get("HunterHits"), B=1))
    g.ret(Struck=True)


def _rejoin(g, *pins):
    """g's chain goes on from a Branch (always true) that the other exec pins also reach."""
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in (g.exec, *pins):
        pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")


def verdict_graphs(bp, base):
    """#3343: the room's verdict on a speared fish (Harpoon.landed: "Fisken slet sig från harpunen") and the swimmer's bank spot
    (Fishing.spearSpot)."""
    room_cp, swim_cp, S = pp.class_path(ROOM), pp.class_path(SWIM), "KismetStringLibrary:"
    # FindRoom(): the player's shared-room component (the launcher's Shared table)
    g, _ = pp.function(bp, "FindRoom")
    g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("Room"))))
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=pawn))
    g.set("Room", pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=room_cp), ROOM))

    # ReadVerdict(): the launcher's `rf-verdict <seq> <fish> <1|0>` row (SharedRiverFish.cs) into VFound / VSeq / VFish / VOk
    g, _ = pp.function(bp, "ReadVerdict")
    g.set("VFound", False)
    g.run(base + "FindRoom")
    g.branch(g.pure(K + "IsValid", Object=g.get("Room")))
    g.branch(g.get("Joined", room_cp, g.get("Room")))
    packet = local_value(g, "Packet", pp.STRING, g.get("Previous", room_cp, g.get("Room")))
    at = local_value(g, "At", pp.INT, g.pure(S + "FindSubstring", SearchIn=packet, Substring="\nrf-verdict\t", bUseCase=True,
                                                bSearchFromEnd=False, StartPosition=0))
    g.branch(g.op("GreaterEqual_IntInt", A=at, B=0))
    first = g.op("Add_IntInt", A=at, B=1)
    end = g.pure(S + "FindSubstring", SearchIn=packet, Substring="\n", bUseCase=True, bSearchFromEnd=False, StartPosition=first)
    total = g.pure(S + "Len", S=packet)
    length = g.op("Subtract_IntInt", A=g.op("SelectInt", A=total, B=end, bPickA=g.op("Less_IntInt", A=end, B=0)), B=first)
    row = local_value(g, "Row", pp.array(pp.STRING), g.pure(S + "ParseIntoArray", SourceString=g.pure(
        S + "GetSubstring", SourceString=packet, StartIndex=first, Length=length), Delimiter="\t", CullEmptyStrings=False))
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=row), B=4))
    g.set("VSeq", g.pure(S + "Conv_StringToInt", InString=g.item(row, 1)))
    g.set("VFish", g.pure(S + "Conv_StringToInt", InString=g.item(row, 2)))
    g.set("VOk", g.pure(S + "EqualEqual_StrStr", A=g.item(row, 3), B="1"))
    g.set("VFound", True)

    # BankSpot(): Fishing.spearSpot: a swimmer's catch lies ashore, on the dry exit straight across their side of the river
    # (river_frame's BankNeg / BankPos, the swim's own climb-out spot) when it is within Bank of them and its ground is more
    # than AshoreLift over the water; else (SpotAshore false) at the feet as before
    g, _ = pp.function(bp, "BankSpot")
    g.set("SpotAshore", False)
    g.run(base + "FindSwim")
    g.branch(g.pure(K + "IsValid", Object=g.get("Swim")))
    swim = g.get("Swim")
    g.branch(g.op("NotEqual_IntInt", A=g.get("Phase", swim_cp, swim), B=0))  # (river_swim DRY)
    who = g.cast(g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0), ["CastToCharacter"], u.Character.static_class())
    frame = g.node_of(swim_cp + ":WaterFrame", target=g.get("Swim"), Point=g.pure("Actor:K2_GetActorLocation", target=who))
    g.branch(pp.out(frame, "Found"))
    across = pp.out(frame, "Across")
    right = g.op("GreaterEqual_DoubleDouble", A=across, B=0.0)
    bank = local_value(g, "Exit", pp.REAL, g.op("SelectFloat", A=pp.out(frame, "BankPos"), B=pp.out(frame, "BankNeg"), bPickA=right))
    g.branch(g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=bank, B=0.0),
                  B=g.op("LessEqual_DoubleDouble", A=v.f(g, "Subtract", A=bank, B=g.op("Abs", A=across)), B=g.get("Bank"))))
    signed = g.op("SelectFloat", A=bank, B=v.f(g, "Multiply", A=bank, B=-1.0), bPickA=right)
    spot = local_value(g, "Ashore", pp.VEC, v.add(g, v.add(g, pp.out(frame, "Origin"), v.mul(g, pp.out(frame, "Down"), pp.out(frame, "Along"))),
                                                  v.mul(g, pp.out(frame, "Cross"), signed)))
    water = pp.out(frame, "Water")
    floor = g.node_of(swim_cp + ":FloorAt", target=g.get("Swim"), Pawn=who, Point=spot, Water=water)
    g.branch(g.op("BooleanAND", A=pp.out(floor, "Found"),
                  B=g.op("Greater_DoubleDouble", A=pp.out(floor, "Height"), B=v.f(g, "Add", A=water, B=g.get("AshoreLift")))))
    x, y, _ = v.brk(g, spot)
    g.set("SpotAt", v.vec(g, x, y, v.f(g, "Add", A=pp.out(floor, "Height"), B=4.0)))  # (LandNearPlayer's 4 cm over the ground)
    # (along the bank, as LandNearPlayer lays a catch for a player facing downstream)
    g.set("SpotYaw", v.f(g, "Add", A=g.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=g.op("MakeRotFromX", X=pp.out(frame, "Down"))), B=90.0))
    g.set("SpotAshore", True)


def graphs(bp, base, hand_cp, fishing_cp, door_cp):
    # FindHand(): the local player's hand, and this controller ticks after it (the gun is where the hand holds it)
    g, _ = pp.function(bp, "FindHand")
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=pawn))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=hand_cp)
    g.branch(g.pure(K + "IsValid", Object=found))
    g.set("Hand", pp.cast_component(g, found, HAND))
    g.run("Actor:AddTickPrerequisiteComponent", PrerequisiteComponent=g.get("Hand"))

    # FindFishing(): the river's fishing station (Level_RiverFishing, always streamed): the fish, the river, the catches
    g, _ = pp.function(bp, "FindFishing")
    g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("Fishing"))))
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=fishing_cp)
    g.branch(g.pure(K + "IsValid", Object=found))
    g.set("Fishing", g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, fishing_cp)))

    hunter_graphs(bp, base)
    verdict_graphs(bp, base)  # #3343

    # MuzzleAt() -> At: where the line is tied (Harpoon.muzzle)
    g, _ = pp.function(bp, "MuzzleAt", [], [("At", pp.VEC)])
    g.ret(At=g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=g.get("Gun")), Location=g.get("Muzzle")))

    # Wet(Point) -> Yes: Harpoon.wet: under Höje å's water line within its half width (the fishing station's river line)
    g, p = pp.function(bp, "Wet", [("Point", pp.VEC)], [("Yes", pp.BOOL)])
    g.run(base + "FindFishing")
    g.fork(g.branch(g.pure(K + "IsValid", Object=g.get("Fishing"))), g.y + 300).ret(Yes=False)
    river = g.node_of(fishing_cp + ":RiverProject", target=g.get("Fishing"), Point=p["Point"])
    _, _, z = v.brk(g, p["Point"])
    g.ret(Yes=g.op("BooleanAND", A=g.op("LessEqual_DoubleDouble", A=pp.out(river, "Abs"), B=pp.out(river, "Half")),
                    B=g.op("Less_DoubleDouble", A=z, B=pp.out(river, "Water"))))

    # SpearTo(At, Dir): the spear's tail at At, its point along Dir
    g, p = pp.function(bp, "SpearTo", [("At", pp.VEC), ("Dir", pp.VEC)])
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.get("Spear"), NewLocation=p["At"],
          NewRotation=g.op("MakeRotFromX", X=p["Dir"]), bSweep=False, bTeleport=True)

    # LineTo(From, To): the line (a thin cylinder) between the muzzle and the spear
    g, p = pp.function(bp, "LineTo", [("From", pp.VEC), ("To", pp.VEC)])
    d = local_value(g, "D", pp.VEC, v.sub(g, p["To"], p["From"]))
    length = local_value(g, "Length", pp.REAL, g.op("VSize", A=d))
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.get("Line"),
          NewLocation=v.mul(g, v.add(g, p["From"], p["To"]), 0.5), NewRotation=g.op("MakeRotFromZ", Z=d), bSweep=False, bTeleport=True)
    r = v.f(g, "Divide", A=g.get("LineRadius"), B=50.0)
    g.run("Actor:SetActorScale3D", target=g.get("Line"), NewScale3D=v.vec(g, r, r, v.f(g, "Divide", A=length, B=100.0)))

    # Dock(): Harpoon.dock: the spear back on the gun, the line and what it carried gone
    g, _ = pp.function(bp, "Dock")
    g.run("Actor:K2_AttachToActor", target=g.get("Spear"), ParentActor=g.get("Gun"), SocketName="", LocationRule="KeepWorld",
          RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.run("Actor:K2_SetActorRelativeLocation", target=g.get("Spear"), NewRelativeLocation=g.get("SpearHome"), bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", target=g.get("Spear"), NewRelativeRotation=g.get("SpearHomeRot"), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", target=g.get("Line"), bNewHidden=True)
    g.run("Actor:SetActorHiddenInGame", target=g.get("Carried"), bNewHidden=True)

    # Abort(): Harpoon.abort (put away with the spear out: it is simply back; a catch not yet landed is given up)
    g, _ = pp.function(bp, "Abort")
    out = side(g, g.y + 300)
    out.branch(out.op("NotEqual_IntInt", A=out.get("Phase"), B=READY))
    out.set("Phase", READY)
    out.run(base + "Dock")
    g.set("Catch", -1)
    g.set("Waiting", False)  # (#3343: a catch waiting for the room's verdict is given up)

    # Shoot() -> Shot: Harpoon.shoot and fireSpear
    g, _ = pp.function(bp, "Shoot", [], [("Shot", pp.BOOL)])
    g.fork(g.branch(g.get("Held")), g.y + 300).ret(Shot=False)
    g.fork(g.branch(phase_is(g, READY)), g.y + 450).ret(Shot=False)
    g.fork(g.branch(g.op("Less_IntInt", A=g.get("Catch"), B=0)), g.y + 600).ret(Shot=False)
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", cam)
    fwd = local_value(g, "Fwd", pp.VEC, g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", cam)))
    o = local_value(g, "O", pp.VEC, v.sub(g, v.add(g, eye, v.mul(g, fwd, g.get("Ahead"))), v.vec(g, 0.0, 0.0, g.get("Down"))))
    g.set("P", o)
    g.set("Vel", v.mul(g, fwd, g.get("Speed")))
    g.set("Phase", OUT)
    g.set("PT", 0.0)
    g.set("FiredAt", g.pure("GameplayStatics:GetTimeSeconds"))
    g.set("Shots", g.op("Add_IntInt", A=g.get("Shots"), B=1))
    g.run("Actor:K2_DetachFromActor", target=g.get("Spear"), LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run(base + "SpearTo", At=o, Dir=fwd)
    g.run("Actor:SetActorHiddenInGame", target=g.get("Line"), bNewHidden=False)
    g.run(base + "LineTo", From=g.pure(base + "MuzzleAt", result="At"), To=o)
    play(g, "ThwipSound", o)
    wet = side(g, g.y + 750)
    wet.branch(wet.pure(base + "Wet", result="Yes", Point=o))
    wet.set("Wets", wet.op("Add_IntInt", A=wet.get("Wets"), B=1))
    wet.run("GameplayStatics:PlaySound2D", Sound=wet.get("BubblesSound"),
            VolumeMultiplier=v.f(wet, "Multiply", A=wet.get("Volume"), B=BUBBLE_LEVEL))
    g.ret(Shot=True)

    # ShootHeld(Held) -> Used: BPC_LundenHand.TryFlashlightClick (a click / the pad's RT, harpoon_hand.py). The gun in the hand
    # always takes the click (clickIsUse); a click within UseGap of a shot is not another (Harpoon.use).
    g, p = pp.function(bp, "ShootHeld", [("Held", OBJECT)], [("Used", pp.BOOL)])
    g.set("Asks", g.op("Add_IntInt", A=g.get("Asks"), B=1))
    g.fork(g.branch(g.op("EqualEqual_ObjectObject", A=p["Held"], B=g.get("Gun"))), g.y + 300).ret(Used=False)
    since = v.f(g, "Subtract", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("FiredAt"))
    g.fork(g.branch(g.op("Greater_DoubleDouble", A=since, B=g.get("UseGap"))), g.y + 450).ret(Used=True)
    g.run(base + "Shoot")
    g.ret(Used=True)

    # FishHit(From, To): spearHit over the river's fish shown now (each at its place, radius HitFish + HitLen x its length):
    # BestFish (or -1) and BestK, the share of the step where it is met first
    g, p = pp.function(bp, "FishHit", [("From", pp.VEC), ("To", pp.VEC)])
    g.set("BestFish", -1)
    g.set("BestK", 2.0)
    g.run(base + "FindFishing")
    g.branch(g.pure(K + "IsValid", Object=g.get("Fishing")))
    fishing = g.get("Fishing")
    g.run(fishing_cp + ":FindFish", target=fishing)
    seg = local_value(g, "Seg", pp.VEC, v.sub(g, p["To"], p["From"]))
    l2 = local_value(g, "L2", pp.REAL, v.dot(g, seg, seg))
    fish, i, looped = g.loop(g.get("FishActors", fishing_cp, g.get("Fishing")))
    # #2355: then the weekly shark's fin (Harpoon.collect: its controller stands at the fin while it is up, river_shark.py;
    # the target 0.3 m under the water line there, radius hit.shark): BestFish SHARK_HIT
    s_ = g.fork(looped, g.y + 900)
    s_.run(base + "HunterHit", From=p["From"], To=p["To"])  # (the attacking shark first; either is picked when met first)
    s_.run(fishing_cp + ":SharkFind", target=s_.get("Fishing"))
    shark = s_.get("Shark", fishing_cp, s_.get("Fishing"))
    s_.branch(s_.pure(K + "IsValid", Object=shark))
    ws = v.sub(s_, v.sub(s_, s_.pure("Actor:K2_GetActorLocation", target=shark), v.vec(s_, 0.0, 0.0, 30.0)), p["From"])
    ks = local_value(s_, "Ks", pp.REAL, s_.op("SelectFloat", A=s_.op("FClamp", Value=v.f(s_, "Divide", A=v.dot(s_, ws, seg), B=s_.op("FMax", A=l2, B=1e-6)), Min=0.0, Max=1.0),
                                             B=0.0, bPickA=s_.op("Greater_DoubleDouble", A=l2, B=0.0)))
    s_.branch(s_.op("LessEqual_DoubleDouble", A=s_.op("VSize", A=v.sub(s_, ws, v.mul(s_, seg, ks))), B=s_.get("HitShark")))
    s_.branch(s_.op("Less_DoubleDouble", A=ks, B=s_.get("BestK")))
    s_.set("BestFish", SHARK_HIT)
    s_.set("BestK", ks)
    g.branch(g.pure(K + "IsValid", Object=fish))
    mesh = g.pure("Actor:GetComponentByClass", target=fish, ComponentClass="/Script/Engine.StaticMeshComponent")
    g.branch(g.pure("SceneComponent:IsVisible", target=mesh))
    w = v.sub(g, g.pure("Actor:K2_GetActorLocation", target=fish), p["From"])
    k = local_value(g, "Kf", pp.REAL, g.op("SelectFloat", A=g.op("FClamp", Value=v.f(g, "Divide", A=v.dot(g, w, seg), B=g.op("FMax", A=l2, B=1e-6)), Min=0.0, Max=1.0),
                                             B=0.0, bPickA=g.op("Greater_DoubleDouble", A=l2, B=0.0)))
    miss = g.op("VSize", A=v.sub(g, w, v.mul(g, seg, k)))
    cm = g.op("Conv_IntToDouble", InInt=g.item(g.get("FishCm", fishing_cp, g.get("Fishing")), i))
    radius = v.f(g, "Add", A=g.get("HitFish"), B=v.f(g, "Multiply", A=g.get("HitLen"), B=cm))
    g.branch(g.op("LessEqual_DoubleDouble", A=miss, B=radius))
    g.branch(g.op("Less_DoubleDouble", A=k, B=g.get("BestK")))
    g.set("BestFish", i)
    g.set("BestK", k)

    # SolidHit(From, To) -> Hit, K, Point: the first solid surface on the step (a complex Camera-channel trace: the pick boxes
    # are Visibility-only), past Höje å's surface (the web's ray test leaves the water out) and the gun, spear, line and pawn
    g, p = pp.function(bp, "SolidHit", [("From", pp.VEC), ("To", pp.VEC)], [("Hit", pp.BOOL), ("K", pp.REAL), ("Point", pp.VEC)])
    if not g.g.add_local_variable("Ignored", pp.array(OBJECT), ""):
        raise RuntimeError("Could not add the harpoon trace ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignored")), "Ignored")
    for name in ("Gun", "Spear", "Line", "Carried"):
        g.run(A + "Array_Add", TargetArray=ignored, NewItem=g.get(name))
    g.run(A + "Array_Add", TargetArray=ignored, NewItem=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0))
    length = local_value(g, "Len", pp.REAL, g.op("FMax", A=g.op("VSize", A=v.sub(g, p["To"], p["From"])), B=1e-6))
    _, done = g.count(1, SOLID_PASSES)
    g.fork(done, g.y + 900).ret(Hit=False, K=2.0, Point=p["To"])
    trace = g.node_of(K + "LineTraceSingle", Start=p["From"], End=p["To"], TraceChannel="TraceTypeQuery2", bTraceComplex=True,
                      ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    g.fork(g.branch(pp.out(trace, "ReturnValue")), g.y + 300).ret(Hit=False, K=2.0, Point=p["To"])
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    component = pp.out(hit, "HitComponent")

    def solid(exec_pin, row):
        s = g.fork(exec_pin, g.y + row)
        s.ret(Hit=True, K=v.f(s, "Divide", A=pp.out(hit, "Distance"), B=length), Point=pp.out(hit, "ImpactPoint"))

    # #3299 (as build_rifle.py ShotHit): a Branch on each IsValid before the next read; BooleanAND evaluates both of its
    # pure inputs, so GetMaterial and GetBaseMaterial ran on a missing component or material. Without a material it is no water.
    solid(g.branch(g.pure(K + "IsValid", Object=component)), 600)
    material = g.pure("PrimitiveComponent:GetMaterial", target=component, ElementIndex=0)
    solid(g.branch(g.pure(K + "IsValid", Object=material)), 750)
    base_path = g.pure(K + "GetPathName", Object=g.pure("MaterialInterface:GetBaseMaterial", target=material))
    solid(g.branch(g.pure("KismetStringLibrary:Contains", SearchIn=base_path, Substring=RIVER_MATERIALS)), 900)
    g.run(A + "Array_Add", TargetArray=ignored, NewItem=pp.out(hit, "HitActor"))

    # Strike(Index): Harpoon.strike: back with the fish on the spear; it leaves the river (the rod's LandCatch hides it the same way)
    g, p = pp.function(bp, "Strike", [("Index", pp.INT)])
    # #2355: the attacking shark: the spear comes back empty; struck while it was on its way the attack is over (Harpoon.strike)
    hunter = g.branch(g.op("NotEqual_IntInt", A=p["Index"], B=HUNTER_HIT))
    h = g.fork(hunter, g.y + 1800)
    h.set("Hits", h.op("Add_IntInt", A=h.get("Hits"), B=1))
    h.set("Phase", BACK)
    h.set("PT", 0.0)
    struck = h.node_of(base + "HunterStruck")
    h.set("Catch", h.op("SelectInt", A=HUNTER_HIT, B=-1, bPickA=pp.out(struck, "Struck")))
    # #2355: the shark's fin: back without a fish on the spear, the room asked (BP_LundenRiverFishing.SpearShark)
    shark_hit = g.branch(g.op("NotEqual_IntInt", A=p["Index"], B=SHARK_HIT))
    s_ = g.fork(shark_hit, g.y + 900)
    s_.set("Hits", s_.op("Add_IntInt", A=s_.get("Hits"), B=1))
    s_.set("SharkHits", s_.op("Add_IntInt", A=s_.get("SharkHits"), B=1))
    s_.set("Phase", BACK)
    s_.set("PT", 0.0)
    s_.set("Catch", SHARK_HIT)
    s_.run(fishing_cp + ":SpearShark", target=s_.get("Fishing"))
    play(s_, "SplashSound", s_.get("P"))
    g.set("Hits", g.op("Add_IntInt", A=g.get("Hits"), B=1))
    g.set("Phase", BACK)
    g.set("PT", 0.0)
    g.set("Catch", p["Index"])
    # #3343: the room's verdict on this catch is the first rf-verdict row after this one
    g.set("StruckAt", g.pure("GameplayStatics:GetTimeSeconds"))
    g.run(base + "ReadVerdict")
    g.set("VerdictSeen", g.op("SelectInt", A=g.get("VSeq"), B=g.get("VerdictSeen"), bPickA=g.get("VFound")))
    fishing = g.get("Fishing")
    species = g.item(g.get("FishSpecies", fishing_cp, fishing), p["Index"])
    cm = g.item(g.get("FishCm", fishing_cp, g.get("Fishing")), p["Index"])
    g.set("LastCatchCm", cm)
    carried = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", g.get("Carried"))
    g.run("StaticMeshComponent:SetStaticMesh", target=carried, NewMesh=g.item(g.get("SpeciesMeshes", fishing_cp, g.get("Fishing")), species))
    s = v.f(g, "Divide", A=g.op("Conv_IntToDouble", InInt=cm), B=100.0)
    g.run("Actor:SetActorRelativeScale3D", target=g.get("Carried"), NewRelativeScale=v.vec(g, s, s, s))
    g.run("Actor:SetActorHiddenInGame", target=g.get("Carried"), bNewHidden=False)
    fish = g.item(g.get("FishActors", fishing_cp, g.get("Fishing")), p["Index"])
    g.run("SceneComponent:SetVisibility", target=g.pure("Actor:GetComponentByClass", target=fish, ComponentClass="/Script/Engine.StaticMeshComponent"),
          bNewVisibility=False, bPropagateToChildren=False)
    play(g, "SplashSound", g.get("P"))

    # Landed(): Harpoon.landed and Fishing.landSpeared: the spear in the gun; a fish it brought lies at the player's feet
    g, _ = pp.function(bp, "Landed")
    g.run(base + "Dock")
    # #2355: the attacking shark: its fin at the feet now (no room is asked: Harpoon.landed, Fishing.landSpearedShark)
    hunter_back = g.branch(g.op("NotEqual_IntInt", A=g.get("Catch"), B=HUNTER_HIT))
    h = g.fork(hunter_back, g.y + 1800)
    h.set("Catch", -1)
    h.set("Landings", h.op("Add_IntInt", A=h.get("Landings"), B=1))
    h.run(base + "FindFishing")
    h.branch(h.pure(K + "IsValid", Object=h.get("Fishing")))
    h.run(fishing_cp + ":LandSpearedShark", target=h.get("Fishing"))
    # #2355: the shark: the fishing station lands it (or says it tore loose) once the room has answered
    shark_back = g.branch(g.op("NotEqual_IntInt", A=g.get("Catch"), B=SHARK_HIT))
    s_ = g.fork(shark_back, g.y + 900)
    s_.set("Catch", -1)
    s_.set("Landings", s_.op("Add_IntInt", A=s_.get("Landings"), B=1))
    s_.branch(s_.pure(K + "IsValid", Object=s_.get("Fishing")))
    s_.run(fishing_cp + ":SpearSharkBack", target=s_.get("Fishing"))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Catch"), B=0))
    g.branch(g.pure(K + "IsValid", Object=g.get("Fishing")))
    # #3343: Harpoon.landed: the room's verdict. A slip (the launcher's 0: the room lists that fish as somebody else's catch)
    # says so and lays nothing; no verdict yet while joined: wait (Waiting, Step asks again) up to VerdictWait s from the
    # strike; then, or offline, the catch is believed as before (the web gives up and calls it lost)
    g.run(base + "ReadVerdict")
    fresh = g.op("BooleanAND", A=g.get("VFound"), B=g.op("BooleanAND", A=g.op("NotEqual_IntInt", A=g.get("VSeq"), B=g.get("VerdictSeen")),
                                                           B=g.op("EqualEqual_IntInt", A=g.get("VFish"), B=g.get("Catch"))))
    unheard = g.branch(fresh)
    g.set("VerdictSeen", g.get("VSeq"))
    believed = g.branch(g.op("Not_PreBool", A=g.get("VOk")))
    g.set("Waiting", False)
    g.set("Catch", -1)
    g.set("Slips", g.op("Add_IntInt", A=g.get("Slips"), B=1))
    g.set("Landings", g.op("Add_IntInt", A=g.get("Landings"), B=1))
    g.run(fishing_cp + ":Say", target=g.get("Fishing"), Words=g.get("SayLost"))
    g.ret()
    w = g.fork(unheard, g.y + 300)
    no_room = w.branch(w.pure(K + "IsValid", Object=w.get("Room")))
    offline = w.branch(w.get("Joined", pp.class_path(ROOM), w.get("Room")))
    over = w.branch(w.op("Less_DoubleDouble", A=v.f(w, "Subtract", A=w.pure("GameplayStatics:GetTimeSeconds"), B=w.get("StruckAt")),
                         B=w.get("VerdictWait")))
    w.set("Waiting", True)
    w.ret()
    # (the room believed it, or no wait: no room, not joined, the wait over)
    g.exec = believed
    _rejoin(g, no_room, offline, over)
    g.set("Waiting", False)
    g.run(base + "BankSpot")
    fishing = g.get("Fishing")
    g.run(fishing_cp + ":KeepLaid", target=fishing, Hooked=g.get("Catch"))
    # #3343: a swimmer's catch is moved to the bank spot (and saved there)
    ashore = g.fork(g.branch(g.op("Not_PreBool", A=g.get("SpotAshore"))), g.y + 300)
    kept = ashore.item(ashore.get("Kept", fishing_cp, ashore.get("Fishing")), ashore.get("KeepIndex", fishing_cp, ashore.get("Fishing")))
    ashore.run("Actor:K2_SetActorLocationAndRotation", target=kept, NewLocation=ashore.get("SpotAt"),
               NewRotation=ashore.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=ashore.get("SpotYaw")), bSweep=False, bTeleport=True)
    ashore.run(fishing_cp + ":SaveKeep", target=ashore.get("Fishing"))
    ashore.set("Ashores", ashore.op("Add_IntInt", A=ashore.get("Ashores"), B=1))
    ashore.set("LastSpot", ashore.get("SpotAt"))
    _rejoin(g, ashore.exec)
    g.set("Catches", g.op("Add_IntInt", A=g.get("Catches", fishing_cp, g.get("Fishing")), B=1), fishing_cp, g.get("Fishing"))
    word = g.item(g.get("SpeciesWord", fishing_cp, g.get("Fishing")), g.item(g.get("FishSpecies", fishing_cp, g.get("Fishing")), g.get("Catch")))
    cm = g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.item(g.get("FishCm", fishing_cp, g.get("Fishing")), g.get("Catch")))
    words = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Concat_StrStr", A=g.get("SayFirst"), B=word),
                   B=g.pure("KismetStringLibrary:Concat_StrStr", A=", ", B=g.pure("KismetStringLibrary:Concat_StrStr", A=cm, B=g.pure(
                       "KismetStringLibrary:Concat_StrStr", A=g.get("SayLast"),
                       B=g.op("SelectString", A=g.get("SayShore"), B=g.get("SayFeet"), bPickA=g.get("SpotAshore"))))))
    g.run(fishing_cp + ":Say", target=g.get("Fishing"), Words=words)
    # #2355: Fishing.landSpeared -> main.js onCatch, as the rod's catch: counted (fishCaught, the species), the quest's rod and
    # catch, its Djurbok card (catches and the longest catch)
    g.run(fishing_cp + ":CountCatch", target=g.get("Fishing"), Index=g.get("Catch"))
    play(g, "SplashSound", g.pure("Actor:K2_GetActorLocation", target=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)))
    g.set("Landings", g.op("Add_IntInt", A=g.get("Landings"), B=1))
    g.set("Catch", -1)

    # Out(Dt, M): one frame on the way out (stepSpear, then what the point's step met)
    g, p = pp.function(bp, "Out", [("Dt", pp.REAL), ("M", pp.VEC)])
    dt = p["Dt"]
    dir0 = g.op("Normal", A=g.get("Vel"), Tolerance=1e-4)
    tip0 = local_value(g, "Tip0", pp.VEC, v.add(g, g.get("P"), v.mul(g, dir0, g.get("SpearLen"))))
    wet = local_value(g, "IsWet", pp.BOOL, g.pure(base + "Wet", result="Yes", Point=g.get("P")))
    w = side(g, g.y + 300)
    dry = w.branch(wet)
    k = w.op("Exp", A=v.f(w, "Multiply", A=v.f(w, "Multiply", A=w.get("Drag"), B=-1.0), B=dt))
    x, y, z = v.brk(w, w.get("Vel"))
    w.set("Vel", v.vec(w, v.f(w, "Multiply", A=x, B=k), v.f(w, "Multiply", A=y, B=k),
                       v.f(w, "Subtract", A=v.f(w, "Multiply", A=z, B=k), B=v.f(w, "Multiply", A=w.get("Sink"), B=dt))))
    air = w.fork(dry, w.y + 150)
    air.set("Vel", v.sub(air, air.get("Vel"), v.vec(air, 0.0, 0.0, v.f(air, "Multiply", A=air.get("Gravity"), B=dt))))
    g.set("P", v.add(g, g.get("P"), v.mul(g, g.get("Vel"), dt)))
    g.set("PT", v.f(g, "Add", A=g.get("PT"), B=dt))
    d = local_value(g, "Away", pp.VEC, v.sub(g, g.get("P"), p["M"]))
    dist = local_value(g, "Dist", pp.REAL, g.op("VSize", A=d))
    tied = side(g, g.y + 450)
    tied.branch(tied.op("GreaterEqual_DoubleDouble", A=dist, B=tied.get("LineLen")))
    tied.set("P", v.add(tied, p["M"], v.mul(tied, d, v.f(tied, "Divide", A=tied.get("LineLen"), B=dist))))
    taut = local_value(g, "Taut", pp.BOOL, g.op("BooleanOR", A=g.op("GreaterEqual_DoubleDouble", A=dist, B=g.get("LineLen")),
                                                  B=g.op("GreaterEqual_DoubleDouble", A=g.get("PT"), B=g.get("FlightMax"))))
    back = side(g, g.y + 600)
    back.branch(taut)
    back.set("Phase", BACK)
    back.set("PT", 0.0)
    dir1 = local_value(g, "Dir1", pp.VEC, g.op("Normal", A=g.get("Vel"), Tolerance=1e-4))
    tip1 = local_value(g, "Tip1", pp.VEC, v.add(g, g.get("P"), v.mul(g, dir1, g.get("SpearLen"))))
    g.run(base + "FishHit", From=tip0, To=tip1)
    solid = g.node_of(base + "SolidHit", From=tip0, To=tip1)
    hit_solid, k_solid = pp.out(solid, "Hit"), pp.out(solid, "K")
    struck = g.op("BooleanAND", A=g.op("NotEqual_IntInt", A=g.get("BestFish"), B=-1),  # (#2355: or the shark, SHARK_HIT)
                  B=g.op("LessEqual_DoubleDouble", A=g.get("BestK"), B=k_solid))
    other = g.branch(struck)
    g.run(base + "Strike", Index=g.get("BestFish"))
    o = g.fork(other, g.y + 750)
    o.branch(hit_solid)
    o.set("Phase", STUCK)  # (stickSpear; it met the ground in the line's last step: it still sticks)
    o.set("PT", 0.0)
    o.set("Vel", v.vec(o, 0.0, 0.0, 0.0))
    o.set("P", v.add(o, pp.out(solid, "Point"), v.mul(o, dir1, v.f(o, "Subtract", A=o.get("Depth"), B=o.get("SpearLen")))))
    o.set("LastStick", pp.out(solid, "Point"))
    o.set("Sticks", o.op("Add_IntInt", A=o.get("Sticks"), B=1))
    play(o, "SplatSound", pp.out(solid, "Point"))
    # (the spear placed after either outcome: the event graph's Step places it every frame from P)

    # Step(Dt): Harpoon.step, held (the spear out, stuck or on its way back; the line)
    g, p = pp.function(bp, "Step", [("Dt", pp.REAL)])
    wait = side(g, g.y + 150)  # #3343: back in the gun, waiting for the room's verdict
    wait.branch(wait.op("BooleanAND", A=wait.get("Waiting"), B=phase_is(wait, READY)))
    wait.run(base + "Landed")
    g.branch(g.op("NotEqual_IntInt", A=g.get("Phase"), B=READY))
    m = local_value(g, "M", pp.VEC, g.pure(base + "MuzzleAt", result="At"))
    out = side(g, g.y + 300)
    out.branch(phase_is(out, OUT))
    out.run(base + "Out", Dt=p["Dt"], M=m)
    out.run(base + "SpearTo", At=out.get("P"), Dir=out.op("Normal", A=out.get("Vel"), Tolerance=1e-4))
    stuck = side(g, g.y + 450)
    stuck.branch(phase_is(stuck, STUCK))
    stuck.set("PT", v.f(stuck, "Add", A=stuck.get("PT"), B=p["Dt"]))
    stuck.branch(stuck.op("GreaterEqual_DoubleDouble", A=stuck.get("PT"), B=stuck.get("StuckTime")))
    stuck.set("Phase", BACK)
    stuck.set("PT", 0.0)
    reel = side(g, g.y + 600)
    reel.branch(phase_is(reel, BACK))
    to = local_value(reel, "To", pp.VEC, v.sub(reel, m, reel.get("P")))
    dist = local_value(reel, "Gap", pp.REAL, reel.op("VSize", A=to))
    reel.set("PT", v.f(reel, "Add", A=reel.get("PT"), B=p["Dt"]))
    going = reel.branch(reel.op("LessEqual_DoubleDouble", A=dist, B=v.f(reel, "Multiply", A=reel.get("Reel"), B=p["Dt"])))
    reel.set("Phase", READY)
    reel.run(base + "Landed")
    on = reel.fork(going, reel.y + 150)
    on.set("Vel", v.mul(on, to, v.f(on, "Divide", A=on.get("Reel"), B=on.op("FMax", A=dist, B=1e-6))))
    on.set("P", v.add(on, on.get("P"), v.mul(on, on.get("Vel"), p["Dt"])))
    on.run(base + "SpearTo", At=on.get("P"), Dir=v.sub(on, on.get("P"), m))  # (its point away from the gun)
    g.branch(g.op("NotEqual_IntInt", A=g.get("Phase"), B=READY))
    g.run(base + "LineTo", From=m, To=g.get("P"))

    # Idle(): Harpoon.idle / target: in the box, the gun is seen and can be taken only while the lid is open
    # (only at home: put down elsewhere or in a pocket it is the hand's, which hides a pocketed thing itself)
    g, _ = pp.function(bp, "Idle")
    g.branch(g.op("LessEqual_DoubleDouble", A=g.op("Vector_Distance", V1=location(g, "Gun"), V2=g.get("HomeLocation")), B=2.0))
    show = local_value(g, "Show", pp.BOOL, g.get("TargetOpen", door_cp, g.get("Lid")))
    g.branch(g.op("NotEqual_BoolBool", A=show, B=g.get("Shown")))
    g.set("Shown", show)
    hide = g.op("Not_PreBool", A=show)
    for name in ("Gun", "Spear"):
        g.run("Actor:SetActorHiddenInGame", target=g.get(name), bNewHidden=hide)
    g.run("Actor:SetActorEnableCollision", target=g.get("GunPick"), bNewActorEnableCollision=show)

    # TakeOn() / PutOff(): Holdable.take with Harpoon.onTake (the click), Harpoon.onPut (abort)
    g, _ = pp.function(bp, "TakeOn")
    g.set("Held", True)
    g.set("Takes", g.op("Add_IntInt", A=g.get("Takes"), B=1))
    g.run(base + "Dock")  # (the hand shows the taken thing with everything attached to it: the fish's mesh hides again)
    play(g, "ClickSound", location(g, "Gun"))
    g, _ = pp.function(bp, "PutOff")
    g.set("Held", False)
    g.set("Puts", g.op("Add_IntInt", A=g.get("Puts"), B=1))
    g.run(base + "Abort")

    # Frame(Dt): taken, out of the hand, held (Step) or not (Idle)
    g, p = pp.function(bp, "Frame", [("Dt", pp.REAL)])
    f = side(g, g.y + 300)
    f.branch(f.op("Not_PreBool", A=f.pure(K + "IsValid", Object=f.get("Hand"))))
    f.run(base + "FindHand")
    g.branch(g.pure(K + "IsValid", Object=g.get("Hand")))
    hand = g.get("Hand")
    held_now = local_value(g, "HeldNow", pp.BOOL, g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("Held", hand_cp, hand), B=0),
                                                        B=g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", hand_cp, g.get("Hand")), B=g.get("Gun"))))
    t = side(g, g.y + 450)
    t.branch(t.op("BooleanAND", A=held_now, B=t.op("Not_PreBool", A=t.get("Held"))))
    t.run(base + "TakeOn")
    o = side(g, g.y + 600)
    o.branch(o.op("BooleanAND", A=o.op("Not_PreBool", A=held_now), B=o.get("Held")))
    o.run(base + "PutOff")
    idle = g.branch(g.get("Held"))
    g.run(base + "Step", Dt=p["Dt"])
    g.fork(idle, g.y + 750).run(base + "Idle")

    events = pp.events(bp)
    pp.event(events, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    events.set("FiredAt", -10.0)
    events.set("Catch", -1)
    events.set("Shown", True)
    events.run(base + "Dock")
    tick = pp.event(events, bp, "Event Tick", "ReceiveTick", 600)
    events.run(base + "Frame", Dt=pp.out(tick, "DeltaSeconds"))


def make_controller(digest):
    existing = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if existing and ASSETS.get_metadata_tag(existing, FLAG) == digest:
        return existing.generated_class()
    if existing and tracked_assets.keep_committed(ACTOR, ASSETS.get_metadata_tag(existing, FLAG), digest, "harpoon"):
        return existing.generated_class()
    if existing:  # rebuild in place: the saved level holds an instance
        names = [str(n) for n in BP.list_graph_names(existing)]
        if "EventGraph" in names:
            editor = pp.GRAPH.get_graph_editor_by_name(existing, "EventGraph")
            editor.remove_nodes([n for n in editor.list_all_nodes() if n.get_class().get_name() != "K2Node_FunctionEntry"])
        for name in names:
            if name not in ("EventGraph", "UserConstructionScript"):
                BP.remove_function_graph(existing, name)
    bp = existing or BP.create_blueprint_asset_with_parent(ACTOR, u.Actor.static_class())
    if not bp:
        raise RuntimeError("Could not create " + ACTOR)
    hand_class = u.load_class(None, pp.class_path(HAND))
    if not hand_class:
        raise RuntimeError("BPC_LundenHand is required (build_hand.py once, then again after this builder)")
    fishing_class = u.load_class(None, pp.class_path(FISHING))
    if not fishing_class:
        raise RuntimeError("BP_LundenRiverFishing is required (build_river_fishing.py before this builder)")
    door_class = u.load_class(None, pp.class_path(DOOR))
    if not door_class:
        raise RuntimeError("BP_LundenSwingDoor is required (build_interaction.py before this builder)")
    swim_class = u.load_class(None, pp.class_path(SWIM))
    if not swim_class:
        raise RuntimeError("BP_LundenRiverSwim is required (build_site.py before this builder)")
    vars_ = variables(hand_class, fishing_class, door_class, swim_class)
    pp.variables(bp, vars_)
    for name in vars_:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    graphs(bp, pp.class_path(ACTOR) + ":", pp.class_path(HAND), pp.class_path(FISHING), pp.class_path(DOOR))
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    tick = defaults.get_editor_property("primary_actor_tick")
    tick.set_editor_property("start_with_tick_enabled", True)
    defaults.set_editor_property("primary_actor_tick", tick)
    _save(bp, digest)
    return bp.generated_class()


# ---------- the level ----------

def mesh_actor(actors, label, role, mesh, location, rotation, scale=(1, 1, 1), shadow=True, material=None):
    a = actors.spawn_actor_from_class(u.StaticMeshActor, location, rotation)
    a.set_actor_label(label)
    a.tags = [u.Name(TAG), u.Name(f"{TAG}:{role}")]
    comp = a.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(mesh)
    if material:
        comp.set_material(0, material)
    comp.set_collision_profile_name("NoCollision")  # (the gun, the spear and the line must not catch the hand's view ray)
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    comp.set_editor_property("cast_shadow", shadow)
    a.set_actor_scale3d(u.Vector(*scale))
    return a


def place(actors, cls, C, door_cls, mats, made, sounds_, digest):
    B, M, H = C["box"], C["model"], C["harpoon"]
    box = mesh_actor(actors, "Harpunens dynbox", "box", made["box"], u.Vector(*B["pose"]["location"]), rotator(B["pose"]["axes"]))
    box.static_mesh_component.set_collision_profile_name("BlockAll")  # (the box stands on the shore: the walker and the spear meet it)
    box.static_mesh_component.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
    row = B["lid"]["row"]
    leaf = mesh_actor(actors, "Harpunens dynbox lock", "lid", made["lid"], u.Vector(*B["lid"]["pose"]["location"]), rotator(B["lid"]["pose"]["axes"]))
    pivots = build_storage(actors, door_cls, {LID: leaf}, [row])
    lid = pivots[LID]
    # the lid stops the spear (the web's ray test meets it) but not the hand's view ray (its own use box is the hand's)
    comp = leaf.static_mesh_component
    comp.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
    comp.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
    comp.set_collision_response_to_channel(u.CollisionChannel.ECC_CAMERA, u.CollisionResponseType.ECR_BLOCK)
    for a in [lid, *lid.get_attached_actors()]:
        if not a.actor_has_tag(TAG):
            a.tags = [*a.tags, u.Name(TAG)]
    home = C["home"]
    turn = rotator(home["axes"])
    gun = mesh_actor(actors, "Harpungeväret", "model", made["gun"], u.Vector(*home["location"]), turn)
    gun.tags = [*gun.tags, u.Name(ITEM)]
    grab = C["carry"]["grab"]
    centre = u.MathLibrary.transform_location(gun.get_actor_transform(), u.Vector(*grab["centre"]))
    pick = visibility_pick(actors, gun, ITEM + " grab", "carry:" + ITEM, (centre.x, centre.y, centre.z),
                           [max(h, GRAB_MIN) for h in grab["half"]], turn)
    pick.tags = [*pick.tags, u.Name(TAG)]
    docked = M["docked"]
    spear_rot = rotator(along_x(docked["axes"]))
    spear = mesh_actor(actors, "Harpunens spjut", "spear", made["spear"],
                       u.MathLibrary.transform_location(gun.get_actor_transform(), u.Vector(*docked["location"])),
                       u.MathLibrary.compose_rotators(spear_rot, turn), shadow=False)
    attach(spear, gun)
    line = mesh_actor(actors, "Harpunens lina", "line", ASSETS.load_asset("/Engine/BasicShapes/Cylinder"), u.Vector(*home["location"]),
                      u.Rotator(), (0.003, 0.003, 0.01), shadow=False, material=mats["line"])
    line.set_actor_hidden_in_game(True)
    carried = H["carried"]
    # the fish's place on the spear: the web's spear frame (along +z) turned as the spear's mesh (along +X)
    c_loc = carried["location"]
    fish = mesh_actor(actors, "Harpunens fångst", "carried", ASSETS.load_asset("/Engine/BasicShapes/Cube"),
                      spear.get_actor_location(), spear.get_actor_rotation(), (0.1, 0.1, 0.1), shadow=False)
    fish.set_actor_hidden_in_game(True)
    attach(fish, spear)
    fish_rel = u.Vector(c_loc[1], -c_loc[0], c_loc[2])
    fish_rot = rotator(along_x(carried["axes"]))
    master = json.loads(AUDIO_PARAMS.read_text(encoding="utf-8"))["masterGain"]
    ctl = actors.spawn_actor_from_class(cls, u.Vector(*home["location"]))
    ctl.set_actor_label("Harpoon controller")
    ctl.tags = [u.Name(TAG), u.Name("harpoon:controller"), u.Name(digest)]
    texts = C["texts"]
    ctl.set_editor_properties({
        "Gun": gun, "GunPick": pick, "Spear": spear, "Line": line, "Carried": fish, "Lid": lid,
        "HomeLocation": u.Vector(*home["location"]), "Muzzle": u.Vector(*M["muzzle"]), "SpearHome": u.Vector(*docked["location"]),
        "SpearHomeRot": spear_rot, "CarriedLocation": fish_rel, "CarriedRot": fish_rot,
        "SpearLen": H["spear"], "Speed": H["speed"], "Drag": H["drag"], "Sink": H["sink"], "Gravity": H["gravity"],
        "LineLen": H["line"], "FlightMax": H["flight"], "StuckTime": H["stuck"], "Reel": H["reel"], "HitFish": H["hitFish"],
        "HitLen": H["hitLen"], "HitShark": H["hitShark"], "Ahead": H["ahead"], "Down": H["down"], "UseGap": H["useGap"], "Depth": H["depth"],
        "LineRadius": LINE_RADIUS, "SayFirst": "Du harpunerade en ", "SayLast": " cm! ",
        "SayFeet": texts["feet"], "SayShore": texts["shore"], "SayLost": texts["lost"], "VerdictWait": H["verdict"],
        "Bank": H["bank"], "AshoreLift": H["ashore"],
        "ClickSound": sounds_["Click"], "ThwipSound": sounds_["Thwip"], "BubblesSound": sounds_["Bubbles"],
        "SplashSound": sounds_["Splash"], "SplatSound": sounds_["Splat"], "Volume": master,
        "Attenuation": ASSETS.load_asset(ATTENUATION), "FiredAt": -10.0, "Catch": -1, "Shown": True,
    })
    if texts["name"] != "harpungeväret":
        raise RuntimeError("harpoon.js renamed the gun: check the words")
    # the carried fish: relative to the spear (set here once; Strike sets its mesh and size)
    fish.set_actor_relative_location(fish_rel, False, True)
    fish.set_actor_relative_rotation(fish_rot, False, True)
    return len([a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)])


def build(check=False):
    C = contract()
    stamp = hashlib.sha256(json.dumps(C, sort_keys=True).encode())
    for path in (Path(__file__), Path(lift_audio.__file__), SHARK_FILE):
        stamp.update(path.read_bytes().replace(b"\r\n", b"\n"))
    digest = stamp.hexdigest()
    if check:
        cls = u.load_class(None, pp.class_path(ACTOR))
        if not cls or ASSETS.get_metadata_tag(ASSETS.load_asset(ACTOR), FLAG) != digest:
            if not (cls and tracked_assets.locked_out(ACTOR)):
                raise RuntimeError("BP_LundenHarpoon is missing or stale: run build_harpoon.py")
    else:
        cls = make_controller(digest)
        # (#3249: the assets are made before the level is opened, as the saber's)
        audio = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        mats = materials(C, digest)
        made = meshes(C, mats, digest)
        sounds_ = sounds(audio)
    door_cls = u.load_class(None, pp.class_path(DOOR))
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the L1007 interaction level (build_interaction.py) before the harpoon")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    current = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    mounts = [a for a in current if a.actor_has_tag("harpoon:controller")]
    exact = len(mounts) == 1 and mounts[0].actor_has_tag(digest) and mounts[0].get_class() == cls
    if not exact:
        if check:
            raise RuntimeError("Level_l1007_interaction must hold the exact harpoon: run build_harpoon.py")
        for actor in current:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the old harpoon")
        placed = place(actors, cls, C, door_cls, mats, made, sounds_, digest)
        if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
            raise RuntimeError("Could not save the harpoon")
        u.log(f"LUNDEN_HARPOON_PLACED {placed}")
    # #3269: drop every Python reference to the level, its actors and the (re)built assets before the blank map and the
    # purge. #3249's fix kept mats/made/sounds_ (and the classes) alive here, so the replaced objects reached the
    # editor's shutdown purge after LUNDEN_HARPOON_OK, which intermittently crashed in PythonScriptPlugin (exit 3).
    # The purge also runs after a check or an unchanged run, so the shutdown never starts with the level loaded.
    del world, current, mounts, cls, door_cls, actors
    if not check:
        del mats, made, sounds_
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    u.SystemLibrary.collect_garbage()
    u.log(f"LUNDEN_HARPOON_OK digest={digest[:16]} check={check}")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
