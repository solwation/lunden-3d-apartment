using System.Globalization;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Lunden.Launcher;

// #2711: the Windows game's bounded diagnostics on the Worker's verified `unreal-windows` contract (#2360,
// cloudflare/crash.js nativeReport): when the game process ends with a nonzero exit code the launcher records one report
// of exactly six technical fields and sends it to /crash. Nothing else leaves the computer: no name, player id, log,
// file path, dump, exit code, hardware or free text. `sig` is a fresh random 32-hex value per event; a retry sends the same
// one, so the Worker counts it once. The consent path (decided here, overturnable): clear notice in the Windows privacy
// text before Play, technical fields only, never sent with --offline (kept and sent on the next online start), and
// --no-crash-reports turns recording and sending off. Linux launchers do not report: the contract is Windows-only.
internal sealed record CrashReport(string Kind, string Build, string Sig, int UptimeSec, int Attempts = 0)
{
    internal const string Client = "unreal-windows";
    static readonly Regex Version = new(@"^\d{1,3}\.\d{1,3}\.\d{1,3}$", RegexOptions.CultureInvariant);
    static readonly Regex Hex = new("^[a-f0-9]{32}$", RegexOptions.CultureInvariant);

    /// <summary>The contract's fields only, in the Worker's order. Nothing else is serialized.</summary>
    internal string Payload() => JsonSerializer.Serialize(new Dictionary<string, object>
    {
        ["client"] = Client, ["typ"] = "fel", ["kind"] = Kind, ["build"] = Build, ["sig"] = Sig, ["uptimeSec"] = UptimeSec,
    });

    internal bool Valid => Kind is "startup-exit" or "game-exit" && Version.IsMatch(Build) && Hex.IsMatch(Sig) &&
                           UptimeSec is >= 0 and <= 86400 && Attempts is >= 0 and < CrashReports.MaxAttempts;

    /// <summary>A nonzero exit becomes a report: within the launcher's first-start window a failed start, later a failed game.
    /// A clean exit (0) or an unknown version reports nothing.</summary>
    internal static CrashReport? FromExit(int exitCode, TimeSpan uptime, string appVersion, int startWindowSeconds)
    {
        if (exitCode == 0 || !Version.IsMatch(appVersion)) return null;
        int seconds = (int)Math.Clamp(Math.Floor(uptime.TotalSeconds), 0, 86400);
        return new(seconds < startWindowSeconds ? "startup-exit" : "game-exit", appVersion,
            Convert.ToHexString(RandomNumberGenerator.GetBytes(16)).ToLowerInvariant(), seconds);
    }
}

/// <summary>The pending reports (at most <see cref="MaxPending"/>, in the launcher's user directory) and their delivery.</summary>
internal sealed class CrashReports
{
    internal const int MaxPending = 5, MaxAttempts = 5;
    internal static readonly Uri Worker = new("https://lunden-l1007.olw.workers.dev/crash");
    readonly string file;
    readonly Uri endpoint;
    readonly HttpMessageHandler? handler;

    internal CrashReports(string userData, Uri? testWorker = null, HttpMessageHandler? handler = null)
    {
        if (testWorker != null && (!testWorker.IsAbsoluteUri || testWorker.Scheme != "http" || !testWorker.IsLoopback ||
            testWorker.AbsolutePath != "/" || testWorker.UserInfo.Length != 0 || testWorker.Query.Length != 0 || testWorker.Fragment.Length != 0))
            throw new ArgumentException("The crash receiver fixture must be a loopback Worker root.", nameof(testWorker));
        file = Path.Combine(userData, "crash-reports.json");
        endpoint = testWorker == null ? Worker : new Uri(testWorker, "crash");
        this.handler = handler;
    }

    internal IReadOnlyList<CrashReport> Pending()
    {
        try {
            if (!File.Exists(file) || new FileInfo(file).Length > 16 * 1024) return [];
            var rows = JsonSerializer.Deserialize<List<CrashReport>>(File.ReadAllText(file)) ?? [];
            return rows.Where(r => r is { Kind: not null, Build: not null, Sig: not null } && r.Valid).Take(MaxPending).ToList();
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException) { return []; }
    }

    void Save(IReadOnlyList<CrashReport> rows)
    {
        try {
            if (rows.Count == 0) { File.Delete(file); return; }
            Directory.CreateDirectory(Path.GetDirectoryName(file)!);
            string temporary = file + ".tmp";
            File.WriteAllText(temporary, JsonSerializer.Serialize(rows));
            File.Move(temporary, file, true);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) {
            Console.Error.WriteLine("Felrapporten kunde inte sparas lokalt.");
        }
    }

    /// <summary>Keeps a new report (the newest <see cref="MaxPending"/> are kept).</summary>
    internal void Add(CrashReport report)
    {
        if (!report.Valid) return;
        Save(Pending().Append(report).TakeLast(MaxPending).ToList());
    }

    /// <summary>Sends every pending report once. Accepted (and already counted) reports and ones the receiver refuses as
    /// invalid are removed; a report the receiver could not take now (offline, timeout, 429, 5xx) stays with the same sig
    /// for the next attempt, at most <see cref="MaxAttempts"/> in all. Returns the receiver's answers, for tests.</summary>
    internal async Task<IReadOnlyList<string>> Flush(TimeSpan timeout)
    {
        var answers = new List<string>();
        var rows = Pending();
        if (rows.Count == 0) return answers;
        using var http = handler == null ? new HttpClient() : new HttpClient(handler, false);
        http.Timeout = timeout;
        var keep = new List<CrashReport>();
        foreach (var report in rows) {
            try {
                // text/plain like the web's crashlog.js beacon; no cookies, no User-Agent beyond the runtime's default (none)
                using var content = new StringContent(report.Payload(), Encoding.UTF8, "text/plain");
                using var response = await http.PostAsync(endpoint, content);
                string body = await response.Content.ReadAsStringAsync();
                answers.Add(((int)response.StatusCode).ToString(CultureInfo.InvariantCulture) + " " + body);
                if (response.IsSuccessStatusCode) continue;
                if (response.StatusCode is HttpStatusCode.BadRequest or HttpStatusCode.RequestEntityTooLarge) continue; // never valid
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or IOException) {
                answers.Add("unreachable");
            }
            if (report.Attempts + 1 < MaxAttempts) keep.Add(report with { Attempts = report.Attempts + 1 });
        }
        Save(keep);
        return answers;
    }
}
