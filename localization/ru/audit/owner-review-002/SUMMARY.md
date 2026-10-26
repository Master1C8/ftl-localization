# Russian VN review 002

The primary author reread **5,496 / 5,496 source/target units (100%)**, with 48 nonoverlapping read receipts. Model: gpt-6.1-sol / high. This is a complete author reread, not an independent review. The authored text, glossary, generated export and installed payload were not changed.

| Check | Result |
|---|---|
| Source/target reread | 5,496 / 5,496; 100% |
| IDs, protected tokens, special-scene binding, export readback | Passed on the unchanged pinned input |
| New native frames inspected | 2 tutorial states; both have visual findings |
| Dialogue progression | First numbered choice reaches the next semantic state |
| Native five-screen visual acceptance | Failed/incomplete; remaining surfaces listed below |
| Real profile and permissions after exit | Byte-exact contents; ACLs and modes restored |

## Confirmed findings, unapplied

1. **Minor meaning:** `event_DISTRESS_STATION_FIRE_text` changes “small laboratory fire” to «обычный пожар». Proposed «небольшой пожар».
2. **Terminology:** `event_ZOLTAN_ASTEROID_text` uses «Закон об охране минеральных ресурсов» instead of approved `ftl-246`, «Закон об охране природных минералов».
3. **Major native glyph defect:** the em dash in «Вы — капитан» is present in the authored and installed string, but absent from the native introductory sentence. The installed XML member was read directly to establish this boundary. There are 286 authored units containing U+2014; only this occurrence is visually confirmed. The active font/decoder sub-boundary still needs diagnosis.
4. **Major native HUD layout defect:** «Спаренные лазеры» breaks after «Спаренны» and the second line reaches outside the short weapon-label field into the hotkey area. The same defect is visible in both inspected frames.

Two tentative gender comments were rejected after contextual adjudication: Russian «один» elliptically refers to a crew member and does not establish an unspecified recruit's sex. No preference-only wording edits were made.

## Native scope and protection

Game: installed Steam FTL 1.6.13, VN installer 1.1.0. Runtime `ru-vnrevival`, display «русский VN». Executable SHA-256 `36eec3120482c94fb2bf8b6a4240299652447c88967ac721dd1bdb0fdf54aacf`; archive SHA-256 `8f0f5b0229f1304b61f6e229fea5279890956ed9eb37d97d3405f6fa444118d0`.

Three sandboxed launch attempts loaded but could not be addressed by CUA; exact owned PIDs were stopped and the profile remained unchanged. A fourth LaunchServices launch became controllable with temporary filesystem ACL write denial on the real game profile and game-specific Steam data. Its independent watchdog restored the ACLs after the game exited. HOME redirection was requested but did not produce files in the disposable profile, so this run is classified as **the real profile read-only**, not a proven isolated profile. No save contents were restored over current owner files.

CUA was the sole UI control backend. Native source JPEG bytes and original-pixel diagnostic crops are retained in `dist/validation/ru-owner-review-002/acl-launch/`. Accepted native chrome is the unmodified FTL titlebar and its native capture/status control; no annotation was added. This is diagnostic evidence, not a PNG upload package. Nothing was published.

The live image ledger is `native-live-review.json`; both inspected frames fail the visual gate. `runtime-trace.json` binds the observed text to the installed XML and records restoration. `adjudication.json` records all four semantic proposals and their disposition. `baseline.json`, `reads/` and `rows.jsonl` bind the full reread.

## Remaining checks and next action

Repair the two text findings and diagnose shared punctuation rendering/weapon-label layout under a repair request, then repeat the affected native screens. Dense settings/help/hotkeys, item tooltip, store text bounds, later tutorial controls/combat, and picker/restart on a writable isolated profile remain untested in this pass. The unchanged installer's earlier selector evidence separately establishes the official «Русский» entry and «русский VN» coexistence; its historical two-image packet remains pending detailed review and is not counted as new coverage.

The engine also logs store system-detail overflow warnings and redundant ID/literal warnings; they are recorded separately from visual confirmation. Three macOS startup-error translations remain static-only with no native binding.

Historical screenshot receipts incorrectly treated JPEG bytes at `.png` paths as PNG headers. Their measured format/dimensions were corrected to JPEG 2560×1496 without changing the files. `tools/screenshot_metadata.py --require-png` now rejects that exact regression, with a genuine PNG positive control.

Background CLI outcomes/token telemetry are recorded separately in `localization/cli-runs/20261026T004105Z-sol-priority-six/reports/012-usage.md`. No new localization agents were launched for this review.
