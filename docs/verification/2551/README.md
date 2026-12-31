# Safe render-target PNG publication (#2551)

Epic Linux 5.8.4's render-target PNG export can serialize array allocation
capacity after the completed PNG stream. The original rendered-3 files were
correctly rejected by the unchanged strict reader. The allocation suffixes
remain private; no raw suffix payload or Epic source is published here.

The project-owned [PNG helper](../../../tools/unreal-engine/python/png_export.py)
uses the same Unreal export API in a newly owned private temporary directory.
It checks signature, chunk lengths/order/types/CRC, expected IHDR dimensions,
noninterlaced RGB/RGBA8 format, the complete zlib IDAT scanline data and filter
bytes, and a zero-length IEND. It writes the exact existing stream bytes to
an exclusive new final file with atomic publication. Existing files/symlinks,
including a destination created during publication, are never overwritten.
Owned temporary raw/final files are cleaned on success and failure. Final
acceptance still requires IEND at the actual end of the published file.

Both `screenshot_level.render_view` and `capture_lighting.render_game` use this
same helper. Their renderer, camera, capture loops, materials, exposure and
pixel encoding are unchanged. The helper has no Unreal/third-party dependency;
only its caller supplies the existing export function. It supports the 8-bit
noninterlaced RGB/RGBA output from these RGBA8 targets, not HDR/interlaced PNGs.

The source diagnosis is bound to the exact installed Epic 5.8.4 archive and
ImageUtils.cpp SHA `444d11daa75f3f87fe41d01f5bc5a802bfbd4afcfb752f861c9c98d116506764`,
member CRC `dc17fff8`. At lines 1266–1283, compressed data is serialized using
allocated size rather than actual content count; Array.h 1303–1305 defines
that allocation in terms of capacity. The fresh output writer truncates rather
than appending an old disk image. Runtime array Num/Max was not instrumented.
This is the source-grounded explanation of the observed suffix, not an engine
patch or a claim that arbitrary trailing bytes are valid PNG.

## Focused CPU verification

[Three new CPU groups](cpu-checks.log) pass in 0.021 seconds:

- valid exact stream and capacity suffix preserve all published bytes;
- wrong CRC, truncated/missing/invalid IEND, dimensions, duplicate IHDR,
  invalid scanline filter and invalid compressed IDAT fail without publishing;
- the exact exporter callback uses an owned private directory, cleans it on
  failure, preserves unrelated files, refuses existing files/dangling symlinks,
  and fails safely against a racing destination owner.

Command: `python3 tools/unreal-engine/tests/png-export.test.py`.
No native/editor, UAT, broad suite or renderer retry was run. The native API
callback is exercised with a CPU fixture; no new native capture is claimed.

## Explicit offline derivation from rendered-3

The three files below are **derived files, not unchanged whole raw exports**.
The pixels were actually rendered earlier from frozen game source
`ea071ffcc6458f2d77b6500f7547918eb6075144`, before this helper existed.
[The one-shot derivation](derive-images.py) applies the same production
`write_png` function to those existing private files, without recoding, scaling,
cropping, rendering, material changes or image synthesis.

| Image | Raw bytes | Exact stream bytes | Excluded capacity bytes |
| --- | ---: | ---: | ---: |
| [Winter](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2551/derived-images/patio-winter.png) | 439995 | 322355 | 117640 |
| [Summer](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2551/derived-images/patio-summer.png) | 315909 | 314638 | 1271 |
| [Returned winter](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2551/derived-images/patio-winter-return.png) | 439995 | 326264 | 113731 |

The [complete derivation receipt](derivation-result.json) records each raw file
SHA, stream SHA/length, suffix SHA/length, each complete chunk's SHA and exact
byte equality, and exact decoded RGBA equality. All 42/41/42 chunks retain every
original byte. The decoded RGBA hashes match the prior read-only diagnosis.
The original raw files retain their original SHA/inode/mtime, and the previous
negative postexit receipt remains unchanged and is published with the
[rendered-3 evidence](../2544/rendered-3/postexit-result.json). The original
whole raw exports remain private.

The unchanged existing `inspect()` function, selected without importing its
old four-image analyzer entrypoint, passes CRC, IEND-at-EOF, Pillow decode and
640×360 for all three derived files. No integrity assertion or pixel tolerance
was relaxed. The old reader's `originalUnmodified` label is explicitly false in
this receipt because these are derived streams; inspection itself changes none
of their bytes. The strict reader's SHA is recorded in the receipt.

Black polygons visible in the first winter image remain exactly unchanged.
This delivery establishes file serialization integrity only. It establishes
neither a fix for that separate rendering finding nor complete #2544 release
acceptance. Root still reviews all full frames and controls integration,
publication and issue closure. No extra editor run is needed to verify this
deterministic file-boundary operation.

The change affects original-only Unreal verification tools. No public app,
Windows product profile, gameplay, personal content or Cloudflare port applies.
