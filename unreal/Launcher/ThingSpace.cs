namespace Lunden.Launcher;

// #2616: a shared thing's pose between Unreal (centimetres; x, y, z = web x, z, y; FRotator degrees) and the room
// (src/thingsync.js: metres and a three.js quaternion). The swap of y and z mirrors the frame, so a web quaternion
// (x, y, z, w) is Unreal's (-x, -z, -y, w), as the export's node axes (tools/unreal-engine/export-scene.js).
internal static class ThingSpace
{
    static double R3(double v) => Math.Round(v, 3) + 0.0; // (no -0 on the wire)
    const double Deg = 180 / Math.PI;

    internal static double[] WebPlace(double x, double y, double z) => [R3(x / 100), R3(z / 100), R3(y / 100)];

    // FRotator::Quaternion, then the mirror.
    internal static double[] WebTurn(double pitch, double yaw, double roll)
    {
        double sp = Math.Sin(pitch / Deg / 2), cp = Math.Cos(pitch / Deg / 2), sy = Math.Sin(yaw / Deg / 2), cy = Math.Cos(yaw / Deg / 2),
            sr = Math.Sin(roll / Deg / 2), cr = Math.Cos(roll / Deg / 2);
        double x = cr * sp * sy - sr * cp * cy, y = -cr * sp * cy - sr * cp * sy, z = cr * cp * sy - sr * sp * cy, w = cr * cp * cy + sr * sp * sy;
        return [R3(-x), R3(-z), R3(-y), R3(w)];
    }

    // The mirror, then FQuat::Rotator: Unreal x, y, z, pitch, yaw, roll.
    internal static double[] UnrealPose(double[] p, double[] q)
    {
        double n = Math.Sqrt(q.Sum(v => v * v));
        if (n < 1e-9) n = 1;
        double x = -q[0] / n, y = -q[2] / n, z = -q[1] / n, w = q[3] / n;
        double test = z * x - w * y, yawY = 2 * (w * z + x * y), yawX = 1 - 2 * (y * y + z * z);
        double yaw = Math.Atan2(yawY, yawX) * Deg, pitch, roll;
        static double Axis(double a) { a = Math.IEEERemainder(a, 360); return a; }
        if (test < -0.4999995) { pitch = -90; roll = Axis(-yaw - 2 * Math.Atan2(x, w) * Deg); }
        else if (test > 0.4999995) { pitch = 90; roll = Axis(yaw - 2 * Math.Atan2(x, w) * Deg); }
        else { pitch = Math.Asin(2 * test) * Deg; roll = Math.Atan2(-2 * (w * x + y * z), 1 - 2 * (x * x + y * y)) * Deg; }
        return [p[0] * 100 + 0.0, p[2] * 100 + 0.0, p[1] * 100 + 0.0, pitch + 0.0, yaw + 0.0, roll + 0.0];
    }
}
