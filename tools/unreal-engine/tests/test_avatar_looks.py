"""#2291: the look component against the web's look codes (tools/unreal-engine/avatar-looks.json, written from
src/config.js by avatar-looks.mjs, which checks the same table against the web's decoder for thousands of looks).

1. Code round trip. For every sample (legacy 7 and 9 digits, chosen heights 100/188/200, extended tags, a wire code)
   BPC_LundenLook.ParseLook accepts the code and EncodeLook gives the web's own encodeAvatarLook(decodeAvatarLook(code))
   back: the code itself for every canonical code, 9 digits for a 7-digit one, without the wire tags d and s. Every
   field of the table reads the web's value. Malformed codes are refused, and a malformed extension is dropped, as
   the web does (avatar-looks.json edgeCases).
2. The figure. On a BP_LundenAvatar, Look.ApplyLook(code) for every avatar-parts.json sample shows exactly the web
   pieces the look's rules pick, colours every region as the web's own figure does (linear RGB read back from
   avatarModelGeometry), scales the figure as the web (avatarProportions or the seeded tall) and stands as tall as the
   web's bind-pose figure (within 1 cm, where the web's head keeps its size); BP_LundenAvatar gets the code and scales.
   #2348: for every sample and avatar-parts.json shapeCases the body build's and hair length's morph weights on the
   figure and age's material values (AgeA, AgeB) are the web's (avatarBuildStep, avatarShape, ageParams), and every
   piece carries the morph targets the export wrote. The face and head sliders' morph weights and the eye's EyeScale
   (faceShape's uEye) too, and the skin's details (avatar-parts.json skinCases: M_LundenLook's SkinVar / SkinMake) with
   the export's spot table in the material. The top's pattern and the metal (clothCases: ClothMetal), Metallic on the
   material, and the clear lenses' section (M_LundenLookLens) on the two rim pieces.
3. Play (PIE on L_Lunden, the save slot set aside by save_isolation): the hall mirror (Level_LundenMirror) has the
   player's own figure in the plain look; the look menu applies a typed code (the child's head bone grows as the
   web's), refuses an invalid one, saves the chosen one; the figure stands at the player's feet and the capture is the
   player's camera reflected in the glass (1 cm); after a restart (a second PIE) the figure wears the chosen look.

Run like the other tests: copy this file to unreal/Lunden/Content/Python/ (untracked; delete afterwards) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_avatar_looks
Writes Saved/avatar-looks-result.json and logs LUNDEN_AVATAR_LOOKS_TEST lines, then LUNDEN_AVATAR_LOOKS_TEST_OK.
"""
import json
import re
import sys
import time
from pathlib import Path

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
DATA = json.loads((PROJECT.parents[1] / "tools/unreal-engine/avatar-looks.json").read_text(encoding="utf-8"))
COMPONENT = "/Game/Lunden/Avatar/Looks/BPC_LundenLook.BPC_LundenLook_C"
holder = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.Actor, u.Vector(0, 0, 0))
look = u.new_object(u.load_class(None, COMPONENT), outer=holder)
result = {"engine": u.SystemLibrary.get_engine_version(), "samples": [], "edgeCases": []}
failures = []
names = [f["name"] for f in DATA["fields"]]
for s in DATA["samples"]:
    ok = look.call_method("ParseLook", (s["code"],))
    code = look.call_method("EncodeLook")
    stored = look.get_editor_property("LookCode")
    got = {n: look.call_method("LookField", (n,)) for n in names}
    wrong = {n: (got[n], s["fields"][n]) for n in names if got[n] != s["fields"][n]}
    entry = {"what": s["what"], "code": s["code"], "valid": ok, "encoded": code, "web": s["encoded"], "fieldsWrong": wrong}
    result["samples"].append(entry)
    u.log(f"LUNDEN_AVATAR_LOOKS_TEST {s['what']}: {s['code']} -> {code} (web {s['encoded']}), {len(names) - len(wrong)}/{len(names)} fields")
    if not ok or code != s["encoded"] or stored != code or wrong:
        failures.append(f"{s['what']}: valid {ok}, {code} vs web {s['encoded']}, stored {stored}, fields {wrong}")
for case in DATA["edgeCases"]:
    ok = look.call_method("ParseLook", (case["code"],))
    got = look.call_method("EncodeLook") if ok else ""
    result["edgeCases"].append({**case, "unrealValid": ok, "unrealEncoded": got})
    if ok != case["valid"] or got != case["encoded"]:
        failures.append(f"{case['code']!r}: Unreal valid {ok} {got!r}, web valid {case['valid']} {case['encoded']!r}")
for index, expected in enumerate(DATA["faceCases"]):
    face, width = divmod(index, 9)
    look.call_method("ParseLook", (expected,))
    if (look.get_editor_property("Face") != face or look.call_method("LookField", ("headWidth",)) != width
            or look.call_method("EncodeLook") != expected):
        failures.append(f"face {face} width {width}: failed to read {expected}")
    for key, table in DATA["faceSteps"].items():
        raw = width if key == "headWidth" else 4
        if look.call_method("FaceStep", (key,)) != table[9 * face + raw]:
            failures.append(f"{expected}: wrong adjusted step for {key}")
    for keys in ((("face", face), ("headWidth", width)), (("headWidth", width), ("face", face))):
        edited = "012340100"
        for key, value in keys:
            edited = look.call_method("SetChoice", (edited, key, value))
        if edited != expected or look.get_editor_property("Face") != face:
            failures.append(f"{keys}: {edited}, expected {expected}")
result["faceCases"] = len(DATA["faceCases"])
# Both the persisted and wire encoders pack complete groups if the extension would exceed 60.
# Editing one packed step may move back to the uncompressed format.
store = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
result["compactCases"] = []
for case in DATA["compactCases"]:
    code = case["code"]
    ok = look.call_method("ParseLook", (code,))
    encoded = look.call_method("EncodeLook")
    fields = {name: look.call_method("LookField", (name,)) for name in case["fields"]}
    edited = look.call_method("SetChoice", (code, "jaw", 4))
    kept = store.call_method("KeepOlofFace", (encoded, True, world))
    entry = {"code": code, "encoded": encoded, "fields": fields, "edited": edited, "kept": kept}
    result["compactCases"].append(entry)
    if not ok or any(value != case[key] for key, value in entry.items()):
        failures.append(f"compact: {entry}, expected {case}")
del world, store
holder.destroy_actor()

PARTS = json.loads((PROJECT.parents[1] / "tools/unreal-engine/avatar-parts.json").read_text(encoding="utf-8"))
AVATAR = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C"
avatar = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.load_class(None, AVATAR), u.Vector(0, 0, 0))
look = [c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look"]
result["figures"] = []
if len(look) != 1:
    failures.append(f"BP_LundenAvatar has no Look component: {[c.get_name() for c in avatar.get_components_by_class(u.ActorComponent)]}")
else:
    look = look[0]
    for s in PARTS["samples"]:
        applied = look.call_method("ApplyLook", (s["code"],))
        figure = look.get_editor_property("Figure")
        comps = [figure] + [c for c in look.get_editor_property("PieceComps") if c.get_editor_property("skeletal_mesh_asset")]
        shown = sorted(c.get_editor_property("skeletal_mesh_asset").get_name() for c in comps)
        wrong = []
        if not applied:
            wrong.append("not applied")
        if shown != sorted(s["pieces"]):
            wrong.append(f"pieces {sorted(set(shown) ^ set(s['pieces']))}")
        for region, rgb in s["linear"].items():
            c = look.get_editor_property("Colour" + region[0].upper() + region[1:])
            if max(abs(c.r - rgb[0]), abs(c.g - rgb[1]), abs(c.b - rgb[2])) > 2e-3:
                wrong.append(f"{region} {c.r:.4f},{c.g:.4f},{c.b:.4f} vs web {rgb}")
        scale = look.get_editor_property("FigureScale")
        # (the box itself: #3277 enlarges the pieces' culling boxes by their bounds scale)
        boxes = [(*u.SystemLibrary.get_component_bounds(c)[:2], c.get_editor_property("bounds_scale")) for c in comps]
        top = max(o.z + e.z / k for o, e, k in boxes)
        entry = {"code": s["code"], "pieces": len(shown), "scale": [scale.x, scale.z], "head": look.get_editor_property("HeadScale"),
                 "topCm": round(top, 3), "webCm": s["heightCm"]}
        if s["scale"]:
            if abs(scale.x - s["scale"]["x"]) > 1e-4 or abs(scale.z - s["scale"]["y"]) > 1e-4 or abs(entry["head"] - s["scale"]["head"]) > 1e-4:
                wrong.append(f"scale {scale.x},{scale.z},{entry['head']} vs web {s['scale']}")
            if s["scale"]["head"] == 1 and abs(top - s["heightCm"]) > 1.0:
                wrong.append(f"height {top:.2f} cm vs web {s['heightCm']} cm")
        if avatar.get_editor_property("LookCode") != look.get_editor_property("LookCode") or \
                abs(avatar.get_editor_property("HeightScale") - scale.z) > 1e-6:
            wrong.append("BP_LundenAvatar did not get the code and scale")
        entry["wrong"] = wrong
        result["figures"].append(entry)
        u.log(f"LUNDEN_AVATAR_LOOKS_TEST figure {s['code']}: {len(shown)} pieces, top {top:.2f} cm (web {s['heightCm']}), "
              f"{'ok' if not wrong else wrong}")
        if wrong:
            failures.append(f"figure {s['code']}: {wrong}")
    # #3399. A valid mesh is insufficient: an unbound section renders as
    # WorldGridMaterial. Check the actual overrides after every appearance change.
    result["portraits"] = []
    for case in PARTS["portrait"]["skin"]:
        code = case["code"]
        wrong = [] if look.call_method("ApplyLook", (code,)) else ["not applied"]
        head = look.get_editor_property("PortraitMesh")
        mesh = head.get_skeletal_mesh_asset()
        if mesh.get_name() != PARTS["portrait"]["name"] or not head.is_visible():
            wrong.append("missing common portrait")
        if hasattr(mesh, "get_all_morph_target_names"):
            missing = set(PARTS["portrait"]["morphs"]) - set(map(str, mesh.get_all_morph_target_names()))
            if missing:
                wrong.append(f"missing head morphs {sorted(missing)}")
        slots = [head.get_material(i) for i in range(2)]
        names_on_head = [m.get_base_material().get_name() if m else None for m in slots]
        if names_on_head != ["M_AvatarPortraitSkin", "M_AvatarPortraitEyes"] or not all(
                isinstance(m, u.MaterialInstanceDynamic) and m.get_base_material().get_editor_property("used_with_morph_targets")
                for m in slots):
            wrong.append(f"portrait material fallback {names_on_head}")
        else:
            body = look.get_editor_property("Mat")
            for key in ("Skin", "Brow", "Lips", "SkinMake", "SkinVar", "AgeA", "AgeB", "Iris"):
                actual = slots[int(key == "Iris")].get_vector_parameter_value(key)
                if actual != body.get_vector_parameter_value(key):
                    wrong.append(f"wrong portrait {key} {actual}")
            tile = slots[0].get_vector_parameter_value("Tile")
            if max(abs(x-y) for x, y in zip([tile.r, tile.g, tile.b, tile.a],
                   [case["tile"] % 4, case["tile"] // 4, case["flip"], case["strength"]])) > 1e-4:
                wrong.append(f"wrong skin atlas {tile} vs {case}")
        for key, v in (("MouthValue", .6), ("ExprSmile", .2), ("BlinkValue", 1.), ("GazeX", -.0021), ("GazeY", .0013)):
            look.set_editor_property(key, v, u.PropertyAccessChangeNotifyMode.NEVER)
        look.call_method("PushLifeMaterial", ())
        for name, v in (("speech", .6), ("smile", .2), ("blink", 1.), ("gaze_right", -.5), ("gaze_up", .5)):
            if abs(head.get_morph_target(name) - v) > 1e-5:
                wrong.append(f"portrait did not animate {name}")
        result["portraits"].append({"code": code, "materials": names_on_head, "wrong": wrong})
        if wrong:
            failures.append(f"portrait {code}: {wrong}")
    # #2348: body build and hair length (the figure's morph targets, which the pieces follow) and age (the material)
    result["shapes"] = []
    for case in [{"code": x["code"], **x["shape"]} for x in PARTS["samples"]] + PARTS["shapeCases"]:
        applied = look.call_method("ApplyLook", (case["code"],))
        figure, mat = look.get_editor_property("Figure"), look.get_editor_property("Mat")
        got = {n: figure.get_morph_target(n) for n in case["morphs"]}
        a, b = mat.get_vector_parameter_value("AgeA"), mat.get_vector_parameter_value("AgeB")
        age = [a.r, a.g, a.b, b.r, b.g, b.b]
        wrong = [f"{n} {got[n]:.4f} vs web {w}" for n, w in case["morphs"].items() if abs(got[n] - w) > 1e-4]
        wrong += [f"age {[round(v, 4) for v in age]} vs web {case['age']}"] if max(abs(x - y) for x, y in zip(age, case["age"])) > 1e-4 else []
        e = mat.get_vector_parameter_value("EyeScale")
        if "eye" in case and max(abs(x - y) for x, y in zip((e.r, e.g, e.b), case["eye"])) > 1e-4:
            wrong.append(f"EyeScale {[round(v, 4) for v in (e.r, e.g, e.b)]} vs web {case['eye']}")
        if not applied:
            wrong.append("not applied")
        result["shapes"].append({"code": case["code"], "morphs": got, "age": age, "wrong": wrong})
        u.log(f"LUNDEN_AVATAR_LOOKS_TEST shape {case['code']}: {len(case['morphs'])} morphs, age {age[5]:.3f} {'ok' if not wrong else wrong}")
        if wrong:
            failures.append(f"shape {case['code']}: {wrong}")
    # #2348: the skin's details (freckles, birthmarks, uneven tone, eye make-up, blush) reach M_LundenLook as the web's
    # skinVarOf / makeupOf read them
    result["skin"] = []
    for case in PARTS["skinCases"]:
        applied = look.call_method("ApplyLook", (case["code"],))
        mat = look.get_editor_property("Mat")
        sv, sm = mat.get_vector_parameter_value("SkinVar"), mat.get_vector_parameter_value("SkinMake")
        got = [[sv.r, sv.g, sv.b, sv.a], [sm.r, sm.g, sm.b]]
        wrong = [] if applied else ["not applied"]
        if max(abs(x - y) for x, y in zip(got[0] + got[1], case["skinVar"] + case["skinMake"])) > 1e-6:
            wrong.append(f"SkinVar/SkinMake {got} vs web {[case['skinVar'], case['skinMake']]}")
        result["skin"].append({"code": case["code"], "got": got, "wrong": wrong})
        u.log(f"LUNDEN_AVATAR_LOOKS_TEST skin {case['code']}: {got} {'ok' if not wrong else wrong}")
        if wrong:
            failures.append(f"skin {case['code']}: {wrong}")
    # #2348: the top's pattern and the metal reach M_LundenLook as the web's effectivePattern / uRingColor read them
    result["cloth"] = []
    for case in PARTS["clothCases"]:
        applied = look.call_method("ApplyLook", (case["code"],))
        mat = look.get_editor_property("Mat")
        cm = mat.get_vector_parameter_value("ClothMetal")
        m_tag = re.search(r"m(\d+)", case["code"][9:])
        outer = (int(m_tag.group(1)) // 3) % 3 if m_tag else 0  # (config.js: m = cut + 3 * (outer + 3 * outerMode) + 18 * pattern)
        want = [0 if look.get_editor_property("OuterWorn") and outer else case["pattern"], case["metal"]]
        got = [cm.r, cm.g]
        wrong = [] if applied else ["not applied"]
        if max(abs(x - y) for x, y in zip(got, want)) > 1e-6:
            wrong.append(f"ClothMetal {got} vs web {want}")
        result["cloth"].append({"code": case["code"], "got": got, "want": want, "wrong": wrong})
        u.log(f"LUNDEN_AVATAR_LOOKS_TEST cloth {case['code']}: {got} {'ok' if not wrong else wrong}")
        if wrong:
            failures.append(f"cloth {case['code']}: {wrong}")
    # the clear lenses: the rim pieces' second section wears M_LundenLookLens (translucent), every other section M_LundenLook
    lens_mat = u.EditorAssetLibrary.load_asset("/Game/Lunden/Avatar/Looks/M_LundenLookLens")
    if not lens_mat or lens_mat.get_editor_property("blend_mode") != u.BlendMode.BLEND_TRANSLUCENT:
        failures.append("M_LundenLookLens is missing or not translucent")
    lens_pieces = 0
    for p in PARTS["pieces"]:
        mesh = u.EditorAssetLibrary.load_asset("/Game/Lunden/Avatar/Looks/Pieces/" + p["name"])
        lens_pieces += len(mesh.get_editor_property("materials")) == 2
    if lens_pieces != 2:
        failures.append(f"{lens_pieces} pieces with the clear lenses' section, want 2 (round and square rims)")
    # in play the component gives that section M_LundenLookLens (the first one the look's M_LundenLook instance)
    for code in ("012340100g1", "310231011177g2"):
        look.call_method("ApplyLook", (code,))
        shown = [c for c in look.get_editor_property("PieceComps") if c.get_editor_property("skeletal_mesh_asset")]
        lensed = [c.get_material(1).get_name() for c in shown if c.get_num_materials() == 2]
        if lensed != ["M_LundenLookLens"]:
            failures.append(f"{code}: the lens sections wear {lensed}, want one M_LundenLookLens")
    u.log(f"LUNDEN_AVATAR_LOOKS_TEST lens: {lens_pieces} rim pieces with M_LundenLookLens")
    # #3482: the grown hairstyles, the beards and the brows wear M_LundenHair, on the asset and as each figure's own instance
    for p in PARTS["pieces"]:
        if "hair" in p:
            slot = u.EditorAssetLibrary.load_asset("/Game/Lunden/Avatar/Looks/Pieces/" + p["name"]).get_editor_property("materials")[0]
            material = slot.get_editor_property("material_interface")
            if not material or material.get_name() != "M_LundenHair":
                failures.append(f"{p['name']} does not wear M_LundenHair")
    for code, want in (("012340100", ["SKM_LundenHair_short", "SKM_LundenWhiskers_brows"]),
                       ("012341100q155", ["SKM_LundenHair_over_ears", "SKM_LundenWhiskers_brows"]),
                       ("012340103", ["SKM_LundenHair_short", "SKM_LundenWhiskers_brows", "SKM_LundenWhiskers_full"]), ("012340100s9", [])):
        look.call_method("ApplyLook", (code,))
        worn = sorted((c.get_editor_property("skeletal_mesh_asset").get_name(), c.get_material(0).get_base_material().get_name())
                      for c in look.get_editor_property("HairComps"))
        if worn != [(name, "M_LundenHair") for name in want]:
            failures.append(f"{code}: grown hair {worn}, want {want}")
    look_mat_m = u.EditorAssetLibrary.load_asset("/Game/Lunden/Avatar/Looks/M_LundenLook")
    if not u.MaterialEditingLibrary.get_material_property_input_node(look_mat_m, u.MaterialProperty.MP_METALLIC):
        failures.append("M_LundenLook has nothing on Metallic (#2348 the rings' metal)")
    # the material's skin code and its constant tables (spots per seed and tone) are the export's
    look_mat = u.EditorAssetLibrary.load_asset("/Game/Lunden/Avatar/Looks/M_LundenLook")
    base = u.MaterialEditingLibrary.get_material_property_input_node(look_mat, u.MaterialProperty.MP_BASE_COLOR)
    codes = [base.get_editor_property("code")] if isinstance(base, u.MaterialExpressionCustom) else []
    first = PARTS["skin"]["spots"][0]
    if not codes or "svSpots" not in codes[0] or f"float4({first[0]:.6f}, {first[1]:.6f}, {first[2]:.6f}, {first[3]:.6f})" not in codes[0]:
        failures.append("M_LundenLook's base colour has no spot table from avatar-parts.json")
    for prop in (u.MaterialProperty.MP_AMBIENT_OCCLUSION, u.MaterialProperty.MP_NORMAL):
        if not u.MaterialEditingLibrary.get_material_property_input_node(look_mat, prop):
            failures.append(f"M_LundenLook has nothing on {prop} (#2348 the age folds' cavity and bump)")
    # without the usage flag every piece with a morph target draws with the default material (grey) outside the editor
    if not u.EditorAssetLibrary.load_asset("/Game/Lunden/Avatar/Looks/M_LundenLook").get_editor_property("used_with_morph_targets"):
        failures.append("M_LundenLook is not used_with_morph_targets")
    # the pieces carry the morphs the export wrote (a piece without them would keep the bind shape)
    for p in PARTS["pieces"]:
        mesh = u.EditorAssetLibrary.load_asset("/Game/Lunden/Avatar/Looks/Pieces/" + p["name"])
        have = sorted(str(n) for n in mesh.get_all_morph_target_names()) if hasattr(mesh, "get_all_morph_target_names") else None
        if have is not None and have != sorted(p.get("morphs", [])):
            failures.append(f"{p['name']} morphs {have} vs export {sorted(p.get('morphs', []))}")
avatar.destroy_actor()
result["failures"] = failures
out = PROJECT / "Saved/avatar-looks-result.json"
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
MENU = "/Game/Lunden/Avatar/Looks/WBP_LundenLookMenu.WBP_LundenLookMenu_C"
CHILD, CHOSEN = "000000000100", PARTS["samples"][14]["code"]
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
world = editor.get_editor_world()
if not u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C")):
    # before compose_world.py has the world-levels.json row in the map: add the sub-level in memory only (never saved)
    u.EditorLevelUtils.add_level_to_world(world, "/Game/Lunden/Avatar/Looks/Level_LundenMirror", u.LevelStreamingAlwaysLoaded)
    result["mirrorLevelAddedForTheTest"] = True
saved_slot = save_isolation.isolate()
result["play"] = {}


def check(ok, what):
    result["play"][what] = bool(ok)
    u.log(f"LUNDEN_AVATAR_LOOKS_TEST play {what}: {'ok' if ok else 'FAILED'}")
    if not ok:
        failures.append("play: " + what)


def play():
    levels.editor_request_begin_play()
    deadline = time.monotonic() + 180
    game = None
    while not game:
        if time.monotonic() > deadline:
            raise RuntimeError("PIE did not start")
        game = editor.get_game_world()
        yield
    # #3279: the world stands still for its first hundred-odd frames while it loads: wait on its clock, not on frames
    while u.GameplayStatics.get_time_seconds(game) < 1.5:
        if time.monotonic() > deadline:
            raise RuntimeError("the game world does not tick")
        yield
    return game


def mirror_of(game):
    found = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, MIRROR))
    return found[0] if len(found) == 1 else None


def look_of(avatar):
    return [c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look"][0]


def finish():
    result["failures"] = failures
    out.write_text(json.dumps(result, indent=1, default=str) + "\n", encoding="utf-8")
    if failures:
        raise RuntimeError(f"{len(failures)} failures, first: {failures[:5]}")
    u.log(f"LUNDEN_AVATAR_LOOKS_TEST_OK {len(DATA['samples'])} codes round-trip with {len(names)} fields each, "
          f"{len(DATA['edgeCases'])} boundary cases answered as the web, {len(result['figures'])} figures as the web's, "
          f"menu, mirror and a restart in play; result {out}")


@u.AutomationScheduler.add_latent_command
def in_play():
    try:
        game = yield from play()
        mirror = mirror_of(game)
        check(mirror is not None, "one hall mirror in L_Lunden")
        avatar = mirror.get_editor_property("Avatar") if mirror else None
        check(avatar is not None and look_of(avatar).get_editor_property("CaptureOnly"), "the player's own capture-only figure")
        if avatar:
            look = look_of(avatar)
            check(look.get_editor_property("LookCode") == DATA["freshLooks"][""], "a fresh save matches the web")
            pc = u.GameplayStatics.get_player_controller(game, 0)
            # through the menu's own button path (ui-extensions.json row "Look": WBP_LundenMenu.OpenExtension)
            ui = [c for c in pc.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenUI_C"]
            ui[0].get_editor_property("Menu").call_method("OpenExtension", (u.load_class(None, MENU),))
            yield
            menus = [w for w in u.ObjectIterator(u.load_class(None, MENU)) if not w.get_name().startswith("Default__")
                     and w.get_world() == game]
            check(len(menus) == 1, "the menu button opens the look menu")
            menu = menus[0]
            box = menu.get_editor_property("CodeBox")
            box.set_text(CHILD)
            check(menu.call_method("Apply") and look.get_editor_property("LookCode") == CHILD, "the menu applies a typed code")
            for _ in range(5):
                yield
            figure = look.get_editor_property("Figure")
            anim = figure.get_anim_instance()
            scale = figure.get_socket_transform("head", u.RelativeTransformSpace.RTS_COMPONENT).scale3d
            want = [s_["scale"]["head"] for s_ in PARTS["samples"] if s_["code"] == CHILD][0]
            result["play"]["headScale"] = [anim.get_editor_property("HeadScale").x if anim else None, scale.z, want]
            check(abs(scale.z - want) < 1e-3, f"the child's head bone grows by {want:.3f} (got {scale.z:.3f})")
            box.set_text("abc")
            check(not menu.call_method("Apply") and look.get_editor_property("LookCode") == CHILD, "an invalid code changes nothing")
            box.set_text(" " + CHOSEN + " ")
            check(menu.call_method("Apply") and look.get_editor_property("LookCode") == CHOSEN, "the chosen code is applied and kept")
            view = DATA["mirror"]["view"]["unreal"]
            pawn = u.GameplayStatics.get_player_pawn(game, 0)
            pawn.teleport(u.Vector(view[0], view[1], 100.0), u.Rotator(roll=0, pitch=0, yaw=DATA["mirror"]["view"]["unrealYaw"]))
            pc.set_control_rotation(u.Rotator(roll=0, pitch=0, yaw=DATA["mirror"]["view"]["unrealYaw"]))
            for _ in range(40):
                yield
            cam = u.GameplayStatics.get_player_camera_manager(game, 0).get_camera_location()
            p0, n = mirror.get_actor_location(), mirror.get_actor_forward_vector()
            d = (cam - p0).dot(n)
            want_loc = cam - n * (2 * d)
            got = mirror.get_editor_property("Capture").get_world_location()
            result["play"]["capture"] = {"camera": [cam.x, cam.y, cam.z], "capture": [got.x, got.y, got.z],
                                         "expected": [want_loc.x, want_loc.y, want_loc.z], "glass": [p0.x, p0.y, p0.z], "normal": [n.x, n.y, n.z]}
            check((got - want_loc).length() < 1.0, f"the capture is the camera reflected in the glass ({(got - want_loc).length():.2f} cm)")
            feet = pawn.get_nav_agent_location()
            at = avatar.get_actor_location()
            result["play"]["feet"] = {"player": [feet.x, feet.y, feet.z], "figure": [at.x, at.y, at.z]}
            check((avatar.get_actor_location() - feet).length() < 1.0, "the figure stands at the player's feet")
        levels.editor_request_end_play()
        for _ in range(30):
            yield
        game = yield from play()
        mirror = mirror_of(game)
        again = mirror.get_editor_property("Avatar") if mirror else None
        check(again is not None and look_of(again).get_editor_property("LookCode") == CHOSEN, "the chosen look survives a restart")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
        finish()
    except Exception:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
        raise
