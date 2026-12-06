"""#2620: the web's vertical field of view as Unreal camera settings.

three.js's PerspectiveCamera keeps its vertical angle (src/config.js PLAYER.fov, exported as spawn.player.fov) whatever
the window's shape. Unreal's FOV is always a horizontal angle at the camera's own aspect ratio; with the LocalPlayer
constraint AspectRatio_MaintainYFOV (DefaultEngine.ini) the engine keeps the vertical angle that FOV gives at that
aspect ratio (FMinimalViewInfo: tan(vertical / 2) = tan(FOV / 2) / AspectRatio) for every viewport. The player's camera
manager therefore gets ASPECT as DefaultAspectRatio and horizontal(vertical) as DefaultFOV: about 104.5 degrees for
the web's 72, the same horizontal angle a 16:9 picture shows on the web.
"""
import math

ASPECT = 16 / 9  # BP_LundenCameraManager.DefaultAspectRatio; GetFOVAngle() is the horizontal angle at this shape


def horizontal(vertical, aspect=ASPECT):
    """Horizontal degrees of a view with `vertical` degrees at width/height `aspect`."""
    return math.degrees(2 * math.atan(math.tan(math.radians(vertical) / 2) * aspect))
