"""#3485: Förrådet's own view (index.html #storage-view, src/storageview.js, #3481): the whole screen, a picture and a name for
everything put away. A press takes it out.

WBP_LundenStorage is the view, WBP_LundenStorageItem one thing in it. BP_LundenFurnitureLayout's hub (furniture_store.py) makes
an item per stored piece, gives it its picture's render target and reads `Picked` and `Open` each frame; the widgets know
nothing about furniture. The pictures are base colour only (as build_board_portraits.py): a stored piece is parked below the
ground, where there is no light."""

import unreal as u

import collection_ids
import player_parts as pp
from build_drawings import ensure_asset, save
from cinema_widget import bind, rgb

FOLDER = "/Game/Lunden/Generated/Storage"
VIEW, ITEM, MATERIAL = FOLDER + "/WBP_LundenStorage", FOLDER + "/WBP_LundenStorageItem", FOLDER + "/M_LundenStoragePicture"
UMG = "/Script/UMG."
TREE_TAG, TREE_VERSION = "Lunden.StorageTree", "2"
VIEW_METHODS, ITEM_METHODS = ("Begin", "End", "SetCount", "AddItem", "FocusItem", "OnPreviewKeyDown"), ("Dress", "Pick")
CLOSE_KEYS = ("Escape", "Gamepad_FaceButton_Right", "B")  # (B opened it: src/main.js KeyB)


class Tree:
    def __init__(self, bp):
        self.bp = bp

    def add(self, cls, key, parent=""):
        widget = u.EditorUtilityLibrary.add_source_widget(self.bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create storage widget " + key)
        return widget

    def panel(self, cls, key, parent):
        """A panel the graphs add to: panels are no variables either, so it is `inside` an InvalidationBox."""
        self.add(u.InvalidationBox, key, parent).set_editor_property("can_cache", False)
        return self.add(cls, key + "Panel", key)

    def text(self, key, parent, words, size, bold=False, colour=0x26312d, wrap=False):
        """A live text: an InvalidationBox is a variable of the Blueprint, a TextBlock made here is not."""
        holder = self.add(u.InvalidationBox, key, parent)
        holder.set_editor_property("can_cache", False)
        block = self.add(u.TextBlock, key + "Text", key)
        block.set_text(u.Text(words))
        font = block.get_editor_property("font")
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        block.set_editor_property("font", font)
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=rgb(colour)))
        block.set_editor_property("auto_wrap_text", wrap)
        return holder


def pad(widget, left=0, top=0, right=0, bottom=0):
    widget.get_editor_property("slot").set_padding(u.Margin(left, top, right, bottom))


def picture_material():
    mel = u.MaterialEditingLibrary
    if pp.ASSETS.does_asset_exist(MATERIAL):
        mat = pp.ASSETS.load_asset(MATERIAL)
        collection_ids.clear_graph(mat)
    else:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(MATERIAL.rsplit("/", 1)[1], FOLDER, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_UI)
    tex = mel.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -500, 0)
    tex.set_editor_property("parameter_name", "Picture")
    tex.set_editor_property("texture", pp.ASSETS.load_asset("/Engine/EngineResources/DefaultTexture"))
    show = mel.create_material_expression(mat, u.MaterialExpressionCustom, -200, 0)
    show.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    # nothing drawn is pure black in a show-only capture: the picture's own backdrop (.storage-picture)
    show.set_editor_property("code", "return max(Picture.r, max(Picture.g, Picture.b)) < 0.0005 ? float3(1.0, 0.982, 0.939) : Picture;")
    pin = u.CustomInput()
    pin.set_editor_property("input_name", "Picture")
    show.set_editor_property("inputs", [pin])
    if not (mel.connect_material_expressions(tex, "RGB", show, "Picture")
            and mel.connect_material_property(show, "", u.MaterialProperty.MP_EMISSIVE_COLOR)):
        raise RuntimeError("Could not wire " + MATERIAL)
    mel.recompile_material(mat)
    if not pp.ASSETS.save_asset(MATERIAL, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + MATERIAL)


def item_tree(bp):
    t = Tree(bp)
    button = t.add(u.Button, "Press")
    button.set_editor_property("background_color", rgb(0xfffdf8))
    size = t.add(u.SizeBox, "Size", "Press")
    size.set_width_override(186)
    t.add(u.VerticalBox, "Column", "Size")
    frame = t.add(u.SizeBox, "Frame", "Column")
    frame.set_height_override(170)
    t.add(u.Image, "Picture", "Frame")
    pad(t.text("Name", "Column", "", 14, bold=True, wrap=True), top=6)
    t.text("Where", "Column", "", 11, colour=0x5a645f)


def view_tree(bp):
    t = Tree(bp)
    t.add(u.CanvasPanel, "Root")
    page = t.add(u.Border, "Page", "Root")
    slot = page.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(1, 1)))
    slot.set_offsets(u.Margin(0, 0, 0, 0))
    page.set_brush_color(rgb(0xf1ede5))
    page.set_padding(u.Margin(28, 20, 28, 20))
    t.add(u.VerticalBox, "Body", "Page")
    t.add(u.HorizontalBox, "Header", "Body")
    title = t.text("Title", "Header", "Förrådet", 26, bold=True)
    title.get_editor_property("slot").set_size(u.SlateChildSize(value=1.0, size_rule=u.SlateSizeRule.FILL))
    close = t.add(u.Button, "CloseButton", "Header")
    close.set_editor_property("background_color", rgb(0xdfe6ea))
    t.text("CloseLabel", "CloseButton", "Stäng", 15, bold=True, colour=0x14212c)
    pad(t.text("Count", "Body", "", 15, colour=0x5a645f, wrap=True), top=4, bottom=12)
    scroll = t.add(u.ScrollBox, "Scroll", "Body")
    scroll.get_editor_property("slot").set_size(u.SlateChildSize(value=1.0, size_rule=u.SlateSizeRule.FILL))
    wrap = t.panel(u.WrapBox, "Grid", "Scroll")
    wrap.set_editor_property("inner_slot_padding", u.Vector2D(12, 12))


def inside(g, key, cls, name):
    return g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get(key)), ["CastTo" + name], cls.static_class())


def say(g, key, words):
    g.run(UMG + "TextBlock:SetText", inside(g, key, u.TextBlock, "TextBlock"), InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))


def widget(path, tree, methods, fields):
    """The widget Blueprint with its tree (made anew when the tree's version changed: Python cannot clear a hierarchy)."""
    if pp.ASSETS.does_asset_exist(path) and pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(path), TREE_TAG) != TREE_VERSION:
        pp.ASSETS.delete_asset(path)
    fresh = not pp.ASSETS.does_asset_exist(path)
    bp = ensure_asset(path, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    if fresh:
        tree(bp)
    else:
        editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        editor.remove_nodes(list(editor.list_all_nodes()))
        for name in reversed(methods):
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    pp.variables(bp, fields)
    return bp


def finish(bp):
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, TREE_TAG, TREE_VERSION)
    save(bp)


def build():
    picture_material()
    target = pp.BP.get_object_reference_type(u.TextureRenderTarget2D.static_class())

    bp = widget(ITEM, item_tree, ITEM_METHODS, {"Picked": pp.BOOL, "Target": target})
    # Dress(Words, Place): the names, and an empty picture the hub's lens fills
    g, p = pp.function(bp, "Dress", [("Words", pp.STRING), ("Place", pp.STRING)])
    say(g, "Name", p["Words"])
    say(g, "Where", p["Place"])
    g.set("Target", g.pure("KismetRenderingLibrary:CreateRenderTarget2D", Width=256, Height=256, Format="RTF_RGBA8_SRGB"))
    g.run(UMG + "Image:SetBrushFromMaterial", g.get("Picture"), Material=MATERIAL + "." + MATERIAL.rsplit("/", 1)[1])
    g.run("MaterialInstanceDynamic:SetTextureParameterValue", g.pure(UMG + "Image:GetDynamicMaterial", g.get("Picture")),
          ParameterName="Picture", Value=g.get("Target"))
    g, _ = pp.function(bp, "Pick")
    g.set("Picked", True)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventConstruct", "Construct", 0)
    bind(g, "Press", 400, lambda h: h.run(pp.class_path(ITEM) + ":Pick"))
    finish(bp)

    item = pp.BP.get_object_reference_type(u.load_class(None, pp.class_path(ITEM)))
    bp = widget(VIEW, view_tree, VIEW_METHODS, {"Open": pp.BOOL})
    me = pp.class_path(VIEW) + ":"
    owner = lambda g: g.pure(UMG + "Widget:GetOwningPlayer")  # noqa: E731
    g, _ = pp.function(bp, "Begin")
    g.set("Open", True)
    g.run(UMG + "WidgetBlueprintLibrary:SetInputMode_UIOnlyEx", PlayerController=owner(g), InWidgetToFocus=g.get("CloseButton"),
          InMouseLockMode="DoNotLock", bFlushInput=True)
    g.set("bShowMouseCursor", True, "/Script/Engine.PlayerController", owner(g))
    g.run(UMG + "Widget:SetKeyboardFocus", g.get("CloseButton"))
    g, _ = pp.function(bp, "End")
    g.set("Open", False)
    g.run(UMG + "WidgetBlueprintLibrary:SetInputMode_GameOnly", PlayerController=owner(g), bFlushInput=True)
    g.set("bShowMouseCursor", False, "/Script/Engine.PlayerController", owner(g))
    g.run(UMG + "Widget:RemoveFromParent")
    g, p = pp.function(bp, "SetCount", [("Words", pp.STRING)])
    say(g, "Count", p["Words"])
    g, p = pp.function(bp, "AddItem", [("Item", item)])
    g.run(UMG + "WrapBox:AddChildToWrapBox", inside(g, "Grid", u.WrapBox, "WrapBox"), Content=p["Item"])
    # the first thing has the focus, so the arrows and a gamepad reach the others
    g, p = pp.function(bp, "FocusItem", [("Item", item)])
    g.run(UMG + "Widget:SetKeyboardFocus", g.get("Press", pp.class_path(ITEM), p["Item"]))

    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventConstruct", "Construct", 0)
    bind(g, "CloseButton", 400, lambda h: h.run(me + "End"))
    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    pressed = g.pure("KismetInputLibrary:GetKey", Input=pp.out(entry, "InKeyEvent"))
    close = None
    for key in CLOSE_KEYS:
        same = g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=pressed, B=key)
        close = g.op("BooleanOR", A=close, B=same) if close is not None else same
    first = g.op("Not_PreBool", A=g.pure("KismetInputLibrary:InputEvent_IsRepeat", Input=pp.out(entry, "InKeyEvent")))
    other = g.fork(g.branch(g.op("BooleanAND", A=close, B=first)), 450)
    g.run(me + "End")
    g.ret(ReturnValue=g.pure(UMG + "WidgetBlueprintLibrary:Handled"))
    other.ret(ReturnValue=other.pure(UMG + "WidgetBlueprintLibrary:Unhandled"))
    finish(bp)
