"""#3409. Keep references to generated media equipment out of the versioned menu.

The generated picnic listener is installed after the media listener.
Use the same synchronous listener dispatch as doors, also while paused.
"""
import player_parts as pp
from furniture_interrupt import G, LISTENER, actor_job, cast_actor, side

CAT = pp.class_path("/Game/Lunden/Cats/BP_LundenIndoorCat")
MEDIA = "lunden:furniture-media"
PICNIC = "lunden:furniture-picnic"


def build(bp):
    me = bp.generated_class().get_path_name() + ":"
    g, p = pp.function(bp, "SetFurnitureMedia", [("Hidden", pp.BOOL)])
    for tag in (MEDIA, PICNIC):
        notify = side(g)
        listener, _, _ = notify.loop(notify.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag))
        receiver = cast_actor(notify, listener, LISTENER)
        notify.run(LISTENER + ":OnInteractableChanged", receiver, Id=tag, IsOpen=p["Hidden"], Source=listener)
    g.branch(p["Hidden"])

    # The Nest face and both sets of speaker picks live in independent levels.
    # Screens and keyboards are already attached to the imported furniture.
    for tag in ("lunden:nest", "nest-speaker:", "sonos-speaker:", "tv:caption", "tv:ambilight",
                "lunden:cabinet-washes", "lunden:cabinet-light", "lamp:lamp_spegelns-nattlampa_l0_x202_z112"):
        job = side(g)
        actor, _, _ = job.loop(job.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag))
        job.run(me + "DisableFurnitureActor", Thing=actor)

    # src/lights.js shown(): the floor lamps belong to furniture, the hall
    # night light above belongs to hallWall. Leave the fixed lights alone.
    # Hiding the actor also gates display pools without changing IsOn or Dusk.
    job = side(g)
    lamp, _, _ = job.loop(job.pure(G + "GetAllActorsWithTag", result="OutActors", Tag="kind:lamp"))
    tag = job.item(job.get("Tags", "/Script/Engine.Actor", lamp), 0)
    name = job.pure("KismetStringLibrary:Conv_NameToString", InName=tag)
    job.branch(job.pure("KismetStringLibrary:StartsWith", SourceString=name, InPrefix="lamp:furn_"))
    job.run(me + "DisableFurnitureActor", Thing=lamp)

    job, cat = actor_job(g, CAT)
    job.run(CAT + ":PutBack", cat)
    job.branch(job.get("Visible", CAT, cat))
    for field in ("Released", "Leaving"):
        job.branch(job.op("Not_PreBool", A=job.get(field, CAT, cat)))
    job.run(CAT + ":HideCat", cat)
