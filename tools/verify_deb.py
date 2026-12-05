#!/usr/bin/env python3
"""Reads a .deb back (independent of build.py) and checks what dpkg/Sileo care about.

    python -I tools/verify_deb.py dist/dev.tahakerem.claude-code-installer_1.0.0_iphoneos-arm64.deb
"""
import hashlib
import io
import lzma
import struct
import sys
import tarfile

NODE_SHA256 = "7cf4013dcbf4a6f5342fb9115838d787c11a431b92e389066fef46b47d2fae1b"
problems = []


def check(cond, msg):
    if not cond:
        problems.append(msg)
        print("  FAIL:", msg)


def read_ar(blob):
    assert blob[:8] == b"!<arch>\n", "not an ar archive"
    pos, members = 8, []
    while pos < len(blob):
        h = blob[pos:pos + 60]
        assert len(h) == 60 and h[58:60] == b"`\n", "bad ar header at %d" % pos
        name = h[:16].decode().strip()
        size = int(h[48:58])
        members.append((name, h, blob[pos + 60:pos + 60 + size]))
        pos += 60 + size + (size & 1)
    return members


def open_tar(name, data):
    if name.endswith(".xz"):
        data = lzma.decompress(data)
    return tarfile.open(fileobj=io.BytesIO(data), mode="r:")


def main(path):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    blob = open(path, "rb").read()
    print("file: %s (%d bytes)" % (path, len(blob)))
    print("  md5 %s" % hashlib.md5(blob).hexdigest())
    print("  sha256 %s" % hashlib.sha256(blob).hexdigest())

    members = read_ar(blob)
    print("\nar members:")
    for name, h, data in members:
        print("  %-16s mtime=%s uid=%s gid=%s mode=%s size=%d" % (
            name, h[16:28].decode().strip(), h[28:34].decode().strip(), h[34:40].decode().strip(),
            h[40:48].decode().strip(), len(data)))
    names = [m[0] for m in members]
    check(names[0] == "debian-binary", "debian-binary must be first")
    check(names[1].startswith("control.tar"), "control.tar.* must be second")
    check(names[2].startswith("data.tar"), "data.tar.* must be third")
    check(members[0][2] == b"2.0\n", "debian-binary must be 2.0")

    ctrl = open_tar(members[1][0], members[1][2])
    data = open_tar(members[2][0], members[2][2])

    print("\ncontrol.tar:")
    cfiles = {}
    for ti in ctrl.getmembers():
        print("  %s %4d/%-4d %-5s/%-5s %7d %s" % (oct(ti.mode)[2:].rjust(4, "0"), ti.uid, ti.gid, ti.uname, ti.gname, ti.size, ti.name))
        if ti.isfile():
            cfiles[ti.name.lstrip("./")] = ctrl.extractfile(ti).read()
        check(ti.uid == 0 and ti.gid == 0, "control member %s not owned by 0:0" % ti.name)
    for s in ("postinst", "prerm", "postrm"):
        check(s in cfiles, "%s missing" % s)
        ti = ctrl.getmember("./" + s)
        check(ti.mode == 0o755, "%s mode is %o, want 755" % (s, ti.mode))
        check(cfiles[s].startswith(b"#!/var/jb/bin/sh\n"), "%s shebang" % s)
        check(b"\r" not in cfiles[s], "%s has CR" % s)

    control = cfiles["control"].decode("utf-8")
    print("\ncontrol file:\n" + "\n".join("  " + l for l in control.splitlines()))
    fields = {}
    for line in control.split("\n"):
        if line and not line[0].isspace() and ":" in line:
            k, v = line.split(":", 1)
            fields[k.strip()] = v.strip()
    for k, want in (("Package", "dev.tahakerem.claude-code-installer"), ("Architecture", "iphoneos-arm64"),
                    ("Conflicts", "com.anthropic.claude-code"), ("Replaces", "com.anthropic.claude-code")):
        check(fields.get(k) == want, "%s = %r, want %r" % (k, fields.get(k), want))
    check("firmware (>= 15.0)" in fields.get("Depends", ""), "Depends must contain firmware (>= 15.0)")
    check("unofficial" in control.lower() and "not affiliated" in control.lower(), "description must say unofficial / not affiliated")

    print("\ndata.tar:")
    paths, md5s = {}, {}
    for ti in data.getmembers():
        kind = "d" if ti.isdir() else "-" if ti.isfile() else "?"
        print("  %s%s %4d/%-4d %-5s/%-5s %9d %s" % (kind, oct(ti.mode)[2:].rjust(4, "0"), ti.uid, ti.gid, ti.uname, ti.gname, ti.size, ti.name))
        check(ti.uid == 0 and ti.gid == 0, "%s not owned by 0:0" % ti.name)
        check(ti.name in (".", "./", "./var", "./var/jb") or ti.name.startswith("./var/jb/"), "%s is outside /var/jb (rootless)" % ti.name)
        check(ti.isdir() or ti.isfile(), "%s is neither file nor directory" % ti.name)
        if ti.isfile():
            body = data.extractfile(ti).read()
            paths[ti.name] = (ti, body)
            md5s[ti.name[2:]] = hashlib.md5(body).hexdigest()
            if not ti.name.endswith("/node"):
                check(b"\r" not in body, "%s has CR" % ti.name)

    for p in ("./var/jb/usr/local/bin/claude", "./var/jb/usr/local/bin/claude-update",
              "./var/jb/usr/local/lib/claude-code-ios/node"):
        check(p in paths and paths[p][0].mode == 0o755, "%s must exist with mode 755" % p)
    for p in ("./var/jb/usr/local/lib/claude-code-ios/segmenter-shim.js",
              "./var/jb/usr/local/lib/claude-code-ios/entitlements.plist"):
        check(p in paths and paths[p][0].mode == 0o644, "%s must exist with mode 644" % p)
    for p in ("claude", "claude-update"):
        check(paths["./var/jb/usr/local/bin/" + p][1].startswith(b"#!/var/jb/bin/sh\n"), "%s shebang" % p)
    check(any(k.endswith("/NODE-LICENSE") for k in paths), "Node.js LICENSE missing")

    node = paths["./var/jb/usr/local/lib/claude-code-ios/node"][1]
    check(hashlib.sha256(node).hexdigest() == NODE_SHA256, "node sha256 differs from the expected one")
    magic, cputype = struct.unpack("<II", node[:8])
    check(magic == 0xFEEDFACF and cputype == 0x0100000C, "node is not a 64-bit arm64 Mach-O")

    # md5sums file agrees with the data tarball
    listed = dict(reversed(l.split("  ", 1)) for l in cfiles["md5sums"].decode().splitlines())
    check(listed == md5s, "md5sums does not match data.tar")

    # Anything that must NOT be shipped
    low = b"\n".join(b for _, b in paths.values() if b[:4] != b"\xcf\xfa\xed\xfe").lower()
    for bad in (b"client_id", b"claude-auth", b"/oauth/authorize", b"spoof"):
        check(bad not in low, "unexpected string %r in shipped files" % bad)
    check("AppIcon" not in "".join(paths), "no icons may be shipped")

    print("\nRESULT:", "OK" if not problems else "%d problem(s)" % len(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
