# #2555: Windows SM5 source and contract inventory

The Windows project retains a real configured D3D11/SM5 fallback. DX12/SM6 is
the default, not an established player minimum. The launcher leaves the engine's
fallback available. Keeping that route needs no new product decision.

[Contract and pinned source](contract/README.md) records the configuration,
launcher, scoped documentation review and installed 5.8.4 engine provenance.
[Shader inventory](shader/README.md) traces the neutral-tonemap material into
the appended patio-glass compositor and its large indexed constant arrays.
The CPU source observation uses the older frozen #2544 export; its counts are
not FXC register counts and do not prove the cause of the remote #2554 failure.

[Root review](root-review.json) independently verifies 26 original Git blobs,
407 source excerpt lines, five safe helper files, three installed engine file
hashes and the exact Windows RHI ZIP member hash/CRC. Two local pilot files
have checkout CRLF; their recorded hashes are the original Git bytes. Text
excerpts decode the pilot guide's UTF-8 BOM. Epic source excerpts stay private;
only provenance and original paraphrases are published.

This completes the bounded read-only inventory, not #2555's fix/acceptance.
No product patch, asset regeneration, native/editor, build/cook, image or new
hardware requirement was introduced. A compatible Windows owner still needs
the actual shader/cook evidence and a reviewed compatible implementation,
then successful SM5 compilation and a real isolated Shipping fallback start
with whole frames, while preserving the normal D3D12/SM6 route. No native slot
is reserved and #2554's release owner is unchanged. No visual result exists for
this documentation-only work. No downstream web port applies.
