namespace Lunden.Launcher;

// #2780: Unreal's LoadGameFromSlot asserts on a slot file that is not a SaveGame (UE 5.8.4: "FName's 1023 max length
// exceeded" from BPC_LundenBestiary.Restore at BeginPlay), so one foreign or garbled file stopped every start. Blueprint
// cannot read a file's bytes in this content-only project (#2268), so the launcher checks every Lunden*.sav before it
// starts the game: a file that does not begin with the SaveGame tag "GVAS" is moved to Recovered/BrokenSaves/<time>/.
// The game then finds no slot and starts that part empty, as BFL_LundenSave.LoadSave does with a save it cannot use.
internal static class SaveGuard
{
    static readonly byte[] Tag = "GVAS"u8.ToArray();

    internal static string Folder(string userData) => Path.Combine(userData, "Saved", "SaveGames");

    internal static List<string> SetAsideBroken(string userData, DateTime now)
    {
        var moved = new List<string>();
        string folder = Folder(userData);
        if (!Directory.Exists(folder)) return moved;
        string aside = Path.Combine(userData, "Recovered", "BrokenSaves", now.ToString("yyyyMMdd'T'HHmmssfff"));
        foreach (string file in Directory.GetFiles(folder, "Lunden*.sav")) {
            try {
                if (IsSaveGame(file)) continue;
                Directory.CreateDirectory(aside);
                File.Move(file, Path.Combine(aside, Path.GetFileName(file)));
                moved.Add(Path.GetFileName(file));
            }
            // A file another process holds or that cannot be read is left alone: the start must not wait on it.
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { }
        }
        return moved;
    }

    internal static bool IsSaveGame(string file)
    {
        var head = new byte[Tag.Length];
        using var stream = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
        return stream.ReadAtLeast(head, head.Length, throwOnEndOfStream: false) == head.Length && head.AsSpan().SequenceEqual(Tag);
    }
}
