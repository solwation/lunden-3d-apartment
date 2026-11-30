# #2545: static capture season test follows the actual predicates

The obsolete mock accepted only gameplay `ApplySeason`, so the unchanged static
capture helper failed at its first `TagValue` call. The test now supplies tagged
actors, mutable editor visibility and independent boundary answers for the real
Blueprint `TagValue`, `InSeason` and **`InHours`** interface. The issue's
`DuringHours` spelling is historical wording; it is not the actual method name.
No capture, Blueprint builder, package or gameplay code changed.

The existing season test checks 12 date/hour states: summer → Christmas, inclusive
1 December/6 January and adjacent excluded dates, then summer hour 16/17/22/23
with decimal-hour conversion, retained hour when omitted and another day/night
transition. It checks the calendar month argument, exact predicate date/window
arguments, visual hidden results, an actor with missing window tags, and the
original hidden state of both visible and already-hidden lamps. Unknown/gameplay
component calls fail the stub; actors receive no events, collision or property
writes. This CPU fixture checks capture orchestration against declared predicate
answers. It does not execute the Blueprint or certify native seasonal rendering.

[Original output](capture-world.stderr): **3/3 tests passed, 0.072 s** on the one
candidate run. [Exact invocation, elapsed time and source hashes](checks.json)
record process exit 0. The two unchanged tests still reject missing, unloaded,
hidden and wrongly bound composed levels and stale vegetation across all six
capture entry points. Production `capture_world.py` and `build_seasons.py` match
the base bytes exactly. The prior 2/3 failure remains preserved in
[#2542's original CPU output](../2542/cpu/capture-world-tests.stderr.txt).

[Manifest](manifest.json) binds all new files except itself. Root reviewed the
full test diff, output, local links and source bindings. No editor, package
installation, new product test or routine wider suite was needed. This is
original-only test maintenance with no meaningful product image, player changelog,
application release or public downstream transfer.

[Completion comment before closure](https://github.com/solwation/lunden-3d-apartment/issues/2545#issuecomment-7289172447). Export CI [46493449426](https://github.com/solwation/lunden-3d-apartment/actions/runs/46493449426) passed.
