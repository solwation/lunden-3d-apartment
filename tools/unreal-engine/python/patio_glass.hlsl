// Three.js r170 source-probe lighting and display-space alpha.
struct SourceDisplay
{
    float3 encode(float3 color)
    {
        float low = min(color.r, min(color.g, color.b));
        color -= low < 0.08 ? low - 6.25 * low * low : 0.04;
        float peak = max(color.r, max(color.g, color.b));
        if (peak >= 0.76)
        {
            float compressed = 1.0 - 0.0576 / (peak + 0.24 - 0.76);
            float gray = 1.0 - 1.0 / (0.15 * (peak - compressed) + 1.0);
            color = lerp(color * compressed / peak, compressed.xxx, gray);
        }
        color = max(color, 0.0);
        return lerp(pow(color, 1.0 / 2.4) * 1.055 - 0.055, color * 12.92,
                    float3(color <= 0.0031308));
    }

};
struct SourceEnvironment
{
    float3 sampleCube(Texture2D Tex, SamplerState Sampler, float3 direction, int mip)
    {
        float3 a = abs(direction);
        int face;
        float2 signedUV;
        if (a.x > a.z && a.x > a.y)
        {
            face = direction.x > 0 ? 0 : 3;
            signedUV = float2(face == 0 ? direction.z : -direction.z, direction.y) / a.x;
        }
        else if (a.z >= a.x && a.z > a.y)
        {
            face = direction.z > 0 ? 2 : 5;
            signedUV = float2(face == 2 ? -direction.x : direction.x, direction.y) / a.z;
        }
        else
        {
            face = direction.y > 0 ? 1 : 4;
            signedUV = float2(-direction.x, face == 1 ? -direction.z : direction.z) / a.y;
        }
        float size = exp2(max(4, mip));
        float2 uv = (0.5 * (signedUV + 1.0)) * (size - 2.0) + 1.0;
        uv.x += (face % 3) * size + max(4 - mip, 0) * 48.0;
        uv.y += (face > 2 ? size : 0.0) + 4.0 * (64.0 - size);
        return Tex.SampleLevel(Sampler, uv / float2(336.0, 256.0), 0).rgb;
    }

    float3 directLight(float3 n, float3 view, float3 direction, float3 light, float3 color, float roughness)
    {
        float nl = saturate(dot(n, direction));
        float nv = saturate(dot(n, view));
        float3 halfway = normalize(direction + view);
        float nh = saturate(dot(n, halfway));
        float vh = saturate(dot(view, halfway));
        float alpha2 = roughness * roughness * roughness * roughness;
        float fresnel = 0.04 + 0.96 * exp2((-5.55473 * vh - 6.98316) * vh);
        float denominator = nh * nh * (alpha2 - 1.0) + 1.0;
        float distribution = alpha2 / max(denominator * denominator, 1.0e-6);
        float gv = nl * sqrt(alpha2 + (1.0 - alpha2) * nv * nv);
        float gl = nv * sqrt(alpha2 + (1.0 - alpha2) * nl * nl);
        float visibility = 0.5 / max(gv + gl, 1.0e-6);
        return nl * light * (color + fresnel * distribution * visibility) / 3.14159265359;
    }
};
