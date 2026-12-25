using System.Text.Json;
using Lunden.Launcher;
using Xunit;

namespace Lunden.Launcher.Tests;

// #2348: the "lv" row's lives and nearest armed player (src/ghosts.js shooterFor, src/avatarknock.js nearestShooter).
public sealed class PeerLivesTests
{
    static RoomPeer Peer(string json)
    {
        using var row = JsonDocument.Parse(json);
        return new RoomPeer().Update(row.RootElement);
    }

    [Fact]
    public void FindsTheNearestArmedPlayerWithinRange()
    {
        var target = Peer("""{"p":[0,0,0],"r":0,"l":3,"h":"nerf"}""");
        var near = Peer("""{"p":[5,0,0],"r":0,"h":"nerf"}""");
        var unarmed = Peer("""{"p":[1,0,0],"r":0,"h":""}""");
        var far = Peer("""{"p":[0,0,70],"r":0,"h":"saber"}""");
        var peers = new Dictionary<string, RoomPeer> { ["T"] = target, ["N"] = near, ["U"] = unarmed, ["F"] = far };
        double[] at = target.Position!;
        // the target itself and the unarmed one never count; 5 m wins over our own 8 m
        Assert.Equal(new double[] { 500, 0, 0 }, PeerLives.Shooter("T", at, peers, [0, 800]));
        // we stand nearer: our own place (x, y in cm)
        Assert.Equal(new double[] { 200, 0 }, PeerLives.Shooter("T", at, peers, [200, 0]));
        // beyond AVATAR_KNOCK.range (60 m) nobody is taken for the shooter
        var alone = new Dictionary<string, RoomPeer> { ["T"] = target, ["F"] = far };
        Assert.Null(PeerLives.Shooter("T", at, alone, null));
        Assert.Equal("3\t500\t0", PeerLives.Row(target.Lives, [500, 0, 0]));
        Assert.Equal("-1\t\t", PeerLives.Row(null, null));
    }

    [Fact]
    public void TheSnapshotCarriesALivesRowPerShownFigure()
    {
        var peers = new Dictionary<string, RoomPeer> { ["A"] = Peer("""{"p":[1,0,2],"r":0,"l":4}""") };
        Assert.Equal("4\t\t", PeerLives.Row(peers["A"].Lives, PeerLives.Shooter("A", peers["A"].Position!, peers, null)));
    }
}
