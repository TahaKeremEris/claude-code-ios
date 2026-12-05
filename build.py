#!/usr/bin/env python3
"""Builds the .deb for "Claude Code Installer (unofficial)" without dpkg.

Works on Windows/Linux/macOS with plain Python 3.8+ (standard library only).

    python build.py            # writes dist/<package>_<version>_iphoneos-arm64.deb
    python build.py --verify   # build, then read the .deb back and check it

Reproducible: every timestamp is fixed (SOURCE_DATE_EPOCH, default 2026-12-05
00:00:00 UTC), entries are sorted, owner is root:wheel (0:0), so the same inputs
give a byte-identical .deb.

Inputs
  layout/DEBIAN/*            control file + maintainer scripts
  layout/var/jb/**           files that go to /var/jb (rootless prefix), including the
                             prebuilt shim dylib and the prebuilt `security` stand-in
                             (sources: shim/, see shim/build.sh); both are checked against
                             pinned SHA-256 values so that exactly the files that were
                             tested on the device are shipped
The package contains no Claude Code bytes and no Node.js: claude-update downloads the
official build on the device.
"""
import argparse
import datetime
import hashlib
import io
import lzma
import os
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LAYOUT = ROOT / "layout"
DIST = ROOT / "dist"

SHIM_ARCNAME = "var/jb/usr/share/claude-code-ios/libclaude-ios-shim.dylib"
SHIM_SHA256 = "6d89c411fb2c7417b5b8e433717bb3ecd2f279b143f3eb2f0c31540a09059c66"
SECURITY_ARCNAME = "var/jb/usr/libexec/claude-code-ios/bin/security"
SECURITY_SHA256 = "e406e71f23f3156fd8362515d6788f18b149a36dbeb2c79106a7b08aba49e457"
PINNED = {SHIM_ARCNAME: SHIM_SHA256, SECURITY_ARCNAME: SECURITY_SHA256}
BINARY_FILES = tuple(PINNED)  # the only payload files that may contain non-text bytes

DEFAULT_EPOCH = int(datetime.datetime(2026, 12, 5, tzinfo=datetime.timezone.utc).timestamp())
XZ_PRESET = 7  # 16 MiB dictionary: small result, little memory needed to unpack on a phone

EXEC_DIRS = ("var/jb/usr/bin/", "var/jb/usr/libexec/claude-code-ios/bin/")  # everything here gets 0755
OWNER = dict(uid=0, gid=0, uname="root", gname="wheel")


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def read_control():
    text = (LAYOUT / "DEBIAN" / "control").read_bytes().decode("utf-8")
    if "\r" in text:
        sys.exit("control has CR characters; it must use LF line endings")
    fields = {}
    for line in text.split("\n"):
        if line and not line[0].isspace() and ":" in line:
            k, v = line.split(":", 1)
            fields[k.strip()] = v.strip()
    return text, fields


def collect_payload():
    """Returns [(arcname_without_dot_slash, bytes_or_path, mode)] for the data tarball."""
    items = []
    for dirpath, dirnames, filenames in os.walk(LAYOUT):
        dirnames.sort()
        rel_dir = Path(dirpath).relative_to(LAYOUT)
        if rel_dir.parts and rel_dir.parts[0] == "DEBIAN":
            continue
        for fn in sorted(filenames):
            full = Path(dirpath) / fn
            arc = (rel_dir / fn).as_posix()
            if arc.startswith("./"):
                arc = arc[2:]
            data = full.read_bytes()
            if arc in BINARY_FILES:
                if sha256_bytes(data) != PINNED[arc]:
                    sys.exit("%s sha256 mismatch:\n  got      %s\n  expected %s\n"
                             "(if you rebuilt it on purpose, update the pinned hash here and in tools/verify_deb.py)"
                             % (arc, sha256_bytes(data), PINNED[arc]))
            elif b"\r" in data:
                sys.exit("CRLF found in %s; all text files must use LF" % arc)
            mode = 0o755 if arc.startswith(EXEC_DIRS) else 0o644
            items.append((arc, data, mode))
    for need in BINARY_FILES:
        if not any(arc == need for arc, _, _ in items):
            sys.exit("missing %s" % need)
    items.sort(key=lambda t: t[0])
    return items


def tar_xz(entries, epoch):
    """entries: [(name, data|None for dir, mode)] -> xz-compressed tar bytes."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.GNU_FORMAT) as tf:
        for name, data, mode in entries:
            ti = tarfile.TarInfo(name)
            ti.mtime = epoch
            ti.mode = mode
            ti.uid, ti.gid = OWNER["uid"], OWNER["gid"]
            ti.uname, ti.gname = OWNER["uname"], OWNER["gname"]
            if data is None:
                ti.type = tarfile.DIRTYPE
                tf.addfile(ti)
            else:
                ti.size = len(data)
                tf.addfile(ti, io.BytesIO(data))
    return lzma.compress(raw.getvalue(), format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64, preset=XZ_PRESET)


def dir_entries(paths):
    dirs = set()
    for p in paths:
        parts = p.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            dirs.add("/".join(parts[:i]))
    return sorted(dirs)


def ar_member(name, data, epoch):
    header = b"%-16s%-12d%-6d%-6d%-8s%-10d`\n" % (name.encode(), epoch, 0, 0, b"100644", len(data))
    assert len(header) == 60
    return header + data + (b"\n" if len(data) % 2 else b"")


def build(epoch):
    control_text, fields = read_control()
    for k in ("Package", "Version", "Architecture", "Maintainer", "Description"):
        if k not in fields:
            sys.exit("control is missing %s" % k)

    payload = collect_payload()
    installed_kib = -(-sum(len(d) for _, d, _ in payload) // 1024)

    # Installed-Size goes in before Depends.
    lines = control_text.rstrip("\n").split("\n")
    out_lines = []
    for ln in lines:
        if ln.startswith("Depends:"):
            out_lines.append("Installed-Size: %d" % installed_kib)
        out_lines.append(ln)
    control_bytes = ("\n".join(out_lines) + "\n").encode("utf-8")

    md5sums = "".join(
        "%s  %s\n" % (hashlib.md5(d).hexdigest(), arc) for arc, d, _ in payload
    ).encode()

    ctrl_entries = [("./", None, 0o755), ("./control", control_bytes, 0o644), ("./md5sums", md5sums, 0o644)]
    for script in ("preinst", "postinst", "prerm", "postrm"):
        p = LAYOUT / "DEBIAN" / script
        if p.exists():
            data = p.read_bytes()
            if b"\r" in data:
                sys.exit("CRLF found in DEBIAN/%s" % script)
            if not data.startswith(b"#!/var/jb/"):
                sys.exit("DEBIAN/%s must start with a /var/jb shebang" % script)
            ctrl_entries.append(("./" + script, data, 0o755))
    ctrl_entries.sort(key=lambda e: e[0])

    data_entries = [("./", None, 0o755)]
    data_entries += [("./" + d, None, 0o755) for d in dir_entries([a for a, _, _ in payload])]
    data_entries += [("./" + arc, d, mode) for arc, d, mode in payload]

    control_tar = tar_xz(ctrl_entries, epoch)
    data_tar = tar_xz(data_entries, epoch)

    deb = b"!<arch>\n"
    deb += ar_member("debian-binary", b"2.0\n", epoch)
    deb += ar_member("control.tar.xz", control_tar, epoch)
    deb += ar_member("data.tar.xz", data_tar, epoch)

    DIST.mkdir(exist_ok=True)
    out = DIST / ("%s_%s_%s.deb" % (fields["Package"], fields["Version"], fields["Architecture"]))
    out.write_bytes(deb)
    return out, fields, installed_kib


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--verify", action="store_true", help="read the finished .deb back and check it")
    args = ap.parse_args()

    epoch = int(os.environ.get("SOURCE_DATE_EPOCH", DEFAULT_EPOCH))
    out, fields, kib = build(epoch)
    data = out.read_bytes()
    print("wrote %s" % out)
    print("  Package: %s  Version: %s  Installed-Size: %d KiB" % (fields["Package"], fields["Version"], kib))
    print("  Size:   %d" % len(data))
    print("  MD5:    %s" % hashlib.md5(data).hexdigest())
    print("  SHA1:   %s" % hashlib.sha1(data).hexdigest())
    print("  SHA256: %s" % hashlib.sha256(data).hexdigest())

    if args.verify:
        rc = subprocess.call([sys.executable, "-I", str(ROOT / "tools" / "verify_deb.py"), str(out)])
        sys.exit(rc)


if __name__ == "__main__":
    main()
