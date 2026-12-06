using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace Lunden.Launcher;

// #2608: the web's real weather (src/realweather.js, #674/#2117) for the Unreal game. The stock UnrealGame
// runtime has no Blueprint HTTP or JSON, so the launcher fetches the site's hourly Open-Meteo series per month
// with exactly the web's request (the site's coordinates to three decimals, the dates, the hourly fields, the
// wind unit and the time zone; no cookies, no referrer, no User-Agent of our own), keeps the web's cache form
// (pack/unpack, v2) per month in the launcher profile so it survives a restart, and publishes one string-table row
// per hour that the game's BPC_LundenRealWeather blends exactly as RealWeather.at does. Anything that fails (offline,
// an HTTP error, a malformed body, a date with no data) publishes nothing for that hour, so the game keeps its
// fallback weather. WEATHER.real in src/config.js is the source of every number below.
internal sealed class WeatherBridge : IAsyncDisposable
{
    internal static readonly Uri Archive = new("https://archive-api.open-meteo.com/v1/archive");
    internal static readonly Uri Forecast = new("https://api.open-meteo.com/v1/forecast");
    internal const string Hourly = "temperature_2m,precipitation,rain,snowfall,weather_code,wind_speed_10m,wind_direction_10m";
    internal const string WindUnit = "ms";
    internal const string Zone = "Europe/Stockholm";
    internal const string Latitude = "55.685", Longitude = "13.181"; // SITE.geo.anchor (55.684965075, 13.181015825).toFixed(3)
    const int FinalDays = 7, Ahead = 6, KeepMonths = 12;
    static readonly TimeSpan Ttl = TimeSpan.FromHours(3), Retry = TimeSpan.FromSeconds(300), Refresh = TimeSpan.FromMinutes(5);
    const double RainMm = 2.5, SnowCm = 1;
    static readonly Dictionary<int, double> Cloud = new() { [1] = 0.05, [2] = 0.2, [3] = 0.55, [45] = 0.6, [48] = 0.6 };
    const int ResponseLimit = 2 * 1024 * 1024;
    static readonly Encoding CsvEncoding = new UTF8Encoding(encoderShouldEmitUTF8Identifier: true);

    /// <summary>One month of hourly values (24 × days; NaN where the service has none), as realweather.js parseMonth.</summary>
    internal sealed class Month
    {
        internal required int Y, M;
        internal required float[] T, P, S, W, D;
        internal required short[] C;
        internal bool NoWind;
    }

    internal sealed record Cached(Month Rec, long At, bool Final);

    /// <summary>One hour's state, realweather.js hourState. Kind: 0 none, 1 rain, 2 snow, 3 hail.</summary>
    internal readonly record struct HourState(double Temp, double Rain, int Kind, bool Storm, double Overcast);

    readonly CancellationTokenSource stop = new();
    readonly HttpClient http;
    readonly Func<DateTime> now;
    readonly Uri? api;
    readonly string cacheDirectory;
    readonly Dictionary<string, Cached> months = new(StringComparer.Ordinal);
    readonly Dictionary<string, DateTime> failed = new(StringComparer.Ordinal);
    readonly Task loop;
    internal int Calls { get; private set; }
    internal string DirectoryPath { get; }
    internal string TablePath => Path.Combine(DirectoryPath, "weather.csv");
    internal string GameArgument => "-LundenWeatherBridge=" + DirectoryPath.Replace("%", "%25")
        .Replace(" ", "%20").Replace(",", "%2C").Replace(")", "%29");

    WeatherBridge(string root, bool offline, Uri? api, Func<DateTime> now, HttpClient? client)
    {
        this.api = api;
        this.now = now;
        http = client ?? new HttpClient(new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false })
        {
            MaxResponseContentBufferSize = ResponseLimit,
            Timeout = TimeSpan.FromSeconds(20) // WEATHER.real.timeout
        };
        cacheDirectory = Path.Combine(root, "Months");
        Directory.CreateDirectory(cacheDirectory);
        DirectoryPath = Path.Combine(root, Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(DirectoryPath);
        loop = Run(offline, stop.Token);
    }

    /// <summary>`api` (tests only) must be a loopback http endpoint; it replaces both service URLs, as the web's &amp;weatherapi=.</summary>
    internal static WeatherBridge Open(string userData, bool offline, Uri? api = null, Func<DateTime>? now = null, HttpClient? client = null)
    {
        if (api != null && (!api.IsAbsoluteUri || api.Scheme != "http" || !api.IsLoopback || api.Query.Length != 0 || api.UserInfo.Length != 0))
            throw new ArgumentException("The weather fixture must be a loopback http endpoint.", nameof(api));
        return new WeatherBridge(Path.Combine(userData, "Weather"), offline, api, now ?? (() => DateTime.Now), client);
    }

    static int DaysIn(int y, int m) => DateTime.DaysInMonth(y, m);
    internal static string MonthKey(int y, int m) => $"{y:D4}-{m:D2}";
    static int Day(int y, int m, int d) => (int)(new DateTime(y, m, d) - DateTime.UnixEpoch).TotalDays;
    int Today() { var t = now(); return Day(t.Year, t.Month, t.Day); }

    internal bool IsFinal(int y, int m) => Day(y, m, DaysIn(y, m)) < Today() - FinalDays;

    /// <summary>realweather.js url(): the archive for a month that is over, else the forecast up to `ahead` days ahead; null for the far future.</summary>
    internal Uri? Url(int y, int m)
    {
        int today = Today(), first = Day(y, m, 1), last = Day(y, m, DaysIn(y, m));
        bool fin = IsFinal(y, m);
        if (!fin && first > today + Ahead) return null;
        int end = fin ? last : Math.Min(last, today + Ahead);
        string Date(int n) => DateTime.UnixEpoch.AddDays(n).ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);
        string q = $"latitude={Latitude}&longitude={Longitude}&start_date={Date(first)}&end_date={Date(end)}&hourly={Hourly}" +
                   $"&wind_speed_unit={WindUnit}&timezone={Uri.EscapeDataString(Zone)}";
        return new Uri($"{api ?? (fin ? Archive : Forecast)}?{q}");
    }

    static bool Finite(JsonNode? n, out double v)
    {
        v = double.NaN;
        if (n is not JsonValue value || value.GetValueKind() != JsonValueKind.Number) return false;
        v = value.GetValue<double>();
        return double.IsFinite(v);
    }

    static double Num(JsonNode? n) => Finite(n, out double v) ? v : 0; // JS Number(x) || 0 for numbers and null

    /// <summary>realweather.js parseMonth: null when the body is not the month we asked for.</summary>
    internal static Month? ParseMonth(JsonNode? json, int y, int m)
    {
        if (json?["hourly"] is not JsonObject h || h["time"] is not JsonArray time || h["temperature_2m"] is not JsonArray temp || time.Count < 24) return null;
        int n = DaysIn(y, m) * 24;
        var rec = new Month { Y = y, M = m, T = Fill(n, float.NaN), P = new float[n], S = new float[n], C = Enumerable.Repeat((short)-1, n).ToArray(),
            W = Fill(n, float.NaN), D = Fill(n, float.NaN) };
        string unit = (json["hourly_units"]?["wind_speed_10m"] as JsonValue)?.ToString().ToLowerInvariant() ?? "m/s";
        double toMs = unit.Contains("km") ? 1 / 3.6 : unit.Contains("kn") ? 0.514444 : unit.Contains("mp") ? 0.44704 : 1;
        JsonArray? Arr(string key) => h[key] as JsonArray;
        JsonNode? At(JsonArray? a, int i) => a != null && i < a.Count ? a[i] : null;
        var (precip, rain, snow, code, ws, wd) = (Arr("precipitation"), Arr("rain"), Arr("snowfall"), Arr("weather_code"), Arr("wind_speed_10m"), Arr("wind_direction_10m"));
        int got = 0;
        for (int i = 0; i < time.Count; i++)
        {
            if (time[i] is not JsonValue tv || tv.GetValueKind() != JsonValueKind.String) continue;
            string s = tv.GetValue<string>();
            if (s.Length < 14 || s[4] != '-' || s[7] != '-' || s[10] != 'T' || s[13] != ':' ||
                !int.TryParse(s.AsSpan(0, 4), NumberStyles.None, CultureInfo.InvariantCulture, out int yy) ||
                !int.TryParse(s.AsSpan(5, 2), NumberStyles.None, CultureInfo.InvariantCulture, out int mm) ||
                !int.TryParse(s.AsSpan(8, 2), NumberStyles.None, CultureInfo.InvariantCulture, out int dd) ||
                !int.TryParse(s.AsSpan(11, 2), NumberStyles.None, CultureInfo.InvariantCulture, out int hh)) continue;
            if (yy != y || mm != m) continue;
            int k = (dd - 1) * 24 + hh;
            if (k < 0 || k >= n || !Finite(At(temp, i), out double t)) continue;
            rec.T[k] = (float)t;
            rec.P[k] = (float)Math.Max(Num(At(precip, i)), Num(At(rain, i)));
            rec.S[k] = (float)Math.Max(Num(At(snow, i)), 0);
            rec.C[k] = At(code, i) is JsonValue cv && cv.GetValueKind() == JsonValueKind.Number && cv.TryGetValue(out double cd) && cd == Math.Floor(cd)
                && cd >= short.MinValue && cd <= short.MaxValue ? (short)cd : (short)-1;
            if (Finite(At(ws, i), out double w) && w >= 0 && Finite(At(wd, i), out double d))
            {
                rec.W[k] = (float)(w * toMs);
                rec.D[k] = (float)(((d % 360) + 360) % 360);
            }
            got++;
        }
        return got >= 24 ? rec : null;
    }

    static float[] Fill(int n, float v) => Enumerable.Repeat(v, n).ToArray();

    // The web's cache form (pack, v2): t and w to 0.1 (null where missing), p and s to 0.1, d to whole degrees.
    static double JsRound(double v) => Math.Floor(v + 0.5); // Math.round

    internal static JsonObject Pack(Month rec) => new()
    {
        ["y"] = rec.Y, ["m"] = rec.M,
        ["t"] = new JsonArray(rec.T.Select(v => (JsonNode?)(float.IsNaN(v) ? null : JsRound(v * 10.0) / 10)).ToArray()),
        ["p"] = new JsonArray(rec.P.Select(v => (JsonNode?)(JsRound(v * 10.0) / 10)).ToArray()),
        ["s"] = new JsonArray(rec.S.Select(v => (JsonNode?)(JsRound(v * 10.0) / 10)).ToArray()),
        ["c"] = new JsonArray(rec.C.Select(v => (JsonNode?)(int)v).ToArray()),
        ["w"] = new JsonArray(rec.W.Select(v => (JsonNode?)(float.IsNaN(v) ? null : JsRound(v * 10.0) / 10)).ToArray()),
        ["d"] = new JsonArray(rec.D.Select(v => (JsonNode?)(float.IsNaN(v) ? null : JsRound(v))).ToArray()),
    };

    /// <summary>realweather.js unpack: null when bad; a v1 entry (no w/d) gives NaN wind and NoWind.</summary>
    internal static Month? Unpack(JsonNode? o)
    {
        try
        {
            if (o is not JsonObject obj || !Finite(obj["y"], out double yd) || !Finite(obj["m"], out double md) || md < 1 || md > 12 || yd < 1 || yd > 9999) return null;
            int y = (int)yd, m = (int)md, n = DaysIn(y, m) * 24;
            if (obj["t"] is not JsonArray t || t.Count != n || obj["p"] is not JsonArray p || p.Count != n || obj["s"] is not JsonArray s || s.Count != n ||
                obj["c"] is not JsonArray c || c.Count != n) return null;
            bool wind = obj["w"] is JsonArray w0 && obj["d"] is JsonArray d0 && w0.Count == n && d0.Count == n;
            float F(JsonNode? v) => v == null ? float.NaN : (float)v.GetValue<double>();
            var rec = new Month { Y = y, M = m, T = t.Select(F).ToArray(), P = p.Select(v => (float)(v?.GetValue<double>() ?? 0)).ToArray(),
                S = s.Select(v => (float)(v?.GetValue<double>() ?? 0)).ToArray(), C = c.Select(v => (short)(v?.GetValue<double>() ?? -1)).ToArray(),
                W = wind ? ((JsonArray)obj["w"]!).Select(F).ToArray() : Fill(n, float.NaN), D = wind ? ((JsonArray)obj["d"]!).Select(F).ToArray() : Fill(n, float.NaN),
                NoWind = !wind };
            return rec;
        }
        catch (Exception ex) when (ex is InvalidOperationException or FormatException or OverflowException) { return null; }
    }

    /// <summary>realweather.js hourState.</summary>
    internal static HourState State(Month rec, int k)
    {
        double temp = rec.T[k], p = rec.P[k], s = rec.S[k];
        int c = rec.C[k];
        bool snowy = s > 0.05 || (c >= 71 && c <= 77) || c == 85 || c == 86;
        bool storm = c >= 95;
        int kind = 0;
        if (c == 96 || c == 99) kind = 3;
        else if (snowy) kind = 2;
        else if (p > 0.1 || storm || (c >= 51 && c <= 67) || (c >= 80 && c <= 82)) kind = 1;
        double rain = 0;
        if (kind != 0)
        {
            double amount = kind == 2 ? Math.Max(s / SnowCm, p / RainMm) : p / RainMm;
            rain = Math.Min(1, 0.35 + 0.65 * Math.Min(1, amount));
            if (storm) rain = Math.Max(rain, 0.9);
        }
        double overcast = kind != 0 ? Math.Min(1, rain * 1.3) : Cloud.GetValueOrDefault(c, 0);
        return new HourState(temp, rain, kind, storm && kind != 0, overcast);
    }

    /// <summary>realweather.js hourWind → windsim.js windVector: { x, z } m/s downwind in the scene (x east, z south), or null.</summary>
    internal static (double X, double Z)? Wind(Month rec, int k)
    {
        double w = rec.W[k], d = rec.D[k];
        if (double.IsNaN(w) || double.IsNaN(d)) return null;
        double a = d * Math.PI / 180;
        return (-Math.Sin(a) * w, Math.Cos(a) * w);
    }

    static string N(double v) => v.ToString("R", CultureInfo.InvariantCulture);

    /// <summary>The game's row for hour k (or null without a temperature): RealWeather.at's two hours A (k) and B (the next hour
    /// of the month with data, else A again) and their winds (B's falls back to A's), for BPC_LundenRealWeather to blend.
    /// Fields: A temp, rain, kind, storm, overcast, B temp, rain, kind, storm, overcast, hasWind, A wind x, z, B wind x, z.</summary>
    internal static string? Row(Month rec, int k)
    {
        if (float.IsNaN(rec.T[k])) return null;
        var a = State(rec, k);
        int k1 = k + 1 < rec.T.Length && !float.IsNaN(rec.T[k + 1]) ? k + 1 : k;
        var b = k1 == k ? a : State(rec, k1);
        var wa = Wind(rec, k);
        var wb = k1 == k ? wa : Wind(rec, k1) ?? wa;
        return string.Join(",", N(a.Temp), N(a.Rain), a.Kind, a.Storm ? 1 : 0, N(a.Overcast), N(b.Temp), N(b.Rain), b.Kind, b.Storm ? 1 : 0, N(b.Overcast),
            wa != null ? 1 : 0, N(wa?.X ?? 0), N(wa?.Z ?? 0), N(wb?.X ?? 0), N(wb?.Z ?? 0));
    }

    /// <summary>The string-table key of an hour: W + yyyyMMddHH (the game builds it from the sky's date and whole hour).</summary>
    internal static string Key(int y, int m, int d, int h) => $"W{y:D4}{m:D2}{d:D2}{h:D2}";

    internal static string Table(IEnumerable<Month> recs)
    {
        var text = new StringBuilder("Key,SourceString\n");
        foreach (var rec in recs)
            for (int k = 0; k < rec.T.Length; k++)
                if (Row(rec, k) is { } row) text.Append(PresencePacket.Row(Key(rec.Y, rec.M, k / 24 + 1, k % 24), row));
        return text.ToString();
    }

    long Millis() => (long)(now().ToUniversalTime() - DateTime.UnixEpoch).TotalMilliseconds;

    string CachePath(string key) => Path.Combine(cacheDirectory, key + ".json");

    Cached? ReadCache(string key)
    {
        try
        {
            string path = CachePath(key);
            if (!File.Exists(path) || new FileInfo(path).Length > 4 * ResponseLimit) return null;
            if (JsonNode.Parse(File.ReadAllBytes(path)) is not JsonObject o || Unpack(o["d"]) is not { } rec || !Finite(o["at"], out double at)) return null;
            return new Cached(rec, (long)at, o["final"] is JsonValue f && f.GetValueKind() == JsonValueKind.True);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException or InvalidOperationException) { return null; }
    }

    void WriteCache(string key, Month rec, bool final)
    {
        try
        {
            string path = CachePath(key);
            var o = new JsonObject { ["v"] = 2, ["at"] = Millis(), ["final"] = final, ["d"] = Pack(rec) };
            File.WriteAllText(path + ".tmp", o.ToJsonString());
            File.Move(path + ".tmp", path, overwrite: true);
            foreach (var old in Directory.GetFiles(cacheDirectory, "????-??.json").Order(StringComparer.Ordinal).SkipLast(KeepMonths)) File.Delete(old);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { /* the memory copy still serves this visit */ }
    }

    /// <summary>realweather.js want(): the month from the cache at once, from the network when it is missing or stale.</summary>
    internal async Task Want(int y, int m, bool offline, CancellationToken token)
    {
        string key = MonthKey(y, m);
        if (!months.TryGetValue(key, out var have) && ReadCache(key) is { } c) months[key] = have = c;
        bool final = IsFinal(y, m);
        if (have != null && !have.Rec.NoWind && (have.Final || (!final && Millis() - have.At < Ttl.TotalMilliseconds))) return;
        if (offline || (failed.TryGetValue(key, out var until) && now() < until) || Url(y, m) is not { } url) return;
        Calls++;
        try
        {
            using var response = await http.GetAsync(url, token);
            response.EnsureSuccessStatusCode();
            var rec = ParseMonth(JsonNode.Parse(await response.Content.ReadAsByteArrayAsync(token)), y, m) ?? throw new FormatException("unexpected response");
            months[key] = new Cached(rec, Millis(), final);
            WriteCache(key, rec, final);
            failed.Remove(key);
        }
        catch (Exception ex) when (!token.IsCancellationRequested && ex is HttpRequestException or JsonException or FormatException
                                       or OperationCanceledException or InvalidOperationException)
        {
            failed[key] = now() + Retry; // the game keeps its fallback weather; quiet
        }
    }

    /// <summary>One pass: this month (and near its end the next), then the table of every month in memory.</summary>
    internal async Task Update(bool offline, CancellationToken token)
    {
        var t = now();
        await Want(t.Year, t.Month, offline, token);
        if (t.Day >= DaysIn(t.Year, t.Month) - 1) await Want(t.Month == 12 ? t.Year + 1 : t.Year, t.Month == 12 ? 1 : t.Month + 1, offline, token);
        var keep = months.Keys.Order(StringComparer.Ordinal).TakeLast(3).ToHashSet();
        foreach (var k in months.Keys.Where(k => !keep.Contains(k)).ToArray()) months.Remove(k);
        if (months.Count == 0) return; // nothing to publish: the game keeps its fallback weather
        string table = Table(months.Values.Select(v => v.Rec));
        File.WriteAllText(TablePath + ".tmp", table, CsvEncoding);
        File.Move(TablePath + ".tmp", TablePath, overwrite: true);
    }

    async Task Run(bool offline, CancellationToken token)
    {
        try
        {
            while (true)
            {
                try { await Update(offline, token); }
                catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { }
                await Task.Delay(Refresh, token);
            }
        }
        catch (OperationCanceledException) when (token.IsCancellationRequested) { }
    }

    public async ValueTask DisposeAsync()
    {
        stop.Cancel();
        try { await loop; } catch (OperationCanceledException) when (stop.IsCancellationRequested) { }
        finally
        {
            http.Dispose();
            stop.Dispose();
            try { Directory.Delete(DirectoryPath, recursive: true); }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { }
        }
    }
}
