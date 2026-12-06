"""#2620: the player's camera keeps the web's vertical field of view at every aspect ratio.

DefaultEngine.ini sets LocalPlayer AspectRatioAxisConstraint=AspectRatio_MaintainYFOV, and build_player.py gives
BP_LundenCameraManager the web's camera.fov (src/config.js PLAYER.fov, 72 degrees vertical) as DefaultFOV = the
horizontal angle at DefaultAspectRatio 16:9 (tools/unreal-engine/python/view_fov.py, about 104.5 degrees). So
PlayerCameraManager.GetFOVAngle() is horizontal only for a 16:9 picture; a SceneCaptureComponent2D's FOVAngle is the
horizontal angle at its own render target's shape.
"""
import math


def vertical_tan(camera):
    """tan(vertical / 2) of the player's view: tan(FOV / 2) / DefaultAspectRatio, as the engine keeps it."""
    return math.tan(math.radians(camera.get_fov_angle()) / 2) / camera.get_editor_property("default_aspect_ratio")


def horizontal_fov(camera, width, height):
    """The horizontal degrees of the player's view at width x height."""
    return math.degrees(2 * math.atan(vertical_tan(camera) * width / height))


def capture_fov(camera, target):
    """FOVAngle for a SceneCaptureComponent2D that renders the player's view into `target`."""
    return horizontal_fov(camera, target.size_x, target.size_y)

def keep_horizontal(component):
    """A test CameraActor whose field_of_view is a horizontal angle (as before #2620) keeps it horizontal."""
    import unreal as u
    component.set_editor_property("override_aspect_ratio_axis_constraint", True)
    component.set_editor_property("aspect_ratio_axis_constraint", u.AspectRatioAxisConstraint.ASPECT_RATIO_MAINTAIN_XFOV)
