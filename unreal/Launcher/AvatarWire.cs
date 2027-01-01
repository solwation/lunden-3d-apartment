using System.Globalization;
using System.Text.RegularExpressions;

namespace Lunden.Launcher;

internal static class AvatarWire
{
    // cloudflare/games.js cleanLook and src/config.js avatarCodeValid, including legacy 7 and 9 digit looks.
    static readonly Regex Look = new(@"\A[0-4][0-9][0-5][0-3][0-7][0-4][01](?:[01][0-3](?:1[0-9]{2}|200)?)?(?:[a-z][0-9]{1,3})*\z",
        RegexOptions.CultureInvariant | RegexOptions.NonBacktracking);

    // #3470: src/avatarextras.js, the web's further choices for Foundry's person, as `_` and two characters each. The Unreal figure does
    // not show them yet, so the game gets the code without them and the launcher puts them back when it saves the look.
    static readonly Regex Tail = new(@"_(?:[A-Za-z][0-9a-z]){1,110}\z", RegexOptions.CultureInvariant | RegexOptions.NonBacktracking);
    internal static string Extras(string? code) => code == null ? "" : Tail.Match(code).Value;
    internal static string Base(string? code) => code == null ? "" : code[..^Extras(code).Length];

    internal static bool Valid(string? code) =>
        code is { Length: <= 72 } && Look.IsMatch(code) && code.Length - code.TakeWhile(char.IsAsciiDigit).Count() <= 60;

    // #3417: without a selected build or height the Unreal mirror uses step 4
    // and scale 1.0. Web receivers would otherwise derive both from a random
    // room id. Like encodeAvatarWireLook, leave the local menu/save code alone.
    internal static string Extension(string code, int digits)
    {
        string ext = code[digits..];
        if (!Valid(code)) return ext;
        var tags = Regex.Matches(ext, @"[a-z][0-9]{1,3}");
        if (tags.Count > 28) return ext;
        int step = 4;
        bool build = false, scale = digits == 12;
        foreach (Match tag in tags)
        {
            int v = int.Parse(tag.ValueSpan[1..], CultureInfo.InvariantCulture);
            switch (tag.ValueSpan[0])
            {
                case 'k' when v <= 8: step = v; break;
                case 'd' when v <= 2: build = true; break;
                case 's' when v <= 4: scale = true; break;
            }
        }
        // Keep the session-only portrait marker last. Unreal reads the last
        // s tag, the web reads scale and portrait separately.
        string marker = ext.EndsWith("s9", StringComparison.Ordinal) ? "s9" : "";
        string wire = ext[..^marker.Length];
        if (!build) wire += step <= 3 ? "d0" : step <= 5 ? "d1" : "d2";
        if (!scale) wire += "s2";
        string result = wire + marker;
        if (Fits(result)) return result;
        // #3479: the age in years comes first and only takes room that is left (compactLookExt in src/config.js).
        string years = Regex.Match(wire, "^s1[0-9]{2}").Value;
        string rest = wire[years.Length..];
        if (Fits(rest + marker)) return rest + marker;
        string packed = Compact(rest);
        // #3470: with a beard's own colour the fullest looks are still too long. As the web, leave out the build
        // the oldest clients read (k carries the chosen one), then the colour.
        if (!Fits(packed + marker) && Regex.IsMatch(packed, "k[0-9]")) packed = Regex.Replace(packed, "d[0-9]+", "");
        if (!Fits(packed + marker)) packed = Regex.Replace(packed, "x[1-9]([0-9]{2})", m => "x" + int.Parse(m.Groups[1].ValueSpan, CultureInfo.InvariantCulture));
        packed += marker;
        if (Fits(years + packed)) packed = years + packed;
        return Fits(packed) ? packed : ext; // never truncate an unfamiliar extension
    }

    static bool Fits(string ext) => ext.Length <= 60 && ext.Count(char.IsAsciiLetter) <= 28;

    // compactLookExt: only a near-full extension needs repacking. Fold
    // complete slider triples and accessory pairs in their original positions.
    static string Compact(string ext)
    {
        var tags = new Dictionary<char, int>();
        foreach (Match tag in Regex.Matches(ext, @"[a-z][0-9]{1,3}"))
            if (!tags.TryAdd(tag.ValueSpan[0], int.Parse(tag.ValueSpan[1..], CultureInfo.InvariantCulture)))
                return ext;
        foreach (string group in new[] { "eol", "jbr", "tyh" })
        {
            if (!group.All(k => tags.TryGetValue(k, out int n) && n <= 8)) continue;
            tags[group[0]] = 100 + tags[group[0]] + 9 * tags[group[1]] + 81 * tags[group[2]];
            tags.Remove(group[1]);
            tags.Remove(group[2]);
        }
        if (tags.TryGetValue('g', out int g) && g % 10 <= 4 && g / 10 <= 4 && tags.TryGetValue('x', out int x) && x < 36)
        {
            tags['g'] = 100 + g % 10 + 5 * (g / 10) + 25 * x;
            tags.Remove('x');
        }
        if (tags.TryGetValue('i', out int i) && i is >= 1 and <= 10 && tags.TryGetValue('v', out int v) && v <= 7)
        {
            tags['i'] = 100 + 8 * i + v;
            tags.Remove('v');
        }
        return string.Concat(tags.Select(t => t.Key + t.Value.ToString(CultureInfo.InvariantCulture)));
    }
}
