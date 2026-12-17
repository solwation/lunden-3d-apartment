"""Shadow settings shared by the lighting and vegetation reference views (#2745)."""

DEFAULT_SHADOWS = "virtual"  # DefaultEngine.ini
HIGH = 3  # Hög in build_ui.QUALITY_NAMES (Unreal's Epic scalability level)


def apply_shadows(system, world, shadows=DEFAULT_SHADOWS):
    """Match the game's shadow group without changing the capture's resolution or exposure."""
    if shadows not in ("virtual", "cascades"):
        raise ValueError(f"Expected --shadows=virtual or --shadows=cascades, got {shadows!r}")
    expected = {"sg.ShadowQuality": HIGH, "r.Shadow.Virtual.Enable": int(shadows == "virtual")}
    for name, value in expected.items():
        system.execute_console_command(world, f"{name} {value}")
    actual = {name: system.get_console_variable_int_value(name) for name in expected}
    if actual != expected:
        raise RuntimeError(f"Capture shadow settings did not take effect: expected {expected}, read {actual}")
    return actual
