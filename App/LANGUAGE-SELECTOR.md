# Installer launch language

Installer 1.2.2 (build 10204) adds a native **Game language** menu above
**Launch game** after installation. It installs all 22 VN Revival packs, then
offers the 32 native game entries: 10 official entries plus those 22 packs.
Names come from the installed FTL XML. English uses FTL's empty runtime code.
The initial selection is the current valid `settings.ini` language; a missing
or unsupported setting defaults to the package's existing Russian VN code.

Launch checks that the selected FTL executable is closed, atomically saves only
the selected language value in `~/Library/Application Support/FasterThanLight/settings.ini`,
verifies the write, and opens the existing Steam `212680` URL. Comments, line
endings, other settings, file permissions and save files are preserved. Missing
settings are created on launch. Duplicate language entries, invalid UTF-8,
symlinks and unsupported selections fail without opening Steam. If Steam
cannot open, the selected language remains saved and the installer stays open
with an error and the language menu available.

This is a small change to the existing FTL adaptation of Stardew's installer;
the historical base revision is `661001f66aeb678c9fca9a5d86bc1a049792af1a`.
No base-project files or translation text were changed.

## Verification and artifact

- `Scripts/test-swift.sh`: 18 tests passed, including all packaged display names,
  XML catalog assembly, Arabic/Hebrew/Persian/English switching and reopening,
  first use, unchanged repeat, CRLF/comments/permissions/save preservation,
  invalid input, symlinks, running-game refusal, and Steam failure.
- Launch tests replace the running-game check and Steam opener with closures;
  they verify ordering and persisted values, not a real game launch.
- `Scripts/build-app.sh --prepare-only`: universal arm64/x86_64, ad-hoc signature,
  package hashes and final ZIP member readback verified.
- The actual candidate CLI installed all 22 packs into a fresh disposable FTL
  fixture. Repeat preserved every fixture file's bytes and mtime. The owner game,
  settings and saves retained their hashes and mtimes. No game was launched.
- Native installer UI interaction and a real Steam launch were verified on
  October 28. The same Steam-launched PID rendered Hebrew Settings labels.
  Reopening the installer retained the selected language. See
  `App/INSTALLER-LAUNCH-20261028.md` for evidence and test boundaries.

Local candidate:
`dist/releases/installer-1.2.2-10204-candidate/FTL-VN-Installer-1.2.2-macOS.zip`
(6,210,290 bytes). Packaging and fixture receipts are linked by
`App/language-selector-update.json`.

The RTL runtime and translations are exact copies of the verified, prepared
10203 candidate. `--prepare-only` checks that input archive, its pinned receipt,
current configuration, translation bytes and runtime hashes before reusing it.
It writes a local candidate with `publicationReady: false`. The regular payload
factory requires the separately bound caption-placement acceptance. All 12
affected frames and the Arabic source-pixel padding crop now satisfy that
narrow gate. Fine-glyph and content-context questions remain recorded in the
full screenshot reviews; gallery replacement is separate. Keep the 10203
receipt as immutable runtime-input provenance. The final installer is
`dist/FTL-VN-Installer-1.2.2-macOS.zip`, with the exact tested installer code,
translations, runtime and icon; the manifest release version is updated to 1.2.2.
