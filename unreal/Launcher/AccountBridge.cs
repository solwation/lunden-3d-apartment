using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Lunden.Launcher;

// #3483: one account per player name, as src/account.js on the web (docs/development/storage.md, Accounts). The game
// writes its state (state-<guid>.csv: who plays, the saved look, its own score, where it stands) at the start of a
// visit, every few seconds and as it ends. This bridge asks POST /account, and answers in account-<visit>.csv with what the
// account's other browsers and games add up to. A new visit also gets the look and the place written last, unless this
// launcher wrote them or the answer took longer than Timeout. A map that starts again for the same player is the same visit.
// The game's own numbers are the only ones sent. Without a network the last known sum is used.
internal sealed class AccountBridge : IAsyncDisposable
{
    static readonly Uri Live = new("https://lunden-l1007.olw.workers.dev/");
    static readonly Encoding Csv = new UTF8Encoding(encoderShouldEmitUTF8Identifier: true);
    static readonly Regex PlayerId = new(@"\A[A-Za-z0-9-]{6,64}\z", RegexOptions.CultureInvariant);
    static readonly Regex CounterKey = new(@"\A[A-Za-z][A-Za-z0-9_.]{0,47}\z", RegexOptions.CultureInvariant);

    // src/config.js ACCOUNT { timeout, every, refresh, move } (AccountBridgeTests compares them); the score as often as the place
    internal static readonly TimeSpan Timeout = TimeSpan.FromSeconds(4), Every = TimeSpan.FromSeconds(60), Refresh = TimeSpan.FromSeconds(300);
    internal const double Move = 1.5;

    /// <summary>The web's camera place: metres (x, z, feetY) and radians.</summary>
    internal readonly record struct Place(double X, double Z, double FeetY, double Yaw, double Pitch)
    {
        /// <summary>"X;Y;Z;Yaw;Pitch" of the game: the feet in cm and the view in degrees (PlayerRoom.cs PresenceFrame has the same axes).</summary>
        internal static Place? Read(string text)
        {
            string[] f = text.Split(';');
            var v = new double[5];
            if (f.Length != 5) return null;
            for (int i = 0; i < 5; i++)
                if (!double.TryParse(f[i], NumberStyles.Float, CultureInfo.InvariantCulture, out v[i]) || !double.IsFinite(v[i]) || Math.Abs(v[i]) > 1e7) return null;
            return new Place(R(v[0] / 100), R(v[1] / 100), R(v[2] / 100), R(Math.IEEERemainder(-90 - v[3], 360) * Math.PI / 180),
                R(Math.IEEERemainder(v[4], 360) * Math.PI / 180));
        }

        internal string Game()
        {
            static string N(double v, int decimals = 1) => (Math.Round(v, decimals) + 0.0).ToString(CultureInfo.InvariantCulture); // the server keeps mm and 0.001 rad
            return string.Join(';', N(X * 100), N(Z * 100), N(FeetY * 100), N(Math.IEEERemainder(-90 - Yaw * 180 / Math.PI, 360)), N(Pitch * 180 / Math.PI));
        }

        internal double From(Place o) => Math.Sqrt((X - o.X) * (X - o.X) + (Z - o.Z) * (Z - o.Z) + (FeetY - o.FeetY) * (FeetY - o.FeetY));
        static double R(double v) => Math.Round(v, 3);
    }

    /// <summary>One state from the game: "account\tvisit\tid\tname\tlook\tchosen face\tshown look\tscore\tplace".</summary>
    internal sealed record State(string Visit, string Id, string Name, string Look, bool Choice, string Shown, long Score, Place? At)
    {
        internal static State? Read(string? packet)
        {
            string[] f = packet?.Split('\t') ?? [];
            if (f.Length != 9 || f[0] != "account" || !Guid.TryParseExact(f[1], "N", out _) || !PlayerId.IsMatch(f[2]) || f[3].Length > 100) return null;
            return new State(f[1], f[2], f[3], AvatarWire.Valid(Plain(f[4])) ? Plain(f[4]) : "", f[5] == "1", AvatarWire.Valid(f[6]) ? f[6] : "",
                long.TryParse(f[7], NumberStyles.None, CultureInfo.InvariantCulture, out long score) ? score : 0, Place.Read(f[8]));
        }
    }

    /// <summary>What this player's launcher knows of the account, kept between games (src/account.js lunden.account).</summary>
    internal sealed class Record
    {
        public string Key { get; set; } = "";
        public long Score { get; set; }
        public SortedDictionary<string, long> Counters { get; set; } = new(StringComparer.Ordinal);
        public double Look { get; set; } // the server's time of the look and the place this player has seen
        public double Place { get; set; }
    }

    readonly CancellationTokenSource stop = new();
    readonly HttpClient http;
    readonly Uri? root; // null = --offline
    readonly string records;
    readonly TimeProvider clock;
    readonly Task exchange;

    // the visit that is going on
    State? now;
    string key = "", player = "", reply = "", givenLook = "", extras = "";
    string? sentLook;
    Place? sentPlace, givenPlace;
    bool givenChoice, answered, stood, settled; // stood: a state after the visit's first; settled: the given look was taken or replaced
    long sentScore;
    double lookTime;
    DateTimeOffset asked = DateTimeOffset.MinValue, sentAt = DateTimeOffset.MinValue, scoredAt = DateTimeOffset.MinValue;
    Record record = new();

    internal string DirectoryPath { get; }
    internal string GameArgument => "-LundenAccountBridge=" + DirectoryPath.Replace("%", "%25")
        .Replace(" ", "%20").Replace(",", "%2C").Replace(")", "%29");

    AccountBridge(string directory, string records, Uri? root, HttpMessageHandler? handler, TimeProvider clock)
    {
        DirectoryPath = directory;
        this.records = records;
        this.root = root;
        this.clock = clock;
        http = new HttpClient(handler ?? new HttpClientHandler { AllowAutoRedirect = false }, disposeHandler: handler == null)
        {
            MaxResponseContentBufferSize = 128 * 1024,
            Timeout = TimeSpan.FromSeconds(5)
        };
        exchange = Exchange();
    }

    internal static AccountBridge Open(string userData, Uri? testWorker, bool offline, HttpMessageHandler? handler = null, TimeProvider? clock = null)
    {
        if (testWorker != null && (!testWorker.IsAbsoluteUri || testWorker.Scheme != "http" || !testWorker.IsLoopback ||
            testWorker.UserInfo.Length != 0 || testWorker.Query.Length != 0 || testWorker.Fragment.Length != 0))
            throw new ArgumentException("The account fixture must be a loopback Worker.", nameof(testWorker));
        string records = Path.Combine(userData, "Accounts"), directory = Path.Combine(records, "visit-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        return new AccountBridge(directory, records, offline ? null : testWorker ?? Live, handler, clock ?? TimeProvider.System);
    }

    /// <summary>src/accountkey.js: the same letters are the same account, whatever their case and the spaces round them.</summary>
    internal static string AccountKey(string name)
    {
        string clean = string.Concat(name.Where(ch => ch > '\u001f' && ch is not ('<' or '>' or '&' or '"'))).Trim();
        return (clean.Length > 20 ? clean[..20] : clean).Trim().Normalize(NormalizationForm.FormC).ToLowerInvariant();
    }

    // the seasonal portrait is a session's own and never saved (build_save.py WriteMirrorLook)
    static string Plain(string look) => look.EndsWith("s9", StringComparison.Ordinal) ? look[..^2] : look;

    async Task Exchange()
    {
        var ct = stop.Token;
        while (!ct.IsCancellationRequested)
        {
            try { await Step(ct); }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { } // still open in Unreal: the next round
            await Task.Delay(150, ct);
        }
    }

    async Task Step(CancellationToken ct, bool leaving = false)
    {
        var files = new DirectoryInfo(DirectoryPath).EnumerateFiles("state-*.csv").OrderBy(f => f.LastWriteTimeUtc).ToArray();
        bool told = false;
        foreach (var file in files)
        {
            State? state = null;
            try
            {
                if (file.Length is > 0 and <= 8192)
                {
                    using var stream = new MemoryStream(await SharedFile.ReadAllBytes(file.FullName, ct));
                    state = State.Read(PresencePacket.Read(stream));
                }
            }
            catch (Microsoft.VisualBasic.FileIO.MalformedLineException) { }
            if (state == null && clock.GetUtcNow() - file.LastWriteTimeUtc < TimeSpan.FromSeconds(2) && !leaving) continue; // half written
            File.Delete(file.FullName);
            if (state == null) continue;
            await Take(state, ct);
            told = true;
        }
        if ((told || leaving) && now != null && key.Length > 0) await Send(leaving, ct); // at the game's own pace
    }

    async Task Take(State state, CancellationToken ct)
    {
        string name = AccountKey(state.Name);
        bool visit = now?.Visit != state.Visit, other = name != key;
        if (visit)
        {
            foreach (string old in Directory.EnumerateFiles(DirectoryPath, "account-*.csv")) File.Delete(old);
            (reply, givenLook, givenPlace, stood, settled) = ("", "", null, false, false);
        }
        else stood = true; // the first state of a visit was written before the account's place could be taken
        bool fresh = visit ? state.Id != player : other && key.Length == 0; // the name typed for the first time is a login
        now = state;
        if (visit || other)
        {
            if (fresh || other)
            {
                extras = "";
                (key, player, answered, sentLook, sentPlace, sentScore) = (name, state.Id, false, null, null, 0);
                (sentAt, scoredAt) = (DateTimeOffset.MinValue, DateTimeOffset.MinValue);
                record = Load(state.Id, name);
            }
            await Answer(ct); // the last known sum at once
            asked = clock.GetUtcNow();
            if (key.Length > 0 && (fresh || other)) await Post(null, null, fresh, ct);
            return;
        }
        if (givenLook.Length == 0 || settled || state.Look != givenLook) return;
        (settled, sentLook) = (true, givenLook); // the game wears it: seen, and not to be sent back
        record.Look = Math.Max(record.Look, lookTime);
        Save();
    }

    /// <summary>src/account.js tick: a changed look at once, the place at most once a minute and when it has moved, else a refresh of the sum.</summary>
    async Task Send(bool leaving, CancellationToken ct)
    {
        if (root == null) return;
        if (!answered) sentLook ??= now!.Look; // offline at the start: a new player's look must not replace the account's
        var at = clock.GetUtcNow();
        string? look = now!.Look.Length > 0 && now.Look != sentLook ? now.Look : null;
        Place? place = stood && now.At is { } p && !(sentPlace is { } s && p.From(s) < Move) ? now.At : null;
        var waited = at - sentAt;
        if (look != null || place != null && (leaving || waited >= Every) || !leaving && waited >= Refresh)
            await Post(look, place, false, ct);
        if (now.Score > 0 && now.Score != sentScore && (leaving || at - scoredAt >= Every))
        {
            scoredAt = at;
            // cloudflare/worker.js POST /scores: this game's own points only; the Worker adds the rows of a name together
            object body = now.Shown.Length > 0 ? new { id = now.Id, name = now.Name, score = now.Score, avatar = now.Shown }
                : new { id = now.Id, name = now.Name, score = now.Score };
            if (await Ask("scores", body, ct) != null) sentScore = now.Score;
        }
    }

    async Task Post(string? look, Place? place, bool fresh, CancellationToken ct)
    {
        if (root == null) return;
        var body = new Dictionary<string, object> { ["id"] = now!.Id, ["name"] = now.Name };
        if (look != null) (body["look"], body["choice"]) = (look + extras, now.Choice);
        if (place is { } p) body["place"] = new { x = p.X, z = p.Z, feetY = p.FeetY, yaw = p.Yaw, pitch = p.Pitch };
        using var json = await Ask("account", body, ct);
        sentAt = clock.GetUtcNow();
        if (json == null) return;
        if (look != null) (sentLook, settled) = (look, true);
        if (place != null) sentPlace = place;
        Learn(json.RootElement, fresh && sentAt - asked <= Timeout);
        Save();
        await Answer(ct);
    }

    void Learn(JsonElement answer, bool fresh)
    {
        record.Score = answer.TryGetProperty("score", out var s) && s.ValueKind == JsonValueKind.Number ? (long)Math.Clamp(s.GetDouble(), 0, int.MaxValue) : 0;
        record.Counters.Clear();
        if (answer.TryGetProperty("c", out var c) && c.ValueKind == JsonValueKind.Object)
            foreach (var row in c.EnumerateObject())
                if (CounterKey.IsMatch(row.Name) && row.Value.ValueKind == JsonValueKind.Number && row.Value.GetDouble() is >= 1 and var v)
                    record.Counters[row.Name] = (long)Math.Min(v, int.MaxValue);
        bool hasLook = Newest(answer, "look", out var look, out double t, out bool own);
        if (hasLook)
        {
            string code = look.TryGetProperty("code", out var v) && v.ValueKind == JsonValueKind.String ? Plain(v.GetString()!) : "";
            (extras, code) = (AvatarWire.Extras(code), AvatarWire.Base(code)); // #3470
            if (own) record.Look = Math.Max(record.Look, t); // another visit's look is for the next visit of this one, so it stays unseen
            else if (fresh && t > record.Look && AvatarWire.Valid(code))
                (givenLook, givenChoice, lookTime) = (code, look.TryGetProperty("choice", out var ch) && ch.ValueKind == JsonValueKind.True, t);
        }
        if (!answered) sentLook = hasLook ? now!.Look : sentLook; // an account without a look gets this game's
        if (Newest(answer, "place", out var place, out t, out own))
        {
            if (!own && fresh && t > record.Place && ReadPlace(place) is { } p) givenPlace = sentPlace = p;
            if (own || fresh) record.Place = Math.Max(record.Place, t);
        }
        answered = true;
    }

    static bool Newest(JsonElement answer, string name, out JsonElement value, out double t, out bool own)
    {
        (t, own) = (0, false);
        if (!answer.TryGetProperty(name, out value) || value.ValueKind != JsonValueKind.Object ||
            !value.TryGetProperty("t", out var at) || at.ValueKind != JsonValueKind.Number) return false;
        t = at.GetDouble();
        own = value.TryGetProperty("own", out var o) && o.ValueKind == JsonValueKind.True;
        return true;
    }

    static Place? ReadPlace(JsonElement p)
    {
        var v = new double[5];
        string[] names = ["x", "z", "feetY", "yaw", "pitch"];
        for (int i = 0; i < 5; i++)
            if (!p.TryGetProperty(names[i], out var n) || n.ValueKind != JsonValueKind.Number || !double.IsFinite(v[i] = n.GetDouble())) return null;
        return Math.Abs(v[0]) > 2000 || Math.Abs(v[1]) > 2000 || v[2] is < -50 or > 500 || Math.Abs(v[4]) > 1.6 ? null
            : new Place(v[0], v[1], v[2], v[3], v[4]);
    }

    async Task<JsonDocument?> Ask(string path, object body, CancellationToken ct)
    {
        try
        {
            using var content = new StringContent(JsonSerializer.Serialize(body), Encoding.UTF8, "text/plain");
            using var response = await http.PostAsync(new Uri(root!, path), content, ct);
            if (!response.IsSuccessStatusCode) return null;
            var json = JsonDocument.Parse(await response.Content.ReadAsByteArrayAsync(ct));
            if (path == "scores" || json.RootElement.ValueKind == JsonValueKind.Object) return json;
            json.Dispose();
            return null;
        }
        catch (Exception ex) when (!ct.IsCancellationRequested && ex is HttpRequestException or JsonException or OperationCanceledException) { return null; }
    }

    /// <summary>"account\tid\tscore\tkey=value;…\tlook\tchosen face\tplace"; the look and the place only when the visit is to take them.</summary>
    async Task Answer(CancellationToken ct)
    {
        string text = string.Join('\t', "account", now!.Id, (key.Length > 0 ? record.Score : 0).ToString(CultureInfo.InvariantCulture),
            key.Length > 0 ? string.Concat(record.Counters.Select(c => $"{c.Key}={c.Value.ToString(CultureInfo.InvariantCulture)};")) : "",
            givenLook, givenLook.Length > 0 && givenChoice ? "1" : "0", givenPlace?.Game() ?? "");
        if (text == reply) return;
        await SharedFile.WriteAtomic(Path.Combine(DirectoryPath, $"account-{now.Visit}.csv"),
            Csv.GetPreamble().Concat(Csv.GetBytes(PresencePacket.Write(text))).ToArray(), ct);
        reply = text;
    }

    string RecordFile(string id) => Path.Combine(records, id + ".json");

    Record Load(string id, string name)
    {
        try
        {
            var kept = JsonSerializer.Deserialize<Record>(File.ReadAllBytes(RecordFile(id)));
            if (kept?.Key == name && kept.Counters != null) return kept;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException) { }
        return new Record { Key = name };
    }

    void Save()
    {
        try { SharedFile.WriteAtomicSync(RecordFile(player), JsonSerializer.SerializeToUtf8Bytes(record)); }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { }
    }

    public async ValueTask DisposeAsync()
    {
        stop.Cancel();
        try { await exchange; } catch (OperationCanceledException) when (stop.IsCancellationRequested) { }
        try
        {
            using var last = new CancellationTokenSource(TimeSpan.FromSeconds(6)); // the state the game wrote as it quit
            await Step(last.Token, leaving: true);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or OperationCanceledException) { }
        finally
        {
            stop.Dispose();
            http.Dispose();
            try { Directory.Delete(DirectoryPath, recursive: true); }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { }
        }
    }
}
