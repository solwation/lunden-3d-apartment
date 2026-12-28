"""#2712: the authorised manual report dialog (the web's src/adminreports.js) for the Windows game, stock UMG and
StringTable nodes. The pause/start menu opens it with the "Felanmälan" button (ui-extensions.json). The launcher's
ReportBridge (unreal/Launcher/ReportBridge.cs, -LundenReportBridge=) signs in at the Worker's /report-session with the
private game code and sends the report to /reports; the session token never reaches the game.

The dialog: the admin code (a password field, cleared at once) and Logga in; once signed in the report text, an optional
screenshot of the game view ("Bifoga skärmbild av spelvyn": a one-shot scene capture from the player's camera, without the
menus, 1280 x 720, written as a JPEG beside the request) and Skicka, Logga ut and Stäng. A retry of an unchanged report
keeps its submission id (and its screenshot), so the receiver stores it once; a changed text or image choice is a new
submission, like the web's pending snapshot. Without a bridge (offline, or no launcher) the dialog says so.

    run-python.ps1 tools/unreal-engine/python/build_report.py [--check]
Writes /Game/Lunden/UI/Report/WBP_LundenReport and ST_LundenReport; logs LUNDEN_REPORT_WIDGET_OK.
"""
import hashlib
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
from build_drawings import ensure_asset, save
from build_network import empty, join, replace
from build_network_peers import split, string_eq

FOLDER = "/Game/Lunden/UI/Report"
WIDGET = FOLDER + "/WBP_LundenReport"
TABLE_PATH = FOLDER + "/ST_LundenReport"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork"
AVATAR = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C"
LOOK = "/Game/Lunden/Avatar/Looks/BPC_LundenLook.BPC_LundenLook_C"
ME = pp.class_path(WIDGET) + ":"
UMG = "/Script/UMG."
SYS = "KismetSystemLibrary:"
S = "KismetStringLibrary:"
TABLE = "KismetStringTableLibrary:"
R = "KismetRenderingLibrary:"
METHODS = ("SetShown", "Show", "Bridge", "SendRequest", "HandleReply", "PollReply", "RequestState", "Login", "Capture",
           "Prepare", "Submit", "Logout", "CloseReport")
INK = u.LinearColor(.05, .09, .12, 1)
SHOT = (1280, 720)  # REPORTS.imageEdge 1280 (src/config.js); the web scales its capture to the same edge
SHOT_QUALITY = 60   # *guess*: keeps a 1280 x 720 game view under REPORTS.imageBytes (200 KiB)
TAG = "Lunden.ReportWidget"
# Status lines: the web's own words where it has them (src/adminreports.js)
WORDS = {
    "in": "Inloggad. Skriv rapporten och välj Skicka.",
    "out": "Ange din adminkod för att öppna rapporteringen.",
    "expired": "Adminsessionen har gått ut. Ange din adminkod igen.",
    "denied": "Inloggningen misslyckades.",
    "rate": "Vänta en minut innan nästa försök.",
    "off": "Adminrapportering är inte aktiverad på servern.",
    "net": "Kunde inte ansluta. Försök igen; texten finns kvar.",
    "sent0": "Rapporten utan bilder är sparad och väntar på granskning.",
    "sent1": "Rapporten med 1 bild är sparad och väntar på granskning.",
    "image": "Skärmbilden kunde inte bifogas. Försök igen eller skicka utan bild; texten finns kvar.",
    "big": "Rapporten är för stor. Skicka utan skärmbild; texten finns kvar.",
    "text": "Skriv 1–4000 tecken i rapporten.",
    "fail": "Rapporten kunde inte sparas. Texten finns kvar.",
    "busy": "Vänta tills den pågående begäran är klar.",
    "offline": "Felanmälan är inte tillgänglig offline eller utan startprogrammet.",
    "wait": "Ansluter …",
    "sending": "Skickar rapporten …",
    "timeout": "Inget svar från startprogrammet. Försök igen; texten finns kvar.",
}


def tree(bp):
    def add(cls, key, parent=""):
        widget = u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create " + key)
        return widget

    def pad(widget, left, top, right, bottom):
        widget.get_editor_property("slot").set_padding(u.Margin(left, top, right, bottom))

    def text(key, parent, words, size, bold=False, live=False):
        if live:
            holder = add(u.InvalidationBox, key, parent)
            holder.set_editor_property("can_cache", False)
            parent, key = key, key + "Text"
        block = add(u.TextBlock, key, parent)
        block.set_text(u.Text(words))
        font = block.get_editor_property("font")
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        block.set_editor_property("font", font)
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=INK))
        block.set_editor_property("auto_wrap_text", True)
        return holder if live else block

    def button(key, parent, title):
        made = add(u.Button, key, parent)
        pad(made, 0, 12, 10, 0)
        text(key + "Text", key, title, 16, bold=True)

    add(u.CanvasPanel, "Root")
    dim = add(u.Image, "Dim", "Root")
    slot = dim.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(1, 1)))
    slot.set_offsets(u.Margin(0, 0, 0, 0))
    dim.set_color_and_opacity(u.LinearColor(.015, .027, .04, .72))
    frame = add(u.Border, "Card", "Root")
    slot = frame.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, .5), maximum=u.Vector2D(.5, .5)))
    slot.set_alignment(u.Vector2D(.5, .5))
    slot.set_position(u.Vector2D(0, 0))
    slot.set_auto_size(True)
    frame.set_brush_color(u.LinearColor(.96, .975, .983, 1))
    frame.set_padding(u.Margin(26, 22, 26, 22))
    width = add(u.SizeBox, "Width", "Card")
    width.set_width_override(580)
    add(u.VerticalBox, "Body", "Width")
    pad(text("Title", "Body", "Felanmälan", 27, bold=True), 0, 0, 0, 6)
    pad(text("About", "Body", "Rapporten går till spelets granskning, inte till andra spelare.", 14), 0, 0, 0, 8)
    pad(text("Status", "Body", "", 15, live=True), 0, 0, 0, 10)

    # (an InvalidationBox around each box: a widget the graphs can reach as a variable; panels are not variables)
    add(u.InvalidationBox, "LoginBox", "Body").set_editor_property("can_cache", False)
    add(u.VerticalBox, "LoginBody", "LoginBox")
    pad(text("CodeLabel", "LoginBody", "Adminkod", 15, bold=True), 0, 0, 0, 4)
    code = add(u.EditableTextBox, "Code", "LoginBody")
    code.set_editor_property("is_password", True)
    add(u.HorizontalBox, "LoginActions", "LoginBody")
    button("LoginButton", "LoginActions", "Logga in")
    button("LoginClose", "LoginActions", "Stäng")

    report = add(u.InvalidationBox, "ReportBox", "Body")
    report.set_editor_property("can_cache", False)
    report.set_visibility(u.SlateVisibility.COLLAPSED)
    add(u.VerticalBox, "ReportBody", "ReportBox")
    pad(text("TextLabel", "ReportBody", "Beskriv felet", 15, bold=True), 0, 0, 0, 4)
    size = add(u.SizeBox, "TextSize", "ReportBody")
    size.set_height_override(170)
    add(u.MultiLineEditableTextBox, "ReportText", "TextSize")
    add(u.HorizontalBox, "ShotRow", "ReportBody")
    pad(add(u.CheckBox, "ShotCheck", "ShotRow"), 0, 10, 8, 0)
    pad(text("ShotLabel", "ShotRow", "Bifoga skärmbild av spelvyn (utan menyer)", 15), 0, 10, 0, 0)
    add(u.HorizontalBox, "ReportActions", "ReportBody")
    button("SendButton", "ReportActions", "Skicka")
    button("LogoutButton", "ReportActions", "Logga ut")
    button("ReportClose", "ReportActions", "Stäng")

    offline = add(u.InvalidationBox, "OfflineBox", "Body")  # #3125: without the launcher neither box shows: a way out
    offline.set_editor_property("can_cache", False)
    offline.set_visibility(u.SlateVisibility.COLLAPSED)
    add(u.HorizontalBox, "OfflineActions", "OfflineBox")
    button("OfflineClose", "OfflineActions", "Stäng")


def text_of(g, key):
    cls = "EditableTextBox" if key == "Code" else "MultiLineEditableTextBox"
    return g.pure("KismetTextLibrary:Conv_TextToString", InText=g.pure(UMG + cls + ":GetText", g.get(key)))


def clear(g, key):
    cls = "EditableTextBox" if key == "Code" else "MultiLineEditableTextBox"
    g.run(UMG + cls + ":SetText", g.get(key), InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=""))


def csv_value(g, value):
    """A value inside a quoted CSV field: quotes doubled (the string table's CSV import)."""
    return g.pure(S + "Replace", SourceString=value, From='"', To='""', SearchCase="CaseSensitive")


def functions(bp, network):
    widget_type = pp.BP.get_object_reference_type(u.Widget.static_class())
    g, p = pp.function(bp, "SetShown", [("Target", widget_type), ("On", pp.BOOL)])
    hidden = g.fork(g.branch(p["On"]), g.y + 300)
    g.run(UMG + "Widget:SetVisibility", p["Target"], InVisibility="Visible")
    hidden.run(UMG + "Widget:SetVisibility", p["Target"], InVisibility="Collapsed")

    g, _ = pp.function(bp, "Bridge", outputs=[("Path", pp.STRING)])
    known = g.fork(g.branch(empty(g, g.get("BridgePath"))), 400)
    known.ret(Path=known.get("BridgePath"))
    parsed = g.node_of(SYS + "ParseParamValue", InString=g.pure(SYS + "GetCommandLine"), InParam="-LundenReportBridge=")
    none = g.fork(g.branch(pp.out(parsed, "ReturnValue")), 700)
    none.ret(Path="")
    g.set("BridgePath", replace(g, pp.out(parsed, "OutValue"), [("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")]))
    g.ret(Path=g.get("BridgePath"))

    # Show(Words): the status line and which box is open (the report box when signed in, else the login box; none offline)
    g, p = pp.function(bp, "Show", [("Words", pp.STRING)])
    widget = g.pure(UMG + "ContentWidget:GetContent", g.get("Status"))
    block = g.cast(widget, ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", block, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Words"]))
    online = g.op("Not_PreBool", A=empty(g, g.pure(ME + "Bridge", result="Path")))
    g.run(ME + "SetShown", Target=g.get("ReportBox"), On=g.op("BooleanAND", A=g.get("SignedIn"), B=online))
    g.run(ME + "SetShown", Target=g.get("LoginBox"), On=g.op("BooleanAND", A=g.op("Not_PreBool", A=g.get("SignedIn")), B=online))
    g.run(ME + "SetShown", Target=g.get("OfflineBox"), On=g.op("Not_PreBool", A=online))

    # SendRequest(Packet, Code, Name, Text): one string-table request file and the reply it waits for (20 s)
    g, p = pp.function(bp, "SendRequest", [("Packet", pp.STRING), ("Code", pp.STRING), ("Name", pp.STRING),
                                           ("Text", pp.STRING)], [("Sent", pp.BOOL)])
    path = g.pure(ME + "Bridge", result="Path")
    offline = g.fork(g.branch(g.op("Not_PreBool", A=empty(g, path))), 400)
    offline.run(ME + "Show", Words=WORDS["offline"])
    offline.ret(Sent=False)
    busy = g.fork(g.branch(empty(g, g.get("PendingResponse"))), 700)
    busy.run(ME + "Show", Words=WORDS["busy"])
    busy.ret(Sent=False)
    key = g.pure("KismetGuidLibrary:Conv_GuidToString", InGuid=g.pure("KismetGuidLibrary:NewGuid"))
    g.set("LastReply", key)
    csv = join(g, ['Key,SourceString\n"Packet","', csv_value(g, p["Packet"]), '"\n"Code","', csv_value(g, p["Code"]),
                   '"\n"Name","', csv_value(g, p["Name"]), '"\n"Text","', csv_value(g, p["Text"]), '"\n'])
    table = g.get("TableId")
    failed = g.fork(g.branch(g.pure(TABLE + "ImportTableFromCSVString", TableId=table, CSVString=csv)), 1000)
    failed.run(ME + "Show", Words=WORDS["fail"])
    failed.ret(Sent=False)
    # the code must not stay in the game's string table after it is written
    request = join(g, [path, "/report-", g.get("LastReply"), ".csv"])
    written = g.pure(TABLE + "ExportTableToCSVFile", TableId=table, Filename=request)
    g.pure(TABLE + "ImportTableFromCSVString", TableId=table, CSVString='Key,SourceString\n"Packet",""\n')
    failed2 = g.fork(g.branch(written), 1300)
    failed2.run(ME + "Show", Words=WORDS["fail"])
    failed2.ret(Sent=False)
    g.set("PendingResponse", join(g, [path, "/reply-", g.get("LastReply"), ".csv"]))
    g.set("NextPoll", 0)
    g.set("Deadline", g.op("Add_DoubleDouble", A=g.pure("GameplayStatics:GetRealTimeSeconds"), B=20))
    g.ret(Sent=True)

    # HandleReply(Packet): the launcher's answer
    g, p = pp.function(bp, "HandleReply", [("Packet", pp.STRING)])
    parts = split(g, p["Packet"], "\t")
    head = g.item(parts, 0)
    sending = g.get("Sending")  # (PollReply clears it after this reply)
    cases = [("in", True, WORDS["in"]), ("denied", False, WORDS["denied"]), ("off", False, WORDS["off"])]
    for word, signed, words in cases:
        other = g.fork(g.branch(string_eq(g, head, word)), g.y + 300)
        g.set("SignedIn", signed)
        g.run(ME + "Show", Words=words)
        if signed:  # (the box with the focus has closed)
            g.run(UMG + "Widget:SetKeyboardFocus", g.get("ReportText"))
        g = other
    other = g.fork(g.branch(string_eq(g, head, "out")), g.y + 300)
    g.set("SignedIn", False)
    g.run(ME + "Show", Words=g.op("SelectString", A=WORDS["expired"], B=WORDS["out"], bPickA=sending))
    g.run(UMG + "Widget:SetKeyboardFocus", g.get("Code"))
    g = other
    other = g.fork(g.branch(string_eq(g, head, "sent")), g.y + 300)
    clear(g, "ReportText")
    g.run(UMG + "CheckBox:SetIsChecked", g.get("ShotCheck"), InIsChecked=False)
    g.set("Submission", "")
    g.set("LastText", "")
    g.run(ME + "Show", Words=g.op("SelectString", A=WORDS["sent1"], B=WORDS["sent0"],
                                  bPickA=string_eq(g, g.item(parts, 1), "1")))
    g = other
    for word in ("rate", "net", "image", "big", "text"):
        other = g.fork(g.branch(string_eq(g, head, word)), g.y + 300)
        g.run(ME + "Show", Words=WORDS[word])
        g = other
    g.run(ME + "Show", Words=WORDS["fail"])

    g, _ = pp.function(bp, "PollReply")
    g.branch(g.op("Not_PreBool", A=empty(g, g.get("PendingResponse"))))
    now = g.pure("GameplayStatics:GetRealTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextPoll")))
    g.set("NextPoll", g.op("Add_DoubleDouble", A=now, B=.15))
    waiting = g.fork(g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=g.get("PendingResponse"))), 500)
    waiting.branch(waiting.op("GreaterEqual_DoubleDouble", A=now, B=waiting.get("Deadline")))
    waiting.set("PendingResponse", "")
    waiting.set("Sending", False)
    waiting.run(ME + "Show", Words=WORDS["timeout"])
    table = g.get("TableId")
    loaded = g.pure(TABLE + "ImportTableFromCSVFile", TableId=table, Filename=g.get("PendingResponse"))
    g.set("PendingResponse", "")
    bad = g.fork(g.branch(loaded), 900)
    bad.run(ME + "HandleReply", Packet="fail")
    bad.set("Sending", False)
    g.run(ME + "HandleReply", Packet=g.pure(TABLE + "GetTableEntrySourceString", TableId=table, Key="Packet"))
    g.set("Sending", False)

    g, _ = pp.function(bp, "RequestState")
    g.set("NeedsState", False)
    offline = g.fork(g.branch(g.op("Not_PreBool", A=empty(g, g.pure(ME + "Bridge", result="Path")))), 400)
    offline.run(ME + "Show", Words=WORDS["offline"])
    offline.run(UMG + "Widget:SetKeyboardFocus", offline.get("OfflineClose"))
    g.run(ME + "Show", Words=WORDS["wait"])
    g.run(ME + "SendRequest", Packet="state", Code="", Name="", Text="")

    g, _ = pp.function(bp, "Login")
    sent = g.run(ME + "SendRequest", Packet="login", Code=text_of(g, "Code"), Name="", Text="")
    clear(g, "Code")  # (after the request: a pure read is evaluated when the request runs)
    g.branch(pp.out(sent, "Sent"))
    g.run(ME + "Show", Words=WORDS["wait"])

    # Capture(Id): the game view from the player's camera, without menus, as a JPEG beside the request
    g, p = pp.function(bp, "Capture", [("Id", pp.STRING)], [("Done", pp.BOOL)])
    file = join(g, [g.pure(ME + "Bridge", result="Path"), "/report-image-", p["Id"], ".jpg"])
    kept = g.fork(g.branch(g.op("Not_PreBool", A=g.pure("BlueprintPathsLibrary:FileExists", InPath=file))), 400)
    kept.ret(Done=True)  # (a retry keeps the picture it already took)
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    none = g.fork(g.branch(g.pure(SYS + "IsValid", Object=camera)), 700)
    none.ret(Done=False)
    missing = g.fork(g.branch(g.pure(SYS + "IsValid", Object=g.get("Shot"))), 1000)
    missing.ret(Done=False)  # (Construct makes the target)
    action = next((str(n) for n in g.g.list_available_nodes([]) if str(n).replace(" ", "").lower().endswith("spawnactorfromclass")), None)
    if not action:
        raise RuntimeError("Missing Spawn Actor from Class")
    spawn = g.named(action)
    pp.feed(spawn, "Class", "/Script/Engine.SceneCapture2D")
    pp.feed(spawn, "SpawnTransform", g.op("MakeTransform", Location=g.pure("PlayerCameraManager:GetCameraLocation", camera),
                                          Rotation=g.pure("PlayerCameraManager:GetCameraRotation", camera), Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(spawn)
    actor = g.cast(pp.out(spawn, "ReturnValue"), ["CastToSceneCapture2D", "Cast To SceneCapture2D"], u.SceneCapture2D.static_class())
    capture = g.get("CaptureComponent2D", "/Script/Engine.SceneCapture2D", actor)
    sc = "/Script/Engine.SceneCaptureComponent2D"
    for name, value in (("TextureTarget", g.get("Shot")), ("FOVAngle", g.pure("PlayerCameraManager:GetFOVAngle", camera)),
                        ("CaptureSource", "SCS_FinalColorLDR"), ("bCaptureEveryFrame", False), ("bCaptureOnMovement", False)):
        g.set(name, value, sc, capture)
    # #3050: the game's ambient light, daylight, weather and tone mapping are post-process materials, which Unreal gives only
    # to a view with a view state; a capture taken once has one only with this flag (as the bestiary's lens, #3303). Without
    # it every shadow in the report's picture was black.
    g.set("bAlwaysPersistRenderingState", True, "/Script/Engine.SceneCaptureComponent", capture)
    # #3050: the mirror's copy of the player stands round the camera and only scene captures see it (LOOK's CaptureOnly):
    # hide it, as the bestiary's photo does (build_bestiary.py hide_player). What the hand holds stays, as on the screen.
    avatars = g.node_of("GameplayStatics:GetAllActorsOfClass", ActorClass=AVATAR)
    figure, _, done = g.loop(pp.out(avatars, "OutActors"))
    avatar = g.cast(figure, ["CastToActor"], u.Actor.static_class(), u.load_class(None, AVATAR))
    look = g.get("Look", AVATAR, avatar)
    g.branch(g.pure(SYS + "IsValid", Object=look))
    g.branch(g.get("CaptureOnly", LOOK, look))
    g.run("SceneCaptureComponent:HideActorComponents", capture, InActor=avatar, bIncludeFromChildActors=True)
    g = g.fork(done, 400)
    # (#3050: twice; the sky's materials read the exposure of the view's previous frame, which a first frame does not have:
    # its sky came out dark. The second picture is the one written)
    g.run("SceneCaptureComponent2D:CaptureScene", capture)
    g.run("SceneCaptureComponent2D:CaptureScene", capture)
    g.run("/Script/ImageWriteQueue.ImageWriteBlueprintLibrary:ExportToDisk", Texture=g.get("Shot"), Filename=file,
          Options=g.get("WriteOptions"))
    g.run("Actor:K2_DestroyActor", actor)
    g.ret(Done=g.pure("BlueprintPathsLibrary:FileExists", InPath=file))

    # Prepare(Same, Text, Shot): a changed text or image choice starts a new submission (and a new picture)
    g, p = pp.function(bp, "Prepare", [("Same", pp.BOOL), ("Text", pp.STRING), ("Shot", pp.BOOL)])
    g.branch(g.op("Not_PreBool", A=p["Same"]))
    g.set("Submission", g.pure("KismetGuidLibrary:Conv_GuidToString", InGuid=g.pure("KismetGuidLibrary:NewGuid")))
    g.set("LastText", p["Text"])
    g.set("LastShot", p["Shot"])

    # Submit: the report text, the player's name and the optional screenshot, as one submission
    g, _ = pp.function(bp, "Submit")
    text = text_of(g, "ReportText")
    shot = g.pure(UMG + "CheckBox:IsChecked", g.get("ShotCheck"))
    length = g.pure(S + "Len", S=g.pure(S + "TrimTrailing", SourceString=g.pure(S + "Trim", SourceString=text)))
    bad = g.fork(g.branch(g.op("BooleanAND", A=g.op("Greater_IntInt", A=length, B=0),
                               B=g.op("LessEqual_IntInt", A=g.pure(S + "Len", S=text), B=4000))), 400)
    bad.run(ME + "Show", Words=WORDS["text"])
    busy = g.fork(g.branch(empty(g, g.get("PendingResponse"))), 700)
    busy.run(ME + "Show", Words=WORDS["busy"])
    # a changed text or image choice is a new submission; an unchanged retry keeps its id (and picture)
    same = g.op("BooleanAND", A=g.op("BooleanAND", A=string_eq(g, text, g.get("LastText")),
                                     B=g.op("EqualEqual_BoolBool", A=shot, B=g.get("LastShot"))),
                B=g.op("Not_PreBool", A=empty(g, g.get("Submission"))))
    g.run(ME + "Prepare", Same=same, Text=text, Shot=shot)
    nopic = g.fork(g.branch(shot), 1300)
    pictured = g
    taken = pictured.fork(pictured.branch(pp.out(pictured.run(ME + "Capture", Id=pictured.get("Submission")), "Done")), 1600)
    taken.run(ME + "Show", Words=WORDS["image"])
    for chain, flag in ((pictured, "1"), (nopic, "0")):
        pawn = chain.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
        found = chain.pure("Actor:GetComponentByClass", pawn, ComponentClass=pp.class_path(NETWORK))
        if network:
            net = pp.cast_component(chain, found, NETWORK)
            name = chain.get("DisplayName", pp.class_path(NETWORK), net)
        else:
            name = ""
        sent = chain.run(ME + "SendRequest", Packet=join(chain, ["send\t", chain.get("Submission"), "\t" + flag]),
                         Code="", Name=name, Text=text)
        chain.branch(pp.out(sent, "Sent"))
        chain.set("Sending", True)
        chain.run(ME + "Show", Words=WORDS["sending"])

    g, _ = pp.function(bp, "Logout")
    g.set("SignedIn", False)
    g.run(ME + "SendRequest", Packet="logout", Code="", Name="", Text="")
    g.run(ME + "Show", Words=WORDS["out"])

    g, _ = pp.function(bp, "CloseReport")
    clear(g, "Code")
    g.run(UMG + "Widget:RemoveFromParent")


def events(bp):
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventConstruct", "Construct", 0)
    for key, method in (("LoginButton", "Login"), ("LoginClose", "CloseReport"), ("SendButton", "Submit"),
                        ("LogoutButton", "Logout"), ("ReportClose", "CloseReport"), ("OfflineClose", "CloseReport")):
        widget = g.get(key)
        choice = next(str(c) for c in g.g.list_available_nodes([widget]) if str(c).endswith("|AssignOnClicked"))
        before = {n.get_name() for n in g.g.list_all_nodes()}
        node = g.g.create_node_from_name(choice, u.Vector2D(g.x, 0), [widget])
        g.step(node)
        pp.link(widget, pp.inp(node, "self"))
        handler, = [n for n in g.g.list_all_nodes()
                    if n.get_name() not in before and n.get_class().get_name() == "K2Node_CustomEvent"]
        g.fork(pp.out(handler, "then"), 400).run(ME + method)
        pp.BP.compile_blueprint(bp)
    # (#3050: the final colour is already display encoded; an sRGB target encoded it again and washed the picture out)
    g.set("Shot", g.pure(R + "CreateRenderTarget2D", Width=SHOT[0], Height=SHOT[1], Format="RTF_RGBA8"))
    # the state is asked on the first tick, so a test can set BridgePath right after the menu opens the dialog
    g.set("NeedsState", True)
    g.run(ME + "Show", Words=WORDS["wait"])
    g.run(UMG + "Widget:SetKeyboardFocus", g.get("Code"))
    pp.event(g, bp, "AddEvent|EventTick", "Tick", 900)
    ask = g.fork(g.branch(g.op("Not_PreBool", A=g.get("NeedsState"))), 1100)
    ask.run(ME + "RequestState")
    g.run(ME + "PollReply")

    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(entry, "InKeyEvent"))
    other = g.fork(g.branch(g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="Escape")), 450)
    g.run(ME + "CloseReport")
    g.ret(ReturnValue=g.pure(UMG + "WidgetBlueprintLibrary:Handled"))
    other.ret(ReturnValue=other.pure(UMG + "WidgetBlueprintLibrary:Unhandled"))


def main(argv):
    digest = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    existing = pp.ASSETS.load_asset(WIDGET) if pp.ASSETS.does_asset_exist(WIDGET) else None
    if "--check" in argv:
        if not existing or pp.ASSETS.get_metadata_tag(existing, TAG) != digest:
            raise RuntimeError(WIDGET + " is missing or stale: run build_report.py")
        u.log("LUNDEN_REPORT_WIDGET_OK check")
        return
    if existing:
        # a widget tree cannot be cleared from Python: remove the asset and build it again
        if not pp.ASSETS.delete_asset(WIDGET):
            raise RuntimeError("Could not remove the old " + WIDGET + " (take its git lfs lock first)")
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    tree(bp)
    pp.variables(bp, {"TableAsset": pp.BP.get_object_reference_type(u.Object.static_class()), "TableId": pp.NAME,
                      "BridgePath": pp.STRING, "PendingResponse": pp.STRING, "NextPoll": pp.REAL, "Deadline": pp.REAL,
                      "SignedIn": pp.BOOL, "NeedsState": pp.BOOL, "Submission": pp.STRING, "LastText": pp.STRING,
                      "LastShot": pp.BOOL, "LastReply": pp.STRING, "Sending": pp.BOOL,
                      "Shot": pp.BP.get_object_reference_type(u.TextureRenderTarget2D.static_class()),
                      "WriteOptions": pp.BP.get_struct_type(u.ImageWriteOptions.static_struct())})
    pp.BP.set_blueprint_variable_instance_editable(bp, "BridgePath", True)  # (the PIE test points it at its bridge)
    network = u.load_class(None, pp.class_path(NETWORK))
    functions(bp, network)
    events(bp)
    pp.compiled(bp)
    table = ensure_asset(TABLE_PATH, u.StringTable, u.StringTableFactory())
    save(table)
    defaults = u.get_default_object(bp.generated_class())
    defaults.set_editor_property("TableAsset", table)
    defaults.set_editor_property("TableId", u.StringTableLibrary.get_table_id(table))
    options = u.ImageWriteOptions()
    options.set_editor_property("format", u.DesiredImageFormat.JPG)
    options.set_editor_property("compression_quality", SHOT_QUALITY)
    options.set_editor_property("overwrite_file", True)
    for name in ("async_", "b_async", "async"):  # (bAsync; Python names a keyword with a trailing underscore)
        try:
            options.set_editor_property(name, False)
            break
        except Exception:
            continue
    else:
        raise RuntimeError("ImageWriteOptions has no bAsync for Python: " + ", ".join(dir(options)))
    defaults.set_editor_property("WriteOptions", options)
    pp.ASSETS.set_metadata_tag(bp, TAG, digest)
    save(bp)
    u.log("LUNDEN_REPORT_WIDGET_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
