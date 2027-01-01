"""#2714: the Nerf blasters' darts and the Nerf target (src/toys.js Darts / Blaster, src/nerf.js stepNerf, src/target.js Target).

    run-python.ps1 tools/unreal-engine/python/build_nerf.py [--check]

nerf-params.json (export-nerf.mjs, from the web's own modules) gives the dart, the muzzle, the recoil, the target and its
score. The blasters and the pegboard are the exported loose things of Sovrum 2 (export-nerf.js); this builder puts into the
kvarteret Interaction level the target (the ring board on its stand, the score board on its post, at TARGET's spot on the east
landing, all parts under one root that rises and sinks), eight darts (a blue foam body and its orange tip) and one
BP_LundenNerf:
  FireHeld(Held, HasHeld) -> Used   BPC_LundenHand.TryFlashlightClick (a click / the pad's RT, nerf_hand.py): a blaster in the
                                    hand fires a dart (Blaster.onUse: 0.3 m ahead of the blaster along the view, 0.03 up), the
                                    shot sound, the recoil (Blaster.tick); the blaster's cooldown.
  UseTarget(Hit) -> Used            BPC_LundenHand.TryUse: E on the target clears its score (Target.reset), with the click.
  every frame                       each dart's flight (stepNerf at the frame's step, its floor nerfFloor), what it meets: the
                                    target's face scores (Target.points: ring x distance bonus; "+N" badge, the pling higher
                                    for a bullseye, the board's "Poäng" / "Bästa skott"), any other surface stops it with the
                                    splat and a paint splash in the blaster's colour (#3061, marks.js Marks.add / update) and it
                                    drops; the target rises while a blaster is in the hand and sinks otherwise (Target.update,
                                    0.6 s smoothstep), hidden when down, and its splashes go when it sinks (Marks.dropUnder).
Paint splashes (#3061): a deferred decal (M_LundenNerfSplash, the web's TEXTURES.splash drawn once) per splash, in the dart's
colour, MARKS.kinds.splash.size x 0.75-1.25 at a random turn, for its life and faded over MARKS.fade s (the decal's own fade);
at most MARKS.max, the oldest goes. On the target (attached to it) at Darts.impact's smaller size on the face. Not on a
thing that moves (an actor whose root is movable: doors, loose things; marks.js `moving`), and no edge-overhang check
(Marks.fits): a decal projects onto what lies under it.
The score (total, best, hits) is kept in the SaveGame slot LundenNerfTarget (the web's localStorage lunden.target).
The move (#3062, src/targetmove.js): after every TARGET.moveEvery board points (AdvanceTarget) the target picks one of the
inspected park spots TARGET.moveDist +- moveSlack m from where it stands (none: home), turned to face the shooter; it sinks at
the old spot, its paint marks go, and it rises at the new one (Target.move / place / update; no scoring while it travels). As on
the web the spot is not saved: a new game starts at home. In a shared room (#3242, nerf_shared.py) AdvanceTarget sends
`shared tg pts v` to the launcher and ReadShared applies the room's `tg` row (quiet on welcome, animated on higher v).
The day score (#3062, src/targetscore.js creditTarget): each hit adds TARGET_SCORE.perPoint game points per board point,
at most perDay a local calendar day (TargetScore, TargetDay, TargetDayPts in the same SaveGame slot), and the statistics
counter `target` counts every board point (stats.js, BPC_LundenStats.Bump).
Build after build_clubhouse.py and before build_hand.py.
"""

import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import zlib

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import basket_flight as v
import lift_audio
import nerf_audio
import nerf_shared
import weapons_shared  # #3079: the other weapons in shared fights
import peer_torch  # #3079: the weapons another player holds (ARMED)
import wand_magic
import nerf_break  # noqa: E402  #3240
import plain_words
from plain_words import plain
import bow_archery
import player_parts as pp
import tracked_assets
from build_clubhouse import LEVEL, PROJECT, material
from build_drawings import ensure_asset, save
from build_network_peers import local_value
from build_stats import count_function

PARAMS = Path(__file__).resolve().parents[1] / "nerf-params.json"
AUDIO_PARAMS = Path(__file__).resolve().parents[1] / "audio-params.json"
FOLDER = "/Game/Lunden/Nerf"
ACTOR = FOLDER + "/BP_LundenNerf"
SAVEGAME = FOLDER + "/SG_LundenNerfTarget"
FACE_TEXTURE = FOLDER + "/T_LundenNerfTargetFace"
FACE_MATERIAL = FOLDER + "/M_LundenNerfTargetFace"
SPLASH_TEXTURE = FOLDER + "/T_LundenNerfSplash"
SPLASH_MATERIAL = FOLDER + "/M_LundenNerfSplash"
GROUND_DEPTH = 5000.0  # cm: how far under a muzzle NerfFloor looks for the ground (#3241; deeper than any outdoor drop)
SPLASH_DEPTH = 3.0  # cm: half the decal box along the surface normal (*guess*: enough for a dart's hit point on a curved face)
SOUNDS = FOLDER + "/Audio"
EFFECTS = "/Game/Lunden/Audio/SC_LundenEffects"
ATTENUATION = "/Game/Lunden/Audio/ATT_LundenWindowWind"  # (window_audio.py: the web panner's inverse model, ref 1.2 m)
BADGE = "/Game/Lunden/Basketball/WBP_LundenBasketBadge"  # (the web's stats.js badge line, build_basketball.py)
FLAG = "Lunden.Nerf"
TAG = "nerf:2714"
SPARK_TAG = "nerf:spark"  # #3063: the wands' sparkles (wand_magic.py)
BOW_TAG = "nerf:bow"  # #3065: the arrows and the bow's string (bow_archery.py)
WEAPON_TAG = "nerf:weapons"  # #3079: the others' streaks and balls (weapons_shared.py)
ARROW_MESH = "/Game/Lunden/Generated/l1007/StaticMeshes/furn_bow_arrow"  # (export-bow.js: the spare arrow, imported with l1007)
STAR_TEXTURE = FOLDER + "/T_LundenWandStar"
STAR_MATERIAL = FOLDER + "/M_LundenWandStar"
SPARK_MATERIAL = FOLDER + "/M_LundenWandSpark"
FLY_TEXTURE = FOLDER + "/T_LundenWandButterfly"  # #3245: the magic butterflies (wand_magic.py)
FLY_MATERIAL = FOLDER + "/M_LundenWandButterfly"
FLY_MESH = FOLDER + "/SM_LundenWandButterfly"
SLOT = "LundenNerfTarget"
BADGE_SECONDS = 2.6  # (stats.js badge, as the basketball's)
ASSETS, BP, MEL = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.MaterialEditingLibrary
K, S, A, UMG = "KismetSystemLibrary:", "KismetStringLibrary:", "KismetArrayLibrary:", "/Script/UMG."
OBJECT = BP.get_object_reference_type(u.Actor.static_class())
COLOR = BP.get_struct_type(u.LinearColor.static_struct())
DECAL = BP.get_object_reference_type(u.DecalComponent.static_class())
HAND = "/Game/Lunden/Player/BPC_LundenHand"


def params():
    P = json.loads(PARAMS.read_text(encoding="utf-8"))
    if P.get("formatVersion") != 1 or P.get("kind") != "lunden-nerf-params":
        raise RuntimeError(f"{PARAMS}: not a version 1 nerf-params.json (run export-nerf.mjs)")
    for key, sha in nerf_audio.TRANSCRIBED.items():
        if P["sounds"][key]["sha256"] != sha:
            raise RuntimeError(f"src/audio.js sfx.{key} changed: re-transcribe it in nerf_audio.py, then update TRANSCRIBED")
    for key, sha in COMBAT_TRANSCRIBED.items():
        if P["combat"][key]["sha256"] != sha:
            raise RuntimeError(f"The web's combat.js / nerf.js {key} changed: re-transcribe it in nerf_shared.py, then update COMBAT_TRANSCRIBED")
    for key, sha in bow_archery.SOUNDS.items():  # (#3065: the bow's thwip)
        if P["sounds"][key]["sha256"] != sha:
            raise RuntimeError(f"The web's sfx.{key} changed: re-transcribe it in bow_archery.py, then update SOUNDS")
    for key, sha in {**TRANSCRIBED, **wand_magic.TRANSCRIBED, **bow_archery.TRANSCRIBED}.items():  # (#3063: the wands' bodies in wand_magic.py; #3065 the bow's)
        if P["bodies"][key]["sha256"] != sha:
            raise RuntimeError(f"The web's {key} changed: re-transcribe it in build_nerf.py, then update TRANSCRIBED")
    return P


# the web bodies this file transcribes (nerf-params.json bodies); a changed body fails the build until re-transcribed
TRANSCRIBED = {
    "stepNerf": "092f61a2eab2d1070ed53bcd4df79798d25449778bbb2386ad9a1c20aaabb3b2",
    "nerfFloor": "af013c6a1082b764d13cc5d7f2cc6318d58c19187329742bd79271eadad91cf7",
    "Darts.fire": "4dda063e19d916d038b8df9656c34cbc3f79c4d2b539b535d6c8f062e6e5c9b0",
    "Darts.update": "540dbeaaea90a72d07a1ce8f38be87b22f2d1d36dc6bc0596c08916eb917df77",
    "Darts.impact": "da7c5d37188e055f009c73a294bf3d306f24c737a764e2ab4f7f2002185a188d",
    "Blaster.onUse": "3eeebca9a8d31caa3782bcef59d615a48e050bb8b70e4d0a744a625601bfcc69",
    "Target.points": "39f4ada7a0bc63d0774d950f96b9a6dd7134b0ad453b91f1bc053b774912acca",
    "Target.hit": "6153b8e75dd8cff00d7b46d5b7e8ad3c8c81ef839b0d3423dc0b2a22bdc0bc56",
    "Target.reset": "e72aed1b4164d82585889309c382a513cd54c40b0f06f5c5cce6f28c43452418",
    "Target.update": "e8ebd0574b667b55143d841b6c797342b9c59807b26d9ffedf52ef2a9d57444e",
    "Target.draw": "aeebf768bbf575f0562ba16b674c7f4e6977347cc341911cfb710d5523093362",
    "Target.move": "c399b16a7cc98bc8968f0fb7e915b25520e6b03f79ed60056542804da1dd2847",
    "Target.place": "cdbed4ae571cc1a4ef951676a48af7b576a4acce90a3a821a5ff73cdeaf19593",
    "chooseTargetSpot": "2d746035432f5d86a67a4e7ce8526ad59f591580453b7ef9084272ccf5fdb2b5",
    "advanceTarget": "bcf2c5ec5f134a46d0adceebe7571882bf07404b306e6b7aff0cf258c1747f52",
    "facesShooter": "b5f06efd154427279b420f959c9fd4b3fd14b1331d469bf9fa5c62bcaa888cea",
    "creditTarget": "f515a79fe49d020f253c4699150a3e8d94e6f2165d28087f2471ecd3c3ad92da",
    "targetScoreOf": "ef5e26e68ba90ce75fe53fb1c7ff91f07e9b283c8f78e08eb1f4ccd9ef1481f1",
    "localDay": "a87a779a0352971997f9d3c4a7a5a211c09376078c4b41d3d2eec105e9158c51",
    "Marks.add": "4f897e38c422c57a63e551655f959e72c22a9990ec44a521709522bf6fb38392",
    "Marks.update": "6a585923e22f7f21c72e7cd700aa9948031ad56146ebb05393fac7a6f7108dbb",
}


# #2715: the web's fight code nerf_shared.py transcribes (nerf-params.json combat)
COMBAT_TRANSCRIBED = {
    "fire": "9796eaa7a0562cb4feecbc2040dc5aed09dcdf0c8153a3acf4dc33860c1af1e4",
    "remote": "8866697a836124e241a7125377a7c25afbf374c5b6e9671edcbf143bfb924d1a",
    "hit": "e10067e25dfc12ff1814dff4713356046ab123405ea88ec685211cfa0ad79636",
    "hurt": "141334d7b9603c539af79731b9011451691d5a933ba0ede38e880411b120c128",  # (#3476: onDie also gets the shooter; here OnHurtBy has it)
    "nerfBodyContact": "94dcd18d1739e10d5bc0b2ea21eaf6dea101b8f9c95f283cf86ce495f13db468",
    "aim": "894c1df0128fc89aec8c3ec90f69dcf09f70f5a8a8aa0f421fa58796a21f1646",  # (#3079: weapons_shared.py)
}


# ---------- the target's geometry: src/target.js, in the target's own frame (web metres, its face towards local −z) ----------

def web_to_unreal(p):
    return [p[0] * 100, p[2] * 100, p[1] * 100]


class Frame:
    """The target group's transform: at (T.x, ground, T.z), turned T.rot degrees about y (three.js)."""

    def __init__(self, T, ground):
        self.T, self.ground, self.th = T, ground, math.radians(T["rot"])

    def point(self, lx, ly, lz, ground=True):
        c, s = math.cos(self.th), math.sin(self.th)
        return web_to_unreal([self.T["x"] + lx * c + lz * s, (self.ground if ground else 0) + ly, self.T["z"] - lx * s + lz * c])

    def axis(self, lx, ly, lz):
        """a direction (unit length when the input is): the turn only, no metres-to-cm scale"""
        c, s = math.cos(self.th), math.sin(self.th)
        x, y, z = lx * c + lz * s, ly, -lx * s + lz * c
        return [x, z, y]


def euler_axes(rx, rz):
    """three.js Euler (rx, 0, rz) in XYZ order: the part's local x, y, z axes in the group frame."""
    cx, sx, cz, sz = math.cos(rx), math.sin(rx), math.cos(rz), math.sin(rz)
    # R = Rx(rx) * Rz(rz)
    m = [[cz, -sz, 0], [cx * sz, cx * cz, -sx], [sx * sz, sx * cz, cx]]
    return [[m[r][c] for r in range(3)] for c in range(3)]


def parts(T):
    """[shape, centre (group-local), axes (x, y, z) group-local, size along those axes, colour] after Target's constructor."""
    ident = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    out = []
    for s in (-1, 1):
        out.append(("box", [s * 0.32, (T["y"] + 0.5) / 2 - 0.05, 0.08], euler_axes(0, s * 0.06), [0.05, T["y"] + 0.5, 0.05], 0x9a7448))
    out.append(("box", [0, (T["y"] + 0.2) / 2 - 0.08, 0.45], euler_axes(-0.35, 0), [0.05, T["y"] + 0.2, 0.05], 0x9a7448))
    # the straw backing: a cylinder rotateX(pi/2): its axis along local z
    out.append(("cylinder", [0, T["y"], 0.03], [[1, 0, 0], [0, 0, -1], [0, 1, 0]], [2 * (T["r"] + 0.03), 2 * (T["r"] + 0.03), 0.06], 0xcdb37a))
    out.append(("box", [-0.68, 0.42, 0.08], ident, [0.04, 0.85, 0.04], 0x9a7448))
    out.append(("box", [-0.68, 0.8, 0.055], ident, [0.5, 0.25, 0.004], 0x2c3a2e))  # the score board (PlaneGeometry 0.5 x 0.25)
    return out


def face_png(path, rings, size=256):
    """src/target.js faceTexture: the rings from the outside in, yellow / red / white, thin dark lines; transparent outside."""
    colours = ["#ffd21a", "#ffd21a", "#d8252b", "#f4f1ea", "#d8252b", "#f4f1ea"]
    rgb = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in colours]
    n, half, rows = len(rings), size / 2, []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            d = math.hypot(x + 0.5 - half, y + 0.5 - half) / half
            if d >= 1:
                row += bytes((0, 0, 0, 0))
                continue
            i = min(n - 1, int(d * n))
            edge = abs(d * n - round(d * n)) * half / n < 0.75 and round(d * n) > 0
            c = (34, 34, 34) if edge else rgb[i] if i < len(rgb) else (244, 241, 234)
            row += bytes((*c, 255))
        rows.append(bytes(row))
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)  # noqa: E731
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b"")
    path.write_bytes(png)


def import_file(path, folder, name):
    task = u.AssetImportTask()
    for field, value in {"filename": str(path), "destination_path": folder, "destination_name": name,
                         "automated": True, "replace_existing": True, "save": False}.items():
        task.set_editor_property(field, value)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset = ASSETS.load_asset(folder + "/" + name)
    if not asset:
        raise RuntimeError(f"Could not import {path}")
    return asset


def face_material(P, stamp):
    mat = ASSETS.load_asset(FACE_MATERIAL) if ASSETS.does_asset_exist(FACE_MATERIAL) else None
    if mat and ASSETS.get_metadata_tag(mat, FLAG) == stamp:
        return mat
    staging = PROJECT / "Saved" / "LundenNerf"
    staging.mkdir(parents=True, exist_ok=True)
    png = staging / "T_LundenNerfTargetFace.png"
    face_png(png, P["target"]["rings"])
    tex = import_file(png, FOLDER, FACE_TEXTURE.rsplit("/", 1)[1])
    tex.set_editor_property("srgb", True)
    save(tex)
    if mat is None:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(FACE_MATERIAL.rsplit("/", 1)[1], FOLDER, u.Material, u.MaterialFactoryNew())
    else:
        MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("two_sided", False)
    sample = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -400, 0)
    sample.set_editor_property("texture", tex)
    MEL.connect_material_property(sample, "RGB", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(sample, "A", u.MaterialProperty.MP_OPACITY_MASK)
    rough = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -400, 300)
    rough.set_editor_property("r", 0.9)
    MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(mat)
    ASSETS.set_metadata_tag(mat, FLAG, stamp)
    save(mat)
    return mat


def splash_png(path, n=64, seed=3061):
    """src/marks.js TEXTURES.splash: a white disc (r 0.2 n) and nine drops (0.18-0.4 n out, r 0.03-0.09 n) on transparent,
    drawn once with a fixed seed (the web draws it once per page); 4x4 supersampled edges."""
    import random
    rng = random.Random(seed)
    blobs = [(n / 2, n / 2, n * 0.2)]
    for _ in range(9):
        a, d, r = rng.random() * math.pi * 2, n * (0.18 + rng.random() * 0.22), n * (0.03 + rng.random() * 0.06)
        blobs.append((n / 2 + math.cos(a) * d, n / 2 + math.sin(a) * d, r))
    rows = []
    for y in range(n):
        row = bytearray([0])
        for x in range(n):
            inside = sum(any((x + (i + .5) / 4 - bx) ** 2 + (y + (j + .5) / 4 - by) ** 2 <= br * br for bx, by, br in blobs)
                         for i in range(4) for j in range(4))
            row += bytes((255, 255, 255, round(255 * inside / 16)))
        rows.append(bytes(row))
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)  # noqa: E731
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0)) +
                     chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def splash_material(stamp):
    """A deferred decal: the dart's colour (parameter Color) where the splash's alpha is, faded by the decal's lifetime."""
    mat = ASSETS.load_asset(SPLASH_MATERIAL) if ASSETS.does_asset_exist(SPLASH_MATERIAL) else None
    if mat and ASSETS.get_metadata_tag(mat, FLAG) == stamp:
        return mat
    staging = PROJECT / "Saved" / "LundenNerf"
    staging.mkdir(parents=True, exist_ok=True)
    png = staging / "T_LundenNerfSplash.png"
    splash_png(png)
    tex = import_file(png, FOLDER, SPLASH_TEXTURE.rsplit("/", 1)[1])
    tex.set_editor_property("srgb", True)
    save(tex)
    if mat is None:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(SPLASH_MATERIAL.rsplit("/", 1)[1], FOLDER, u.Material, u.MaterialFactoryNew())
    else:
        MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    sample = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -600, 0)
    sample.set_editor_property("texture", tex)
    colour = MEL.create_material_expression(mat, u.MaterialExpressionVectorParameter, -600, -250)
    colour.set_editor_property("parameter_name", "Color")
    colour.set_editor_property("default_value", u.LinearColor(0.02, 0.15, 1, 1))
    MEL.connect_material_property(colour, "RGB", u.MaterialProperty.MP_BASE_COLOR)
    life = MEL.create_material_expression(mat, u.MaterialExpressionDecalLifetimeOpacity, -600, 300)
    opacity = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -250, 150)
    MEL.connect_material_expressions(sample, "A", opacity, "A")
    MEL.connect_material_expressions(life, "", opacity, "B")
    MEL.connect_material_property(opacity, "", u.MaterialProperty.MP_OPACITY)
    rough = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -250, 400)
    rough.set_editor_property("r", 0.9)  # (the web's Lambert: no highlight)
    MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(mat)
    ASSETS.set_metadata_tag(mat, FLAG, stamp)
    save(mat)
    return mat


def sounds(stamp):
    """The baked waves (Effects class; the click is the lift buttons' same sfx.click)."""
    effects = ASSETS.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    staging = PROJECT / "Saved" / "LundenNerf"
    staging.mkdir(parents=True, exist_ok=True)
    made = {}
    for key, samples in (("Shot", nerf_audio.nerf), ("PlingBull", lambda: nerf_audio.pling(2)), ("Pling", lambda: nerf_audio.pling(1.2)),
                         ("Splat", nerf_audio.splat), ("Click", lambda: lift_audio.bake("Click")),
                         ("PlayerHit", nerf_audio.player_hit), ("PlingWand", lambda: nerf_audio.pling(1)),  # (#3063: the wands' pling, pitched at play)
                         ("Thwip", bow_archery.thwip), ("ShatterChina", nerf_break.shatter),
                         ("ShatterGlass", nerf_break.shatter_glass)):  # (#3240)  # (#3065: the bow's loose)
        name = "SW_LundenNerf" + key
        path = f"{SOUNDS}/{name}"
        sound = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
        if not sound or ASSETS.get_metadata_tag(sound, FLAG) != stamp:
            wav = staging / (name + ".wav")
            nerf_audio.write(wav, samples())
            sound = import_file(wav, SOUNDS, name)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("sound_class_object", effects)
            ASSETS.set_metadata_tag(sound, FLAG, stamp)
            save(sound)
        made[key] = sound
    return made


SAVED = {"Total": pp.INT, "Best": pp.INT, "Hits": pp.INT, "TargetScore": pp.REAL, "TargetDay": pp.STRING, "TargetDayPts": pp.REAL}


def savegame():
    if ASSETS.does_asset_exist(SAVEGAME):
        bp = ASSETS.load_asset(SAVEGAME)
        if {str(n) for n in BP.list_member_variable_names(bp)} >= set(SAVED):
            return bp.generated_class()
    else:
        bp = BP.create_blueprint_asset_with_parent(SAVEGAME, u.SaveGame.static_class())
    pp.variables(bp, SAVED)  # (#3062 adds the day score's fields to an older asset)
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


# ---------- BP_LundenNerf ----------

def aget(g, name, i):
    return g.item(g.get(name), i)


def aset(g, name, i, value):
    g.run(A + "Array_Set", TargetArray=g.get(name), Index=i, Item=value, bSizeToFit=False)


def variables(sg_class, badge_class):
    vecs, reals, bools = pp.array(pp.VEC), pp.array(pp.REAL), pp.array(pp.BOOL)
    snd = BP.get_object_reference_type(u.SoundBase.static_class())
    return {
        # constants (instance-editable, set by install from nerf-params.json)
        "Speed": pp.REAL, "Gravity": pp.REAL, "Range": pp.REAL, "Floors": reals, "FloorSplit": pp.REAL, "Muzzle": pp.REAL,
        "Lift": pp.REAL, "Cooldown": pp.REAL, "RecoilDecay": pp.REAL, "RecoilBack": pp.REAL, "RecoilPitch": pp.REAL,
        "Rings": pp.array(pp.INT), "RangeUpTo": reals, "RangeBonus": pp.array(pp.INT), "Radius": pp.REAL,
        "RiseSeconds": pp.REAL, "Depth": pp.REAL, "Ground": pp.REAL, "FaceCentre": pp.VEC, "FaceNormal": pp.VEC,
        "BoardWords": pp.array(pp.STRING), "BadgeWords": pp.STRING, "Volume": pp.REAL,
        "Darts": pp.array(OBJECT), "Tips": pp.array(OBJECT), "TargetRoot": OBJECT, "TargetParts": pp.array(OBJECT),
        "Raisers": pp.array(OBJECT),  # #3069: other weapons that raise the target while held (the rifle adds itself)
        "BoardLines": pp.array(BP.get_object_reference_type(u.TextRenderActor.static_class())), "BlasterTags": pp.array(pp.NAME), "Blasters": pp.array(OBJECT),
        "ShotSound": snd, "PlingBullSound": snd, "PlingSound": snd, "SplatSound": snd, "ClickSound": snd,
        "Attenuation": BP.get_object_reference_type(u.SoundAttenuation.static_class()),
        # state
        "DPos": vecs, "DVel": vecs, "DFrom": vecs, "DFloor": reals, "DTravel": reals, "DFlying": bools, "DSpent": bools, "DRemote": bools, "DBorn": reals,
        "Next": pp.INT, "LastFire": pp.REAL, "Kick": pp.REAL, "KickActor": OBJECT, "KickBase": pp.VEC, "KickPitch": pp.REAL,
        "K": pp.REAL, "Total": pp.INT, "Best": pp.INT, "Hits": pp.INT, "Ignore": pp.array(OBJECT),
        # #3062: the move (TARGET.moveEvery / moveDist / moveSlack / moveSpots in web metres, their ground in cm) and its state
        "MoveEvery": pp.INT, "MoveDist": pp.REAL, "MoveSlack": pp.REAL, "SpotX": reals, "SpotZ": reals, "SpotGround": reals,
        "HomeX": pp.REAL, "HomeZ": pp.REAL, "HomeRot": pp.REAL, "HomeGround": pp.REAL, "FaceLocal": pp.VEC, "NormalLocal": pp.VEC,
        "StateX": pp.REAL, "StateZ": pp.REAL, "StateRot": pp.REAL, "TPoints": pp.INT, "TVersion": pp.INT, "Pending": pp.BOOL,
        "PendX": pp.REAL, "PendZ": pp.REAL, "PendRot": pp.REAL, "PendGround": pp.REAL, "Choices": pp.array(pp.INT), "Moves": pp.INT,
        # #3062: the day score (TARGET_SCORE)
        "PerPoint": pp.REAL, "PerDay": pp.REAL, "TargetScore": pp.REAL, "TargetDay": pp.STRING, "TargetDayPts": pp.REAL, "LastGain": pp.REAL,
        "Badge": BP.get_object_reference_type(badge_class), "BadgeT": pp.REAL, "BadgeText": pp.STRING,
        "Score": BP.get_object_reference_type(sg_class),
        # #3061: the paint splashes (MARKS)
        "SplashMaterial": BP.get_object_reference_type(u.MaterialInterface.static_class()), "SplashSize": pp.REAL, "TargetSplashSize": pp.REAL,
        "SplashLife": pp.REAL, "SplashFade": pp.REAL, "MaxMarks": pp.INT, "Colors": pp.array(COLOR), "FireColor": COLOR, "DColor": pp.array(COLOR),
        "Marks": pp.array(DECAL), "TargetMarks": pp.array(DECAL), "Surface": OBJECT,
        **nerf_shared.variables(snd, OBJECT),
        **wand_magic.variables(snd, OBJECT, COLOR, DECAL),
        **nerf_break.variables(OBJECT, snd, COLOR),  # #3240: darts break cups  # #3063: the wands
        **bow_archery.variables(snd, OBJECT),  # #3065: the bow and its arrows
        **weapons_shared.variables(OBJECT, COLOR),  # #3079: the other weapons in shared fights
        # test log
        "Shots": pp.INT, "Splats": pp.INT, "Painted": pp.INT, "LastPoints": pp.INT, "TargetHits": pp.INT, "Bullseyes": pp.INT, "Resets": pp.INT, "Asks": pp.INT,
    }


def play(g, sound, at):
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get(sound), Location=at, VolumeMultiplier=g.get("Volume"),
          AttenuationSettings=g.get("Attenuation"))


def graphs(bp, base, sg_class, badge_class):
    hand_class = pp.class_path(HAND)

    # Load / Save / Draw: the score (Target.save, draw)
    g, _ = pp.function(bp, "LoadScore")
    exists = g.branch(g.pure("GameplayStatics:DoesSaveGameExist", SlotName=SLOT, UserIndex=0))
    fresh = g.fork(exists, g.y + 300)
    fresh.set("Score", fresh.cast(fresh.pure("GameplayStatics:CreateSaveGameObject", SaveGameClass=sg_class.get_path_name()),
                                  ["CastToSaveGame"], u.SaveGame.static_class(), sg_class))
    loaded = g.pure("GameplayStatics:LoadGameFromSlot", SlotName=SLOT, UserIndex=0)
    g.set("Score", g.cast(loaded, ["CastToSaveGame"], u.SaveGame.static_class(), sg_class))
    for name in SAVED:
        g.set(name, g.get(name, sg_class.get_path_name(), g.get("Score")))

    g, _ = pp.function(bp, "SaveScore")
    g.branch(g.pure(K + "IsValid", Object=g.get("Score")))
    for name in SAVED:
        g.set(name, g.get(name), sg_class.get_path_name(), g.get("Score"))
    g.run("GameplayStatics:SaveGameToSlot", SaveGameObject=g.get("Score"), SlotName=SLOT, UserIndex=0)

    g, _ = pp.function(bp, "DrawBoard")
    for i, name in enumerate(("Total", "Best")):
        comp = g.get("TextRender", "/Script/Engine.TextRenderActor", aget(g, "BoardLines", i))
        words = g.pure(S + "Concat_StrStr", A=aget(g, "BoardWords", i), B=g.pure(S + "Conv_IntToString", InInt=g.get(name)))
        g.run("TextRenderComponent:K2_SetText", comp, Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))

    # Points(P, From) -> Points, Ring: Target.points on the face (FaceCentre, FaceNormal, Radius; cm)
    g, p = pp.function(bp, "Points", [("P", pp.VEC), ("From", pp.VEC)], [("Points", pp.INT), ("Ring", pp.INT)])
    still = g.branch(g.op("Not_PreBool", A=g.get("Pending")))  # (#3062: no scoring on a travelling board)
    g.fork(still, g.y + 300).ret(Points=0, Ring=-1)
    raised = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("K"), B=0.999))
    g.fork(raised, g.y + 300).ret(Points=0, Ring=-1)
    radial = v.f(g, "Divide", A=g.op("VSize", A=v.sub(g, p["P"], g.get("FaceCentre"))), B=g.get("Radius"))
    rings = g.get("Rings")
    ring = local_value(g, "RingIndex", pp.INT, g.op("FFloor", A=v.f(g, "Multiply", A=radial,
                                                                 B=g.op("Conv_IntToDouble", InInt=g.pure(A + "Array_Length", TargetArray=rings)))))
    outside = g.branch(g.op("Less_IntInt", A=ring, B=g.pure(A + "Array_Length", TargetArray=rings)))
    g.fork(outside, g.y + 300).ret(Points=0, Ring=-1)
    d = g.op("VSize", A=v.sub(g, p["From"], p["P"]))
    upto, i, done = g.loop(g.get("RangeUpTo"))
    body = g
    body.branch(body.op("LessEqual_DoubleDouble", A=d, B=upto))
    body.ret(Points=body.op("Multiply_IntInt", A=body.item(rings, ring), B=body.item(body.get("RangeBonus"), i)), Ring=ring)
    g = g.fork(done, g.y + 400)
    g.ret(Points=0, Ring=-1)

    move_graphs(bp, base)
    count_function(bp)  # CountStat(Key, Amount): the statistics counters `target` and `splashes` (stats.js)

    # HitTarget(P, From): Target.hit
    g, p = pp.function(bp, "HitTarget", [("P", pp.VEC), ("From", pp.VEC)], [("Points", pp.INT)])
    pts_node = g.node_of(base + "Points", P=p["P"], From=p["From"])
    pts = local_value(g, "Pts", pp.INT, pp.out(pts_node, "Points"))
    ring = local_value(g, "HitRing", pp.INT, pp.out(pts_node, "Ring"))
    g.branch(g.op("Greater_IntInt", A=pts, B=0))
    g.set("Total", g.op("Add_IntInt", A=g.get("Total"), B=pts))
    g.set("Hits", g.op("Add_IntInt", A=g.get("Hits"), B=1))
    g.set("Best", g.op("Max", A=g.get("Best"), B=pts))
    g.set("LastPoints", pts)
    g.set("TargetHits", g.op("Add_IntInt", A=g.get("TargetHits"), B=1))
    g.run(base + "SaveScore")
    g.run(base + "DrawBoard")
    g.set("BadgeText", g.pure(S + "Concat_StrStr", A=g.get("BadgeWords"), B=g.pure(S + "Conv_IntToString", InInt=pts)))
    g.set("BadgeT", BADGE_SECONDS)
    # #3062: onHit (stats.js: creditTarget, then stats.target) and sync.hit (advanceTarget)
    g.run(base + "CreditTarget", Pts=pts)
    g.run(base + "CountStat", Key="target", Amount=pts)
    g.run(base + "AdvanceTarget", Pts=pts, From=p["From"])
    bull = g.op("EqualEqual_IntInt", A=ring, B=0)
    g.set("Bullseyes", g.op("Add_IntInt", A=g.get("Bullseyes"), B=g.op("SelectInt", A=1, B=0, bPickA=bull)))
    other = g.branch(bull)
    play(g, "PlingBullSound", p["P"])
    g.ret(Points=pts)
    o = g.fork(other, g.y + 300)
    play(o, "PlingSound", p["P"])
    o.ret(Points=pts)

    # UseTarget(Hit) -> Used: E on the target (any of its parts) clears the score (Target.reset)
    g, p = pp.function(bp, "UseTarget", [("Hit", OBJECT)], [("Used", pp.BOOL)])
    mine = g.branch(g.op("BooleanAND", A=g.pure(K + "IsValid", Object=p["Hit"]),
                         B=g.pure(A + "Array_Contains", TargetArray=g.get("TargetParts"), ItemToFind=p["Hit"])))
    g.fork(mine, g.y + 300).ret(Used=False)
    g.set("Total", 0)
    g.set("Best", 0)
    g.set("Hits", 0)
    g.set("Resets", g.op("Add_IntInt", A=g.get("Resets"), B=1))
    g.run(base + "SaveScore")
    g.run(base + "DrawBoard")
    play(g, "ClickSound", g.get("FaceCentre"))
    g.ret(Used=True)

    # FindBlasters: the exported blasters (the actors tagged with their carry ids, as the basketball's BallTag)
    g, _ = pp.function(bp, "FindBlasters")
    g.run(A + "Array_Clear", TargetArray=g.get("Blasters"))
    tag, _, done = g.loop(g.get("BlasterTags"))
    body = g
    found = body.pure("GameplayStatics:GetAllActorsWithTag", Tag=tag, result="OutActors")
    body.branch(body.op("Greater_IntInt", A=body.pure(A + "Array_Length", TargetArray=found), B=0))
    body.run(A + "Array_Add", TargetArray=body.get("Blasters"), NewItem=body.item(found, 0))

    # Show(Index, Visible) / PlaceDart(Index, Flat): the dart's body along its flight and its tip behind it (the web's lookAt
    # turns the dart's +z along the velocity, and its tip sits at local z -0.041: behind, kept as on the web)
    g, p = pp.function(bp, "Show", [("Index", pp.INT), ("Visible", pp.BOOL)])
    for name in ("Darts", "Tips"):
        g.run("Actor:SetActorHiddenInGame", target=aget(g, name, p["Index"]), bNewHidden=g.op("Not_PreBool", A=p["Visible"]))

    g, p = pp.function(bp, "PlaceDart", [("Index", pp.INT), ("Flat", pp.BOOL)])
    vel = aget(g, "DVel", p["Index"])
    vx, vy, _ = v.brk(g, vel)
    level = v.vec(g, vx, vy, 0)
    level = g.op("SelectVector", A=v.vec(g, 1, 0, 0), B=level, bPickA=g.op("Less_DoubleDouble", A=g.op("VSize", A=level), B=1e-3))
    axis = local_value(g, "Axis", pp.VEC, g.op("Normal", A=g.op("SelectVector", A=level, B=vel, bPickA=p["Flat"]), Tolerance=1e-8))
    rot = local_value(g, "Turn", pp.ROT, g.op("MakeRotFromZ", Z=axis))
    pos = aget(g, "DPos", p["Index"])
    g.run("Actor:K2_SetActorLocationAndRotation", target=aget(g, "Darts", p["Index"]), NewLocation=pos, NewRotation=rot, bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorLocationAndRotation", target=aget(g, "Tips", p["Index"]), NewLocation=v.sub(g, pos, v.mul(g, axis, 4.1)),
          NewRotation=rot, bSweep=False, bTeleport=True)

    # NerfFloor(From) -> Floor: nerfFloor (#3241): Övre plan above its split, else the lower of Entréplan's floor and the
    # ground under the muzzle (the web's groundY there; here the first Visibility surface straight below, past the darts,
    # the pawn and the blasters), so a dart shot from the river park, ~3 m under the courtyard, flies
    g, p = pp.function(bp, "NerfFloor", [("From", pp.VEC)], [("Floor", pp.REAL)])
    fx, fy, fz = v.brk(g, p["From"])
    upper = g.branch(g.op("LessEqual_DoubleDouble", A=fz, B=g.get("FloorSplit")))
    g.fork(upper, g.y + 300).ret(Floor=g.item(g.get("Floors"), 1))
    node = g.node_of(K + "LineTraceSingle", Start=p["From"], End=v.vec(g, fx, fy, v.f(g, "Subtract", A=fz, B=GROUND_DEPTH)),
                     TraceChannel="TraceTypeQuery1", bTraceComplex=False, ActorsToIgnore=g.get("Ignore"), bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(node, "OutHit"))
    _, _, gz = v.brk(g, pp.out(hit, "ImpactPoint"))
    ground = g.op("SelectFloat", A=gz, B=1e9, bPickA=pp.out(node, "ReturnValue"))
    g.ret(Floor=g.op("FMin", A=g.item(g.get("Floors"), 0), B=ground))

    # Fire(From, Dir): Darts.fire
    g, p = pp.function(bp, "Fire", [("From", pp.VEC), ("Dir", pp.VEC)])
    count = g.pure(A + "Array_Length", TargetArray=g.get("Darts"))
    i = local_value(g, "Slot", pp.INT, g.op("Percent_IntInt", A=g.get("Next"), B=count))
    g.set("Next", g.op("Add_IntInt", A=g.get("Next"), B=1))
    floor = local_value(g, "ShotFloor", pp.REAL, pp.out(g.node_of(base + "NerfFloor", From=p["From"]), "Floor"))
    aset(g, "DPos", i, p["From"])
    aset(g, "DFrom", i, p["From"])
    aset(g, "DVel", i, v.mul(g, p["Dir"], g.get("Speed")))
    aset(g, "DFloor", i, floor)
    aset(g, "DTravel", i, 0.0)
    aset(g, "DFlying", i, True)
    aset(g, "DSpent", i, False)
    aset(g, "DRemote", i, False)
    aset(g, "DColor", i, g.get("FireColor"))
    g.run(base + "Show", Index=i, Visible=True)
    g.run(base + "PlaceDart", Index=i, Flat=False)
    g.set("Shots", g.op("Add_IntInt", A=g.get("Shots"), B=1))

    nerf_shared.graphs(bp, base)  # #2715: Foes, Meets, PredictTarget, SendShot, FireRemote, OnHit, OnHurt
    weapons_shared.aim_graphs(bp, base)  # #3079: RangeOf, AimStraight, AimSaber, AimArc, ShareShot

    nerf_break.declare(bp)  # #3240: ShotCup, called by the wands' Magic (filled by nerf_break.graphs below)
    wand_magic.graphs(bp, base, DECAL)  # #3063: FindWands, SparkBegin, Burst, SparkStep, Star, StarOn, Magic, Wave, WandFrame
    bow_archery.graphs(bp, base)  # #3065: FindBow, ArrowBegin, PlaceArrow, FireArrow, ArrowStep, BowLoose, BowTrigger, BowUse, BowString, BowFrame
    weapons_shared.remote_graphs(bp, base)  # #3079: Streak, FireRemoteWeapon, WeaponsFrame

    # FireHeld(Held, HasHeld) -> Used: Blaster.onUse (#3063: a wand in the hand waves, Wand.onUse)
    g, p = pp.function(bp, "FireHeld", [("Held", OBJECT), ("HasHeld", pp.BOOL)], [("Used", pp.BOOL)])
    g.set("Asks", g.op("Add_IntInt", A=g.get("Asks"), B=1))  # (test log: every click with something in the hand)
    g.branch(p["HasHeld"])
    blaster = g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("Blasters"), ItemToFind=p["Held"]))
    w = g.fork(blaster, g.y + 300)
    bow = w.node_of(base + "BowTrigger", Held=p["Held"])  # #3065: the bow in the hand draws (Bow.trigger)
    drawn = w.branch(w.op("Not_PreBool", A=pp.out(bow, "Used")))
    w.fork(drawn, w.y + 600).ret(Used=True)
    not_wand = w.branch(w.pure(A + "Array_Contains", TargetArray=w.get("Wands"), ItemToFind=p["Held"]))
    w.ret(Used=pp.out(w.node_of(base + "Wave", Held=p["Held"], Speed=0.0), "Used"))
    w.fork(not_wand, w.y + 300).ret(Used=False)
    now = g.pure("GameplayStatics:GetTimeSeconds")
    ready = g.branch(g.op("GreaterEqual_DoubleDouble", A=v.f(g, "Subtract", A=now, B=g.get("LastFire")), B=g.get("Cooldown")))
    g.fork(ready, g.y + 300).ret(Used=True)  # (a click within the cooldown is the blaster's, not a put-down)
    g.set("LastFire", now)
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    dir_ = local_value(g, "Ahead", pp.VEC, g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", camera)))
    at = local_value(g, "At", pp.VEC, g.pure("Actor:K2_GetActorLocation", target=p["Held"]))
    from_ = v.add(g, at, v.mul(g, dir_, g.get("Muzzle")))
    aim = g.op("Normal", A=v.add(g, dir_, v.vec(g, 0, 0, g.get("Lift"))), Tolerance=1e-8)
    # (the blaster's colour, TOYS.nerf.colors[i]: the paint of its splashes)
    which = g.op("FMax", A=0, B=g.op("Conv_IntToDouble", InInt=g.pure(A + "Array_Find", TargetArray=g.get("Blasters"), ItemToFind=p["Held"])))
    g.set("FireColor", g.item(g.get("Colors"), g.op("Min", A=g.op("FTrunc", A=which),
                                                    B=g.op("Subtract_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Colors")), B=1))))
    g.run(base + "Fire", From=from_, Dir=aim)
    g.run(base + "SendShot", From=from_, Dir=aim)  # #2715: one message for the others in a fight (combat.js fire)
    play(g, "ShotSound", at)
    # the recoil (Blaster.tick): from the pose the hand gave it
    same = g.branch(g.op("Not_PreBool", A=g.op("EqualEqual_ObjectObject", A=g.get("KickActor"), B=p["Held"])))
    root = g.pure("Actor:K2_GetRootComponent", target=p["Held"])
    g.set("KickActor", p["Held"])
    g.set("KickBase", g.get("RelativeLocation", "/Script/Engine.SceneComponent", root))
    g.set("KickPitch", pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.get("RelativeRotation", "/Script/Engine.SceneComponent", root)), "Pitch"))
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(same, pp.inp(join, "execute"))
    g.set("Kick", 1.0)
    g.ret(Used=True)

    paint_graphs(bp, base)
    nerf_shared.read_graph(bp, base)  # #2715, #3242: SpotGroundAt, OnTarget, ReadShared, ExpireRemote (after paint_graphs for DropTargetMarks)
    nerf_break.graphs(bp, base, DECAL, aget, aset, play)  # #3240: CupOnPath, BreakCup, ShardStep

    # Impact(Index, Point, Normal, OnFace, Old): Darts.impact (the face scores; anything else splats; both bounce off and fall)
    g, p = pp.function(bp, "Impact", [("Index", pp.INT), ("Point", pp.VEC), ("Normal", pp.VEC), ("OnFace", pp.BOOL)])
    i = p["Index"]
    aset(g, "DSpent", i, True)
    face = g.branch(p["OnFace"])
    g.run(base + "HitTarget", P=p["Point"], From=aget(g, "DFrom", i))
    g.run(base + "PaintTarget", Point=p["Point"], Normal=p["Normal"], Index=i, Size=g.get("TargetSplashSize"))
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    other = g.fork(face, g.y + 300)
    other.set("Splats", other.op("Add_IntInt", A=other.get("Splats"), B=1))
    other.run(base + "Paint", Point=p["Point"], Normal=p["Normal"], Index=i)
    other.run(base + "CountStat", Key="splashes", Amount=1)  # #2876: main.js toys.darts.onSplash = () => bump('splashes')
    pp.link(other.exec, pp.inp(join, "execute"))
    play(g, "SplatSound", p["Point"])
    aset(g, "DPos", i, v.add(g, p["Point"], v.mul(g, p["Normal"], 3)))
    aset(g, "DVel", i, v.mul(g, p["Normal"], 60))

    # Step(Index, Dt): stepNerf (Unreal cm, z up) and what the dart meets on the way (Darts.update)
    g, p = pp.function(bp, "Step", [("Index", pp.INT), ("Dt", pp.REAL)])
    i, dt = p["Index"], p["Dt"]
    g.branch(aget(g, "DFlying", i))
    old = local_value(g, "Old", pp.VEC, aget(g, "DPos", i))
    vel = local_value(g, "Vel", pp.VEC, aget(g, "DVel", i))
    floor = local_value(g, "Floor", pp.REAL, v.f(g, "Add", A=aget(g, "DFloor", i), B=0.8))
    remaining = local_value(g, "Left", pp.REAL, v.f(g, "Subtract", A=g.get("Range"), B=aget(g, "DTravel", i)))
    grav = g.get("Gravity")
    vx, vy, vz = v.brk(g, vel)
    _, _, pz = v.brk(g, old)

    def drop(h, t):  # vz t - g t^2 / 2
        return v.f(h, "Subtract", A=v.f(h, "Multiply", A=vz, B=t), B=v.f(h, "Multiply", A=v.f(h, "Multiply", A=grav, B=0.5), B=v.f(h, "Multiply", A=t, B=t)))

    landed = local_value(g, "Landed", pp.BOOL, g.op("LessEqual_DoubleDouble", A=v.f(g, "Add", A=pz, B=drop(g, dt)), B=floor))
    root_ = g.op("Sqrt", A=v.f(g, "Add", A=v.f(g, "Multiply", A=vz, B=vz),
                                 B=v.f(g, "Multiply", A=v.f(g, "Multiply", A=grav, B=2), B=g.op("FMax", A=0, B=v.f(g, "Subtract", A=pz, B=floor)))))
    land_t = g.op("FClamp", Value=v.f(g, "Divide", A=v.f(g, "Add", A=vz, B=root_), B=grav), Min=0, Max=dt)
    t = local_value(g, "T", pp.REAL, g.op("SelectFloat", A=land_t, B=dt, bPickA=landed))

    def length(h, tt):
        return h.op("VSize", A=v.vec(h, v.f(h, "Multiply", A=vx, B=tt), v.f(h, "Multiply", A=vy, B=tt), drop(h, tt)))

    # beyond the range: the web bisects for the time whose arc length is the rest; within a frame the arc is straight to well
    # under a millimetre, so the time is scaled down in proportion
    over = g.op("Greater_DoubleDouble", A=length(g, t), B=remaining)
    t2 = local_value(g, "T2", pp.REAL, g.op("SelectFloat", A=v.f(g, "Multiply", A=t, B=v.f(g, "Divide", A=remaining, B=g.op("FMax", A=length(g, t), B=1e-6))),
                                            B=t, bPickA=over))
    landed2 = local_value(g, "Landed2", pp.BOOL, g.op("BooleanAND", A=landed, B=g.op("Not_PreBool", A=over)))
    dist = local_value(g, "Dist", pp.REAL, length(g, t2))
    ox, oy, _ = v.brk(g, old)
    nz = g.op("SelectFloat", A=floor, B=g.op("FMax", A=floor, B=v.f(g, "Add", A=pz, B=drop(g, t2))), bPickA=landed2)
    new = local_value(g, "New", pp.VEC, v.vec(g, v.f(g, "Add", A=ox, B=v.f(g, "Multiply", A=vx, B=t2)),
                                              v.f(g, "Add", A=oy, B=v.f(g, "Multiply", A=vy, B=t2)), nz))
    aset(g, "DPos", i, new)
    aset(g, "DVel", i, v.vec(g, vx, vy, v.f(g, "Subtract", A=vz, B=v.f(g, "Multiply", A=grav, B=t2))))
    aset(g, "DTravel", i, v.f(g, "Add", A=aget(g, "DTravel", i), B=dist))
    # #2715: another player's dart (Darts.update `remote`): it stops where a wall blocks it, no paint, no score
    local_dart = g.branch(g.op("Not_PreBool", A=aget(g, "DRemote", i)))
    r = g.fork(local_dart, g.y + 1200)
    r_hit, r_point, _ = v.trace(r, old, new)
    r_free = r.branch(r_hit)
    aset(r, "DPos", i, r_point)
    aset(r, "DFlying", i, False)
    r.run(base + "PlaceDart", Index=i, Flat=False)
    # what the dart meets between Old and New (only an unspent dart; Darts.impact)
    fresh = g.branch(g.op("Not_PreBool", A=aget(g, "DSpent", i)))
    # #3240: a standing cup on the way breaks first; the dart flies on through the pieces at 0.3 of its speed
    cup = local_value(g, "CupHit", pp.INT, pp.out(g.node_of(base + "CupOnPath", Old=old, New=new), "Index"))
    no_cup = g.branch(g.op("GreaterEqual_IntInt", A=cup, B=0))
    g.run(base + "BreakCup", Index=cup, Point=old, Eye=aget(g, "DFrom", i), Dart=i, Saber=False)
    aset(g, "DVel", i, v.mul(g, aget(g, "DVel", i), 0.3))
    cup_done = g.exec
    g = g.fork(no_cup, g.y + 300)
    # ... and so does a standing living room glass (BREAK.kinds.glass is `light`)
    glass = local_value(g, "GlassHit", pp.INT, pp.out(g.node_of(base + "GlassOnPath", Old=old, New=new), "Index"))
    no_glass = g.branch(g.op("GreaterEqual_IntInt", A=glass, B=0))
    g.run(base + "BreakGlass", Index=glass, Point=old, Eye=aget(g, "DFrom", i), Dart=i, Saber=False)
    aset(g, "DVel", i, v.mul(g, aget(g, "DVel", i), 0.3))
    glass_done = g.exec
    g = g.fork(no_glass, g.y + 300)
    n = g.get("FaceNormal")
    a = v.dot(g, v.sub(g, old, g.get("FaceCentre")), n)
    b = v.dot(g, v.sub(g, new, g.get("FaceCentre")), n)
    crossing = g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=a, B=0), B=g.op("LessEqual_DoubleDouble", A=b, B=0))
    hit_p = local_value(g, "FaceHit", pp.VEC, v.add(g, old, v.mul(g, v.sub(g, new, old),
                                                                  v.f(g, "Divide", A=a, B=g.op("FMax", A=v.f(g, "Subtract", A=a, B=b), B=1e-6)))))
    on_face = g.op("BooleanAND", A=crossing, B=g.op("BooleanAND", A=g.op("Less_DoubleDouble",
                                                                         A=g.op("VSize", A=v.sub(g, hit_p, g.get("FaceCentre"))), B=g.get("Radius")),
                                                                     B=g.op("GreaterEqual_DoubleDouble", A=g.get("K"), B=0.999)))
    missed = g.branch(on_face)
    g.run(base + "Impact", Index=i, Point=hit_p, Normal=n, OnFace=True)
    after = g.named("Utilities|FlowControl|Sequence")
    g.step(after, exec_out="then_0")
    w = g.fork(missed, g.y + 400)
    hit, point, normal, surface = trace_actor(w, old, new)
    clear = w.branch(hit)
    w.set("Surface", surface)
    w.run(base + "Impact", Index=i, Point=point, Normal=normal, OnFace=False)
    # every way on joins: the face, a surface, nothing met, a spent dart
    for pin in (w.exec, clear, fresh, r_free, cup_done, glass_done):
        pp.link(pin, pp.inp(after, "execute"))
    # on the floor: it lies there; past the range: gone
    pos = aget(g, "DPos", i)
    _, _, now_z = v.brk(g, pos)
    on_floor = g.branch(g.op("Greater_DoubleDouble", A=now_z, B=floor))
    flying_on = g
    far = flying_on.branch(flying_on.op("Less_DoubleDouble", A=aget(flying_on, "DTravel", i), B=v.f(flying_on, "Subtract", A=flying_on.get("Range"), B=0.01)))  # (the web's 1e-7 m; the scaled step ends within 0.01 cm)
    flying_on.run(base + "PlaceDart", Index=i, Flat=False)
    gone = flying_on.fork(far, flying_on.y + 300)
    aset(gone, "DFlying", i, False)
    gone.run(base + "Show", Index=i, Visible=False)
    down = g.fork(on_floor, g.y + 600)
    ox2, oy2, _ = v.brk(down, aget(down, "DPos", i))
    aset(down, "DPos", i, v.vec(down, ox2, oy2, floor))
    aset(down, "DFlying", i, False)
    down.run(base + "PlaceDart", Index=i, Flat=True)


def trace_actor(g, start, end):
    """basket_flight.trace, with the actor hit (the splash's surface)."""
    node = g.node_of(K + "LineTraceSingle", Start=start, End=end, TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                     ActorsToIgnore=g.get("Ignore"), bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(node, "OutHit"))
    n = pp.out(hit, "ImpactNormal")
    facing = g.op("SelectVector", A=v.mul(g, n, -1), B=n, bPickA=g.op("Greater_DoubleDouble", A=v.dot(g, n, v.sub(g, end, start)), B=0))
    return pp.out(node, "ReturnValue"), pp.out(hit, "ImpactPoint"), facing, pp.out(hit, "HitActor")


def paint_graphs(bp, base):
    """#3061: Marks.add('splash', …) / Marks.update / dropUnder as decals."""
    # Splash(Point, Normal, Index, Size, On) -> Mark: one decal in dart Index's colour (On: a target part to ride with, else none)
    g, p = pp.function(bp, "Splash", [("Point", pp.VEC), ("Normal", pp.VEC), ("Index", pp.INT), ("Size", pp.REAL), ("On", OBJECT)],
                       [("Mark", DECAL)])
    room = g.branch(g.op("GreaterEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Marks")), B=g.get("MaxMarks")))
    oldest = g.item(g.get("Marks"), 0)
    gone = g.branch(g.pure(K + "IsValid", Object=oldest))
    g.run("ActorComponent:K2_DestroyComponent", target=oldest)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    pp.link(gone, pp.inp(seq, "execute"))
    g.run(A + "Array_Remove", TargetArray=g.get("Marks"), IndexToRemove=0)
    seq2 = g.named("Utilities|FlowControl|Sequence")
    g.step(seq2, exec_out="then_0")
    pp.link(room, pp.inp(seq2, "execute"))
    # MARKS: size x (0.75 + rand 0.5), turned at random about the normal; the decal looks along its X into the surface
    size = local_value(g, "Side", pp.REAL, v.f(g, "Multiply", A=p["Size"], B=v.f(g, "Add", A=0.75, B=v.f(g, "Multiply", A=g.op("RandomFloat"), B=0.5))))
    turn = g.op("ComposeRotators", A=g.op("MakeRotator", Roll=v.f(g, "Multiply", A=g.op("RandomFloat"), B=360), Pitch=0, Yaw=0),
                B=g.op("MakeRotFromX", X=v.mul(g, p["Normal"], -1)))
    mid = local_value(g, "Tint", BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class()),
                      g.pure("KismetMaterialLibrary:CreateDynamicMaterialInstance", Parent=g.get("SplashMaterial")))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=mid, ParameterName="Color", Value=aget(g, "DColor", p["Index"]))
    extent = v.vec(g, SPLASH_DEPTH, v.f(g, "Multiply", A=size, B=0.5), v.f(g, "Multiply", A=size, B=0.5))
    if not g.g.add_local_variable("Made", DECAL, ""):
        raise RuntimeError("Could not add the local Made")

    def keep(h, pin):
        setter = h.at(h.g.add_set_local_variable_node("Made"))
        h.step(setter)
        pp.feed(setter, "Made", pin)

    free = g.branch(g.pure(K + "IsValid", Object=p["On"]))
    on = g.pure("Actor:K2_GetRootComponent", target=p["On"])
    riding = g.node_of("GameplayStatics:SpawnDecalAttached", DecalMaterial=mid, DecalSize=extent, AttachToComponent=on, Location=p["Point"],
                       Rotation=turn, LocationType="KeepWorldPosition", LifeSpan=0)
    keep(g, pp.out(riding, "ReturnValue"))
    tail = g.named("Utilities|FlowControl|Sequence")
    g.step(tail, exec_out="then_0")
    f = g.fork(free, g.y + 300)
    loose = f.node_of("GameplayStatics:SpawnDecalAtLocation", DecalMaterial=mid, DecalSize=extent, Location=p["Point"], Rotation=turn, LifeSpan=0)
    keep(f, pp.out(loose, "ReturnValue"))
    pp.link(f.exec, pp.inp(tail, "execute"))
    out = pp.out(g.at(g.g.add_get_local_variable_node("Made")), "Made")
    g.branch(g.pure(K + "IsValid", Object=out))
    # Marks.update: full until the last MARKS.fade s of its life, then fading out, then gone
    g.run("DecalComponent:SetFadeOut", target=out, StartDelay=v.f(g, "Subtract", A=g.get("SplashLife"), B=g.get("SplashFade")),
          Duration=g.get("SplashFade"), DestroyOwnerAfterFade=False)
    g.run("DecalComponent:SetFadeScreenSize", target=out, NewFadeScreenSize=0.0)
    g.run(A + "Array_Add", TargetArray=g.get("Marks"), NewItem=out)
    g.set("Painted", g.op("Add_IntInt", A=g.get("Painted"), B=1))
    g.ret(Mark=out)

    # PaintTarget(Point, Normal, Index, Size): a splash on the target, riding with it (dropped when it sinks, Frame)
    g, p = pp.function(bp, "PaintTarget", [("Point", pp.VEC), ("Normal", pp.VEC), ("Index", pp.INT), ("Size", pp.REAL)])
    node = g.node_of(base + "Splash", Point=p["Point"], Normal=p["Normal"], Index=p["Index"], Size=p["Size"], On=g.get("TargetRoot"))
    g.run(A + "Array_Add", TargetArray=g.get("TargetMarks"), NewItem=pp.out(node, "Mark"))

    # DropTargetMarks(): Marks.dropUnder(target) as it sinks
    g, _ = pp.function(bp, "DropTargetMarks")
    mark, _, done = g.loop(g.get("TargetMarks"))
    g.branch(g.pure(K + "IsValid", Object=mark))
    g.run("ActorComponent:K2_DestroyComponent", target=mark)
    t = g.fork(done, g.y + 300)
    t.run(A + "Array_Clear", TargetArray=t.get("TargetMarks"))
    t.run(base + "DropFlies")  # #3245: the magic butterflies by the target too

    # Paint(Point, Normal, Index): an ordinary surface (not a thing that moves); a target part's splash rides with the target
    g, p = pp.function(bp, "Paint", [("Point", pp.VEC), ("Normal", pp.VEC), ("Index", pp.INT)])
    actor = g.get("Surface")
    g.branch(g.pure(K + "IsValid", Object=actor))
    target = g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("TargetParts"), ItemToFind=actor))
    g.run(base + "PaintTarget", Point=p["Point"], Normal=p["Normal"], Index=p["Index"], Size=g.get("SplashSize"))
    o = g.fork(target, g.y + 300)
    o.branch(o.op("NotEqual_ByteByte", B=2,  # (EComponentMobility::Movable)
                  A=o.get("Mobility", "/Script/Engine.SceneComponent", o.pure("Actor:K2_GetRootComponent", target=actor))))
    o.run(base + "Splash", Point=p["Point"], Normal=p["Normal"], Index=p["Index"], Size=o.get("SplashSize"))


def move_graphs(bp, base):
    """#3062: src/targetmove.js (chooseTargetSpot, advanceTarget, facesShooter), Target.move / place, and src/targetscore.js
    (localDay, creditTarget). Web metres in the x/z plane: Unreal X = web x, Unreal Y = web z."""
    # PlaceTarget(X, Z, Rot, GroundCm): Target.place: the root (every part rides on it) at the spot, turned to Rot (three.js
    # rotation.y; the parts were laid out at HomeRot with the root unturned, so the root's yaw is HomeRot - Rot in degrees)
    g, p = pp.function(bp, "PlaceTarget", [("X", pp.REAL), ("Z", pp.REAL), ("Rot", pp.REAL), ("GroundCm", pp.REAL)])
    g.set("StateX", p["X"])
    g.set("StateZ", p["Z"])
    g.set("StateRot", p["Rot"])
    g.set("Ground", p["GroundCm"])
    turn = g.op("MakeRotator", Roll=0, Pitch=0, Yaw=v.f(g, "Multiply", A=v.f(g, "Subtract", A=g.get("HomeRot"), B=p["Rot"]), B=180 / math.pi))
    turn = local_value(g, "Turn", pp.ROT, turn)
    spot = local_value(g, "Spot", pp.VEC, v.vec(g, v.f(g, "Multiply", A=p["X"], B=100), v.f(g, "Multiply", A=p["Z"], B=100), p["GroundCm"]))
    root = g.get("TargetRoot")
    sx, sy, _ = v.brk(g, spot)
    k = g.get("K")
    e = v.f(g, "Multiply", A=v.f(g, "Multiply", A=k, B=k), B=v.f(g, "Subtract", A=3, B=v.f(g, "Multiply", A=2, B=k)))
    g.run("Actor:K2_SetActorLocationAndRotation", target=root,
          NewLocation=v.vec(g, sx, sy, v.f(g, "Subtract", A=p["GroundCm"], B=v.f(g, "Multiply", A=v.f(g, "Subtract", A=1, B=e), B=g.get("Depth")))),
          NewRotation=turn, bSweep=False, bTeleport=True)
    g.set("FaceCentre", v.add(g, spot, g.op("GreaterGreater_VectorRotator", A=g.get("FaceLocal"), B=turn)))
    g.set("FaceNormal", g.op("GreaterGreater_VectorRotator", A=g.get("NormalLocal"), B=turn))

    # ChooseSpot(FromX, FromZ): chooseTargetSpot from (StateX, StateZ): a uniform pick among the spots moveDist +- moveSlack
    # away, else home; facesShooter: atan2(x - from.x, z - from.z)
    g, p = pp.function(bp, "ChooseSpot", [("FromX", pp.REAL), ("FromZ", pp.REAL)])
    g.run(A + "Array_Clear", TargetArray=g.get("Choices"))
    sx, i, done = g.loop(g.get("SpotX"))
    body = g
    dist = body.op("Sqrt", A=v.f(body, "Add", A=body.op("Square", A=v.f(body, "Subtract", A=sx, B=body.get("StateX"))),
                                 B=body.op("Square", A=v.f(body, "Subtract", A=body.item(body.get("SpotZ"), i), B=body.get("StateZ")))))
    body.branch(body.op("LessEqual_DoubleDouble", A=body.op("Abs", A=v.f(body, "Subtract", A=dist, B=body.get("MoveDist"))), B=body.get("MoveSlack")))
    body.run(A + "Array_Add", TargetArray=body.get("Choices"), NewItem=i)
    g = g.fork(done, g.y + 500)
    count = g.pure(A + "Array_Length", TargetArray=g.get("Choices"))
    some = g.branch(g.op("Greater_IntInt", A=count, B=0))
    pick = local_value(g, "Pick", pp.INT, g.item(g.get("Choices"), g.op("RandomIntegerInRange", Min=0, Max=g.op("Subtract_IntInt", A=count, B=1))))
    g.set("PendX", g.item(g.get("SpotX"), pick))
    g.set("PendZ", g.item(g.get("SpotZ"), pick))
    g.set("PendGround", g.item(g.get("SpotGround"), pick))
    home = g.fork(some, g.y + 300)
    home.set("PendX", home.get("HomeX"))
    home.set("PendZ", home.get("HomeZ"))
    home.set("PendGround", home.get("HomeGround"))
    for c in (g, home):
        c.set("PendRot", v.f(c, "Multiply", A=c.op("DegAtan2", Y=v.f(c, "Subtract", A=c.get("PendX"), B=p["FromX"]),
                                                    X=v.f(c, "Subtract", A=c.get("PendZ"), B=p["FromZ"])), B=math.pi / 180))

    nerf_shared.send_target_graph(bp, base)  # #3242: SendTargetHit(Pts)

    # AdvanceTarget(Pts, From): advanceTarget: in a shared room (#3242), send `shared tg pts v` for the launcher and let
    # the room move the board; offline, below moveEvery the points add up and at it, a new spot (v + 1, points 0) and
    # Target.move: the board sinks where it stands (Pending) and PlaceTarget puts it at the new spot once down (Frame)
    g, p = pp.function(bp, "AdvanceTarget", [("Pts", pp.INT), ("From", pp.VEC)])
    offline = g.branch(g.get("SharedTargetLive"))
    g.run(base + "SendTargetHit", Pts=p["Pts"])
    off = g.fork(offline, g.y + 300)
    off.set("TPoints", off.op("Add_IntInt", A=off.get("TPoints"), B=p["Pts"]))
    off.branch(off.op("GreaterEqual_IntInt", A=off.get("TPoints"), B=off.get("MoveEvery")))
    fx, fz, _ = v.brk(off, p["From"])
    off.run(base + "ChooseSpot", FromX=v.f(off, "Divide", A=fx, B=100), FromZ=v.f(off, "Divide", A=fz, B=100))
    off.set("TPoints", 0)
    off.set("TVersion", off.op("Add_IntInt", A=off.get("TVersion"), B=1))
    off.set("Moves", off.op("Add_IntInt", A=off.get("Moves"), B=1))
    off.set("Pending", True)

    # LocalDay() -> Day: localDay, "2026-12-20" (the local calendar day)
    g, _ = pp.function(bp, "LocalDay", outputs=[("Day", pp.STRING)])
    parts = g.node_of("KismetMathLibrary:BreakDateTime", InDateTime=g.pure("KismetMathLibrary:Now"))

    def two(n):
        t = g.pure(S + "Conv_IntToString", InInt=n)
        return g.op("SelectString", A=g.pure(S + "Concat_StrStr", A="0", B=t), B=t, bPickA=g.op("Less_IntInt", A=n, B=10))
    day = g.pure(S + "Concat_StrStr", A=g.pure(S + "Conv_IntToString", InInt=pp.out(parts, "Year")), B="-")
    day = g.pure(S + "Concat_StrStr", A=g.pure(S + "Concat_StrStr", A=day, B=two(pp.out(parts, "Month"))), B="-")
    g.ret(Day=g.pure(S + "Concat_StrStr", A=day, B=two(pp.out(parts, "Day"))))

    # CreditTarget(Pts) -> Gain: creditTarget: Pts x perPoint game score, at most perDay a day (saved with the score)
    g, p = pp.function(bp, "CreditTarget", [("Pts", pp.INT)], [("Gain", pp.REAL)])
    today = local_value(g, "Today", pp.STRING, g.pure(base + "LocalDay", result="Day"))
    used = local_value(g, "Used", pp.REAL, g.op("SelectFloat", A=g.get("TargetDayPts"), B=0.0,
                                                 bPickA=g.pure(S + "EqualEqual_StrStr", A=g.get("TargetDay"), B=today)))
    gain = local_value(g, "Gained", pp.REAL, g.op("FMax", A=0.0, B=g.op("FMin", A=v.f(g, "Multiply", A=g.op("Conv_IntToDouble", InInt=p["Pts"]), B=g.get("PerPoint")),
                                                                      B=v.f(g, "Subtract", A=g.get("PerDay"), B=used))))
    g.set("TargetScore", v.f(g, "Add", A=g.get("TargetScore"), B=gain))
    g.set("TargetDay", today)
    g.set("TargetDayPts", v.f(g, "Add", A=used, B=gain))
    g.set("LastGain", gain)
    g.run(base + "SaveScore")
    g.ret(Gain=gain)


def frame_graph(bp, base):
    g, p = pp.function(bp, "Frame", [("Dt", pp.REAL)])
    dt = p["Dt"]
    g.run(base + "ReadShared")  # #2715: other players' darts, our hits, our hurts
    g.run(base + "ExpireRemote")
    # the blasters' level streams in after BeginPlay: look them up again until all are found
    few = g.op("Less_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Blasters")),
               B=g.pure(A + "Array_Length", TargetArray=g.get("BlasterTags")))
    found = g.branch(g.op("Not_PreBool", A=few))
    look = g.fork(found, g.y + 250)
    look.run(base + "FindBlasters")
    look.run(A + "Array_Append", TargetArray=look.get("Ignore"), SourceArray=look.get("Blasters"))
    rejoin = g.named("Utilities|FlowControl|Sequence")
    g.step(rejoin, exec_out="then_0")
    pp.link(look.exec, pp.inp(rejoin, "execute"))
    dart, i, done = g.loop(g.get("Darts"))
    g.run(base + "Step", Index=i, Dt=dt)
    g = g.fork(done, g.y + 300)
    # the recoil (Blaster.tick)
    g.set("Kick", g.op("FMax", A=0, B=v.f(g, "Subtract", A=g.get("Kick"), B=v.f(g, "Multiply", A=dt, B=g.get("RecoilDecay")))))
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    r = g.fork(pp.out(seq, "then_0"), g.y + 300)
    r.branch(r.pure(K + "IsValid", Object=r.get("KickActor")))  # (a branch each: a Blueprint AND reads both sides)
    r.branch(r.pure(K + "IsValid", Object=r.pure("Actor:GetAttachParentActor", target=r.get("KickActor"))))
    root = r.pure("Actor:K2_GetRootComponent", target=r.get("KickActor"))
    r.run("SceneComponent:K2_SetRelativeLocation", root, NewLocation=v.sub(r, r.get("KickBase"), v.vec(r, v.f(r, "Multiply", A=r.get("Kick"), B=r.get("RecoilBack")), 0, 0)),
          bSweep=False, bTeleport=True)
    rel = r.node_of("KismetMathLibrary:BreakRotator", InRot=r.get("RelativeRotation", "/Script/Engine.SceneComponent", root))
    r.run("SceneComponent:K2_SetRelativeRotation", root, NewRotation=r.op("MakeRotator", Roll=pp.out(rel, "Roll"), Yaw=pp.out(rel, "Yaw"),
          Pitch=v.f(r, "Add", A=r.get("KickPitch"), B=v.f(r, "Multiply", A=r.get("Kick"), B=r.get("RecoilPitch")))), bSweep=False, bTeleport=True)
    # the target rises while a blaster is in the hand (Target.update), or a wand, the bow or a Raiser (#3069: the rifle)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    hand = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    hand_ok = u.load_class(None, pp.class_path(HAND))
    if hand_ok:
        typed = pp.cast_component(g, hand, HAND)
        show = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("Held", pp.class_path(HAND), typed), B=0),
                    B=g.op("BooleanOR", A=g.pure(A + "Array_Contains", TargetArray=g.get("Blasters"), ItemToFind=g.get("HeldActor", pp.class_path(HAND), typed)),
                           B=g.op("BooleanOR", A=g.pure(A + "Array_Contains", TargetArray=g.get("Wands"), ItemToFind=g.get("HeldActor", pp.class_path(HAND), typed)),  # (#3063: a wand too)
                                  B=g.op("BooleanOR", A=g.op("EqualEqual_ObjectObject", A=g.get("BowActor"), B=g.get("HeldActor", pp.class_path(HAND), typed)),  # (#3065: the bow)
                                         B=g.pure(A + "Array_Contains", TargetArray=g.get("Raisers"), ItemToFind=g.get("HeldActor", pp.class_path(HAND), typed))))))  # (#3069: the rifle)
    else:
        show = False
    show = g.op("BooleanAND", A=show, B=g.op("Not_PreBool", A=g.get("Pending")))  # (#3062: Target.update, a travelling board sinks)
    step = v.f(g, "Divide", A=g.op("SelectFloat", A=dt, B=v.f(g, "Multiply", A=dt, B=-1), bPickA=show), B=g.get("RiseSeconds"))
    g.set("K", g.op("FClamp", Value=v.f(g, "Add", A=g.get("K"), B=step), Min=0, Max=1))
    sinking = g.named("Utilities|FlowControl|Sequence")
    g.step(sinking, exec_out="then_1")
    d = g.fork(pp.out(sinking, "then_0"), g.y + 300)
    d.branch(d.op("BooleanAND", A=d.op("Less_DoubleDouble", A=d.get("K"), B=0.999),
                  B=d.op("Greater_IntInt", A=d.pure(A + "Array_Length", TargetArray=d.get("TargetMarks")), B=0)))
    d.run(base + "DropTargetMarks")
    # #3062: all the way down at the old spot: on to the new one (Target.update -> place)
    arrive = g.named("Utilities|FlowControl|Sequence")
    g.step(arrive, exec_out="then_1")
    m = g.fork(pp.out(arrive, "then_0"), g.y + 600)
    m.branch(m.get("Pending"))
    m.branch(m.op("LessEqual_DoubleDouble", A=m.get("K"), B=0.0))
    m.run(base + "DropTargetMarks")
    m.run(base + "PlaceTarget", X=m.get("PendX"), Z=m.get("PendZ"), Rot=m.get("PendRot"), GroundCm=m.get("PendGround"))
    m.set("Pending", False)
    k = g.get("K")
    e = v.f(g, "Multiply", A=v.f(g, "Multiply", A=k, B=k), B=v.f(g, "Subtract", A=3, B=v.f(g, "Multiply", A=2, B=k)))
    root = g.get("TargetRoot")
    at = g.pure("Actor:K2_GetActorLocation", target=root)
    ax, ay, _ = v.brk(g, at)
    g.run("Actor:K2_SetActorLocation", target=root, NewLocation=v.vec(g, ax, ay, v.f(g, "Subtract", A=g.get("Ground"),
                                                                                       B=v.f(g, "Multiply", A=v.f(g, "Subtract", A=1, B=e), B=g.get("Depth")))),
          bSweep=False, bTeleport=True)
    hidden = g.op("LessEqual_DoubleDouble", A=k, B=0.001)
    g.run("Actor:SetActorHiddenInGame", target=root, bNewHidden=hidden)
    part, _, done = g.loop(g.get("TargetParts"))
    g.run("Actor:SetActorHiddenInGame", target=part, bNewHidden=hidden)
    g = g.fork(done, g.y + 300)
    g.run(base + "ShardStep", Dt=dt)  # #3240
    g.run(base + "GlassStep")  # #3240: a broken glass back home after BREAK.back s
    g.run(base + "ThingStep")  # #3240: a broken bottle or jug too
    g.run(base + "WandFrame", Dt=dt)  # #3063: the sparkles, the wave, a fast look, the take / put plings
    g.run(base + "BowFrame", Dt=dt)  # #3065: the draw, the loose, the string, the arrows
    g.run(base + "WeaponsFrame", Dt=dt)  # #3079: the others' streaks and balls, our basketball throws in a fight
    # the badge
    g.set("BadgeT", g.op("FMax", A=0, B=v.f(g, "Subtract", A=g.get("BadgeT"), B=dt)))
    g.branch(g.pure(K + "IsValid", Object=g.get("Badge")))
    up = g.op("Greater_DoubleDouble", A=g.get("BadgeT"), B=0)
    hide = g.branch(up)
    g.run(UMG + "Widget:SetVisibility", g.get("Badge"), InVisibility="HitTestInvisible")
    g.run(pp.class_path(BADGE) + ":ShowLine", g.get("Badge"), Text=g.get("BadgeText"))
    g.fork(hide, g.y + 300).run(UMG + "Widget:SetVisibility", g.get("Badge"), InVisibility="Collapsed")

    events = pp.events(bp)
    pp.event(events, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    events.run(base + "FindBlasters")
    events.run(base + "LoadScore")
    events.run(base + "DrawBoard")
    events.run(base + "SparkBegin")  # #3063
    events.run(base + "FlyBegin")  # #3245
    events.run(base + "ArrowBegin")  # #3065
    # the darts' state, one per dart actor
    dart, _, done = events.loop(events.get("Darts"))
    body = events
    for name, value in (("DPos", body.op("MakeVector")), ("DVel", body.op("MakeVector")), ("DFrom", body.op("MakeVector"))):
        body.run(A + "Array_Add", TargetArray=body.get(name), NewItem=value)
    for name in ("DFloor", "DTravel", "DBorn"):
        body.run(A + "Array_Add", TargetArray=body.get(name), NewItem=0.0)
    for name in ("DFlying", "DSpent", "DRemote"):
        body.run(A + "Array_Add", TargetArray=body.get(name), NewItem=False)
    body.run(A + "Array_Add", TargetArray=body.get("DColor"), NewItem=body.get("FireColor"))
    events = events.fork(done, events.y + 300)
    events.set("Ignore", events.get("Darts"))
    events.run(A + "Array_Append", TargetArray=events.get("Ignore"), SourceArray=events.get("Tips"))
    events.run(A + "Array_Add", TargetArray=events.get("Ignore"), NewItem=events.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0))
    events.run(A + "Array_Append", TargetArray=events.get("Ignore"), SourceArray=events.get("Blasters"))
    widget = events.named("UserInterface|CreateWidget")
    pp.feed(widget, "Class", pp.class_path(BADGE))
    pp.feed(widget, "OwningPlayer", events.pure("GameplayStatics:GetPlayerController", PlayerIndex=0))
    events.step(widget)
    events.set("Badge", pp.out(widget, "ReturnValue"))
    events.run(UMG + "UserWidget:AddToViewport", events.get("Badge"), ZOrder=2)
    events.run(UMG + "Widget:SetVisibility", events.get("Badge"), InVisibility="Collapsed")
    tick = pp.event(events, bp, "Event Tick", "ReceiveTick", 900)
    events.run(base + "Frame", Dt=pp.out(tick, "DeltaSeconds"))


def make_controller(P, digest, sg_class, badge_class):
    existing = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if existing and ASSETS.get_metadata_tag(existing, FLAG) == digest:
        return existing.generated_class()
    if existing and tracked_assets.keep_committed(ACTOR, ASSETS.get_metadata_tag(existing, FLAG), digest, "nerf"):
        return existing.generated_class()  # #3059/#3104: a lock-free sync keeps the committed controller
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
    base = pp.class_path(ACTOR) + ":"
    vars_ = variables(sg_class, badge_class)
    pp.variables(bp, vars_)
    for name in vars_:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    graphs(bp, base, sg_class, badge_class)
    frame_graph(bp, base)
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    tick = defaults.get_editor_property("primary_actor_tick")
    tick.set_editor_property("start_with_tick_enabled", True)
    defaults.set_editor_property("primary_actor_tick", tick)
    ASSETS.set_metadata_tag(bp, FLAG, digest)
    save(bp)
    return bp.generated_class()


# ---------- the level ----------

def mesh_actor(actors, shape, centre, x, z, size, colour, label, tags, mat=None, collision="NoCollision", movable=True):
    mesh = ASSETS.load_asset("/Engine/BasicShapes/" + {"box": "Cube", "cylinder": "Cylinder", "plane": "Plane", "sphere": "Sphere"}[shape])
    rotation = u.MathLibrary.make_rot_from_xz(u.Vector(*x), u.Vector(*z))
    actor = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*centre), rotation)
    actor.set_actor_label(label)
    actor.tags = [u.Name(t) for t in tags]
    comp = actor.static_mesh_component
    if movable:
        comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(mesh)
    comp.set_material(0, mat or material(colour))
    comp.set_collision_profile_name(collision)
    actor.set_actor_scale3d(u.Vector(size[0] / 100, size[1] / 100, size[2] / 100))
    return actor


def hex_linear(c):
    def lin(x):
        x /= 255
        return x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4
    return u.LinearColor(lin(c >> 16 & 255), lin(c >> 8 & 255), lin(c & 255), 1)


def install(world, actors, P, cls, sounds_, face_mat, splash_mat, wand_mats):
    for actor in actors.get_all_level_actors():
        if (actor.actor_has_tag(TAG) or actor.actor_has_tag("nerf:controller") or actor.actor_has_tag(SPARK_TAG) or actor.actor_has_tag(BOW_TAG)
                or actor.actor_has_tag(WEAPON_TAG)) and not actors.destroy_actor(actor):
            raise RuntimeError("Could not replace " + actor.get_actor_label())
    T = P["target"]
    ground_cm = T["ground"] * 100  # (src/surroundings.js groundY at the target, from the contract)
    fr = Frame(T, ground_cm / 100)
    root = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*fr.point(0, 0, 0)))
    root.set_actor_label("Nerf target")
    root.tags = [u.Name(TAG), u.Name("nerf:target")]
    root.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    pieces = []
    for i, (shape, c, axes, size, colour) in enumerate(parts(T)):
        ax, ay, az = axes
        x = fr.axis(*ax)
        if shape == "cylinder":  # the Unreal cylinder's axis is its Z: the web part's local y (after its rotateX) is along z
            z = fr.axis(*ay)
            dims = [size[0] * 100, size[1] * 100, size[2] * 100]
        else:  # boxes: Unreal X/Y/Z = the part's x / z / y (the export's (x, y, z) -> (x, z, y))
            z = fr.axis(*ay)
            dims = [size[0] * 100, size[2] * 100, size[1] * 100]
        part = mesh_actor(actors, "box" if shape == "box" else "cylinder", fr.point(*c), x, z, dims, colour, f"Nerf target part {i}",
                          [TAG, "nerf:target"], collision="BlockAllDynamic")
        part.attach_to_actor(root, "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
        pieces.append(part)
    # the ring face: a plane (its normal +Z) facing the group's local −z, just in front of the backing
    normal = fr.axis(0, 0, -1)
    face = mesh_actor(actors, "plane", fr.point(0, T["y"], -0.001), fr.axis(1, 0, 0), normal, [2 * T["r"] * 100, 2 * T["r"] * 100, 1],
                      0xffffff, "Nerf target face", [TAG, "nerf:target"], mat=face_mat, collision="BlockAllDynamic")
    face.attach_to_actor(root, "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
    pieces.append(face)
    # the score board's two lines (src/target.js draw: 30 px bold at 52/128, 24 px at 96/128 of the 0.5 x 0.25 m board)
    lines = []
    for i, (row, px) in enumerate(((52, 30), (96, 24))):
        up = 0.25 * (0.5 - row / 128) + 0.25 * px / 128 * 0.35
        text = actors.spawn_actor_from_class(u.TextRenderActor, u.Vector(*fr.point(-0.68, 0.8 + up, 0.05)),
                                             u.MathLibrary.make_rot_from_xz(u.Vector(*normal), u.Vector(0, 0, 1)))
        text.set_actor_label(f"Nerf target board line {i}")
        text.tags = [u.Name(TAG), u.Name("nerf:target")]
        comp = text.get_component_by_class(u.TextRenderComponent)
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_horizontal_alignment(u.HorizTextAligment.EHTA_CENTER)
        comp.set_vertical_alignment(u.VerticalTextAligment.EVRTA_TEXT_CENTER)
        comp.set_world_size(25 * px / 128)
        comp.set_text_render_color(u.Color(0xf3, 0xef, 0xe2, 255))
        comp.set_text(u.Text(P["target"]["board"][i] + "0"))
        text.attach_to_actor(root, "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
        lines.append(text)
    # eight darts: a blue foam body (r 6.5 mm, 7 cm) and its orange tip (r 7 mm, 1.2 cm), hidden until fired
    darts, tips = [], []
    for i in range(P["nerf"]["dart"]["max"]):
        body = mesh_actor(actors, "cylinder", [0, 0, -5000], [1, 0, 0], [0, 0, 1], [1.3, 1.3, 7], 0x1f6fff, f"Nerf dart {i}", [TAG])
        tip = mesh_actor(actors, "cylinder", [0, 0, -5000], [1, 0, 0], [0, 0, 1], [1.4, 1.4, 1.2], 0xff8a1a, f"Nerf dart tip {i}", [TAG])
        for a in (body, tip):
            a.set_actor_hidden_in_game(True)
            a.static_mesh_component.set_editor_property("cast_shadow", True)
        darts.append(body)
        tips.append(tip)
    controller = actors.spawn_actor_from_class(cls, u.Vector(*fr.point(0, T["y"], 0)))
    controller.set_actor_label("Nerf controller")
    controller.tags = [u.Name("nerf:controller")]
    N, D = P["nerf"], P["nerf"]["dart"]
    height = T["y"] + T["r"] + 0.03  # the top of the backing: the highest part
    master = json.loads(AUDIO_PARAMS.read_text(encoding="utf-8"))["masterGain"]
    controller.set_editor_properties({
        "Speed": D["speed"] * 100, "Gravity": D["gravity"] * 100, "Range": D["range"] * 100,
        "Floors": [f * 100 for f in P["floors"]], "FloorSplit": (P["floors"][1] + 0.3) * 100, "Muzzle": N["muzzle"] * 100,
        "Lift": N["lift"], "Cooldown": N["cooldown"], "RecoilDecay": N["recoil"]["decay"], "RecoilBack": N["recoil"]["back"] * 100,
        "RecoilPitch": math.degrees(N["recoil"]["pitch"]), "Rings": T["rings"], "RangeUpTo": [r[0] * 100 for r in T["range"]],
        "RangeBonus": [r[1] for r in T["range"]], "Radius": T["r"] * 100, "RiseSeconds": T["riseSeconds"],
        "Depth": (height + 0.05) * 100, "Ground": ground_cm, "FaceCentre": u.Vector(*fr.point(0, T["y"], -0.001)),
        "FaceNormal": u.Vector(*normal), "BoardWords": T["board"], "BadgeWords": plain(T["badge"]), "Volume": master,
        "Darts": darts, "Tips": tips, "TargetRoot": root, "TargetParts": pieces + lines, "BoardLines": lines,
        "BlasterTags": [u.Name("furn_nerf_blaster_%d" % i) for i in range(3)],
        "ShotSound": sounds_["Shot"], "PlingBullSound": sounds_["PlingBull"], "PlingSound": sounds_["Pling"],
        "SplatSound": sounds_["Splat"], "ClickSound": sounds_["Click"], "Attenuation": ASSETS.load_asset(ATTENUATION),
        # #2715: the fight (src/config.js COMBAT): the body (cm over the feet), another player's dart's life, the red flash, the marker
        "HitRadius": P["combat"]["hitRadius"] * 100, "BodyLow": P["combat"]["body"][0] * 100, "BodyHigh": P["combat"]["body"][1] * 100,
        "ShotLife": P["combat"]["shotLife"], "FlashSeconds": P["combat"]["flash"], "MarkerSeconds": P["combat"]["markerSeconds"],
        "PlayerHitSound": sounds_["PlayerHit"], "OuchSound": ASSETS.load_asset(nerf_shared.OUCH), "LastSharedSeq": 0,
        "K": 1.0, "LastFire": -10.0,
        # #3062: the move and the day score
        "MoveEvery": T["moveEvery"], "MoveDist": T["moveDist"], "MoveSlack": T["moveSlack"], "SpotX": [s[0] for s in T["moveSpots"]],
        "SpotZ": [s[1] for s in T["moveSpots"]], "SpotGround": [gy * 100 for gy in T["spotGround"]], "HomeX": T["x"], "HomeZ": T["z"],
        "HomeRot": math.radians(T["rot"]), "HomeGround": ground_cm, "StateX": T["x"], "StateZ": T["z"], "StateRot": math.radians(T["rot"]),
        "FaceLocal": u.Vector(*fr.point(0, T["y"], -0.001)) - u.Vector(*fr.point(0, 0, 0)), "NormalLocal": u.Vector(*normal),
        "PerPoint": P["targetScore"]["perPoint"], "PerDay": P["targetScore"]["perDay"],
        # #3061: the paint splashes (MARKS; the blasters' TOYS.nerf.colors, sRGB hex as linear colours)
        "SplashMaterial": splash_mat, "SplashSize": P["marks"]["splash"]["size"] * 100, "TargetSplashSize": P["marks"]["targetSize"] * 100,
        "SplashLife": P["marks"]["splash"]["life"], "SplashFade": P["marks"]["fade"], "MaxMarks": P["marks"]["max"],
        "Colors": [hex_linear(c) for c in N["colors"]], "FireColor": hex_linear(N["colors"][0]),
    })
    # #3063: the wands (TOYS.wands, the Wand's swing and cooldown; MARKS.kinds.star, MARKS.magic) and the sparkles' pool
    W = P["wands"]
    controller.set_editor_properties({
        "WandTags": [u.Name("furn_wand_%d" % i) for i in range(len(W["colors"]))], "WandColors": [hex_linear(c) for c in W["colors"]],
        "WandSwing": W["swing"], "WandCooldown": W["cooldown"], "WandReach": W["reach"] * 100, "LastWave": -10.0,
        "StarLocal": u.Vector(*wand_magic.STAR_LOCAL), "SparkGlow": wand_magic.SPARK_GLOW,
        "SparkActors": wand_magic.install(actors, mesh_actor, wand_mats[1], SPARK_TAG), "StarMaterial": wand_mats[0],
        "StarSize": W["star"]["size"] * 100, "StarLife": W["star"]["life"], "MagicStars": W["magic"]["stars"],
        "MagicSpread": W["magic"]["spread"] * 100, "MagicColors": [hex_linear(c) for c in W["magic"]["colors"]],
        "PlingWandSound": sounds_["PlingWand"],
    })
    # #3240: the cup shards' pool, the coffee's colour for a spill, the shatter
    shards = nerf_break.install(actors, mesh_actor, SPARK_TAG)
    controller.set_editor_properties({
        "ShardActors": shards, "ShatterSound": sounds_["ShatterChina"], "SpillColor": hex_linear(nerf_break.COFFEE_COLOR),
        "ShatterGlassSound": sounds_["ShatterGlass"], **nerf_break.defaults(hex_linear),
        **{name: [u.Vector(0, 0, 0)] * len(shards) for name in ("ShardPos", "ShardVel", "ShardSpin")},
        **{name: [0.0] * len(shards) for name in ("ShardSize", "ShardGround")},
        "ShardAge": [1e6] * len(shards), "ShardBounced": [False] * len(shards), "ShardDown": [False] * len(shards),
    })
    # #3245: the magic butterflies' pool (MARKS.magic.flutter; MARKS.fade)
    F = W["magic"]["flutter"]
    flies = wand_magic.install_flies(actors, wand_mats[2], F["n"], SPARK_TAG)
    zero = [0.0] * len(flies)
    controller.set_editor_properties({
        "FlyActors": flies, "FlyLifeBase": F["life"], "FlyFade": P["marks"]["fade"], "FlyRide": [False] * len(flies),
        **{name: [u.Vector(0, 0, 0)] * len(flies) for name in ("FlyAt", "FlyN", "FlyT1", "FlyT2")},
        **{name: list(zero) for name in ("FlyAge", "FlyLife", "FlyR", "FlyW", "FlyPh")},
    })
    # #3065: the bow (src/config.js BOW, Bow.loose's origin, Arrows.update's depth), its arrows' pool and its string
    B = P["bow"]
    arrow_mesh = ASSETS.load_asset(ARROW_MESH)
    if not isinstance(arrow_mesh, u.StaticMesh):
        raise RuntimeError(f"Missing the bow's arrow mesh {ARROW_MESH}: import the l1007 zone (export-bow.js)")
    arrows, strings, nocked = bow_archery.install(actors, mesh_actor, arrow_mesh, B["arrows"], BOW_TAG)
    controller.set_editor_properties({
        "BowTag": u.Name("furn_bow"), "SpareTag": u.Name("furn_bow_arrow"), "NockActor": nocked, "Arrows": arrows, "StringActors": strings,
        "BowDrawTime": B["drawTime"], "BowMinDraw": B["minDraw"], "BowSpeed0": B["speed"][0] * 100, "BowSpeed1": B["speed"][1] * 100,
        "BowGravity": B["gravity"] * 100, "ArrowLen": B["len"] * 100, "ArrowStick": B["stick"], "ArrowFlight": B["flight"],
        "BowPull": B["pull"] * 100, "BowHeldScale": B["heldScale"], "LooseAhead": B["loose"]["ahead"] * 100,
        "LooseDown": B["loose"]["down"] * 100, "ArrowDepth": B["depth"] * 100, "ThwipSound": sounds_["Thwip"],
        "BowToEye": B["toEye"] * 100, "BowTap": B["tap"], "BowTapGuard": B["tapGuard"], "BowReleasedAt": -1e9,  # #2356
    })
    # #3079: the other weapons in shared fights: the room's ranges and rates (COMBAT.weapons), the saber's cone, the others'
    # streaks (the sparkles' glowing material) and balls
    Cb = P["combat"]
    streaks, balls = weapons_shared.install(actors, mesh_actor, wand_mats[1], Cb["ball"]["color"], Cb["ball"]["r"] * 100, Cb["lines"],
                                            Cb["balls"], WEAPON_TAG)
    keys = [k for k in Cb["weapons"]]
    controller.set_editor_properties({
        "WeaponKeys": keys, "WeaponRanges": [Cb["weapons"][k]["range"] * 100 for k in keys], "SaberCone": Cb["saberCone"],
        "Streaks": streaks, "RemoteBalls": balls, "RBPos": [u.Vector(0, 0, 0)] * len(balls), "RBVel": [u.Vector(0, 0, 0)] * len(balls),
        "RBLife": [0.0] * len(balls), "RBFlying": [False] * len(balls), "BallRadius": Cb["ball"]["r"] * 100,
        "BallSpeed": Cb["ball"]["speed"] * 100, "BallSeenShot": -10.0, "ArcGravity": 981.0,  # (the ball's g: basket-contract.json)
        "WandStreakColor": hex_linear(Cb["streaks"]["wand"]["color"]), "RifleStreakColor": hex_linear(Cb["streaks"]["rifle"]["color"]),
        "WandStreakLife": Cb["streaks"]["wand"]["life"], "RifleStreakLife": Cb["streaks"]["rifle"]["life"],
        "WebStreakColor": hex_linear(Cb["streaks"]["web"]["color"]), "WebStreakLife": Cb["streaks"]["web"]["life"],  # #3233
        "RifleAhead": Cb["streaks"]["rifleFrom"]["ahead"] * 100, "RifleDown": Cb["streaks"]["rifleFrom"]["down"] * 100,
        "StreakGlow": wand_magic.SPARK_GLOW,
    })
    if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
        raise RuntimeError("Could not save the Nerf target in the Interaction level")


def validate(actors, P, cls):
    live = actors.get_all_level_actors()
    controllers = [a for a in live if a.actor_has_tag("nerf:controller")]
    parts_ = [a for a in live if a.actor_has_tag(TAG)]
    want = 1 + len(parts(P["target"])) + 1 + 2 + 2 * P["nerf"]["dart"]["max"]
    if len(controllers) != 1 or controllers[0].get_class() != cls or len(parts_) != want:
        raise RuntimeError(f"Expected one Nerf controller and {want} parts, found {len(controllers)}, {len(parts_)}")
    measured = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    tags = [i["id"] for i in measured["interaction"]["carry"]["items"] if i["id"].startswith("furn_nerf_blaster_")]
    if len(tags) != 3:  # (the blasters themselves are in the l1007 zone's level, found by their ids at play)
        raise RuntimeError(f"Expected the three exported blasters as carry items, found {len(tags)} (import the l1007 zone)")
    u.log(f"LUNDEN_NERF_OK parts={len(parts_)} blasters={len(tags)}")


def build(check):
    P = params()
    digest = hashlib.sha256(json.dumps(P, sort_keys=True).encode())
    for module in (Path(__file__), Path(v.__file__), Path(nerf_audio.__file__), Path(lift_audio.__file__), Path(nerf_shared.__file__), Path(wand_magic.__file__), Path(nerf_break.__file__),
                   Path(bow_archery.__file__), Path(weapons_shared.__file__), Path(peer_torch.__file__), Path(plain_words.__file__)):
        digest.update(module.read_bytes().replace(b"\r\n", b"\n"))
    digest = digest.hexdigest()
    if check:
        cls = u.load_class(None, pp.class_path(ACTOR))
        if not cls or ASSETS.get_metadata_tag(ASSETS.load_asset(ACTOR), FLAG) != digest:
            raise RuntimeError("BP_LundenNerf is missing or stale: run build_nerf.py")
    else:
        sg = savegame()
        badge_class = u.load_class(None, pp.class_path(BADGE))
        if not badge_class:
            raise RuntimeError("Build the basketball (its badge widget) first")
        cls = make_controller(P, digest, sg, badge_class)
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world or not cls:
        raise RuntimeError("The kvarteret Interaction level and the Nerf controller are required")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if not check:
        # (the waves and the face keep their own stamps: a change elsewhere in the builder leaves those assets as they are)
        audio = hashlib.sha256(b"".join(m.read_bytes().replace(b"\r\n", b"\n") for m in (Path(nerf_audio.__file__), Path(lift_audio.__file__)))).hexdigest()
        face = hashlib.sha256(json.dumps([P["target"]["rings"], 2714]).encode()).hexdigest()
        splash = hashlib.sha256(json.dumps([P["marks"], 3061, Path(__file__).read_bytes().replace(b"\r\n", b"\n").count(b"splash")]).encode()).hexdigest()
        wand = hashlib.sha256(json.dumps([P["wands"], 3063]).encode() + Path(wand_magic.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        staging = PROJECT / "Saved" / "LundenNerf"
        staging.mkdir(parents=True, exist_ok=True)
        wand_mats = (wand_magic.star_material(STAR_MATERIAL, STAR_TEXTURE, staging, import_file, save, FLAG, wand),
                     wand_magic.spark_material(SPARK_MATERIAL, save, FLAG, wand))
        size = P["wands"]["magic"]["flutter"]["size"] * 100  # cm (Flutter's scale on the unit quad)
        fly_mat = wand_magic.fly_material(FLY_MATERIAL, FLY_TEXTURE, staging, import_file, save, FLAG, wand, wand_magic.FLY_HINGE * size)
        wand_mats += (wand_magic.fly_mesh(FLY_MESH, size, fly_mat, save, FLAG, wand),)
        install(world, actors, P, cls, sounds(audio), face_material(P, face), splash_material(splash), wand_mats)
    validate(actors, P, cls)


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
