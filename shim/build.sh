#!/bin/sh
# Rebuilds the shim dylib from shim.c. Needs zig (e.g. `pip download ziglang`; ZIG=path/to/zig)
# and Python 3. zig's Mach-O linker embeds a fresh UUID/ad-hoc signature each run, so the result
# differs byte-for-byte from the prebuilt one in layout/ (which is the exact file that was tested
# on the device) although the code is the same. To ship a rebuilt one, copy it to
# layout/var/jb/usr/share/claude-code-ios/libclaude-ios-shim.dylib and update SHIM_SHA256 in build.py.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
ZIG=${ZIG:-zig}
OUT=${1:-$HERE/libclaude-ios-shim.fixed.dylib}
"$ZIG" cc -target aarch64-ios.15.0 -shared -O2 -nostdlib -Wl,-undefined,dynamic_lookup \
    -o "$HERE/libclaude-ios-shim.dylib" "$HERE/shim.c"
python3 "$HERE/fixseg.py" "$HERE/libclaude-ios-shim.dylib" "$OUT"
rm -f "$HERE/libclaude-ios-shim.dylib"
echo "wrote $OUT"
