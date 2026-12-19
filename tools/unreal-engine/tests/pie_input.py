"""One ordinary E press in PIE that a slow frame cannot lose (#3211, #3214).

The console's Input.+key held for one tick sometimes never reaches the controller's use dispatcher at a low frame rate
(its HandUses, build_pilot_doors.py, stays put). press_counted presses again, at most three times, only when the press was
not counted within 1 s of game time; a counted press is never repeated, and holding the key longer would press twice
(a frame at a few FPS outlasts the hand's REPEAT).
"""
import unreal as u


def press_counted(game, player, key="E", log=None):
    """Generator: press `key` for one tick until the player controller's HandUses counts it (at most three presses)."""
    before = player.get_editor_property("HandUses")
    for attempt in range(3):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", player)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", player)
        end = u.GameplayStatics.get_time_seconds(game) + 1.0
        while player.get_editor_property("HandUses") == before and u.GameplayStatics.get_time_seconds(game) < end:
            yield
        if player.get_editor_property("HandUses") != before:
            if attempt and log is not None:
                log.append({"key": key, "presses": attempt + 1})
            return
        u.log_warning(f"LUNDEN_PRESS_RETRY the {key} press did not reach the use dispatcher; pressed again")
    raise RuntimeError(f"Three {key} presses never reached the use dispatcher")
