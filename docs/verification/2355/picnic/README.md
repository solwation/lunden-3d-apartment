# #2355: the shark catch's pling and the roof picnic's remaining shared rules in Unreal

The slice adds three things the web had and Unreal lacked:

- **The pling when the shark lands.** `src/main.js` `fishing.onSharkCatch` plays `sfx.pling(null, 0.8)`, without a
  position, for the rod's shark (`landShark`) and the harpoon's fin (`landSpearedShark`). `fishing_audio.py` bakes the same
  four tones into `SW_LundenSharkPling`, and `BP_LundenRiverFishing.SharkRecord` plays it in 2D (`river_fishing_shark.py`).
- **A sip of picnic wine counts as wine.** `main.js` sets each picnic glass's `onSip` to `bump(drink)`. The room refuses a
  sip from an empty glass, so an answered sip is always wine. `BP_LundenPicnic.Answered` now counts the stats' `wine`
  (`build_picnic.py`).
- **The room frees something a departed player held.** `PicnicClient.update` sends a `get` every half lease (60 s) while
  the room shows a glass, the bottle or a seat held by nobody. The room's `expire` only runs on a request, so the web needs
  this to free them. The launcher's `SharedPicnic.Next` now sends the same sweep. Its answer leaves `ready` alone and shows
  no refusal (`unreal/Launcher/SharedPicnic.cs`).

Pictures (5.8.4, PIE with RHI, `-FixedFps 20`, the same run as the checks):

- `web-picnic-day.png`: the web's picnic at noon. This is a copy of `docs/verification/2700/web-picnic-day.png` (18ad0bcee).
  The web's picnic is unchanged since then, and `picnic-contract.mjs --check` confirms it.
- `unreal-picnic-day.png`: the same view in Unreal.
- `unreal-picnic-sip.png`: seated, during a sip's lift. The room's answer to this sip played the gulp and raised `wine`
  from 1 to 2.

Checks:

- `tests/test_picnic.py`: 22/22, including the new check "the sip's answer counts the stats' wine".
- `tests/test_shark_fin.py`: 19/19, including three new checks. The pling is `SW_LundenSharkPling` with no attenuation.
  `LandShark` plings once, and `LandSpearedShark` plings once.
- `build_river_fishing.py --check` and `build_picnic.py --check` passed.
- Launcher (Linux `dotnet`), the `Picnic` tests: 3/3. They include the new `APicnicThingNobodyHoldsIsSweptEveryHalfLease`
  and the live Worker round trip `TheGameLaysThePicnicAndTheWebReadsItAfterAReconnect`.
- `picnic-contract.test.mjs` 3/3, `shark-contract.mjs --check`, `graph-literals.test.mjs` 2/2.

Not checked: whether the pling is heard (the test counts plays and checks the asset; it runs without `-WithSound`), a
packaged build, and the sweep against a real departed player in a live room. The room's `expire` is the web's own code.

Visible differences in the pictures:

- The glasses are paler and the blanket's stripes sharper in Unreal. These were reported in #3030, which is closed, so
  they go to the materials collector.
- The food on the board in `unreal-picnic-sip.png` is partly eaten by the test's bites.
