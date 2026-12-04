using System.Globalization;

namespace Lunden.Launcher;

// The normal room stream supplies the same public display names as the web badge.
internal sealed class RoomNotices
{
    const int GraceMs = 45_000, BatchMs = 1_500, DisplayMs = 3_500, NameLimit = 3;
    readonly Dictionary<string, long> pending = new(StringComparer.Ordinal);
    readonly Batch arrivals = new(), departures = new();
    readonly Queue<string> ready = new();
    long? flushAt;
    long hideAt;
    string? visible;

    internal void Joined(string name, long now)
    {
        if (!pending.Remove(Key(name)))
            Add(arrivals, name, now);
    }

    internal void Left(string name, bool confirmed, long now)
    {
        if (pending.Count < 120)
            pending.TryAdd(Key(name), now + (confirmed ? 0 : GraceMs));
    }

    static string Key(string name) => name == "Anonym" ? "" : name;

    void Add(Batch batch, string name, long now)
    {
        batch.Add(name.Length == 0 ? "Anonym" : name);
        flushAt ??= now + BatchMs;
    }

    internal string? Read(long now)
    {
        foreach (var (name, due) in pending)
        {
            if (now < due) continue;
            pending.Remove(name);
            Add(departures, name, now);
        }
        if (flushAt is long deadline && now >= deadline)
        {
            flushAt = null;
            Publish(arrivals, "kom in i");
            Publish(departures, "lämnade");
        }
        if (visible == null || now >= hideAt)
        {
            visible = ready.TryDequeue(out var next) ? next : null;
            hideAt = now + DisplayMs;
        }
        return visible;
    }

    void Publish(Batch batch, string verb)
    {
        if (batch.Count == 0) return;
        // A busy room cannot accumulate a backlog of old badges.
        if (ready.Count == 2) ready.Dequeue();
        ready.Enqueue($"{batch.Format()} {verb} spelet");
        batch.Clear();
    }

    internal void Reset()
    {
        pending.Clear();
        arrivals.Clear();
        departures.Clear();
        ready.Clear();
        flushAt = null;
        visible = null;
    }

    sealed class Batch
    {
        readonly List<string> names = [];
        internal int Count { get; private set; }

        internal void Add(string name)
        {
            if (names.Count < NameLimit) names.Add(name);
            if (Count < int.MaxValue) Count++;
        }

        internal string Format() => Count switch
        {
            1 => names[0],
            <= NameLimit => string.Join(", ", names.Take(Count - 1)) + " och " + names[^1],
            _ => string.Join(", ", names) + " och " + (Count - NameLimit).ToString(CultureInfo.InvariantCulture) + " till"
        };

        internal void Clear()
        {
            names.Clear();
            Count = 0;
        }
    }
}
