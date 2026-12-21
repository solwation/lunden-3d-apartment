using System.Net;
using System.Net.Sockets;
using Xunit;

namespace Lunden.Launcher.Tests;

// #3280: HttpListener needs a concrete port. Another process can take it between releasing the
// probe and starting the listener. Close the returned listener once, without an earlier Stop:
// on Linux a second removal of the prefix can try to bind the now-reused port again.
internal static class LoopbackHttp
{
    static int AvailablePort()
    {
        using var probe = new TcpListener(IPAddress.Loopback, 0);
        probe.Start();
        return ((IPEndPoint)probe.LocalEndpoint).Port;
    }

    internal static HttpListener Start(out int port, int? firstPort = null)
    {
        for (int attempt = 0; ; attempt++)
        {
            port = attempt == 0 && firstPort is int first ? first : AvailablePort();
            var listener = new HttpListener();
            listener.Prefixes.Add($"http://127.0.0.1:{port}/");
            try
            {
                listener.Start();
                return listener;
            }
            // EADDRINUSE on Linux, WSAEADDRINUSE or an existing HTTP prefix on Windows.
            catch (HttpListenerException e) when (attempt < 4 && e.ErrorCode is 98 or 10048 or 183)
            {
                listener.Close();
            }
        }
    }
}

public sealed class LoopbackHttpTests
{
    [Fact]
    public void StartsOnAnotherPortWhenTheFirstIsTaken()
    {
        using var occupied = new TcpListener(IPAddress.Loopback, 0);
        occupied.Start();
        int port = ((IPEndPoint)occupied.LocalEndpoint).Port;
        // The Linux fixture reproduces the race with a real TCP listener. Windows uses HTTP.sys.
        using (var server = LoopbackHttp.Start(out int bound, OperatingSystem.IsLinux() ? port : null))
        {
            Assert.NotEqual(port, bound);
            Assert.True(server.IsListening);
        }
        Assert.True(occupied.Server.IsBound);
    }
}
