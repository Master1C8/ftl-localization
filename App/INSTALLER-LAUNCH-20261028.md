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

## Publication and measured usage

The macOS archive and displayed release version are now 1.2.2. ModFiles81 is
6,210,289 bytes with SHA-256
`7045bda1bf69692e8ad1ac8e5963e60989656dd250a0f3fc75c1d8d20133310a`.
CLI stored-byte readback matched; repeat sync returned SKIP. All31 public game
pages passed version/wording inspection. The version hook appended an empty
current-version metadata row and retained the historical row and descriptions.
The site registry still lacks a matching artifact metadata entry; its reported
sourceCommit remains null. This was retained as a metadata notice, not treated
as an archive/runtime failure or permission for deployment. Publication and
per-write evidence are in `App/site-installer-release-20261028.json`.

All workers used gpt-6.1-sol/high in fresh restricted processes. Cached input is
part of input, and reasoning is part of output; neither subset is added twice.
The failed main-menu judgment is included. Persian/Hebrew frame reviews completed
with caption placement accepted and separate fine-glyph/content uncertainty;
Hebrew Settings fully passed its original frame review. Actual launch Settings
confirmed Hebrew, while mixed-paragraph coverage remained unexercised there.

| Worker/packet | Input | Cached input | Output | Total |
|---|---:|---:|---:|---:|
| Launch menu | 32,707 | 23,040 | 779 | 33,486 |
| Launch Settings | 32,824 | 15,616 | 1,466 | 34,290 |
| fa 2 | 33,384 | 16,000 | 1,418 | 34,802 |
| fa 3 | 49,838 | 39,680 | 1,638 | 51,476 |
| fa 4 | 49,710 | 32,000 | 1,715 | 51,425 |
| fa 5 | 49,930 | 32,128 | 2,415 | 52,345 |
| he 2 | 49,656 | 39,424 | 2,260 | 51,916 |
| he 3 | 33,353 | 23,424 | 1,202 | 34,555 |
| he 4 | 49,781 | 32,128 | 2,055 | 51,836 |
| he 5 | 33,480 | 16,000 | 1,897 | 35,377 |

Worker subtotal: 414,663 input (269,440 cached), 16,845 output, 431,508 total;
10,936 reasoning tokens are included in output. No descendant workers were used.

Coordinator measurement is mixed implementation, testing and orchestration,
not an exact orchestration-only allocation: 24,780,986 input
(24,660,608 cached), 50,840 output,
24,831,826 total; 29,287 reasoning is within output.
The cutoff is 2026-10-28 05:02:42 Asia/Ho_Chi_Minh, measured as one cumulative
delta from the recorded pre-review baseline. This supersedes no worker counters
and is not added separately for each worker. Later publication, commit, reporting
and platform overhead are unmeasured; the current report cannot measure itself.
Usage is tokens, not monetary charges.
