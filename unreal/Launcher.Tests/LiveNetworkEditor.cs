using System.Diagnostics;
using System.Text.Json;

namespace Lunden.Launcher.Tests;

// The opt-in physical Windows test uses the engine installed on the build PC, with an isolated
// checkout, user data, and the same null-renderer automation flags as the normal run-tests script.
internal sealed class LiveNetworkEditor : IDisposable
{
    readonly Process editor;
    readonly string report;
    readonly string log;
    readonly string staged;
    readonly bool ownsScript;

    // #2646: `script` stages another live PIE leg (test_chores_live: the shared chores in L_Lunden). L_Lunden renders:
    // under -nullrhi its canvas monitors (BP_LundenLime, BP_LundenLift) log Blueprint errors that fail the automation run.
    // #2998: `environment` adds variables for the staged script (two game clients: each editor's role and the shared folder).
    internal LiveNetworkEditor(string executable, string root, string userDir, PlayerBridge bridge, string script = "test_network_live",
        IReadOnlyDictionary<string, string>? environment = null)
    {
        if (!OperatingSystem.IsWindows() || Path.GetFileName(executable) != "UnrealEditor-Cmd.exe" || !File.Exists(executable))
            throw new ArgumentException("LUNDEN_TEST_UE_EDITOR must be the installed Windows UnrealEditor-Cmd.exe.");
        string? capture = Environment.GetEnvironmentVariable("LUNDEN_TEST_UE_CAPTURE");
        if (capture != null && (!Path.IsPathFullyQualified(capture) || !Path.GetExtension(capture).Equals(".png", StringComparison.OrdinalIgnoreCase) || File.Exists(capture)))
            throw new ArgumentException("Choose a fresh absolute PNG path for the live capture.");
        string project = Path.Combine(root, "unreal", "Lunden");
        staged = Path.Combine(project, "Content", "Python", script + ".py");
        string source = Path.Combine(root, "tools", "unreal-engine", "tests", script + ".py");
        if (File.Exists(staged)) {
            if (!File.ReadAllBytes(source).SequenceEqual(File.ReadAllBytes(staged)))
                throw new IOException($"A different {script}.py is already staged in the checkout.");
        } else {
            File.Copy(source, staged);
            ownsScript = true;
        }
        try {
            report = Path.Combine(userDir, "Automation");
            log = Path.Combine(userDir, script + ".log");
            Directory.CreateDirectory(report);
            var info = new ProcessStartInfo(executable) {
                UseShellExecute = false, CreateNoWindow = true, WindowStyle = ProcessWindowStyle.Hidden, WorkingDirectory = root
            };
            info.Environment["LUNDEN_NETWORK_LIVE_DIR"] = bridge.DirectoryPath;
            foreach (var (key, value) in environment ?? new Dictionary<string, string>()) info.Environment[key] = value;
            foreach (string arg in new[] {
                Path.Combine(project,"Lunden.uproject"), "-EnablePlugins=PythonAutomationTest",
                "-ExecCmds=Automation RunTests Editor.Python.Lunden." + script + "; Quit", "-TestExit=Automation Test Queue Empty",
                "-ReportExportPath="+report, "-abslog="+log, "-UserDir="+userDir,
                "-unattended", capture == null && script == "test_network_live" ? "-nullrhi" : "-RenderOffScreen", "-nosplash", "-nosound", "-nop4", bridge.GameArgument
            }) info.ArgumentList.Add(arg);
            editor = Process.Start(info) ?? throw new IOException("Could not start headless Unreal.");
        } catch {
            if (ownsScript) File.Delete(staged);
            throw;
        }
    }

    internal async Task Ready(string folder, CancellationToken ct)
    {
        while (!File.Exists(Path.Combine(folder,"live-ready"))) {
            if (editor.HasExited) throw new InvalidOperationException($"The editor exited {editor.ExitCode} before the room was ready. Private log: {log}");
            await Task.Delay(200,ct);
        }
    }

    internal async Task Verify(CancellationToken ct)
    {
        await editor.WaitForExitAsync(ct);
        using var summary = JsonDocument.Parse(await File.ReadAllTextAsync(Path.Combine(report,"index.json"),ct));
        var result = summary.RootElement;
        if (editor.ExitCode != 0 || result.GetProperty("failed").GetInt32() != 0 || result.GetProperty("notRun").GetInt32() != 0 ||
            result.GetProperty("succeeded").GetInt32() + result.GetProperty("succeededWithWarnings").GetInt32() < 1)
            throw new InvalidOperationException($"The three-client editor exited {editor.ExitCode}; private automation report: {report}");
    }

    public void Dispose()
    {
        try {
            if (!editor.HasExited) { editor.Kill(entireProcessTree: true); editor.WaitForExit(); }
        } finally {
            editor.Dispose();
            if (ownsScript) File.Delete(staged);
        }
    }
}
