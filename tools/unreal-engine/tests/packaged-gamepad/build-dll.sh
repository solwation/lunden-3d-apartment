#!/bin/bash
# #2815: build the test-only xinput1_4.dll with the WSL toolchain (gcc ms_abi + GNU ld's PE32+ target), no MSVC needed.
# usage: build-dll.sh <out-dir>
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); out=${1:?out dir}; mkdir -p "$out"
gcc -c -O2 -ffreestanding -fno-stack-protector -fno-asynchronous-unwind-tables -fpie -fvisibility=hidden -mno-red-zone \
    -fno-builtin -fno-ident -o "$out/xinput1_4.o" "$H/xinput1_4.c"
ld -m i386pep --dll -s -e DllMain --subsystem windows --dynamicbase --high-entropy-va --no-insert-timestamp \
   -o "$out/xinput1_4.dll" "$out/xinput1_4.o" "$H/xinput1_4.def"
rm "$out/xinput1_4.o"
objdump -p "$out/xinput1_4.dll" | grep -q "XInputGetState" && sha256sum "$out/xinput1_4.dll"
