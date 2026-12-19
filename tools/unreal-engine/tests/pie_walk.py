"""Walk the PIE pawn to a waypoint with ordinary W, also at a low frame rate (#3206, #3213).

At a low PIE frame rate one frame carries the pawn 40-80 cm and it slides on after W is released, so W is released
early by the last frame's travel plus the braking distance (braking_deceleration_walking), and a settled pawn still
more than 45 cm off walks again (towards the point, forwards or back) within the same 10 s.
"""


def reach(target, label, *, pawn, player, feet, press, release, wait, frames, elapsed, xyz, log=None):
    """Generator: steer with the control rotation and hold W until the feet settle within 45 cm of target (x, y).

    Returns the settled feet; appends {"waypoint", "fromCm", "toCm"} to log when given.
    """
    import unreal as u
    start = feet()
    first = elapsed()
    flat = u.Vector(target.x, target.y, 0)
    brake = max(float(pawn.character_movement.get_editor_property("braking_deceleration_walking")), 1.0)
    while True:
        try:
            press("W")
            last = feet()
            while True:
                here = feet()
                delta = flat - u.Vector(here.x, here.y, 0)
                step = u.Vector(here.x - last.x, here.y - last.y, 0).length()
                v = pawn.get_velocity()
                speed = u.Vector(v.x, v.y, 0).length()
                if delta.length() <= 22 + step + speed * speed / (2 * brake):
                    break
                player.set_control_rotation(u.MathLibrary.find_look_at_rotation(u.Vector(), delta))
                if elapsed() - first > 10:
                    raise RuntimeError(f"Ordinary W could not reach {label}: {xyz(here)} → {xyz(target)}")
                last = here
                yield from wait(label)
        finally:
            release("W")
        yield from frames(.22)
        end = feet()
        if u.Vector(end.x - flat.x, end.y - flat.y, 0).length() <= 45:
            break
        if elapsed() - first >= 10:
            raise RuntimeError(f"The pawn did not stay within the walking waypoint {label}: {xyz(end)}")
    if log is not None:
        log.append({"waypoint": label, "fromCm": xyz(start), "toCm": xyz(end)})
    return end
