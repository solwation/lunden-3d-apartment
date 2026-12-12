using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Http.Headers;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2711: the launcher's bounded Windows diagnostics on the Worker's `unreal-windows` contract (cloudflare/crash.js
// nativeReport): exactly six technical fields, a fresh sig per event and the same sig on every retry, kept while the
// receiver cannot be reached, dropped when refused as invalid, and nothing for a clean exit.
public sealed class CrashReportsTests
{
    static readonly string[] Fields = ["client", "typ", "kind", "build", "sig", "uptimeSec"];

    static string Root()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
            if (File.Exists(Path.Combine(dir.FullName, "cloudflare/dev.mjs"))) return dir.FullName;
        throw new FileNotFoundException("cloudflare/dev.mjs is required.");
    }

    [Fact]
    public void ExitsBecomeContractReports()
    {
        Assert.Null(CrashReport.FromExit(0, TimeSpan.FromSeconds(2), "0.2.18", 8)); // a clean exit reports nothing
        Assert.Null(CrashReport.FromExit(1, TimeSpan.FromSeconds(2), "dev", 8)); // nor does a version outside the contract
        var start = CrashReport.FromExit(1, TimeSpan.FromSeconds(3.9), "0.2.18", 8)!;
        Assert.Equal(("startup-exit", 3, "0.2.18"), (start.Kind, start.UptimeSec, start.Build));
        var game = CrashReport.FromExit(-1073741819, TimeSpan.FromMinutes(12), "0.2.18", 8)!;
        Assert.Equal(("game-exit", 720), (game.Kind, game.UptimeSec));
        Assert.Equal(86400, CrashReport.FromExit(3, TimeSpan.FromDays(3), "0.2.18", 8)!.UptimeSec);
        Assert.NotEqual(start.Sig, game.Sig);
        Assert.Matches("^[a-f0-9]{32}$", start.Sig);
        using var payload = JsonDocument.Parse(game.Payload());
        Assert.Equal(Fields, payload.RootElement.EnumerateObject().Select(p => p.Name));
        Assert.Equal("unreal-windows", payload.RootElement.GetProperty("client").GetString());
        Assert.Equal("fel", payload.RootElement.GetProperty("typ").GetString());
        Assert.Equal(720, payload.RootElement.GetProperty("uptimeSec").GetInt32());
        Assert.DoesNotContain("1073741819", game.Payload()); // the exit code itself stays on the computer
    }

    [Fact]
    public void OnlyLoopbackTestReceivers()
    {
        var dir = Directory.CreateTempSubdirectory("lunden-crash-");
        try {
            foreach (string bad in new[] { "https://lunden-l1007.olw.workers.dev/", "http://example.com/", "http://127.0.0.1:9/crash" })
                Assert.Throws<ArgumentException>(() => new CrashReports(dir.FullName, new Uri(bad)));
            _ = new CrashReports(dir.FullName, new Uri("http://127.0.0.1:9/"));
        }
        finally { dir.Delete(true); }
    }

    sealed class Scripted(Func<HttpRequestMessage, string, HttpResponseMessage> answer) : HttpMessageHandler
    {
        internal readonly List<(HttpRequestMessage Request, string Body)> Seen = [];
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            string body = request.Content == null ? "" : await request.Content.ReadAsStringAsync(ct);
            Seen.Add((request, body));
            return answer(request, body);
        }
    }

    [Fact]
    public async Task RetriesKeepTheSameSigAndRefusalsAreDropped()
    {
        var dir = Directory.CreateTempSubdirectory("lunden-crash-");
        try {
            int round = 0;
            var handler = new Scripted((_, _) => round switch {
                0 => throw new HttpRequestException("offline"),
                1 => new HttpResponseMessage(HttpStatusCode.ServiceUnavailable),
                _ => new HttpResponseMessage(HttpStatusCode.OK) { Content = new StringContent("{\"ok\":true}") },
            });
            var reports = new CrashReports(dir.FullName, new Uri("http://127.0.0.1:9/"), handler);
            var report = CrashReport.FromExit(1, TimeSpan.FromSeconds(2), "0.2.18", 8)!;
            reports.Add(report);
            Assert.Equal(["unreachable"], await reports.Flush(TimeSpan.FromSeconds(2)));
            round = 1;
            Assert.StartsWith("503", (await reports.Flush(TimeSpan.FromSeconds(2)))[0]);
            Assert.Equal(2, reports.Pending()[0].Attempts);
            round = 2;
            Assert.StartsWith("200", (await reports.Flush(TimeSpan.FromSeconds(2)))[0]);
            Assert.Empty(reports.Pending());
            Assert.Equal(3, handler.Seen.Count);
            Assert.All(handler.Seen, s => {
                Assert.Equal(report.Payload(), s.Body); // the same six fields and sig every time
                Assert.Equal(new Uri("http://127.0.0.1:9/crash"), s.Request.RequestUri);
                Assert.Empty(s.Request.Headers.UserAgent); // nothing about the computer in the headers
                Assert.False(s.Request.Headers.Contains("Cookie"));
            });

            // a refused report (400) is not retried; after MaxAttempts unreachable tries it is given up
            var refused = new CrashReports(dir.FullName, new Uri("http://127.0.0.1:9/"),
                new Scripted((_, _) => new HttpResponseMessage(HttpStatusCode.BadRequest)));
            refused.Add(CrashReport.FromExit(1, TimeSpan.FromSeconds(2), "0.2.18", 8)!);
            await refused.Flush(TimeSpan.FromSeconds(2));
            Assert.Empty(refused.Pending());
            var gone = new CrashReports(dir.FullName, new Uri("http://127.0.0.1:9/"), new Scripted((_, _) => throw new HttpRequestException("offline")));
            gone.Add(CrashReport.FromExit(1, TimeSpan.FromSeconds(2), "0.2.18", 8)!);
            for (int i = 0; i < CrashReports.MaxAttempts; i++) await gone.Flush(TimeSpan.FromSeconds(1));
            Assert.Empty(gone.Pending());
            // at most MaxPending are kept, the newest
            for (int i = 0; i < CrashReports.MaxPending + 3; i++) gone.Add(CrashReport.FromExit(1, TimeSpan.FromSeconds(i), "0.2.18", 8)!);
            Assert.Equal(CrashReports.MaxPending, gone.Pending().Count);
            Assert.Equal(CrashReports.MaxPending + 2, gone.Pending()[^1].UptimeSec);
        }
        finally { dir.Delete(true); }
    }

    [Fact]
    public async Task TheLocalWorkerStoresOnlyTheContractFields()
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(40));
        var ct = deadline.Token;
        using var reservation = new TcpListener(IPAddress.Loopback, 0);
        reservation.Start();
        int port = ((IPEndPoint)reservation.LocalEndpoint).Port;
        reservation.Stop();
        var start = new ProcessStartInfo("node") { WorkingDirectory = Root(), UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true };
        start.Environment["LUNDEN_DEV_LOOPBACK"] = "1";
        foreach (string a in new[] { "cloudflare/dev.mjs", port.ToString(CultureInfo.InvariantCulture), "crashtesttoken" }) start.ArgumentList.Add(a);
        using var worker = Process.Start(start)!;
        var dir = Directory.CreateTempSubdirectory("lunden-crash-live-");
        try {
            Assert.Contains("localhost", await worker.StandardOutput.ReadLineAsync(ct));
            var root = new Uri($"http://127.0.0.1:{port}/");
            var reports = new CrashReports(dir.FullName, root);
            var report = CrashReport.FromExit(1, TimeSpan.FromSeconds(4), "0.2.18", 8)!;
            reports.Add(report);
            var first = await reports.Flush(TimeSpan.FromSeconds(10));
            Assert.Matches("^200 .*\"id\"", first[0]);
            // a retry of the same event (say the answer was lost): counted once
            reports.Add(report);
            Assert.Matches("^200 .*\"dup\":true", (await reports.Flush(TimeSpan.FromSeconds(10)))[0]);
            using var http = new HttpClient();
            http.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", "crashtesttoken");
            string id = JsonDocument.Parse(first[0][4..]).RootElement.GetProperty("id").GetString()!;
            using var stored = JsonDocument.Parse(await http.GetStringAsync(new Uri(root, "crash/" + id), ct));
            Assert.Equal([.. Fields, "received"], stored.RootElement.EnumerateObject().Select(p => p.Name));
            using var list = JsonDocument.Parse(await new HttpClient().GetStringAsync(new Uri(root, "crash/public"), ct));
            var shown = list.RootElement.EnumerateArray().Single();
            Assert.Equal("Windows Unreal", shown.GetProperty("device").GetString());
            Assert.False(shown.TryGetProperty("sig", out _));
            Assert.Equal(1, shown.GetProperty("count").GetInt32());
        }
        finally {
            if (!worker.HasExited) worker.Kill(entireProcessTree: true);
            await worker.WaitForExitAsync();
            dir.Delete(true);
        }
    }
}
