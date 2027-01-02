"""Import both portraits on the player's skeleton and bind their authored materials."""
import hashlib
from pathlib import Path
import sys
import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import olof_portrait
import avatar_life as life

FOLDER = "/Game/Lunden/Avatar/Looks"
MESH = FOLDER + "/Pieces/SKM_LundenOlofPortrait"
TEXTURE = FOLDER + "/T_OlofPortrait"
SKIN = FOLDER + "/M_OlofPortraitSkin"
PLAIN = FOLDER + "/M_OlofPortraitPlain"
HEAD = FOLDER + "/Pieces/SKM_LundenAvatarPortrait"
ATLAS = FOLDER + "/T_AvatarPortrait"
FACE = FOLDER + "/M_AvatarPortraitSkin"
EYES = FOLDER + "/M_AvatarPortraitEyes"
WEB_ATLAS = olof_portrait.ROOT / "textures/avatar-skin-desktop.webp"
PACKAGES = [MESH, TEXTURE, SKIN, PLAIN, HEAD, ATLAS, FACE, EYES]
ASSETS = u.EditorAssetLibrary
MATS = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()


def surface(path):
    if ASSETS.does_asset_exist(path):
        mat = ASSETS.load_asset(path)
        MATS.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(path.rsplit("/", 1)[1], FOLDER, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_morph_targets", True)
    mat.set_editor_property("two_sided", True)
    return mat


def build_material(path, texture=None):
    mat = surface(path)
    vertex = MATS.create_material_expression(mat, u.MaterialExpressionVertexColor, -650, 200)
    color, channel = vertex, ""
    if texture:
        sample = MATS.create_material_expression(mat, u.MaterialExpressionTextureSample, -650, 0)
        sample.texture = texture
        product = MATS.create_material_expression(mat, u.MaterialExpressionMultiply, -410, 40)
        MATS.connect_material_expressions(sample, "RGB", product, "A")
        MATS.connect_material_expressions(vertex, "", product, "B")
        color = MATS.create_material_expression(mat, u.MaterialExpressionMultiply, -200, 80)
        color.set_editor_property("const_b", 4.0)
        MATS.connect_material_expressions(product, "", color, "A")
        channel = ""
    if not MATS.connect_material_property(color, channel, u.MaterialProperty.MP_BASE_COLOR):
        raise RuntimeError(f"No portrait colour connected on {path}")
    rough = MATS.create_material_expression(mat, u.MaterialExpressionConstant, -200, 180)
    rough.set_editor_property("r", 0.75)
    MATS.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    MATS.recompile_material(mat)
    ASSETS.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


def import_texture(folder, path, linear=False):
    task = u.AssetImportTask()
    task.filename = str(folder / (path.rsplit("/", 1)[1] + ".png"))
    task.destination_path = FOLDER
    task.automated = task.replace_existing = task.save = True
    TOOLS.import_asset_tasks([task])
    tex = ASSETS.load_asset(path)
    tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    if linear:
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    ASSETS.save_loaded_asset(tex, only_if_is_dirty=False)
    return tex


def import_head(folder, skeleton, import_glb, path, materials, stamp):
    paths = import_glb(folder / (path.rsplit("/", 1)[1] + ".glb"), skeleton)
    mesh = ASSETS.load_asset(path)
    if not mesh or mesh.skeleton != skeleton:
        raise RuntimeError(f"Portrait did not import on the player skeleton: {paths}")
    slots = list(mesh.get_editor_property("materials"))
    if [str(s.get_editor_property("imported_material_slot_name")) for s in slots] != list(materials):
        raise RuntimeError("The portrait requires the expected slots in order: {0}".format(list(materials)))
    for slot in slots:
        name = str(slot.get_editor_property("imported_material_slot_name"))
        slot.set_editor_property("material_interface", materials[name])
    mesh.set_editor_property("materials", slots)
    ASSETS.set_metadata_tag(mesh, "Lunden.Portrait", stamp)
    ASSETS.save_loaded_asset(mesh, only_if_is_dirty=False)


def under_beard(data):
    """#3482: the skin under a beard and the shade under the brow's hairs (avatar-whiskers.mjs reads it out of Foundry's growBristles; avatar-brows.mjs):
    BeardCut picks the look's row of (cheeks, chin, lip, paint), UV3.y below 0 is the cover of a full beard, Kind 0 … 0.2 the
    moustache's; the beard's colour goes towards silver with BeardGrey (the share of grey hair)."""
    silver = [int(data["silver"][i:i + 2], 16) / 255 for i in (1, 3, 5)]
    silver = life._f3([c / 12.92 if c < 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in silver])
    rows = ", ".join("float4({})".format(", ".join(f"{v:g}" for v in row)) for row in data["under"])
    (a0, a1), (d0, d1) = data["chin"]["across"], data["chin"]["down"]
    eye, seam = data["chin"]["eye"], data["chin"]["seam"]
    return f"""static const float4 beards[{len(data['under'])}] = {{{rows}}};
    float4 style = beards[clamp((int)round(BeardCut), 0, {len(data['under']) - 1})];
    if (style.w > 0.0) {{
        float2 bd = float2(abs(bindPos.x), {seam} - bindPos.y) / {eye};
        float chin = (1.0 - smoothstep({a0}, {a1}, bd.x)) * smoothstep({d0}, {d1}, bd.y);
        float cover = max(saturate(-UV3.y) * max(style.x, style.y * chin), saturate(Kind * 5.0) * style.z) * style.w;
        float3 hue = min(lerp(Beard.rgb, {silver}, {data['silverMix']} * saturate(BeardGrey)) / max(Skin.rgb, 0.001), {data['brighter']});
        c *= lerp(float3(1,1,1), hue, cover);
    }}"""


def portrait_color(whiskers):
    # src/avatarhead.js and avatarheadskin.js. Four UV sets is the skeletal mesh limit.
    shading = life._skin()["shading"]
    lo, hi, strength = shading["under"]
    tones = ", ".join(life._f3(b) for b in shading["blush"])
    return f"""
float3 bindPos = float3(UV2.xy, UV3.x);
float facePart = 1.0, headRole = 1.0, Liner = 0.0;
float bare = Kind < 0.25 ? 1.0 : 0.0;
int r = bare < 0.5 ? 9 : (UV1.x > 0.38 ? 6 : 0);
float3 c = lerp(Brow.rgb, Skin.rgb, {whiskers['browShade']});
if (Kind > 0.25 && Kind < 0.75) return float3(0.034, 0.009, 0.006);
if (bare > 0.5) {{
    float lips = saturate(UV1.x);
    c = Skin.rgb * (1.0 + float3(0.07,-0.5,-0.38)*lips);
    if (SkinMake.w > 0.5) c = lerp(c, Lips.rgb, smoothstep(0.24,0.68,lips));
    int makeup = (int)round(SkinMake.y);
    float eyelid = makeup == 3 ? 0.94 : makeup == 2 ? 0.72 : makeup == 1 ? 0.54 : 0.0;
    c *= VColor.r * (1.0 - eyelid * saturate(UV3.y));
    {under_beard(whiskers)}
    float2 cheek = (float2(abs(bindPos.x), bindPos.y) - float2(0.047,0.068))/0.028;
    static const float3 tones[{len(shading['blush'])}] = {{{tones}}};
    float3 tint = tones[clamp((int)round(SkinVar.y),0,{len(shading['blush'])-1})];
    c *= lerp(float3(1,1,1), tint, 0.72*exp(-dot(cheek,cheek))*smoothstep(0.025,0.065,bindPos.z));
    c *= lerp(float3(1,1,1), {life._f3(shading['underTint'])}, {strength}*(1.0-smoothstep({lo},{hi},bindPos.y)));
    float2 foldAt = float2(abs(bindPos.x),bindPos.y);
    {life.age_fold_code("fold", "foldAt", "saturate(ExprSmile)")}
    c *= 1.0 + (Detail - 128.0/255.0)*1.95*Tile.w*UV1.y*(1.0-saturate(abs(fold)*1800.0));
}}
{life.skin_color_code([0,0,0], dict(eye=3, head=1), portrait=True)}
{life.age_color_code([0,0,0], 1)}
return c;"""


def portrait_material(path, texture=None, whiskers=None):
    mat = surface(path)

    def expression(kind, x, y):
        return MATS.create_material_expression(mat, kind, x, y)

    def custom(code, inputs, output, x, y):
        node = expression(u.MaterialExpressionCustom, x, y)
        node.set_editor_property("code", code)
        node.set_editor_property("output_type", output)
        life._custom_inputs(node, list(inputs))
        for name, (source, channel) in inputs.items():
            if not MATS.connect_material_expressions(source, channel, node, name):
                raise RuntimeError(f"Missing portrait input {name} on {path}")
        return node

    vertex = expression(u.MaterialExpressionVertexColor, -800, -220)
    inputs = {"VColor": (vertex, ""), "Kind": (vertex, "A")}
    if texture:
        for i in range(4):
            uv = expression(u.MaterialExpressionTextureCoordinate, -1300, i*100)
            uv.set_editor_property("coordinate_index", i)
            inputs[f"UV{i}"] = (uv, "")
        for i, name in enumerate(("Tile", "Skin", "Brow", "Lips", "SkinMake", "SkinVar", "AgeA", "AgeB", "Beard")):
            inputs[name] = (life._vector_param(mat, name, (0, 0, 0, 0), -900, 400+110*i), "RGBA")
        for i, name in enumerate(("ExprSmile", "AgeSeed", "BeardCut", "BeardGrey")):
            inputs[name] = (life._scalar_param(mat, name, 0.0, -900, 1400+110*i), "")
        # WebGL flips the image when loading it. The GLB carries 1-v and Tile.y counts from the top.
        coord = custom("return (Tile.xy+float2(lerp(UV0.x,1.0-UV0.x,Tile.z),UV0.y))/float2(4,2);",
                       {k: inputs[k] for k in ("UV0", "Tile")}, u.CustomMaterialOutputType.CMOT_FLOAT2, -680, -500)
        sample = expression(u.MaterialExpressionTextureSample, -480, -500)
        sample.texture = texture
        sample.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        MATS.connect_material_expressions(coord, "", sample, "UVs")
        inputs["Detail"] = (sample, "R")
        code = portrait_color(whiskers)
    else:
        inputs["Iris"] = (life._vector_param(mat, "Iris", (0.2, 0.1, 0.05, 1), -800, 0), "")
        code = "return lerp(VColor.rgb,Iris.rgb,Kind);"
    color = custom(code, inputs, u.CustomMaterialOutputType.CMOT_FLOAT3, -300, 0)
    rough = expression(u.MaterialExpressionConstant, -300, 620)
    rough.set_editor_property("r", 0.72 if texture else 0.34)
    if not MATS.connect_material_property(color, "", u.MaterialProperty.MP_BASE_COLOR):
        raise RuntimeError(f"Missing portrait colour on {path}")
    MATS.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    MATS.recompile_material(mat)
    ASSETS.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


def install(folder, skeleton, import_glb, parts):
    def current(path, stamp, assets):
        return all(ASSETS.does_asset_exist(p) for p in assets) and ASSETS.get_metadata_tag(
            ASSETS.load_asset(path), "Lunden.Portrait") == stamp

    def script(module):
        return Path(module.__file__).read_bytes().replace(b"\r\n", b"\n")

    common = script(sys.modules[__name__])
    source = olof_portrait.ROOT / "models/olof-portrait-desktop.glb"
    stamp = hashlib.sha256(source.read_bytes() + script(olof_portrait) + common).hexdigest()
    if not current(MESH, stamp, [MESH, SKIN, PLAIN, TEXTURE]):
        olof_portrait.generate(folder)
        tex = import_texture(folder, TEXTURE)
        materials = {"OlofFace": build_material(SKIN, tex), "OlofPlain": build_material(PLAIN)}
        import_head(folder, skeleton, import_glb, MESH, materials, stamp)
        u.log("LUNDEN_OLOF_PORTRAIT_IMPORTED")

    portrait = parts["portrait"]
    atlas = hashlib.sha256(WEB_ATLAS.read_bytes()).hexdigest()
    stamp = hashlib.sha256(common + script(life) + (portrait["sha256"] + atlas + str(parts["skin"]) +
                           str(parts["shape"]["ageLook"]) + str(parts["hair"]["whiskers"])).encode()).hexdigest()
    if current(HEAD, stamp, [HEAD, FACE, EYES, ATLAS]):
        return
    glb = folder / (portrait["name"] + ".glb")
    if not glb.exists() or hashlib.sha256(glb.read_bytes()).hexdigest() != portrait["sha256"]:
        raise RuntimeError(f"Run node tools/unreal-engine/avatar-parts.mjs --out {folder}")
    tag = folder / "T_AvatarPortrait.sha256"
    if not tag.exists() or tag.read_text() != atlas or not (folder / "T_AvatarPortrait.png").exists():
        raise RuntimeError(f"Run node tools/unreal-engine/export-avatar-skin.mjs {folder}")
    tex = import_texture(folder, ATLAS, linear=True)
    materials = {"AvatarFace": portrait_material(FACE, tex, parts["hair"]["whiskers"]), "AvatarEyes": portrait_material(EYES)}
    import_head(folder, skeleton, import_glb, HEAD, materials, stamp)
    u.log("LUNDEN_AVATAR_PORTRAIT_IMPORTED")
