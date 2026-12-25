using Lunden.Launcher;
using Xunit;

// #2780: a Lunden slot that is not a SaveGame is moved aside before the game starts; real saves and other files stay.
public class SaveGuardTests
{
    [Fact]
    public void ABrokenSlotIsMovedAsideAndRealSavesStay()
    {
        var user = Directory.CreateTempSubdirectory("lunden-save-guard-");
        try {
            string folder = SaveGuard.Folder(user.FullName);
            Directory.CreateDirectory(folder);
            byte[] real = [(byte)'G', (byte)'V', (byte)'A', (byte)'S', 3, 0, 0, 0, 1, 2];
            File.WriteAllBytes(Path.Combine(folder, "LundenSave.sav"), real);
            File.WriteAllBytes(Path.Combine(folder, "LundenBestiary-0123.sav"), "book x"u8.ToArray());
            File.WriteAllBytes(Path.Combine(folder, "LundenKlossar-0123.sav"), "GV"u8.ToArray());
            File.WriteAllBytes(Path.Combine(folder, "Other.sav"), "book x"u8.ToArray());
            var now = new DateTime(2026, 12, 25, 10, 0, 0, DateTimeKind.Utc);

            var moved = SaveGuard.SetAsideBroken(user.FullName, now);

            Assert.Equal(new[] { "LundenBestiary-0123.sav", "LundenKlossar-0123.sav" }, moved.Order().ToArray());
            Assert.Equal(real, File.ReadAllBytes(Path.Combine(folder, "LundenSave.sav")));
            Assert.True(File.Exists(Path.Combine(folder, "Other.sav")));
            string aside = Path.Combine(user.FullName, "Recovered", "BrokenSaves", "20261225T100000000");
            Assert.Equal("book x", File.ReadAllText(Path.Combine(aside, "LundenBestiary-0123.sav")));
            Assert.Empty(SaveGuard.SetAsideBroken(user.FullName, now));
        }
        finally { user.Delete(recursive: true); }
    }

    [Fact]
    public void NoSaveFolderIsNothingToDo() =>
        Assert.Empty(SaveGuard.SetAsideBroken(Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString("N")), DateTime.UtcNow));
}
