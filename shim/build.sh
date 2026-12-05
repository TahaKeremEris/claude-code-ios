#!/bin/sh
# Rebuilds the two prebuilt Mach-O files of the package from their C sources:
#   libclaude-ios-shim.dylib   from shim.c      (loaded into Claude Code)
#   security                   from security.c  (stand-in for macOS /usr/bin/security)
# Needs zig (e.g. `pip download ziglang`; ZIG=path/to/zig) and Python 3.
#
# zig's Mach-O linker embeds a fresh UUID/ad-hoc signature each run, so the results differ
# byte-for-byte from the prebuilt files in layout/ (the exact files that were tested on the
# device) although the code is the same. To ship rebuilt ones:
#   * shim: copy it to layout/var/jb/usr/share/claude-code-ios/libclaude-ios-shim.dylib
#   * security: run `ldid -S security` on the device (an unsigned Mach-O is killed there), test it,
#     copy the signed file to layout/var/jb/usr/libexec/claude-code-ios/bin/security
#   and update the pinned SHA-256 values in build.py and tools/verify_deb.py.
# zig 0.17's linker sometimes fails with "could not calculate size of lazy binding section"
# (random); security.c imports nothing from libSystem, but if it happens anyway just run again.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
ZIG=${ZIG:-zig}
OUT=${1:-$HERE/libclaude-ios-shim.fixed.dylib}
OUT_SEC=${2:-$HERE/security.fixed}

"$ZIG" cc -target aarch64-ios.15.0 -shared -O2 -nostdlib -Wl,-undefined,dynamic_lookup \
    -o "$HERE/libclaude-ios-shim.dylib" "$HERE/shim.c"
python3 "$HERE/fixseg.py" "$HERE/libclaude-ios-shim.dylib" "$OUT"
rm -f "$HERE/libclaude-ios-shim.dylib"
echo "wrote $OUT"

n=0
until "$ZIG" cc -target aarch64-ios.15.0 -O2 -nostdlib -Wl,-undefined,dynamic_lookup -lSystem \
        -o "$HERE/security.raw" "$HERE/security.c" 2>/dev/null && [ -s "$HERE/security.raw" ]; do
    n=$((n + 1))
    [ "$n" -lt 20 ] || { echo "zig failed to link security.c" >&2; exit 1; }
done
python3 "$HERE/fixseg.py" "$HERE/security.raw" "$OUT_SEC"
rm -f "$HERE/security.raw"
echo "wrote $OUT_SEC (still unsigned: run ldid -S on the device)"
