# Linux 0.3.4 release verification (#2534)

The game candidate is frozen to green main revision
`a04d9cdefd9ca370f8314a712ffed885f82189c4`, with game version 0.3.4 and
content version 24. It includes the three completed #2332 changes that followed
the previous Linux candidate: separate shower jets, four animated mixer levers,
and transparent animated streams with splash rings.

The [unchanged-input receipt](unchanged-launcher-ui-inputs.json) confirms that
the official Linux launcher remains 0.3.3 from
`331c3c1a205aa79bf058a657d550735e436ddc34`. Its source and build inputs are
unchanged. The manifest generator must reuse its immutable app-v0.3.3 URL;
the minimum launcher remains 0.3.0. Game and launcher provenance are separate.

## Previously accepted update baseline

The [baseline clone](accepted-baseline-clone.json) is a separate copy of the
actual 0.3.3 installation accepted by
the production RunInstalled callback and then restarted with updater HTTP denied
in [#2527](../2527/README.md). Both version trees and existing UserData were
copied, including the real settings and SaveGames files. No confirmation was
reseeded, settings overwritten, game started or payload downloaded during this
baseline preparation.

The signed official 0.3.3 test manifest matches the installed active manifest.
Production VerifyInstalled checked every installed file; the
[baseline inspection](baseline-result.json)
passed in 34.67 seconds with outer exit 0 and no HTTP requests. The existing
SaveGames marker is deliberately still named `release-2527-preserve.sav`, so
the next update must preserve the same bytes across another real version change.
This marker establishes byte preservation, not that it is a valid loaded game save.

## Channel coordination

Windows #2533 has delivered 0.2.5/content 7 in global latest app-v0.2.5.
The [channel-baseline receipt](latest-channel-baselines.json) records all four
Windows manifest/signature files downloaded and verified
with the official P256 public key for carrying into this candidate. Its four
Linux manifest/signature files are byte-identical to the delivered 0.3.3 pairs.
The other platform's current signed pairs must be fetched again before promotion.

The [release-tool input comparison](release-tool-input-reuse.json) confirms nine
unchanged generator, verifier, release and workflow inputs against #2527. Their
existing regression results are reused. The new archive and actual signed
manifests still require the normal current-data checks and installed update proof.

## Verification in progress

The exact green candidate CI is
[46448396205](https://github.com/solwation/lunden-3d-apartment/actions/runs/46448396205).
The current export artifact is 15391205450 from export run 46442575345,
59,988,267 bytes, SHA-256
`a5294da9d5e3e861159a968e8700bebec3b3bd5d2e231e9d1c07d7b8648f7b6c`.
The normal freshness check validates 15 files, 9,446 uniquely zoned nodes and
327 sources against the frozen candidate. Artifact provenance records export
source `9be237228f1bef79ce4c199abeef73439fae9c5a`; it does not assert that
the export source and candidate commit are identical.

Canonical sync, grouped native UI/water checks, ordinary Shipping cook,
signed installed update, private-display captures, offline restart and stable
promotion remain acceptance gates. No completed release is claimed here.
The independent full interaction test's covering-tag assumption remains tracked
in [#2532](https://github.com/solwation/lunden-3d-apartment/issues/2532);
a focused water test does not establish that the full interaction suite passed.

This is the original project's Linux Unreal distribution. The public downstream
has no corresponding Unreal distribution to transfer.
