using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2608: the launcher's real weather against the web's own answers (tools/unreal-engine/tests/real-weather-fixture.mjs
// runs src/realweather.js on the same Open-Meteo body and writes Fixtures/weather-2608/expected.json).
public sealed class WeatherBridgeTests
{
    static readonly string Dir = Path.Combine(AppContext.BaseDirectory, "Fixtures", "weather-2608");
    static string Body => File.ReadAllText(Path.Combine(Dir, "open-meteo-2026-01.json"));
    static JsonObject Expected => (JsonObject)JsonNode.Parse(File.ReadAllText(Path.Combine(Dir, "expected.json")))!;

    /// <summary>What BPC_LundenRealWeather does with one table row (RealWeather.at's blend), for the C#-side comparison.</summary>
    internal static (double Temp, double Rain, int Kind, bool Storm, double Overcast, (double X, double Z)? Wind) Blend(string row, double hour)
    {
        double[] v = row.Split(',').Select(s => double.Parse(s, CultureInfo.InvariantCulture)).ToArray();
        double f = hour - Math.Min(23, Math.Floor(hour));
        double Lerp(double a, double b) => a + (b - a) * f;
        double rain = Lerp(v[1], v[6]);
        int pick = rain <= 0.01 ? -1 : v[2] == 0 ? 1 : v[7] == 0 ? 0 : (1 - f) * v[1] >= f * v[6] ? 0 : 1;
        return (Lerp(v[0], v[5]), rain, pick < 0 ? 0 : (int)v[2 + 5 * pick], pick >= 0 && v[3 + 5 * pick] != 0, Lerp(v[4], v[9]),
            v[10] != 0 ? (Lerp(v[11], v[13]), Lerp(v[12], v[14])) : null);
    }

    // #2824: the table prints twelve significant digits, so a row is the web's answer within 1e-9, not to the last bit.
    static void Near(double want, double got) => Assert.True(Math.Abs(want - got) <= 1e-9, $"{got} != web {want}");

    static void Compare(WeatherBridge.Month rec, JsonArray expected)
    {
        int compared = 0;
        foreach (var node in expected)
        {
            var e = node is JsonObject o && o.ContainsKey("hour") ? o : null;
            int d = e?["d"]!.GetValue<int>() ?? 0;
            double hour = e?["hour"]!.GetValue<double>() ?? 0;
            int k = (d - 1) * 24 + (int)Math.Min(23, Math.Floor(hour));
            string? row = WeatherBridge.Row(rec, k);
            Assert.Equal(e!["real"]!.GetValue<bool>(), row != null);
            if (row == null) continue;
            var got = Blend(row, hour);
            Near(e["temp"]!.GetValue<double>(), got.Temp);
            Near(e["rain"]!.GetValue<double>(), got.Rain);
            Assert.Equal(e["kind"]!.GetValue<int>(), got.Kind);
            Assert.Equal(e["storm"]!.GetValue<bool>(), got.Storm);
            Near(e["overcast"]!.GetValue<double>(), got.Overcast);
            if (e["wind"] is JsonObject w)
            {
                Assert.NotNull(got.Wind);
                Near(w["x"]!.GetValue<double>(), got.Wind!.Value.X);
                Near(w["z"]!.GetValue<double>(), got.Wind!.Value.Z);
            }
            else Assert.Null(got.Wind);
            compared++;
        }
        Assert.True(compared >= 30, $"only {compared} samples with data");
    }

    [Fact]
    public void TheSameSeriesGivesTheWebsTemperatureKindStrengthCloudAndWind()
    {
        var rec = WeatherBridge.ParseMonth(JsonNode.Parse(Body), 2026, 1);
        Assert.NotNull(rec);
        var expected = Expected;
        Compare(rec!, (JsonArray)expected["fresh"]!);
        // after a restart: the web's cache form, written and read back
        var restored = WeatherBridge.Unpack(JsonNode.Parse(WeatherBridge.Pack(rec!).ToJsonString()));
        Assert.NotNull(restored);
        var restart = new JsonArray(((JsonArray)expected["fresh"]!).Zip((JsonArray)expected["restart"]!).Select(p =>
        {
            var o = (JsonObject)p.First!.DeepClone();
            if (p.Second is JsonObject r) foreach (var (key, value) in r) o[key] = value?.DeepClone();
            return (JsonNode?)o;
        }).ToArray());
        Compare(restored!, restart);
    }

    /// <summary>The committed game-side fixture (read by tools/unreal-engine/tests/real_weather_check.py) is this code's table for
    /// the fixture month; LUNDEN_WEATHER_WRITE=&lt;path&gt; rewrites it.</summary>
    [Fact]
    public void CommittedGameTableIsTheLaunchersTable()
    {
        string table = WeatherBridge.Table([WeatherBridge.ParseMonth(JsonNode.Parse(Body), 2026, 1)!]);
        if (Environment.GetEnvironmentVariable("LUNDEN_WEATHER_WRITE") is { Length: > 0 } target) File.WriteAllText(target, table, new UTF8Encoding(true));
        Assert.Equal(table, File.ReadAllText(Path.Combine(Dir, "weather.csv")));
    }

    [Fact]
    public async Task RequestsExactlyTheWebsUrl()
    {
        string profile = Directory.CreateTempSubdirectory("lunden-weather-url-").FullName;
        try
        {
            var bridge = WeatherBridge.Open(profile, offline: true, now: () => new DateTime(2026, 2, 20, 12, 0, 0));
            Assert.Equal(Expected["url"]!.GetValue<string>(), bridge.Url(2026, 1)!.AbsoluteUri);
            Assert.StartsWith("https://api.open-meteo.com/v1/forecast?latitude=55.685&longitude=13.181&start_date=2026-02-01&end_date=2026-02-26&",
                bridge.Url(2026, 2)!.AbsoluteUri);
            Assert.Null(bridge.Url(2026, 4));
            await bridge.DisposeAsync();
        }
        finally { Directory.Delete(profile, true); }
    }

    [Theory]
    [InlineData("{\"hourly\":{\"time\":[],\"temperature_2m\":[]}}")]
    [InlineData("{\"error\":true,\"reason\":\"bad\"}")]
    [InlineData("<html>not json</html>")]
    public void MalformedBodiesAreRejected(string text)
    {
        JsonNode? json = null;
        try { json = JsonNode.Parse(text); } catch (JsonException) { }
        Assert.Null(WeatherBridge.ParseMonth(json, 2026, 1));
        // the wrong month is not this month
        Assert.Null(WeatherBridge.ParseMonth(JsonNode.Parse(Body), 2026, 2));
    }

    static async Task<string> Serve(TcpListener listener, string status, string body, CancellationToken token)
    {
        using var client = await listener.AcceptTcpClientAsync(token);
        await using var stream = client.GetStream();
        using var reader = new StreamReader(stream, leaveOpen: true);
        string request = await reader.ReadLineAsync(token) ?? "";
        var headers = new List<string>();
        string? line;
        while (!string.IsNullOrEmpty(line = await reader.ReadLineAsync(token))) headers.Add(line);
        byte[] data = Encoding.UTF8.GetBytes(body);
        await stream.WriteAsync(Encoding.ASCII.GetBytes(
            $"HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {data.Length}\r\nConnection: close\r\n\r\n"), token);
        await stream.WriteAsync(data, token);
        return request + "\n" + string.Join("\n", headers);
    }

    static async Task<string?> Table(WeatherBridge bridge, CancellationToken token, int waitMs = 4000)
    {
        for (int t = 0; t < waitMs; t += 20)
        {
            if (File.Exists(bridge.TablePath)) return File.ReadAllText(bridge.TablePath);
            await Task.Delay(20, token);
        }
        return null;
    }

    [Fact]
    public async Task FetchesCachesAndKeepsTheFallbackOnErrorsAndBadBodies()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        var token = deadline.Token;
        using var listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        var api = new Uri($"http://127.0.0.1:{((IPEndPoint)listener.LocalEndpoint).Port}/v1/forecast");
        var clock = () => new DateTime(2026, 1, 14, 10, 0, 0);
        var profile = Directory.CreateTempSubdirectory("lunden-weather-test-");
        try
        {
            // an HTTP error and a malformed body: no table (the game keeps its fallback weather), nothing cached
            foreach (var (status, body) in new[] { ("500 Internal Server Error", "{}"), ("200 OK", "{\"hourly\":{\"time\":[\"x\"]}}"), ("200 OK", "<html>") })
            {
                Task<string> served = Serve(listener, status, body, token);
                await using (var launch = WeatherBridge.Open(profile.FullName, offline: false, api, clock))
                {
                    await served;
                    Assert.Null(await Table(launch, token, 600));
                }
            }
            Assert.Empty(Directory.GetFiles(Path.Combine(profile.FullName, "Weather", "Months")));

            // the real body: the table and the cache; the request carries only the web's query and no cookie/referrer/agent
            Task<string> request = Serve(listener, "200 OK", Body, token);
            string first;
            await using (var launch = WeatherBridge.Open(profile.FullName, offline: false, api, clock))
            {
                Assert.StartsWith("-LundenWeatherBridge=", launch.GameArgument);
                string sent = await request;
                Assert.StartsWith("GET /v1/forecast?latitude=55.685&longitude=13.181&start_date=2026-01-01&end_date=2026-01-20&hourly=" +
                                  WeatherBridge.Hourly + "&wind_speed_unit=ms&timezone=Europe%2FStockholm HTTP/1.1", sent);
                foreach (string header in new[] { "Cookie", "Referer", "User-Agent" })
                    Assert.DoesNotContain(header + ":", sent, StringComparison.OrdinalIgnoreCase);
                first = (await Table(launch, token))!;
                Assert.NotNull(first);
                using var stream = TestFiles.Open(launch.TablePath);
                string? row = PresencePacket.Read(stream, "W2026011413");
                Assert.NotNull(row);
                Assert.Equal(3, Blend(row!, 13.0).Kind); // hail
            }
            Assert.Single(Directory.GetFiles(Path.Combine(profile.FullName, "Weather", "Months")));

            // a restart without network (no response): the cached month still publishes the same table
            // (the cache holds the web's rounded form, so the table is that of pack → unpack, as on the web after a reload)
            listener.Stop();
            var parsed = WeatherBridge.ParseMonth(JsonNode.Parse(Body), 2026, 1)!;
            Assert.Equal(WeatherBridge.Table([parsed]), first);
            string cached = WeatherBridge.Table([WeatherBridge.Unpack(JsonNode.Parse(WeatherBridge.Pack(parsed).ToJsonString()))!]);
            await using (var launch = WeatherBridge.Open(profile.FullName, offline: false, api, clock))
                Assert.Equal(cached, await Table(launch, token));
            await using (var launch = WeatherBridge.Open(profile.FullName, offline: true, api, clock))
                Assert.Equal(cached, await Table(launch, token));
            // no response and no cache: no table
            await using (var launch = WeatherBridge.Open(Path.Combine(profile.FullName, "fresh"), offline: false, api, clock))
                Assert.Null(await Table(launch, token, 1500));
        }
        finally { profile.Delete(recursive: true); }
    }

    /// <summary>Opt-in (LUNDEN_WEATHER_LIVE=1): one real request to Open-Meteo through the launcher's own code for today's month.</summary>
    [Fact]
    public async Task LiveFetchPublishesTodaysHours()
    {
        if (Environment.GetEnvironmentVariable("LUNDEN_WEATHER_LIVE") != "1") return;
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(60));
        var profile = Directory.CreateTempSubdirectory("lunden-weather-live-");
        try
        {
            await using var launch = WeatherBridge.Open(profile.FullName, offline: false);
            string? table = await Table(launch, deadline.Token, 45000);
            Assert.NotNull(table);
            var t = DateTime.Now;
            using var stream = TestFiles.Open(launch.TablePath);
            string? row = PresencePacket.Read(stream, WeatherBridge.Key(t.Year, t.Month, t.Day, t.Hour));
            Assert.NotNull(row);
            var now = Blend(row!, t.Hour + t.Minute / 60.0);
            Console.WriteLine($"LIVE {t:yyyy-MM-dd HH:mm} rows={table!.Count(c => c == '\n') - 1} temp={now.Temp:F1} rain={now.Rain:F2} kind={now.Kind} " +
                              $"storm={now.Storm} overcast={now.Overcast:F2} wind={(now.Wind is { } w ? Math.Sqrt(w.X * w.X + w.Z * w.Z).ToString("F1") : "-")}");
        }
        finally { profile.Delete(recursive: true); }
    }
}
