"""#2619, #2823: the visitor's first-person arms, hands, motions and avatar look on BPC_LundenHand, matching src/hand.js.

Meshes come from two web-derived sources:
- measurements.json interaction.carry.hand (export-hand.js): the hand relaxed & grip poses, cuff and sleeved arm, plus
  per-carry-item held poses.
- tools/unreal-engine/hand-contract.json (hand-contract.mjs): motion constants, avatar look palettes, per-pose ring
  transforms, and extra meshes (spread hand, bare arm, water drops, 5 ring meshes, 3 bracelets, 3 watches).

Not run on its own: build_hand.py calls it.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import unreal as u

import asset_reuse
import player_parts as pp
import river_material
import hand_look
import hand_motion

DIR = "/Game/Lunden/Player/Hand"
TEMPLATE = "/Engine/BasicShapes/Plane"  # a duplicated stock mesh gives a valid asset with one material slot
PARTS = ("hand", "cuff", "arm")
EXTRA_CURLS = (0.0, 0.15, 0.30, 0.45, 1.0)
WEB_MESH = "SM_LundenHand_web"  # #3233: the web shooter's hand (hand.js POSES.web)
FUNCTIONS = ("MakeHand",) + hand_look.FUNCTIONS + hand_motion.FUNCTIONS
MESH = pp.BP.get_object_reference_type(u.StaticMesh.static_class())
PART = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
TRANSFORM = pp.BP.get_struct_type(u.Transform.static_struct())
VARIABLES = {
    "HandParts": pp.array(PART), "HandPartMeshes": pp.array(MESH), "HandPartTransforms": pp.array(TRANSFORM),
    "HandShown": pp.INT, "CuffMesh": MESH,
    **hand_look.VARIABLES,
    **hand_motion.VARIABLES,
}
ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary

TOOLS_DIR = Path(__file__).resolve().parents[1]
CONTRACT_PATH = TOOLS_DIR / "hand-contract.json"


def load_contract():
    return json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))


def load_extra_meshes(contract):
    """Load Saved/hand-meshes.json, generating it with node hand-contract.mjs --meshes if missing or stale."""
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    dest = project / "Saved/hand-meshes.json"
    want = contract["meshesSha256"]
    if not dest.is_file() or hashlib.sha256(dest.read_bytes()).hexdigest() != want:
        script = TOOLS_DIR / "hand-contract.mjs"
        res = subprocess.run(["node", str(script), "--meshes", str(dest)], capture_output=True, text=True, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"hand-contract.mjs --meshes failed (exit {res.returncode}): {res.stderr or res.stdout}")
        if hashlib.sha256(dest.read_bytes()).hexdigest() != want:
            raise RuntimeError(f"{dest} SHA-256 differs from hand-contract.json ({want[:16]})")
    return json.loads(dest.read_text(encoding="utf-8"))


def curl_name(curl):
    return f"SM_LundenHand_{round(100 * float(curl)):03d}"


def linear(rgb):
    def channel(c):
        c /= 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    return u.LinearColor(channel((rgb >> 16) & 255), channel((rgb >> 8) & 255), channel(rgb & 255), 1)


def save(asset):
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def _fresh_material(name):
    """#3161, #3233: the material rebuilt inside the same asset, so the hand meshes and BPC_LundenHand that use it keep
    their reference (deleting it made the commandlet load every referencer; the suit's art is added without rewriting
    the meshes, build_hand.py --reuse-art)."""
    path = DIR + "/" + name
    return asset_reuse.fresh_material(path), path


def skin_material(contract):
    """Dynamic skin material: SkinColor (lerped x0.88 by Wet) x VertexColor shade, Roughness 0.62 -> 0.24 by Wet, SkinGlow.
    #3233: Glove 1 = the suit's gloves, a uniform finish without the creases' shade (hand.js suitHands: no vertexColors)."""
    m, path = _fresh_material("M_LundenHandSkin")
    defs = contract["colours"]["defaults"]
    wet_k = contract["constants"]["wet"]
    gain = river_material.display_gain()
    c_def = linear(defs["skin"])
    g_def = linear(defs["skinGlow"])

    skin_p = MEL.create_material_expression(m, u.MaterialExpressionVectorParameter, -1000, 0)
    skin_p.set_editor_property("parameter_name", "SkinColor")
    skin_p.set_editor_property("default_value", c_def)

    wet_p = MEL.create_material_expression(m, u.MaterialExpressionScalarParameter, -1000, 260)
    wet_p.set_editor_property("parameter_name", "Wet")
    wet_p.set_editor_property("default_value", 0.0)

    shade_k = MEL.create_material_expression(m, u.MaterialExpressionConstant, -1000, 140)
    shade_k.set_editor_property("r", float(wet_k["shade"]))
    wet_col = MEL.create_material_expression(m, u.MaterialExpressionMultiply, -780, 120)
    tint = MEL.create_material_expression(m, u.MaterialExpressionLinearInterpolate, -560, 0)
    vc = MEL.create_material_expression(m, u.MaterialExpressionVertexColor, -780, 180)
    glove_p = MEL.create_material_expression(m, u.MaterialExpressionScalarParameter, -780, 620)
    glove_p.set_editor_property("parameter_name", "Glove")
    glove_p.set_editor_property("default_value", 0.0)
    one = MEL.create_material_expression(m, u.MaterialExpressionConstant, -780, 540)
    one.set_editor_property("r", 1.0)
    shade = MEL.create_material_expression(m, u.MaterialExpressionLinearInterpolate, -560, 180)
    base = MEL.create_material_expression(m, u.MaterialExpressionMultiply, -320, 0)

    r0 = MEL.create_material_expression(m, u.MaterialExpressionConstant, -780, 320)
    r0.set_editor_property("r", float(wet_k["dryRough"]))
    r1 = MEL.create_material_expression(m, u.MaterialExpressionConstant, -780, 420)
    r1.set_editor_property("r", float(wet_k["wetRough"]))
    rough = MEL.create_material_expression(m, u.MaterialExpressionLinearInterpolate, -320, 320)

    glow_p = MEL.create_material_expression(m, u.MaterialExpressionVectorParameter, -560, 500)
    glow_p.set_editor_property("parameter_name", "SkinGlow")
    glow_p.set_editor_property("default_value", u.LinearColor(g_def.r * gain, g_def.g * gain, g_def.b * gain, 1.0))

    ok = all((
        MEL.connect_material_expressions(skin_p, "", wet_col, "A"),
        MEL.connect_material_expressions(shade_k, "", wet_col, "B"),
        MEL.connect_material_expressions(skin_p, "", tint, "A"),
        MEL.connect_material_expressions(wet_col, "", tint, "B"),
        MEL.connect_material_expressions(wet_p, "", tint, "Alpha"),
        MEL.connect_material_expressions(tint, "", base, "A"),
        MEL.connect_material_expressions(vc, "", shade, "A"),
        MEL.connect_material_expressions(one, "", shade, "B"),
        MEL.connect_material_expressions(glove_p, "", shade, "Alpha"),
        MEL.connect_material_expressions(shade, "", base, "B"),
        MEL.connect_material_expressions(r0, "", rough, "A"),
        MEL.connect_material_expressions(r1, "", rough, "B"),
        MEL.connect_material_expressions(wet_p, "", rough, "Alpha"),
        MEL.connect_material_property(base, "", u.MaterialProperty.MP_BASE_COLOR),
        MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS),
        MEL.connect_material_property(glow_p, "", u.MaterialProperty.MP_EMISSIVE_COLOR),
    ))
    if not ok:
        raise RuntimeError("Could not wire " + path)
    MEL.recompile_material(m)
    save(m)
    return m


def sleeve_material(contract):
    """Dynamic sleeve material: SleeveColor parameter, roughness 0.85."""
    m, path = _fresh_material("M_LundenHandSleeve")
    c_def = linear(contract["colours"]["defaults"]["sleeve"])
    col_p = MEL.create_material_expression(m, u.MaterialExpressionVectorParameter, -600, 0)
    col_p.set_editor_property("parameter_name", "SleeveColor")
    col_p.set_editor_property("default_value", c_def)
    rough = MEL.create_material_expression(m, u.MaterialExpressionConstant, -320, 200)
    rough.set_editor_property("r", float(contract["colours"]["roughness"]["sleeve"]))
    ok = (MEL.connect_material_property(col_p, "", u.MaterialProperty.MP_BASE_COLOR)
          and MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS))
    if not ok:
        raise RuntimeError("Could not wire " + path)
    MEL.recompile_material(m)
    save(m)
    return m


def metal_material(contract):
    """Dynamic ring/bracelet/watch-case metal material: MetalColor parameter, roughness 0.4, metalness 0.3, soft emissive."""
    m, path = _fresh_material("M_LundenHandMetal")
    r_cfg = contract["colours"]["roughness"]
    gain = river_material.display_gain()
    c_def = linear(contract["colours"]["palettes"]["metal"][0]["rgb"])

    col_p = MEL.create_material_expression(m, u.MaterialExpressionVectorParameter, -600, 0)
    col_p.set_editor_property("parameter_name", "MetalColor")
    col_p.set_editor_property("default_value", c_def)
    rough = MEL.create_material_expression(m, u.MaterialExpressionConstant, -320, 160)
    rough.set_editor_property("r", float(r_cfg["metal"]))
    metal = MEL.create_material_expression(m, u.MaterialExpressionConstant, -320, 260)
    metal.set_editor_property("r", float(r_cfg["metalness"]))
    ek = MEL.create_material_expression(m, u.MaterialExpressionConstant, -600, 360)
    ek.set_editor_property("r", float(r_cfg["metalEmissive"]) * gain)
    emit = MEL.create_material_expression(m, u.MaterialExpressionMultiply, -320, 360)

    ok = all((
        MEL.connect_material_expressions(col_p, "", emit, "A"),
        MEL.connect_material_expressions(ek, "", emit, "B"),
        MEL.connect_material_property(col_p, "", u.MaterialProperty.MP_BASE_COLOR),
        MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS),
        MEL.connect_material_property(metal, "", u.MaterialProperty.MP_METALLIC),
        MEL.connect_material_property(emit, "", u.MaterialProperty.MP_EMISSIVE_COLOR),
    ))
    if not ok:
        raise RuntimeError("Could not wire " + path)
    MEL.recompile_material(m)
    save(m)
    return m


def drop_material(contract):
    """Translucent water drops on wet hands (src/hand.js dropMat: 0xf2f8fc, opacity 0.85, roughness 0.03, metalness 0.1)."""
    m, path = _fresh_material("M_LundenHandDrop")
    d_cfg = contract["colours"]["palettes"]["drop"]
    r_cfg = contract["colours"]["roughness"]
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    col = MEL.create_material_expression(m, u.MaterialExpressionConstant3Vector, -400, 0)
    col.set_editor_property("constant", linear(d_cfg["rgb"]))
    rough = MEL.create_material_expression(m, u.MaterialExpressionConstant, -400, 160)
    rough.set_editor_property("r", float(r_cfg["drop"]))
    metal = MEL.create_material_expression(m, u.MaterialExpressionConstant, -400, 260)
    metal.set_editor_property("r", float(r_cfg["dropMetalness"]))
    opac = MEL.create_material_expression(m, u.MaterialExpressionConstant, -400, 360)
    opac.set_editor_property("r", float(d_cfg["opacity"]))
    ok = all((
        MEL.connect_material_property(col, "", u.MaterialProperty.MP_BASE_COLOR),
        MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS),
        MEL.connect_material_property(metal, "", u.MaterialProperty.MP_METALLIC),
        MEL.connect_material_property(opac, "", u.MaterialProperty.MP_OPACITY),
    ))
    if not ok:
        raise RuntimeError("Could not wire " + path)
    MEL.recompile_material(m)
    save(m)
    return m


def solid_material(name, colour, roughness, emissive_scale=0.0):
    m, path = _fresh_material(name)
    c = linear(colour)
    tint = MEL.create_material_expression(m, u.MaterialExpressionConstant3Vector, -400, 0)
    tint.set_editor_property("constant", c)
    rough = MEL.create_material_expression(m, u.MaterialExpressionConstant, -400, 160)
    rough.set_editor_property("r", float(roughness))
    ok = (MEL.connect_material_property(tint, "", u.MaterialProperty.MP_BASE_COLOR)
          and MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS))
    if emissive_scale > 0:
        gain = river_material.display_gain()
        emit = MEL.create_material_expression(m, u.MaterialExpressionConstant3Vector, -400, 300)
        emit.set_editor_property("constant", u.LinearColor(c.r * emissive_scale * gain, c.g * emissive_scale * gain, c.b * emissive_scale * gain, 1.0))
        ok = ok and MEL.connect_material_property(emit, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not ok:
        raise RuntimeError("Could not wire " + path)
    MEL.recompile_material(m)
    save(m)
    return m


def _append_geometry(desc, group, data, curl=None):
    a = data["poses"][0]
    b = data["poses"][1] if curl is not None and len(data["poses"]) > 1 else a
    k = float(curl or 0)
    corners = []
    for i in range(len(a["position"]) // 3):
        p = [a["position"][3 * i + j] + k * (b["position"][3 * i + j] - a["position"][3 * i + j]) for j in range(3)]
        n = u.Vector(*[a["normal"][3 * i + j] + k * (b["normal"][3 * i + j] - a["normal"][3 * i + j]) for j in range(3)])
        n.normalize()
        vertex = desc.create_vertex()
        desc.set_vertex_position(vertex, u.Vector(*p))
        corner = desc.create_vertex_instance(vertex)
        if hasattr(desc, "set_vertex_instance_normal"):
            desc.set_vertex_instance_normal(corner, n)
        desc.set_vertex_instance_uv(corner, u.Vector2D(0, 0))
        if hasattr(desc, "set_vertex_instance_color"):
            s = data["shade"][i] if data["shade"] else 1.0
            desc.set_vertex_instance_color(corner, u.LinearColor(s, s, s, 1))
        corners.append(corner)
    t = data["triangles"]
    for i in range(0, len(t), 3):
        # (three's corner order, as build_bedcare.py: the camera frame's axis swap mirrors, and Unreal's front faces wind
        # the other way than three's, so the two cancel. Swapping two corners showed the hand's inside, #2823)
        desc.create_triangle(group, [corners[t[i]], corners[t[i + 1]], corners[t[i + 2]]])
    return len(corners), len(t) // 3


def mesh(name, data, mat, curl=None):
    """A single-material StaticMesh from exported vertices/normals/shades/triangles."""
    path = DIR + "/" + name
    if ASSETS.does_asset_exist(path):
        ASSETS.delete_asset(path)  # (#3161: rebuilding these meshes in place crashed a background worker, as New Year's)
    sm = u.EditorAssetLibrary.duplicate_asset(TEMPLATE, path)
    if not sm:
        raise RuntimeError("Could not create " + path)
    sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    group = desc.create_polygon_group()
    desc.set_polygon_group_material_slot_name(group, sm.get_editor_property("static_materials")[0].get_editor_property("material_slot_name"))
    nv, nt = _append_geometry(desc, group, data, curl)
    u.log(f"LUNDEN_HAND_MESH {name}: {nv} vertices, {nt} triangles")
    sm.build_from_static_mesh_descriptions([desc], False, False)
    sm.set_material(0, mat)
    save(sm)
    return sm


def multi_mesh(name, parts, materials_by_role):
    """A StaticMesh from multiple [role, mesh_data] parts (e.g. braided bracelet or 3-material watch)."""
    path = DIR + "/" + name
    if ASSETS.does_asset_exist(path):
        ASSETS.delete_asset(path)  # (#3161: rebuilding these meshes in place crashed a background worker, as New Year's)
    sm = u.EditorAssetLibrary.duplicate_asset(TEMPLATE, path)
    if not sm:
        raise RuntimeError("Could not create " + path)
    # Collapse duplicate roles into one slot while preserving slot order (for watches: 0=strap, 1=metal, 2=face/dial)
    slot_roles = []
    for part in parts:
        if part["role"] not in slot_roles:
            slot_roles.append(part["role"])
    static_mats = [u.StaticMaterial(material_interface=materials_by_role[r], material_slot_name=u.Name(r)) for r in slot_roles]
    sm.set_editor_property("static_materials", static_mats)
    sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    groups = {}
    for r in slot_roles:
        grp = desc.create_polygon_group()
        desc.set_polygon_group_material_slot_name(grp, u.Name(r))
        groups[r] = grp
    nv_tot, nt_tot = 0, 0
    for part in parts:
        nv, nt = _append_geometry(desc, groups[part["role"]], part["mesh"])
        nv_tot += nv
        nt_tot += nt
    u.log(f"LUNDEN_HAND_MESH {name}: {nv_tot} vertices, {nt_tot} triangles, slots={slot_roles}")
    sm.build_from_static_mesh_descriptions([desc], False, False)
    for idx, r in enumerate(slot_roles):
        sm.set_material(idx, materials_by_role[r])
    save(sm)
    return sm


def build_assets(hand, curls):
    """Build all hand materials and StaticMeshes (curls, spread, cuff, sleeved/bare arm, drops, rings, bracelets, watches)."""
    if not ASSETS.does_directory_exist(DIR):
        ASSETS.make_directory(DIR)
    contract = load_contract()
    extra = load_extra_meshes(contract)
    pal = contract["colours"]["palettes"]
    r_cfg = contract["colours"]["roughness"]

    materials = {
        "skin": skin_material(contract),
        "sleeve": sleeve_material(contract),
        "metal": metal_material(contract),
        "drop": drop_material(contract),
        "strap1": solid_material("M_LundenHandWatchStrap1", pal["strap"][0]["rgb"], r_cfg["strap"]),
        "strap2": solid_material("M_LundenHandWatchStrap2", pal["strap"][1]["rgb"], r_cfg["strap"]),
        "strap3": solid_material("M_LundenHandWatchStrap3", pal["strap"][2]["rgb"], r_cfg["strap"]),
        "dial": solid_material("M_LundenHandWatchDial", pal["dial"]["rgb"], r_cfg["dial"]),
        "face": solid_material("M_LundenHandWatchFace", pal["face"]["rgb"], r_cfg["face"], r_cfg["faceEmissive"]),
    }

    all_curls = sorted({round(float(k), 4) for k in curls} | set(EXTRA_CURLS))
    meshes = {curl_name(k): mesh(curl_name(k), hand["hand"], materials["skin"], k) for k in all_curls}
    meshes["spread"] = mesh("SM_LundenHand_spread", extra["handSpread"], materials["skin"])
    meshes["web"] = mesh(WEB_MESH, extra["handWeb"], materials["skin"])  # #3233
    meshes["cuff"] = mesh("SM_LundenHandCuff", hand["cuff"], materials["sleeve"])
    meshes["arm"] = mesh("SM_LundenHandArm", hand["arm"], materials["sleeve"])
    meshes["bareArm"] = mesh("SM_LundenHandBareArm", extra["bareArm"], materials["skin"])
    meshes["drops"] = mesh("SM_LundenHandDrops", extra["drops"], materials["drop"])
    for k in range(5):
        meshes[f"ring_{k}"] = mesh(f"SM_LundenHandRing_{k}", extra["rings"][k], materials["metal"])
    for m_idx in (1, 2, 3):
        meshes[f"bracelet_{m_idx}"] = multi_mesh(f"SM_LundenHandBracelet_{m_idx}", extra["bracelets"][m_idx - 1], materials)
        meshes[f"watch_{m_idx}"] = multi_mesh(f"SM_LundenHandWatch_{m_idx}", extra["watches"][m_idx - 1], materials)
    return meshes, materials, contract


def suit_art():
    """#3233, for build_hand.py --reuse-art: the suit's art (the web shooter's hand mesh, the skin material's Glove) when
    it is missing, without rewriting the other hand assets. Returns True when it built something."""
    have_mesh = ASSETS.does_asset_exist(DIR + "/" + WEB_MESH)
    skin_path = DIR + "/M_LundenHandSkin"
    have_glove = ASSETS.does_asset_exist(skin_path) and "Glove" in [
        str(name) for name in MEL.get_scalar_parameter_names(ASSETS.load_asset(skin_path))]
    if have_mesh and have_glove:
        return False
    contract = load_contract()
    skin = ASSETS.load_asset(skin_path) if have_glove else skin_material(contract)
    if not have_mesh:
        mesh(WEB_MESH, load_extra_meshes(contract)["handWeb"], skin)
    return True


def loaded(curls):
    all_curls = sorted({round(float(k), 4) for k in curls} | set(EXTRA_CURLS))
    names = {curl_name(k): curl_name(k) for k in all_curls}
    names.update(spread="SM_LundenHand_spread", web=WEB_MESH, cuff="SM_LundenHandCuff", arm="SM_LundenHandArm",
                 bareArm="SM_LundenHandBareArm", drops="SM_LundenHandDrops",
                 **{f"ring_{i}": f"SM_LundenHandRing_{i}" for i in range(5)},
                 **{f"bracelet_{i}": f"SM_LundenHandBracelet_{i}" for i in (1, 2, 3)},
                 **{f"watch_{i}": f"SM_LundenHandWatch_{i}" for i in (1, 2, 3)})
    materials = {f"M_LundenHand{k}" for k in ("Skin", "Sleeve", "Metal", "Drop")}
    found = {name: ASSETS.load_asset(DIR + "/" + name) if ASSETS.does_asset_exist(DIR + "/" + name) else None
             for name in set(names.values()) | materials}
    missing = sorted(name for name, asset in found.items() if not asset)
    if missing:
        raise RuntimeError("Missing hand assets (run build_hand.py): " + ", ".join(missing))
    return {key: found[name] for key, name in names.items()}



def curls_of(items):
    return sorted({float(i["hand"]["curl"]) for i in items if i.get("hand")} | set(EXTRA_CURLS))


def defaults(d, items, meshes, rotator, materials=None, contract=None):
    """Per item three entries (hand, cuff, arm) plus avatar look palettes and motion/ring tables."""
    found, poses = [], []
    for i in items:
        h = i.get("hand")
        for part in PARTS:
            if not h:
                found.append(None)
                poses.append(u.Transform())
                continue
            p = h["parts"][part]
            found.append(meshes[curl_name(h["curl"])] if part == "hand" else meshes[part])
            poses.append(u.Transform(u.Vector(*p["location"]), rotator(p["axes"]), u.Vector(*p["scale"])))
    d.set_editor_property("HandPartMeshes", found)
    d.set_editor_property("HandPartTransforms", poses)
    d.set_editor_property("HandShown", -2)
    d.set_editor_property("CuffMesh", meshes["cuff"])
    if contract is None:
        contract = load_contract()
    if materials is None:
        materials = {k: ASSETS.load_asset(DIR + "/" + n)
                     for k, n in (("skin", "M_LundenHandSkin"), ("sleeve", "M_LundenHandSleeve"), ("metal", "M_LundenHandMetal"))}
    hand_look.defaults(d, contract, materials, meshes)
    hand_motion.defaults(d, items, contract, meshes, curl_name, rotator)


def _add_mesh_comp(g, owner, parent):
    add = g.node_of("Actor:AddComponentByClass", target=owner, Class="/Script/Engine.StaticMeshComponent",
                    bManualAttachment=True, RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
    part = g.cast(pp.out(add, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class())
    g.run("SceneComponent:SetMobility", target=part, NewMobility="Movable")
    g.run("SceneComponent:K2_AttachToComponent", target=part, Parent=parent, SocketName="None", LocationRule="SnapToTarget",
          RotationRule="SnapToTarget", ScaleRule="SnapToTarget", bWeldSimulatedBodies=False)
    g.run("PrimitiveComponent:SetCollisionEnabled", target=part, NewType="NoCollision")
    g.run("PrimitiveComponent:SetCastShadow", target=part, NewCastShadow=False)  # (src/hand.js: no shadows)
    g.run("SceneComponent:SetVisibility", target=part, bNewVisibility=False, bPropagateToChildren=False)
    return part


def build(bp, me, camera, contract=None):
    if contract is None:
        contract = load_contract()
    pp.variables(bp, VARIABLES)
    hand_look.build(bp, me)

    # MakeHand(): create right & left arms (3 components each on camera manager) + 8 accessory/drop children on hands
    g, _ = pp.function(bp, "MakeHand")
    g.branch(g.op("Less_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("HandParts")), B=len(PARTS)))
    cam = camera(g)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=cam))
    g.run(me + ":InitLookMaterials")
    root = g.pure("Actor:K2_GetRootComponent", target=cam)
    owner = g.pure("ActorComponent:GetOwner")

    for arr in ("HandParts", "HandLeftParts"):
        for idx in range(len(PARTS)):
            part = _add_mesh_comp(g, owner, root)
            if idx == 1:
                g.run("StaticMeshComponent:SetStaticMesh", target=part, NewMesh=g.get("CuffMesh"))
            elif idx == 2:
                g.run("StaticMeshComponent:SetStaticMesh", target=part, NewMesh=g.get("SleevedArmMesh"))
            g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get(arr), NewItem=part)

    # Accessories & drops attached as children of RightHand (HandParts[0]) and LeftHand (HandLeftParts[0])
    # HandExtraParts order: 0 RightDrops, 1 LeftDrops, 2 RightRing, 3 LeftRing, 4 RightBracelet, 5 LeftBracelet, 6 RightWatch, 7 LeftWatch
    r_hand = g.item(g.get("HandParts"), 0)
    l_hand = g.item(g.get("HandLeftParts"), 0)
    for var_name, host, is_drops in (
        ("RightDrops", r_hand, True), ("LeftDrops", l_hand, True),
        ("RightRing", r_hand, False), ("LeftRing", l_hand, False),
        ("RightBracelet", r_hand, False), ("LeftBracelet", l_hand, False),
        ("RightWatch", r_hand, False), ("LeftWatch", l_hand, False),
    ):
        comp = _add_mesh_comp(g, owner, host)
        if is_drops:
            g.run("StaticMeshComponent:SetStaticMesh", target=comp, NewMesh=g.get("DropsMesh"))
        g.set(var_name, comp)
        g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("HandExtraParts"), NewItem=g.get(var_name))

    g.run(me + ":RefreshAccessories")

    hand_motion.build(bp, me, camera, contract)
