"""#3122, #2836: the figures in the start and pause menu (WBP_LundenMenu), as the web's (src/playerportraits.js).

The player's row shows the player's own whole figure (`#player-avatar`, drawPlayerPortrait), redrawn when the look code
changes, and the top list a 22 px face before each name (portraitThumb; the silhouette for a player without a look).
Both pictures come from build_board_portraits.py's rig BP_LundenPortraits and its M_LundenPortraitUI, so that script runs
before build_ui.py, which calls `build` and hashes both files.
"""
import unreal as u

import build_board_portraits as portraits
import boards_bridge
import player_parts as pp
from build_network_peers import local_value, split

UMG = "/Script/UMG."
WIDTH, HEIGHT = 36, 56  # index.html .player-portrait, CSS px
RADIUS = 4 / HEIGHT  # its border-radius, of the height
FUNCTIONS = ("PortraitRig", "ShowFigure", "FillFace", "FillFaces")


def variables():
    return {"FigureCode": pp.STRING}


def material(g, image):
    g.run(UMG + "Image:SetBrushFromMaterial", target=image, Material=portraits.UI_MATERIAL + "." + portraits.UI_MATERIAL.rsplit("/", 1)[1])


def build(bp, me, save, rows):
    """`me`: the menu's class path, `save`: BFL_LundenSave's, `rows`: the top list's length."""
    portraits.rig_function(bp, "PortraitRig")
    rig = me + ":PortraitRig"

    # ShowFigure(): the player's row, drawn again only for a new look code (the web's canvas.dataset.avatar)
    g, _ = pp.function(bp, "ShowFigure")
    code = local_value(g, "Code", pp.STRING, g.pure(save + ":GetLookCode", result="LookCode"))
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=code, B=g.get("FigureCode")))
    g.set("FigureCode", code)
    material(g, g.get("PlayerFigure"))
    some = g.pure("KismetMathLibrary:SelectString", A="-", B=code, bPickA=g.pure("KismetStringLibrary:IsEmpty", InString=code))
    portraits.draw(g, g.get("PlayerFigure"), some, rig, "Figure", Width=WIDTH / HEIGHT, Radius=RADIUS)

    # FillFace(Face, Look): no face without a look (an older launcher), "-" the silhouette
    image = pp.BP.get_object_reference_type(u.Image.static_class())
    g, p = pp.function(bp, "FillFace", [("Face", image), ("Look", pp.STRING)])
    has = g.pure("KismetMathLibrary:Not_PreBool", A=g.pure("KismetStringLibrary:IsEmpty", InString=p["Look"]))
    portraits.visibility(g, p["Face"], has)
    g.branch(has)
    material(g, p["Face"])
    portraits.draw(g, p["Face"], p["Look"], rig)

    # FillFaces(Looks): the top list's faces from the launcher's string table (BoardsBridge.cs ScoreLooks, TaskLooks)
    g, p = pp.function(bp, "FillFaces", [("Looks", pp.STRING)])
    codes = g.pure(boards_bridge.TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"), Key=p["Looks"])
    looks = local_value(g, "Codes", pp.array(pp.STRING), split(g, codes, "\n"))
    g.run("KismetArrayLibrary:Array_Resize", TargetArray=looks, Size=rows)
    for i in range(rows):
        g.run(me + ":FillFace", Face=g.get(f"BoardFace{i}"), Look=g.item(looks, i))
