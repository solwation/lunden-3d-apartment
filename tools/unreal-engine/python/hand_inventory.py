"""Five-place inventory and HUD for BPC_LundenHand (#2614)."""
import hashlib
from pathlib import Path

import unreal as u

import cue_hand
import pad_input
import player_parts as pp
import waste_hand
import squirrel_nut_hand

SLOTS = 5
LEVEL = "L_Lunden"
INTERACTION_LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
EXTRA_LEVELS = []  # other streamed levels that hold carry items (#2697: the river fishing's kept catches); build_hand.py fills it
MAP = "/Script/Engine.BlueprintMapLibrary:"
UMG = "/Script/UMG."
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
WIDGET = "/Game/Lunden/Player/WBP_LundenInventory"
ICON_DIR = "/Game/Lunden/Player/InventoryIcons"
ICON_SOURCE = Path(__file__).resolve().parents[1] / "inventory-icons"
ICON_TAG = "Lunden.IconSource"
FALLBACK_ICON = "✋"
# The icons of the carry items whose rows are made here in Python (src/inventoryhud.js: isCup, Milk, isFish, friedEgg, …).
# Rows from the export or a contract bring the web's icon themselves.
WEB_ICONS = {"cup": "☕", "milk": "🥛", "fishFinger": "🍤", "friedEgg": "🍳", "sausage": "🌭", "hotdogBun": "🌭", "chickenPiece": "🍗",
             "billys": "🍕", "gorbys": "🥟", "cone": "🍦", "fries": "🍟", "popcorn": "🍿"}
PAD_USE = "RT"  # #2827: the pad's left mouse button (pad_input.PAD), named in the flashlight hint
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
STRING = pp.BP.get_basic_type_by_name("string")
TEXTURE = pp.BP.get_object_reference_type(u.Texture2D.static_class())
SAVE_REF = pp.BP.get_object_reference_type(u.load_class(None, SAVE))
FUNCTIONS = ("IsFurnitureMasked", "SetCarryHidden", "HideHeld", "ShowActive", "WriteInventory", "RememberHome", "FindSavedSlot",
             "RestoreHome", "SelectSlot", "CycleSlot", "TryTake", "UpdateInventoryHud")


SHEET_BUSY = "Lägg ned det du håller först"  # main.js pickSlot, a held thing that cannot be carried

def store(g, array, index, item, grow=False):
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get(array), Index=index, Item=item, bSizeToFit=grow)


def item_tag(g, item):
    return g.pure("KismetStringLibrary:Conv_StringToName",
                  InString=g.pure("KismetStringLibrary:Concat_StrStr", A="carry:",
                                  B=g.pure("KismetStringLibrary:Conv_NameToString", InName=item)))


def placement_key(g, item):
    return g.pure("KismetStringLibrary:Concat_StrStr", A=LEVEL + ":",
                  B=g.pure("KismetStringLibrary:Conv_NameToString", InName=item))


def slot_taken(g, index, actor, box, slot):
    store(g, "SlotItems", slot, index)
    # Actor references can only be initialized on the live component, so the arrays start empty.
    store(g, "SlotActors", slot, actor, grow=True)
    store(g, "SlotBoxes", slot, box, grow=True)


def masked(g, thing):
    return g.pure(pp.class_path(pp.HAND) + ":IsFurnitureMasked", result="Masked", Thing=thing)


def hide_released(g, me):
    # A pocket may be selected while furniture is off (main.js pickSlot).
    # If put down, the object is part of the hidden world again.
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    h = g.fork(pp.out(seq, "then_0"), g.y + 400)
    h.branch(masked(h, h.get("HeldActor")))
    h.run(me + ":SetCarryHidden", Thing=h.get("HeldActor"), GrabBox=h.get("HeldBox"), Hidden=False)
    h.run("Actor:SetActorEnableCollision", h.get("HeldBox"), bNewActorEnableCollision=False)


def visibility_function(bp):
    # #3409: same first root tag that HideFurniture uses. Only in preview
    # and only for the local flat, never e.g. a held catch from the river.
    g, p = pp.function(bp, "IsFurnitureMasked", [("Thing", ACTOR)], [("Masked", pp.BOOL)], pure=True)
    # Generated props have subsystem tags first. Match the exact actors
    # discovered by their carry boxes rather than masking every controller.
    extra = g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("FurnitureExtras"), ItemToFind=p["Thing"])
    g.fork(g.branch(g.op("Not_PreBool", A=extra)), 1100).ret(Masked=True)
    for n, names in enumerate((g.get("FurnitureMask"), g.get("Tags", "/Script/Engine.Actor", p["Thing"]))):
        empty = g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=names), B=0))
        g.fork(empty, 400 * (n + 1)).ret(Masked=False)
    g.ret(Masked=g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("FurnitureMask"), ItemToFind=g.item(names, 0)))

    # Interchange imports some loose items as a root actor with separate mesh actors.
    g, p = pp.function(bp, "SetCarryHidden", [("Thing", ACTOR), ("GrabBox", ACTOR), ("Hidden", pp.BOOL)])
    # While the menu masks the world, keep the latest visibility requested
    # by the room or pocket for each box. The original snapshot is stale then.
    thing, box = p["Thing"], p["GrabBox"]
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    h = g.fork(pp.out(seq, "then_0"), 700)
    h.branch(masked(h, thing))
    h.run("KismetArrayLibrary:Array_AddUnique", TargetArray=h.get("FurnitureUpdates"), NewItem=box)
    visible = h.branch(p["Hidden"])
    h.run("KismetArrayLibrary:Array_AddUnique", TargetArray=h.get("FurnitureInvisible"), NewItem=box)
    v = h.fork(visible, 1100)
    v.run("KismetArrayLibrary:Array_RemoveItem", TargetArray=v.get("FurnitureInvisible"), Item=box)
    equipped = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0),
                    B=g.op("EqualEqual_ObjectObject", A=thing, B=g.get("HeldActor")))
    hidden = g.op("BooleanOR", A=p["Hidden"], B=g.op("BooleanAND", A=masked(g, thing), B=g.op("Not_PreBool", A=equipped)))
    g.run("Actor:SetActorHiddenInGame", target=p["Thing"], bNewHidden=hidden)
    attachments = g.pure("Actor:GetAttachedActors", target=p["Thing"], result="OutActors",
                         bResetArray=True, bRecursivelyIncludeAttachedActors=True)
    part, _, _ = g.loop(attachments)
    g.branch(g.op("NotEqual_ObjectObject", A=part, B=p["GrabBox"]))
    g.run("Actor:SetActorHiddenInGame", target=part, bNewHidden=hidden)


def build(bp, me, camera):
    g, _ = pp.function(bp, "HideHeld")
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0))
    g.run(me + ":SetCarryHidden", Thing=g.get("HeldActor"), GrabBox=g.get("HeldBox"), Hidden=True)
    g.run("Actor:K2_DetachFromActor", target=g.get("HeldActor"), LocationRule="KeepWorld",
          RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.set("Held", -1)

    g, _ = pp.function(bp, "ShowActive")
    g.set("InventoryDirty", True)
    active = g.get("ActiveSlot")
    item = g.item(g.get("SlotItems"), active)
    g.branch(g.op("GreaterEqual_IntInt", A=item, B=0))
    g.run(me + ":Take", Index=item, Thing=g.item(g.get("SlotActors"), active), Box=g.item(g.get("SlotBoxes"), active))

    g, p = pp.function(bp, "WriteInventory", [("Save", SAVE_REF)])
    saved = p["Save"]
    g.set("ActiveInventorySlot", g.get("ActiveSlot"), SAVE, saved)
    slot_map = g.get("InventorySlots", SAVE, saved)
    g.run(MAP + "Map_Clear", TargetMap=slot_map)
    item, slot, complete = g.loop(g.get("SlotItems"))
    g.branch(g.op("GreaterEqual_IntInt", A=item, B=0))
    g.run(MAP + "Map_Add", TargetMap=slot_map, Key=slot, Value=g.item(g.get("ItemTags"), item))
    finish = g.fork(complete, 700)
    hands = finish.get("HandItems", SAVE, saved)
    empty = finish.branch(finish.op("GreaterEqual_IntInt", A=finish.get("Held"), B=0))
    finish.run(MAP + "Map_Add", TargetMap=hands, Key=LEVEL, Value=finish.item(finish.get("ItemTags"), finish.get("Held")))
    finish.fork(empty, 1000).run(MAP + "Map_Remove", TargetMap=hands, Key=LEVEL)

    g, p = pp.function(bp, "RememberHome", [("Placed", pp.BOOL), ("Index", pp.INT), ("Thing", ACTOR),
                                            ("Returned", pp.BOOL)])
    profile = g.get("HomeProfile")
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=profile, B=""))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=profile))
    g.run(me + ":WriteInventory", Save=saved)
    inventory_only = g.branch(p["Placed"])
    poses = g.get("HomeTransforms", SAVE, saved)
    key = placement_key(g, g.item(g.get("ItemTags"), p["Index"]))
    moved = g.branch(p["Returned"])
    g.run(MAP + "Map_Remove", TargetMap=poses, Key=key)
    store_file = g.named("Utilities|FlowControl|Sequence")
    g.step(store_file, exec_out="then_0")
    g.run(LIBRARY + ":WriteSave", Save=saved)
    place = g.fork(moved, 1250)
    place.run(MAP + "Map_Add", TargetMap=poses, Key=key, Value=place.pure("Actor:GetTransform", target=p["Thing"]))
    pp.link(place.exec, pp.inp(store_file, "execute"))
    pp.link(inventory_only, pp.inp(store_file, "execute"))

    g, p = pp.function(bp, "FindSavedSlot", [("Save", SAVE_REF), ("Item", pp.NAME)], [("Slot", pp.INT)])
    slot, done = g.count(0, SLOTS - 1)
    saved_item = g.node_of(MAP + "Map_Find", TargetMap=g.get("InventorySlots", SAVE, p["Save"]), Key=slot)
    g.branch(pp.out(saved_item, "ReturnValue"))
    g.branch(g.op("EqualEqual_NameName", A=pp.out(saved_item, "Value"), B=p["Item"]))
    g.ret(Slot=slot)
    g.fork(done, 600).ret(Slot=-1)

    restore(bp, me, camera)

    g, p = pp.function(bp, "SelectSlot", [("Slot", pp.INT)], [("Selected", pp.BOOL)])
    slot = p["Slot"]
    invalid = g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=slot, B=0),
                            B=g.op("Less_IntInt", A=slot, B=SLOTS)))
    same = g.branch(g.op("NotEqual_IntInt", A=slot, B=g.get("ActiveSlot")))
    blocked = g.branch(can_stow(g, me))
    g.run(me + ":HideHeld")
    g.set("ActiveSlot", slot)
    g.run(me + ":ShowActive")
    g.run(me + ":RememberHome", Placed=False, Index=-1, Returned=False)
    g.ret(Selected=True)
    for pin in invalid, same:
        g.fork(pin, 1000).ret(Selected=False)
    b = g.fork(blocked, 1400)  # #2340: main.js pickSlot's badge for the drawing in the hand
    other = b.branch(b.get("SheetHeld"))
    b.run(me + ":Say", Text=SHEET_BUSY)
    b.ret(Selected=False)
    b.fork(other, 1600).ret(Selected=False)

    g, p = pp.function(bp, "CycleSlot", [("Direction", pp.INT)], [("Selected", pp.BOOL)])
    # #2340: with the drawing in the hand the wheel does nothing (holdable.js cycleSlot, no badge)
    drawn = g.branch(g.op("Not_PreBool", A=g.get("SheetHeld")))
    g.fork(drawn, 1500).ret(Selected=False)
    offset, done = g.count(1, SLOTS - 1)
    delta = g.op("Multiply_IntInt", A=p["Direction"], B=offset)
    candidate = g.op("Add_IntInt", A=g.get("ActiveSlot"), B=g.op("Add_IntInt", A=delta, B=SLOTS))
    slot = g.op("Percent_IntInt", A=candidate, B=SLOTS)
    g.branch(g.op("GreaterEqual_IntInt", A=g.item(g.get("SlotItems"), slot), B=0))
    g.ret(Selected=g.pure(me + ":SelectSlot", result="Selected", Slot=slot))
    g.fork(done, 1200).ret(Selected=False)

    # With a real carry box in the ray, use it before considering surfaces. A full hand may pocket its
    # current item when there is another place. The remote still occupies the hand until put down.
    g, _ = pp.function(bp, "TryTake", [], [("Targeted", pp.BOOL)])
    miss = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("HitActor")))
    thing = g.pure("Actor:GetAttachParentActor", target=g.get("HitActor"))
    orphan = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=thing))
    # Also reject an E trace cached just before furniture was hidden.
    g.fork(g.branch(g.op("Not_PreBool", A=masked(g, thing))), 1950).ret(Targeted=False)
    item, index, not_carry = g.loop(g.get("ItemTags"))
    g.branch(g.pure("Actor:ActorHasTag", target=g.get("HitActor"), Tag=item_tag(g, item)))
    # #3285: a needsOpen thing (hand_stores.py) in its riding slot is out of reach while that slot's front is shut
    place = g.item(g.get("ItemPlaces"), index)
    shut = g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=g.op("BooleanAND", A=g.item(g.get("ItemNeedsOpen"), index),
                                                                     B=g.op("GreaterEqual_IntInt", A=place, B=0)),
                                                B=g.op("Not_PreBool", A=g.pure(me + ":FrontOpen", result="Open", Slot=g.op("Max", A=place, B=0))))))
    pocket_block = g.branch(can_stow(g, me))
    active = g.get("ActiveSlot")
    free = g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("SlotItems"), ItemToFind=-1)
    use_active = g.op("Less_IntInt", A=g.get("Held"), B=0)
    candidate = g.op("SelectInt", A=active, B=free, bPickA=use_active)
    g.set("TakeSlot", candidate)  # cache before HideHeld changes the hand
    full = g.branch(g.op("GreaterEqual_IntInt", A=g.get("TakeSlot"), B=0))
    g.run(me + ":HideHeld")
    g.set("ActiveSlot", g.get("TakeSlot"))
    slot_taken(g, index, thing, g.get("HitActor"), g.get("TakeSlot"))
    g.run(me + ":ShowActive")
    g.run(me + ":RememberHome", Placed=False, Index=-1, Returned=False)
    g.ret(Targeted=True)
    for pin in miss, orphan, not_carry, shut:
        g.fork(pin, 1000).ret(Targeted=False)
    g.fork(full, 1800).ret(Targeted=True)
    # #3000: the web's blocked holdable while the cue is held ("Lägg ifrån dig det du håller först", on the badge line)
    b = g.fork(pocket_block, 2000)
    cue = b.branch(b.op("BooleanOR", A=b.get("CueHeld"), B=b.get("SheetHeld")))
    b.run(me + ":Say", Text=cue_hand.REFUSAL)
    b.ret(Targeted=True)
    b.fork(cue, 2200).ret(Targeted=True)


def can_stow(g, me=None):
    empty = g.op("Less_IntInt", A=g.get("Held"), B=0)
    # Index 0 is only used for the non-short-circuit array read when the hand is empty.
    item = g.op("Max", A=g.get("Held"), B=0)
    # #3000: a billiard cue in the hand (CueHeld, cue_hand.py) is not pocketable: nothing else is taken or selected
    ok = g.op("BooleanAND", A=g.op("BooleanOR", A=empty, B=g.item(g.get("Pocketable"), item)),
              B=g.op("Not_PreBool", A=g.op("BooleanOR", A=g.get("CueHeld"), B=g.get("SheetHeld"))))  # #2340: nor the drawing
    if me and waste_hand.present():
        # #2898: a pending or held shared waste bag reserves the hand against slot switches and local takes
        ok = g.op("BooleanAND", A=ok, B=g.op("Not_PreBool", A=g.pure(me + ":IsSharedWasteBusy", result="Busy")))
    if me and squirrel_nut_hand.present():
        # #2947: a pending or held shared squirrel nut reserves the hand against slot switches and local takes
        ok = g.op("BooleanAND", A=ok, B=g.op("Not_PreBool", A=g.pure(me + ":IsSharedNutBusy", result="Busy")))
    return ok


def restore(bp, me, camera):
    g, _ = pp.function(bp, "RestoreHome")
    g.branch(g.op("Not_PreBool", A=g.get("HomeReady")))
    owner = g.pure("ActorComponent:GetOwner")
    g.branch(g.op("EqualEqual_ObjectObject", A=owner,
                  B=g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=camera(g)))
    other = g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=LEVEL,
                           B=g.pure("GameplayStatics:GetCurrentLevelName", bRemovePrefixString=True)))
    off_map = g.fork(other, 1700)
    off_map.set("HomeReady", True)
    off_map.run("KismetSystemLibrary:K2_ClearTimer", FunctionName="RestoreHome")

    streaming = g.pure("GameplayStatics:GetStreamingLevel", PackageName=INTERACTION_LEVEL)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=streaming))
    g.branch(g.pure("LevelStreaming:IsLevelVisible", target=streaming))
    for level in EXTRA_LEVELS:
        other = g.pure("GameplayStatics:GetStreamingLevel", PackageName=level)
        g.branch(g.pure("KismetSystemLibrary:IsValid", Object=other))
        g.branch(g.pure("LevelStreaming:IsLevelVisible", target=other))
    g.run(me + ":CacheStores")  # #2814 (hand_stores.py): while every store front stands at its level-start state
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("HomeProfile", g.get("PlayerId", SAVE, saved))
    g.set("ActiveSlot", g.op("Clamp", Value=g.get("ActiveInventorySlot", SAVE, saved), Min=0, Max=SLOTS - 1))
    item, index, done = g.loop(g.get("ItemTags"))
    slot = g.pure(me + ":FindSavedSlot", result="Slot", Save=saved, Item=item)
    carried = g.op("GreaterEqual_IntInt", A=slot, B=0)
    pose = g.node_of(MAP + "Map_Find", TargetMap=g.get("HomeTransforms", SAVE, saved), Key=placement_key(g, item))
    g.branch(g.op("BooleanOR", A=pp.out(pose, "ReturnValue"), B=carried))
    boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=item_tag(g, item))
    box, _, _ = g.loop(boxes)
    thing = g.pure("Actor:GetAttachParentActor", target=box)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=thing))
    g.run(me + ":CacheHome", Index=index, Thing=thing)
    no_pose = g.branch(pp.out(pose, "ReturnValue"))
    unpack = g.node_of("KismetMathLibrary:BreakTransform", InTransform=pp.out(pose, "Value"))
    g.run("Actor:K2_SetActorLocationAndRotation", target=thing, NewLocation=pp.out(unpack, "Location"),
          NewRotation=pp.out(unpack, "Rotation"), bSweep=False, bTeleport=True)
    after_pose = g.named("Utilities|FlowControl|Sequence")
    g.step(after_pose, exec_out="then_0")
    pp.link(no_pose, pp.inp(after_pose, "execute"))
    g.branch(carried)
    slot_taken(g, index, thing, box, slot)
    g.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=False)
    g.run(me + ":SetCarryHidden", Thing=thing, GrabBox=box, Hidden=True)

    finish = g.fork(done, 2400)
    finish.run(me + ":SettleAll")  # #2814: the stored things outside the inventory take their slots
    finish.run(me + ":ShowActive")
    finish.set("HomeReady", True)
    finish.run("KismetSystemLibrary:K2_ClearTimer", FunctionName="RestoreHome")


def icon_files(items):
    icons = {FALLBACK_ICON: ICON_SOURCE / "270b.png"}
    for symbol in dict.fromkeys(i["icon"] for i in items):
        source = ICON_SOURCE / ("-".join(f"{ord(c):x}" for c in symbol) + ".png")
        if source.is_file():
            icons[symbol] = source
        else:
            u.log_warning(f"No native inventory icon for {symbol!r}; showing the hand icon")
    return icons


def icon_textures(files, check):
    assets = pp.ASSETS
    textures = {}
    for symbol, source in files.items():
        name = "T_Inventory_" + source.stem.replace("-", "_")
        path = f"{ICON_DIR}/{name}"
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        asset = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if asset and assets.get_metadata_tag(asset, ICON_TAG) == digest:
            textures[symbol] = asset
            continue
        if check:
            raise RuntimeError("Missing or stale inventory texture: " + path)
        task = u.AssetImportTask()
        task.filename = str(source)
        task.destination_path = ICON_DIR
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = False
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        asset = assets.load_asset(path)
        if not isinstance(asset, u.Texture2D):
            raise RuntimeError("Inventory PNG did not import as a texture: " + path)
        asset.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        asset.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        assets.set_metadata_tag(asset, ICON_TAG, digest)
        if not assets.save_loaded_asset(asset, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + path)
        textures[symbol] = asset
    return textures


def widget(keys, flashlight_action):
    assets = pp.ASSETS
    fresh = not assets.does_asset_exist(WIDGET)
    folder, name = WIDGET.rsplit("/", 1)
    wbp = (u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.WidgetBlueprint, u.WidgetBlueprintFactory())
           if fresh else assets.load_asset(WIDGET))
    if not wbp:
        raise RuntimeError("Could not load or create " + WIDGET)

    def add(cls, name, parent, x, y, width, height):
        piece = u.EditorUtilityLibrary.add_source_widget(wbp, cls, name, parent)
        if not piece:
            raise RuntimeError("Could not add " + name)
        panel = piece.get_editor_property("slot")
        if parent == "Inventory":
            panel.set_anchors(u.Anchors(minimum=u.Vector2D(0.5, 1), maximum=u.Vector2D(0.5, 1)))
        panel.set_position(u.Vector2D(x, y))
        panel.set_size(u.Vector2D(width, height))
        return piece

    def background(name, parent, x, y, size, color, radius):
        piece = add(u.Image, name, parent, x, y, size, size)
        brush = piece.get_editor_property("brush")
        brush.set_editor_property("draw_as", u.SlateBrushDrawType.ROUNDED_BOX)
        outline = brush.get_editor_property("outline_settings")
        outline.set_editor_property("rounding_type", u.SlateBrushRoundingType.FIXED_RADIUS)
        outline.set_editor_property("corner_radii", u.Vector4(radius, radius, radius, radius))
        brush.set_editor_property("outline_settings", outline)
        piece.set_editor_property("brush", brush)
        piece.set_color_and_opacity(u.LinearColor(*color))

    def text(name, parent, word, size, x, y, width, height):
        piece = add(u.TextBlock, name, parent, x, y, width, height)
        piece.set_text(u.Text(word))
        font = piece.get_editor_property("font")
        font.set_editor_property("size", size)
        piece.set_editor_property("font", font)
        piece.set_editor_property("color_and_opacity", u.SlateColor(u.LinearColor(0.025, 0.095, 0.13, 1.0)))
        return piece

    if fresh:
        root = u.EditorUtilityLibrary.add_source_widget(wbp, u.CanvasPanel, "Inventory", "")
        root.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
        for i, key in enumerate(keys):
            name = f"Slot{i}"
            add(u.CanvasPanel, name, "Inventory", 58 * i - 142, -66, 52, 52)
            background(f"Active{i}", name, 0, 0, 52, (0.006, 0.153, 0.283, 1.0), 10)
            background(f"Panel{i}", name, 2, 2, 48, (1.0, 1.0, 1.0, 0.92), 8)
            text(f"Key{i}", name, key, 9, 5, 2, 40, 13)
            add(u.Image, f"Icon{i}", name, 13, 15, 26, 26)
    else:
        for i, key in enumerate(keys):
            label = u.EditorUtilityLibrary.find_source_widget_by_name(wbp, f"Key{i}")
            label.set_text(u.Text(key))
        if pp.BP.find_graph(wbp, "UpdateRow"):
            pp.BP.remove_function_graph(wbp, "UpdateRow")

    widgets = u.EditorUtilityLibrary
    hint = widgets.find_source_widget_by_name(wbp, "FlashlightHint")
    if not hint:
        # TextBlock itself is not a generated widget member in this editor. Use the same
        # widget tree as football_ui.py and drive visibility on the reflected wrapper.
        hint = add(u.InvalidationBox, "FlashlightHint", "Inventory", -142, -96, 284, 23)
        hint.set_editor_property("can_cache", False)
        label = widgets.add_source_widget(wbp, u.TextBlock, "FlashlightHintText", "FlashlightHint")
        if not label:
            raise RuntimeError("Could not add the inventory flashlight label")
        font = label.get_editor_property("font")
        font.set_editor_property("size", 13)
        label.set_editor_property("font", font)
        label.set_editor_property("justification", u.TextJustify.CENTER)
        label.set_color_and_opacity(u.SlateColor(u.LinearColor(1.0, 1.0, 1.0, 1.0)))
        label.set_shadow_color_and_opacity(u.LinearColor(0, 0, 0, 1.0))
        label.set_shadow_offset(u.Vector2D(1, 1))
    else:
        label = widgets.find_source_widget_by_name(wbp, "FlashlightHintText")
    label.set_text(u.Text(f"Vänsterklick · {flashlight_action}"))
    hint.set_visibility(u.SlateVisibility.COLLAPSED)
    # #2827: the same hint naming RT, shown instead while the pad was used last (#2816's Lunden.Pad)
    pad_hint = widgets.find_source_widget_by_name(wbp, "FlashlightPadHint")
    if not pad_hint:
        pad_hint = add(u.InvalidationBox, "FlashlightPadHint", "Inventory", -142, -96, 284, 23)
        pad_hint.set_editor_property("can_cache", False)
        pad_label = widgets.add_source_widget(wbp, u.TextBlock, "FlashlightPadHintText", "FlashlightPadHint")
        if not pad_label:
            raise RuntimeError("Could not add the inventory flashlight pad label")
        pad_label.set_editor_property("font", label.get_editor_property("font"))
        pad_label.set_editor_property("justification", u.TextJustify.CENTER)
        pad_label.set_color_and_opacity(u.SlateColor(u.LinearColor(1.0, 1.0, 1.0, 1.0)))
        pad_label.set_shadow_color_and_opacity(u.LinearColor(0, 0, 0, 1.0))
        pad_label.set_shadow_offset(u.Vector2D(1, 1))
    else:
        pad_label = widgets.find_source_widget_by_name(wbp, "FlashlightPadHintText")
    pad_label.set_text(u.Text(f"{PAD_USE} · {flashlight_action}"))
    pad_hint.set_visibility(u.SlateVisibility.COLLAPSED)

    g, p = pp.function(wbp, "UpdateRow", [("Active", pp.INT), ("Visible", pp.BOOL), ("Flashlight", pp.BOOL), ("Pad", pp.BOOL),
                                         *((f"Item{i}", TEXTURE) for i in range(SLOTS))])
    hidden = g.branch(p["Visible"])
    g.run(UMG + "Widget:SetVisibility", InVisibility="HitTestInvisible")
    no_lamp = g.branch(p["Flashlight"])
    keyboard = g.branch(p["Pad"])
    g.run(UMG + "Widget:SetVisibility", target=g.get("FlashlightPadHint"), InVisibility="HitTestInvisible")
    g.run(UMG + "Widget:SetVisibility", target=g.get("FlashlightHint"), InVisibility="Collapsed")
    after_hint = g.named("Utilities|FlowControl|Sequence")
    g.step(after_hint, exec_out="then_0")
    for row, (chain, shown) in enumerate(((keyboard, "HitTestInvisible"), (no_lamp, "Collapsed"))):
        other = g.fork(chain, 1100 + 200 * row)
        other.run(UMG + "Widget:SetVisibility", target=other.get("FlashlightHint"), InVisibility=shown)
        other.run(UMG + "Widget:SetVisibility", target=other.get("FlashlightPadHint"), InVisibility="Collapsed")
        pp.link(other.exec, pp.inp(after_hint, "execute"))
    for slot in range(SLOTS):
        active = g.op("EqualEqual_IntInt", A=p["Active"], B=slot)
        icon = p[f"Item{slot}"]
        occupied = g.pure("KismetSystemLibrary:IsValid", Object=icon)
        visible = g.branch(active)
        g.run(UMG + "Widget:SetVisibility", target=g.get(f"Active{slot}"), InVisibility="HitTestInvisible")
        after = g.named("Utilities|FlowControl|Sequence")
        g.step(after, exec_out="then_0")
        invisible = g.fork(visible, 1400 + 300 * slot)
        invisible.run(UMG + "Widget:SetVisibility", target=g.get(f"Active{slot}"), InVisibility="Hidden")
        pp.link(invisible.exec, pp.inp(after, "execute"))
        g.run(UMG + "Widget:SetRenderOpacity", target=g.get(f"Panel{slot}"),
              InOpacity=g.op("SelectFloat", A=1.0, B=0.4, bPickA=occupied))
        picture = g.get(f"Icon{slot}")
        g.run(UMG + "Widget:SetRenderOpacity", target=picture,
              InOpacity=g.op("SelectFloat", A=1.0, B=0.0, bPickA=occupied))
        g.run(UMG + "Image:SetBrushFromTexture", target=picture, Texture=icon, bMatchSize=False)
    g.fork(hidden, 800).run(UMG + "Widget:SetVisibility", InVisibility="Collapsed")
    pp.compiled(wbp)
    return wbp


def widget_functions(bp, me, widget_class):
    g, _ = pp.function(bp, "UpdateInventoryHud")
    g.branch(g.get("HomeReady"))
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=g.get("HomeProfile"), B=""))
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    widget_ready = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("InventoryHud")))
    after = g.named("Utilities|FlowControl|Sequence")
    g.step(after, exec_out="then_0")
    create = g.fork(widget_ready, 700)
    node = create.named("UserInterface|CreateWidget")
    create.step(node)
    pp.feed(node, "Class", widget_class)
    pp.feed(node, "OwningPlayer", pc)
    hud = create.cast(pp.out(node, "ReturnValue"), ("CastToUserWidget",), u.UserWidget.static_class(),
                      u.load_class(None, widget_class))
    create.set("InventoryHud", hud)
    create.run(UMG + "UserWidget:AddToViewport", target=create.get("InventoryHud"), ZOrder=1)
    pp.link(create.exec, pp.inp(after, "execute"))
    # #2827: switching between the pad and the mouse redraws the row, so the lamp's hint names RT or the click
    pad = g.pure(me + ":" + pad_input.FUNCTION, result="Pad")
    g.set("InventoryDirty", g.op("BooleanOR", A=g.get("InventoryDirty"),
                                 B=g.op("NotEqual_BoolBool", A=pad, B=g.get("HintPad"))))
    g.set("HintPad", pad)
    g.branch(g.get("InventoryDirty"))
    g.set("InventoryDirty", False)
    filled = g.pure("KismetArrayLibrary:Array_Identical", ArrayA=g.get("SlotItems"), ArrayB=g.get("EmptySlots"))
    values = {}
    for slot in range(SLOTS):
        element = g.item(g.get("SlotItems"), slot)
        # Texture 0 is null; inventory item 0 starts at texture 1.
        values[f"Item{slot}"] = g.item(g.get("ItemIconTextures"), g.op("Add_IntInt", A=element, B=1))
    g.run(widget_class + ":UpdateRow", target=g.get("InventoryHud"), Active=g.get("ActiveSlot"),
          Visible=g.op("Not_PreBool", A=filled), Flashlight=g.pure(me + ":IsFlashlightHeld", result="Active"),
          Pad=g.get("HintPad"), **values)


def tick(ev, me, keys):
    ev.branch(ev.get("HomeReady"))
    ev.branch(ev.pure("KismetStringLibrary:NotEqual_StrStr", A=ev.get("HomeProfile"), B=""))
    pc = ev.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    ev.branch(ev.pure("KismetSystemLibrary:IsValid", Object=pc))
    switch = ev.named("Utilities|FlowControl|Sequence")
    ev.step(switch, exec_out=None)
    # The builtin Sequence starts with two pins. Build a chain for one key per branch.
    for slot, key in enumerate(keys):
        rail = ev.fork(pp.out(switch, "then_0"), 500 + slot * 450)
        rail.branch(rail.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=key))
        rail.run(me + ":SelectSlot", Slot=slot)
        next_key = ev.fork(pp.out(switch, "then_1"), ev.y)
        switch = next_key.named("Utilities|FlowControl|Sequence")
        next_key.step(switch, exec_out=None)
    for pin, key, direction in (("then_0", "MouseScrollUp", -1), ("then_1", "MouseScrollDown", 1)):
        rail = ev.fork(pp.out(switch, pin), 3000 + 400 * direction)
        rail.branch(rail.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=key))
        rail.run(me + ":CycleSlot", Direction=direction)
