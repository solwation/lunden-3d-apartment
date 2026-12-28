"""#3158: the task note's font, /Game/Lunden/Tasks/F_LundenTaskCard (src/tasks.js build3DCard draws in system-ui, sans-serif).

The default typeface is the menu's Selawik (the open stand-in for Windows' system-ui, build_menu_fonts.py: FF_SelawikRegular,
FF_SelawikBold). Selawik has no ☐ / ☑ / ✓, which the web's card writes as text, so the composite font's fallback typeface is
DejaVu Sans Bold (tools/unreal-engine/ui-art/fonts, Bitstream Vera licence), imported unchanged as FF_DejaVuSansBold: Slate takes
a character the default typeface lacks from the fallback (FCompositeFontCache::GetFontDataForCodepoint). The runtime (FreeType)
font draws any code point of its face, unlike the offline TextRender import life_font.py works around (#3081).
Run only when a TTF changes (git lfs lock the old assets first). Importing a font needs Slate, so this runs in the whole editor
without a window, as build_menu_fonts.py:
    UnrealEditor-Cmd.exe <uproject> -ExecCmds="py <this file>" -RenderOffScreen -unattended -nosplash -nosound -nop4 -abslog=<log>
Logs LUNDEN_TASK_CARD_FONT_OK and quits."""
import hashlib
from pathlib import Path
import sys
import traceback

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import menu_look  # noqa: E402

PATH = "/Game/Lunden/Tasks/F_LundenTaskCard"
SYMBOLS = "DejaVuSans-Bold"
TAG, VERSION = "Lunden.TaskCardFont", "1"


def signature():
    """What the font is made of (kept as its metadata; build_tasks.py checks it)."""
    digest = hashlib.sha256(VERSION.encode())
    for file in (menu_look.FACES["regular"], menu_look.FACES["bold"], SYMBOLS):
        digest.update((menu_look.ART / "fonts" / (file + ".ttf")).read_bytes())
    return digest.hexdigest()


def make():
    assets = u.EditorAssetLibrary
    factory = u.FontFileImportFactory()
    factory.set_editor_property("batch_create_font_asset", u.BatchCreateFontAsset.NO)
    symbols = menu_look.imported(menu_look.ART / "fonts" / (SYMBOLS + ".ttf"), "FF_" + SYMBOLS.replace("-", ""), u.FontFace, factory,
                                 prepare=lambda face: face.set_editor_property("hinting", u.FontHinting.NONE))
    faces = {name: assets.load_asset(f"{menu_look.FOLDER}/FF_{menu_look.FACES[name].replace('-', '')}") for name in ("regular", "bold")}
    if not all(isinstance(f, u.FontFace) for f in faces.values()):
        raise RuntimeError("The menu's Selawik faces are missing: run build_menu_fonts.py first")
    font = assets.load_asset(PATH) if assets.does_asset_exist(PATH) else u.AssetToolsHelpers.get_asset_tools().create_asset(
        PATH.rsplit("/", 1)[1], PATH.rsplit("/", 1)[0], u.Font, u.FontFactory())
    font.set_editor_property("font_cache_type", u.FontCacheType.RUNTIME)
    face = lambda f: f'(FontFaceAsset="{f.get_path_name()}")'
    typeface = lambda regular, bold: f'(Fonts=((Name="Regular",Font={face(regular)}),(Name="Bold",Font={face(bold)})))'
    composite = font.get_editor_property("composite_font")
    composite.import_text(f"(DefaultTypeface={typeface(faces['regular'], faces['bold'])},"
                          f"FallbackTypeface=(Typeface={typeface(symbols, symbols)},ScalingFactor=1.0))")
    font.set_editor_property("composite_font", composite)
    held = font.get_editor_property("composite_font").export_text()
    if any(f.get_name() not in held for f in (*faces.values(), symbols)):
        raise RuntimeError(f"{PATH} does not hold its faces: {held}")
    assets.set_metadata_tag(font, TAG, signature())
    if not assets.save_loaded_asset(font, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    u.log(f"LUNDEN_TASK_CARD_FONT {PATH}: {held}")


if __name__ == "__main__":
    try:
        make()
        u.log("LUNDEN_TASK_CARD_FONT_OK")
    except Exception:
        u.log_error("LUNDEN_TASK_CARD_FONT failed: " + traceback.format_exc())
    finally:
        u.SystemLibrary.quit_editor()
