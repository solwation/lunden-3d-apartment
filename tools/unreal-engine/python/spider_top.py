"""#3233: the drawn top of the folded Spider-Man suit (src/spidersuit.js topTexture: the red web, the spider and the mask
band with its lenses), for build_spider_suit.py.

tools/unreal-engine/spider-top.png is the web's own canvas (256 x 192), saved from Chrome with
`(await import('/src/spidersuit.js')).topTexture().image.toDataURL()`; TOP_SHA pins the function's text, so a change on
the web fails the build until the picture is saved again. T_LundenSpiderTop (sRGB, clamped) on M_LundenSpiderTop (lit,
roughness 0.75 as the cloth) covers the folded suit's top as a plane 0.05 cm over it, the mask band toward the back of
the drawer as the web's box face (+y, its v toward -z)."""
import hashlib
from pathlib import Path

import unreal as u

FOLDER = "/Game/Lunden/Generated/SpiderSuit"
TEXTURE, MATERIAL = FOLDER + "/T_LundenSpiderTop", FOLDER + "/M_LundenSpiderTop"
TOP_SHA = "48ef1a06350a1bb13bb0fe6a4f12813d78a481ad1d6ec3c92d63a00565f9e3b3"
ASSETS, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary


def check_web(repo):
    s = (repo / "src/spidersuit.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    i = s.index("export function topTexture() {")
    body = s[i:s.index("\n}\n", i) + 2]
    if hashlib.sha256(body.encode()).hexdigest() != TOP_SHA:
        raise RuntimeError("src/spidersuit.js topTexture changed: save tools/unreal-engine/spider-top.png again and update TOP_SHA")


def png(repo):
    return repo / "tools/unreal-engine/spider-top.png"


def material(repo, stamp, tag):
    """The texture and its material (rebuilt when `stamp` changes)."""
    tex = ASSETS.load_asset(TEXTURE) if ASSETS.does_asset_exist(TEXTURE) else None
    if not tex or ASSETS.get_metadata_tag(tex, tag) != stamp:
        task = u.AssetImportTask()
        task.filename = str(png(repo))
        task.destination_path = FOLDER
        task.destination_name = TEXTURE.rsplit("/", 1)[1]
        task.automated = True
        task.replace_existing = True
        task.save = False
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        tex = ASSETS.load_asset(TEXTURE)
        if not isinstance(tex, u.Texture2D):
            raise RuntimeError("Expected the imported " + TEXTURE)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
        tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
        ASSETS.set_metadata_tag(tex, tag, stamp)
        ASSETS.save_loaded_asset(tex, only_if_is_dirty=False)
    m = ASSETS.load_asset(MATERIAL) if ASSETS.does_asset_exist(MATERIAL) else None
    if not m:
        folder, name = MATERIAL.rsplit("/", 1)
        m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    if ASSETS.get_metadata_tag(m, tag) != stamp:
        MEL.delete_all_material_expressions(m)
        sample = MEL.create_material_expression(m, u.MaterialExpressionTextureSample, -400, 0)
        sample.set_editor_property("texture", tex)
        rough = MEL.create_material_expression(m, u.MaterialExpressionConstant, -400, 250)
        rough.set_editor_property("r", .75)
        if not (MEL.connect_material_property(sample, "RGB", u.MaterialProperty.MP_BASE_COLOR)
                and MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)):
            raise RuntimeError("Could not wire " + MATERIAL)
        MEL.recompile_material(m)
        ASSETS.set_metadata_tag(m, tag, stamp)
        ASSETS.save_loaded_asset(m, only_if_is_dirty=False)
    return m
