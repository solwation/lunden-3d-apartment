using System.Text;
using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

public sealed partial class PlayerBridgeTests
{
    // #3470: the web's further choices, which the Unreal figure does not show yet
    [Theory]
    [InlineData("120310101175", "120310101175", "")]
    [InlineData("120310101175k8_I1J0", "120310101175k8", "_I1J0")]
    [InlineData("120310101175_J1z0IoI3", "120310101175", "_J1z0IoI3")] // #3574: the later ones, four characters each
    [InlineData("120310101175_<b>", "120310101175_<b>", "")] // not ours: the whole is then refused
    [InlineData(null, "", "")]
    public void TheWebsFurtherChoicesAreTakenApart(string? code, string look, string extras) =>
        Assert.Equal((look, extras), (AvatarWire.Base(code), AvatarWire.Extras(code)));

    // #3417: the game keeps its own menu/save code. Only the shared appearance
    // acquires the dimensions shown in the mirror, including old seven-digit saves.
    public static IEnumerable<object[]> AvatarCases()
    {
        using var rows = JsonDocument.Parse(File.ReadAllText(Path.Combine(Root(), "tools/unreal-engine/wire/avatar-room.json")));
        foreach (var row in rows.RootElement.EnumerateArray())
            yield return [row.GetProperty("code").GetString()!, row.GetProperty("ax").GetString()!];
    }

    [Theory]
    [MemberData(nameof(AvatarCases))]
    [InlineData("150100100w24n24y3", "w24n24y3d1s2")]
    [InlineData("120310101175", "d1")]
    [InlineData("120310101175k8", "k8d2")]
    [InlineData("120310101k3", "k3d0s2")]
    [InlineData("120310101k5", "k5d1s2")]
    [InlineData("120310101k6", "k6d2s2")]
    [InlineData("120310101150s8", "s8d1")] // #3489: a short grown-up
    [InlineData("120310101175s145k8", "s145k8d2")] // #3479: the age in years
    [InlineData("120310101130s107", "s107d1")]
    [InlineData("411033010182s145c759u90e8o8w58l8j8n18b8r8t8y8h8a8g33q34f112i10z195p94m8",
        "c759u90e8o8w58l8j8n18b8r8t8y8h8a8g33q34f112i10z195p94m8d1")] // and in a full code, packed
    [InlineData("120310101s4", "s4d1")]
    [InlineData("120310101d0", "d0s2")]
    [InlineData("120310101k7d0s1", "k7d0s1")]
    [InlineData("023300103c1q40s9", "c1q40d1s2s9")]
    [InlineData("012300103177c1u10k6a2g12q41f51x1i2z33p1m22s9", "c1u10k6a2g12q41f51x1i2z33p1m22d2s9")]
    [InlineData("411033010c759u90e8o8w58l8j8n18b8r8t8y8h8a8g3q4f112x14i10z195v2p594m89",
        "c759u90e828w58j828n18t828a8g453q4f112i182z195p594m89d1s2")]
    // Compact the full code without losing the session-only marker.
    [InlineData("411033010c759u90e8o8w58l8j8n18b8r8t8y8h8a8g33q104f112x14z195p594m89s9",
        "c759u90e828w58j828n18t828a8g468q104f112z195p594m89d1s2s9")]
    [InlineData("411033010c759u90e828w58j828n18t828a8g468q104f112i182z195p594m89",
        "c759u90e828w58j828n18t828a8g468q104f112i182z195p594m89d1s2")]
    // #3470: a goatee's x tag still packs, and with a beard colour the oldest clients' build goes first
    [InlineData("412300103c763u90k8e828w8j828n38t828a8g44q209f112x34i10z195v103p590m87",
        "c763u90k8e828w8j828n38t828a8g974q209f112i10z195v103p590m87s2")]
    [InlineData("412300103c763u90k990e828w8j828n38t828g44q209f112x834i183z195p590m87",
        "c763u90k990e828w8j828n38t828g44q209f112x834i183z195p590m87s2")]
    public void AvatarRoomPreservesMirrorDimensions(string code, string extension)
    {
        var local = PresenceFrame.Read(Frame(appearance: code))!;
        Assert.Equal(code, local.Look);
        Assert.InRange(Encoding.UTF8.GetByteCount(local.Message), 1, 256);
        using var state = JsonDocument.Parse(local.Message);
        var digits = new string(code.TakeWhile(char.IsAsciiDigit).ToArray());
        Assert.Equal(digits, state.RootElement.GetProperty("av").GetString());
        Assert.Equal(extension, state.RootElement.GetProperty("ax").GetString());
        Assert.InRange(extension.Length, 1, 60);
        Assert.InRange(extension.Count(char.IsAsciiLetter), 1, 28);
        Assert.Equal(digits + extension, new RoomPeer().Update(state.RootElement).Appearance);
    }

    [Theory]
    [InlineData(-450, 120, 252)]
    [InlineData(-4550, 120, 253)]
    [InlineData(-45550, 120, 254)]
    [InlineData(-45550, 121, 255)]
    [InlineData(-45550, 121.1, 256)]
    [InlineData(-45550, 1121.1, 257)]
    public void AvatarRoomNeverDropsAnOtherwiseValidMovement(double x, double z, int bytes)
    {
        const string ext = "c759u90e828w58j828n18t828a8g468q104f112i182z195p594m89";
        var frame = Frame(appearance: "411033010" + ext, x: x, z: z, crouched: true, pose: 1)
            + "\n1,1,1\nb,0\nr,100,200,300,1\n\n1,0,1\n1\n1\n2\n\n0.12\n1";
        var local = PresenceFrame.Read(frame);
        if (bytes > 256) { Assert.Null(local); return; }
        Assert.NotNull(local);
        using var state = JsonDocument.Parse(local.Message);
        Assert.Equal(bytes == 252 ? ext + "d1s2" : ext, state.RootElement.GetProperty("ax").GetString());
        Assert.Equal(bytes == 252 ? 256 : bytes, Encoding.UTF8.GetByteCount(local.Message));
    }
}
