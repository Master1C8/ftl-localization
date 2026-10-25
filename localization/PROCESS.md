# Shared FTL text-localization process

One canonical English inventory and one universal editorial protocol apply to every locale of FTL 1.6.13 / Steam build 4710954. The completed Russian assignment retains its own evidence. On October 25, 2026 the owner extended text localization to all 21 remaining approved glossary locales and explicitly requested six concurrent CLI tasks. The owner text-only decision and accepted unverified rendering remain the scope: runtime launch, installation, textures, video and publication are excluded.

| Fixed stage | FTL binding and acceptance |
| --- | --- |
| scope | `localization/checkpoint.json`: exact source/build/locale and owner scope |
| probe | `tools/build_ru_probe.py`: static 3,218-member read-back; runtime unverified, owner risk acceptance recorded |
| source | `python3 tools/extract_assets.py verify`: complete English inventory, exact control set and XML reference resolution |
| glossary | `localization/glossary/`: accepted canonical English/Russian snapshots and fingerprints; no incidental glossary changes |
| translate-edit | Direct authored `localization/ru/` batches, source IDs and immediate editing; complete special-scene decisions before ordinary batches |
| editorial | Universal full semantic audit, correction closure and independent diff/delta protocol; author reads are not independent |
| resources | Text-only task: fonts, textures and renderer adapters remain not-run or excluded |
| package | Complete standalone authored text corpus and static data exports; no installer/game-release claim |
| runtime | Not-run by current owner text-only decision |
| screenshot-upload | Not-run; not requested |
| screenshot-review | Not-run; no screenshot upload |
| delivery | Verified full text inventory, honest audit status, committed and pushed canonical main |

Keep authored text independent from official translations. English assets and approved glossary determine every phrase. Preserve exact source IDs, branch conditions, number meanings, resources and case-sensitive macros. The same source inventory includes inline/test strings and display names; no locale-specific exclusions are allowed. Explicitly justify unchanged proper names and diagnostic text. A static text export does not establish native-game rendering or release readiness.

Anonymous first-person dialogue must not add gender through Russian past-tense verbs or short adjectives. For example, source “I thought” can be “Мне казалось”; explicitly evidenced “he” still retains masculine agreement. Check the actual participant and scene rather than applying a corpus-wide gender substitution. Preserve source person, participant number and agency while neutralizing.

`tools/localize_text.py` verifies pinned English/platform inventories, glossary snapshots and special-scene decisions before loading authored batches. Builds also reject changed special-scene wording until its actual source-target delta is reviewed and rebound. Late findings expand the registry recipe and the complete affected dependency group; prior decision snapshots remain in `localization/ru/history/`. These author edits do not count as an independent audit.

Keep a source “person” or “life” distinct from the Human species. Regression: the closest crewmember attacked by a Mantis can belong to any species. Track movement direction through an airlock: ejecting a pod puts it outside the ship; entering the airlock is a different action.

Exports are written and verified in a private staging directory, then retained as an immutable input-addressed snapshot. The `generated` symlink switches only after all output hashes validate. A failed write leaves the previous snapshot selected. The one-time migration preserves the previous draft directory. `status.json` and `checkpoint.json` update afterwards and are separate from the export commit boundary; they are not a filesystem-wide transaction. Consumers must verify the snapshot manifest and current input binding.

## Additional locale configuration

`localization/multilingual.json` supplies the exact 21 site locales, pinned glossary snapshots and shared dependencies. Every locale follows the fixed stages above. `python3 tools/localize_locale.py --locale CODE ACTION` is the declared static-data adapter for `show`, `validate`, `decisions-check`, `build` and `verify-export`. It reuses the original byte-span writer, parser, exact-preservation check and immutable snapshot selection without changing the accepted Russian tools. Native runtime locale identifiers are unverified and explicitly null; static overlay labels use the exact selected site locale and do not claim native support.

Each worker writes only `localization/CODE/` and, when packaging, `dist/CODE/`. Batches retain the existing list-of-alias/target-pairs schema. The shared adapter writes `technical-status.json`; the author maintains `checkpoint.json` and immutable semantic/audit evidence. The coordinator alone owns shared configuration, the global checkpoint and every Git operation. Parallel locale tasks must not stage, commit or modify shared helpers. Freeze dependencies for the entire live run; a necessary shared repair requires reconciliation of every active reader before mutation.

Before ordinary translation, all 13 source special-scene groups require actual reviewed target rows in `special-scene-decisions.json`, not just a registry or adaptation promise. Use the shared registry's complete occurrence sets. Decisions include `locale`, `registrySha256`, `glossarySha256`, `status: reviewed`, and `cases`; each case has `id`, `reviewed: true`, `targetRows` with stable `id`/`target`, `understandingAndEffect`, `identityAndAdapterContract`, `positiveAcceptance`, `negativeAcceptance`, and `runtimeStatus`. Overlapping groups reuse exactly the same authored target for the same ID. The validator checks coverage and bindings; only an actual model read establishes editorial review.

The owner explicitly approved retaining `Tuco` and `Kaaazthwak` in Latin spelling in all remaining locales, with neutral agreement and no inferred gender. This local supplement does not change the canonical glossary. Preserve Kaaazthwak's third-person self-reference. Other names follow the accepted locale glossary.

The shared feasibility matrix records every new locale as runtime/visual not-run under the owner's text-only risk decision. No locale inherits Cyrillic, Latin, CJK or RTL rendering evidence from another. Author completion and independent diff acceptance are separate; the owner request for parallel CLI tasks permits independently assigned review tasks, with no nested delegation. Static packages must retain pending rendering and release states honestly.
