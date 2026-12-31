using System.Diagnostics;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text.Json;

namespace Lunden.Launcher;

internal static class Program
{
    static readonly Version Current = typeof(Program).Assembly.GetName().Version!;
    const string Assets = "https://github.com/solwation/lunden-3d-apartment/releases/latest/download/";
    const int FirstStartSeconds = 8; // Provisional quick-crash window, pending the pilot in #2246.

    static async Task<int> Main(string[] args)
    {
        var assembly = typeof(Program).Assembly;
        TaskDialog.Progress? window = null;
        try {
            if (!OperatingSystem.IsWindows() || RuntimeInformation.ProcessArchitecture != Architecture.X64)
                throw new PlatformNotSupportedException("Lunden kräver Windows x64.");
            var signer = SignerIdentity.Compiled;
            if (SelfUpdate.IsHelper(args)) return SelfUpdate.Finish(args, signer);
            string image = Environment.ProcessPath ?? throw new IOException("Startprogrammets sökväg saknas.");
            if (args.FirstOrDefault() == UninstallHelper.Switch) return UninstallHelper.Finish(args, image, signer);
            Ui.Init(args);
            if (args.Contains("--help")) {
                Console.WriteLine("Lunden [--channel stable|test] [--manifest FIL/URL] [--dry-run] [--offline] [--no-crash-reports]");
                Console.WriteLine("Lunden [--install | --uninstall | --dry-run-install] [--quiet] [--channel stable|test]");
                return 0;
            }
            if (SetupCommand.Parse(args, image) is { } setup) return setup.Run(image, signer, Current.ToString(3));
            var options = Options.Parse(args);
            using var key = ECDsa.Create();
            using var resource = assembly.GetManifestResourceStream("Lunden.ManifestKey.pem")
                ?? throw new InvalidDataException("Den här utvecklingsversionen saknar en inbyggd publik manifestnyckel.");
            using var reader = new StreamReader(resource);
            key.ImportFromPem(await reader.ReadToEndAsync());

            var local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string name = options.Channel == "test" ? "Lunden-Test" : "Lunden";
            string root = Path.Combine(local, "Programs", name);
            string userData = Path.Combine(local, name);
            // #2711: bounded diagnostics when the game ends with an error (CrashReports.cs)
            var crashes = options.NoCrashReports || options.DryRun ? null : new CrashReports(userData, options.Worker);
            // reports kept from an earlier offline or unreachable start go out now, beside the update check
            var earlier = crashes != null && !options.Offline ? crashes.Flush(TimeSpan.FromSeconds(10)) : null;
            using var http = new HttpClient {Timeout = TimeSpan.FromSeconds(20)};
            var store = new UpdateStore(root, http, (path, file, stock) => StockRuntime.Verify(path, file, stock, signer));
            // #2420: one progress dialog from the update check until the game window appears.
            if (Ui.Windowed && !options.DryRun) window = new TaskDialog.Progress("Startar " + SetupLayout.ProductName);
            var rate = new Ui.Rate();
            string fetching = "Hämtar spelet";
            store.Progress = (done, total) => window?.Set(fetching, rate.Describe(done, total, DateTime.UtcNow),
                total > 0 ? done / (double)total : null);
            var cancelled = window?.Cancelled ?? default;
            using var maintenance = options.DryRun ? null : SetupLayout.Current(options.Channel).MaintenanceLock();
            using var lease = options.DryRun ? null : store.Lock();
            if (maintenance != null && image.Equals(SetupLayout.Current(options.Channel).Target, StringComparison.OrdinalIgnoreCase)) {
                try {
                    var installed = new Setup(SetupLayout.Current(options.Channel), new WindowsShellRegistration(), file => Authenticode.Verify(file, signer));
                    if (installed.RenameLegacyShortcut()) Console.WriteLine($"Start-menyn heter nu {SetupLayout.Current(options.Channel).DisplayName}.");
                }
                catch (Exception ex) when (ExpectedFailure(ex)) { Console.Error.WriteLine($"Start-menyns namn kunde inte uppdateras. {ex.Message}"); }
            }
            var state = store.Load(options.Channel);
            if (!options.Offline) {
                while (true) {
                    try {
                        window?.Set("Söker efter uppdateringar", "", null);
                        byte[] bytes = await ReadManifestFile(http, options.Source, options.Channel, 4 * 1024 * 1024);
                        byte[] sig = await ReadManifestFile(http, SignatureSource(options.Source), options.Channel, 64);
                        var release = ReleaseManifest.Read(bytes, sig, key, options.Channel);
                        if (Version.Parse(release.App.MinLauncher) > Current) {
                            if (Version.Parse(release.Launcher.Version) < Version.Parse(release.App.MinLauncher))
                                throw new InvalidDataException("Det annonserade startprogrammet är för gammalt.");
                            Console.WriteLine($"Nytt startprogram krävs: {release.Launcher.Version}.");
                            if (options.DryRun) return 0;
                            var launcher = new ReleaseFile("Lunden.exe", release.Launcher.Url, release.Launcher.Size,
                                release.Launcher.Sha256, true);
                            string dir = Path.Combine(root, "staging", "launcher");
                            Directory.CreateDirectory(dir);
                            string staged = Path.Combine(dir, "Lunden.exe");
                            fetching = "Uppdaterar startprogrammet";
                            store.ExpectDownload(launcher.Size);
                            await store.Download(launcher, staged, Path.Combine(dir, launcher.Sha256 + ".partial"), cancelled);
                            window?.Set("Uppdaterar startprogrammet", "Startar om…", null);
                            Authenticode.Verify(staged, signer);
                            SelfUpdate.Start(root, staged, launcher.Sha256, signer, args);
                            return 0;
                        }
                        Console.WriteLine($"Kontrollerar Lunden {release.App.Version}, innehåll {release.Content.Version}…");
                        window?.Set("Söker efter uppdateringar", $"Kontrollerar version {release.App.Version}…", null);
                        await store.Apply(release, bytes, sig, state, options.DryRun, cancelled);
                        if (options.DryRun) return 0;
                        state = store.Load(options.Channel);
                        break;
                    }
                    catch (Exception ex) when (ExpectedFailure(ex)) {
                        if (cancelled.IsCancellationRequested) return 0; // the player closed the progress dialog
                        Console.Error.WriteLine($"Uppdateringen kunde inte genomföras. {ex.Message}");
                        if (options.DryRun) return 1;
                        bool unavailable = ex is HttpRequestException or OperationCanceledException or EndOfStreamException;
                        if ((!unavailable || state.Active == null) && Ui.Windowed) {
                            (int, string)[] buttons = state.Active == null ? [(201, "Försök igen")]
                                : [(202, "Spela installerad version"), (201, "Försök igen")];
                            string reason = unavailable
                                ? "Det gick inte att nå uppdateringsservern. Kontrollera internetanslutningen och försök igen."
                                : "Uppdateringen kunde inte kontrolleras eller installeras.";
                            if (state.Active != null) reason += "\n\nDu kan också spela den version som redan är installerad.";
                            var choice = TaskDialog.Ask("Uppdateringen kunde inte genomföras", reason, buttons, error: true,
                                expanded: Ui.Details(ex), cancel: "Avsluta");
                            if (choice.Button == 201) continue;
                            if (choice.Button != 202) return state.Active == null ? 1 : 0;
                        }
                        else if ((!unavailable || state.Active == null) && !Console.IsInputRedirected && !Console.IsOutputRedirected) {
                            Console.Write(state.Active == null ? "Försök igen [R] eller avsluta [Enter]: "
                                : "Spela installerad version [Enter] eller försök igen [R]: ");
                            if (Console.ReadKey(true).Key == ConsoleKey.R) continue;
                        }
                        if (state.Active == null) return 1;
                        break;
                    }
                }
            }
            if (options.DryRun) return state.Active == null ? 1 : 0;
            PlayerBridge? bridge = null;
            DrawingBridge? drawings = null;
            BoardsBridge? boards = null;
            AccountBridge? account = null; // #3483
            ChangelogBridge? news = null;
            TodoBridge? todo = null; // #2717
            WeatherBridge? weather = null;
            CinemaBridge? cinema = null;
            ReportBridge? reports = null; // #2712
            Process? game = null;
            string? gameVersion = null;
            bool reported = false;
            // #2711: one report per ended game process with a nonzero exit, sent at once unless --offline
            async Task Report(Process ended)
            {
                if (crashes == null || reported || gameVersion == null) return;
                reported = true;
                try {
                    if (!ended.HasExited) return;
                    var report = CrashReport.FromExit(ended.ExitCode, ended.ExitTime - ended.StartTime, gameVersion, FirstStartSeconds);
                    if (report == null) return;
                    crashes.Add(report);
                    if (earlier != null) await earlier;
                    if (!options.Offline) await crashes.Flush(TimeSpan.FromSeconds(10));
                }
                catch (Exception ex) when (ExpectedFailure(ex)) { Console.Error.WriteLine("Felrapporten kunde inte skickas."); }
            }
            try {
                window?.Set("Startar " + SetupLayout.ProductName, "Kontrollerar spelfilerna…", null);
                int result = await RunInstalled(store, state, key, userData, async (info, installation, pending) => {
                    if (!options.Offline && bridge == null) {
                        try { bridge = PlayerBridge.Open(userData, options.Worker == null ? null : new UriBuilder(options.Worker) { Scheme = "ws", Path = "/players" }.Uri); }
                        catch (Exception ex) when (ExpectedFailure(ex)) {
                            Console.Error.WriteLine("Flerspelarläget är inte tillgängligt. Du kan fortfarande spela lokalt.");
                        }
                    }
                    if (drawings == null) {
                        try { drawings = DrawingBridge.Open(userData, options.Worker, options.Offline); }
                        catch (Exception ex) when (ExpectedFailure(ex)) {
                            Console.Error.WriteLine("Delade teckningar är inte tillgängliga.");
                        }
                    }
                    if (!options.Offline && boards == null) {
                        try { boards = BoardsBridge.Open(userData, options.Worker == null ? null : new Uri(options.Worker, "boards")); }
                        catch (Exception ex) when (ExpectedFailure(ex)) {
                            Console.Error.WriteLine("Topplistor är inte tillgängliga.");
                        }
                    }
                    if (account == null) {
                        try { account = AccountBridge.Open(userData, options.Worker, options.Offline); }
                        catch (Exception ex) when (ExpectedFailure(ex)) {
                            Console.Error.WriteLine("Kontots poäng, utseende och plats är inte tillgängliga.");
                        }
                    }
                    if (!options.Offline && cinema == null) {
                        try { cinema = CinemaBridge.Open(userData, options.Worker); }
                        catch (Exception ex) when (ExpectedFailure(ex)) {
                            Console.Error.WriteLine("Bions filmval är inte tillgängligt.");
                        }
                    }
                    if (!options.Offline && reports == null) {
                        try { reports = ReportBridge.Open(userData, options.Worker); }
                        catch (Exception ex) when (ExpectedFailure(ex)) {
                            Console.Error.WriteLine("Felanmälan är inte tillgänglig.");
                        }
                    }
                    if (news == null) {
                        try { news = ChangelogBridge.Open(userData, options.Offline); }
                        catch (Exception ex) when (ExpectedFailure(ex)) {
                            Console.Error.WriteLine("Spelet visar den installerade ändringshistoriken.");
                        }
                    }
                    if (todo == null) {
                        try { todo = TodoBridge.Open(userData, options.Offline); }
                        catch (Exception ex) when (ExpectedFailure(ex)) {
                            Console.Error.WriteLine("Kylskåpet visar inga ärendelappar.");
                        }
                    }
                    if (weather == null) {
                        try { weather = WeatherBridge.Open(userData, options.Offline); }
                        catch (Exception ex) when (ExpectedFailure(ex)) {
                            Console.Error.WriteLine("Spelet använder sitt eget väder.");
                        }
                    }
                    if (GameProcess.WantsCalm()) info.ArgumentList.Add(GameProcess.Calm);
                    if (bridge != null) info.ArgumentList.Add(bridge.GameArgument);
                    if (drawings != null) info.ArgumentList.Add(drawings.GameArgument);
                    if (boards != null) info.ArgumentList.Add(boards.GameArgument);
                    if (account != null) info.ArgumentList.Add(account.GameArgument);
                    if (news != null) info.ArgumentList.Add(news.GameArgument);
                    if (todo != null) info.ArgumentList.Add(todo.GameArgument);
                    if (weather != null) info.ArgumentList.Add(weather.GameArgument);
                    if (cinema != null) info.ArgumentList.Add(cinema.GameArgument);
                    if (reports != null) info.ArgumentList.Add(reports.GameArgument);
                    game?.Dispose();
                    game = Process.Start(info) ?? throw new IOException("Spelet kunde inte startas.");
                    gameVersion = installation.AppVersion;
                    reported = false;
                    window?.Set("Startar " + SetupLayout.ProductName, "Spelet öppnas…", null);
                    if (!pending) return true;
                    var exit = game.WaitForExitAsync();
                    bool started = await Task.WhenAny(exit, Task.Delay(TimeSpan.FromSeconds(FirstStartSeconds))) != exit || game.ExitCode == 0;
                    if (!started) await Report(game); // the new version failed to start; the previous one may start next
                    return started;
                });
                if (result != 0 && game != null) await Report(game);
                // Confirm (or roll back) the update first. The bridges follow the running game's lifetime.
                lease?.Dispose();
                maintenance?.Dispose();
                var gameWindow = Task.CompletedTask;
                Task? gameExit = null;
                bool hasBridges = bridge != null || drawings != null || boards != null || account != null || news != null || todo != null || weather != null || cinema != null || reports != null;
                if (result == 0 && game != null) {
                    gameExit = game.WaitForExitAsync();
                    gameWindow = WindowsGameWindow.Watch(game.Id, gameExit);
                }
                if (window != null) {
                    if (result == 0 && game != null) await WaitForWindow(game);
                    window.Dispose();
                    window = null;
                    if (result != 0) return Ui.Fail("Spelet kunde inte startas", "Den installerade versionen startade inte.");
                }
                if (hasBridges && gameExit != null) await gameExit;
                await gameWindow;
                if (gameExit != null) {
                    await gameExit;
                    await Report(game!);
                }
                else if (earlier != null) await earlier;
                return result;
            } finally {
                game?.Dispose();
                try {
                    if (bridge != null) await bridge.DisposeAsync();
                } finally {
                    try {
                        if (drawings != null) await drawings.DisposeAsync();
                    } finally {
                        try {
                            if (boards != null) await boards.DisposeAsync();
                        } finally {
                            try {
                                try {
                                    if (account != null) await account.DisposeAsync();
                                } finally {
                                    if (news != null) await news.DisposeAsync();
                                }
                            } finally {
                                try {
                                    if (todo != null) await todo.DisposeAsync();
                                } catch (Exception ex) when (ExpectedFailure(ex)) { }
                                try {
                                    if (weather != null) await weather.DisposeAsync();
                                } finally {
                                    try {
                                        if (cinema != null) await cinema.DisposeAsync();
                                    } finally {
                                        if (reports != null) await reports.DisposeAsync();
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        catch (Exception ex) when (ExpectedFailure(ex) || Ui.Windowed) {
            window?.Dispose();
            window = null;
            if (!Ui.Windowed) { Console.Error.WriteLine($"Lunden kunde inte startas. {ex.Message}"); return 1; }
            return Ui.Fail(SetupLayout.ProductName + " kunde inte startas", ex.Message, ex);
        }
        finally { window?.Dispose(); }
    }

    /// <summary>Waits (at most a minute) until the game shows its window or exits, so the progress dialog hands over.</summary>
    static async Task WaitForWindow(Process game)
    {
        var timer = Stopwatch.StartNew();
        while (timer.Elapsed < TimeSpan.FromMinutes(1)) {
            try {
                game.Refresh();
                if (game.HasExited || game.MainWindowHandle != IntPtr.Zero) return;
            }
            catch (InvalidOperationException) { return; }
            await Task.Delay(250);
        }
    }

    internal static async Task<int> RunInstalled(UpdateStore store, InstallState state, ECDsa key, string userData,
        Func<ProcessStartInfo, Installation, bool, Task<bool>> startGame)
    {
        if (state.Active == null) throw new InvalidOperationException("Ingen installerad version finns.");
        try { store.Prune(state); }
        catch (Exception ex) when (ExpectedFailure(ex)) { Console.Error.WriteLine($"Kunde inte rensa versioner. {ex.Message}"); }
        try {
            string entry = await store.VerifyInstalled(state.Active, key, state.Channel, default);
            Directory.CreateDirectory(userData);
            SetAsideBrokenSaves(userData);
            if (await startGame(GameProcess.StartInfo(store.GameFile(state.Active, ""), entry, userData), state.Active, state.Pending)) {
                try { store.Confirm(state); }
                catch (Exception ex) when (ExpectedFailure(ex)) {
                    // The game is already running. Recheck it on the next launch.
                    Console.Error.WriteLine($"Spelet startade men statusen kunde inte sparas. {ex.Message}");
                }
                return 0;
            }
            Console.Error.WriteLine("Den uppdaterade versionen avslutades direkt med ett fel.");
        }
        catch (Exception ex) when (state.Previous != null && ExpectedFailure(ex)) {
            Console.Error.WriteLine($"Den aktiva versionen kunde inte startas. {ex.Message}");
        }
        if (state.Previous == null) return 1;
        string previousEntry = await store.VerifyInstalled(state.Previous, key, state.Channel, default);
        store.Rollback(state);
        Console.WriteLine("Startar den föregående fungerande versionen.");
        Directory.CreateDirectory(userData);
        SetAsideBrokenSaves(userData);
        return await startGame(GameProcess.StartInfo(store.GameFile(state.Previous, ""), previousEntry, userData), state.Previous, false) ? 0 : 1;
    }

    // #2780: a slot file that is not a SaveGame would stop the game at start (and roll back a good update), see SaveGuard.
    static void SetAsideBrokenSaves(string userData)
    {
        try {
            foreach (string name in SaveGuard.SetAsideBroken(userData, DateTime.UtcNow))
                Console.Error.WriteLine($"Sparfilen {name} gick inte att läsa och flyttades till Recovered{Path.DirectorySeparatorChar}BrokenSaves.");
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) {
            Console.Error.WriteLine($"Sparfilerna kunde inte kontrolleras. {ex.Message}");
        }
    }

    static bool ExpectedFailure(Exception ex) => ex is IOException or InvalidDataException or UnauthorizedAccessException
        or CryptographicException or HttpRequestException or JsonException or OperationCanceledException
        or System.Security.SecurityException or TimeoutException or FormatException or OverflowException or ArgumentException or InvalidOperationException or NotSupportedException or System.ComponentModel.Win32Exception;

    static string SignatureSource(string source) {
        if (Uri.TryCreate(source, UriKind.Absolute, out var uri) && uri.Scheme is "https" or "http") {
            var signature = new UriBuilder(uri) {Path = uri.AbsolutePath + ".sig"};
            return signature.Uri.AbsoluteUri;
        }
        return source + ".sig";
    }

    static async Task<byte[]> ReadManifestFile(HttpClient client, string source, string channel, int maxSize)
    {
        if (File.Exists(source)) {
            if (new FileInfo(source).Length > maxSize) throw new InvalidDataException("För stort manifest eller signatur.");
            return await File.ReadAllBytesAsync(source);
        }
        if (!Uri.TryCreate(source, UriKind.Absolute, out var uri) || !ReleaseManifest.AllowedUrl(uri, channel))
            throw new InvalidDataException("Manifestets sökväg eller adress är ogiltig.");
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(20));
        using var response = await client.GetAsync(uri, HttpCompletionOption.ResponseHeadersRead, timeout.Token);
        response.EnsureSuccessStatusCode();
        await response.Content.LoadIntoBufferAsync(maxSize, timeout.Token);
        return await response.Content.ReadAsByteArrayAsync();
    }

    sealed record Options(string Source, string Channel, bool DryRun, bool Offline, bool NoCrashReports = false, Uri? Worker = null)
    {
        public static Options Parse(string[] args) {
            string? source = null;
            string channel = "stable";
            bool dry = false, offline = false, noCrash = false;
            Uri? worker = null;
            for (int i = 0; i < args.Length; i++) {
                switch (args[i]) {
                    case "--manifest" when i + 1 < args.Length: source = args[++i]; break;
                    case "--channel" when i + 1 < args.Length: channel = args[++i]; break;
                    case "--dry-run": dry = true; break;
                    case "--offline": offline = true; break;
                    case "--no-crash-reports": noCrash = true; break; // #2711
                    // #2711: a local test Worker (cloudflare/dev.mjs) for every Worker route, test channel and loopback http only
                    case "--worker" when i + 1 < args.Length:
                        if (!Uri.TryCreate(args[++i], UriKind.Absolute, out worker) || worker.Scheme != "http" || !worker.IsLoopback ||
                            worker.AbsolutePath != "/" || worker.UserInfo.Length != 0 || worker.Query.Length != 0 || worker.Fragment.Length != 0)
                            throw new ArgumentException("--worker måste vara en lokal http-adress, till exempel http://127.0.0.1:8144/.");
                        break;
                    default: throw new ArgumentException("Okänt eller ofullständigt argument: " + args[i]);
                }
            }
            if (channel is not ("test" or "stable")) throw new ArgumentException("Okänd uppdateringskanal.");
            if (worker != null && channel != "test") throw new ArgumentException("--worker gäller bara testkanalen.");
            return new(source ?? Assets + (channel == "test" ? "lunden-manifest-test.json" : "lunden-manifest.json"), channel, dry, offline, noCrash, worker);
        }
    }
}
