"""One local bestiary slot per player in the ordinary SaveGames directory."""
import unreal as u

import player_parts as pp

SAVE_LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave") + ":"
GAME = "GameplayStatics:"
GUIDS = "KismetGuidLibrary:"
PREFIX = "LundenBestiary-"
RENDER = "KismetRenderingLibrary:"
BYTES = pp.array(pp.BP.get_basic_type_by_name("byte"))


def canonical_profile(g, profile):
    parser = g.node_of(GUIDS + "Parse_StringToGuid", GuidString=profile)
    guid = pp.out(parser, "OutGuid")
    valid = g.op("BooleanAND", A=pp.out(parser, "Success"), B=g.pure(GUIDS + "IsValid_Guid", InGuid=guid))
    return g.pure(GUIDS + "Conv_GuidToString", InGuid=guid), valid


def active_profile(g):
    player = pp.out(g.node_of(SAVE_LIBRARY + "GetPlayerId"), "PlayerId")
    return canonical_profile(g, player)


def slot(g, profile):
    return g.pure("KismetStringLibrary:Concat_StrStr", A=PREFIX, B=profile)


def load(g, profile, save_class):
    loaded = g.pure(GAME + "LoadGameFromSlot", SlotName=slot(g, profile), UserIndex=0)
    return g.cast(loaded, ["CastToSaveGame"], u.SaveGame.static_class(), save_class)


def write(g, profile, save_class, entry_id, image=None):
    fresh = g.pure(GAME + "CreateSaveGameObject", SaveGameClass=save_class.get_path_name())
    saved = g.cast(fresh, ["CastToSaveGame"], u.SaveGame.static_class(), save_class)
    g.set("SeenEntry", entry_id, save_class.get_path_name(), saved)
    if image is not None:
        g.set("PhotoBytes", image, save_class.get_path_name(), saved)
    return g.pure(GAME + "SaveGameToSlot", SaveGameObject=saved, SlotName=slot(g, profile), UserIndex=0)


def build_remove(bp):
    g, p = pp.function(bp, "RemoveBestiary", [("Id", pp.STRING)], [("Done", pp.BOOL)])
    profile, valid = canonical_profile(g, p["Id"])
    # A legacy registry entry without a GUID has no bestiary. RemovePlayer can still remove the entry.
    g.fork(g.branch(valid), 500).ret(Done=True)
    name = slot(g, profile)
    present = g.pure(GAME + "DoesSaveGameExist", SlotName=name, UserIndex=0)
    g.fork(g.branch(present), 700).ret(Done=True)
    g.ret(Done=g.pure(GAME + "DeleteGameInSlot", SlotName=name, UserIndex=0))
