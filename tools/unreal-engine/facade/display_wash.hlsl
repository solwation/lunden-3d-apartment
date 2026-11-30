// src/groundglow.js: a linear CanvasTexture multiplied by the colour, with
// toneMapped:false. WebGL adds its sRGB output with opacity as source alpha.
struct FacadeWash
{
    float3 sampleMask(float2 p, float2 a, float2 b, float2 c,
                      float2 uvA, float2 uvB, float2 uvC, float3 colour)
    {
        float2 e = b - a, f = c - a, d = p - a;
        float determinant = e.x * f.y - e.y * f.x;
        float2 w = float2(d.x * f.y - d.y * f.x, e.x * d.y - e.y * d.x) / determinant;
        if (min(w.x, w.y) < 0.0 || w.x + w.y > 1.0) return 0.0;

        float2 uv = uvA + w.x * (uvB - uvA) + w.y * (uvC - uvA);
        float r = saturate(length(uv * 2.0 - 1.0)) * 10.0;
        float lo = floor(r) / 10.0;
        float hi = min(1.0, lo + .1);
        float mask = lerp(round(255.0 * pow(1.0 - lo, 1.5)),
                          round(255.0 * pow(1.0 - hi, 1.5)), frac(r)) / 255.0;
        float3 v = mask * colour;
        return lerp(pow(v, 0.41666) * 1.055 - 0.055, v * 12.92, float3(v <= 0.0031308));
    }
} wash;

if (WallLevel <= 0.0) return Scene.rgb;
float3 camera = Cam * 0.01;
float3 ray = WPos * 0.01 - camera;
float3 additive = 0.0;
