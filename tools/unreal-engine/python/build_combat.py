"""#3077 (part of #2715): the fight's hearts in the HUD and the PvP points in the player's statistics,
/Game/Lunden/Combat/ (player-extensions.json row Combat on the character).

    run-python.ps1 tools/unreal-engine/python/build_combat.py [--check | --force]

The web's src/combat.js Combat from tools/unreal-engine/combat-contract.json (combat-contract.mjs reads the web's code):

  BPC_LundenCombat   character component. Every tick:
    Watch()  the points: BP_LundenNerf (#2715, nerf_shared.py) confirms the room's `hit` rows in HitsConfirmed and adds
             their award points to PvpPoints, and counts the room's `hurt` rows in HurtsTaken. Each new hit counts
             `pvpHits` (main.js onHit: bump('pvpHits'), SCORE.each.pvpHits points), the award over that base counts
             `pvpRangePoints` (src/stats.js awardPvpRange), and each hurt is BPC_LundenStats.Penalize('pvpHurt') (main.js
             onHurt: penalize('pvpHurt'), #3252: `penalties.pvpHurt` + 1 and the deduction off the score total).
             The Nerf's counters are only read, never written, so the Nerf's own Blueprint stays as it is.
    Heal()   src/combat.js recoveryClock / recoverOffline: while not in a shared room and a life is missing, one life back
             every HealSeconds of real time (online the room heals, #2293's UpdateRoomLife writes Lives).
    Show()   src/combat.js update: the hearts "❤ lives/max" while a fight is on (`active`: in the shared room, a weapon
             (COMBAT.weapons) in our hand (BPC_LundenNetwork.HeldState, what the launcher sends as `h`), and another
             player present (not away) holding one (BP_LundenPeer.Holding)) or while a life is missing.
  WBP_LundenLives    the web's #lives: a dark rounded line under the compass, on its centre line (src/hudicons.css).

Test log: WeHold, FoeCount, Active, HeartsShown, HeartsText, CountedHits, CountedRange, CountedHurts, Healed.
Unreal difference: only what HeldState reports counts as our weapon (the blaster today; the web also arms the saber,
wands, rifle, ball, bow and web shooter); the score total itself waits for Unreal's score (see docs/development/unreal.md).
Run before build_player.py (its row loads this class). Logs LUNDEN_COMBAT_OK.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import player_parts as pp  # noqa: E402
import build_stats as stats  # noqa: E402
from build_drawings import ensure_asset, save  # noqa: E402
from build_network_peers import string_eq  # noqa: E402

FOLDER = "/Game/Lunden/Combat"
PATH = FOLDER + "/BPC_LundenCombat"
WIDGET = FOLDER + "/WBP_LundenLives"
PLAYER = "/Game/Lunden/Player/BP_LundenPlayer"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
PEER = "/Game/Lunden/Network/BP_LundenPeer"
NERF = "/Game/Lunden/Nerf/BP_LundenNerf"
SPEC_TAG = "Lunden.SpecHash"
REPO = Path(__file__).resolve().parents[3]
CONTRACT = REPO / "tools/unreal-engine/combat-contract.json"
# The compass in WBP_LundenHud (build_ui.py hud(): top right, 16 from the edges, COMPASS = 64 across): the hearts' line
# hangs livesGapPx under it, centred on its middle, as src/hudicons.css puts #lives under #compass.
COMPASS_EDGE, COMPASS = 16, 64
FUNCTIONS = ("Online", "Armed", "Foes", "Watch", "CountHits", "CountHurts", "CountKills", "Heal", "Show", "CountStat")
K, S, A, UMG = "KismetSystemLibrary:", "KismetStringLibrary:", "KismetArrayLibrary:", "/Script/UMG."
VARIABLES = {
    "Weapons": pp.array(pp.STRING), "Heart": pp.STRING, "HitBase": pp.INT, "HealSeconds": pp.REAL,
    # state
    "Nerf": pp.BP.get_object_reference_type(u.Actor.static_class()), "SeenHits": pp.INT, "SeenPoints": pp.INT,
    "SeenHurts": pp.INT, "HealAt": pp.REAL, "LastLine": pp.STRING,
    # test log
    "WeHold": pp.BOOL, "FoeCount": pp.INT, "Active": pp.BOOL, "HeartsShown": pp.BOOL, "HeartsText": pp.STRING,
    "CountedHits": pp.INT, "CountedRange": pp.INT, "SeenKills": pp.INT, "CountedKills": pp.INT, "CountedHurts": pp.INT, "Healed": pp.INT,
}


def contract():
    C = json.loads(CONTRACT.read_text(encoding="utf-8"))
    if C.get("formatVersion") != 1 or C.get("kind") != "lunden-combat-contract":
        raise RuntimeError(f"{CONTRACT}: not a version 1 combat-contract.json (run combat-contract.mjs)")
    return C


def lives_widget(C):
    """WBP_LundenLives: the web's #lives (src/combat.js: 600 15px system-ui, white on rgba(18, 22, 30, .6), padding 3px 10px,
    radius 12px) with ShowLine(Text)."""
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    lookup, add = u.EditorUtilityLibrary.find_source_widget_by_name, u.EditorUtilityLibrary.add_source_widget
    if not lookup(bp, "Line"):
        add(bp, u.CanvasPanel, "Root", "")
        frame = add(bp, u.Border, "Panel", "Root")
        slot = frame.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(1, 0), maximum=u.Vector2D(1, 0)))
        slot.set_alignment(u.Vector2D(.5, 0))
        slot.set_position(u.Vector2D(-(COMPASS_EDGE + COMPASS / 2), COMPASS_EDGE + COMPASS + C["livesGapPx"]))
        slot.set_auto_size(True)
        frame.set_padding(u.Margin(10, 3, 10, 3))
        brush = frame.get_editor_property("background")
        brush.set_editor_property("draw_as", u.SlateBrushDrawType.ROUNDED_BOX)
        outline = brush.get_editor_property("outline_settings")
        outline.set_editor_property("rounding_type", u.SlateBrushRoundingType.FIXED_RADIUS)
        outline.set_editor_property("corner_radii", u.Vector4(12, 12, 12, 12))
        brush.set_editor_property("outline_settings", outline)
        frame.set_editor_property("background", brush)
        frame.set_brush_color(u.LinearColor(18 / 255, 22 / 255, 30 / 255, .6))
        wrapper = add(bp, u.InvalidationBox, "Line", "Panel")
        wrapper.set_editor_property("can_cache", False)
        add(bp, u.TextBlock, "LineText", "Line")
    line = lookup(bp, "LineText")
    font = line.get_editor_property("font")
    font.set_editor_property("size", 14)  # (the HUD's own labels' size, build_ui.py Fps; as tall as the web's 15 px next to them)
    font.set_editor_property("typeface_font_name", "Bold")
    line.set_editor_property("font", font)
    line.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1, 1, 1, 1)))
    editor = (pp.GRAPH.get_graph_editor_by_name(bp, "ShowLine")
              if "ShowLine" in [str(name) for name in pp.BP.list_graph_names(bp)] else None)
    if editor:
        entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
        g, p = pp.Graph(editor, pp.out(entry, "then"), bp), {"Text": pp.out(entry, "Text")}
    else:
        g, p = pp.function(bp, "ShowLine", [("Text", pp.STRING)])
    block = g.pure(UMG + "ContentWidget:GetContent", g.get("Line"))
    text = g.cast(block, ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", text, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Text"]))
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def owner_component(g, path):
    """The owner's component at `path` (in the chain; stops when missing)."""
    found = g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"), ComponentClass=pp.class_path(path))
    return found


def build(C, widget_class):
    bp = pp.fresh_component(PATH, FUNCTIONS)
    pp.variables(bp, VARIABLES)
    pp.variables(bp, {"Hearts": pp.BP.get_object_reference_type(widget_class)})
    for name in ("HealSeconds", "HealAt"):  # (tests/test_combat.py sets them on the pawn's component)
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH)
    player = pp.class_path(PLAYER)
    stats.count_function(bp)

    # Online() -> Yes: the shared room has taken us in (src/combat.js ghosts.connected)
    g, _ = pp.function(bp, "Online", outputs=[("Yes", pp.BOOL)])
    found = owner_component(g, SHARED)
    missing = g.branch(g.pure(K + "IsValid", Object=found))
    room = pp.cast_component(g, found, SHARED)
    g.ret(Yes=g.get("Joined", pp.class_path(SHARED), room))
    g.fork(missing, 400).ret(Yes=False)

    # Armed() -> Yes: what our hand holds is a weapon (main.js weaponKey; HeldState is the launcher's `h`)
    g, _ = pp.function(bp, "Armed", outputs=[("Yes", pp.BOOL)])
    found = owner_component(g, NETWORK)
    missing = g.branch(g.pure(K + "IsValid", Object=found))
    net = pp.cast_component(g, found, NETWORK)
    held = g.pure(pp.class_path(NETWORK) + ":HeldState", target=net, result="Held")
    g.ret(Yes=g.pure(A + "Array_Contains", TargetArray=g.get("Weapons"), ItemToFind=held))
    g.fork(missing, 400).ret(Yes=False)

    # Foes(): FoeCount = the other players present (not away) holding a weapon (src/combat.js foes)
    g, _ = pp.function(bp, "Foes")
    g.set("FoeCount", 0)
    peer = pp.class_path(PEER)
    figures = g.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors", ActorClass=peer)
    actor, _, _ = g.loop(figures)
    typed = g.cast(actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, peer))
    armed = g.pure(A + "Array_Contains", TargetArray=g.get("Weapons"), ItemToFind=g.get("Holding", peer, typed))
    g.branch(g.op("BooleanAND", A=armed, B=g.op("Not_PreBool", A=g.get("Away", peer, typed))))
    g.set("FoeCount", g.op("Add_IntInt", A=g.get("FoeCount"), B=1))

    nerf = pp.class_path(NERF)
    # CountHits(): main.js onHit bump('pvpHits') per hit; stats.js awardPvpRange: the award over SCORE.each.pvpHits
    # (New and Range are locals: their pure inputs change once SeenHits / SeenPoints are written)
    g, _ = pp.function(bp, "CountHits")
    typed = g.cast(g.get("Nerf"), ["CastToActor"], u.Actor.static_class(), u.load_class(None, nerf))
    hits, points = g.get("HitsConfirmed", nerf, typed), g.get("PvpPoints", nerf, typed)
    stats.local(g, "New", pp.INT)
    stats.local(g, "Range", pp.INT)
    stats.lset(g, "New", g.op("Subtract_IntInt", A=hits, B=g.get("SeenHits")))
    g.branch(g.op("Greater_IntInt", A=stats.lget(g, "New"), B=0))
    stats.lset(g, "Range", g.op("Max", B=0, A=g.op("Subtract_IntInt", A=g.op("Subtract_IntInt", A=points, B=g.get("SeenPoints")),
                                                    B=g.op("Multiply_IntInt", A=stats.lget(g, "New"), B=g.get("HitBase")))))
    g.set("SeenHits", hits)
    g.set("SeenPoints", points)
    g.run(me + ":CountStat", Key=C["counters"]["hits"], Amount=stats.lget(g, "New"))
    g.set("CountedHits", g.op("Add_IntInt", A=g.get("CountedHits"), B=stats.lget(g, "New")))
    g.set("CountedRange", g.op("Add_IntInt", A=g.get("CountedRange"), B=stats.lget(g, "Range")))
    g.branch(g.op("Greater_IntInt", A=stats.lget(g, "Range"), B=0))
    g.run(me + ":CountStat", Key=C["counters"]["range"], Amount=stats.lget(g, "Range"))

    # CountHurts(): main.js onHurt penalize('pvpHurt'): stats.penalties.pvpHurt + 1 per hurt
    g, _ = pp.function(bp, "CountHurts")
    typed = g.cast(g.get("Nerf"), ["CastToActor"], u.Actor.static_class(), u.load_class(None, nerf))
    hurts = g.get("HurtsTaken", nerf, typed)
    stats.local(g, "New", pp.INT)
    stats.lset(g, "New", g.op("Subtract_IntInt", A=hurts, B=g.get("SeenHurts")))
    g.branch(g.op("Greater_IntInt", A=stats.lget(g, "New"), B=0))
    g.set("SeenHurts", hurts)
    g.set("CountedHurts", g.op("Add_IntInt", A=g.get("CountedHurts"), B=stats.lget(g, "New")))
    # #3252: penalize('pvpHurt') once per hurt: penalties.pvpHurt + 1 and SCORE.penalties.pvpHurt off the score total
    _, _ = g.count(1, stats.lget(g, "New"))
    g.run(stats.ME + "Penalize", stats.local_stats(g), Key=C["counters"]["hurt"].split(".", 1)[1])

    # CountKills(): stats.js recordPlayerKill: `pvpKills` + 1 per hit that took the target's last life (#2876)
    g, _ = pp.function(bp, "CountKills")
    typed = g.cast(g.get("Nerf"), ["CastToActor"], u.Actor.static_class(), u.load_class(None, nerf))
    kills = g.get("KillsConfirmed", nerf, typed)
    stats.local(g, "New", pp.INT)
    stats.lset(g, "New", g.op("Subtract_IntInt", A=kills, B=g.get("SeenKills")))
    g.branch(g.op("Greater_IntInt", A=stats.lget(g, "New"), B=0))
    g.set("SeenKills", kills)
    g.set("CountedKills", g.op("Add_IntInt", A=g.get("CountedKills"), B=stats.lget(g, "New")))
    g.run(me + ":CountStat", Key="pvpKills", Amount=stats.lget(g, "New"))

    # Watch(): find the Nerf controller (its level streams in after BeginPlay), then count what it confirmed since
    g, _ = pp.function(bp, "Watch")
    found = g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("Nerf"))))
    g.set("Nerf", g.pure("GameplayStatics:GetActorOfClass", ActorClass=nerf))
    g.branch(g.pure(K + "IsValid", Object=g.get("Nerf")))
    typed = g.cast(g.get("Nerf"), ["CastToActor"], u.Actor.static_class(), u.load_class(None, nerf))
    for mine, theirs in (("SeenHits", "HitsConfirmed"), ("SeenPoints", "PvpPoints"), ("SeenHurts", "HurtsTaken"),
                         ("SeenKills", "KillsConfirmed")):
        g.set(mine, g.get(theirs, nerf, typed))
    f = g.fork(found, 500)
    f.run(me + ":CountHits")
    f.run(me + ":CountHurts")
    f.run(me + ":CountKills")

    # Heal(): src/combat.js recoveryClock / recoverOffline (real time, as the web's Date.now)
    g, _ = pp.function(bp, "Heal")
    who = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToCharacter"], u.Character.static_class(), u.load_class(None, player))
    lives, top = g.get("Lives", player, who), g.get("MaxLives", player, who)
    online = g.pure(me + ":Online", result="Yes")
    idle = g.branch(g.op("BooleanAND", A=g.op("Not_PreBool", A=online), B=g.op("Less_IntInt", A=lives, B=top)))
    g.fork(idle, 400).set("HealAt", -1.0)
    now = g.pure("GameplayStatics:GetRealTimeSeconds")
    started = g.branch(g.op("Less_DoubleDouble", A=g.get("HealAt"), B=0))
    g.set("HealAt", g.op("Add_DoubleDouble", A=now, B=g.get("HealSeconds")))
    g = g.fork(started, 800)
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("HealAt")))
    minutes = g.op("Add_IntInt", A=1, B=g.op("FFloor", A=g.op("Divide_DoubleDouble",
                                                                A=g.op("Subtract_DoubleDouble", A=now, B=g.get("HealAt")), B=g.get("HealSeconds"))))
    stats.local(g, "Minutes", pp.INT)
    stats.lset(g, "Minutes", minutes)
    m = stats.lget(g, "Minutes")
    g.set("Lives", g.op("Min", A=top, B=g.op("Add_IntInt", A=lives, B=m)), player, who)
    g.set("Healed", g.op("Add_IntInt", A=g.get("Healed"), B=m))
    g.set("HealAt", g.op("Add_DoubleDouble", A=g.get("HealAt"), B=g.op("Multiply_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=m),
                                                                          B=g.get("HealSeconds"))))

    # Show(): src/combat.js update: `active || lives < max` shows `❤ lives/max`
    g, _ = pp.function(bp, "Show")
    who = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToCharacter"], u.Character.static_class(), u.load_class(None, player))
    lives, top = g.get("Lives", player, who), g.get("MaxLives", player, who)
    g.set("WeHold", g.pure(me + ":Armed", result="Yes"))
    g.run(me + ":Foes")
    g.set("Active", g.op("BooleanAND", A=g.pure(me + ":Online", result="Yes"),
                         B=g.op("BooleanAND", A=g.get("WeHold"), B=g.op("Greater_IntInt", A=g.get("FoeCount"), B=0))))
    g.set("HeartsShown", g.op("BooleanOR", A=g.get("Active"), B=g.op("Less_IntInt", A=lives, B=top)))
    words = stats.cat(g, g.get("Heart"), " ", g.pure(S + "Conv_IntToString", InInt=lives), "/", g.pure(S + "Conv_IntToString", InInt=top))
    g.set("HeartsText", g.op("SelectString", A=words, B="", bPickA=g.get("HeartsShown")))
    g.branch(g.pure(K + "IsValid", Object=g.get("Hearts")))
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.get("HeartsText"), B=g.get("LastLine")))
    g.set("LastLine", g.get("HeartsText"))
    hide = g.branch(g.get("HeartsShown"))
    g.run(pp.class_path(WIDGET) + ":ShowLine", g.get("Hearts"), Text=g.get("HeartsText"))
    g.run(UMG + "Widget:SetVisibility", g.get("Hearts"), InVisibility="HitTestInvisible")
    g.fork(hide, g.y + 300).run(UMG + "Widget:SetVisibility", g.get("Hearts"), InVisibility="Collapsed")

    g = pp.events(bp)
    pp.event(g, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    g.set("HealAt", -1.0)
    # only the local player's own pawn draws the hearts
    g.branch(g.op("EqualEqual_ObjectObject", A=g.pure("ActorComponent:GetOwner"), B=g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)))
    widget = g.named("UserInterface|CreateWidget")
    pp.feed(widget, "Class", pp.class_path(WIDGET))
    pp.feed(widget, "OwningPlayer", g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0))
    g.step(widget)
    g.set("Hearts", pp.out(widget, "ReturnValue"))
    g.run(UMG + "Widget:SetVisibility", g.get("Hearts"), InVisibility="Collapsed")
    g.run(UMG + "UserWidget:AddToViewport", g.get("Hearts"), ZOrder=20)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 600)
    g.run(me + ":Watch")
    g.run(me + ":Heal")
    g.run(me + ":Show")
    pp.compiled(bp)
    return bp


def spec(C):
    parts = [Path(__file__), Path(pp.__file__), Path(stats.__file__)]
    blob = b"".join(p.read_bytes().replace(b"\r\n", b"\n") for p in parts)
    return hashlib.sha256(blob + json.dumps(C, sort_keys=True).encode()).hexdigest()


def main(argv):
    C = contract()
    want = spec(C)
    exists = pp.ASSETS.does_asset_exist(PATH) and pp.ASSETS.does_asset_exist(WIDGET)
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), SPEC_TAG) if exists else ""
    if "--check" in argv:
        if stored != want:
            raise RuntimeError(f"{PATH} is not built from these inputs (stored {stored[:16]}, want {want[:16]})")
        u.log(f"LUNDEN_COMBAT {PATH}: check passed, spec {want[:16]}")
    elif stored == want and "--force" not in argv:
        u.log(f"LUNDEN_COMBAT {PATH}: unchanged, nothing saved")
    else:
        widget_class = lives_widget(C)
        bp = build(C, widget_class)
        cdo = u.get_default_object(bp.generated_class())
        for name, value in {"Weapons": C["weapons"], "Heart": C["heart"], "HitBase": C["hitPoints"],
                            "HealSeconds": float(C["healSeconds"]), "HealAt": -1.0}.items():
            cdo.set_editor_property(name, value)
        pp.ASSETS.set_metadata_tag(bp, SPEC_TAG, want)
        save(bp)
        u.log(f"LUNDEN_COMBAT {PATH}: saved, spec {want[:16]}")
    u.log("LUNDEN_COMBAT_OK")


main(sys.argv[1:])
