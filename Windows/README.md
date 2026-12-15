# Windows multilingual installer

The current Windows candidate packages the same pinned multilingual text as the accepted
macOS 1.2.2 release. One native x64 installer contains all 22 VN locale layers. The native
game selector retains the ten built-in language entries and adds 22 VN entries; no
translation is generated on the player's computer. Current evidence and unfinished gates
are recorded in `Windows/release-status.json`; a build alone is not release acceptance.

## Current build recipe

From the canonical FTL checkout, restore the hash-pinned shared payload, build the
Windows native adapter from the supported owned originals, then package the installer:

```sh
python3 -B Scripts/restore_archival_inputs.py --input accepted-macos-1.2.2-payload
python3 -B tools/build_windows_multilingual_probe.py --output dist/windows-native-NEW
./Scripts/build-windows-app.sh --native-build dist/windows-native-NEW
```

The source inputs are the verified original Windows Steam FTL 1.6.14 archive/executable
in the existing game's owned backup directory. Their supported SHA-256 values are pinned
in `tools/build_windows_multilingual_probe.py`; unsupported inputs fail before patching.
The factory requires the installed i686/x86-64 MinGW compilers/resource compilers, Python 3,
ImageMagick and macOS packaging tools. Players need none of those tools. Packaging checks
every archived member, the three-component manifest/runtime identity, x64 installer/core,
font licenses, exclusion of the original game/EXE and a 100 MB package limit.

Both installer executables declare `asInvoker`. The worker manifest is embedded
by the normal Windows builder, including in its fault-test binary. To check for
the startup regression, open the packaged installer from a normal Windows desktop
with a clean supported Steam copy and verify that automatic installation finishes.
The previous worker could fail to start with Windows error 740.

Caption metadata stores plain ordered text rows and a shared parameter table instead of
one enormous C++ initializer. The November4 change reconciled all 2,667 complete caption
rules, locale styles, headings and event/tip strings against the prior generated source.
That metadata repair preserves authored wording and the original caption constraints.

The Windows renderer now aligns GDI glyphs to FTL's bitmap-font baseline. Native
text buttons center the complete measured ink inside their existing rectangles,
including multiline captions, accents and descenders, while preserving each draw's
RGBA color. The language picker fits its complete labels inside the native cells.
Gameplay choice paragraphs align right for RTL locales, and their native hitboxes
move with their text. The supported ChoiceBox includes ten pixels above its print
origin; matching only the text origin leaves an invisible old hitbox behind.
Menu controls retain their native layout and all official locale rendering paths.

Bounded multiline weapon captions pack measured glyph ink with a clear pixel between
lines instead of spending their field on GDI leading. The actual HUD ink is fitted
inside its 23-pixel name band, clear of both borders and the native slot numeral.
The final draw already subtracts the four-pixel raster inset; placement must not
subtract it again. Regression: a full23px Hebrew label starting at native y19
must paint within y15..38, leaving the slot numeral at y41 clear.
Every packed line is
compared byte-for-byte with its original raster before use. This preserves marks and
characters while allowing the normal readable caption size. Paragraphs and unbounded
measurement retain their original spacing and natural advance. Small text uses the
existing shared minimum-brightness policy while preserving hue, alpha, hidden text
and black text. No translation wording,
gameplay controls, original artwork or game archives are redistributed.

## Current Windows QA

`python3 -B Tests/test_windows_multilingual_transaction.py --run dist/validation/installer-site-update-20261027/NEW --native-timeout 180` tests the real
three-file core on local WindowsNTFS, using non-runnable miniature fixture contents.
It retains owner-profile baselines, exact target/receipt checks, injected rollback,
real interruption/continuation, legacy migration, foreign-runtime/external-edit rejection,
and command/output receipts. It does not replace full-payload installation or game QA.

Guest QA command children run through the task-owned GUI helper in
`tools/windows_qa_hidden.c` with `CREATE_NO_WINDOW`. Stdout/stderr and child PID/creation
identity are retained separately; only an atomically published result establishes the
child's outcome. Parallels can report 0 for an accepted GUI dispatch whose child later
returns 17. Do not treat launcher acceptance as a passed test or resubmit an unknown run.

`tools/run_windows_vm_probe.py` freezes one artifact/helper and uses a separate local
NTFS game/profile for one bounded scene. It reads the native configured locale by
default; `--force-locale` is diagnostic and does not prove selection/persistence.
Preparation and game-observation allowances are separate. Capture raises only its owned
FTL client temporarily, restores its prior window layer and leaves foreground browsers
untouched. A failed/obscured capture is not visual acceptance. On observer loss, reconcile
the same native helper/owned child and owner hashes before another launch;
`tools/reconcile_windows_vm_probe.py` performs read-only reconciliation of completed
explicit-locale scene runs. Use `tools/review_screenshots.py` and `SCREENSHOT_REVIEW.md`
for fresh pinned Sol/high visual packets after capture/restoration; never substitute
runtime markers, metadata or compressed-input preparation for actual image review.

`tools/build_windows_vm_helper.py` freezes its complete helper source closure before
compilation. `--batch` builds the temporary multi-scene helper used by
`tools/run_windows_vm_batch.py`. Its explicit configuration-bound plans cover the
chooser, settings, hangar, weapon tooltip, initial event and guarded continuation to
gameplay. Native event text is cached: each locale must start a fresh owned game.
The continuation guard requires the verified source-bound event, one native choice,
matching visible RTL hitbox geometry and a real hover selection before clicking.
It then requires the event modal and event body to disappear while the native gameplay
HUD is painted. A screenshot alone does not prove this transition.

The renderer's `--qa-batch` build exposes this diagnostic channel only at compile time.
The installer factory specifically rejects such builds before creating output. Ship
only a separately built normal DLL, then verify the extracted ZIP's actual core and
full payload with `Tests/test_windows_delivered_install.py`; miniature transaction
fixtures do not establish full-payload installation. The GUI and Steam launch action
are unchanged from the proven base; a direct native fixture launch does not test Steam.

The owner explicitly declined an exhaustive per-language runtime matrix on November4.
Current acceptance uses representative LTR/RTL/script checks, actual first/last picker
selection and persistence, native gameplay continuation, transaction failure paths and
the final ZIP installation. Other locale/branch checks remain unrun.

## Historical Russian-only adapter evidence

The following records describe the earlier 1.1.x Russian adapter, not the current
multilingual release or current owner authorization. Retain their exact evidence
boundaries; current work does not inherit their runtime/visual acceptance.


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
