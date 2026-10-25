# Independent Russian text review packet

Game: FTL 1.6.13, Steam build 4710954. Source locale: English. Target: Russian.
Canonical checkout: `/Users/antonkrutov/Desktop/FTL`, branch `main`.

The author has read all 5,496 source/target units and adjudicated 331 proposals:
24 rejected, 20 revised before application, 307 selected. A bounded actual-consumer
follow-up read 115 pronoun-bearing units and added 11 corrections. The consolidated
application changed 318 units; 5,178 targets remain byte-identical to the reviewed
baseline. One accepted proposal received a recorded context delta after explicit
Human boarder bindings were inspected. No glossary, source, extraction, reinsertion
or native runtime binding was changed.

The independent review criterion remains unfulfilled. The owner replied to the
agent-review proposal: perform the review yourself. The same author then reread all
4,648 closure units; 70 receipts and one rejected interpretation proposal are in
`self-review-001/`. There are no new confirmed corrections. This is author review,
not independent review. Do not request the same authorization again or dispatch an
agent. The following assignment is retained for a separately requested future review.

## Assignment after explicit authorization

Read the applicable workstation instructions and the universal editorial protocol.
Use these exact local inputs:

- `localization/ru/audit/diff-001/manifest.json`: version, input and component hashes.
- `localization/ru/audit/diff-001/closure-ids.txt`: all 4,648 required review IDs in
  canonical source order. No sample, cap or early termination can establish clean coverage.
- `localization/ru/audit/diff-001/review-rows.jsonl`: source, baseline target, current
  target, change status, component memberships and actual consumer roots.
- `localization/ru/audit/diff-001/context-roots.json`: 585 real XML context roots,
  including text-free load bridges. Original files remain under
  `resource-inspection/source-data/data/`; their hashes are pinned separately.
- `localization/glossary/working-reference.json`: all 279 approved concepts. Load
  this compact glossary once, and inspect exact canonical fields when needed.
- `localization/source-findings.json`: owner-approved local Tuco and Kaaazthwak
  rules. The general glossary must remain unchanged.
- `localization/ru/audit/regressions.json` and the packet's regression groups:
  mandatory surfaces, including 2,892 unique IDs already in the closure.
- `localization/ru/audit/diff-001/static-template-fixtures.json`: 235 static
  substitutions. These are context fixtures, not additional translation units.
- `localization/ru/audit/semantic-001/adjudication/`: source-backed accepted,
  revised and rejected decisions. Reopen a decision only with objective evidence.
- `localization/ru/special-scene-decisions.json`: 13 prepared scene contracts.

Check the complete closure against English, approved terminology and actual branch
context. Review meaning, grammar, naturalness, voice, participant count, agency,
conditions, modality, chronology, gender/address rules, information state, wordplay,
literal comparison answers, all unchanged sentences in replacement units, credits,
dynamic fields and mandatory regressions. Return one exhaustive objective finding
list, including full replacement text and stable IDs. Equivalent valid wording is
not a defect. The primary author remains responsible for applying wording.

Distinguish variable player crew selected by `req=species` from source-evidenced
fixed NPCs. Generic role-noun grammatical agreement alone does not establish sex.
Preserve people, number, relationships and physical actions during neutralization.
Canonical ftl-161 deliberately calls the launcher `Ракеты «Артемида»`; its plural
title is not evidence of an ammo/weapon mix-up. Pirate `son` is figurative address;
the colony speaker's `my son` is literal kinship. Preserve the exact approved
Kaaazthwak quotation and its third-person self-reference.

Do not modify authored batches, glossary, tools, game installation, saves, site or
publication state. If an agent is explicitly authorized, use no inherited history
and no further delegation. Write only to
`localization/ru/audit/independent-001/`. Keep the immutable `diff-001` packet intact.
Record the actual IDs and hashes read, complete findings and a clean/pending result.
Unread/truncated rows remain pending. Report exposed request usage, or unknown when
telemetry is unavailable; never estimate usage from text length.

The owner selected text-only work and accepted unverified rendering. Native C++
consumer execution, locale integration, fonts, textures, pixel layout, game launch,
screenshots, installation and release are outside this review. Static template
assembly proves only the named-field text contract, not a native execution path.

## Deterministic commands

```sh
python3 tools/localize_text.py verify-export
python3 tools/build_ru_review_packet.py
```

Both commands must bind to snapshot
`e99db922249219b8d83d40de9ace8ff65c276773c8baf042cfdb24e29190f960`.
Regenerating the packet must reproduce every byte. After any independently justified
correction, create a new immutable cycle and use the universal exact-delta rule;
do not overwrite this packet or restart unrelated semantic coverage.
