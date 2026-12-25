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

    // #2348: a knockout in the room's order (cloudflare/players.js): the lethal hit publishes the reset lives at once with
    // the old place, and the respawn's teleport is the target's own next state. A snapshot taken between the two carries
    // the rise at the old place with the shooter near it; the next one the teleport with equal lives and nobody near.
    // peer_knock.py ShowLives pairs the two (KNOCK_PAIR), since neither row alone is a rise together with a teleport.
    [Fact]
    public void AKnockoutsRiseComesBeforeItsTeleport()
    {
        var target = Peer("""{"p":[0,0,0],"r":0,"l":1,"h":"nerf"}""");
        var shooter = Peer("""{"p":[5,0,0],"r":0,"h":"nerf"}""");
        var peers = new Dictionary<string, RoomPeer> { ["T"] = target, ["S"] = shooter };
        string Row() => PeerLives.Row(peers["T"].Lives, PeerLives.Shooter("T", peers["T"].Position!, peers, null));
        Assert.Equal("1\t500\t0", Row());
        using (var reset = JsonDocument.Parse("""{"p":[0,0,0],"r":0,"l":10,"h":"nerf"}""")) peers["T"] = peers["T"].Update(reset.RootElement);
        Assert.Equal("10\t500\t0", Row());
        Assert.Equal(new double[] { 0, 0, 0 }, peers["T"].Position);
        using (var respawn = JsonDocument.Parse("""{"p":[0,0,90],"r":0,"l":10,"h":"nerf"}""")) peers["T"] = peers["T"].Update(respawn.RootElement);
        Assert.Equal("10\t\t", Row());
    }

    // #2348: when the room says our shot hit a figure, we are its shooter (not the nearest armed player, and even unarmed)
    // for SharedRoom.StruckMs; another figure keeps the nearest armed one
    [Fact]
    public void OurHitMakesUsTheShooter()
    {
        var room = new SharedRoom();
        void Receive(string kind, string json)
        {
            using var m = JsonDocument.Parse(json);
            room.Receive(kind, m.RootElement, id => id);
        }
        Receive("w", """{"t":"w","i":"self","c":{"lives":10},"l":10}""");
        Assert.False(room.Struck("T"));
        Receive("hit", """{"t":"hit","to":"T","w":"nerf","l":9,"dead":false,"head":true}""");
        Assert.True(room.Struck("T"));
        Assert.False(room.Struck("N"));
        var target = Peer("""{"p":[0,0,0],"r":0,"l":9,"h":"nerf"}""");
        var near = Peer("""{"p":[5,0,0],"r":0,"h":"nerf"}""");
        var peers = new Dictionary<string, RoomPeer> { ["T"] = target, ["N"] = near };
        double[] ours = [0, 3000];
        Assert.Equal(ours, PeerLives.Shooter("T", target.Position!, peers, null, room.Struck("T") ? ours : null));
        Assert.Equal(new double[] { 500, 0, 0 }, PeerLives.Shooter("T", target.Position!, peers, null, room.Struck("N") ? ours : null));
        room.Reset();
        Assert.False(room.Struck("T"));
    }

    // #2348: the room's hurt names the shooter and a head hit (cloudflare/players.js), for our own flinch (self_hit.py);
    // an older room's hurt without them still counts, with no shooter and a body hit; a fall carries neither
    [Fact]
    public void HurtRowsCarryTheShooterAndAHeadHit()
    {
        var room = new SharedRoom();
        void Receive(string kind, string json)
        {
            using var m = JsonDocument.Parse(json);
            room.Receive(kind, m.RootElement, id => id);
        }
        Receive("w", """{"t":"w","i":"self","c":{"lives":10},"l":10}""");
        Receive("hurt", """{"t":"hurt","by":"p-shoot","n":"Skytt","w":"nerf","l":9,"dead":false,"head":true}""");
        Receive("hurt", """{"t":"hurt","by":"p-other","n":"","w":"saber","l":8,"dead":false}""");
        Receive("hurt", """{"t":"hurt","l":7,"dead":false}""");
        Receive("hurt", """{"t":"hurt","by":"a-name-far-too-long","l":6,"dead":false,"head":1}""");
        Receive("fall", """{"t":"fall","id":2,"l":5,"dead":false}""");
        var rows = room.Snapshot("self").Split('\n').Select(r => r.Split('\t')).Where(f => f.Length > 1 && f[1] is "hurt" or "fall")
            .Select(f => string.Join(' ', f[1..])).ToArray();
        Assert.Equal(new[] { "hurt 0 9 0 p-shoot 1", "hurt 0 8 0 p-other 0", "hurt 0 7 0  0", "hurt 0 6 0  0", "fall 2 5 0" }, rows);
    }
}
