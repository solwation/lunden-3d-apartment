"""#3452. Run inside the isolated loft PIE after both loft variants have been applied."""
import time

import unreal as u


def check_bedding(world, hub, bunk_a, bunk_b, save):
    pawn = u.GameplayStatics.get_player_character(world, 0)
    components = {c.get_class().get_name(): c for c in pawn.get_components_by_class(u.ActorComponent)}
    care = components["BPC_LundenBedCare_C"]
    rest = components["BPC_LundenRest_C"]
    get = care.get_editor_property
    ids = list(get("UnitIds"))

    def check(ok, reason):
        if not ok:
            raise RuntimeError("Loft bedding: " + reason)

    def shown(bunk, rumpled):
        for part, hidden in (("LoftDuvet", rumpled), ("LoftRumpled", not rumpled)):
            actor = bunk.get_editor_property(part)
            check(actor and actor.get_editor_property("hidden") == hidden, part + " visibility")

    check(get("Ready"), "profile missing")
    result = {}
    for bunk in (bunk_a, bunk_b):
        prop = bunk.get_editor_property
        ident = str(prop("FurnitureId")) + ":loft:0"
        top = prop("LoftUpperSpot")
        unit = ids.index(ident)
        check(get("SpotUnit")[top] == unit, "wrong care unit " + ident)
        eye = rest.get_editor_property("SpotEye")[top]
        aim = rest.get_editor_property("SpotAim")
        check((eye - aim[top]).length() < .1, "wrong aim")
        for index in prop("SeatIndex"):
            if index != top:
                check(get("SpotUnit")[index] == -1 and aim[index].z > 90000, "inactive bunk still available")
        result[ident] = [top, unit, eye.x, eye.y, eye.z]
        shown(bunk, False)

    first, second = result
    top, unit = result[first][:2]
    made = get("Made")
    care.call_method("Rumple", (unit,))
    check(first in care.call_method("WireIds"), "loft id not shared")
    shown(bunk_a, True)
    shown(bunk_b, False)
    yield from save("rumpled")
    check(care.call_method("TryMake", (top,)), "could not start making the loft bed")
    until = time.monotonic() + 15
    while get("Made") == made and time.monotonic() < until:
        yield
    check(get("Made") == made + 1 and first not in get("Rumpled"), "did not finish")
    shown(bunk_a, False)
    yield from save("made")
    # Exercise the inbound path too and leave both beds made for the next step.
    lower = str(bunk_a.get_editor_property("FurnitureId")) + ":bed:0"
    check(lower in get("Rumpled"), "lost original bedding")
    for values in ([second], []):
        care.call_method("LoadShared", (["bed", "welcomes", "rev", "1", lower, *values],))
        shown(bunk_a, False)
        shown(bunk_b, bool(values))
    return result
