# FTL localization and native installer

Independent Russian localization uses the pinned English assets and approved glossary, with the owner's local Tuco and Kaaazthwak rules. On October 26, 2026 the owner additionally authorized a native installer, modification of the existing Steam installation, and game launch. The Russian label is exactly **русский VN**. Other locale workers retain their separate text-only scope and six-slot Sol-only queue.

Read-only extraction for the installed macOS **FTL 1.6.13**, Steam build `4710954`, including Advanced Edition. Canonical project: `/Users/antonkrutov/Desktop/FTL`.

The installer adapts the existing Stardew Translation Installer UI, discovery and replacement safeguards; provenance is in `App/BASE-ADAPTATION.json`. It installs into the existing `FTL.app`, not a game copy. It verifies the exact supported archive and executable, backs up both under the game's parent `.vnrevival-ftl-ru/` directory, and reads back every archive member. The resource archive and a small signed native locale-list delta are replaced separately with a prepared recovery journal and rollback across both writes. Unknown modifications and running game sessions are rejected. Repeated installation verifies the owned payload and leaves matching archive bytes untouched. Installation does not write the player's save/profile directory. Every official pack, including Russian `ru`, remains available with its original content and name. Our separate `ru-vnrevival` entry displays **русский VN**. The v1.0 slot-replacement installer was superseded after the owner identified that defect; do not reuse it. The native extension retains all ten built-in entries and appends one, without a new game copy. See `App/ADAPTER-CONTRACT.json` for the required coexistence regressions.

Build with `./Scripts/build-app.sh`; validate the adapter with `./Scripts/test-swift.sh`. The generated macOS app supports Apple Silicon and Intel, starts installation on opening, and then offers the existing launch-game action through Steam. Runtime evidence and the exact delivered artifact remain separate from compilation or test success. The archive adapter installs the 5,493 archive strings; the three separately authored macOS startup-error strings remain in the static text delivery and have no new native binding in this installer. Formerly inline display fields use explicit native lookup IDs with exact English fallback and separately gated VN Russian wording. Original official overlays and name pools remain intact. Each filesystem replacement is atomic; the two-file commit is recoverable through the journal, not a single filesystem transaction.

Version **1.1.1** repairs the Russian settings layout: concise event-choice and beacon-path labels, sound/music labels clear of their sliders, and font-supported fullscreen punctuation. Both installer builds run `python3 tools/check_ru_settings_layout.py` before packaging. This checks all 27 assembled settings variants with the shipped `JustinFont12Bold.font`, including disabled states and the longest event-choice value; it also rejects missing glyphs. Keep spacing signed: the shipped Cyrillic `л` has a -1 bearing. Run the regression with `python3 -m unittest discover -s Tests -p test_ru_settings_layout.py`. Static width checks do not establish native rendering. The installed macOS settings frame was separately inspected at the original viewport; evidence is in `dist/validation/ru-settings-20261026/`. English main-menu textures, other native findings and Windows visual acceptance remain separate. macOS artifacts use versioned names and refuse overwrites before building.

Windows fixture tests can run after the real game has been localized: use either exact original live inputs or hash-verified original installer backups, while checking that both the live installed pair and fixture inputs remain unchanged. Never restore the real game just to satisfy a fixture prerequisite. `Tests/test_windows_installer.py` exercises the distributed adapter through CrossOver; it does not establish Windows game rendering.

Version **1.1.2** also repairs hangar labels: compact ship/crew rename, normal difficulty and start buttons, plus 16 overlong short weapon names. Full tooltip titles/descriptions and Roman model numbers are preserved. `python3 tools/check_ru_hangar_layout.py` checks all **66** short weapon fields (54 table entries plus 12 inline/test fields) with the pinned native `JustinFont8.font` against an 88px text budget. Both builds enforce this gate. `python3 -m unittest discover -s Tests -p 'test_ru_*layout.py'` checks the original failures, complete short-field inventory and preservation of every undeclared target. Native macOS evidence in `dist/validation/ru-hangar-20261026/` confirms the same Kestrel A hangar/weapon/difficulty viewport without starting a run. Fresh crew names differ; no crew-name translation changed. The combat HUD and Windows visuals remain separate unrun checks.

Version **1.1.3** adds missing punctuation and repairs the player FTL panel. `tools/build_font_punctuation.py` adds 35 missing glyphs across nine pinned native fonts under `App/font-patch-policy.json`: en/em dashes, ellipsis, number sign, multiplication sign and upper quotation mark where absent. It reuses each original font's own strokes and free atlas rectangles, preserving every old glyph record/bitmap, relative order, metrics and atlas dimensions. Source tables are not universally sorted; HL1 even has two U+201E records. Preserve that multiplicity, and keep the originally ordered fonts ordered when inserting new glyphs. Do not normalize or deduplicate the originals. These are locally derived game resources; no external font or standalone redistribution license is claimed. Both installers allow only the exact nine font-member paths; fonts remain inside the same journaled archive replacement. Original locale XML and existing glyphs remain unchanged.

The FTL heading is now `СС-привод` and the ready button `ПРЫЖ.`. `tools/check_ru_ftl_hud.py` checks all four player FTL labels. Native evidence in `dist/validation/ru-punctuation-20261026/retake-02/` confirms visible `1–4`, `5–7`, em dashes, the ready button and advancement to the ship HUD. `tools/ru_punctuation_runtime_review.py` replaces only the random tip selector for deterministic QA, keeps the exact product fonts/text/native code, holds the installer lock and independently restores the exact product archive after game exit. The QA selector is never delivered. Source `PAUSED` graphics and untested font/locale surfaces remain separate limitations. Tests cover glyph/source preservation, original duplicate/order anomalies, QA restoration guards and exact allowed/unknown font paths. Historical repair delta tests bind their immutable before/after snapshots; later authorized changes to other text fields must not invalidate those historical assertions.

Authoring batches live in `localization/ru/batches/`; `localization/ru/status.json` records exact progress and batch hashes. Run `python3 tools/localize_text.py validate` to verify input pins, source identity, formatting tokens and prepared special-scene wording. Run `python3 tools/localize_text.py build` to produce draft XML and the parallel corpus under `localization/ru/generated/`. Incomplete drafts are not a finished localization, and author preparation is not an independent semantic audit.

Version **1.1.4** repairs the owner-reported sale heading, repair buttons and augmentation overflow. The heading is `ПРОДАЖА`; repair labels are `РЕМ. 1` and `РЕМ. ВСЁ`. Seventeen overlong augmentation titles now use compact names or explicit abbreviations, including `Рассеив. медботов энги`; descriptions, event references, gameplay values and approved glossary remain unchanged. `tools/check_ru_store_layout.py` checks all 32 title fields against the native 220px text budget, the two repair labels and both conservative outline-heading cases. Both installer builds enforce it. `Tests/test_ru_store_layout.py` reconciles the title set with every original augmentation blueprint, rejects all 20 former failures specifically for width, and compares the complete corpus against the verified prior snapshot. Evidence is in `localization/ru/audit/store-layout-001/`. The distributed macOS 1.1.4 app was installed into the existing game with exact owner-profile preservation; all 20 corrected strings were read back from both delivered payloads. New native game frames and Windows game rendering remain unverified.

All **5,496** source units have directly authored Russian text. The completed full author semantic read and requested self-review are recorded under `localization/ru/audit/`; independent Russian review was omitted by the owner's explicit decision. Deterministic preflight and export readback passed. The installer reuses that corpus and overrides only the requested language-name branding. `tools/audit_ru.py` records explicit author review; it does not generate wording or certify independent acceptance.

## Deliverables

Multilingual UI preparation is separate from the text-stage and Russian installer
acceptance. `python3 tools/audit_locale_ui.py --output dist/validation/NEW-RUN`
creates a read-only report for all 22 locales against the same settings, weapon,
FTL, augmentation, sale and repair fields (141 cases per locale). Missing glyphs
make width unmeasurable. Eight hangar button cases are relative comparisons with
the accepted Russian labels, since their numeric geometry is not calibrated.
The current report is `dist/validation/all-locales-ui-20261026/REPORT.md` with exact
per-locale JSON and findings CSV. No additional locale has a verified native binding.

`native/qa/FTLCoreTextProbe.mm` and `tools/run_native_script_probe.py` prepare a
bounded macOS mixed-script feasibility probe using the established archive/save
guard and immutable run dependencies. Only `VNPROBE:`-marked synthetic strings
use the candidate CoreText path. This is QA tooling, not a delivered font/renderer
or multilingual installer. The initial dylib compiled and loaded in the actual
game, but its sample panel was not reached before the 600-second deadline;
shaping, bidi, wrapping, readability and progression remain unverified.

Before **every** CUA segment, run
`python3 tools/check_native_qa_session.py --run /absolute/path/to/native-run`.
It requires the same live owned PID, artifact hashes and at least 60 seconds of
deadline reserve. A stale app binding/state refresh can reopen FTL after the
guarded run ends; never use it after a failed session gate. Regression: the game
exits between PID inspection and SIGTERM. That race is benign, and the guard still
restores the original ACLs/modes. Actual file/directory ACL tests include Darwin's
permission-name aliases. Run `python3 -m unittest discover -s Tests -p test_native_qa_guard.py`.
The first probe's exact archive, all eight guarded paths and owner save bytes were
verified restored; its immutable recovery receipt is retained in
`dist/validation/native-script-probe-20261026/run-001/manual-restoration.json`.
At the owner's request, no separate image reviewers were launched; all new native
visual acceptance remains pending.

- `resource-inspection/source-data/data/`: all **189** original XML/layout/credits files, including **nine** official localization overlays. Original bytes and internal archive paths are preserved.
- `resource-inspection/source-data/fonts/`: all **18** original font resources. The native `.font` containers may include glyph bitmaps; they remain intact. No standalone textures, atlases or video were extracted in this task.
- `resource-inspection/source-data/platform/macos/`: original English and Japanese `SIL.strings` startup-message binary plists.
- `localization-assets/english.jsonl`: **5,493** English archive translation units: **5,176** named table strings, **179** English crew-name/abbreviation fields and **138** inline display fields. Each unit retains a unique occurrence ID, exact source, XML locator, byte span, surrounding attributes and protected tokens. Equal strings are not deduplicated.
- `localization-assets/platform-macos.jsonl`: **three** additional English startup strings plus their three official Japanese references. Total extracted English units: **5,496**.
- `localization-assets/fields.jsonl`: complete field classification, including original raw values/spans. `preserve-exactly` covers control IDs, reference keys, enums, numerics, layout, paths, locale selectors and other non-display values; `reference-only` contains official translations.
- `localization-assets/official/`: nine keyed official-text reference exports. The original `names.xml` and complete field manifest also retain every official crew-name pool.
- `localization-assets/archive-inventory.json`: all **3,218** archive entries, source offsets, exact hashes, extraction decisions and exclusions.
- `localization-assets/text-references.json`: exact display-reference inventory; **zero** unresolved references to English table keys.
- `localization-assets/special-scenes.json` and `SPECIAL-SCENES.md`: thirteen bounded special-scene groups, exact source bindings, XML dependencies and acceptance scenarios.
- `localization-assets/official-reference-analysis.json`: inspected Russian/Japanese/German examples and the Russian password-label defect.
- `localization-assets/manifest.json`, `platform-manifest.json`, `resource-graph.json`, `validation.json`: provenance, counts, tool/runtime boundaries and verification results.
- `dist/ftl-1.6.13-localization-assets.zip`: the complete extraction, records, recipe and tools, with package checksums in `dist/`.

The extraction ZIP is the immutable extraction baseline; subsequent authored text and expanded editorial scene decisions live in the canonical checkout.

The earlier image research in `resource-inspection/` is historical and unchanged. It is excluded from the deliverable archive, along with all video, standalone textures and audio. The archive contains 2,837 PNG textures and 174 music/sound-effect resources; no video entries were present. Image links inside XML remain intact as metadata. Existing `english-text.json` is an older seven-table research index, not the complete working source.

## Reproduce and validate

Python 3 standard library only. Run from the canonical folder:

```sh
python3 tools/extract_assets.py extract
python3 tools/build_special_scenes.py
python3 tools/extract_assets.py verify
python3 tools/package_assets.py
```

The default input is the installed `FTL.app/Contents/Resources/ftl.dat`. Use `--archive /absolute/path/ftl.dat` for another installation of the **same pinned archive**; the adjacent `en.lproj` and `ja.lproj` files are also required. The extraction refuses a different archive and refuses to overwrite differing existing original files. The manifest pins the archive SHA-256 and every selected output. Generated inventories are reproducible.

For an edited, isolated resource tree containing the same complete selected file set:

```sh
python3 tools/extract_assets.py validate-candidate --candidate-root /absolute/path/to/resource-tree
```

The validator compares the complete ordered field identities and exact non-display values against the source archive, checks the unchanged XML structure/comments/whitespace outside allowed text spans, and preserves case-sensitive percent macros, backslash-number format arguments and literal newline escapes. It also protects sector `name/@short` lookup keys, while allowing crew `name/@short` display abbreviations in `data/names.xml`. XML schema/context determines classification; a shared tag name is not enough. Unreviewed mixed content is rejected. Two existing punctuation tails outside displayed text are retained as exact source anomalies.

The checks cover all selected file bytes, all classified fields, a positive escaped-text substitution and negative controls for changed lookup IDs, sector lookup keys and format arguments. These are extraction and XML read-back checks. **No archive repack, engine loading, shaping/bidi, font suitability, wrapping or gameplay check was run.** A future editable resource tree is not a playable mod merely because this validator passes. The full inventory retains test/NOLOC/developer strings with their context; runtime reachability was not silently used to drop them.

## Official localization and reinsertion findings

The original English tables supply meaning. Official translations are supporting references only. Overlays use the same named keys and runtime `language` attributes. `pt-BR` corresponds to installed runtime token `pt`; `zh` corresponds to `zh-Hans`. New locale support must be established separately rather than guessing a new token or overwriting an official language. English fallback behavior has not been runtime-tested.

The official Russian overlay gives the correct `ABADOTH` answer and incorrect `ABATODH` distractor the same displayed label. The underlying XML routes them to reward and combat respectively. Preserve both occurrences and their distinct English spellings, using the approved glossary. No official file or published glossary was changed.

The moon-count quiz has four variants with five/six/seven/eleven moons; the matching answer index is respectively 1/2/3/4. Static checks verify all four success and twelve failure pairings. The Lanius translator scene requires deliberate miscommunication and a delayed person/device reveal. Dynamic crew pronoun macros remain exact engine inputs.

The modern archive is SIL `PKG\n`, not the older FTL slot-offset `data.dat` format. Extraction parses the pinned big-endian header/index directly; no external executable or package was installed. Integration candidates are [Slipstream Mod Manager](https://github.com/Vhati/Slipstream-Mod-Manager) or SIL package replacement. The [ftlman source](https://github.com/afishhh/ftlman/blob/master/Cargo.toml) uses `silpkg` for modern SIL archives. Neither manager was run here, and no production integration method is claimed verified.

The special-scene registry includes complete inspected XML groups, source hashes, adaptation routes and discovery limits. It is not a full literary audit of every line. Compiled consumers, runtime reachability, excluded visuals, and additional literary findings discovered during full editorial reading remain explicit gaps. Locale-specific special-scene wording must be settled before ordinary translation starts.

## Source control and ownership

Tools, canonical editable translations/glossaries/templates and compact provenance/review records are versioned. At project finalization apply [source-only recovery](ARCHIVAL.md): exact opaque inputs/current delivery evidence stay in the private GitHub draft, generated output and replaceable research copies are retired locally, and owner saves remain protected. The extraction stage did not modify the installation. Current installer mutations and save-protection evidence are recorded separately in `App/install-verification.json`.

## Source-only recovery after completion

See [ARCHIVAL.md](ARCHIVAL.md) for the current source-only restore/build recipe.
The normal Mac builder automatically restores the exact accepted payload when
needed; FTL_REGENERATE_PAYLOAD=1 is the separate full integration-development path.
Historical QA/worker paths above are provenance, not authority to resume jobs.
