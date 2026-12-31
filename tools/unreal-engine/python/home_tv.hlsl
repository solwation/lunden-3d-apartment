// The seven built-in programmes of src/screens.js and its channel-change snow (#2354, #2687), drawn per pixel in the
// web canvas's own pixel space (Width x Height: 384x216 in the living room, 320x180 / 256x144 in the bedrooms) at the
// TV's frame rate. Inputs: UV, Seconds (game time), Channel, Shift (programme time = frame time + Shift), SnowEnd, Width,
// Height, Fps. Seeded sequences use the web's rnd() (the same 32-bit LCG) so fish and bursts match the web.
struct LundenTV
{
    float W, H, T;
    uint seed;
    float R() { seed = seed * 1664525u + 1013904223u; return float(seed) * (1.0 / 4294967296.0); }
    float3 hex(uint v) { return float3((v >> 16) & 255u, (v >> 8) & 255u, v & 255u) / 255.0; }
    float3 hsl(float h, float s, float l)
    {
        float a = s * min(l, 1.0 - l);
        float3 n = float3(0, 8, 4);
        float3 k = fmod(n + h * 12.0, 12.0);
        return l - a * max(-1.0, min(min(k - 3.0, 9.0 - k), 1.0));
    }
    float cross2(float2 a, float2 b) { return a.x * b.y - a.y * b.x; }
    bool tri(float2 p, float2 a, float2 b, float2 c)
    {
        float d1 = cross2(b - a, p - a), d2 = cross2(c - b, p - b), d3 = cross2(a - c, p - c);
        return !((d1 < 0 || d2 < 0 || d3 < 0) && (d1 > 0 || d2 > 0 || d3 > 0));
    }
    bool rect(float2 p, float x, float y, float w, float h) { return p.x >= x && p.x <= x + w && p.y >= y && p.y <= y + h; }
    bool disc(float2 p, float2 c, float r) { return length(p - c) <= r; }
    bool ellipse(float2 p, float2 c, float rx, float ry, float a)
    {
        float2 q = p - c;
        float2 l = float2(q.x * cos(a) + q.y * sin(a), -q.x * sin(a) + q.y * cos(a));
        return dot(l / float2(rx, ry), l / float2(rx, ry)) <= 1.0;
    }
    float hash(float a, float b)
    {
        uint h = uint(a) * 747796405u + uint(b) * 2891336453u + 1u;
        h = (h ^ (h >> 16u)) * 2246822519u;
        h = (h ^ (h >> 13u)) * 3266489917u;
        return float(h ^ (h >> 16u)) * (1.0 / 4294967296.0);
    }

    float3 swirls(float2 p)
    {
        float3 colour = hex(0x12082a);
        const float3 glows[6] = {
            float3(.78, .24, .96), float3(.94, .26, .71), float3(.96, .54, .24),
            float3(.98, .85, .22), float3(.28, .92, .87), float3(.26, .54, .94)
        };
        [unroll] for (int i = 0; i < 6; ++i)
        {
            float2 centre = float2(W * (.5 + .38 * sin(T * .21 + i * 1.7)), H * (.5 + .36 * cos(T * .17 + i * 2.3)));
            float radius = H * (.55 + .15 * sin(T * .3 + i));
            colour += glows[i] * (.85 * saturate(1.0 - length(p - centre) / radius));
        }
        return colour;
    }

    float3 space(float2 p, float frame)
    {
        float3 colour = hex(0x04030f);
        // The source's 90 stars and radial motion; angular sectors keep each pixel to the nearby stars.
        const float turn = 6.28318530718;
        float2 mid = float2(W, H) * .5;
        float2 relative = (p - mid) / float2(1.0, .7);
        int sector = int(floor(frac(atan2(relative.y + .00001, relative.x) / turn) * 90.0));
        [unroll] for (int nb = -2; nb <= 2; ++nb)
        {
            uint id = uint(sector + nb + 90) % 90u;
            uint h = (id * 1664525u + 1013904223u) ^ 2246822519u;
            h = (h ^ (h >> 16u)) * 3266489917u;
            float angle = (float(id) + float(h & 65535u) / 65536.0) * (turn / 90.0);
            float k = frac(float(h >> 16u) / 65536.0 + T * .25);
            float2 star = mid + float2(cos(angle), .7 * sin(angle)) * (W * .8 * k * k);
            float2 delta = p - star;
            if (all(delta >= 0.0) && all(delta < 1.0 + 2.5 * k))
                colour = lerp(colour, 1.0, .3 + .7 * k);
        }
        float2 planet = p - float2(W * (.75 - fmod(T * .01, .3)), H * .35);
        float body = 1.0 - smoothstep(33.0, 35.0, length(planet));
        float3 lit = lerp(float3(1, .81, .54), float3(.66, .27, .16), saturate((length(planet + 12.0) - 4.0) / 38.0));
        colour = lerp(colour, lit, body);
        float2 ring = float2(dot(planet, float2(.9553, -.2955)), dot(planet, float2(.2955, .9553)));
        float oval = max(length(ring / float2(58.0, 12.0)), .01);  // 3 px wide: the distance to the ellipse, to first order
        float off = abs(oval - 1.0) * oval / length(ring / float2(58.0 * 58.0, 12.0 * 12.0));
        colour = lerp(colour, float3(1.0, .863, .667), .7 * saturate(2.0 - off));
        float2 rocket = p - float2(W * .3 + sin(T * .7) * 30.0, H * .62 + sin(T * 1.3) * 10.0);
        float a = -.5 + sin(T) * .1;
        rocket = float2(dot(rocket, float2(cos(a), sin(a))), dot(rocket, float2(-sin(a), cos(a))));
        float flameLength = 14.0 + 10.0 * hash(frame, 1);
        float flame = step(-30.0 - flameLength, rocket.x) * step(rocket.x, -30.0)
                    * step(abs(rocket.y), 6.0 * saturate((rocket.x + 30.0 + flameLength) / flameLength));
        colour = lerp(colour, hsl((30.0 + hash(frame, 2) * 30.0) / 360.0, 1.0, .55 + hash(frame, 3) * .1), flame);
        float hull = step(-30.0, rocket.x) * step(abs(rocket.y), min(9.0, (30.0 - rocket.x) * .5625));
        colour = lerp(colour, hex(0xe8ecf2), hull);
        float fins = step(-30.0, rocket.x) * step(rocket.x, -20.0) * step(abs(rocket.y), 14.0);
        colour = lerp(colour, hex(0xdd3333), fins);
        colour = lerp(colour, hex(0x5fc3ff), 1.0 - smoothstep(4.0, 5.0, length(rocket - float2(6.0, 0.0))));
        return colour;
    }

    float3 underwater(float2 p)
    {
        float3 c = lerp(hex(0x1fa3c9), hex(0x063457), p.y / H);
        for (int i = 0; i < 5; ++i)
        {
            float x = fmod(i * 90.0 + sin(T * .4 + i) * 20.0, W);
            if (p.x >= x - 60.0 * p.y / H && p.x <= x + 40.0 - 70.0 * p.y / H) c = lerp(c, 1.0, .07);
        }
        if (p.y >= H - 16.0 - 6.0 * sin(p.x * .05)) c = hex(0xd9c38a);
        seed = 3u;
        const float hues[5] = { 10, 40, 300, 200, 55 };
        for (int f = 0; f < 9; ++f)
        {
            float dir = R() < .5 ? 1.0 : -1.0;
            float sp = 20.0 + R() * 35.0, y = H * (.15 + R() * .65), s = 8.0 + R() * 12.0;
            float x = fmod(fmod(R() * W + dir * T * sp, W + 80.0) + W + 80.0, W + 80.0) - 40.0;
            float3 fish = hsl(hues[f % 5] / 360.0, .9, .6);
            if (ellipse(p, float2(x, y + sin(T * 2.0 + f) * 3.0), s, s * .55, 0.0)) c = fish;
            float back = (p.x - (x - dir * s * .8)) * -dir;
            if (back >= 0.0 && back <= s * .8 && abs(p.y - y) <= .6 * s * back / (s * .8)) c = fish;
            if (disc(p, float2(x + dir * s * .5, y - s * .12), 1.6)) c = hex(0x111111);
        }
        for (int b = 0; b < 18; ++b)
        {
            float x = R() * W + sin(T + b) * 6.0;
            float rise = R() * H;
            float y = H - fmod(rise + T * (20.0 + R() * 25.0), H);
            float r = 1.5 + R() * 3.0;
            c = lerp(c, 1.0, .6 * saturate(1.1 - abs(length(p - float2(x, y)) - r)));  // 1.2 px wide with the canvas's soft edge
        }
        return c;
    }

    // The web's POW! ZAP! BAM! WHAM! (bold 64 px Impact with an 8 px black outline) as shapes (#3014): the distance to the
    // letter's edge, in canvas px. Letters are 50 px high about y = 0, stems 12 px (measured from Impact's proportions by eye).
    float bar(float2 q, float2 a, float2 b, float r)
    {
        float2 d = normalize(b - a), m = q - (a + b) * .5;
        float2 l = abs(float2(dot(m, d), cross2(d, m))) - float2(length(b - a) * .5, r);
        return length(max(l, 0.0)) + min(max(l.x, l.y), 0.0);
    }
    float bowl(float2 q, float2 c, float2 h, float corner)
    {
        float2 l = abs(q - c) - h + corner;
        return abs(length(max(l, 0.0)) + min(max(l.x, l.y), 0.0) - corner) - 6.0;
    }
    float letter(uint n, float2 q)
    {
        float slab = abs(q.y) - 25.0;
        if (n == 0u) return min(bar(q, float2(6, -25), float2(6, 25), 6.0), bowl(q, float2(17, -8), float2(11, 11), 8.0));      // P
        if (n == 1u) return bowl(q, float2(17, 0), float2(11, 19), 9.0);                                                          // O
        if (n == 2u) return max(slab, min(min(bar(q, float2(5, -30), float2(15, 30), 5.5), bar(q, float2(15, 30), float2(27, -30), 5.5)),
                                          min(bar(q, float2(27, -30), float2(39, 30), 5.5), bar(q, float2(39, 30), float2(49, -30), 5.5))));   // W
        if (n == 3u) return min(bar(q, float2(7, -25), float2(7, 9), 5.5), bar(q, float2(7, 14), float2(7, 25), 5.5));            // !
        if (n == 4u) return max(slab, min(min(bar(q, float2(1, -20), float2(31, -20), 5.0), bar(q, float2(1, 20), float2(31, 20), 5.0)),
                                          bar(q, float2(27, -22), float2(5, 22), 5.5)));                                          // Z
        if (n == 5u) return max(slab, min(min(bar(q, float2(18, -30), float2(5, 30), 5.5), bar(q, float2(20, -30), float2(33, 30), 5.5)),
                                          bar(q, float2(11, 11), float2(27, 11), 4.5)));                                          // A
        if (n == 6u) return min(bar(q, float2(6, -25), float2(6, 25), 6.0),
                                min(bowl(q, float2(16, -10), float2(10, 9), 6.0), bowl(q, float2(17, 9), float2(11, 10), 7.0)));  // B
        if (n == 7u) return min(bar(q, float2(6, 0), float2(29, 0), 5.5),
                                min(bar(q, float2(6, -25), float2(6, 25), 6.0), bar(q, float2(29, -25), float2(29, 25), 6.0)));   // H
        return max(slab, min(min(bar(q, float2(6, -25), float2(6, 25), 6.0), bar(q, float2(42, -25), float2(42, 25), 6.0)),
                             min(bar(q, float2(6, -30), float2(24, 26), 5.0), bar(q, float2(42, -30), float2(24, 26), 5.0))));    // M
    }
    float word(float2 q, uint w)
    {
        const uint letters[4] = { 0x0123u, 0x4503u, 0x6583u, 0x27583u };
        const float wide[9] = { 34, 34, 54, 14, 32, 38, 34, 35, 48 };
        int n = w == 3u ? 5 : 4;
        float at = 0.0;
        for (int m = 0; m < n; ++m) at -= .5 * (wide[(letters[w] >> uint(4 * m)) & 15u] + (m > 0 ? 3.0 : 0.0));
        float d = 1e4;
        for (int k = 0; k < n; ++k)
        {
            uint id = (letters[w] >> uint(4 * (n - 1 - k))) & 15u;
            d = min(d, letter(id, q - float2(at, 0.0)));
            at += wide[id] + 3.0;
        }
        return d;
    }

    float3 heroes(float2 p, float frame)
    {
        float beat = floor(T / 1.6), k = fmod(T, 1.6) / 1.6;
        const uint bg[3] = { 0x1b2bd6, 0xd11c3a, 0xf2b705 };
        uint b3 = uint(beat) % 3u;
        float3 c = hex(bg[b3]);
        const float turn = 6.28318530718;
        float2 d = p - float2(W, H) * .5;
        float slice = turn / 24.0, a = atan2(d.y, d.x);
        int j = int(round(a / slice));
        float delta = a - j * slice, len = length(d);
        float u = len * cos(delta), v = len * sin(delta);
        if (u > 0.0 && u <= W && abs(v) <= 18.0 * u / W)
        {
            int i = ((j % 24) + 24 + 23) % 24;
            c = (i % 2) ? lerp(c, 1.0, .18) : lerp(c, 0.0, .12);
        }
        seed = uint(beat * 13.0 + 1.0);
        for (int s = 0; s < 3; ++s)
        {
            float2 centre = float2(W * (.2 + R() * .6), H * (.2 + R() * .6));
            float size = (20.0 + R() * 40.0) * (.4 + k);
            float3 fire = float3(1.0, (150.0 + R() * 100.0) / 255.0, 0.0);
            float2 q = p - centre;
            float ang = frac(atan2(q.y, q.x) / turn) * turn;
            int m = int(floor(ang / (turn / 16.0)));
            float a0 = m * turn / 16.0, a1 = (m + 1) * turn / 16.0;
            float2 p0 = float2(cos(a0), sin(a0)) * ((m % 2) ? size : size * .5);
            float2 p1 = float2(cos(a1), sin(a1)) * (((m + 1) % 2) ? size : size * .5);
            if (cross2(p1 - p0, q - p0) * cross2(p1 - p0, -p0) >= 0.0) c = lerp(c, fire, 1.0 - k);
        }
        float zoom = .6 + min(1.0, k * 4.0) * .5;
        float2 q = float2(d.x * cos(.12) - d.y * sin(.12), d.x * sin(.12) + d.y * cos(.12)) / zoom;
        uint w = uint(beat) % 4u;
        float away = word(q, w) * zoom;  // canvas px: the canvas's own soft edges
        c = lerp(c, 0.0, saturate(4.0 * zoom + .5 - away));
        c = lerp(c, hex(0xffe600), saturate(.5 - away));
        if (hash(frame, 4) < .02) c = lerp(c, 1.0, .5);
        return c;
    }

    float3 unicorn(float2 p, float frame)
    {
        float3 c = lerp(hex(0xffc6ea), hex(0xc9b8ff), p.y / H);
        const uint bands[6] = { 0xff4d6d, 0xff9f43, 0xffe14d, 0x5bd96a, 0x4dabff, 0x9b6bff };
        float2 bow = float2(W * .5, H * 1.05);
        for (int i = 0; i < 6; ++i)
            if (p.y <= bow.y && abs(length(p - bow) - (H * .85 - i * 9.0)) <= 4.5) c = hex(bands[i]);
        const float2 clouds[2] = { float2(60, 50), float2(300, 40) };
        for (int n = 0; n < 2; ++n)
            for (int j = 0; j < 4; ++j)
                if (disc(p, float2(clouds[n].x + j * 16.0 + fmod(T * 6.0, W), clouds[n].y + (j % 2) * 6.0), 14.0)) c = 1.0;
        if (p.y >= H * .82) c = hex(0x7ad46e);
        float x = fmod(T * 40.0, W + 120.0) - 60.0, y = H * .66 - abs(sin(T * 5.0)) * 6.0;
        if (ellipse(p, float2(x, y), 28.0, 15.0, 0.0) || ellipse(p, float2(x + 30.0, y - 18.0), 11.0, 9.0, -.5)
            || rect(p, x + 20.0, y - 22.0, 9.0, 20.0)) c = 1.0;
        const float2 legs[4] = { float2(-18, 0), float2(-8, 1.5), float2(10, 3), float2(20, 4.5) };
        for (int l = 0; l < 4; ++l)
            if (rect(p, x + legs[l].x, y + 10.0, 5.0, 18.0 + sin(T * 10.0 + legs[l].y) * 3.0)) c = 1.0;
        if (tri(p, float2(x + 32.0, y - 26.0), float2(x + 42.0, y - 44.0), float2(x + 38.0, y - 24.0))) c = hex(0xffd34d);
        const uint manes[3] = { 0xff6fb1, 0xb46bff, 0x5fc6ff };
        for (int m = 0; m < 3; ++m)
            if (rect(p, x + 14.0 - m * 4.0, y - 26.0 + m * 5.0, 8.0, 12.0) || rect(p, x - 34.0 - m * 3.0, y - 6.0 + m * 4.0, 10.0, 5.0))
                c = hex(manes[m]);
        if (disc(p, float2(x + 34.0, y - 20.0), 1.6)) c = hex(0x222222);
        seed = uint(frame) * 2654435761u + 17u;
        for (int g = 0; g < 30; ++g)
        {
            float hue = R(), alpha = R(), s = 1.0 + R() * 2.5;
            float gx = R() * W, gy = R() * H * .8;
            if (rect(p, gx, gy, s, s)) c = lerp(c, hsl(hue, 1.0, .85), alpha);
        }
        return c;
    }

    float3 neon(float2 p)
    {
        float3 night = hex(0x0a0018), c = night;
        float hy = H * .5, mid = W * .5;
        if (p.y <= hy && disc(p, float2(mid, hy), 60.0)) c = lerp(hex(0xffd23f), hex(0xff2d95), saturate((p.y - (hy - 70.0)) / 70.0));
        for (int i = 0; i < 5; ++i)
            if (rect(p, mid - 62.0, hy - 8.0 - i * 11.0, 124.0, 2.0 + i * .6)) c = night;
        float3 pink = hex(0xff2dd4);
        if (p.y >= hy)
        {
            for (int l = -8; l <= 8; ++l)
            {
                float2 a = float2(mid + l * 8.0, hy), b = float2(mid + l * 70.0, H), e = b - a;
                float2 w = p - a;
                c = lerp(c, pink, saturate(1.25 - abs(cross2(e, w)) / length(e)));  // 1.5 px with the canvas's soft edge
            }
            for (int r = 0; r < 8; ++r)
            {
                float k = frac(r / 8.0 + T * .5);
                c = lerp(c, pink, k * saturate(1.25 - abs(p.y - (hy + (H - hy) * k * k))));
            }
        }
        float cx = mid + sin(T * .9) * 50.0, cy = H * .82;
        float dy = p.y - cy, halfw = dy < -4.0 ? 16.0 + (dy + 14.0) * 1.8 : 34.0 + (dy + 4.0) / 3.0;
        if (dy >= -14.0 && dy <= 14.0 && abs(p.x - cx) <= halfw) c = hex(0x19e3ff);
        if (rect(p, cx - 14.0, cy - 11.0, 28.0, 8.0)) c = night;
        if (rect(p, cx - 36.0, cy + 2.0, 12.0, 5.0) || rect(p, cx + 24.0, cy + 2.0, 12.0, 5.0)) c = hex(0xff3355);
        return c;
    }

    float hill(float x, float base, float amp, float li, float off)
    {
        return H * base - amp * sin((x + off) * .012 + li) - amp * .4 * sin((x + off) * .031);
    }
    float3 nature(float2 p)
    {
        float k = .5 + .5 * sin(T * .08);
        float3 c = lerp(hsl((205.0 - 30.0 * (1.0 - k)) / 360.0, .7, (45.0 + 20.0 * k) / 100.0),
                        hsl((30.0 + 10.0 * k) / 360.0, .85, (60.0 + 15.0 * k) / 100.0), p.y / H);
        if (disc(p, float2(W * .7, H * (.55 - .3 * k)), 20.0)) c = hsl(45.0 / 360.0, 1.0, (70.0 + 15.0 * k) / 100.0);
        const float4 layers[3] = { float4(.55, .2, 12, 0x4c7a4a), float4(.68, .45, 26, 0x3a6a3a), float4(.8, .9, 45, 0x2d5a2e) };
        for (int li = 0; li < 3; ++li)
        {
            float off = T * layers[li].y * 30.0;
            if (p.y >= hill(p.x, layers[li].x, layers[li].z, li, off)) c = hex(uint(layers[li].w));
            if (li == 2)
                for (int i = 0; i < 8; ++i)
                {
                    float x = fmod(fmod(i * 70.0 - off, W + 70.0) + W + 70.0, W + 70.0) - 35.0;
                    float y = hill(x, layers[li].x, layers[li].z, li, off);
                    if (rect(p, x - 2.0, y - 18.0, 4.0, 18.0)) c = hex(0x5b3b22);
                    if (tri(p, float2(x, y - 48.0), float2(x + 14.0, y - 14.0), float2(x - 14.0, y - 14.0))) c = hex(0x1f4a22);
                }
        }
        return c;
    }
};

LundenTV tv;
tv.W = Width;
tv.H = Height;
tv.seed = 1u;
float frame = floor(Seconds * Fps);
tv.T = frame / Fps + Shift;
// The canvas's y runs down from the screen's top edge; the imported screen's V runs up.
float2 canvas = float2(UV.x, 1.0 - UV.y);
float2 p = canvas * float2(Width, Height);
float3 colour;
if (Seconds < SnowEnd)
{
    float2 block = floor(canvas * float2(96.0, 54.0));
    colour = tv.hash(block.x + block.y * 96.0, frame + 7919.0);
}
else if (Channel < .5) colour = tv.swirls(p);
else if (Channel < 1.5) colour = tv.space(p, frame);
else if (Channel < 2.5) colour = tv.underwater(p);
else if (Channel < 3.5) colour = tv.heroes(p, frame);
else if (Channel < 4.5) colour = tv.unicorn(p, frame);
else if (Channel < 5.5) colour = tv.neon(p);
else colour = tv.nature(p);
colour = saturate(colour);  // the canvas's sRGB to linear light (pow 2.2 made the dark programmes black, #3014)
return lerp(colour / 12.92, pow((colour + .055) / 1.055, 2.4), step(.04045, colour));
