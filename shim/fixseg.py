#!/usr/bin/env python3
"""Round the vmsize/filesize of every non-__LINKEDIT segment of a (zig-linked) Mach-O to 16K pages.
zig's Mach-O linker leaves __TEXT vmsize=0x42b8 etc.; iOS 15 dyld/kernel then maps the code page
without PROT_EXEC (SIGBUS KERN_PROTECTION_FAILURE at pc).  Usage: fixseg.py in.dylib [out.dylib]"""
import struct, sys

PAGE = 0x4000
src = sys.argv[1]
dst = sys.argv[2] if len(sys.argv) > 2 else src
d = bytearray(open(src, 'rb').read())
magic, ct, cs, ft, nc, sz, fl, _ = struct.unpack('<8I', d[:32])
off = 32
segs = []
for i in range(nc):
    cmd, cl = struct.unpack('<II', d[off:off + 8])
    if cmd == 0x19:
        name = bytes(d[off + 8:off + 24]).rstrip(b'\0')
        vmaddr, vmsize, fileoff, filesize = struct.unpack('<QQQQ', d[off + 24:off + 56])
        segs.append((off, name, vmaddr, vmsize, fileoff, filesize))
    off += cl
for off, name, vmaddr, vmsize, fileoff, filesize in segs:
    if name == b'__LINKEDIT':
        continue
    nv = (vmsize + PAGE - 1) // PAGE * PAGE
    nf = (filesize + PAGE - 1) // PAGE * PAGE
    end = fileoff + nf
    if len(d) < end:
        d += b'\0' * (end - len(d))
    struct.pack_into('<QQQQ', d, off + 24, vmaddr, nv, fileoff, nf)
    print(name.decode(), hex(vmsize), '->', hex(nv), 'filesize', hex(filesize), '->', hex(nf))
open(dst, 'wb').write(d)
