# Source-only archival

Owner confirmed FTL completed on 2026-11-03. The accepted release is macOS 1.2.2.
Keep current Swift/C/Python tooling and tests, all 22 canonical authored batches,
glossaries, special-scene decisions, original editable XML/font templates, source
inventories and compact acceptance records. Every locale structurally loaded all
5,496 source-bound targets with protected-token checks; no new editorial pass is
claimed. At that November3 cutoff, Windows code, fonts/licenses and tests remained
unpublished. The separate November4 Windows delivery is recorded below.

## Restore and normal macOS build

```sh
Scripts/build-app.sh
```

Requires the macOS Command Line Tools/Swift 6.4 and matching SDK 27 used by the audit,
Python 3 standard library and normal system packaging tools. The default normal
builder validates/restores all 25 exact accepted payload files from the existing
private GitHub 1.2.2 installer, then compiles both arm64 and x86_64 Swift components,
checks the package, ad hoc signature, output size and archive readback. It no longer
depends on hidden historical QA directories or an installed game for repackaging.
Edited/mismatching recovered payloads are rejected without overwriting them.
Use FTL_RELEASE_DIR and FTL_SWIFT_SCRATCH_PATH for fresh verification paths;
existing app/archive paths are preserved. No installer is opened or game launched.
The full original source payload factory also passed before retirement. Explicit
FTL_REGENERATE_PAYLOAD=1 retains that development path, which requires the matching
owned original game, prepared native build and the bound integration/review inputs.
Translation/native behavior changes still follow their separate review gates.

For native/archive edits, reconstruct the exact accepted Russian base and full
multilingual archive without retaining a whole game backup in GitHub:

```sh
python3 -B Scripts/reconstruct_accepted_archives.py \
  --original-archive /absolute/path/to/owned/original/ftl.dat \
  --output dist/accepted-archive-reconstruction-new
```

The original must match SHA-256
`2f2d7107ced7498af188016fc2944e29572d9065119482803e094fc80b306b1d`.
Both archive stages are rebuilt from the pinned installer XML/font members and
verified against their exact accepted hashes. The original input is read-only;
output is restricted to a new project dist directory. Keep the original owned
game available through its normal licensed distribution. Runtime C++/Objective-C
sources rebuild separately with tools/build_multilingual_renderer.py; this was
also compiled from the retired source-only state. New native/translation changes
require new source-bound export/integration/review records; the old dated QA
paths in historical recipes are evidence locators, not retained work folders.

For source translation editing, restore the exact pinned field/control inventory:

```sh
python3 -B Scripts/restore_private_sources.py --group authoring-context
python3 -B tools/localize_text.py validate
```

The complete field inventory is 103,662,902 bytes; its 7,668,638-byte private recovery
ZIP is pinned in archival-sources.json. It is reproducible analysis, restored only
when the existing multilingual loader requires it; it need not stay installed.
The helper verifies archive/inventory/member hashes, preserves newer source and
publishes missing files independently without replacing an edited file. Current
XML templates, English/platform units, all 22 authored target batches and approved
glossary/source pins stay in Git. The original game itself is not redistributed.

## Recovery and historical evidence

The existing unpublished draft working-source-snapshot-2026-11-03 in
Master1C8/ftl-localization retains the current accepted Mac installer plus the
minimal authoring-context and current-release evidence archives. Follow the exact
hashes in archival-inputs.json, archival-sources.json and ARCHIVAL-EVIDENCE.json.
The prior whole working-source snapshot was retired after curated canonical
source was pushed and the smaller recovery inputs were independently downloaded
and restored. Verification builds are not published; repository visibility/history stay
unchanged and the repository remains writable.

All available current 1.2.2 RTL-caption and installer-launch evidence is preserved
with its exact existing judgments. The older 84-frame 046 originals and ZIP were
already absent before archival; native/verification.json remains their historical
summary, not a new claim that those raw originals were restored. No visual review,
new screenshot, game launch, provider/model call or production operation is part
of this archival audit.

After cold restoration and normal build verification, retire dist/, .build*, all
recovered ModPayload/field inventory copies, original non-source research exports,
old helper/queue/audit snapshots and installed build environments. Preserve only
canonical source, normal Git metadata and protected owner data. 88 historical QA
save/profile files were preserved locally as 20 unique objects in a verified 23 KB
PreservedSaves ZIP, with source-path/hash mappings. They are not uploaded and must
never be automatically restored over a live owner profile.


## Final verification, 2026-11-03

Source-only finalization passed. The full original factory build passed before
retirement (146.70s), then a fresh normal universal macOS build passed after
source-only cleanup and GitHub input recovery (120.35s). All18 Swift installer
fixture tests passed, current native renderer compilation passed (2.40s), and
accepted Russian/multilingual archives reconstructed exactly (1.91s). An unsupported
original was rejected for its precise hash guard without creating an output.
These checks do not open the game/installer or establish new runtime, translation
or visual acceptance. Windows was unaccepted source at this historical November3 cutoff.

All verification output, recovered inputs and compiler caches were retired again.
Only canonical editable source, normal .git metadata and the protected local-only
23,098-byte PreservedSaves ZIP remain. The exact old root-owned Windows QA tree
was removed by the fingerprinted direct-Terminal helper, with a successful receipt
and independent absent-path check. GitHub retains three pinned recovery archives
(total24,112,767bytes) and their305-byte checksum file in the existing private draft;
no whole working-folder archive, duplicate output or owner save was retained there.

## Windows delivery, 2026-11-04

The Windows installer uses the unchanged accepted1.2.2 multilingual XML/font payload,
plus the native Windows adapter and privately bundled licensed Noto fonts tracked in
this checkout. See Windows/README.md for the normal restore/build/package commands
and Windows/release-status.json for the precise artifact and acceptance boundaries.
The supported licensed Windows Steam1.6.14 original archive/executable must remain
available through the owner's normal game distribution; they are never redistributed.
The factory reads the exact hash-pinned originals from the existing game's owned
backup directory. MinGW i686 and x86-64 compilers/resource compilers are required.

A clean25-file payload recovery from the pinned private macOS release was exercised
on November4 before compiling and packaging the final normal Windows source. Every
restored hash and the unchanged target game-archive hash were checked. The native
builder freezes its complete generated header/font/source closure before compiling.
Diagnostic batch DLLs are separately built and explicitly rejected by packaging;
the release DLL excludes that command channel. The normal build does not require
historical QA runs, VM screenshots or diagnostic DLLs. Native GUI game tests and
real NTFS installation tests have their distinct recorded acceptance boundaries.

The accepted Windows ZIP (62,924,770bytes) and compact required evidence ZIP
(6,503,912bytes) are retained in the same private draft Release. Both were independently
downloaded, SHA-256 checked and completely read back. Exact hashes and acceptance
boundaries are recorded in Windows/release-evidence.json. The VN Revival public ZIP
was also downloaded through the guarded CLI and matched the same exact hash.

## Finalization, 2026-11-05

Verified that the live VN Revival game page serves the Windows and macOS 1.2.2
download links, exact checksums and platform guides. The focused production
content audit returned zero issues.

Freshly downloaded all five pinned recovery ZIPs and the checksum file from the
existing private GitHub draft (93,541,960 bytes total). Verified every archive
and both indexed evidence inventories. Restored all 25 payload files and the
authoring inventory, validated the 5,496 Russian source-bound targets, and
reconstructed both accepted macOS game archives from the owned original.
The normal universal macOS build and the normal Windows build and packaging
passed. The rebuilt Windows game archive and patched executable matched the
accepted versions. GitHub retains the exact published installers because the
verification packages are separate builds. No new game runtime or visual
acceptance was established.

Removed 37,529,105,207 logical bytes of generated files, including the restored
build inputs. The two QA save archives in PreservedSaves stay local. The November
4 archive maps 241 save/settings paths to 38 verified unique objects.
Source-only archival is pending removal of 83 root-owned retired Windows QA
directories (310,780 logical bytes) through the reviewed owner Terminal helper.
