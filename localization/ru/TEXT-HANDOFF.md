# FTL 1.6.13 Russian text handoff

This is an independently authored Russian translation from the extracted English
assets and the approved 279-entry glossary. The official Russian wording was not
used as its source. The owner's local `Туко` and `Кааазтвак` rules are recorded;
the general glossary remains unchanged.

Coverage: 5,496 of 5,496 source units. The author completed the full semantic read,
adjudicated the complete findings and applied 318 confirmed corrections. The exact
dependency packet contains 4,648 units, all reread by the same author at the owner's
request. This second pass found no new confirmed defects. One interpretation proposal
was rejected as unsupported by the available source evidence. Independent review was
not performed: the owner chose self-review instead. Runtime/rendering remains
unverified under the owner's text-only decision.

Archive contents:

- `resources/corpus.jsonl`: complete English/Russian text pairs with stable IDs.
- `resources/text-ru.vnrevival.xml`: 5,176 named Russian strings.
- `resources/source-field-replacements/`: 16 XML text replacement inputs.
- `resources/platform-macos-ru.json`: three macOS startup messages.
- `resources/manifest.json`: exact resource input/output hashes and static scope.
- `glossary/`: pinned approved source/target snapshots and compact reference.
- `review/`: immutable dependency packet, author coverage/decisions and review brief.
- `review/self-review-001/`: 70 read receipts, the adjudication and final self-review result.
- `PACKAGE-MANIFEST.json`: every other archive member's SHA-256 and byte size.

These are text-stage integration inputs. Native locale selection and game consumption
have not been established. Fonts, textures, videos, an installer and a patched game
archive are outside this handoff. Original game files and saves were not modified.

Static verification passed: complete canonical-order readback, exact protected
fields/tokens/structure, special-scene bindings, reproducible resource builds and
rollback/first-application checks. Static substitutions cover all 17 system labels,
179 default crew-name fields and the screen countdown. Native layout and execution
remain separate from these checks.

Resource snapshot:
`e99db922249219b8d83d40de9ace8ff65c276773c8baf042cfdb24e29190f960`.

Canonical project: `/Users/antonkrutov/Desktop/FTL`, branch `main`.
No site/mod publication or production deployment is part of this delivery.

Current archive: `dist/ftl-1.6.13-ru-text-self-reviewed-001.zip`.
Reproduce it with `python3 tools/package_ru_text.py --self-review` after
`python3 tools/self_review_ru.py finish` and `python3 tools/localize_text.py verify-export`.
The previous `ftl-1.6.13-ru-text-review.zip` is preserved as a historical handoff.
