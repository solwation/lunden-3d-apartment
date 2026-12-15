# #3131 Windows checks on SOLWATION-W11 (2026-12-15)

Copied working tree in `C:\LundenBuilds\opus55-20261215-3131`, local .NET SDK 10.0.405.

## Installed DirectML.dll checked by the old and the new CatalogSignature.cs (inventory pin 27FF…)

```text
C:\Users\Olof\AppData\Local\Programs\Lunden\versions\c9d10028dd834a58a82e0b8d28aa2c1e\game\Engine\Binaries\Win64\DML\x64\DirectML.dll SHA-256 F7B3FA0FD8CB4F4A12021E1E623F2FE7D8FB5BDF88BD1DCFB74C3F109340B3F2
C:\Users\Olof\AppData\Local\Programs\Lunden\versions\db7b7cced0cb432ca6ac3b582dd84555\game\Engine\Binaries\Win64\DML\x64\DirectML.dll SHA-256 F7B3FA0FD8CB4F4A12021E1E623F2FE7D8FB5BDF88BD1DCFB74C3F109340B3F2
== old CatalogSignature.cs
REJECTED C:\Users\Olof\AppData\Local\Programs\Lunden\versions\c9d10028dd834a58a82e0b8d28aa2c1e\game\Engine\Binaries\Win
64\DML\x64\DirectML.dll: Ingen betrodd installerad katalog med förväntad utgivare för DirectML.dll.
REJECTED C:\Users\Olof\AppData\Local\Programs\Lunden\versions\db7b7cced0cb432ca6ac3b582dd84555\game\Engine\Binaries\Win
64\DML\x64\DirectML.dll: Ingen betrodd installerad katalog med förväntad utgivare för DirectML.dll.
== new CatalogSignature.cs
ACCEPTED C:\Users\Olof\AppData\Local\Programs\Lunden\versions\c9d10028dd834a58a82e0b8d28aa2c1e\game\Engine\Binaries\Win
64\DML\x64\DirectML.dll
ACCEPTED C:\Users\Olof\AppData\Local\Programs\Lunden\versions\db7b7cced0cb432ca6ac3b582dd84555\game\Engine\Binaries\Win
64\DML\x64\DirectML.dll
```

## Test-Authenticode.ps1 and launcher tests on Windows

```text
PASS trusted embedded timestamped signature with expected publisher identity
PASS trusted embedded signature with expected vendor leaf
PASS trusted signature with wrong publisher name rejected
PASS trusted signature under another root rejected
PASS trusted signature without the identity usage rejected
PASS trusted signature with wrong vendor leaf rejected
PASS unsigned managed PE rejected
PASS altered signed PE rejected
PASS copied member of trusted installed catalog with expected publisher
PASS re-signed Windows component catalog accepted without its exact leaf
PASS PE absent from installed catalogs rejected
PASS altered catalog member rejected
PASS damaged reference rejected even with a matching file hash
exit-authenticode 0
Passed!  - Failed:     0, Passed:    40, Skipped:     1, Total:    41, Duration: 8 s - Lunden.Launcher.Tests.dll (net10.0)
```

Linux (WSL, .NET 10.0.116): the same filter without SelfUpdate/UpdateStore passed 22, skipped 3 (Windows-only).
