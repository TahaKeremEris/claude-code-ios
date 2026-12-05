# Claude Code Installer (unofficial) — iOS 15+ rootless

> **Gayriresmî (unofficial) paket. Anthropic ile hiçbir bağı, onayı veya sponsorluğu yoktur.**
> "Claude" ve "Claude Code" Anthropic, PBC'nin ticari markalarıdır.
> Bu paket Claude Code'u **içermez**; kurulum sırasında resmi npm kayıt sunucusundan
> (`registry.npmjs.org`) indirir.

Paket kimliği: `dev.tahakerem.claude-code-installer` · Sürüm: `1.0.0` (kurucu sürümü; Claude Code sürümünden bağımsız)
Mimari: `iphoneos-arm64` (rootless, `/var/jb`) · Hedef: iOS 15.x ve üstü (Dopamine, palera1n rootless vb.)

Repo: <https://repo.tahakerem.dev/>

## Türkçe

### Bu paket ne yapar?

Jailbreak'li iPhone'da `claude` komutunu çalıştırır:

1. Paket kurulurken (`postinst`) ve `claude-update` komutuyla,
   `@anthropic-ai/claude-code` **2.1.112** sürümünü resmi npm kaydından indirir,
   **SHA-512** özetini paketin içine gömülü değerle karşılaştırır (uyuşmazsa hiçbir şey kurmaz) ve açar.
2. Pakete dahil iOS Node.js 18.20.4 ikilisini `ldid` ile JIT yetkileriyle imzalar.
3. `claude` betiği ortamı hazırlayıp Claude Code'u bu Node ile başlatır
   (V8 bayrakları, otomatik güncellemenin kapatılması, sistem `ripgrep`'i, `Intl.Segmenter` yedeği).

### Neden tam olarak 2.1.112?

Claude Code 2.1.113 (17 Nisan 2026) sürümünden itibaren npm paketinde JavaScript yok;
yalnızca macOS / Linux / Windows için derlenmiş yerel (native) programlar var.
iOS için böyle bir yapı yok ve çalışmaz. **2.1.112, düz JavaScript (`cli.js`) olarak yayımlanan son sürümdür**
(`engines.node >= 18`). Bu yüzden:

* paket yalnızca bu sürümü kurar, `claude-update` hiçbir zaman daha yenisini indirmez,
* `claude` betiği `DISABLE_AUTOUPDATER=1` ayarlar ve `claude update` / `claude install` komutlarını engeller
  (yoksa Claude Code kendini iOS'ta çalışmayan bir sürüme güncellemeye çalışabilir).

Sonuç: Claude Code'un yeni özelliklerini almazsınız. Anthropic sunucu tarafında eski istemcileri bir gün
reddederse bu paket çalışmaz hale gelir; buna karşı yapılabilecek bir şey yok.

### Kurulum

1. Sileo / Zebra'da `https://repo.tahakerem.dev/` kaynağını ekleyin.
2. **Claude Code Installer (unofficial)** paketini kurun. İnternet gerekir (yaklaşık 18 MB indirme).
   İndirme başarısız olursa paket yine kurulur; internet gelince root olarak `claude-update` çalıştırın.
3. Terminalde (NewTerm vb.) `claude` yazın. Komut bulunamazsa `/var/jb/usr/local/bin` dizinini `PATH`'inize ekleyin:
   `export PATH="/var/jb/usr/local/bin:$PATH"`

Eski `com.anthropic.claude-code` (imcynic) paketi kuruluysa bu paket onu `Conflicts/Replaces` ile değiştirir.

### Giriş (kimlik doğrulama)

Bu pakette kendi OAuth betiği **yoktur**. Claude Code'un kendi girişi kullanılır:

* `claude` çalıştırıp `/login` yazın (adres gösterilir; tarayıcıda açıp çıkan kodu yapıştırırsınız), ya da
* `ANTHROPIC_API_KEY` ortam değişkenini ayarlayın.

(`claude setup-token` de Claude Code'un kendi komutudur; kapsamı için Anthropic belgelerine bakın.)

### Komutlar

| Komut | Açıklama |
|---|---|
| `claude` | Claude Code'u başlatır |
| `sudo claude-update` | Kurulumu onarır / yeniden kurar (`--force`, `--status`, `--tarball DOSYA`) |

### Ortam değişkenleri (isteğe bağlı)

| Değişken | Etki |
|---|---|
| `CLAUDE_IOS_JITLESS=1` | `node --jitless` ile başlatır (yavaş; JIT yetkisi gerekmez; WebAssembly özellikleri çalışmayabilir) |
| `CLAUDE_IOS_V8_FLAGS="..."` | Varsayılan V8 bayraklarını tamamen değiştirir |
| `CLAUDE_IOS_NATIVE_SEGMENTER=1` | Yedek `Intl.Segmenter` yerine Node'un kendisini kullanır |

### Bağımlılıklar (Procursus, rootless, cfver 1800 = iOS 15)

`firmware (>= 15.0)`, `dash`, `bash`, `coreutils`, `curl`, `ca-certificates`, `tar`, `gzip`, `grep`, `ldid`, `ripgrep`.
Önerilen: `git`, `zsh`. Procursus'un iOS 15 rootless dizininde **`nodejs` paketi yoktur** (yalnızca `npm`, o da `nodejs`'e
bağlı); bu yüzden Node bu pakete dahil edilmiştir.

### Pakete dahil Node.js hakkında (önemli)

* `/var/jb/usr/local/lib/claude-code-ios/node`: Node.js **v18.20.4**, iOS arm64. Lisans: MIT (`NODE-LICENSE`, v18.20.4 etiketinden).
* **Bu ikili bu projede derlenmedi.** `imcynic/claude-code-ios` deposundaki `claude-code_2.1.19-1_iphoneos-arm64.deb`
  paketinden değiştirilmeden alındı (commit `ac29459`; deb SHA-256 `798457c0553e5686fb4d06f030208d8dbbe47247f61daaa457a82947b677e4be`).
  Kimin, nasıl derlediğini doğrulayamıyorum; resmi nodejs.org derlemesi değildir (resmi iOS derlemesi yoktur).
* Dosya SHA-256 (cihazda `ldid` imzalamadan önce): `7cf4013dcbf4a6f5342fb9115838d787c11a431b92e389066fef46b47d2fae1b`
* İnceleme sonuçları: Mach-O 64-bit arm64, `LC_BUILD_VERSION` platform iOS, minos 13.0 (SDK 16.2), şifreli değil,
  yalnızca `/usr/lib/libSystem.B.dylib` ve `/usr/lib/libc++.1.dylib` bağlı (ikisi de stok iOS'ta var),
  small-icu (ICU 74) derlemesi, içinde Anthropic/Claude/kullanıcı izi yok.
  `/var/jb/...` yolları yalnızca derleyici hata ayıklama dizgeleridir (Procursus clang ile derlenmiş).
* İmza yetkileri: `layout/var/jb/usr/local/lib/claude-code-ios/entitlements.plist`.

### Kaldırma

Sileo/Zebra'dan kaldırın. `prerm/postrm` indirilen Claude Code dosyalarını siler.
`~/.claude` ve `~/.claude.json` (giriş bilgileri, ayarlar) **silinmez**.

### Sorun giderme

* `claude: Claude Code is not installed yet` → root olarak `claude-update` çalıştırın.
* Node hemen çöküyor / `Killed: 9` → `sudo claude-update --force` (yeniden imzalar), olmazsa `CLAUDE_IOS_JITLESS=1 claude`.
* Metin genişliği/imleç sorunları → `CLAUDE_IOS_NATIVE_SEGMENTER=1` deneyin ya da yedek segmenter'ı olduğu gibi bırakın.
* Dosya arama (Grep/Glob) çalışmıyor → `rg --version` çalışmalı. Procursus'taki ripgrep eski bir sürümdür (12.1.1); bazı bayraklar eksik olabilir.

### Doğrulanamayanlar

Bu paket Windows'ta derlendi ve betikler Git Bash'te, Node 24'te sınandı; **gerçek bir iOS 15.1 cihazında denenmedi.**
Özellikle şunlar cihazda doğrulanmadı: `ldid` imzası ve JIT yetkilerinin kabulü, V8 bayraklarının bu Node'da kabulü,
Node'un `/tmp` olmadan çalışması, `ripgrep 12.1.1`'in Claude Code 2.1.112 ile uyumu, Anthropic'in eski istemciyi kabul etmesi.

### Derleme

```
python build.py --verify
```

Yalnızca Python 3.8+ standart kütüphanesi gerekir. `vendor/node` dosyası gerekir (bkz. `vendor/README.md`);
SHA-256 eşleşmezse derleme durur. Çıktı: `dist/dev.tahakerem.claude-code-installer_1.0.0_iphoneos-arm64.deb`
(zaman damgaları sabit, aynı girdiden aynı baytlar çıkar). `--verify` .deb'i ayrı bir okuyucuyla açıp
üyeleri, izinleri (betikler/ikililer 0755), uid/gid 0, `/var/jb` altında olma ve control alanlarını denetler.

### Lisans

Bu depodaki betikler: MIT (`LICENSE`). Node.js: MIT. Claude Code: Anthropic PBC; pakete dahil değildir,
Anthropic'in kendi koşulları geçerlidir.

---

## English (short)

**Unofficial. Not affiliated with, endorsed by or sponsored by Anthropic.** This package does **not** contain
Claude Code. On install (and via `claude-update`) it downloads `@anthropic-ai/claude-code` **2.1.112** from the official
npm registry, verifies a hardcoded SHA-512 and unpacks it.

* Why 2.1.112: it is the last release that is plain JavaScript (`cli.js`, Node >= 18). From 2.1.113 on, npm ships only
  native binaries for macOS/Linux/Windows, which cannot run on iOS. The wrapper sets `DISABLE_AUTOUPDATER=1` and blocks
  `claude update/install` so it never tries to move to such a build.
* Runtime: Procursus has no `nodejs` for rootless iOS 15 (only `npm`, which needs it), so an iOS arm64 Node.js 18.20.4
  (MIT) is bundled. It was **not built by this project**; it comes unmodified from imcynic/claude-code-ios 2.1.19
  (sha256 `7cf4013d...fae1b`). Mach-O arm64, iOS minos 13.0, links only libSystem and libc++.
* Auth: Claude Code's own `/login` (or `ANTHROPIC_API_KEY`). No custom OAuth code in this package.
* Rootless only (`/var/jb`), `Depends: firmware (>= 15.0)`; designed for iOS 15.x (tested only off-device).
* Build: `python build.py --verify` (needs `vendor/node`, see `vendor/README.md`).
