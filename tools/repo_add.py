#!/usr/bin/env python3
"""Adds the built .deb to a Sileo/Zebra repo folder (flat layout, like repo.tahakerem.dev).

    python -I tools/repo_add.py --repo D:/tahakerem.dev/repo --deb dist/<file>.deb

It does NOT run git. It
  * copies the .deb to <repo>/debs/
  * appends (or replaces, if re-run) this package's stanza in <repo>/Packages;
    every other stanza is kept byte-for-byte
  * rewrites Packages.gz / .bz2 / .xz the same way the existing ones were made
    (gzip -9n equivalent, bzip2 -9, xz preset 6 with CRC64)
  * updates Date and the MD5Sum/SHA1/SHA256 blocks of <repo>/Release
All files are written with LF line endings, byte-exact (the repo has `* -text`).
The depiction files (<repo>/depictions/claude-code-installer/) are written by hand.
"""
import argparse
import bz2
import datetime
import gzip
import hashlib
import io
import lzma
import re
import shutil
import sys
import tarfile
from pathlib import Path

BASE_URL = "https://repo.tahakerem.dev/"
DEPICTION_DIR = "depictions/claude-code-installer/"
FIELD_ORDER = [
    "Package", "Name", "Description", "Maintainer", "Author", "Section", "Depends", "Recommends",
    "Priority", "Conflicts", "Replaces", "Provides", "Depiction", "SileoDepiction", "Architecture", "Version",
    "Installed-Size", "Filename", "Size", "MD5sum", "SHA1", "SHA256",
]


def read_deb_control(deb_bytes):
    assert deb_bytes[:8] == b"!<arch>\n"
    pos = 8
    while pos < len(deb_bytes):
        h = deb_bytes[pos:pos + 60]
        name, size = h[:16].decode().strip(), int(h[48:58])
        body = deb_bytes[pos + 60:pos + 60 + size]
        pos += 60 + size + (size & 1)
        if name.startswith("control.tar"):
            if name.endswith(".xz"):
                body = lzma.decompress(body)
            elif name.endswith(".gz"):
                body = gzip.decompress(body)
            with tarfile.open(fileobj=io.BytesIO(body)) as tf:
                for ti in tf.getmembers():
                    if ti.name.lstrip("./") == "control":
                        return tf.extractfile(ti).read().decode("utf-8")
    raise SystemExit("no control file in deb")


def parse_fields(text):
    """-> dict name -> full value (continuation lines kept, joined with \\n)."""
    fields, cur = {}, None
    for line in text.rstrip("\n").split("\n"):
        if line[:1].isspace():
            fields[cur] += "\n" + line
        else:
            cur, val = line.split(":", 1)
            fields[cur] = val.strip()
    return fields


def digests(data):
    return hashlib.md5(data).hexdigest(), hashlib.sha1(data).hexdigest(), hashlib.sha256(data).hexdigest()


def make_gz(raw):
    bio = io.BytesIO()
    with gzip.GzipFile(fileobj=bio, mode="wb", compresslevel=9, mtime=0, filename="") as f:
        f.write(raw)
    b = bytearray(bio.getvalue())
    b[9] = 3  # OS = Unix, same as GNU gzip
    return bytes(b)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--deb", required=True)
    args = ap.parse_args()

    repo, deb = Path(args.repo), Path(args.deb)
    deb_bytes = deb.read_bytes()
    fields = parse_fields(read_deb_control(deb_bytes))
    pkg = fields["Package"]

    (repo / "debs").mkdir(exist_ok=True)
    dest = repo / "debs" / deb.name
    shutil.copyfile(deb, dest)
    md5, sha1, sha256 = digests(deb_bytes)

    fields["Depiction"] = BASE_URL + DEPICTION_DIR
    fields["SileoDepiction"] = BASE_URL + DEPICTION_DIR + "depiction.json"
    fields["Filename"] = "debs/" + deb.name
    fields["Size"] = str(len(deb_bytes))
    fields["MD5sum"], fields["SHA1"], fields["SHA256"] = md5, sha1, sha256
    unknown = [k for k in fields if k not in FIELD_ORDER]
    if unknown:
        sys.exit("fields not in FIELD_ORDER: %s" % unknown)
    stanza = "".join("%s: %s\n" % (k, fields[k]) for k in FIELD_ORDER if k in fields)

    old = (repo / "Packages").read_bytes().decode("utf-8")
    if "\r" in old:
        sys.exit("Packages has CR characters")
    # split into stanzas, drop an older stanza of this package, keep the rest untouched
    parts = [p for p in re.split(r"\n\n+", old.rstrip("\n")) if p]
    kept = [p for p in parts if not re.search(r"^Package: %s$" % re.escape(pkg), p, re.M)]
    new = "".join(p + "\n\n" for p in kept) + stanza
    raw = new.encode("utf-8")
    (repo / "Packages").write_bytes(raw)

    out = {
        "Packages": raw,
        "Packages.gz": make_gz(raw),
        "Packages.bz2": bz2.compress(raw, 9),
        "Packages.xz": lzma.compress(raw, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64, preset=6),
    }
    for name, data in out.items():
        (repo / name).write_bytes(data)

    # Release: keep the header lines and the order of files, refresh date + hashes
    rel = (repo / "Release").read_bytes().decode("utf-8")
    now = datetime.datetime.now(datetime.timezone.utc)
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    date = "%s, %02d %s %d %s UTC" % (days[now.weekday()], now.day, months[now.month - 1], now.year, now.strftime("%H:%M:%S"))
    lines = rel.rstrip("\n").split("\n")
    result, algo = [], None
    for ln in lines:
        if ln.startswith("Date:"):
            ln = "Date: " + date
        elif ln in ("MD5Sum:", "SHA1:", "SHA256:"):
            algo = {"MD5Sum:": 0, "SHA1:": 1, "SHA256:": 2}[ln]
        elif ln.startswith(" ") and algo is not None:
            name = ln.split()[-1]
            ln = " %s %d %s" % (digests(out[name])[algo], len(out[name]), name)
        result.append(ln)
    (repo / "Release").write_bytes(("\n".join(result) + "\n").encode("utf-8"))

    print("deb:      %s (%d bytes)" % (dest, len(deb_bytes)))
    print("MD5sum:   %s\nSHA1:     %s\nSHA256:   %s" % (md5, sha1, sha256))
    print("Release date:", date)


if __name__ == "__main__":
    main()
