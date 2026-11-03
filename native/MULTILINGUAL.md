# Native multilingual integration

The macOS x86_64 adapter keeps the ten official languages and the existing Russian VN locale, then adds the 21 explicit entries in `App/multilingual-native.json`. The text archive retains all 2,837 existing image members byte-for-byte. The owner excluded image localization; baked image labels remain as supplied by the game.

The runtime consists of the patched executable, `ftl.dat`, and two files in `Contents/Resources/VNRevival`: `FTLMultilingual.dylib` and `multilingual-native.json`. CoreText handles the new locales, including script fallback, shaping and explicit RTL paragraph direction. Official and existing Russian text keeps its original rendering path. Font roles and control geometry remain native; caption budgets repair actual field overflow.

In RTL locales, explicit RTL paragraph direction applies only when the value contains a strong RTL character. Pure Latin abbreviations such as `Markan.` retain natural LTR direction and their trailing period; Latin-leading mixed Arabic, Persian and Hebrew strings still receive RTL direction. `test_coretext_paragraph.mm` exercises actual x86_64 CoreText run positions for both cases. No stored name or punctuation is rewritten.

Run commands from `/Users/antonkrutov/Desktop/FTL`. Each build output must be a fresh directory. Builders reject an existing output or an unsupported input hash.

```sh
ftl_locales=(es-419 ko tr zh-TW th vi id uk ar cs hu nl fa ro hi fil el bg sr sw he)
python3 -B tools/build_multilingual_native_patch.py --locales "${ftl_locales[@]}" --output dist/native-executable-new
python3 -B tools/build_multilingual_payload.py --locales "${ftl_locales[@]}" --base-archive dist/validation/multilingual-integration-20261026/pilot-native-011/product-ftl.dat --output dist/native-text-new
python3 -B tools/build_multilingual_renderer.py --output dist/native-renderer-new
```

The payload builder requires all 5,496 authored units and the exact clean independent review binding for each selected locale. It exports 5,176 named fields, 138 inline fields and 179 name fields per locale. Three platform startup fields are not rebound by this native archive mechanism. The immutable renderer build records every source/configuration hash and verifies its ad-hoc signature.

`prepare_multilingual_layout.py` reproduces the caption policies from exact field selectors. The profile-deletion image is161×90 including transparent/shadow/bevel margins. Post-upload Dutch source/WebP inspection found an approximately134px inner field and approximately137px caption ink under the140px rule. The current source budget is120px for the full logical caption and native split-line consumers, reserving internal padding; native and delivered-image recapture is pending. The old sprite-width assumption did not establish usable caption width. HUD jump captions use the actual native24 role, rather than the unrelated native11/12 roles. Small-script minimum caps remain bounded by each physical field: weapon captions retain30px height; the drive heading permits20px glyph height aligned above its native12px band. Full logical strings stay intact. Bisection measures the same CoreText layout used for drawing; a single proportional shrink can become unnecessarily small when the result changes from two lines to one.

The crew-customization caption uses the native96×24 field with a20px alignment band. Hindi and Greek have a12px minimum cap within that field. Their independently reviewed native adaptations are `अनुकूलित करें` and `Προσαρμογή`; the Greek title case preserves the noun and accent while fitting the actual field. Other locale captions and controls retain their own configured budgets.

The small-text contrast policy scales RGB together to preserve hue and alpha. Black labels, already bright colors and ordinary text roles retain their exact values. The crew-customization rule raises faint cyan as well as gray; the former gray-only policy skipped this actual native label color. Its native log records actual before/after colors; the pure color fixture verifies only that boundary. Native original-image review remains mandatory for readability and surrounding visual hierarchy.

The renderer030 candidate retains current-frame drive-caption draws and replays them after the native equipment modal wash within the uncovered1280×84 top HUD strip. Native scissor, color and tint state are restored; equipment panel pixels and image assets are not rewritten. The frame/equipment/drive composition hooks run in production, while scene files and the deterministic crew regression require the explicit isolated QA environment. A successful native draw log alone does not prove final-pixel readability; this candidate still needs its bound visual acceptance.

The supported native weapon `InfoBox::SetBlueprint` hardcodes a323×252 frame independently of the localized body. The new-locale adapter measures the same resolved title/body and optional warning with the native font roles, grows the native frame, and lets the native secondary-tip constructor measure its own contents. Widths297/299 retain padding inside the seven-pixel frame borders. Translations, gameplay controls and image assets remain unchanged; official/Russian calls delegate their original path. The Hindi regression exercises a body that exceeds the original fixed frame; the Persian regression exercises right-edge containment.

`CrewBlueprint::ShortenName` originally erases one byte while fitting a name to 50 px. A long Greek name reproduced a partial UTF-8 suffix and an abort in font measurement. `FTLUTF8Tail.hpp` and the verified 19-byte native call-site replacement erase one complete final grapheme for the new locales. The original preset lookup, token choice, width limit and period suffix remain in native code. Existing official/Russian behavior delegates the original erase. The executable thunk fixture and deterministic in-game regression reproduce the original failure and verify the repaired path.

```sh
clang++ -std=c++17 -arch x86_64 -framework Foundation -framework CoreText Tests/test_utf8_crew_tail.mm -o dist/test-utf8-crew-tail
dist/test-utf8-crew-tail
python3 -B Tests/test_native_cow_files.py
python3 -B Tests/test_native_fixture_files.py
python3 -B Tests/test_multilingual_live_identity.py
python3 -B Tests/test_multilingual_install.py
clang++ -std=c++17 Tests/test_small_text_contrast.cpp -o dist/test-small-text-contrast
dist/test-small-text-contrast
clang++ -std=c++17 -framework Foundation -framework CoreText Tests/test_coretext_height_fit.mm -o dist/test-coretext-height-fit
dist/test-coretext-height-fit
```

Native QA uses `run_multilingual_native_qa.py` and a new owned run directory. It freezes the runner, helpers, signed renderer and registry. The installed archive/executable are temporarily replaced under the existing installer lock. The real profile and Steam save paths have verified temporary write guards; the game is routed to its isolated QA profile. Every attempt independently restores exact owned product states and the original profile ACL/modes. It never restores old save contents over the owner's files. Unknown owner modifications stop reconciliation.

The optional `--settings-from` accepts exact saved settings only from a task-owned `dist` path with exactly the expected runtime code. The fixture pins the copied bytes instead of rewriting their locale. This verifies continuation from an actual UI selection after native restart. A file read immediately after clicking can precede the native settings write; retain that observation and reconcile the later saved file and restart before declaring persistence broken.

APFS independent-inode clones prepare backups, install candidates and restore originals without allocating another full archive each time. Later writes to a clone cannot alter its source. The runner requires at least 1 GiB free before starting. Product directory/archive/executable updates are separate writes with tested owned-state rollback, not one filesystem transaction.

Compile the native capture/input helpers from `tools/capture_ftl_nominal.swift`, `tools/ftl_owned_input.swift` and `tools/isolate_ftl_qa_mouse.swift`. The active queue snapshots both binaries and sources. CoreGraphics input requires the explicit owner authorization receipt, exact live PID/window, sealed artifact identity and deadline. The mouse filter uses `CGEventTapCreateForPid` only for that QA process; no keyboard or other-application events are filtered. It prevents hardware mouse drift from replacing the test hover. Session-tap client buttons, post-time timestamps and observed native frames establish delivery; actual scene/tooltip observations establish navigation. Equipment hover queries locate Artemis semantically within a bounded weapon row.

`run_multilingual_capture_queue.py` serializes game ownership. It stops on the first unexpected state, retains completed frames, writes bounded failure evidence when possible and leaves restoration to the independent supervisor. Reconcile an existing run/status before any retry. A lost observer is not an exited game or queue. Do not edit the immutable dependency snapshot of a live job.

The explicit `native-bridge` QA backend avoids the global pointer/focus dependency.
Only an isolated launch receives `FTL_QA_INPUT_FILE`, its exact canonical run path,
and the existing profile/scene guards. The in-process bridge accepts a finite
scene/coordinate/key route with PID, expiry and once-only command identity checks.
It calls the supported native `CApp` mouse/key handlers on the game thread;
the native UI, scene transitions, tooltip selection and renderer still run.
It posts no OS events and does not activate or operate another application.
The exact-PID mouse filter remains enabled to isolate hardware events; it leaves
the global pointer and other applications alone. Filtering by itself did not
prove the native-menu failure cause: its successful pilot recorded no dropped
events. Disassembly established that `CApp::OnMouseMove` updates `MouseControl`
position, while the normal `OnLoop` separately updates menu/GUI hover flags.
The bridge therefore refreshes those same native `MainMenu::MouseMove` or
`CommandGui::MouseMove` handlers immediately before the direct click. A delivered
callback still needs the collector's independent actual next-scene assertion.
`ftl_native_qa_input.py` checks the sealed live session and exact native capability,
then waits for a matching acknowledgment. Delivery is separate from the collector's
actual next-scene and tooltip observations. Normal launches have no bridge enabled,
no command-file reads and no input capability. The earlier CoreGraphics backend
remains available with its explicit authorization and unchanged ownership guards.

The four requested scenes are settings, hangar Artemis tooltip, new-game introduction and equipment Artemis tooltip. `capture_native_scene.py` validates the exact scene before and after capture. ScreenCaptureKit captures the owned window at nominal resolution; the native titlebar is excluded losslessly. Delivered frames are 1280×720 PNGs with no resizing or retouching. Their output directory contains PNGs only; receipts, failed attempts and metadata stay outside it.

After all 84 frames and all attempt restorations are verified, `prepare_multilingual_native_review.py` freezes the complete native manifest and creates disjoint four-frame locale ledgers. Use the screenshot skill's bounded `next`/`apply` packets with fresh approved reviewers. Every original needs actual visual inspection. Technical capture, glyph coverage and native integration do not imply visual acceptance. Tiny native 6/8 px text and every RTL frame retain their full readability/bidi checks. Review metadata stays in private QA output.

`native_capture_compatibility.py` permits exact earlier originals only for explicitly proven unaffected locales. It verifies immutable build sources, a narrowly constrained paragraph-header change, effective per-locale configuration, real CoreText equivalence, unchanged locale text/name values and all image assets. `retain_multilingual_native_captures.py` copies PNG bytes and links the original capture/restoration evidence without inventing a new launch. Capture receipts keep their actual source artifact. This proof never transfers a judgment between different image slots or substitutes for reviewing the original. RTL locales affected by the paragraph change and Greek affected by its caption change require new native captures.

`install_multilingual_native.py --batch <batch> --review <accepted-review-directory> --receipt <new-receipt>` requires all84 restored captures and all84 accepted per-image judgments bound to the same renderer, registry, executable, archive and exact slot bytes. Pending, uncertain, failed or stale review evidence blocks installation before product writes. It preserves the existing Russian backup and creates a separate multilingual journal/backup. It never launches the owner's real profile or changes its settings. An unchanged repeat verifies the installed hashes; an unknown or different installed state is preserved for reconciliation. Installation and per-image visual acceptance remain separate receipts. This workflow does not publish or deploy a release.

The large c&cnew ship-name role preserves the native baseline inside the original name field. A fixed top inset is insufficient: CoreText fallback faces have different ascents, and Thai marks and Cyrillic tails need different clearance. The renderer records actual line ascent and ink bounds, prefers the native font_data baseline36 at print anchor y7, and bounds ink to y16..48 inside the original borders. Names taller than32px are fitted as complete strings before positioning; ordinary names keep their size. FTLNativeFontPlacement.hpp identifies the exact supported native role and computes the bounded baseline. A production ShipBuilder::OnRender wrapper scopes the change and restores its flag on return. Other roles and the three non-hangar QA scenes keep their previous placement. Every affected hangar still needs a fresh native capture and independent visual judgment; font metrics are not pixel acceptance.

Capture compatibility may be restricted by both locale and native scene. The verifier normalizes the complete declared source delta, pins every compiled source and external configuration, and excludes the hangar from this placement boundary. The same guard accepts actual earlier settings/event/equipment records and rejects an earlier hangar record for the intended affected-scene reason. Chains intersect both scopes. Exact retained PNGs keep their actual earlier artifact hashes and reviewer attribution; compatibility never manufactures a new visual judgment. The final candidate still requires84 individually accepted slots before installation.


To stop a serial capture queue, write its own stop-after-locale.json with kind=stop-after-restored-locale, the exact absolute batch path, and a reason. The immutable worker checks it only before the next locale, after the current game and product/profile restoration have completed. Preserve the fulfilled request and queue receipt. Do not interrupt the parent observer to request an ordinary stop: process lifetime cleanup can end its independent supervisor before restoration. If an observer is interrupted, reconcile every recorded PID and surviving child, verify actual product/runtime hashes and owner profile bytes, and use only the exact run backups and guard metadata to restore owned states. Never overwrite owner saves or infer a guardian receipt from a dead process. The renderer046 pilot exercises a real stop during capture, full restoration, no next launch, and continuation in a second immutable queue snapshot.


Renderer046 local delivery is recorded in native/verification.json. All21 added locales are installed alongside the existing11 entries; its84 original1280x720 screenshots passed native independent review. This receipt does not accept later registry047 changes or the separately encoded hosted images. The21 affected hangars are046 originals; the other63 retain exact earlier pixels with scene-scoped source/configuration applicability and their actual judgments. The installation postcondition was checked before an unchanged repeat reported already-installed-exact. All2837 image members, all five owner-profile files and the identified unrelated working-tree files remain unchanged. The owner profile was not launched. Three platform startup fields remain outside the native archive binding. CLI installer paths are canonicalized before provenance checks, so documented relative invocations bind the same absolute evidence.

Windows QA uses a distinct task-owned NTFS game/profile fixture. The supported native settings writer first creates `settings.ini~`, flushes it, then renames it with `MoveFileExW`. QA routing must cover both exact basenames and both rename endpoints; a final-name-only read hook cannot verify restart persistence. Keep normal native saving unchanged outside the explicit QA environment. Regression: select the16-byte `es-419-vnrevival` code in the native chooser, verify the actual temporary write/rename and full saved code, then restart from the exact exported profile without rewriting settings. Require unchanged owner profiles and a clean owned-game exit for both runs.

The native new-game introduction combines `event_START_GAME_text`, the exact separator `space LF space LF`, and one of41 `text_TIPS_LIST_*` values. Bind QA expectations to that complete consumer output. A comparison to the introduction alone falsely rejects a correctly rendered event; accepting only an arbitrary prefix could conceal a wrong or missing tip. Regression: the actual Hebrew introduction plus canonical tip33 matches, while a missing tip, removed final glyph or removed first introduction glyph must fail the composition check. Text-composition evidence is separate from native readiness, actual capture and full-frame visual acceptance.
