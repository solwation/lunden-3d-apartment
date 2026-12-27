"""#3221: the laptop's "Klipp" feed (src/laptop.js Feed) on Laptopen's BP_LundenLime (Station laptop-home).

On the web the laptop on Tilly's vanity is its own short-video player while it is not the room's computer: E on the
screen switches it on, then swipes to the next clip; E on the keyboard switches it on or off (#283). Every LAPTOP.swipe
seconds it slides up (LAPTOP.slide s) to the next clip of its shuffled order, and every clip that comes up counts:
main.js `l.onClip = (key) => bump('clips', 1, key)` (the stats row "Klipp sedda på laptopen"). While the room has the
computer (ComputerHub.syncPower: the app's surface over the screen) the feed is off.
Here the clips' columns are baked from the web's own drawing (export-laptop-clips.mjs: atlases and clips.json, at
clips.json `fps` frames a second); the browser window round the column (tab bar, the app's name and menu, the dimmed
page in the clip's colour) is drawn on the monitor's canvas as Feed.draw does. Without the room:
  * E on the screen: FeedUse (on, then the swipe); E on the keyboard (`KeysPortal`): FeedPower (on / off);
  * the monitor is dark while the feed is off (the web's offMat), not the clubhouse's local Klossar.
Not ported: each clip's quiet music (MusicLoop with the MUSIC tracks).
"""

import json

import unreal as u

import player_parts as pp
from build_network_peers import string_eq, STRINGS

S, A, SYS, ARR = "KismetStringLibrary:", "KismetArrayLibrary:", "KismetSystemLibrary:", "KismetArrayLibrary:"
CANVAS = "Canvas:"
STATION = "laptop-home"
FLAG = "Lunden.LaptopClips"
FUNCTIONS = ("IsLaptop", "FeedStart", "FeedUse", "FeedPower", "FeedTick", "DrawFeed", "KeysUse")
REDRAW = 1 / 12                      # LAPTOP.fps: the web redraws the feed 12 times a second


def spec(repo):
    return json.loads((repo / "tools/unreal-engine/laptop-clips/clips.json").read_text(encoding="utf-8"))


def textures(repo, folder):
    """The baked atlases as textures, in the feed's order (clips.json order)."""
    import hashlib
    c = spec(repo)
    out = []
    for key in c["order"]:
        name = "T_LaptopClip_" + key
        source = repo / "tools/unreal-engine/laptop-clips" / (name + ".png")
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        path = folder + "/" + name
        asset = pp.ASSETS.load_asset(path) if pp.ASSETS.does_asset_exist(path) else None
        if not (isinstance(asset, u.Texture2D) and pp.ASSETS.get_metadata_tag(asset, FLAG) == digest):
            task = u.AssetImportTask()
            task.filename = str(source)
            task.destination_path = folder
            task.destination_name = name
            task.automated = True
            task.replace_existing = True
            task.save = False
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            asset = pp.ASSETS.load_asset(path)
            if not isinstance(asset, u.Texture2D):
                raise RuntimeError("Expected an imported Texture2D at " + path)
            asset.set_editor_property("srgb", True)
            asset.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
            asset.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
            for axis in ("address_x", "address_y"):
                asset.set_editor_property(axis, u.TextureAddress.TA_CLAMP)
            pp.ASSETS.set_metadata_tag(asset, FLAG, digest)
            if not pp.ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
                raise RuntimeError("Could not save " + path)
        out.append(asset)
    return out


def _hex(rgb, k=1.0):
    """A web colour, `k` times its sRGB value (the page's rgba(0,0,0,.35) over the clip's colour), as linear."""
    v = [int(rgb[i:i + 2], 16) / 255 * k for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in v]
    return u.LinearColor(*lin, 1)


def defaults(repo, folder):
    c = spec(repo)
    bg = {clip["key"]: clip["bg"] for clip in c["clips"]}
    return {"ClipFrames": textures(repo, folder), "ClipKeys": list(c["order"]),
            "ClipPages": [_hex(bg[k], .65) for k in c["order"]]}


def variables():
    texture = pp.BP.get_object_reference_type(u.Texture2D.static_class())
    colour = pp.BP.get_struct_type(u.LinearColor.static_struct())
    return {"FeedOn": pp.BOOL, "FeedN": pp.INT, "FeedT": pp.REAL, "FeedSlide": pp.REAL, "FeedAcc": pp.REAL,
            "ClipsSeen": pp.INT, "ClipFrames": pp.array(texture), "ClipKeys": STRINGS, "ClipPages": pp.array(colour),
            "KeysPortal": pp.STRING}


EDITABLE = ("FeedOn", "FeedN", "FeedSlide", "ClipsSeen", "ClipFrames", "ClipKeys", "ClipPages", "KeysPortal")


def _index(g):
    return g.op("Percent_IntInt", A=g.get("FeedN"), B=g.pure(ARR + "Array_Length", TargetArray=g.get("ClipKeys")))


def draw_graphs(bp, repo, w, h, text, rectangle, color):
    """IsLaptop and DrawFeed(Canvas) (Feed.draw), before DrawMonitor calls them."""
    c = spec(repo)
    g, _ = pp.function(bp, "IsLaptop", [], [("Laptop", pp.BOOL)], pure=True)
    g.ret(Laptop=string_eq(g, g.get("Station"), STATION))

    g, p = pp.function(bp, "DrawFeed", [("Canvas", pp.BP.get_object_reference_type(u.Canvas))])
    canvas = p["Canvas"]
    W, H = c["px"]
    s = h / H                       # the web's 400 x 250 screen, as large as the canvas's height allows, centred
    ox = (w - W * s) / 2
    X = lambda v: round(ox + v * s, 2)  # noqa: E731
    Y = lambda v: round(v * s, 2)       # noqa: E731
    page = g.item(g.get("ClipPages"), _index(g))
    rectangle(g, canvas, 0, 0, w, h, page)
    rectangle(g, canvas, 0, 0, w, Y(18), color(0xD9D9DE))           # the browser's tab bar
    rectangle(g, canvas, X(8), Y(3), Y(90), Y(15), color(0xF4F4F7))
    rectangle(g, canvas, X(13), Y(6), Y(9), Y(9), color(0xB28BD8))
    text(g, canvas, "Klipp – för dig", X(26), Y(5), .62 * s, 0x333333)
    rectangle(g, canvas, X(14), Y(30), Y(20), Y(20), color(0xB28BD8))  # the app's name and menu on the left
    text(g, canvas, "K", X(19), Y(32), .95 * s, 0xFFFFFF)
    text(g, canvas, "Klipp", X(40), Y(32), .95 * s, 0xFFFFFF)
    for i, words in enumerate(("För dig", "Följer", "Utforska", "LIVE")):
        text(g, canvas, words, X(16), Y(63 + i * 18), .68 * s, 0xD0D0D4)
    col = c["column"]
    cols, rows, frames = c["cols"], c["rows"], c["frames"]
    x0, y0, cw, ch = X(col["x"]), Y(col["y"]), round(col["w"] * s, 2), round(col["h"] * s, 2)
    # the clip's frame now (the last one while it slides away), and the next clip's first frame sliding up under it
    frame = g.op("Min", A=g.op("FTrunc", A=g.op("Multiply_DoubleDouble", A=g.get("FeedT"), B=float(c["fps"]))), B=frames - 1)
    k = g.op("FClamp", Value=g.get("FeedSlide"), Min=0, Max=1)
    eased = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=k, B=k),
                 B=g.op("Subtract_DoubleDouble", A=3, B=g.op("Multiply_DoubleDouble", A=k, B=2)))
    off = g.op("SelectFloat", A=eased, B=0, bPickA=g.op("GreaterEqual_DoubleDouble", A=g.get("FeedSlide"), B=0))
    stay = g.op("Subtract_DoubleDouble", A=1, B=off)
    u0 = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.op("Percent_IntInt", A=frame, B=cols)), B=float(cols))
    v0 = g.op("Divide_DoubleDouble", A=g.op("Add_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.op("Divide_IntInt", A=frame, B=cols)), B=off),
              B=float(rows))
    g.run(CANVAS + "K2_DrawTexture", canvas, RenderTexture=g.item(g.get("ClipFrames"), _index(g)),
          ScreenPosition=f"(X={x0},Y={y0})", ScreenSize=g.op("MakeVector2D", X=cw, Y=g.op("Multiply_DoubleDouble", A=stay, B=ch)),
          CoordinatePosition=g.op("MakeVector2D", X=u0, Y=v0),
          CoordinateSize=g.op("MakeVector2D", X=1 / cols, Y=g.op("Divide_DoubleDouble", A=stay, B=float(rows))),
          RenderColor="(R=1,G=1,B=1,A=1)", BlendMode="BLEND_Opaque")
    g.branch(g.op("Greater_DoubleDouble", A=off, B=0))
    nxt = g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.get("FeedN"), B=1), B=g.pure(ARR + "Array_Length", TargetArray=g.get("ClipKeys")))
    g.run(CANVAS + "K2_DrawTexture", canvas, RenderTexture=g.item(g.get("ClipFrames"), nxt),
          ScreenPosition=g.op("MakeVector2D", X=x0, Y=g.op("Add_DoubleDouble", A=y0, B=g.op("Multiply_DoubleDouble", A=stay, B=ch))),
          ScreenSize=g.op("MakeVector2D", X=cw, Y=g.op("Multiply_DoubleDouble", A=off, B=ch)),
          CoordinatePosition="(X=0,Y=0)",
          CoordinateSize=g.op("MakeVector2D", X=1 / cols, Y=g.op("Divide_DoubleDouble", A=off, B=float(rows))),
          RenderColor="(R=1,G=1,B=1,A=1)", BlendMode="BLEND_Opaque")


def install(bp, repo, me, count_thing):
    """The feed's use and time (after the monitor's DrawMonitor and lime_shared's SendRoom); `count_thing`: the stats'
    CountThing (build_stats.thing_function), main.js bump(key, 1, id)."""
    c = spec(repo)
    count_thing(bp)

    g, _ = pp.function(bp, "FeedStart")  # laptop.set(true): from the column's top, this clip counts (onClip)
    for name, value in (("FeedOn", True), ("FeedT", 0), ("FeedSlide", -1), ("FeedAcc", 0)):
        g.set(name, value)
    g.set("ClipsSeen", g.op("Add_IntInt", A=g.get("ClipsSeen"), B=1))
    g.run(me + "CountThing", Key="clips", Id=g.item(g.get("ClipKeys"), _index(g)))
    g.run(me + "DrawMonitor")

    g, _ = pp.function(bp, "FeedUse")  # the screen: on, then the next clip (screenT.toggle: feed.swipe)
    off = g.branch(g.get("FeedOn"))
    g.branch(g.op("Less_DoubleDouble", A=g.get("FeedSlide"), B=0))
    g.set("FeedSlide", 0)
    g.fork(off, g.y + 300).run(me + "FeedStart")

    g, _ = pp.function(bp, "FeedPower")  # the keyboard: on / off (powerT.toggle)
    off = g.branch(g.get("FeedOn"))
    g.set("FeedOn", False)
    g.run(me + "DrawMonitor")
    g.fork(off, g.y + 300).run(me + "FeedStart")

    g, _ = pp.function(bp, "KeysUse")  # the keyboard's E: through the room the computer's power (ComputerHub.power)
    local = g.fork(g.branch(g.get("Shared")), g.y + 400)
    local.run(me + "FeedPower")
    g.run(me + "SendRoom", Kind="power", Args=g.op("SelectString", A="0", B="1", bPickA=g.get("RoomPower")))

    g, p = pp.function(bp, "FeedTick", [("DeltaSeconds", pp.REAL)])  # laptop.update / Feed.step
    g.branch(g.get("FeedOn"))
    away = g.fork(g.branch(g.op("Not_PreBool", A=g.get("Shared"))), g.y + 300)
    away.set("FeedOn", False)  # (the room's computer: ComputerHub.syncPower takes the screen)
    away.run(me + "DrawMonitor")
    dt = p["DeltaSeconds"]
    g.set("FeedT", g.op("Add_DoubleDouble", A=g.get("FeedT"), B=dt))
    side = g.named("Utilities|FlowControl|Sequence")
    g.step(side, exec_out="then_1")
    s = g.fork(pp.out(side, "then_0"), g.y + 400)
    s.branch(s.op("BooleanAND", A=s.op("Less_DoubleDouble", A=s.get("FeedSlide"), B=0),
                  B=s.op("Greater_DoubleDouble", A=s.get("FeedT"), B=float(c["swipe"]))))
    s.set("FeedSlide", 0)
    side = g.named("Utilities|FlowControl|Sequence")
    g.step(side, exec_out="then_1")
    s = g.fork(pp.out(side, "then_0"), g.y + 700)
    s.branch(s.op("GreaterEqual_DoubleDouble", A=s.get("FeedSlide"), B=0))
    s.set("FeedSlide", s.op("Add_DoubleDouble", A=s.get("FeedSlide"), B=s.op("Divide_DoubleDouble", A=dt, B=float(c["slide"]))))
    s.branch(s.op("GreaterEqual_DoubleDouble", A=s.get("FeedSlide"), B=1))
    s.set("FeedSlide", -1)
    s.set("FeedN", s.op("Add_IntInt", A=s.get("FeedN"), B=1))
    s.set("FeedT", 0)
    s.set("ClipsSeen", s.op("Add_IntInt", A=s.get("ClipsSeen"), B=1))
    s.run(me + "CountThing", Key="clips", Id=s.item(s.get("ClipKeys"), _index(s)))
    g.set("FeedAcc", g.op("Add_DoubleDouble", A=g.get("FeedAcc"), B=dt))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("FeedAcc"), B=REDRAW))
    g.set("FeedAcc", 0)
    g.run(me + "DrawMonitor")
