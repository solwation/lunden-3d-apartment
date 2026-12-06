"""#2619: the arm and hand that hold BPC_LundenHand's active thing in the view, as the web's src/hand.js.

The export (tools/unreal-engine/export-hand.js) poses the web's own Hand for every carry item's held pose and writes
`interaction.carry.hand` (the hand relaxed and closed, the cuff and the sleeve, in Unreal centimetres) and, per item,
`hand` (its curl and the three parts' poses in the camera's frame). This module builds the meshes (one hand per curl,
the hand's two poses mixed as the web's morph target does), their two materials and the hand component's graph:
MakeHand() adds three StaticMeshComponents to the player, attached to the camera manager like the held thing, and
PoseHand() (every tick) shows them at the active item's poses, or hides them while the hand is empty. Not run on its own:
build_hand.py calls it.
"""
import unreal as u

import player_parts as pp
import river_material

DIR = "/Game/Lunden/Player/Hand"
TEMPLATE = "/Engine/BasicShapes/Plane"  # a duplicated stock mesh gives a valid asset with one material slot
PARTS = ("hand", "cuff", "arm")
FUNCTIONS = ("MakeHand", "PoseHand")
MESH = pp.BP.get_object_reference_type(u.StaticMesh.static_class())
PART = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
TRANSFORM = pp.BP.get_struct_type(u.Transform.static_struct())
VARIABLES = {"HandParts": pp.array(PART), "HandPartMeshes": pp.array(MESH), "HandPartTransforms": pp.array(TRANSFORM),
             "HandShown": pp.INT}
ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary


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


def material(name, colour, roughness, glow=None, shade=False):
    """A lit material: the web colour (sRGB) x the vertex colour's shade (nails, creases), its roughness, and the skin's
    small emissive (src/hand.js skin: emissive HAND.skinGlow at intensity 1), shown at the game's locked exposure
    (river_material.display_gain, as the unlit labels)."""
    path = DIR + "/" + name
    if ASSETS.does_asset_exist(path):
        ASSETS.delete_asset(path)
    m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, DIR, u.Material, u.MaterialFactoryNew())
    if not m:
        raise RuntimeError("Could not create " + path)
    tint = MEL.create_material_expression(m, u.MaterialExpressionConstant3Vector, -600, 0)
    tint.set_editor_property("constant", linear(colour))
    base = tint
    if shade:
        vc = MEL.create_material_expression(m, u.MaterialExpressionVertexColor, -600, 160)
        base = MEL.create_material_expression(m, u.MaterialExpressionMultiply, -300, 0)
        MEL.connect_material_expressions(tint, "", base, "A")
        MEL.connect_material_expressions(vc, "", base, "B")
    rough = MEL.create_material_expression(m, u.MaterialExpressionConstant, -300, 260)
    rough.set_editor_property("r", float(roughness))
    ok = MEL.connect_material_property(base, "", u.MaterialProperty.MP_BASE_COLOR) and \
        MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    if glow is not None:
        g = linear(glow)
        k = river_material.display_gain()
        emit = MEL.create_material_expression(m, u.MaterialExpressionConstant3Vector, -300, 400)
        emit.set_editor_property("constant", u.LinearColor(g.r * k, g.g * k, g.b * k, 1))
        ok = ok and MEL.connect_material_property(emit, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not ok:
        raise RuntimeError("Could not wire " + path)
    MEL.recompile_material(m)
    save(m)
    return m


def mesh(name, data, mat, curl=None):
    """A static mesh from the export's vertices (cm, Unreal frame), normals, shades and triangles; `curl` mixes the
    hand's two poses as src/hand.js morphTargetInfluences[0]."""
    path = DIR + "/" + name
    if ASSETS.does_asset_exist(path):
        ASSETS.delete_asset(path)
    sm = u.EditorAssetLibrary.duplicate_asset(TEMPLATE, path)
    if not sm:
        raise RuntimeError("Could not create " + path)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    group = desc.create_polygon_group()
    desc.set_polygon_group_material_slot_name(group, sm.get_editor_property("static_materials")[0].get_editor_property("material_slot_name"))
    a = data["poses"][0]
    b = data["poses"][1] if curl is not None else a
    k = float(curl or 0)
    corners = []
    for i in range(len(a["position"]) // 3):
        p = [a["position"][3 * i + j] + k * (b["position"][3 * i + j] - a["position"][3 * i + j]) for j in range(3)]
        n = u.Vector(*[a["normal"][3 * i + j] + k * (b["normal"][3 * i + j] - a["normal"][3 * i + j]) for j in range(3)])
        n.normalize()
        vertex = desc.create_vertex()
        desc.set_vertex_position(vertex, u.Vector(*p))
        corner = desc.create_vertex_instance(vertex)
        # (one corner per vertex, shared by its triangles: smooth as the web's indexed surfaces)
        if hasattr(desc, "set_vertex_instance_normal"):
            desc.set_vertex_instance_normal(corner, n)
        desc.set_vertex_instance_uv(corner, u.Vector2D(0, 0))
        if hasattr(desc, "set_vertex_instance_color"):
            s = data["shade"][i] if data["shade"] else 1.0
            desc.set_vertex_instance_color(corner, u.LinearColor(s, s, s, 1))
        corners.append(corner)
    t = data["triangles"]
    for i in range(0, len(t), 3):
        # (the export keeps three's corner order; in Unreal's mirrored frame a front face is wound the other way)
        desc.create_triangle(group, [corners[t[i]], corners[t[i + 2]], corners[t[i + 1]]])
    u.log(f"LUNDEN_HAND_MESH {name}: {len(corners)} vertices, {len(t) // 3} triangles, normals "
          f"{'exported' if hasattr(desc, 'set_vertex_instance_normal') else 'computed'}, shade "
          f"{'kept' if hasattr(desc, 'set_vertex_instance_color') else 'dropped'}")
    sm.build_from_static_mesh_descriptions([desc], False, False)
    sm.set_material(0, mat)
    save(sm)
    return sm


def build_assets(hand, curls):
    """The meshes by name: one hand per curl, the cuff and the sleeve."""
    if not ASSETS.does_directory_exist(DIR):
        ASSETS.make_directory(DIR)
    c, r = hand["colours"], hand["roughness"]
    skin = material("M_LundenHandSkin", c["skin"], r["skin"], glow=c["skinGlow"], shade=True)
    sleeve = material("M_LundenHandSleeve", c["sleeve"], r["sleeve"])
    meshes = {curl_name(k): mesh(curl_name(k), hand["hand"], skin, k) for k in sorted(curls)}
    meshes["cuff"] = mesh("SM_LundenHandCuff", hand["cuff"], sleeve)
    meshes["arm"] = mesh("SM_LundenHandArm", hand["arm"], sleeve)
    return meshes


def loaded(curls):
    names = [curl_name(k) for k in curls] + ["SM_LundenHandCuff", "SM_LundenHandArm"]
    found = {n: ASSETS.load_asset(DIR + "/" + n) if ASSETS.does_asset_exist(DIR + "/" + n) else None for n in names}
    missing = [n for n, a in found.items() if not a]
    if missing:
        raise RuntimeError("Missing hand meshes (run build_hand.py): " + ", ".join(missing))
    found["cuff"], found["arm"] = found.pop("SM_LundenHandCuff"), found.pop("SM_LundenHandArm")
    return found


def curls_of(items):
    return sorted({float(i["hand"]["curl"]) for i in items if i.get("hand")})


def defaults(d, items, meshes, rotator):
    """Per item three entries (hand, cuff, arm): its mesh (None: no hand) and its pose in the camera's frame."""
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


def build(bp, me, camera):
    pp.variables(bp, VARIABLES)
    # MakeHand(): once the camera manager exists, three mesh components on the player, attached to it, hidden
    g, _ = pp.function(bp, "MakeHand")
    g.branch(g.op("Less_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("HandParts")), B=len(PARTS)))
    cam = camera(g)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=cam))
    root = g.pure("Actor:K2_GetRootComponent", target=cam)
    owner = g.pure("ActorComponent:GetOwner")
    for _ in PARTS:
        add = g.node_of("Actor:AddComponentByClass", target=owner, Class="/Script/Engine.StaticMeshComponent",
                        bManualAttachment=True, RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
        part = g.cast(pp.out(add, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class())
        g.run("SceneComponent:SetMobility", target=part, NewMobility="Movable")
        g.run("SceneComponent:K2_AttachToComponent", target=part, Parent=root, SocketName="None", LocationRule="SnapToTarget",
              RotationRule="SnapToTarget", ScaleRule="SnapToTarget", bWeldSimulatedBodies=False)
        g.run("PrimitiveComponent:SetCollisionEnabled", target=part, NewType="NoCollision")
        g.run("PrimitiveComponent:SetCastShadow", target=part, NewCastShadow=False)  # (src/hand.js: no shadows)
        g.run("SceneComponent:SetVisibility", target=part, bNewVisibility=False, bPropagateToChildren=False)
        g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("HandParts"), NewItem=part)

    # PoseHand(): when the active item changes, its three meshes at its poses (none while the hand is empty)
    g, _ = pp.function(bp, "PoseHand")
    g.run(me + ":MakeHand")
    g.branch(g.op("GreaterEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("HandParts")), B=len(PARTS)))
    g.branch(g.op("NotEqual_IntInt", A=g.get("Held"), B=g.get("HandShown")))
    g.set("HandShown", g.get("Held"))
    index, _ = g.count(0, len(PARTS) - 1)
    part = g.item(g.get("HandParts"), index)
    flat = g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=g.op("Max", A=g.get("Held"), B=0), B=len(PARTS)), B=index)
    g.run("StaticMeshComponent:SetStaticMesh", target=part, NewMesh=g.item(g.get("HandPartMeshes"), flat))
    g.run("SceneComponent:K2_SetRelativeTransform", target=part, NewTransform=g.item(g.get("HandPartTransforms"), flat),
          bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetVisibility", target=part, bNewVisibility=g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0),
          bPropagateToChildren=False)
