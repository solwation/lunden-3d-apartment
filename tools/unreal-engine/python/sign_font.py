"""#2990: the font of Unreal's 3D texts (TextRender). The engine's default, RobotoDistanceField, has its glyph boxes cut just
above the capitals, so Å loses its ring and Ä and Ö most of their dots ("NÖDUTGANG"); its other fonts are made at run time,
which TextRender cannot draw. So the same typeface is rasterised here into a distance-field font of our own, from the
engine's Roboto-Bold.ttf (Apache 2.0), with room for the marks.

The importer draws through Windows' GDI, which finds the file only while this editor has registered it. On Linux an asset
made earlier is used; without one the text keeps the engine's font."""
import ctypes
from pathlib import Path
import sys

import unreal as u

PACKAGE, NAME = "/Game/Lunden/Generated/Fonts", "F_LundenSign"
PATH = f"{PACKAGE}/{NAME}"
TAG, VERSION = "Lunden.SignFont", "1"
LETTERS = "ÅÄÖåäö"
OPTIONS = {
    "font_name": "Roboto", "enable_bold": True, "height": 32.0,
    "use_distance_field_alpha": True, "distance_field_scale_factor": 16, "enable_antialiasing": False,
    "create_printable_only": True, "include_ascii_range": True,
    "unicode_range": "0020-007E,00A0-00FF,2013-2026,2190-2193",  # ASCII, Latin-1 (å ä ö é ·), dashes, quotes and … , arrows
    "texture_page_width": 512, "texture_page_max_height": 512, "x_padding": 3, "y_padding": 3,
}
_font = None


def font():
    """The asset, made when it is missing or of an older version; None when it cannot be made here."""
    global _font
    assets = u.EditorAssetLibrary
    if _font:
        return _font
    if assets.does_asset_exist(PATH):
        _font = assets.load_asset(PATH)
        if _font and assets.get_metadata_tag(_font, TAG) == VERSION:
            return _font
    if sys.platform != "win32":
        if not _font:
            u.log_warning("LUNDEN_SIGN_FONT is made on Windows only: å, ä and ö keep the engine font's cut marks here")
        return _font
    ttf = Path(u.Paths.convert_relative_path_to_full(u.Paths.engine_content_dir())) / "Slate/Fonts/Roboto-Bold.ttf"
    gdi, private = ctypes.windll.gdi32, 0x10  # FR_PRIVATE: for this process only
    if not ttf.is_file() or not gdi.AddFontResourceExW(str(ttf), private, None):
        raise RuntimeError(f"The engine's {ttf} cannot be registered")
    try:
        factory = u.TrueTypeFontFactory()
        options = factory.get_editor_property("import_options")
        data = options.get_editor_property("data")
        data.set_editor_properties(OPTIONS)
        options.set_editor_property("data", data)
        if assets.does_asset_exist(PATH) and not assets.delete_asset(PATH):
            raise RuntimeError(f"Could not replace {PATH}")
        _font = u.AssetToolsHelpers.get_asset_tools().create_asset(NAME, PACKAGE, u.Font, factory)
    finally:
        gdi.RemoveFontResourceExW(str(ttf), private, None)
    if not _font or _font.get_editor_property("font_cache_type") != u.FontCacheType.OFFLINE:
        raise RuntimeError("The sign font was not made")
    assets.set_metadata_tag(_font, TAG, VERSION)
    if not assets.save_loaded_asset(_font):
        raise RuntimeError(f"Could not save {PATH}")
    u.log("LUNDEN_SIGN_FONT made " + PATH)
    return _font


def use(component):
    """Give a TextRenderComponent the font (its material stays)."""
    own = font()
    if own:
        component.set_font(own)
    return component
