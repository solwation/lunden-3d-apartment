"""#3122: the menu's Font assets (/Game/Lunden/UI/Menu/F_LundenMenu*, FF_*) from tools/unreal-engine/ui-art/fonts/*.ttf.
Run only when a TTF changes (git lfs lock the old assets first). Importing a font needs Slate, which run-python.ps1's
commandlet does not have, so this runs in the whole editor without a window:
    UnrealEditor-Cmd.exe <uproject> -ExecCmds="py <this file>" -RenderOffScreen -unattended -nosplash -nosound -nop4 -abslog=<log>
Logs LUNDEN_MENU_FONTS_OK and quits."""
import hashlib
from pathlib import Path
import sys
import traceback

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import menu_look  # noqa: E402


def make(face, file):
    assets = u.EditorAssetLibrary
    ttf = menu_look.ART / "fonts" / (file + ".ttf")
    factory = u.FontFileImportFactory()
    factory.set_editor_property("batch_create_font_asset", u.BatchCreateFontAsset.NO)
    glyphs = menu_look.imported(ttf, "FF_" + file.replace("-", ""), u.FontFace, factory,
                                prepare=lambda face_asset: face_asset.set_editor_property("hinting", u.FontHinting.NONE))  # the web's letter widths
    path = menu_look.font_path(face)
    font = assets.load_asset(path) if assets.does_asset_exist(path) else u.AssetToolsHelpers.get_asset_tools().create_asset(
        path.rsplit("/", 1)[1], menu_look.FOLDER, u.Font, u.FontFactory())
    font.set_editor_property("font_cache_type", u.FontCacheType.RUNTIME)
    composite = font.get_editor_property("composite_font")
    composite.import_text(f'(DefaultTypeface=(Fonts=((Name="Default",Font=(FontFaceAsset="{glyphs.get_path_name()}")))))')
    font.set_editor_property("composite_font", composite)
    held = font.get_editor_property("composite_font").export_text()
    if glyphs.get_name() not in held:
        raise RuntimeError(f"{path} does not hold its face: {held}")
    assets.set_metadata_tag(font, menu_look.ART_TAG, hashlib.sha256(ttf.read_bytes()).hexdigest())
    if not assets.save_loaded_asset(font, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    u.log(f"LUNDEN_MENU_FONTS {path}: {held}")


try:
    for row in {**menu_look.FACES, **menu_look.HAND}.items():
        make(*row)
    u.log("LUNDEN_MENU_FONTS_OK")
except Exception:
    u.log_error("LUNDEN_MENU_FONTS failed: " + traceback.format_exc())
finally:
    u.SystemLibrary.quit_editor()
