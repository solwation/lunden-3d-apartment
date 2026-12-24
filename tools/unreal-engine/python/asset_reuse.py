"""#3161: rebuild a material, a material instance or a static mesh in place instead of deleting and creating it.

Deleting an asset that is in use makes the commandlet load every package that refers to it (the level's meshes, the
Blueprints and instances that use it) to clear those references, and leaves the loaded referencers pointing at nothing
until the new asset is saved. build_dishes.py's dirt material took over 25 minutes that way (#2876). These helpers keep the
asset (and so every reference to it) and empty it instead. Only an asset of another class is still deleted first.

Kept out of player_parts.py on purpose: many Blueprint builders hash player_parts.py into their signatures, so a change there
would rebuild them all.
"""
import unreal as u

ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary

# Material settings a builder may change; a reused material gets them back at the engine's defaults, as a new one starts
MATERIAL_SETTINGS = ("material_domain", "blend_mode", "shading_model", "two_sided", "opacity_mask_clip_value",
                     "translucency_lighting_mode", "disable_depth_test", "dithered_lod_transition",
                     "used_with_instanced_static_meshes", "used_with_skeletal_mesh", "used_with_niagara_sprites",
                     "max_world_position_offset_displacement")


def _drop_other(path, cls):
    """The asset at path when it is a `cls`; None when there is none (an asset of another class is deleted)."""
    if not ASSETS.does_asset_exist(path):
        return None
    asset = ASSETS.load_asset(path)
    if isinstance(asset, cls):
        return asset
    if not ASSETS.delete_asset(path):
        raise RuntimeError(f"Could not replace {path} (a {type(asset).__name__}, not a {cls.__name__})")
    return None


def fresh_material(path):
    """The Material at path emptied (no expressions, the settings above at their defaults), or a new one."""
    m = _drop_other(path, u.Material)
    if m is not None:
        MEL.delete_all_material_expressions(m)
        base = u.get_default_object(u.Material)
        for name in MATERIAL_SETTINGS:
            try:
                value = base.get_editor_property(name)
            except Exception:  # (a setting this engine version does not have)
                continue
            if m.get_editor_property(name) != value:
                m.set_editor_property(name, value)
        return m
    folder, name = path.rsplit("/", 1)
    m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    if not m:
        raise RuntimeError("Could not create " + path)
    return m


def fresh_instance(path, parent=None):
    """The MaterialInstanceConstant at path with no parameter overrides (and `parent`, when given), or a new one."""
    mi = _drop_other(path, u.MaterialInstanceConstant)
    if mi is not None:
        MEL.clear_all_material_instance_parameters(mi)
    else:
        folder, name = path.rsplit("/", 1)
        mi = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.MaterialInstanceConstant,
                                                                u.MaterialInstanceConstantFactoryNew())
        if not mi:
            raise RuntimeError("Could not create " + path)
    if parent is not None:
        MEL.set_material_instance_parent(mi, parent)
    return mi


def fresh_mesh(path, template="/Engine/BasicShapes/Plane"):
    """The StaticMesh at path, or a new copy of `template`. The caller replaces its slots and geometry
    (build_from_static_mesh_descriptions), so the levels and Blueprints that show it keep their reference."""
    sm = _drop_other(path, u.StaticMesh)
    if sm is None:
        sm = ASSETS.duplicate_asset(template, path)
        if not sm:
            raise RuntimeError("Could not create " + path)
    return sm


def unlit_text_material(path):
    """The unlit copy of the engine's TextRender material at path, kept in place when it already exists."""
    m = _drop_other(path, u.Material)
    if m is None:
        m = ASSETS.duplicate_asset("/Engine/EngineMaterials/DefaultTextMaterialOpaque", path)
        if not m:
            raise RuntimeError("Cannot copy the engine's TextRender material to " + path)
    colour = MEL.get_material_property_input_node(m, u.MaterialProperty.MP_EMISSIVE_COLOR)
    output = ""
    if colour is not None:
        if hasattr(MEL, "get_material_property_input_node_output_name"):
            output = MEL.get_material_property_input_node_output_name(m, u.MaterialProperty.MP_EMISSIVE_COLOR)
    else:
        colour = MEL.get_material_property_input_node(m, u.MaterialProperty.MP_BASE_COLOR)
        if colour is not None and hasattr(MEL, "get_material_property_input_node_output_name"):
            output = MEL.get_material_property_input_node_output_name(m, u.MaterialProperty.MP_BASE_COLOR)
        if colour is None:
            colour = next((e for e in MEL.get_material_expressions(m) if isinstance(e, u.MaterialExpressionVertexColor)), None)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    if not colour or not MEL.connect_material_property(colour, output, u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Cannot make the text material glow: " + path)
    MEL.recompile_material(m)
    return m

