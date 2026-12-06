using System.Globalization;
using System.Text.Json.Nodes;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2609: the launcher's snow cover against the web's own answers (tools/unreal-engine/tests/snow-cover-fixture.mjs runs
// src/snowcover.js's SnowCover on src/realweather.js rawAt for the same two Open-Meteo months and writes
// Fixtures/snow-2609/expected.json).
public sealed class SnowCoverTests
{
    static readonly string Dir = Path.Combine(AppContext.BaseDirectory, "Fixtures", "snow-2609");
    static readonly TimeZoneInfo Stockholm = TimeZoneInfo.FindSystemTimeZoneById("Europe/Stockholm");

    static WeatherBridge.Month Month(int m) =>
        WeatherBridge.ParseMonth(JsonNode.Parse(File.ReadAllText(Path.Combine(Dir, $"open-meteo-2026-{m:D2}.json"))), 2026, m)!;

    internal static Dictionary<string, double[]> Rows(string table) => table.Split('\n').Skip(1).Where(l => l.Length > 0)
        .Select(l => l.Split("\",\"")).ToDictionary(p => p[0].Trim('"'),
            p => p[1].TrimEnd('\r', '"').Split(',').Select(s => double.Parse(s, CultureInfo.InvariantCulture)).ToArray());

    [Fact]
    public void TableCoverIsTheWebsSnowCover()
    {
        var expected = (JsonObject)JsonNode.Parse(File.ReadAllText(Path.Combine(Dir, "expected.json")))!;
        var p = expected["snowCover"]!;
        Assert.Equal(WeatherBridge.SnowCover.Full, p["full"]!.GetValue<double>());
        Assert.Equal(WeatherBridge.SnowCover.Max, p["max"]!.GetValue<double>());
        Assert.Equal(WeatherBridge.SnowCover.Melt, p["melt"]!.GetValue<double>());
        Assert.Equal(WeatherBridge.SnowCover.RainMelt, p["rain"]!.GetValue<double>());
        Assert.Equal(WeatherBridge.SnowCover.Spin, p["spin"]!.GetValue<int>());
        string table = WeatherBridge.Table([Month(1), Month(2)], Stockholm);
        // the game-side fixture (tools/unreal-engine/tests/snow_cover_check.py); LUNDEN_SNOW_WRITE=<path> rewrites it
        if (Environment.GetEnvironmentVariable("LUNDEN_SNOW_WRITE") is { Length: > 0 } target) File.WriteAllText(target, table, new System.Text.UTF8Encoding(true));
        Assert.Equal(table, File.ReadAllText(Path.Combine(Dir, "weather.csv")));
        var rows = Rows(table);
        int compared = 0, partial = 0;
        foreach (var node in (JsonArray)expected["covers"]!)
        {
            int m = node!["m"]!.GetValue<int>(), d = node["d"]!.GetValue<int>(), h = node["hour"]!.GetValue<int>();
            bool real = node["real"]!.GetValue<bool>();
            string key = WeatherBridge.Key(2026, m, d, h);
            Assert.Equal(real, rows.ContainsKey(key));
            if (!real) continue;
            Assert.Equal(16, rows[key].Length);
            double want = node["cover"]!.GetValue<double>();
            Assert.True(Math.Abs(want - rows[key][15]) <= 1e-5, $"{key}: cover {rows[key][15]} != web {want}");
            compared++;
            if (want > 0 && want < 1) partial++;
        }
        Assert.True(compared >= 150 && partial >= 10, $"{compared} samples, {partial} partial");
    }

    [Fact]
    public void WithoutTheEarlierMonthTheSpinUpSkipsItsHours()
    {
        // February alone: the snow of late January is unknown, as in the web with only that month in memory
        var rows = Rows(WeatherBridge.Table([Month(2)], Stockholm));
        Assert.Equal(0, rows[WeatherBridge.Key(2026, 2, 3, 12)][15]);
        Assert.True(rows[WeatherBridge.Key(2026, 2, 18, 12)][15] > 0.4);
    }

    [Fact]
    public void StepIsSnowStep()
    {
        Assert.Equal(1.5, WeatherBridge.SnowCover.Step(1, -2, 0.5, 3), 12);
        Assert.Equal(1 - 0.12 * 2 - 0.1 * 3 * 2, WeatherBridge.SnowCover.Step(1, 2, 0, 3), 12);
        Assert.Equal(0, WeatherBridge.SnowCover.Step(0.1, 5, 0, 0));
        Assert.Equal(40, WeatherBridge.SnowCover.Step(39.5, -1, 2, 0));
    }
}
