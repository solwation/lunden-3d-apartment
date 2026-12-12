using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Http.Headers;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2712: the Windows game's authorised manual report through the launcher to the Worker's separate report receiver
// (cloudflare/reports.js), against the local Worker (cloudflare/dev.mjs) only. Without the private code (never in the
// repository) the live test signs in with a session the test mints from the dev Worker's own session secret; set
// LUNDEN_TEST_PRIVATE_CODE to also sign in with the code.
public sealed class ReportBridgeTests
{
    const string Secret = "report-session-secret-for-tests-2712";
    const string AdminToken = "report-admin-token-2712";

    static string Root()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
            if (File.Exists(Path.Combine(dir.FullName, "cloudflare/dev.mjs"))) return dir.FullName;
        throw new FileNotFoundException("cloudflare/dev.mjs is required.");
    }

    // (a 320 x 180 baseline JPEG kept as base64: binary files under unreal/ go to Git LFS)
    static byte[] Fixture() => Convert.FromBase64String(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Fixtures", "report-test.jpg.b64")));

    [Fact]
    public void CodesAndImagesFollowTheWebRules()
    {
        Assert.Equal("ab cd", ReportBridge.NormalizeCode("  /AB   Cd "));
        var jpeg = Fixture();
        Assert.True(ReportBridge.ValidJpeg(jpeg));
        Assert.False(ReportBridge.ValidJpeg(jpeg[..^1])); // no EOI at the end
        Assert.False(ReportBridge.ValidJpeg([.. jpeg, 0]));
        Assert.False(ReportBridge.ValidJpeg("\u0089PNG\r\n\u001a\n"u8.ToArray()));
        Assert.False(ReportBridge.ValidJpeg(new byte[300 * 1024]));
    }

    static string Mint(long expires)
    {
        string data = $"lunden-reports-v1.{expires}.{Convert.ToHexString(RandomNumberGenerator.GetBytes(16)).ToLowerInvariant()}";
        using var mac = new HMACSHA256(Encoding.UTF8.GetBytes(Secret));
        return data + "." + Convert.ToHexString(mac.ComputeHash(Encoding.UTF8.GetBytes(data))).ToLowerInvariant();
    }

    /// <summary>Records every request; fails the first PUT once (a reply lost on the way) when asked.</summary>
    sealed class Recorder(bool loseFirstPut) : DelegatingHandler(new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false })
    {
        internal readonly List<(string Method, string Path, string? Origin, string? Auth, string Body)> Seen = [];
        bool lost;
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            string body = request.Content == null ? "" : await request.Content.ReadAsStringAsync(ct);
            Seen.Add((request.Method.Method, request.RequestUri!.AbsolutePath,
                request.Headers.TryGetValues("Origin", out var o) ? o.Single() : null, request.Headers.Authorization?.Parameter, body));
            var response = await base.SendAsync(request, ct);
            if (loseFirstPut && !lost && request.Method == HttpMethod.Put) { lost = true; throw new HttpRequestException("reply lost"); }
            return response;
        }
    }

    static Dictionary<string, string> Rows(params (string Key, string Value)[] rows) => rows.ToDictionary(r => r.Key, r => r.Value);

    [Fact]
    public async Task ReportsReachTheLocalReceiverOnlyWithASession()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(60));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
        start.Environment["LUNDEN_REPORT_SESSION_SECRET"] = Secret;
        foreach (string a in new[] { "cloudflare/dev.mjs", port.ToString(CultureInfo.InvariantCulture), AdminToken }) start.ArgumentList.Add(a);
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-report-");
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var root = new Uri($"http://127.0.0.1:{port}/");
            var recorder = new Recorder(loseFirstPut: true);
            await using var bridge = ReportBridge.Open(dir.FullName, root, recorder);

            // signed out: a report is refused locally, a wrong code is refused by the receiver
            Assert.Equal("out", await bridge.Handle(Rows(("Packet", "state")), "a", ct));
            Assert.Equal("out", await bridge.Handle(Rows(("Packet", "send\tS1\t0"), ("Text", "x"), ("Name", "Test")), "a", ct));
            Assert.Equal("denied", await bridge.Handle(Rows(("Packet", "login"), ("Code", "fel kod")), "a", ct));
            Assert.Equal("out", await bridge.Handle(Rows(("Packet", "state")), "a", ct));
            string? code = Environment.GetEnvironmentVariable("LUNDEN_TEST_PRIVATE_CODE");
            if (!string.IsNullOrEmpty(code))
                Assert.Equal("in", await bridge.Handle(Rows(("Packet", "login"), ("Code", code)), "a", ct));
            else
                bridge.UseSession(Mint(DateTimeOffset.UtcNow.AddMinutes(30).ToUnixTimeMilliseconds()));
            Assert.Equal("in", await bridge.Handle(Rows(("Packet", "state")), "a", ct));

            // without an image; the first reply is lost, the retry keeps the report id and is stored once
            string text = "Syntetisk felanmälan #2712 \"citat\" \\ snedstreck\nny rad\tflik åäö";
            Assert.Equal("net", await bridge.Handle(Rows(("Packet", "send\tS1\t0"), ("Text", text), ("Name", "Testspelare")), "b", ct));
            Assert.Equal("sent\t0", await bridge.Handle(Rows(("Packet", "send\tS1\t0"), ("Text", text), ("Name", "Testspelare")), "c", ct));
            var puts = recorder.Seen.Where(s => s.Method == "PUT").ToList();
            Assert.Equal(2, puts.Count);
            Assert.Equal(puts[0].Path, puts[1].Path);

            // with the screenshot
            File.WriteAllBytes(Path.Combine(bridge.DirectoryPath, "report-image-S2.jpg"), Fixture());
            Assert.Equal("sent\t1", await bridge.Handle(Rows(("Packet", "send\tS2\t1"), ("Text", "Syntetisk felanmälan med testbild"), ("Name", "Testspelare")), "d", ct));
            Assert.False(File.Exists(Path.Combine(bridge.DirectoryPath, "report-image-S2.jpg")));
            Assert.Equal("image", await bridge.Handle(Rows(("Packet", "send\tS3\t1"), ("Text", "ingen bild"), ("Name", "")), "e", ct));

            // every write names the web origin; the session token goes only with the report, never to the game
            Assert.All(recorder.Seen, s => Assert.Equal("https://solwation.github.io", s.Origin));
            Assert.All(recorder.Seen.Where(s => s.Path == "/report-session"), s => Assert.Null(s.Auth));
            Assert.All(puts, s => Assert.NotNull(s.Auth));

            // what the receiver keeps, read as the importer does (admin token); nothing without it
            using var anonymous = new HttpClient();
            Assert.Equal(HttpStatusCode.Forbidden, (await anonymous.GetAsync(new Uri(root, "reports"), ct)).StatusCode);
            using var admin = new HttpClient();
            admin.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", AdminToken);
            using var stored = JsonDocument.Parse(await admin.GetStringAsync(new Uri(root, "reports"), ct));
            var reports = stored.RootElement.GetProperty("reports").EnumerateArray().ToList();
            Assert.Equal(2, reports.Count);
            var plain = reports.Single(r => !r.TryGetProperty("image", out _));
            Assert.Equal(text, plain.GetProperty("text").GetString());
            Assert.Equal("Testspelare", plain.GetProperty("playerName").GetString());
            var pictured = reports.Single(r => r.TryGetProperty("image", out _));
            Assert.Equal("data:image/jpeg;base64," + Convert.ToBase64String(Fixture()), pictured.GetProperty("image").GetString());
            Assert.Equal(["created", "id", "image", "playerName", "text", "untrusted"], pictured.EnumerateObject().Select(p => p.Name).Order());

            // an expired or forged session: the receiver refuses it and the bridge signs out
            bridge.UseSession(Mint(DateTimeOffset.UtcNow.AddMinutes(30).ToUnixTimeMilliseconds())[..^4] + "0000");
            Assert.Equal("out", await bridge.Handle(Rows(("Packet", "send\tS4\t0"), ("Text", "ogiltig session"), ("Name", "")), "f", ct));
            Assert.Equal("out", await bridge.Handle(Rows(("Packet", "state")), "g", ct));
            bridge.UseSession(Mint(DateTimeOffset.UtcNow.AddMinutes(30).ToUnixTimeMilliseconds()));
            Assert.Equal("out", await bridge.Handle(Rows(("Packet", "logout")), "h", ct));
            Assert.Equal("out", await bridge.Handle(Rows(("Packet", "state")), "i", ct));
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            try { dir.Delete(true); } catch (IOException) { }
        }
    }

    [Fact]
    public async Task TheGameExchangesFilesAndTheCodeFileIsGone()
    {
        var dir = Directory.CreateTempSubdirectory("lunden-report-files-");
        try
        {
            using var reservation = new TcpListener(IPAddress.Loopback, 0); // a port nothing listens on
            reservation.Start();
            int closed = ((IPEndPoint)reservation.LocalEndpoint).Port;
            reservation.Stop();
            await using var bridge = ReportBridge.Open(dir.FullName, new Uri($"http://127.0.0.1:{closed}/"));
            string request = Path.Combine(bridge.DirectoryPath, "report-abc123.csv");
            File.WriteAllText(request, "Key,SourceString\n\"Packet\",\"state\"\n", new UTF8Encoding(true));
            string reply = Path.Combine(bridge.DirectoryPath, "reply-abc123.csv");
            for (int i = 0; i < 100 && !File.Exists(reply); i++) await Task.Delay(50);
            using (var stream = TestFiles.Open(reply)) Assert.Equal("out", PresencePacket.Read(stream));
            Assert.False(File.Exists(request));
            File.WriteAllText(Path.Combine(bridge.DirectoryPath, "report-code1.csv"),
                "Key,SourceString\n\"Packet\",\"login\"\n\"Code\",\"fel kod\"\n", new UTF8Encoding(true));
            string second = Path.Combine(bridge.DirectoryPath, "reply-code1.csv");
            for (int i = 0; i < 200 && !File.Exists(second); i++) await Task.Delay(50);
            using (var stream = TestFiles.Open(second)) Assert.Equal("net", PresencePacket.Read(stream)); // (no receiver)
            Assert.False(File.Exists(Path.Combine(bridge.DirectoryPath, "report-code1.csv")));
        }
        finally { try { dir.Delete(true); } catch (IOException) { } }
    }

    /// <summary>Fails the next PUT after the receiver took it (a reply lost on the way) while a "drop-next" file exists.</summary>
    sealed class Harness(string directory) : DelegatingHandler(new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false })
    {
        internal readonly List<object> Seen = [];
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            var response = await base.SendAsync(request, ct);
            string drop = Path.Combine(directory, "drop-next");
            bool lose = request.Method == HttpMethod.Put && File.Exists(drop);
            Seen.Add(new { method = request.Method.Method, path = request.RequestUri!.AbsolutePath,
                origin = request.Headers.TryGetValues("Origin", out var o) ? o.Single() : null,
                bearer = request.Headers.Authorization != null, status = (int)response.StatusCode, replyLost = lose,
                headers = request.Headers.Select(h => h.Key).Concat(request.Content?.Headers.Select(h => h.Key) ?? []).Order().ToArray() });
            if (lose) { File.Delete(drop); throw new HttpRequestException("reply lost"); }
            return response;
        }
    }

    // Opt-in (LUNDEN_TEST_REPORT_HARNESS=<a directory the Windows editor can reach>): the launcher's real ReportBridge
    // and a local Worker serve the game's report dialog in PIE (tools/unreal-engine/tests/test_report.py), which writes
    // "done" and "expected.json" when it is through; this side writes "receipt.json" (what the receiver keeps).
    [Fact]
    public async Task ServesTheGameDialogInPie()
    {
        string? dir = Environment.GetEnvironmentVariable("LUNDEN_TEST_REPORT_HARNESS");
        if (string.IsNullOrEmpty(dir)) return;
        using var deadline = new CancellationTokenSource(TimeSpan.FromMinutes(25));
        var ct = deadline.Token;
        foreach (string old in new[] { "ready", "done", "expected.json", "receipt.json", "drop-next" }) File.Delete(Path.Combine(dir, old));
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
        start.Environment["LUNDEN_REPORT_SESSION_SECRET"] = Secret;
        foreach (string a in new[] { "cloudflare/dev.mjs", port.ToString(CultureInfo.InvariantCulture), AdminToken }) start.ArgumentList.Add(a);
        using var worker = Process.Start(start)!;
        try
        {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var root = new Uri($"http://127.0.0.1:{port}/");
            var harness = new Harness(dir);
            string bridgeDir = Path.Combine(dir, "bridge");
            await using (var bridge = ReportBridge.OpenIn(bridgeDir, root, harness))
            {
                File.WriteAllText(Path.Combine(dir, "ready"), "ready");
                while (!File.Exists(Path.Combine(dir, "done"))) await Task.Delay(500, ct);
                Assert.Empty(Directory.EnumerateFiles(bridgeDir, "report-*.csv")); // the code and every request are gone
            }
            using var admin = new HttpClient();
            admin.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", AdminToken);
            using var stored = JsonDocument.Parse(await admin.GetStringAsync(new Uri(root, "reports"), ct));
            using var anonymous = new HttpClient();
            int without = (int)(await anonymous.GetAsync(new Uri(root, "reports"), ct)).StatusCode;
            var reports = stored.RootElement.GetProperty("reports").EnumerateArray().Select(r => new {
                id = r.GetProperty("id").GetString(), text = r.GetProperty("text").GetString(), playerName = r.GetProperty("playerName").GetString(),
                fields = r.EnumerateObject().Select(p => p.Name).Order().ToArray(),
                image = r.TryGetProperty("image", out var i) ? new { bytes = Convert.FromBase64String(i.GetString()!["data:image/jpeg;base64,".Length..]).Length,
                    sha256 = Convert.ToHexString(SHA256.HashData(Convert.FromBase64String(i.GetString()!["data:image/jpeg;base64,".Length..]))).ToLowerInvariant() } : null,
            }).ToList();
            // keep the screenshot the receiver holds beside the receipt, to look at
            foreach (var r in stored.RootElement.GetProperty("reports").EnumerateArray())
                if (r.TryGetProperty("image", out var i))
                    File.WriteAllBytes(Path.Combine(dir, "received-image.jpg"), Convert.FromBase64String(i.GetString()!["data:image/jpeg;base64,".Length..]));
            var expected = JsonSerializer.Deserialize<string[]>(File.ReadAllText(Path.Combine(dir, "expected.json")))!;
            File.WriteAllText(Path.Combine(dir, "receipt.json"), JsonSerializer.Serialize(new { reports, requests = harness.Seen, readWithoutAdmin = without },
                new JsonSerializerOptions { WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping }));
            Assert.Equal(expected.Order(), reports.Select(r => r.text!).Order());
            Assert.Equal(403, without);
        }
        finally
        {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
        }
    }
}
