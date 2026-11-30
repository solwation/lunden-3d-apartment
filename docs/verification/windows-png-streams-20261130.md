# Windows verification PNG streams

Stock Unreal 5.8.4 exported verification PNGs with bytes after the PNG end marker. The reported producer defect is tracked separately in [#2551](https://github.com/solwation/lunden-3d-apartment/issues/2551).

The [replacement record](windows-png-streams-20261130.json) covers the affected Windows verification files from this orchestra session. Each published file contains the original PNG signature and chunk bytes through IEND. Every chunk CRC was verified and every decoded RGBA byte and dimension matches the original capture. The replacements therefore preserve the original visual results and crop measurements. Earlier verification receipts that hashed the complete engine export refer to the private original, which included the trailing bytes. The replacement record gives the SHA-256 of each published PNG stream.
