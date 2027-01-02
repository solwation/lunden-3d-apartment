"""#3055: what WBP_LundenTasks' cards show (tasks_window.py tree / ShowCard<n>), read from a live window in PIE.

read(window) -> [{title, green, badge, fish, hint, goals: [{label, ticked, struck, faded}]}] for each card shown, top first.
green: the card's fill is the web's .task-card.done (#edf7ed); ticked: ☑ shown (☐ hidden); struck: the label has its strike
brush (.goal-done line-through); faded: the row is drawn at .goal-done's opacity.
"""
import unreal as u

SHOWN = (u.SlateVisibility.VISIBLE, u.SlateVisibility.SELF_HIT_TEST_INVISIBLE, u.SlateVisibility.HIT_TEST_INVISIBLE)
DONE_FILL = (0.846873, 0.930111, 0.846873)  # #edf7ed in linear (tasks_window.DONE_FILL through menu_look.css)


def _shown(widget):
    return widget is not None and widget.get_visibility() in SHOWN


def _text(holder):
    return str(holder.get_content().get_text())


def read(window):
    cards = []
    for c in range(16):
        try:
            holder = window.get_editor_property(f"Card{c}")
        except Exception:
            break
        if not _shown(holder):
            continue
        fill = holder.get_content().get_content()
        colour = fill.get_editor_property("brush_color")
        goals = []
        for j in range(16):
            try:
                row = window.get_editor_property(f"Goal{c}_{j}")
            except Exception:
                break
            if not _shown(row):
                continue
            label = window.get_editor_property(f"GoalText{c}_{j}").get_content()
            strike = label.get_editor_property("strike_brush").get_editor_property("resource_object")
            goals.append({"label": str(label.get_text()), "ticked": _shown(window.get_editor_property(f"GoalOn{c}_{j}"))
                          and not _shown(window.get_editor_property(f"GoalOff{c}_{j}")),
                          "struck": strike is not None, "faded": round(row.get_render_opacity(), 2) < 1})
        hint = window.get_editor_property(f"CardHint{c}")
        cards.append({"title": _text(window.get_editor_property(f"CardTitle{c}")),
                      "green": all(abs(a - b) < 0.01 for a, b in zip((colour.r, colour.g, colour.b), DONE_FILL)),
                      "badge": _shown(window.get_editor_property(f"CardBadge{c}")),
                      "fish": _shown(window.get_editor_property(f"CardFish{c}")),
                      "hint": _text(hint.get_content().get_content().get_child_at(1)).strip() if _shown(hint) else "",
                      "goals": goals})
    return cards
