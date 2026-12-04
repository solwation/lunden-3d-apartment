// The first two built-in programmes in src/screens.js, at the living-room TV's 12 fps.
float t = floor(Seconds * 12.0) / 12.0;
float2 px = UV * float2(384.0, 216.0);
if (Channel < 0.5)
{
    float3 colour = float3(18, 8, 42) / 255.0;
    const float3 glows[6] = {
        float3(.78, .24, .96), float3(.94, .26, .71), float3(.96, .54, .24),
        float3(.98, .85, .22), float3(.28, .92, .87), float3(.26, .54, .94)
    };
    [unroll] for (int i = 0; i < 6; ++i)
    {
        float2 centre = float2(384.0 * (.5 + .38 * sin(t * .21 + i * 1.7)),
                               216.0 * (.5 + .36 * cos(t * .17 + i * 2.3)));
        float radius = 216.0 * (.55 + .15 * sin(t * .3 + i));
        colour += glows[i] * (.85 * saturate(1.0 - length(px - centre) / radius));
    }
    return pow(saturate(colour), 2.2);
}

float3 colour = float3(4, 3, 15) / 255.0;
// Keep the source's 90 stars and radial motion. Partition the sky into
// angular sectors so a pixel samples only the nearby stars even at 4K.
const float turn = 6.28318530718;
const float sectors = 90.0;
float2 relative = (px - float2(192, 108)) / float2(1.0, .7);
int sector = int(floor(frac(atan2(relative.y + .00001, relative.x) / turn) * sectors));
[unroll] for (int neighbour = -2; neighbour <= 2; ++neighbour)
{
    uint id = uint(sector + neighbour + 90) % 90u;
    uint hash = (id * 1664525u + 1013904223u) ^ 2246822519u;
    hash = (hash ^ (hash >> 16u)) * 3266489917u;
    float angle = (float(id) + float(hash & 65535u) / 65536.0) * (turn / sectors);
    float k = frac(float(hash >> 16u) / 65536.0 + t * .25);
    float2 star = float2(192, 108) + float2(cos(angle), .7 * sin(angle)) * (307.2 * k * k);
    float2 delta = px - star;
    if (all(delta >= 0.0) && all(delta < 1.0 + 2.5 * k))
        colour = lerp(colour, 1.0, .3 + .7 * k);
}
float2 planet = px - float2(384.0 * (.75 - fmod(t * .01, .3)), 216.0 * .35);
float body = 1.0 - smoothstep(33.0, 35.0, length(planet));
float3 lit = lerp(float3(1, .81, .54), float3(.66, .27, .16), saturate((length(planet + 12.0) - 4.0) / 38.0));
colour = lerp(colour, lit, body);
float2 ring = float2(dot(planet, float2(.9553, -.2955)), dot(planet, float2(.2955, .9553)));
float ellipse = length(ring / float2(58.0, 12.0));
colour = lerp(colour, float3(1.0, .86, .67), .7 * (1.0 - smoothstep(.055, .13, abs(ellipse - 1.0))));

float2 rocket = px - float2(384.0 * .3 + sin(t * .7) * 30.0, 216.0 * .62 + sin(t * 1.3) * 10.0);
float a = -.5 + sin(t) * .1;
rocket = float2(dot(rocket, float2(cos(a), sin(a))), dot(rocket, float2(-sin(a), cos(a))));
float flameLength = 14.0 + 10.0 * frac(sin(t * 94.0) * 4375.1);
float flame = step(-30.0 - flameLength, rocket.x) * step(rocket.x, -30.0)
            * step(abs(rocket.y), 6.0 * saturate((rocket.x + 30.0 + flameLength) / flameLength));
colour = lerp(colour, float3(1.0, .61, .15), flame);
float hull = step(-30.0, rocket.x) * step(abs(rocket.y), min(9.0, (30.0 - rocket.x) * .5625));
colour = lerp(colour, float3(.91, .93, .95), hull);
float fins = step(-30.0, rocket.x) * step(rocket.x, -20.0) * step(abs(rocket.y), 14.0);
colour = lerp(colour, float3(.87, .20, .20), fins);
colour = lerp(colour, float3(.37, .76, 1.0), 1.0 - smoothstep(4.0, 5.0, length(rocket - float2(6.0, 0.0))));
return pow(saturate(colour), 2.2);
