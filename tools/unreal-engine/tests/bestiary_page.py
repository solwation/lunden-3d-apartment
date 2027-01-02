"""What Djurpärmen shows (WBP_LundenBestiary, bestiary_ui.py), for the tests that open it: a tile's state, the counts and a card's "Dina möten"."""
import unreal as u

VISIBLE = u.SlateVisibility.VISIBLE
STATES = {"Found": "Hittad", "Seen": "Sedd", "Unseen": "Oupptäckt"}


def shown(panel, name):
    return panel.get_editor_property(name).get_visibility() == VISIBLE


def words(panel, box):
    return str(panel.get_editor_property(box).get_content().get_text())


def tile(panel, n):
    """"Hittad", "Sedd" or "Oupptäckt", and that the tile's name, paper and frame agree with it."""
    states = [text for key, text in STATES.items() if shown(panel, f"Card{key}Box{n}")]
    if len(states) != 1:
        raise AssertionError(f"Tile {n} says {states}")
    known = states[0] != "Oupptäckt"
    parts = {name: shown(panel, name + str(n)) for name in ("CardNameBox", "CardUnknownBox", "CardCover", "CardRing")}
    if parts != {"CardNameBox": known, "CardUnknownBox": not known, "CardCover": not known, "CardRing": states[0] == "Hittad"}:
        raise AssertionError(f"Tile {n} is {states[0]} but shows {parts}")
    return states[0]


def state(panel, cards):
    """{"seen": 17, "found": 4, "cards": {id: {"seen", "state"}}}; the counts as the page writes them ("17 / 64")."""
    rows = {card["id"]: tile(panel, n) for n, card in enumerate(cards)}
    counts = {}
    for key in ("Seen", "Found"):
        count, total = words(panel, key + "CountBox").split(" / ")
        if int(total) != len(cards):
            raise AssertionError(f"{key}: {count} / {total}, but there are {len(cards)} cards")
        counts[key.lower()] = int(count)
    return {**counts, "cards": {ident: {"seen": text != "Oupptäckt", "state": text} for ident, text in rows.items()}}


def meetings(panel, side=""):
    """"Dina möten" line by line: "Första mötet: 8 dec. 2026", "Hittad: 3", "Klappningar: 3"."""
    names, values = (words(panel, side + box).split("\n") for box in ("StatsBox", "StatsValueBox"))
    if len(names) != len(values):
        raise AssertionError(f"Dina möten has {names} but {values}")
    return "\n".join(f"{name}: {value}" for name, value in zip(names, values))
