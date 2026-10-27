# Installer launch acceptance

The unmodified 1.2.2/10204 installer offered all 32 native language entries,
remembered Arabic and Hebrew after reopening, saved the chosen runtime code,
and opened Steam app 212680. Final acceptance used the same Steam-launched
PID 15176 from startup through the Settings capture. The independent review
read Hebrew אפשרויות, תצוגה, משחקיות, שמע, סגירה and מחיקת / פרופיל.
No QA environment or forced game-locale override was used.

The first main-menu review used an incorrect acceptance condition: those labels
are image assets loaded by `MainMenu::UpdateButtonLanguage`, and the owner
intentionally retained all original images. Its failed judgment remains intact
but does not diagnose a launch-language defect. Rendered Settings text is the
functional locale evidence. The Settings review retains mixed-paragraph coverage
as unexercised; separate native renderer reviews cover other scenarios.

## Repeatable guarded procedure

Use `tools/verify_installer_launch.py` with explicit new run and app paths.
All game/installer UI actions use CUA. It freezes its helper inputs, refuses an
already running game, snapshots known product files and receipt, protects
existing saves and Steam data with the proven native ACL guard, and watches a
finite interval. Permit FTL's newly created `ae_prof.new.sav`; denying that
temporary file distorts startup. Preserve that test output and remove only this
known, newly created staging file after the game stops. Never restore old save
contents over player saves.

Wait for the exact launch PID and `Running Game!` before inspecting a text panel.
Use native 1280×720 capture, then the prepared WebP review queue. CUA's game-window
capture is 2560×1496; the native content crop excludes a 28-point titlebar.
The proven Options content coordinate (1105,538) maps to (2210,1132) in that CUA
capture. Verify the resulting panel before crediting the action.

Do not refresh an application's accessibility state after Launch has terminated
the installer or after Quit has ended FTL: a refresh can reopen it. Recheck the
exact PID through the guard instead. Earlier runs and unexpected extra launches
remain in the evidence; only live-003 establishes the final single-PID path.

Product replacement, profile restoration and ACL restoration are separate writes,
not a filesystem transaction. The watchdog checks exact known product states
before restoring and preserves unknown modifications for reconciliation. The
three completed runs restored product files, receipt, settings, log, ACLs and
original save bytes. Test-created save staging was preserved separately and
removed. No gameplay was started.

## Release evidence

Evidence root: `dist/validation/installer-launch-20261028`.

- `live-003/launches.jsonl`, `loaded.json`, `restoration.json` and the native
  Settings capture bind the actual Steam process and original-profile recovery.
- `settings-review/review.json` verifies the rendered language. The original
  main-menu review is retained under `launch-review` with its wrong assumption.
- `caption-alignment-acceptance.json` binds all 12 repaired RTL frames plus the
  Arabic padding crop. Caption geometry passes; full screenshot glyph/content
  uncertainties remain explicit and do not become a blanket visual pass.
- `final-artifact-equivalence.json` proves the final archive has byte-identical
  tested code after signature removal and exact translation/runtime/icon files.
  Only manifest releaseVersion 1.2.1→1.2.2 and derived signatures differ.
- 18 Swift tests passed again with the final payload. Universal signatures,
  package checksums and every ZIP member were verified.
- `review-usage.json` records all ten new model requests, including the failed
  main-menu judgment. Current production's three confirmed translation-usage
  records are retained, not replaced with the incomplete diagnostic probe.

The website operation is a narrow macOS archive replacement and release-version
update through the project CLI. It preserves Windows, translations, gallery,
visibility, publication, glossary and changelog descriptions. Each write has its
own CLI transaction and readback; verify archive identity before updating the
version. The existing screenshot-gallery update remains a separate unfinished
scope.
