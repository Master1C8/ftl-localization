# Shared FTL text-localization process

One canonical English inventory and one universal editorial protocol apply to every locale. The current assignment is Russian, `ru`, for FTL 1.6.13 / Steam build 4710954. The owner explicitly chose text-only work and accepted unverified rendering on October 25, 2026. Runtime launch, installation, textures, video and publication are outside this assignment.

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
