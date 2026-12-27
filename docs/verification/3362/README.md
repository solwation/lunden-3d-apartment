# #3362: three squirrel climbs started about 4 m from a drawn trunk

**Cause.** The three climbs were climbs out of a crown, after a run along a limb. They started 10.7–11.4 m above the
lowest ground key within 6 m. In both cases the run clip came just before the climb clip, so `squirrel_scare.climbs`
took each one for a climb from the ground. The ground check from #3350 found no collision at those places (the river
park's banks are outside the site's collected zones). Its fallback looked only at eating keys, and there were none
nearby.

**Fix.** Where the trace finds nothing, the lowest key of a ground clip (idle, run, flick or eat) within 6 m now stands
for the ground (`squirrel_scare.on_ground_at`). No climb from the ground was lost, and every season keeps at least 5 of
each squirrel's trunks.

**Checks.** PIE `-WithRhi -FixedFps 20`. `test_squirrel_trees` passed: every climb from the ground is within 2 m of a
trunk, and the worst is 100 cm ([trees-result.json](trees-result.json)). `test_squirrels`, `test_squirrel_scare`,
`test_squirrel_feed`, `test_squirrel_motion` and `test_squirrel_share` passed too (6/6).

![Rödpälsen on its trunk](rodpalsen-on-its-trunk.png)
