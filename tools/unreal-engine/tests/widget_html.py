"""#3122: a builder's UMG widget tree as a web page, to measure and see its layout without Unreal.

    page = widget_html.Page("build_reset")          # the builder module, with stand-ins for unreal and player_parts
    page.module.tree(page.blueprint)                # what it adds to the widget tree is recorded
    page.html()                                     # flex boxes with the same sizes, paddings, brushes and letters

Slate's rules for SizeBox, Border, Overlay, the vertical and horizontal boxes, buttons and text are turned into CSS; one
Slate unit is one CSS pixel. It shows the tree as built: no graph has run, so `words`, `hidden` and
`pictures` stand in for what the graphs fill. Letters are the game's own (ui-art/fonts). It proves nothing about Unreal's rendering.
"""
import base64
import html
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import graph_sim as sim  # noqa: E402

ART = HERE.parent / "ui-art"


class Rec:
    """Keeps what is set on it: set_editor_property("x", v), set_x(v)."""

    def __init__(self, kind=""):
        self.kind, self.props, self.children = kind, {}, []

    def set_editor_property(self, key, value): self.props[key] = value
    def get_name(self): return self.name
    def get_editor_property(self, key): return self.props.setdefault(key, Rec(key))

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        if name.startswith("set_"):
            return lambda *args: self.props.__setitem__(name[4:], args[0] if len(args) == 1 else args)
        if name == "import_text":
            return lambda text: self.props.__setitem__("text", text)
        return lambda *a, **k: None

    def get(self, key, other=None): return self.props.get(key, other)


SLOTS = {"SizeBox": (), "Border": (), "Button": (), "VerticalBox": ("size",), "HorizontalBox": ("size",), "Overlay": (), "ScrollBox": (),
         "InvalidationBox": None, "ScaleBox": (), "CanvasPanel": ("anchors", "offsets"), "WidgetSwitcher": (), "WrapBox": ()}


KINDS = (*SLOTS, "TextBlock", "Image", "EditableTextBox", "MultiLineEditableTextBox", "ComboBoxString", "Spacer", "Slider")


class Slot(Rec):
    """Refuses what Unreal's own slot class lacks: a fill size outside the boxes, any padding in an InvalidationBox's (there is none)."""

    def __init__(self, parent):
        super().__init__("slot")
        self.parent = parent

    def __getattr__(self, name):
        allowed = SLOTS[self.parent]
        if name == "set_size" and "size" not in (allowed or ()) or name.startswith("set_") and allowed is None:
            raise AttributeError(f"{self.parent}'s slot has no {name}")
        return super().__getattr__(name)


class Numbers(tuple):
    def __new__(cls, *values, **named): return super().__new__(cls, values or named.values())
    static_struct = staticmethod(lambda: None)


class Page:
    def __init__(self, name):
        self.widgets = {}
        sim.load(name)
        self.blueprint = sim.Blueprint("/Game/" + name)
        u = self.u = sys.modules["unreal"]
        for kind in ("SlateFontInfo", "SlateColor", "SlateBrush", "ButtonStyle", "DeprecateSlateVector2D"):
            setattr(u, kind, lambda kind=kind: Rec(kind))
        for kind in KINDS:
            setattr(u, kind, type(kind, (), {"static_class": staticmethod(lambda: None)}))
        u.Margin = lambda *a, **k: a or tuple(k.values())
        u.LinearColor = lambda *a: a
        u.Vector2D = u.Vector4 = u.SlateChildSize = Numbers
        u.Text = str
        u.EditorAssetLibrary.get_metadata_tag = lambda asset, tag: None
        u.EditorUtilityLibrary.add_source_widget = self.add
        u.EditorUtilityLibrary.find_source_widget_by_name = lambda bp, key: self.widgets.get(key)
        for stale in [n for n, m in sys.modules.items() if n != "player_parts" and str(getattr(m, "__file__", None) or "").startswith(str(sim.PYTHON))]:
            del sys.modules[stale]
        self.module = importlib.import_module(name)  # again: colours and defaults are made on import
        look = self.look = sys.modules["menu_look"]
        look.assets = lambda faces=look.FACES: ({face: face for face in faces}, {picture: ART / file for picture, file in look.PICTURES.items()})

    def add(self, bp, cls, name, parent):
        kind = cls.__name__
        if name in self.widgets:
            raise RuntimeError(name + " is added twice")
        widget = self.widgets[name] = Rec(kind)
        widget.name = name
        if parent:
            box = self.widgets[parent]
            widget.get_parent = lambda: box
            if box.kind in ("SizeBox", "Border", "Button", "InvalidationBox", "ScaleBox") and box.children:
                raise RuntimeError(f"{parent} ({box.kind}) holds one widget, {name} is another")
            widget.props["slot"] = Slot(box.kind)
            box.children.append(widget)
        return widget

    # CSS
    def html(self, words=None, hidden=(), pictures=None, width=1280, height=720, behind="#8a9a8f"):
        """`words`: {text holder: its words}; `hidden`: widgets a graph would collapse; `pictures`: {image: CSS background}."""
        self.words, self.hidden, self.pictures = words or {}, set(hidden), pictures or {}
        faces = "".join(f"@font-face{{font-family:'{face}';src:url(data:font/ttf;base64,{base64.b64encode((ART / 'fonts' / (file + '.ttf')).read_bytes()).decode()})}}"
                        for face, file in {**self.look.FACES, **self.look.HAND}.items())
        return (f"<!doctype html><meta charset=utf-8><style>{faces}*{{box-sizing:border-box;margin:0}}body{{width:{width}px;height:{height}px;background:{behind};"
                f"position:relative;overflow:hidden}}div,span,img{{min-width:0}}</style>{self.widget(self.widgets['Root'], 'top')}")

    def colour(self, c):
        if isinstance(c, Rec):
            c = c.get("specified_color", (0, 0, 0, 1))
        to = lambda v: round(255 * (v * 12.92 if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055))  # noqa: E731
        return f"rgba({to(c[0])},{to(c[1])},{to(c[2])},{c[3]})"

    def brush(self, b, tint=(1,) * 4):
        """`tint` multiplies the fill, as a Border's brush colour does."""
        if not isinstance(b, Rec) or b.get("draw_as") is None:
            return ""
        if b.get("resource_object"):
            return ""
        line = b.get("outline_settings") or Rec()
        radius = line.get("corner_radii", (0,) * 4)
        fill = b.get("tint_color").get("specified_color") if isinstance(b.get("tint_color"), Rec) else b.get("tint_color")
        css = f"background:{self.colour(tuple(x * y for x, y in zip(fill, tint)))};border-radius:{' '.join(f'{r}px' for r in radius)};"
        if line.get("width"):
            css += f"box-shadow:inset 0 0 0 {line.get('width')}px {self.colour(line.get('color'))};"
        return css

    def widget(self, w, parent):
        if w.name in self.hidden:
            return ""
        slot = w.get("slot", Rec())
        pad = slot.get("padding", (0, 0, 0, 0))
        side = lambda key: str(slot.get(key)).rsplit("_", 1)[-1].split("'")[0].lower()  # noqa: E731
        place = {"left": "flex-start", "top": "flex-start", "center": "center", "right": "flex-end", "bottom": "flex-end"}
        h, v = place.get(side("horizontal_alignment"), "stretch"), place.get(side("vertical_alignment"), "stretch")
        fill = slot.get("size") and f"flex:{slot.get('size')[0]} 1 0;" or ""
        # the slot is a box of its own, which pads and places the widget in it
        cell = f"display:grid;grid-template-columns:minmax(0,1fr);justify-items:{h};align-items:{v};"
        outer = cell + fill + (f"margin:{self.margin(pad)};" if min(pad) < 0 else f"padding:{self.margin(pad)};")
        if parent == "VerticalBox" and fill:
            outer += "min-height:0;grid-template-rows:minmax(0,1fr);"
        if parent == "Overlay":
            outer += "grid-area:1/1;" + ("height:100%;grid-template-rows:minmax(0,1fr);" if v == "stretch" else "")
        elif parent in ("top", "CanvasPanel"):
            outer += "height:100%;grid-template-rows:minmax(0,1fr);"
        inside = "".join(self.widget(c, w.kind) for c in w.children)
        css = "display:grid;grid-template-columns:minmax(0,1fr);"
        if w.kind in ("VerticalBox", "ScrollBox", "HorizontalBox"):
            css = f"display:flex;flex-direction:{'row' if w.kind == 'HorizontalBox' else 'column'};" + ("height:100%;" if parent == "Overlay" and v == "stretch" else "")
        elif w.kind == "WrapBox":
            css = f"display:flex;flex-wrap:wrap;align-content:flex-start;gap:{w.get('inner_slot_padding')[1]}px {w.get('inner_slot_padding')[0]}px;"
        elif w.kind == "SizeBox":
            css += "".join(f"{key}:{w.get(key + '_override')}px;" for key in ("width", "height") if w.get(key + "_override"))
            css += f"min-width:{w.get('min_desired_width')}px;" if w.get("min_desired_width") else ""
        elif w.kind == "Border":
            tint = w.get("brush_color", (1,) * 4)
            css += self.brush(w.get("background"), tint) + f"padding:{self.margin(w.get('padding', (0,) * 4))};"
        elif w.kind == "Button":
            css += self.brush(w.get("widget_style").get("normal")) + f"color:{self.colour(w.get('widget_style').get('normal_foreground'))};"
        elif w.kind in ("EditableTextBox", "MultiLineEditableTextBox"):
            look = w.get("widget_style")
            css += self.brush(look.get("background_image_normal")) + f"padding:{self.margin(look.get('padding'))};{self.letters(look.get('text_style').get('font'))}"
            typed = self.words.get(w.name)
            css += f"color:{self.colour(look.get('text_style').get('color_and_opacity')) if typed else '#757575'};align-items:{'center' if w.kind == 'EditableTextBox' else 'start'};"
            inside = html.escape(typed or w.get("hint_text", ""))
        elif w.kind == "ComboBoxString":
            closed = w.get("widget_style").get("combo_button_style").get("button_style").get("normal")
            css += self.brush(closed) + f"padding:{self.margin(w.get('content_padding'))};{self.letters(w.get('font'))}align-items:center;"
            css += f"color:{self.colour(w.get('foreground_color'))};"
            inside = f"<span>{html.escape(self.words.get(w.name, w.get('selected_option', '')))}<span style='float:right'>▾</span></span>"
        elif w.kind == "TextBlock":
            font, tint = w.get("font"), w.get("color_and_opacity")
            inside = html.escape(self.words.get(w.name.removesuffix("Text"), w.get("text", "")))
            line = w.get("line_height_percentage", 1) * self.look.LINE[font.get("font_object")]
            css = f"{self.letters(font)}{'white-space:pre-wrap;' if w.get('auto_wrap_text') else 'white-space:pre;'}line-height:{line};"
            css += f"color:{self.colour(tint)};" if tint.get("specified_color") else ""
            css += "text-align:center;justify-self:stretch;" if "CENTER" in str(w.get("justification")) else ""
        elif w.kind == "Image":
            brush = w.get("brush")
            art, size = brush.get("resource_object"), [float(n.split("=")[1].strip("()")) for n in str(brush.get("image_size", Rec()).get("text") or "(X=0,Y=0)").split(",")]
            css += self.brush(brush)
            if art and brush.get("margin"):
                edge = [brush.get("margin")[i] for i in (1, 2, 3, 0)]  # CSS: top, right, bottom, left
                css += f"border-style:solid;border-width:{' '.join(f'{e * size[1 - i % 2]}px' for i, e in enumerate(edge))};border-color:transparent;border-image:url({self.data(art)}) {' '.join(f'{100 * e}%' for e in edge)} fill;"
            elif art:
                css += f"width:{size[0]}px;height:{size[1]}px;"
                css += (f"background:{self.colour(brush.get('tint_color'))};mask:url({self.data(art)}) center/contain;" if brush.get("tint_color")
                        else f"background:url({self.data(art)}) center/contain no-repeat;")
            elif w.name in self.pictures:
                css += f"background:{self.pictures[w.name]};"
        if w.get("max_height"):
            css += f"max-height:{w.get('max_height')}px;overflow:hidden;"
        if w.kind == "ScrollBox":
            css += "overflow:hidden;min-height:0;height:100%;"
        if w.get("render_opacity") is not None:
            css += f"opacity:{w.get('render_opacity')};"
        if w.get("render_transform_angle"):
            css += f"transform:rotate({w.get('render_transform_angle')}deg);"
        if parent == "ScaleBox" or w.kind in ("ScaleBox", "CanvasPanel"):
            css += "height:100%;"
        return f'<div style="{outer}"><div id="{w.name}" style="{css}">{inside}</div></div>'

    @staticmethod
    def margin(m): return f"{m[1]}px {m[2]}px {m[3]}px {m[0]}px"

    @staticmethod
    def letters(font):
        return f"font-family:'{font.get('font_object')}';font-size:{font.get('size') / 0.75}px;letter-spacing:{(font.get('letter_spacing') or 0) / 1000 * font.get('size')}px;"

    @staticmethod
    def data(file): return "data:image/png;base64," + base64.b64encode(file.read_bytes()).decode()


if __name__ == "__main__":
    page = Page(sys.argv[1])
    page.module.tree(page.blueprint)
    Path(sys.argv[2]).write_text(page.html(), encoding="utf-8")
