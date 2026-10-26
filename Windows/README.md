# Windows installer adaptation

The Windows 10/11 x64 build installs the same Russian VN text into the existing Steam FTL
1.6.14, build 4710954. It preserves all ten built-in language IDs and appends
`ru-vnrevival` with the display name **русский VN**. All nine official translation
overlays, including Russian, remain byte-identical. No game copy is distributed.

The proven Stardew Windows installer supplies the native window, automatic worker,
status/error/success states, retry, folder selection and launch action. The FTL
engine adapter uses the same child-process/status-file contract. It has no
PowerShell, .NET, Python, model service, network download or player-save dependency.
Base revision and file hashes are in `BASE-ADAPTATION.json`.

## Build and validation

Run `./Scripts/build-windows-app.sh` from the canonical FTL checkout on this Mac.
It uses the installed MinGW cross compiler and resource compiler, the existing
app icon and the verified authored payload. The producer checks all 16 source XML
files against the shared source. Windows adds only `fonts/ja/ja.zip` to the macOS
archive inventory; that member is preserved. The manifest binds the complete
supported source/result archive and executable hashes. There are 5,493 archive
units; the three macOS-only startup strings are outside this Windows package.

`tools/prepare_windows_installer.py` generates the bounded native patch, verified
payload, binary manifest and its compiled SHA-256 identity. It never installs.
`Windows/Resources/` is generated and excluded from Git. The finished ZIP and
extracted installer remain in this project's `dist/` directory. Existing builds
are retained under `dist/windows-builds/` before replacement.

`python3 Tests/test_windows_installer.py` runs the actual Windows core through the
existing CrossOver Steam bottle against disposable, non-runnable two-file fixtures.
It verifies initial install, Unicode paths, no-op repeat, both rollback boundaries,
actual interrupted-state continuation, unknown modifications, bad payloads,
external edits after interruption and exclusion of test-only fault controls.
The live game is checked unchanged throughout fixture testing. Cross-volume fixture
inputs require temporary copies instead of hard links; they are removed only after
exact fixture ownership/content checks. This does not create a playable game copy.

The separate `Tests/test_windows_locale_abi.cpp` checks the same 24-byte x86 GCC
SSO string thunk at three independent code allocations and runs native destructors.
It does not substitute for booting the real game. `tools/check_windows_native_locale.c`
reads the actual running Windows module/vector to verify the eleven registered
locale IDs. It does not send UI input or establish visual acceptance.

## Replacement and recovery contract

The game folder's `.vnrevival-ftl-ru/` contains the verified original archive and
executable, an ownership marker, an exclusive install lock and the installed receipt.
All staging and replacement stays on the same filesystem. Unknown source versions,
unknown edits, unexpected staging files, reparse points and a running target game
are rejected. Backups must retain the pinned source hashes.

Each file replacement is atomic; the archive/EXE pair is not a filesystem transaction.
A durable prepared journal and verified previous-file backups cover both writes.
Recovery validates both components before any rollback. It restores the prior pair
and then restages/completes the current package on the same fixture. This is verified
continuation through rollback, not a claim of completing old staged writes directly.
An external edit after interruption blocks automatic recovery and preserves evidence.

The native delta increases the 10-string allocation/capacity by one, initializes an
SSO slot in an existing code-padding thunk, and publishes the extended end pointer.
The displaced absolute instruction's PE relocation is removed; the thunk has no
new absolute addresses. The actual game ran at its preferred image base; the separate
ABI test checks the thunk at different code addresses. No broad native patcher or
additional language menu was introduced.

## Actual result and limits

`test-receipt.json` records nine passing fixture checks. `install-verification.json`
records the actual auto-discovered CrossOver installation, complete 3,219-member
readback, original backups, finalized journal and unchanged profile immediately
after installation. The distributed core also rejects reinstalling while the exact
real Windows game process is running. `native-runtime.json` records the running
FTLGame.exe's eleven locale strings and its actual module base.

Windows Steam was offline and displayed a Cloud synchronization warning before
launch. The task-owned game was launched with existing save files write-denied.
`runtime-restoration.json` distinguishes unchanged original saves from one newly
created `ae_prof.new.sav` temporary. That exact run-created temporary was verified
byte-identical to the old profile and removed; original save bytes, the final save
set, ACLs and modes are unchanged. No old save was restored over current owner data.

Use the actual Windows Steam library for runtime QA and verify FTLGame.exe identity.
A generic CrossOver URL launcher or a visible native `com.example.FTL` application
does not establish that the Windows game is under test. A separately running native
macOS FTL process had uncertain ownership and was left untouched.

CUA could operate Windows Steam but could not address the Windows installer/game
windows. Therefore button interaction, picker selection, restart persistence and
full Windows glyph/layout QA remain unverified. No Windows screenshot is marked
accepted, and no full visual-release claim is made. The existing Russian wording
and macOS visual findings remain open in
`localization/ru/audit/owner-review-002/SUMMARY.md`; this adaptation does not edit
translations or assume that macOS rendering evidence applies to Windows.

No publication, upload, site deployment, repository push, bottle/server shutdown
or modification of the base installer project is part of this delivery.
