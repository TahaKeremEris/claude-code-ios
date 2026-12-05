#!/usr/bin/env python3
"""Reads a .deb back (independent of build.py) and checks what dpkg/Sileo care about.

    python -I tools/verify_deb.py dist/dev.tahakerem.claude-code-installer_2.0.0_iphoneos-arm64.deb
"""
import hashlib
import io
import lzma
import shutil
import struct
import subprocess
import sys
import tarfile

SHIM_SHA256 = "6d89c411fb2c7417b5b8e433717bb3ecd2f279b143f3eb2f0c31540a09059c66"
SECURITY_SHA256 = "e406e71f23f3156fd8362515d6788f18b149a36dbeb2c79106a7b08aba49e457"
SECURITY = "./var/jb/usr/libexec/claude-code-ios/bin/security"
SHARE = "./var/jb/usr/share/claude-code-ios/"
MAX_FILE_SIZE = 200 * 1024  # this package must stay tiny: it ships no Claude Code and no Node.js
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


def sh_syntax(name, body):
    """`sh -n` on the script, if a POSIX sh exists on this machine."""
    sh = shutil.which("dash") or shutil.which("sh")
    if not sh:
        print("  (no sh found, skipping syntax check of %s)" % name)
        return
    r = subprocess.run([sh, "-n"], input=body, capture_output=True)
    check(r.returncode == 0, "%s: sh -n failed: %s" % (name, r.stderr.decode(errors="replace").strip()))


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
    for s in ("preinst", "postinst", "prerm", "postrm"):
        check(s in cfiles, "%s missing" % s)
        ti = ctrl.getmember("./" + s)
        check(ti.mode == 0o755, "%s mode is %o, want 755" % (s, ti.mode))
        check(cfiles[s].startswith(b"#!/var/jb/bin/sh\n"), "%s shebang" % s)
        check(b"\r" not in cfiles[s], "%s has CR" % s)
        sh_syntax(s, cfiles[s])
    check(b"/var/jb/usr/local/lib/claude-code-ios" in cfiles["postinst"], "postinst must clean up the 1.x install")
    check(cfiles["postinst"].rstrip().endswith(b"exit 0"), "postinst must end with exit 0 (a failed download must not fail dpkg)")
    check(b"claude-code-ios" in cfiles["prerm"] and b"rm -rf" in cfiles["prerm"], "prerm must delete the downloaded build")

    control = cfiles["control"].decode("utf-8")
    print("\ncontrol file:\n" + "\n".join("  " + l for l in control.splitlines()))
    fields = {}
    for line in control.split("\n"):
        if line and not line[0].isspace() and ":" in line:
            k, v = line.split(":", 1)
            fields[k.strip()] = v.strip()
    for k, want in (("Package", "dev.tahakerem.claude-code-installer"), ("Architecture", "iphoneos-arm64"),
                    ("Conflicts", "com.anthropic.claude-code"), ("Replaces", "com.anthropic.claude-code"),
                    ("Maintainer", "Taha Kerem Eris")):
        check(fields.get(k) == want, "%s = %r, want %r" % (k, fields.get(k), want))
    check(control.isascii(), "control must be plain ASCII")
    deps = [d.strip().split(" ")[0] for d in fields.get("Depends", "").split(",")]
    check("firmware (>= 15.0)" in fields.get("Depends", ""), "Depends must contain firmware (>= 15.0)")
    for d in ("python3", "ldid", "curl", "ca-certificates", "coreutils", "zstd", "dash", "bash", "ripgrep"):
        check(d in deps, "Depends must contain %s" % d)
    check("node" not in deps, "Node.js must not be a dependency any more")
    check("unofficial" in control.lower() and "not affiliated" in control.lower(), "description must say unofficial / not affiliated")

    print("\ndata.tar:")
    paths, md5s = {}, {}
    for ti in data.getmembers():
        kind = "d" if ti.isdir() else "-" if ti.isfile() else "?"
        print("  %s%s %4d/%-4d %-5s/%-5s %9d %s" % (kind, oct(ti.mode)[2:].rjust(4, "0"), ti.uid, ti.gid, ti.uname, ti.gname, ti.size, ti.name))
        check(ti.uid == 0 and ti.gid == 0, "%s not owned by 0:0" % ti.name)
        check(ti.name in (".", "./", "./var", "./var/jb") or ti.name.startswith("./var/jb/"), "%s is outside /var/jb (rootless)" % ti.name)
        check(ti.isdir() or ti.isfile(), "%s is neither file nor directory" % ti.name)
        check("/usr/local/" not in ti.name, "%s: nothing may go to /var/jb/usr/local any more" % ti.name)
        if ti.isfile():
            body = data.extractfile(ti).read()
            paths[ti.name] = (ti, body)
            md5s[ti.name[2:]] = hashlib.md5(body).hexdigest()
            check(len(body) <= MAX_FILE_SIZE, "%s is %d bytes; this package must not ship big binaries" % (ti.name, len(body)))
            if ti.name not in (SHARE + "libclaude-ios-shim.dylib", SECURITY):
                check(b"\r" not in body, "%s has CR" % ti.name)

    for p in ("./var/jb/usr/bin/claude", "./var/jb/usr/bin/claude-update"):
        check(p in paths and paths[p][0].mode == 0o755, "%s must exist with mode 755" % p)
        check(p in paths and paths[p][1].startswith(b"#!/var/jb/bin/sh\n"), "%s shebang" % p)
        if p in paths:
            sh_syntax(p, paths[p][1])
    # the `security` stand-in: exactly the tested file, an arm64 Mach-O *executable* (Claude Code
    # cannot posix_spawn scripts here), built for iOS
    check(SECURITY in paths and paths[SECURITY][0].mode == 0o755, "%s must exist with mode 755" % SECURITY)
    if SECURITY in paths:
        sec = paths[SECURITY][1]
        check(hashlib.sha256(sec).hexdigest() == SECURITY_SHA256, "security stand-in sha256 differs from the tested one")
        smagic, scpu, _s, sftype = struct.unpack("<IIII", sec[:16])
        check(smagic == 0xFEEDFACF and scpu == 0x0100000C and sftype == 2, "security stand-in is not a 64-bit arm64 Mach-O executable")
        for needle in (b"add-generic-password", b"find-generic-password", b"no keychain"):
            check(needle in sec, "security stand-in lacks %r" % needle)
    for p in ("retarget_macho.py", "entitlements.plist", "libclaude-ios-shim.dylib"):
        check(SHARE + p in paths and paths[SHARE + p][0].mode == 0o644, "%s%s must exist with mode 644" % (SHARE, p))
    check("./var/jb/usr/share/doc/dev.tahakerem.claude-code-installer/copyright" in paths, "copyright missing")

    # the shim: exactly the tested file, arm64 Mach-O dylib
    shim = paths[SHARE + "libclaude-ios-shim.dylib"][1]
    check(hashlib.sha256(shim).hexdigest() == SHIM_SHA256, "shim sha256 differs from the tested one")
    magic, cputype, _sub, filetype = struct.unpack("<IIII", shim[:16])
    check(magic == 0xFEEDFACF and cputype == 0x0100000C and filetype == 6, "shim is not a 64-bit arm64 Mach-O dylib")

    # the Python helper must at least compile (the device has Python 3.9)
    try:
        compile(paths[SHARE + "retarget_macho.py"][1], "retarget_macho.py", "exec")
    except SyntaxError as e:
        check(False, "retarget_macho.py does not compile: %s" % e)
    ents = paths[SHARE + "entitlements.plist"][1]
    for key in (b"dynamic-codesigning", b"get-task-allow", b"com.apple.private.security.no-sandbox", b"platform-application"):
        check(key in ents, "entitlements.plist lacks %s" % key.decode())

    # the updater must verify checksums and never install a build that fails its self-test
    upd = paths["./var/jb/usr/bin/claude-update"][1]
    for needle in (b"sha256sum", b"manifest.json", b"--ios-shims", b"ldid", b"darwin-arm64", b"smoke", b"downloads.claude.ai"):
        check(needle in upd, "claude-update lacks %r" % needle)
    wrapper = paths["./var/jb/usr/bin/claude"][1]
    for needle in (b"DISABLE_AUTOUPDATER=1", b"DISABLE_INSTALLATION_CHECKS=1", b"USE_BUILTIN_RIPGREP=0", b"CLAUDE_IOS_SAFE",
                   b"BUN_JSC_useBaselineJIT=0", b"86400", b"nohup", b"/var/jb/usr/libexec/claude-code-ios/bin"):
        check(needle in wrapper, "claude wrapper lacks %r" % needle)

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
