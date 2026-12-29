"""#3069: the AK-47 in the NORDLI chest in Sovrum 1's Klk (#196; the web's src/rifle.js Rifle, a Trinket in the chest's wide
bottom drawer; src/furniture.js nordli).

    run-python.ps1 tools/unreal-engine/python/build_rifle.py [--check]

Inputs: tools/unreal-engine/rifle-contract.json (rifle-contract.mjs, from the web's own modules: the rifle's and the magazine's
triangles, the muzzle flash's place, the home in the drawer, the carry row, RIFLE's numbers and the hold's literals) and
audio-params.json (the master gain). Committed (Git LFS, Content/Lunden/Rifle; BPC_LundenHand calls the controller):
BP_LundenRifle. Generated (Content/Lunden/Generated/Rifle): the two meshes, their materials, the flash's and the bullet hole's
textures and materials and the four baked sounds. In Level_l1007_interaction (tag rifle:3069): the rifle (the carry thing
`furn_rifle`, its grab box `carry:furn_rifle`) on the drawer's pivot, the magazine and the flash on it, the dropped magazines and
the controller. The zone export draws the web's rifle in that drawer as still furniture: this builder hides that copy (and its
collision) and puts the carry thing in its exact place, and trims the drawer's own E box to its front 3 cm, so a look into the
open drawer meets the rifle (export-scene.js does the same for the utensil and the pan's drawers, frontDepth).

The hand (build_hand.py, rifle_hand.py) takes, pockets and puts it back as a carry item stored in that drawer (it rides with
the drawer). BP_LundenRifle follows the web:
  - in the drawer it can be taken only while the drawer is open (its grab box answers then);
  - taken or put down: the click (Trinket.onTake / onPut; pocketing is silent, as Holdable.detach);
  - a click or the pad's RT with it in the hand (ShootHeld, `clickIsUse`) fires one shot, and while the button stays down
    (Rifle.trigger) it fires automatically at RIFLE.rpm (the time between shots carried over, so the rate is exact);
  - a shot (Rifle.shoot): a round from the RIFLE.mag magazine, the muzzle flash for 0.045 s turned at random about the barrel,
    the recoil, the crack (sfx.gunshot), the statistics counter `shots`, and a hitscan from the eye along the view with up to
    RIFLE.spread of scatter for RIFLE.range: the first surface (a complex Camera-channel trace past Höje å's surface) gets a
    bullet hole (MARKS.kinds.hole: a decal of the web's hole drawing, size and life; at most MARKS.max), the Nerf target
    scores (BP_LundenNerf.HitTarget from the eye, as Target.hit) and its hole rides with it and goes when it sinks; a
    standing coffee cup before that surface breaks instead, and no hole is made (CupShot, BP_LundenNerf.ShotCup, #3240);
  - empty, RIFLE.reloadDelay s after the last shot the reload starts (RIFLE.reloadSeconds): the magazine goes down and out and
    drops (one of RIFLE.maxDrops pooled magazines falls, spinning, to the floor below with the clatter and lies there
    RIFLE.magLife s), a fresh one comes up and clicks in at 1.2 s (sfx.magOut / magIn); the rifle tips while it reloads and no
    shot is fired;
  - held, the Nerf target rises (the rifle `hitsTarget`: BP_LundenNerf.Raisers).
Not ported: the cat's hiss and flight when shot (cat.hurt), glass and bottles shattering (#263, breaking.js: #3240; only the coffee cups break, CupShot), fights with
the rifle in a shared room (combat.js 'rifle', #2715's family), the room's shared copy of the rifle (thingshare.js 't' ids), F's
reset of the dropped magazines (Unreal has no F reset) and the touch button. A rifle put away mid-reload is reloaded at once
(the web pauses the reload until it is held again).
"""
import hashlib
import json
import math
from pathlib import Path
import random
import struct
import sys
import zlib

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import basket_flight as v  # noqa: E402
import lift_audio  # noqa: E402
import pad_input  # noqa: E402
import player_parts as pp  # noqa: E402
import tracked_assets  # noqa: E402
from build_interaction import DOOR, GRAB_MIN, attach, visibility_pick  # noqa: E402
from build_jetpack import build_mesh, fresh_material, wire  # noqa: E402
from build_nerf import import_file, SPLASH_DEPTH  # noqa: E402
from build_network_peers import local_value  # noqa: E402
from build_stats import count_function  # noqa: E402
from river_fish import expr, linear  # noqa: E402
from rifle_hand import DRAWER  # noqa: E402

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
CONTRACT_FILE = PROJECT.parents[1] / "tools/unreal-engine/rifle-contract.json"
AUDIO_PARAMS = PROJECT.parents[1] / "tools/unreal-engine/audio-params.json"
MEASUREMENTS = PROJECT / "Import/measurements.json"
ACTOR = "/Game/Lunden/Rifle/BP_LundenRifle"
GEN = "/Game/Lunden/Generated/Rifle"
SURFACE = GEN + "/M_LundenRifleSurface"
BODY_MESH, MAG_MESH = GEN + "/SM_LundenRifleBody", GEN + "/SM_LundenRifleMag"
FLASH_TEXTURE, FLASH_MATERIAL = GEN + "/T_LundenRifleFlash", GEN + "/M_LundenRifleFlash"
HOLE_TEXTURE, HOLE_MATERIAL = GEN + "/T_LundenRifleHole", GEN + "/M_LundenRifleHole"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
NERF = "/Game/Lunden/Nerf/BP_LundenNerf"
EFFECTS = "/Game/Lunden/Audio/SC_LundenEffects"
ATTENUATION = "/Game/Lunden/Audio/ATT_LundenWindowWind"  # (window_audio.py: the web panner's inverse model, ref 1.2 m)
CLICK = "/Game/Lunden/Nerf/Audio/SW_LundenNerfClick"  # (sfx.click: Trinket.onTake / onPut)
RIVER_MATERIALS = "/Game/Lunden/Generated/RiverMaterials/"  # Höje å's surface (build_bestiary.py: a ray passes it)
ZONE_GUN = "furn_nordli_l1_x450_z524__78"  # the zone export's still copy of the rifle in DRAWER (its group node)
FLAG = "Lunden.Rifle"
TAG = "rifle:3069"
ITEM = "furn_rifle"
FRONT_DEPTH = 3.0  # cm of the drawer's own E box kept at its front (export-scene.js frontDepth 0.03 for the drawers with things)
FLASH_GLOW = 256.0  # #3253: keep the star's tips and white centre visible in daylight (test_rifle at 13:00)
SHOT_PASSES = 3  # traces past Höje å's surface per shot (the web's ray test leaves the water out)
FLOOR_PROBE = 400.0  # cm below a dropped magazine its floor is looked for (the web takes the level's floor)
ASSETS, BP, MEL = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.MaterialEditingLibrary
K, A = "KismetSystemLibrary:", "KismetArrayLibrary:"
OBJECT = BP.get_object_reference_type(u.Actor.static_class())
MESH_ACTOR = BP.get_object_reference_type(u.StaticMeshActor.static_class())
DECAL = BP.get_object_reference_type(u.DecalComponent.static_class())

# the web bodies this file transcribes (rifle-contract.json transcribed); a changed body fails the build until re-transcribed
TRANSCRIBED = {
    "magazine": "04473b8e95944e59d3beaa7584c4154e62848e0f98c5333e769985d7b1a1dcda",
    "rifleModel": "7277c0683ad684d8da073899ccb206aa07f9395c5a1dd9d90818cf15123422a6",
    "constructor": "25a48a3f0bb4741338a2342456ee879ad39248e6ead4cfbf4cc6cde445b12929",
    "trigger": "f9991a50547be84cc245d7ad9152e8bcb75ad877bbd3907bf3228057911f5ca2",
    "use": "7dd38c40e183e27995dbe0f7939116dc80d41a3868aa1b521a139e33fb55888d",
    "shoot": "9fb57fb8179afa2192d409e06cb9c7eda5957adb2a5d4d4ba03613aba6c0fa8e",
    "dropMag": "8fe391fb45ad374df90d3f14d1661ffde5a30e204ca70b89d035c98e374f96b9",
    "goHome": "82c917e3fdc72db9931de6543c72ed07697947549a66b007aa88208da57afd6a",
    "tick": "fa203d346da89209acac6215313c8e8600a9652eb91a187f082f2175de4bef98",
    "updateDrops": "688d70a2cdee23de447d49af1dc3930927cffcdf088493a6b244354da3e60029",
    "nordli": "cf5c4d794d47e6a89302fb43ac88ea9f5729d7d12a733d40c3fedb55aee514dc",
    "addDrawer": "7135e8439bdc14419995d2c497894ebad049fe20104b5f7c1e96dd701831a89b",
    "gunshot": "35eed07857a248c9204bb640aca9502fc66114dc4a332c95c75a4e3b1103a240",
    "magOut": "422e39ced23b14ec7e3e2e3a836d49577c568ca281e54cab167e434202f4a33b",
    "magIn": "64188b767935dc426a08dc7b89ff194c4c12e8e4da8f18b9feb911d369723b73",
    "clatter": "5454ed7811bd8f0100744597dfea3bbdf14a35d57a5feb4a435f10b6f2f60ac9",
    "hole": "5416a5ffa6f1dace83d188440526806ce2e85cce1bd60c706e1f6e45e034eda5",
}


def contract():
    C = json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))
    if C.get("issue") != 3069:
        raise RuntimeError(f"{CONTRACT_FILE}: not the #3069 rifle contract (run rifle-contract.mjs)")
    for key, sha in TRANSCRIBED.items():
        if C["transcribed"].get(key) != sha:
            raise RuntimeError(f"The web's {key} changed: re-transcribe it in build_rifle.py, then update TRANSCRIBED")
    return C


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


# ---------- the sounds (src/audio.js sfx.gunshot / magOut / magIn / clatter) ----------

def square(m, start, duration, first, last, gain):
    """tone(..., { type: 'square' }): the frequency's and the gain's exponential ramps of Mix.tone on a square wave."""
    sr = lift_audio.SAMPLE_RATE
    offset, phase = round(start * sr), 0.0
    for i in range(min(round(duration * sr), len(m.out) - offset)):
        t = i / sr
        m.out[offset + i] += (1.0 if math.sin(phase) >= 0 else -1.0) * gain * (0.0001 / gain) ** (t / duration)
        phase += math.tau * first * (last / first) ** (t / duration) / sr


def gunshot():
    """sfx.gunshot: high-passed noise (1800 Hz) over 0.04 s at 0.7 (attack 1 ms), low-passed noise (700 Hz) over 0.12 s at 0.6
    (attack 2 ms), a sine 140 -> 45 Hz over 0.1 s at 0.45 and a band-passed tail (500 Hz, Q 0.7) from 30 ms over 0.35 s at 0.08
    (attack 30 ms); out(pos, 0.9)."""
    m = lift_audio.Mix(0.42, 3069)
    m.noise(0, 0.04, "highpass", 1800, 1.0, 0.7, attack=0.001)
    m.noise(0, 0.12, "lowpass", 700, 1.0, 0.6, attack=0.002)
    m.tone(0, 0.1, 140, 45, 0.45)
    m.noise(0.03, 0.35, "bandpass", 500, 0.7, 0.08, attack=0.03)
    return [x * 0.9 for x in m.out]


def mag_out():
    """sfx.magOut: band-passed noise (2600 Hz, Q 3) over 0.05 s at 0.25 and a square 900 -> 600 Hz from 20 ms over 0.04 s at
    0.05; out(pos, 0.7)."""
    m = lift_audio.Mix(0.08, 30691)
    m.noise(0, 0.05, "bandpass", 2600, 3, 0.25)
    square(m, 0.02, 0.04, 900, 600, 0.05)
    return [x * 0.7 for x in m.out]


def mag_in():
    """sfx.magIn: band-passed noise (3200 Hz, Q 4) over 0.03 s at 0.35, again (2400 Hz) from 90 ms at 0.3 and a square
    1400 -> 900 Hz from 90 ms over 0.03 s at 0.05; out(pos, 0.8)."""
    m = lift_audio.Mix(0.14, 30692)
    m.noise(0, 0.03, "bandpass", 3200, 4, 0.35)
    m.noise(0.09, 0.03, "bandpass", 2400, 4, 0.3)
    square(m, 0.09, 0.03, 1400, 900, 0.05)
    return [x * 0.8 for x in m.out]


def clatter():
    """sfx.clatter: three band-passed clicks (1800 + 4000 k Hz, Q 2, 0.05 s at 0.25 - k) at k = 0, 0.07, 0.12 s; out(pos, 0.6)."""
    m = lift_audio.Mix(0.2, 30693)
    for k in (0, 0.07, 0.12):
        m.noise(k, 0.05, "bandpass", 1800 + k * 4000, 2, 0.25 - k)
    return [x * 0.6 for x in m.out]


def sounds(stamp):
    effects = ASSETS.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    staging = PROJECT / "Saved" / "LundenRifle"
    staging.mkdir(parents=True, exist_ok=True)
    made = {}
    for key, samples in (("Shot", gunshot), ("MagOut", mag_out), ("MagIn", mag_in), ("Clatter", clatter)):
        name = "SW_LundenRifle" + key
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
    made["Click"] = ASSETS.load_asset(CLICK)
    if not made["Click"]:
        raise RuntimeError(f"Missing {CLICK} (build_nerf.py first)")
    return made


# ---------- the drawings (rifleModel's flash canvas, marks.js TEXTURES.hole) ----------

def png(path, n, pixel):
    """An RGBA PNG of n x n from pixel(x, y) -> (r, g, b, a) floats 0..1 (straight alpha)."""
    rows = []
    for y in range(n):
        row = bytearray([0])
        for x in range(n):
            row += bytes(max(0, min(255, round(c * 255))) for c in pixel(x, y))
        rows.append(bytes(row))
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)  # noqa: E731
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0)) +
                     chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def _stops(stops, t):
    """A canvas gradient's colour (r, g, b, a: 0..255 and 0..1) at t."""
    t = max(0.0, min(1.0, t))
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            k = 0 if t1 == t0 else (t - t0) / (t1 - t0)
            return [a + (b - a) * k for a, b in zip(c0, c1)]
    return list(stops[-1][1])


def flash_png(path, n=64):
    """rifleModel's flash canvas: a 12-pointed star (radii 32 and 12 of 64) filled with a radial gradient from the centre
    (r 32): rgba(255,250,220,1) -> at 0.3 rgba(255,200,90,0.9) -> rgba(255,120,20,0); 4x4 supersampled edges."""
    star = [(32 + math.cos(i / 12 * math.tau) * (12 if i % 2 else 32), 32 + math.sin(i / 12 * math.tau) * (12 if i % 2 else 32)) for i in range(12)]
    stops = [(0, (255, 250, 220, 1)), (0.3, (255, 200, 90, 0.9)), (1, (255, 120, 20, 0))]

    def inside(x, y):
        hit, j = False, len(star) - 1
        for i in range(len(star)):
            (xi, yi), (xj, yj) = star[i], star[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                hit = not hit
            j = i
        return hit

    def pixel(x, y):
        cover = sum(inside(x + (i + .5) / 4, y + (j + .5) / 4) for i in range(4) for j in range(4)) / 16
        r, g, b, a = _stops(stops, math.hypot(x + .5 - 32, y + .5 - 32) / 32)
        return (r / 255, g / 255, b / 255, a * cover)
    png(path, n, pixel)


def hole_png(path, n=64, seed=3069):
    """marks.js TEXTURES.hole: a soft grey disc (r n/2, rgba(90,86,80,0.55) -> rgba(120,115,108,0)), seven chipped spots
    (0.12-0.26 n out, r 0.08 n, rgba(70,66,60,0.5) -> 0) and the dark centre (r 0.16 n, rgba(10,9,8,1) -> rgba(20,18,16,0.9)),
    each a radial gradient drawn over the last (source-over); the spots' places drawn once with a fixed seed."""
    rng = random.Random(seed)
    blobs = [(n / 2, n / 2, n / 2, (90, 86, 80, 0.55), (120, 115, 108, 0))]
    for _ in range(7):
        a, d = rng.random() * math.tau, n * (0.12 + rng.random() * 0.14)
        blobs.append((n / 2 + math.cos(a) * d, n / 2 + math.sin(a) * d, n * 0.08, (70, 66, 60, 0.5), (70, 66, 60, 0)))
    blobs.append((n / 2, n / 2, n * 0.16, (10, 9, 8, 1), (20, 18, 16, 0.9)))

    def pixel(x, y):
        rgb, alpha = [0.0, 0.0, 0.0], 0.0
        for bx, by, br, inner, outer in blobs:
            dist = math.hypot(x + .5 - bx, y + .5 - by)
            if dist > br:
                continue
            r, g, b, a = _stops([(0, inner), (1, outer)], dist / br)
            out = a + alpha * (1 - a)
            if out > 0:
                rgb = [(c / 255 * a + p * alpha * (1 - a)) / out for c, p in zip((r, g, b), rgb)]
            alpha = out
        return (*rgb, alpha)
    png(path, n, pixel)


# ---------- materials and meshes ----------

def _stamped(path, stamp):
    return ASSETS.does_asset_exist(path) and ASSETS.get_metadata_tag(ASSETS.load_asset(path), FLAG) == stamp


def _save(asset, stamp):
    ASSETS.set_metadata_tag(asset, FLAG, stamp)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def _texture(path, draw, stamp):
    staging = PROJECT / "Saved" / "LundenRifle"
    staging.mkdir(parents=True, exist_ok=True)
    file = staging / (path.rsplit("/", 1)[1] + ".png")
    draw(file)
    tex = import_file(file, GEN, path.rsplit("/", 1)[1])
    tex.set_editor_property("srgb", True)
    _save(tex, stamp)
    return tex


def materials(C, stamp):
    """M_LundenRifleSurface (lit: Colour, Roughness, Metallic) and an instance per look (steel, wood, the magazine); the flash
    (unlit, additive, two-sided: the web's additive MeshBasicMaterial with the star) and the bullet hole (a deferred decal)."""
    if not _stamped(SURFACE, stamp):
        m = fresh_material(SURFACE)
        wire(expr(m, u.MaterialExpressionVectorParameter, -500, 0, parameter_name="Colour", default_value=u.LinearColor(1, 1, 1, 1)),
             u.MaterialProperty.MP_BASE_COLOR, "RGB")
        wire(expr(m, u.MaterialExpressionScalarParameter, -500, 200, parameter_name="Roughness", default_value=0.5), u.MaterialProperty.MP_ROUGHNESS)
        wire(expr(m, u.MaterialExpressionScalarParameter, -500, 300, parameter_name="Metallic", default_value=0.0), u.MaterialProperty.MP_METALLIC)
        MEL.recompile_material(m)
        _save(m, stamp)
    surface = ASSETS.load_asset(SURFACE)
    made = {}
    for key, look in C["model"]["looks"].items():
        name = "MI_LundenRifle" + key.capitalize()
        path = f"{GEN}/{name}"
        if _stamped(path, stamp):
            made[key] = ASSETS.load_asset(path)
            continue
        mi = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else u.AssetToolsHelpers.get_asset_tools().create_asset(
            name, GEN, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mi.set_editor_property("parent", surface)
        MEL.set_material_instance_vector_parameter_value(mi, "Colour", linear(look["colour"]))
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", float(look["roughness"]))
        MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", float(look["metalness"]))
        _save(mi, stamp)
        made[key] = mi
    if not _stamped(FLASH_MATERIAL, stamp):
        tex = _texture(FLASH_TEXTURE, flash_png, stamp)
        m = fresh_material(FLASH_MATERIAL)
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
        m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property("two_sided", True)
        sample = expr(m, u.MaterialExpressionTextureSample, -700, 0, texture=tex)
        times = expr(m, u.MaterialExpressionMultiply, -400, 0)
        MEL.connect_material_expressions(sample, "RGB", times, "A")
        MEL.connect_material_expressions(sample, "A", times, "B")
        strength = expr(m, u.MaterialExpressionScalarParameter, -400, 200, parameter_name="FlashGlow", default_value=FLASH_GLOW)
        glow = expr(m, u.MaterialExpressionMultiply, -200, 0)
        MEL.connect_material_expressions(strength, "", glow, "B")
        MEL.connect_material_expressions(times, "", glow, "A")
        wire(glow, u.MaterialProperty.MP_EMISSIVE_COLOR)
        MEL.recompile_material(m)
        _save(m, stamp)
    made["flash"] = ASSETS.load_asset(FLASH_MATERIAL)
    if not _stamped(HOLE_MATERIAL, stamp):
        tex = _texture(HOLE_TEXTURE, hole_png, stamp)
        m = fresh_material(HOLE_MATERIAL)
        m.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        sample = expr(m, u.MaterialExpressionTextureSample, -600, 0, texture=tex)
        wire(sample, u.MaterialProperty.MP_BASE_COLOR, "RGB")
        life = expr(m, u.MaterialExpressionDecalLifetimeOpacity, -600, 300)
        opacity = expr(m, u.MaterialExpressionMultiply, -250, 150)
        MEL.connect_material_expressions(sample, "A", opacity, "A")
        MEL.connect_material_expressions(life, "", opacity, "B")
        wire(opacity, u.MaterialProperty.MP_OPACITY)
        wire(expr(m, u.MaterialExpressionConstant, -250, 400, r=0.9), u.MaterialProperty.MP_ROUGHNESS)  # (the web's Lambert)
        MEL.recompile_material(m)
        _save(m, stamp)
    made["hole"] = ASSETS.load_asset(HOLE_MATERIAL)
    return made


def meshes(C, mats, stamp):
    P = C["model"]["parts"]
    return {
        "body": build_mesh(BODY_MESH, [(k, mats[k], P[k]) for k in ("steel", "wood")], stamp),
        "mag": build_mesh(MAG_MESH, [("mag", mats["mag"], P["mag"])], stamp),
    }


# ---------- BP_LundenRifle ----------

def variables(hand_class, door_class, nerf_class):
    snd = BP.get_object_reference_type(u.SoundBase.static_class())
    return {
        # constants (instance-editable, set by place from the contract)
        "Gun": OBJECT, "GunPick": OBJECT, "Mag": MESH_ACTOR, "FlashRoot": OBJECT, "FlashParts": pp.array(MESH_ACTOR),
        "Drops": pp.array(MESH_ACTOR), "Drawer": BP.get_object_reference_type(door_class), "MagHome": pp.VEC,
        "MagSize": pp.INT, "FireGap": pp.REAL, "Spread": pp.REAL, "Range": pp.REAL, "ReloadDelay": pp.REAL, "ReloadSeconds": pp.REAL,
        "MagLife": pp.REAL, "FlashTime": pp.REAL, "KickDecay": pp.REAL, "KickBack": pp.REAL, "KickPitch": pp.REAL,
        "ReloadDown": pp.REAL, "ReloadPitch": pp.REAL, "ReloadRoll": pp.REAL, "OutAt": pp.REAL, "OutDown": pp.REAL, "InAt": pp.REAL,
        "InFrom": pp.REAL, "InOver": pp.REAL, "ClickAt": pp.REAL, "DropSpread": pp.REAL, "DropDownSpeed": pp.REAL, "DropSpin": pp.REAL,
        "Gravity": pp.REAL, "DropRest": pp.REAL, "HoleSize": pp.REAL, "HoleLife": pp.REAL, "HoleFade": pp.REAL, "MaxHoles": pp.INT,
        "HoleMaterial": BP.get_object_reference_type(u.MaterialInterface.static_class()),
        "ShotSound": snd, "MagOutSound": snd, "MagInSound": snd, "ClatterSound": snd, "ClickSound": snd, "Volume": pp.REAL,
        "Attenuation": BP.get_object_reference_type(u.SoundAttenuation.static_class()), "HoldOverride": pp.BOOL,
        # state
        "Hand": BP.get_object_reference_type(hand_class), "Nerf": BP.get_object_reference_type(nerf_class), "Held": pp.BOOL,
        "Ammo": pp.INT, "Firing": pp.BOOL, "FireT": pp.REAL, "TrigAt": pp.REAL, "FlashT": pp.REAL, "Kick": pp.REAL, "Reload": pp.REAL,
        "ReloadIn": pp.REAL, "MagOffset": pp.REAL, "MagHidden": pp.BOOL, "KickFresh": pp.BOOL, "KickBase": pp.VEC, "KickRot": pp.ROT,
        "DropVel": pp.array(pp.VEC), "DropTurn": pp.array(pp.REAL), "DropFloor": pp.array(pp.REAL), "DropAge": pp.array(pp.REAL),
        "DropDown": pp.array(pp.BOOL), "DropLive": pp.array(pp.BOOL), "DropNext": pp.INT, "Holes": pp.array(DECAL),
        # test log
        "Shots": pp.INT, "Hits": pp.INT, "TargetHits": pp.INT, "HolesMade": pp.INT, "Reloads": pp.INT, "MagsDropped": pp.INT,
        "MagsLanded": pp.INT, "Takes": pp.INT, "Puts": pp.INT, "Asks": pp.INT, "LastHit": pp.VEC, "LastHitActor": OBJECT,
        "LastDir": pp.VEC,
    }


def play(g, sound, at):
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get(sound), Location=at, VolumeMultiplier=g.get("Volume"),
          AttenuationSettings=g.get("Attenuation"))


def side(g, y):
    """A Sequence: returns the branch run first (then_0, drawn on row y); `g` goes on after it (then_1)."""
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    return g.fork(pp.out(seq, "then_0"), y)


def add1(g, name):
    g.set(name, g.op("Add_IntInt", A=g.get(name), B=1))


def location(g, name):
    return g.pure("Actor:K2_GetActorLocation", target=g.get(name))


def smc(g, actor):
    return g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", actor)


def crossed(g, t0, t, at):
    """t0 < at <= t: the reload passed `at` this frame (a branch each: a Blueprint AND reads both sides, harmless here)."""
    return g.op("BooleanAND", A=g.op("Less_DoubleDouble", A=t0, B=at), B=g.op("GreaterEqual_DoubleDouble", A=t, B=at))


def graphs(bp, base, hand_cp, door_cp, nerf_cp):
    pose_graphs(bp, base)
    # FindHand(): the local player's hand, and this controller ticks after it (the rifle is where the hand holds it)
    g, _ = pp.function(bp, "FindHand")
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=pawn))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=hand_cp)
    g.branch(g.pure(K + "IsValid", Object=found))
    g.set("Hand", pp.cast_component(g, found, HAND))
    g.run("Actor:AddTickPrerequisiteComponent", PrerequisiteComponent=g.get("Hand"))

    # FindNerf(): the Nerf target's controller (Level_kvarteret_interaction); the rifle raises its target while held
    g, _ = pp.function(bp, "FindNerf")
    g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("Nerf"))))
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=nerf_cp)
    g.branch(g.pure(K + "IsValid", Object=found))
    g.set("Nerf", g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, nerf_cp)))
    raisers = local_value(g, "Raise", pp.array(OBJECT), g.get("Raisers", nerf_cp, g.get("Nerf")))
    g.run(A + "Array_AddUnique", TargetArray=raisers, NewItem=g.get("Gun"))
    g.set("Raisers", raisers, nerf_cp, g.get("Nerf"))

    # OnTarget(Actor) -> Yes: one of the Nerf target's parts
    g, p = pp.function(bp, "OnTarget", [("Actor", OBJECT)], [("Yes", pp.BOOL)])
    g.fork(g.branch(g.pure(K + "IsValid", Object=g.get("Nerf"))), g.y + 300).ret(Yes=False)
    g.ret(Yes=g.pure(A + "Array_Contains", TargetArray=g.get("TargetParts", nerf_cp, g.get("Nerf")), ItemToFind=p["Actor"]))

    # Pocketed() -> Yes: one of the hand's carried things but not the one in the hand (hand_inventory.py hides it)
    g, _ = pp.function(bp, "Pocketed", [], [("Yes", pp.BOOL)])
    g.fork(g.branch(g.pure(K + "IsValid", Object=g.get("Hand"))), g.y + 300).ret(Yes=False)
    g.ret(Yes=g.pure(A + "Array_Contains", TargetArray=g.get("SlotActors", hand_cp, g.get("Hand")), ItemToFind=g.get("Gun")))

    # Passed() -> Skip: who a shot passes: the pawn, the rifle with all on it, its pick and the dropped magazines
    g, _ = pp.function(bp, "Passed", [], [("Skip", pp.array(OBJECT))])
    skip = local_value(g, "Pass", pp.array(OBJECT), g.pure("Actor:GetAttachedActors", target=g.get("Gun"), result="OutActors",
                                                          bResetArray=True, bRecursivelyIncludeAttachedActors=True))
    for name in ("Gun", "GunPick"):
        g.run(A + "Array_Add", TargetArray=skip, NewItem=g.get(name))
    g.run(A + "Array_Add", TargetArray=skip, NewItem=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0))
    g.run(A + "Array_Append", TargetArray=skip, SourceArray=g.get("Drops"))
    g.ret(Skip=skip)

    # ShotHit(From, To) -> Hit, Point, Normal, Actor, Component: the first surface on the shot's line (a complex Camera-channel
    # trace: the pick boxes are Visibility-only), past Höje å's surface (marks.js hit: the web's ray test leaves the water out)
    g, p = pp.function(bp, "ShotHit", [("From", pp.VEC), ("To", pp.VEC)],
                       [("Hit", pp.BOOL), ("Point", pp.VEC), ("Normal", pp.VEC), ("Actor", OBJECT),
                        ("Component", BP.get_object_reference_type(u.PrimitiveComponent.static_class()))])
    ignored = local_value(g, "Ignored", pp.array(OBJECT), g.pure(base + "Passed", result="Skip"))
    _, done = g.count(1, SHOT_PASSES)
    g.fork(done, g.y + 900).ret(Hit=False, Point=p["To"])
    trace = g.node_of(K + "LineTraceSingle", Start=p["From"], End=p["To"], TraceChannel="TraceTypeQuery2", bTraceComplex=True,
                      ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    g.fork(g.branch(pp.out(trace, "ReturnValue")), g.y + 300).ret(Hit=False, Point=p["To"])
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    component = pp.out(hit, "HitComponent")

    def solid(exec_pin, row):
        g.fork(exec_pin, g.y + row).ret(Hit=True, Point=pp.out(hit, "ImpactPoint"), Normal=pp.out(hit, "ImpactNormal"),
                                        Actor=pp.out(hit, "HitActor"), Component=component)

    # #3299: a Branch on each IsValid before the next read; BooleanAND evaluates both of its pure inputs, so GetMaterial and
    # GetBaseMaterial ran on a missing component or material and logged Accessed None. Without a material it is no water.
    solid(g.branch(g.pure(K + "IsValid", Object=component)), 600)
    material = g.pure("PrimitiveComponent:GetMaterial", target=component, ElementIndex=0)
    solid(g.branch(g.pure(K + "IsValid", Object=material)), 750)
    base_path = g.pure(K + "GetPathName", Object=g.pure("MaterialInterface:GetBaseMaterial", target=material))
    solid(g.branch(g.pure("KismetStringLibrary:Contains", SearchIn=base_path, Substring=RIVER_MATERIALS)), 900)
    g.run(A + "Array_Add", TargetArray=ignored, NewItem=pp.out(hit, "HitActor"))

    # Hole(Point, Normal, On) -> Mark: Marks.add('hole'): a decal of MARKS.kinds.hole's size (x 0.75 + rand 0.5), turned at
    # random about the normal, full until its last HoleFade s; at most MaxHoles (the oldest goes). On: a target part to ride with.
    g, p = pp.function(bp, "Hole", [("Point", pp.VEC), ("Normal", pp.VEC), ("On", OBJECT)], [("Mark", DECAL)])
    room = g.branch(g.op("GreaterEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Holes")), B=g.get("MaxHoles")))
    oldest = g.item(g.get("Holes"), 0)
    gone = g.branch(g.pure(K + "IsValid", Object=oldest))
    g.run("ActorComponent:K2_DestroyComponent", target=oldest)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    pp.link(gone, pp.inp(seq, "execute"))
    g.run(A + "Array_Remove", TargetArray=g.get("Holes"), IndexToRemove=0)
    seq2 = g.named("Utilities|FlowControl|Sequence")
    g.step(seq2, exec_out="then_0")
    pp.link(room, pp.inp(seq2, "execute"))
    size = local_value(g, "Side", pp.REAL, v.f(g, "Multiply", A=g.get("HoleSize"), B=v.f(g, "Add", A=0.75, B=v.f(g, "Multiply", A=g.op("RandomFloat"), B=0.5))))
    turn = g.op("ComposeRotators", A=g.op("MakeRotator", Roll=v.f(g, "Multiply", A=g.op("RandomFloat"), B=360), Pitch=0, Yaw=0),
                B=g.op("MakeRotFromX", X=v.mul(g, p["Normal"], -1)))
    extent = v.vec(g, SPLASH_DEPTH, v.f(g, "Multiply", A=size, B=0.5), v.f(g, "Multiply", A=size, B=0.5))
    if not g.g.add_local_variable("Made", DECAL, ""):
        raise RuntimeError("Could not add the local Made")

    def keep(h, pin):
        setter = h.at(h.g.add_set_local_variable_node("Made"))
        h.step(setter)
        pp.feed(setter, "Made", pin)

    free = g.branch(g.pure(K + "IsValid", Object=p["On"]))
    riding = g.node_of("GameplayStatics:SpawnDecalAttached", DecalMaterial=g.get("HoleMaterial"), DecalSize=extent,
                       AttachToComponent=g.pure("Actor:K2_GetRootComponent", target=p["On"]), Location=p["Point"], Rotation=turn,
                       LocationType="KeepWorldPosition", LifeSpan=0)
    keep(g, pp.out(riding, "ReturnValue"))
    tail = g.named("Utilities|FlowControl|Sequence")
    g.step(tail, exec_out="then_0")
    f = g.fork(free, g.y + 300)
    loose = f.node_of("GameplayStatics:SpawnDecalAtLocation", DecalMaterial=f.get("HoleMaterial"), DecalSize=extent, Location=p["Point"],
                      Rotation=turn, LifeSpan=0)
    keep(f, pp.out(loose, "ReturnValue"))
    pp.link(f.exec, pp.inp(tail, "execute"))
    out = pp.out(g.at(g.g.add_get_local_variable_node("Made")), "Made")
    g.branch(g.pure(K + "IsValid", Object=out))
    g.run("DecalComponent:SetFadeOut", target=out, StartDelay=v.f(g, "Subtract", A=g.get("HoleLife"), B=g.get("HoleFade")),
          Duration=g.get("HoleFade"), DestroyOwnerAfterFade=False)
    g.run("DecalComponent:SetFadeScreenSize", target=out, NewFadeScreenSize=0.0)
    g.run(A + "Array_Add", TargetArray=g.get("Holes"), NewItem=out)
    add1(g, "HolesMade")
    g.ret(Mark=out)

    # CupShot(From, To) -> Broke: a standing coffee cup on the shot breaks (marks.js hit 'rifle', #3240; BP_LundenNerf.ShotCup)
    g, p = pp.function(bp, "CupShot", [("From", pp.VEC), ("To", pp.VEC)], [("Broke", pp.BOOL)])
    g.fork(g.branch(g.pure(K + "IsValid", Object=g.get("Nerf"))), g.y + 300).ret(Broke=False)
    g.set("ShotFrom", p["From"], nerf_cp, g.get("Nerf"))
    g.set("ShotTo", p["To"], nerf_cp, g.get("Nerf"))
    g.run(nerf_cp + ":ShotCup", target=g.get("Nerf"))
    g.ret(Broke=g.get("ShotBroke", nerf_cp, g.get("Nerf")))

    # Shoot(): Rifle.shoot (no shot while reloading, empty, or before the rate allows)
    g, _ = pp.function(bp, "Shoot")
    g.branch(g.op("Less_DoubleDouble", A=g.get("Reload"), B=0.0))
    g.branch(g.op("Greater_IntInt", A=g.get("Ammo"), B=0))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("FireT"), B=1e-6))
    g.set("Ammo", g.op("Subtract_IntInt", A=g.get("Ammo"), B=1))
    add1(g, "Shots")
    g.set("FireT", v.f(g, "Add", A=g.op("FMax", A=0.0, B=g.get("FireT")), B=g.get("FireGap")))  # (keeps the rate exact)
    g.set("FlashT", g.get("FlashTime"))
    g.run("Actor:K2_SetActorRelativeRotation", target=g.get("FlashRoot"),  # (the flash turned at random about the barrel: -Y)
          NewRelativeRotation=g.op("RotatorFromAxisAndAngle", Axis=v.vec(g, 0, 1, 0), Angle=v.f(g, "Multiply", A=g.op("RandomFloat"), B=180.0)),
          bSweep=False, bTeleport=True)
    g.set("Kick", 1.0)
    play(g, "ShotSound", location(g, "Gun"))
    g.run(base + "CountStat", Key="shots", Amount=1)  # (main.js onShot: bump('shots'))
    rl = side(g, g.y + 300)  # empty: the reload begins RIFLE.reloadDelay s after this shot
    rl.branch(rl.op("EqualEqual_IntInt", A=rl.get("Ammo"), B=0))
    rl.set("ReloadIn", rl.get("ReloadDelay"))
    kb = side(g, g.y + 450)  # the recoil's base: the pose the hand gave it (as the blasters', build_nerf.py)
    kb.branch(kb.op("Not_PreBool", A=kb.get("KickFresh")))
    root = kb.pure("Actor:K2_GetRootComponent", target=kb.get("Gun"))
    kb.set("KickBase", kb.get("RelativeLocation", "/Script/Engine.SceneComponent", root))
    kb.set("KickRot", kb.get("RelativeRotation", "/Script/Engine.SceneComponent", root))
    kb.set("KickFresh", True)
    # the hitscan: from the eye along the view, with up to RIFLE.spread of scatter (camera space: X ahead, Y right, Z up)
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = local_value(g, "Eye", pp.VEC, g.pure("PlayerCameraManager:GetCameraLocation", cam))
    jitter = lambda: v.f(g, "Multiply", A=v.f(g, "Subtract", A=g.op("RandomFloat"), B=0.5), B=g.get("Spread"))  # noqa: E731
    d = local_value(g, "Dir", pp.VEC, g.op("GreaterGreater_VectorRotator", B=g.pure("PlayerCameraManager:GetCameraRotation", cam),
                                             A=g.op("Normal", A=v.vec(g, 1.0, jitter(), jitter()), Tolerance=1e-8)))
    g.set("LastDir", d)
    hit = g.node_of(base + "ShotHit", From=eye, To=v.add(g, eye, v.mul(g, d, g.get("Range"))))
    # #3240: a cup up to what the shot meets (5 cm on: the cup may be that surface) breaks, and no hole is made
    cup = g.node_of(base + "CupShot", From=eye, To=v.add(g, pp.out(hit, "Point"), v.mul(g, d, 5.0)))
    g.branch(g.op("Not_PreBool", A=pp.out(cup, "Broke")))
    g.branch(pp.out(hit, "Hit"))
    point, normal, actor = pp.out(hit, "Point"), pp.out(hit, "Normal"), pp.out(hit, "Actor")
    add1(g, "Hits")
    g.set("LastHit", point)
    g.set("LastHitActor", actor)
    other = g.branch(g.pure(base + "OnTarget", result="Yes", Actor=actor))
    # the Nerf target: it scores (Target.hit from the eye) and the hole rides with it and goes when it sinks (Marks.dropUnder)
    add1(g, "TargetHits")
    g.run(nerf_cp + ":HitTarget", target=g.get("Nerf"), P=point, From=eye)
    mark = g.node_of(base + "Hole", Point=point, Normal=normal, On=g.get("TargetRoot", nerf_cp, g.get("Nerf")))
    marks = local_value(g, "TargetHoles", pp.array(DECAL), g.get("TargetMarks", nerf_cp, g.get("Nerf")))
    g.run(A + "Array_Add", TargetArray=marks, NewItem=pp.out(mark, "Mark"))
    g.set("TargetMarks", marks, nerf_cp, g.get("Nerf"))
    o = g.fork(other, g.y + 600)  # anything else that stays put (a moving thing gets none, as the darts' splashes)
    o.branch(o.op("NotEqual_ByteByte", B=2,  # (EComponentMobility::Movable)
                  A=o.get("Mobility", "/Script/Engine.SceneComponent", pp.out(hit, "Component"))))
    o.run(base + "Hole", Point=point, Normal=normal)

    # ShootHeld(Held) -> Used: BPC_LundenHand.TryFlashlightClick (a click / the pad's RT, rifle_hand.py): Rifle.trigger(true).
    # The rifle in the hand always takes the click (clickIsUse); the first press fires at once, holding keeps firing (Hold).
    g, p = pp.function(bp, "ShootHeld", [("Held", OBJECT)], [("Used", pp.BOOL)])
    add1(g, "Asks")
    g.fork(g.branch(g.op("EqualEqual_ObjectObject", A=p["Held"], B=g.get("Gun"))), g.y + 300).ret(Used=False)
    g.fork(g.branch(g.op("Not_PreBool", A=g.get("Firing"))), g.y + 450).ret(Used=True)
    g.set("TrigAt", g.pure("GameplayStatics:GetTimeSeconds"))
    first = side(g, g.y + 600)
    first.branch(first.op("LessEqual_DoubleDouble", A=first.get("FireT"), B=1e-6))
    first.run(base + "Shoot")
    g.set("Firing", True)
    g.ret(Used=True)

    # DropMag(): Rifle.dropMag: the empty magazine falls from where it is (a pooled one; the oldest goes past RIFLE.maxDrops)
    g, _ = pp.function(bp, "DropMag")
    count = g.pure(A + "Array_Length", TargetArray=g.get("Drops"))
    g.branch(g.op("Greater_IntInt", A=count, B=0))
    i = local_value(g, "Slot", pp.INT, g.op("Percent_IntInt", A=g.get("DropNext"), B=count))
    g.set("DropNext", g.op("Add_IntInt", A=g.get("DropNext"), B=1))
    drop = g.item(g.get("Drops"), i)
    at = local_value(g, "From", pp.VEC, location(g, "Mag"))
    g.run("Actor:K2_SetActorLocationAndRotation", target=drop, NewLocation=at, NewRotation=g.pure("Actor:K2_GetActorRotation", target=g.get("Mag")),
          bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", target=drop, bNewHidden=False)
    rnd = lambda: v.f(g, "Subtract", A=g.op("RandomFloat"), B=0.5)  # noqa: E731
    for name, value in (("DropVel", v.vec(g, v.f(g, "Multiply", A=rnd(), B=g.get("DropSpread")), v.f(g, "Multiply", A=rnd(), B=g.get("DropSpread")),
                                          v.f(g, "Multiply", A=g.get("DropDownSpeed"), B=-1.0))),
                        ("DropTurn", v.f(g, "Multiply", A=rnd(), B=g.get("DropSpin"))), ("DropAge", 0.0), ("DropDown", False), ("DropLive", True)):
        g.run(A + "Array_Set", TargetArray=g.get(name), Index=i, Item=value, bSizeToFit=False)
    # its floor: the first surface below it (the web: the level's floor under the magazine)
    trace = g.node_of(K + "LineTraceSingle", Start=at, End=v.sub(g, at, v.vec(g, 0, 0, FLOOR_PROBE)), TraceChannel="TraceTypeQuery2",
                      bTraceComplex=False, ActorsToIgnore=g.pure(base + "Passed", result="Skip"), DrawDebugType="None", bIgnoreSelf=True)
    below = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    _, _, z = v.brk(g, at)
    floor = g.op("SelectFloat", A=v.brk(g, pp.out(below, "ImpactPoint"))[2], B=v.f(g, "Subtract", A=z, B=FLOOR_PROBE), bPickA=pp.out(trace, "ReturnValue"))
    g.run(A + "Array_Set", TargetArray=g.get("DropFloor"), Index=i, Item=floor, bSizeToFit=False)
    add1(g, "MagsDropped")
    play(g, "MagOutSound", at)

    # StepDrops(Dt): Rifle.updateDrops: falling, spinning about the web's z (the actor's Y), lying flat on its side on its floor;
    # gone after RIFLE.magLife s
    g, p = pp.function(bp, "StepDrops", [("Dt", pp.REAL)])
    dt = p["Dt"]
    drop, i, _ = g.loop(g.get("Drops"))
    g.branch(g.item(g.get("DropLive"), i))
    age = local_value(g, "Age", pp.REAL, v.f(g, "Add", A=g.item(g.get("DropAge"), i), B=dt))
    g.run(A + "Array_Set", TargetArray=g.get("DropAge"), Index=i, Item=age, bSizeToFit=False)
    old = g.branch(g.op("LessEqual_DoubleDouble", A=age, B=g.get("MagLife")))
    g.branch(g.op("Not_PreBool", A=g.item(g.get("DropDown"), i)))
    vel = local_value(g, "Vel", pp.VEC, v.sub(g, g.item(g.get("DropVel"), i), v.vec(g, 0, 0, v.f(g, "Multiply", A=g.get("Gravity"), B=dt))))
    g.run(A + "Array_Set", TargetArray=g.get("DropVel"), Index=i, Item=vel, bSizeToFit=False)
    to = local_value(g, "To", pp.VEC, v.add(g, g.pure("Actor:K2_GetActorLocation", target=drop), v.mul(g, vel, dt)))
    g.run("Actor:K2_SetActorLocation", target=drop, NewLocation=to, bSweep=False, bTeleport=True)
    g.run("Actor:K2_AddActorLocalRotation", target=drop, DeltaRotation=g.op("RotatorFromAxisAndAngle", Axis=v.vec(g, 0, 1, 0),
          Angle=g.op("RadiansToDegrees", A=v.f(g, "Multiply", A=g.item(g.get("DropTurn"), i), B=dt))), bSweep=False, bTeleport=True)
    rest = local_value(g, "Rest", pp.REAL, v.f(g, "Add", A=g.item(g.get("DropFloor"), i), B=g.get("DropRest")))
    x, y, z = v.brk(g, to)
    g.branch(g.op("LessEqual_DoubleDouble", A=z, B=rest))
    # on the floor: flat on its side (the web's rotation (0, rand, π/2): its width, the actor's X, up)
    g.run("Actor:K2_SetActorLocationAndRotation", target=drop, NewLocation=v.vec(g, x, y, rest),
          NewRotation=g.op("ComposeRotators", A=g.op("RotatorFromAxisAndAngle", Axis=v.vec(g, 0, 1, 0), Angle=-90.0),
                           B=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=v.f(g, "Multiply", A=g.op("RandomFloat"), B=360.0))),
          bSweep=False, bTeleport=True)
    g.run(A + "Array_Set", TargetArray=g.get("DropDown"), Index=i, Item=True, bSizeToFit=False)
    add1(g, "MagsLanded")
    play(g, "ClatterSound", v.vec(g, x, y, rest))
    o = g.fork(old, g.y + 500)
    o.run(A + "Array_Set", TargetArray=o.get("DropLive"), Index=i, Item=False, bSizeToFit=False)
    o.run("Actor:SetActorHiddenInGame", target=drop, bNewHidden=True)

    # Hold(Dt): Rifle.tick while held: the trigger, the automatic fire, the flash, the recoil, the reload and the hold's pose
    g, p = pp.function(bp, "Hold", [("Dt", pp.REAL)])
    dt = p["Dt"]
    g.set("FireT", v.f(g, "Subtract", A=g.get("FireT"), B=dt))
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    up = side(g, g.y + 200)  # the button let go (Rifle.trigger(false): the mouse button or the pad's RT no longer down)
    up.branch(up.get("Firing"))
    up.branch(up.op("Not_PreBool", A=up.get("HoldOverride")))
    up.branch(up.pure(K + "IsValid", Object=pc))
    up.branch(up.op("Not_PreBool", A=pad_input.key(up, pc, "LeftMouseButton", "IsInputKeyDown")))
    up.set("Firing", False)
    auto = side(g, g.y + 350)
    auto.branch(auto.get("Firing"))
    auto.branch(auto.op("LessEqual_DoubleDouble", A=auto.get("FireT"), B=1e-6))
    auto.run(base + "Shoot")
    idle = side(g, g.y + 500)
    idle.branch(idle.op("Not_PreBool", A=idle.get("Firing")))
    idle.set("FireT", idle.op("FMax", A=0.0, B=idle.get("FireT")))
    g.set("FlashT", v.f(g, "Subtract", A=g.get("FlashT"), B=dt))
    g.set("Kick", g.op("FMax", A=0.0, B=v.f(g, "Subtract", A=g.get("Kick"), B=v.f(g, "Multiply", A=dt, B=g.get("KickDecay")))))
    wait = side(g, g.y + 650)  # empty: a moment after the last shot the reload starts and the trigger lets go
    wait.branch(wait.op("Greater_DoubleDouble", A=wait.get("ReloadIn"), B=0.0))
    wait.set("ReloadIn", v.f(wait, "Subtract", A=wait.get("ReloadIn"), B=dt))
    wait.branch(wait.op("LessEqual_DoubleDouble", A=wait.get("ReloadIn"), B=0.0))
    wait.set("Reload", 0.0)
    wait.set("Firing", False)
    rl = side(g, g.y + 800)  # the magazine down and out, dropped, a new one up and in
    rl.branch(rl.op("GreaterEqual_DoubleDouble", A=rl.get("Reload"), B=0.0))
    t0 = local_value(rl, "T0", pp.REAL, rl.get("Reload"))
    t = local_value(rl, "T", pp.REAL, v.f(rl, "Add", A=t0, B=dt))
    rl.set("Reload", t)
    out_ = side(rl, rl.y + 150)
    out_.branch(crossed(out_, t0, t, out_.get("OutAt")))
    out_.run(base + "DropMag")
    out_.set("MagHidden", True)
    back_ = side(rl, rl.y + 300)
    back_.branch(crossed(back_, t0, t, back_.get("InAt")))
    back_.set("MagHidden", False)
    going = rl.op("FMin", A=1.0, B=v.f(rl, "Divide", A=t, B=rl.get("OutAt")))
    coming = rl.op("FClamp", Value=v.f(rl, "Divide", A=v.f(rl, "Subtract", A=t, B=rl.get("InAt")), B=rl.get("InOver")), Min=0.0, Max=1.0)
    rl.set("MagOffset", rl.op("SelectFloat", A=v.f(rl, "Multiply", A=going, B=v.f(rl, "Multiply", A=rl.get("OutDown"), B=-1.0)),
                              B=v.f(rl, "Multiply", A=v.f(rl, "Multiply", A=rl.get("InFrom"), B=-1.0), B=v.f(rl, "Subtract", A=1.0, B=coming)),
                              bPickA=rl.op("Less_DoubleDouble", A=t, B=rl.get("InAt"))))
    click = side(rl, rl.y + 450)
    click.branch(crossed(click, t0, t, click.get("ClickAt")))
    play(click, "MagInSound", location(click, "Mag"))
    click.set("Ammo", click.get("MagSize"))
    add1(click, "Reloads")
    rl.branch(rl.op("GreaterEqual_DoubleDouble", A=t, B=rl.get("ReloadSeconds")))
    rl.set("Reload", -1.0)
    rl.set("MagOffset", 0.0)
    # the hold: recoil kicks it back and up; tipped while reloading (from the pose the hand gave it)
    g.run(base + "Pose")



def pose_graphs(bp, base):
    """Pose(): the flash (lit for FlashTime after a shot), then Arrange."""
    _pose_rest(bp, base)
    g, _ = pp.function(bp, "Pose")
    lit = g.op("Greater_DoubleDouble", A=g.get("FlashT"), B=0.0)
    part, _, done = g.loop(g.get("FlashParts"))
    g.run("SceneComponent:SetVisibility", target=smc(g, part), bNewVisibility=lit, bPropagateToChildren=False)
    g.fork(done, g.y + 300).run(base + "Arrange")


def _pose_rest(bp, base):
    """Arrange(): the magazine shown or not and where it is in the reload; the recoil kicks the rifle back and up and it tips
    while reloading (Rifle.tick: from the pose the hand gave it, once a shot has taken that pose)."""
    g, _ = pp.function(bp, "Arrange")
    g.run("SceneComponent:SetVisibility", target=smc(g, g.get("Mag")), bNewVisibility=g.op("Not_PreBool", A=g.get("MagHidden")),
          bPropagateToChildren=False)
    g.run("Actor:K2_SetActorRelativeLocation", target=g.get("Mag"), NewRelativeLocation=v.add(g, g.get("MagHome"), v.vec(g, 0, 0, g.get("MagOffset"))),
          bSweep=False, bTeleport=True)
    g.branch(g.get("KickFresh"))
    r = local_value(g, "Tip", pp.REAL, g.op("SelectFloat", A=g.op("Sin", A=v.f(g, "Multiply", A=g.op("FMin", A=1.0, B=v.f(g, "Divide", A=g.get("Reload"), B=g.get("ReloadSeconds"))),
                                                                                           B=math.pi)),
                                             B=0.0, bPickA=g.op("GreaterEqual_DoubleDouble", A=g.get("Reload"), B=0.0)))
    root = g.pure("Actor:K2_GetRootComponent", target=g.get("Gun"))
    g.run("SceneComponent:K2_SetRelativeLocation", root, NewLocation=v.sub(g, g.get("KickBase"), v.vec(g, v.f(g, "Multiply", A=g.get("Kick"), B=g.get("KickBack")), 0,
                                                                                                     v.f(g, "Multiply", A=r, B=g.get("ReloadDown")))),
          bSweep=False, bTeleport=True)
    base_rot = g.node_of("KismetMathLibrary:BreakRotator", InRot=g.get("KickRot"))
    pitch = g.op("RadiansToDegrees", A=v.f(g, "Add", A=v.f(g, "Multiply", A=g.get("Kick"), B=g.get("KickPitch")), B=v.f(g, "Multiply", A=r, B=g.get("ReloadPitch"))))
    roll = g.op("RadiansToDegrees", A=v.f(g, "Multiply", A=r, B=g.get("ReloadRoll")))
    g.run("SceneComponent:K2_SetRelativeRotation", root, NewRotation=g.op("MakeRotator", Roll=v.f(g, "Add", A=pp.out(base_rot, "Roll"), B=roll),
                                                                            Pitch=v.f(g, "Add", A=pp.out(base_rot, "Pitch"), B=pitch), Yaw=pp.out(base_rot, "Yaw")),
          bSweep=False, bTeleport=True)


def graphs_tail(bp, base, hand_cp, door_cp):
    # Idle(): Rifle.idle: in its drawer (on the drawer's pivot) it can be taken only while the drawer is open
    g, _ = pp.function(bp, "Idle")
    g.branch(g.pure(K + "IsValid", Object=g.get("Drawer")))
    g.branch(g.op("EqualEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=g.get("Gun")), B=g.get("Drawer")))
    g.run("Actor:SetActorEnableCollision", target=g.get("GunPick"), bNewActorEnableCollision=g.get("TargetOpen", door_cp, g.get("Drawer")))

    # TakeOn() / PutOff(): Holdable.take (Trinket.onTake: the click); put down or back (onPut: the click) or pocketed (silent)
    g, _ = pp.function(bp, "TakeOn")
    g.set("Held", True)
    g.set("KickFresh", False)
    g.set("Kick", 0.0)
    add1(g, "Takes")
    play(g, "ClickSound", location(g, "Gun"))
    g, _ = pp.function(bp, "PutOff")
    g.set("Held", False)
    g.set("Firing", False)
    g.set("KickFresh", False)
    g.set("FlashT", 0.0)
    add1(g, "Puts")
    mid = side(g, g.y + 300)  # (put away mid-reload: reloaded at once)
    mid.branch(mid.op("BooleanOR", A=mid.op("GreaterEqual_DoubleDouble", A=mid.get("Reload"), B=0.0),
                      B=mid.op("Greater_DoubleDouble", A=mid.get("ReloadIn"), B=0.0)))
    mid.set("Reload", -1.0)
    mid.set("ReloadIn", 0.0)
    mid.set("Ammo", mid.get("MagSize"))
    g.set("MagOffset", 0.0)
    g.set("MagHidden", False)
    g.run(base + "Pose")
    g.branch(g.op("Not_PreBool", A=g.pure(base + "Pocketed", result="Yes")))
    play(g, "ClickSound", location(g, "Gun"))

    # Frame(Dt): taken, out of the hand, held (Hold) or not (Idle); the dropped magazines either way
    g, p = pp.function(bp, "Frame", [("Dt", pp.REAL)])
    f = side(g, g.y + 300)
    f.branch(f.op("Not_PreBool", A=f.pure(K + "IsValid", Object=f.get("Hand"))))
    f.run(base + "FindHand")
    n = side(g, g.y + 450)
    n.run(base + "FindNerf")
    d = side(g, g.y + 600)
    d.run(base + "StepDrops", Dt=p["Dt"])
    g.branch(g.pure(K + "IsValid", Object=g.get("Hand")))
    hand = g.get("Hand")
    held_now = local_value(g, "HeldNow", pp.BOOL, g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("Held", hand_cp, hand), B=0),
                                                        B=g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", hand_cp, g.get("Hand")), B=g.get("Gun"))))
    t = side(g, g.y + 750)
    t.branch(t.op("BooleanAND", A=held_now, B=t.op("Not_PreBool", A=t.get("Held"))))
    t.run(base + "TakeOn")
    o = side(g, g.y + 900)
    o.branch(o.op("BooleanAND", A=o.op("Not_PreBool", A=held_now), B=o.get("Held")))
    o.run(base + "PutOff")
    idle = g.branch(g.get("Held"))
    g.run(base + "Hold", Dt=p["Dt"])
    g.fork(idle, g.y + 1050).run(base + "Idle")

    events = pp.events(bp)
    pp.event(events, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    events.set("Ammo", events.get("MagSize"))
    events.set("Reload", -1.0)
    events.set("TrigAt", -10.0)
    events.run(base + "Pose")
    tick = pp.event(events, bp, "Event Tick", "ReceiveTick", 600)
    events.run(base + "Frame", Dt=pp.out(tick, "DeltaSeconds"))


def make_controller(digest):
    existing = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if existing and ASSETS.get_metadata_tag(existing, FLAG) == digest:
        return existing.generated_class()
    if existing and tracked_assets.keep_committed(ACTOR, ASSETS.get_metadata_tag(existing, FLAG), digest, "rifle"):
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
    door_class = u.load_class(None, pp.class_path(DOOR))
    if not door_class:
        raise RuntimeError("BP_LundenSwingDoor is required (build_interaction.py before this builder)")
    nerf_class = u.load_class(None, pp.class_path(NERF))
    if not nerf_class:
        raise RuntimeError("BP_LundenNerf is required (build_nerf.py before this builder)")
    vars_ = variables(hand_class, door_class, nerf_class)
    pp.variables(bp, vars_)
    for name in vars_:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    count_function(bp)  # CountStat(Key, Amount): the statistics counter `shots` (stats.js)
    base = pp.class_path(ACTOR) + ":"
    graphs(bp, base, pp.class_path(HAND), pp.class_path(DOOR), pp.class_path(NERF))
    graphs_tail(bp, base, pp.class_path(HAND), pp.class_path(DOOR))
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
    if mesh:
        comp.set_static_mesh(mesh)
    if material:
        comp.set_material(0, material)
    comp.set_collision_profile_name("NoCollision")  # (the rifle and its parts must not catch the hand's view ray or a shot)
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    comp.set_editor_property("cast_shadow", shadow)
    a.set_actor_scale3d(u.Vector(*scale))
    return a


def zone_copy(every):
    """The zone export's still rifle in the drawer: its group node and every actor on it."""
    gun = next((a for a in every if a.tags and str(a.tags[0]) == ZONE_GUN), None)
    if not gun:
        raise RuntimeError(f"No {ZONE_GUN} in {LEVEL}: the export's node ids changed (find the rifle's group in the drawer)")
    parts, todo = [], [gun]
    while todo:
        a = todo.pop()
        parts.append(a)
        todo.extend(a.get_attached_actors())
    return gun, parts


def trim_drawer_pick(every, row):
    """The drawer's own E box (storage-use:<id>) cut to its front FRONT_DEPTH cm (export-interaction-motion.js frontOnly)."""
    pick = next((a for a in every if a.actor_has_tag("storage-use:" + DRAWER)), None)
    if not pick:
        raise RuntimeError(f"No storage-use:{DRAWER} in {LEVEL}")
    P = row["pick"]
    centre, half, turn = u.Vector(*P["centre"]["unreal"]), list(P["halfCm"]), u.Quat(*P["rotation"]).rotator()
    closed, opened = (u.Vector(*row[k]["unreal"]) for k in ("closed", "open"))
    outward = (opened - closed).normal()
    axes = [turn.get_forward_vector(), turn.get_right_vector(), turn.get_up_vector()]
    k = max(range(3), key=lambda i: abs(axes[i].dot(outward)))
    s = 1.0 if axes[k].dot(outward) > 0 else -1.0
    centre = centre + axes[k] * (s * (half[k] - FRONT_DEPTH / 2))
    half[k] = FRONT_DEPTH / 2
    pick.set_actor_location(centre, False, True)
    pick.get_component_by_class(u.BoxComponent).set_box_extent(u.Vector(*half))
    return pick


def place(actors, cls, C, door_cls, mats, made, sounds_, row, digest):
    R, M, home = C["rifle"], C["model"], C["home"]
    every = actors.get_all_level_actors()
    pivot = next((a for a in every if a.actor_has_tag("interact:" + DRAWER) and a.get_class() == door_cls), None)
    if not pivot:
        raise RuntimeError(f"No drawer pivot interact:{DRAWER} in {LEVEL}")
    zone_gun, zone_parts = zone_copy(every)
    at = zone_gun.get_actor_location()
    if math.dist((at.x, at.y, at.z), home["location"]) > 1.0:
        raise RuntimeError(f"The zone's rifle lies at {at}, the contract's home at {home['location']}: re-export or re-check {ZONE_GUN}")
    shown = [a for a in zone_parts if a.get_component_by_class(u.StaticMeshComponent)]
    if len(shown) != M["meshes"]:
        raise RuntimeError(f"{ZONE_GUN} holds {len(shown)} meshes, the web's rifle {M['meshes']}")
    for a in zone_parts:  # the still copy: neither drawn nor in any trace (the carry thing takes its place)
        a.set_actor_hidden_in_game(True)
        a.set_actor_enable_collision(False)
    trim_drawer_pick(every, row)
    turn = rotator(home["axes"])
    gun = mesh_actor(actors, "AK-47:an", "model", made["body"], u.Vector(*home["location"]), turn)
    gun.tags = [*gun.tags, u.Name(ITEM)]
    attach(gun, pivot)
    xf = gun.get_actor_transform()
    grab = C["carry"]["grab"]
    centre = u.MathLibrary.transform_location(xf, u.Vector(*grab["centre"]))
    pick = visibility_pick(actors, gun, ITEM + " grab", "carry:" + ITEM, (centre.x, centre.y, centre.z),
                           [max(h, GRAB_MIN) for h in grab["half"]], turn)
    pick.tags = [*pick.tags, u.Name(TAG)]
    pick.set_actor_enable_collision(False)  # (the drawer is shut at the start: Idle lets it answer once it is open)
    mag = mesh_actor(actors, "AK-47:ans magasin", "mag", made["mag"], u.MathLibrary.transform_location(xf, u.Vector(*M["magHome"])), turn)
    attach(mag, gun)
    mz = M["muzzle"]
    root = mesh_actor(actors, "AK-47:ans mynningsflamma", "flash", None, u.MathLibrary.transform_location(xf, u.Vector(*mz["location"])), turn)
    attach(root, gun)
    fx, fy, fz = turn.get_forward_vector(), turn.get_right_vector(), turn.get_up_vector()
    quads = []
    # the two crossed quads face along the barrel (the gun's -Y): in its X-Z plane, the second turned 90° in that plane
    for label, x_axis, y_axis, size in (("a", fx, fz, (mz["front"], mz["front"])), ("b", fz, -fx, (mz["front"], mz["front"])),
                                        ("side", fx, fy, tuple(mz["side"]))):
        z_axis = x_axis.cross(y_axis)
        q = mesh_actor(actors, f"AK-47:ans flamma {label}", "flash", ASSETS.load_asset("/Engine/BasicShapes/Plane"), root.get_actor_location(),
                       u.MathLibrary.make_rotation_from_axes(x_axis, y_axis, z_axis), (size[0] / 100, size[1] / 100, 1), shadow=False,
                       material=mats["flash"])
        q.static_mesh_component.set_visibility(False, False)
        attach(q, root)
        quads.append(q)
    drops = []
    for i in range(int(R["maxDrops"])):
        dm = mesh_actor(actors, f"AK-47:ans tomma magasin {i}", "drop", made["mag"], u.Vector(*home["location"]), turn)
        dm.set_actor_hidden_in_game(True)
        drops.append(dm)
    master = json.loads(AUDIO_PARAMS.read_text(encoding="utf-8"))["masterGain"]
    ctl = actors.spawn_actor_from_class(cls, u.Vector(*home["location"]))
    ctl.set_actor_label("Rifle controller")
    ctl.tags = [u.Name(TAG), u.Name("rifle:controller"), u.Name(digest)]
    n = len(drops)
    H, D = C["holes"], R["drop"]
    ctl.set_editor_properties({
        "Gun": gun, "GunPick": pick, "Mag": mag, "FlashRoot": root, "FlashParts": quads, "Drops": drops, "Drawer": pivot,
        "MagHome": u.Vector(*M["magHome"]),
        "MagSize": int(R["mag"]), "FireGap": 60.0 / R["rpm"], "Spread": R["spread"], "Range": R["range"], "ReloadDelay": R["reloadDelay"],
        "ReloadSeconds": R["reloadSeconds"], "MagLife": R["magLife"], "FlashTime": R["flash"], "KickDecay": R["kickDecay"],
        "KickBack": R["kickBack"], "KickPitch": R["kickPitch"], "ReloadDown": R["reloadDown"], "ReloadPitch": R["reloadPitch"],
        "ReloadRoll": R["reloadRoll"], "OutAt": R["magOut"]["at"], "OutDown": R["magOut"]["down"], "InAt": R["magIn"]["at"],
        "InFrom": R["magIn"]["from"], "InOver": R["magIn"]["over"], "ClickAt": R["magIn"]["click"], "DropSpread": D["spread"],
        "DropDownSpeed": D["down"], "DropSpin": D["spin"], "Gravity": D["gravity"], "DropRest": D["rest"],
        "HoleSize": H["size"], "HoleLife": H["life"], "HoleFade": H["fade"], "MaxHoles": int(H["max"]), "HoleMaterial": mats["hole"],
        "ShotSound": sounds_["Shot"], "MagOutSound": sounds_["MagOut"], "MagInSound": sounds_["MagIn"], "ClatterSound": sounds_["Clatter"],
        "ClickSound": sounds_["Click"], "Volume": master, "Attenuation": ASSETS.load_asset(ATTENUATION),
        "Ammo": int(R["mag"]), "Reload": -1.0, "TrigAt": -10.0,
        "DropVel": [u.Vector()] * n, "DropTurn": [0.0] * n, "DropFloor": [0.0] * n, "DropAge": [0.0] * n,
        "DropDown": [False] * n, "DropLive": [False] * n,
    })
    if C["texts"]["name"] != "AK-47:an":
        raise RuntimeError("rifle.js renamed the rifle: check the words")
    return len([a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)])


def build(check=False):
    C = contract()
    rows = json.loads(MEASUREMENTS.read_text(encoding="utf-8"))["interaction"]["storage"]
    row = next((x for x in rows if x["id"] == DRAWER), None)
    if not row:
        raise RuntimeError(f"No storage row {DRAWER}: re-export")
    stamp = hashlib.sha256(json.dumps(C, sort_keys=True).encode() + json.dumps(row, sort_keys=True).encode())
    for path in (Path(__file__), Path(lift_audio.__file__)):
        stamp.update(path.read_bytes().replace(b"\r\n", b"\n"))
    digest = stamp.hexdigest()
    if check:
        cls = u.load_class(None, pp.class_path(ACTOR))
        if not cls or ASSETS.get_metadata_tag(ASSETS.load_asset(ACTOR), FLAG) != digest:
            if not (cls and tracked_assets.locked_out(ACTOR)):
                raise RuntimeError("BP_LundenRifle is missing or stale: run build_rifle.py")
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
        raise RuntimeError("Build the L1007 interaction level (build_interaction.py) before the rifle")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    every = actors.get_all_level_actors()
    current = [a for a in every if a.actor_has_tag(TAG)]
    mounts = [a for a in current if a.actor_has_tag("rifle:controller")]
    _, zone_parts = zone_copy(every)
    exact = (len(mounts) == 1 and mounts[0].actor_has_tag(digest) and mounts[0].get_class() == cls
             and all(a.is_hidden_ed() or a.get_editor_property("hidden") for a in zone_parts))
    if not exact:
        if check:
            raise RuntimeError("Level_l1007_interaction must hold the exact rifle: run build_rifle.py")
        for actor in current:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the old rifle")
        placed = place(actors, cls, C, door_cls, mats, made, sounds_, row, digest)
        if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
            raise RuntimeError("Could not save the rifle")
        u.log(f"LUNDEN_RIFLE_PLACED {placed}")
        del world, current, mounts, every, zone_parts
        u.EditorLoadingAndSavingUtils.new_blank_map(False)
        u.SystemLibrary.collect_garbage()
    u.log(f"LUNDEN_RIFLE_OK digest={digest[:16]} check={check}")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
