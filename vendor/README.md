# vendor/

`node` (not committed, listed in .gitignore) is the iOS arm64 Node.js 18.20.4
binary that goes into the package. build.py refuses to build unless its SHA-256 is

    7cf4013dcbf4a6f5342fb9115838d787c11a431b92e389066fef46b47d2fae1b

It is NOT built by this project. Origin: the file
`./var/jb/usr/local/lib/claude-code/node` inside `debs/claude-code_2.1.19-1_iphoneos-arm64.deb`
of https://github.com/imcynic/claude-code-ios (commit ac29459d9b7ca8f4a6b39c8964ec2e2c8e6c2750,
deb SHA-256 798457c0553e5686fb4d06f030208d8dbbe47247f61daaa457a82947b677e4be).
You can also take it from an already-built release of this package.

Facts checked on the file: Mach-O 64-bit arm64, LC_BUILD_VERSION platform iOS,
minos 13.0, SDK 16.2, links only /usr/lib/libSystem.B.dylib and /usr/lib/libc++.1.dylib,
not encrypted, contains the string v18.20.4, built with small-icu (ICU 74).
