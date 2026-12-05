# Claude Code Installer (unofficial) — iOS 15+ rootless

> **Gayriresmî (unofficial) paket. Anthropic ile hiçbir bağı, onayı veya sponsorluğu yoktur.**
> "Claude" ve "Claude Code" Anthropic, PBC'nin ticari markalarıdır.
> Bu paket Claude Code'u **içermez**: kurulum sırasında Anthropic'in resmi sürüm sunucusundan
> (`downloads.claude.ai`) macOS arm64 sürümünü indirir ve cihazın üzerinde iOS için uyarlar.

Paket kimliği: `dev.tahakerem.claude-code-installer` · Sürüm: `2.0.1` (kurucu sürümü; Claude Code sürümünden bağımsız)
Mimari: `iphoneos-arm64` (rootless, `/var/jb`) · Hedef: iOS 15.x ve üstü
Test edilen: iPhone 13, iOS 15.1.1, Dopamine. Başka cihaz/jailbreak denenmedi.

Repo: <https://repo.tahakerem.dev/>

**English summary:** run the **latest official Claude Code** (Anthropic's AI coding CLI) on a **jailbroken iPhone / iPad**
(iOS 15+, rootless: Dopamine, palera1n rootless). Add `https://repo.tahakerem.dev/` in Sileo or Zebra, install
**Claude Code Installer (unofficial)**, then run `claude` in a terminal. It downloads Anthropic's own macOS arm64 build,
checks its SHA-256, adapts it on the device (Mach-O platform retarget + a small JIT/ICU shim, `ldid` signature) and keeps
it up to date every day. No Node.js needed; no Claude Code bytes are redistributed. Full English section below.

## Türkçe

### Nasıl çalışır?

2.0.0, 1.0.0'dan farklı olarak Node.js ve eski 2.1.112 sürümünü kullanmaz; Anthropic'in **güncel yerel (native) Claude Code**
sürümünü çalıştırır. Paketin kendisi yalnızca ~20 KB'tır; içinde Claude Code yoktur.

`claude-update` (kurulum sırasında `postinst` ve sonra her gün arka planda çalışır):

1. Kanalın (varsayılan `stable`) işaret ettiği sürümü sorar: `https://downloads.claude.ai/claude-code-releases/stable`
2. `manifest.json` / `manifest.zst.json` dosyasından `darwin-arm64` sürümünün SHA-256 özetini okur,
   `zstd` ile sıkıştırılmış sürümü (~130 MB; yoksa ham ~400 MB) indirir, özeti **doğrular** (uyuşmazsa hiçbir şey kurmaz).
3. `retarget_macho.py --ios-shims` ile Mach-O platform etiketini macOS'tan iOS'a çevirir, imzasını söker ve
   iOS 15'te bulunmayan birkaç içe aktarımı (`pthread_jit_*`, `__clear_cache`, `ubrk_clone`, `mmap`/`mach_vm_protect` MAP_JIT farkları,
   `dlopen` framework yolları, FSEvents) küçük bir kütüphaneye (`libclaude-ios-shim.dylib`, kaynağı `shim/shim.c`) yönlendirir.
4. `ldid` ile JIT yetkileriyle (`entitlements.plist`) imzalar; shim kütüphanesi ikilinin yanına konur.
5. **Kendi kendine test**: `claude --version` beklenen sürümü yazmalı, oturumsuz `claude -p hi` çökmeden giriş denetimine ulaşmalı.
6. Başarılıysa yeni sürümü atomik olarak devreye alır ve eskisini siler (disk dar). Test başarısızsa **çalışan sürüm yerinde kalır**.

Her şey `mobile` kullanıcısının dizininde durur ve root gerekmeden güncellenir:
`/var/jb/var/mobile/.local/share/claude-code-ios/versions/<sürüm>/{claude,libclaude-ios-shim.dylib}`
(`claude-update` root olarak çalıştırılırsa kendini `mobile` olarak yeniden başlatır).

### Kurulum

1. Sileo / Zebra'da `https://repo.tahakerem.dev/` kaynağını ekleyin.
2. **Claude Code Installer (unofficial)** paketini kurun. İnternet gerekir (yaklaşık 130 MB indirme; kurulum sırasında
   yaklaşık 700 MB boş yer gerekir, yetmezse açık bir hata mesajı verir). İndirme başarısız olursa paket yine kurulur;
   internet gelince `claude-update` çalıştırın.
3. Terminalde `claude` yazın.
4. 1.0.0'dan yükseltirken eski Node tabanlı kurulum (`/var/jb/usr/local/lib/claude-code-ios`, `/var/jb/usr/local/bin/claude*`) otomatik silinir.

Bağımlılıklar: `python3`, `ldid`, `curl`, `ca-certificates`, `coreutils`, `zstd`, `dash`, `bash`, `ripgrep` (hepsi Procursus'ta var); önerilen: `git`.

### Komutlar ve güncelleme kanalı

| Komut | Ne yapar |
| --- | --- |
| `claude` | Claude Code'u başlatır (aşağıdaki ortam ayarlarıyla). |
| `claude-update` | Kanalın son sürümüne günceller (aynıysa "already up to date"). |
| `claude-update --latest` | `latest` kanalına geçer (kalıcı) ve günceller. |
| `claude-update --stable` | `stable` kanalına (varsayılan) döner. Gerekirse sürüm düşürür. |
| `claude-update --channel 2.1.332` | Belirli bir sürüme sabitler. |
| `claude-update --force` | Aynı sürümü yeniden indirip kurar (onarım). |
| `claude-update --keep-old` / `--rollback` | Eski sürümü saklar / ona geri döner (varsayılan olarak eski sürüm silinir). |
| `claude-update --raw` | zstd kullanmadan ham sürümü indirir. |
| `claude-update --auto off` / `on` | Günlük arka plan denetimini kapatır / açar. |
| `claude-update --status` | Kurulu sürüm, kanal, son denetim. |

Kanal ayarı `~/.config/claude-code-ios/channel` dosyasındadır (`stable`, `latest` veya bir sürüm). `CLAUDE_IOS_CHANNEL` bir kerelik geçersiz kılar.

**Otomatik güncelleme:** `claude`, en fazla 24 saatte bir `claude-update --quiet` komutunu arka planda başlatır
(kilit dosyası ile tek kopya, günlük: `~/.cache/claude-code-ios/update.log`) ve hemen çalışmaya devam eder; başlangıcı hiç bekletmez.
Yeni sürüm bir sonraki açılışta kullanılır. Kapatmak için `claude-update --auto off` veya `CLAUDE_IOS_NO_UPDATE=1`.
Claude Code'un kendi güncelleyicisi kapalıdır (`DISABLE_AUTOUPDATER=1`); `claude update|upgrade|install` engellenir ve `claude-update`'e yönlendirir.

### Güvenli mod

Claude Code çökerse JIT katmanlarını kapatın (yalnızca yorumlayıcı; yavaş ama bellek hilelerine ihtiyaç duymaz):

```sh
CLAUDE_IOS_SAFE=1 claude          # BUN_JSC_useBaselineJIT/DFGJIT/FTLJIT/RegExpJIT=0
CLAUDE_IOS_SAFE=1 claude-update --force   # güncelleme öz testini de bu bayraklarla yapar
```

### Oturum açma ve kimlik bilgileri

* **`/login`**: `claude` içinde `/login` yazın, çıkan bağlantıyı başka bir cihazda (PC, telefon tarayıcısı) açıp giriş yapın ve gelen kodu
  Claude Code'a yapıştırın. Alternatifler: başka bir cihazda `claude setup-token` ile jeton üretip `CLAUDE_CODE_OAUTH_TOKEN` olarak vermek,
  ya da `ANTHROPIC_API_KEY` ayarlamak.
* **macOS Anahtar Zinciri iOS'ta yok.** Claude Code kendini macOS sanıp girişi `security` komutuyla Anahtar Zinciri'ne yazmaya çalışır;
  komut iOS'ta olmadığı için 2.0.0'da kod kabul edildikten sonra `Couldn't save your login` hatası çıkıyordu. **2.0.1**, `claude`'un
  PATH'ine küçük bir `security` taklidi (`/var/jb/usr/libexec/claude-code-ios/bin/security`, kaynağı `shim/security.c`) ekler. Taklit
  "yazılamayan bir anahtar zinciri" gibi davranır (okuma/silme: öğe yok, yazma: red); Claude Code de bu durumda girişi kendi dosyasına,
  `~/.claude/.credentials.json` (düz metin, `0600`) yazar ve oradan okur. Sistem genelinde bir `security` komutu kurulmaz; yalnızca `claude` ve
  onun başlattığı süreçler bunu görür. `claude doctor` "macOS Keychain is not writable" uyarısı verebilir; bu beklenen bir durumdur.
* **2.0.0'dan yükseltenler:** paketi güncelleyin, `claude` açın ve `/login`'i bir kez daha yapın.

### Bilinen sınırlar

* **Özyinelemeli `fs.watch` çalışmaz (hiç tetiklenmez):** iOS'ta FSEvents yok; shim bu çağrıları boş kabuklarla karşılar. Dosya izleme tabanlı özellikler değişiklikleri görmez.
* **Dopamine'a özel:** shim, süreci `CS_DEBUGGED` yapmak için Dopamine'ın `jbclient_platform_set_process_debugged` çağrısını kullanır
  (yeni yazılan JIT sayfalarını çalıştırabilmek için). Başka jailbreak'lerde bu sembol yoksa yok sayılır ve JIT çalışmayabilir; `CLAUDE_IOS_SAFE=1` deneyin.
* `mmap(MAP_JIT)` bu çekirdekte reddediliyor; shim düz bellek verip `mprotect` ile RW/RX arasında geçiş yapıyor ve eşzamanlı JIT'i kapatıyor (`BUN_JSC_useConcurrentJIT=0`, WebAssembly JIT yok).
* Eşzamanlı arka plan güncellemesi sırasında açık duran eski bir `claude` oturumunun ikilisi silinir; o oturum çalışmaya devam eder ama kendi yolundan yeni süreç (`process.execPath`) başlatması başarısız olabilir. Oturumu yeniden başlatın.
* Anthropic'in manifest imzası (`manifestSignatureEnforcement`) doğrulanmıyor; yalnızca manifest'teki SHA-256 denetlenir (HTTPS üzerinden).
* Arama için sistem `ripgrep`'i kullanılır (`USE_BUILTIN_RIPGREP=0`), 400 MB'lık ikiliyi her aramada yeniden başlatmamak için.
* Anthropic yerel sürümün yapısını değiştirirse `retarget_macho.py` / shim güncellenene kadar `claude-update` yeni sürümü **kurmaz** (öz test başarısız olur), çalışan sürüm yerinde kalır.

### Kaldırma

`dpkg -r` / Sileo'dan kaldırma, indirilen Claude Code'u (`~/.local/share/claude-code-ios`) siler. `~/.claude`, `~/.claude.json` (girişiniz, ayarlarınız) **silinmez**.
`purge` ayrıca kanal ayarını ve önbelleği/günlüğü siler.

### Kaynaktan derleme

```sh
python build.py --verify       # dist/dev.tahakerem.claude-code-installer_2.0.1_iphoneos-arm64.deb (tekrarlanabilir)
python -I tools/verify_deb.py dist/*.deb
python -I tools/repo_add.py --repo D:/tahakerem.dev/repo --deb dist/*.deb
```

`shim/shim.c` ve `shim/security.c` kaynak koddur; `layout/.../libclaude-ios-shim.dylib` ve `layout/.../bin/security` cihazda test edilmiş derlenmiş hâlleridir (SHA-256 değerleri `build.py` içinde sabit).
`shim/build.sh` (zig gerekir) yeniden derler; zig çıktıya her seferinde yeni bir UUID/imza gömdüğü için bayt bayt aynı olmaz (`security` için ayrıca cihazda `ldid -S` gerekir).

## English (short)

**Unofficial. Not affiliated with, endorsed by or sponsored by Anthropic.** The package (~20 KB) contains no Claude Code and no Node.js.

2.0.0 runs the **current native Claude Code** on rootless iOS 15+. `claude-update` downloads the official `darwin-arm64` build from
`downloads.claude.ai/claude-code-releases/{stable|latest}` (zstd variant if `zstd` is installed), verifies its SHA-256 against Anthropic's
manifest, retargets the Mach-O to iOS 15 (`retarget_macho.py --ios-shims`), redirects a few missing imports to a small shim dylib
(`shim/shim.c`), signs with `ldid` (JIT entitlements), self-tests it (`--version`; `-p hi` without login must reach the auth check) and swaps it in
atomically, deleting the old copy. A build that fails the self-test is never installed.

* Default channel `stable`; `claude-update --latest` / `--stable` / `--channel X.Y.Z` switch (saved in `~/.config/claude-code-ios/channel`).
  `--force` reinstalls, `--keep-old` + `--rollback` keep/restore the previous copy, `--status` shows state.
* `claude` starts a background `claude-update --quiet` at most once per 24 h (lock file, log in `~/.cache/claude-code-ios/update.log`) and never waits for it.
  Opt out: `claude-update --auto off` or `CLAUDE_IOS_NO_UPDATE=1`.
* Safe mode: `CLAUDE_IOS_SAFE=1 claude` disables all JIT tiers (interpreter only).
* Login: run `/login` in Claude Code, open the printed link on another device, sign in and paste the code back (or use `claude setup-token` elsewhere +
  `CLAUDE_CODE_OAUTH_TOKEN`, or `ANTHROPIC_API_KEY`). iOS has no macOS keychain, and Claude Code (which believes it runs on macOS) saves the login with the
  `security` command; with 2.0.0 that ended in "Couldn't save your login". **2.0.1** puts a tiny `security` stand-in
  (`/var/jb/usr/libexec/claude-code-ios/bin/security`, source `shim/security.c`, on PATH only inside the `claude` wrapper) in front of it that behaves like a
  keychain that cannot be written: Claude Code then stores the login in `~/.claude/.credentials.json` (plain text, mode 0600) and reads it from there.
  Upgrading from 2.0.0: update the package and run `/login` once more. (`claude doctor` may still say "macOS Keychain is not writable"; that is expected.)
* Known limits: recursive `fs.watch` never fires (no FSEvents on iOS); the shim calls a Dopamine-specific API (`jbclient_platform_set_process_debugged`, CS_DEBUGGED)
  and was only tested on an iPhone 13 / iOS 15.1.1 / Dopamine; Anthropic's manifest signature is not verified (only the SHA-256 over HTTPS).
* Removing the package deletes the downloaded build; `~/.claude*` is never touched.
