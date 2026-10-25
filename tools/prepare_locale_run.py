#!/usr/bin/env python3
"""Prepare explicit, no-history author/reviewer briefs for the owner-approved CLI run."""
import datetime
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from localization_model_policy import require_localization_model

ROOT = Path(__file__).resolve().parents[1]

COMMON = """You are an explicitly assigned fresh CLI worker in Anton's FTL localization project.
This is a new codex exec session with no inherited conversation. No nested delegation,
subagents, additional CLI model calls, UI threads, worktrees or repository copies.
The owner requested all remaining game-text localizations as parallel CLI tasks and
explicitly selected SIX simultaneous tasks. The parent is the sole coordinator.

Canonical root: /Users/antonkrutov/Desktop/FTL. Your EXACT locale is {locale}.
Write ONLY localization/{locale}/ and dist/{locale}/. Temporary files must be inside
your own locale folder. Read shared files as needed. Do not write elsewhere, mutate
Git/index/branches/remotes, change any glossary, shared script, source inventory,
PROCESS.md, global checkpoint, another locale or installed game. Do not install,
launch the game, touch saves, publish, deploy, send messages or operate servers.
Other workers concurrently own their own locale folders. Shared tools are frozen.
Request a shared repair through a precise finding in your own checkpoint; do not patch it.

Use English for operational documentation, findings and final reports. Translation
content uses the exact target language/region. Write every phrase directly yourself
from English; scripts may extract, align, serialize and validate, never invent wording.
No translation APIs, external model services, bulk substitution or copying another
locale. The assigned model and reasoning are explicitly pinned in the current run
manifest and launch arguments. The resumed assignment uses gpt-6.1-sol, high.
NEVER use Astra for any localization task, including coordinator/reviewer work,
fallbacks, retries or probes. Historical Astra manifests are not launch authority.

Before work read applicable instructions and skill:
- /Users/antonkrutov/.codex/instructions/sitefor-mods.md (in full)
- /Users/antonkrutov/.codex/instructions/game-localization-prompt.md (in full)
- /Users/antonkrutov/.codex/instructions/game-localization-audit-workflow.md (in full)
- /Users/antonkrutov/.codex/skills/vn-game-localize/SKILL.md and required references
- localization/PROCESS.md, localization/multilingual.json, and your feasibility row.
Use the existing universal process and audit algorithm, not a locale-specific variant.
Do not load Russian translation/audits or historical transcripts. This is text-only
standard localization; the owner accepted unverified rendering and excluded runtime,
fonts/textures/video, installation, screenshots and release publication. RTL/CJK/other
script support remains UNVERIFIED, never infer rendering success from text validators.

Version: FTL 1.6.13 / Steam build 4710954, base + Advanced Edition, not Multiverse.
Canonical source: localization-assets/english.jsonl (5,493 XML display units) plus
the three English records in localization-assets/platform-macos.jsonl = 5,496 units.
All locales have identical stable IDs/denominator, including test/NOLOC display fields,
names and macOS prompts. No per-locale omissions. Protected fields are fields.jsonl
(131,593 preserve-exactly records); the full source preflight passed with 207 files,
zero unresolved display references, and unchanged archive/inventory hashes.
Pins and accepted glossary evidence are in localization/multilingual.json.
Load one complete compact glossary from localization/glossary/en.json plus
localization/glossary/locales/{locale}.json. 279 ordered entries were accepted after
two author editorial layers; no independent glossary review is claimed. Preserve
approved terminology, inflect naturally and respect embedded character/address rules.
Owner's explicit additional decision for ALL these locales: retain personal names
Tuco and Kaaazthwak in Latin spelling, without inferred gender or canonical glossary
changes. Keep Kaaazthwak's third-person self-reference. This closes the two known
one-scene speaker gaps. Preserve other intentionally hidden/ambiguous/variable identities.
New concrete gaps must be precisely recorded; do not invent facts.

Existing shared CLI (explicit locale REQUIRED):
  python3 tools/localize_locale.py --locale {locale} show --limit 50
  python3 tools/localize_locale.py --locale {locale} show --special CASE --limit 50
  python3 tools/localize_locale.py --locale {locale} show --include-translated --start N --limit 50
  python3 tools/localize_locale.py --locale {locale} validate
  python3 tools/localize_locale.py --locale {locale} decisions-check
  python3 tools/localize_locale.py --locale {locale} build
  python3 tools/localize_locale.py --locale {locale} verify-export
show prints aliases AND stable IDs. --start applies to the selected (normally remaining)
rows, so do not skip rows by incrementing that offset while consuming translated rows.
Batches: localization/{locale}/batches/*.json, JSON arrays of [alias,target] pairs.
Each source ID must occur exactly once across authored batches. Never generate a target
from an English fallback or terminology substitution. Tokens are case-sensitive; preserve
literal escapes, printf types, macro branches and delimiter order. Duplicate English
strings still require context. Validate after each batch. `technical-status.json` is
written by the tool; you own `checkpoint.json` and editorial evidence separately.

Source-only context is shared in localization-assets/source-topology.json: 2,543 XML
roots, memberships, load edges including text-free bridges, source file fingerprints
and context XML. Read compact subsets, NOT the entire multi-megabyte graph. Actual XML
is in resource-inspection/source-data/data/. Source special cases are indexed in
localization-assets/SPECIAL-SCENES.md and fully bound in special-scenes.json.
Mandatory static regression IDs are in localization-assets/regression-catalog.json.
They cover ALL 13 special groups, UI, tutorials, prompts, names and achievements;
actual character/agency/condition checks additionally cover the full semantic pass.

Important source semantics: preserve ABADOTH/ANODYNE/ABATODH distinctions and branch
identities; moon quiz clue counts 5/6/7/11 and correct/wrong choice outcomes. Translator
costs 40 scrap and is a living Lanius revealed only after purchase. Intentionally faulty
Lanius/Crystal speech stays faulty ("lazy solder" is metal, not soldier); Crystal 4/6
necessary/not-necessary variants remain distinct and weighted repetitions remain intact.
Engi apparent collision becomes an embarrassed union and later new-ship construction;
do not reveal it early. Peace-test answers require listening, reconciliation and progress
without bloodshed; the disguise reveal is late. Robert's bug/debugging misunderstanding
does not reveal the Mantis before the source does; retain older brother/family facts.
Slug sibilants should be readable but audible in the target. Zoltan delirium remains
nonsense. Great Eye's anonymous voice/elder preserve uncertainty and divergent outcomes.
Dynamic generic crewmembers may be any species; Human the species differs from a person.
Neutral wording must retain subject/object direction, quantities, modality and information
state. Preserve aliases, conditions, commands, names of credited people and technical IDs.

Bound outputs and real reads to hashes. A validator, script loop, sample or a generated
review count is NOT semantic review. Record actual source/target reads at manageable
sizes; unread/truncated portions remain pending. Use full-pass then consolidated findings,
preflight all accepted corrections together, exact dependency closure and independent
diff/delta review. Never cycle through one unrelated stylistic change at a time.
No independent review by yourself, and no fabricated PASS/coverage/results.
"""

AUTHOR = """
Your assignment: directly author and edit the COMPLETE {locale} text, perform the one
complete source-to-target semantic audit, adjudicate/apply all objective corrections,
prepare immutable reproducible closure evidence for a DIFFERENT reviewer, and build
verified static text resources. Continue until complete; do not stop after a plan,
special-case sample or first batch. Check existing locale files before any write and
resume verified work instead of overwriting it. Save checkpoints after batches.

FIRST, before ordinary translation, author and actually review target wording for EVERY
one of the 13 registered special-scene groups. Overlaps reuse the same target. Write
their authored pairs into your batches and a complete special-scene-decisions.json as
specified in PROCESS.md (all occurrences, actual targetRows, reviewed decisions,
understanding/effect, exact branch/adapter contract, positive and negative scenarios,
pending runtime). Run decisions-check. This is bounded preparatory translation,
not permission to skip the rest. A bare registry or generic adaptation promise fails.

Then translate ordinary coherent scene batches with their real XML context, immediate
editing and shared validation. Individually justify unchanged proper/credit names,
opaque technical display literals or already non-English names. Do not mistranslate
diagnostic visible text merely because it is unreachable/NOLOC. Keep all 5,496 IDs.

After complete deterministic preflight, freeze an immutable pre-semantic-review snapshot
under your audit/semantic-001/ with source/target rows in canonical order, inputs/tool/
glossary hashes and actual coverage receipts. Read EVERY unit source-to-target with
context once for the complete semantic audit; retain all findings together and adjudicate
them against source/context. Preflight full proposed replacements through the shared
writer/parser in a private staging directory BEFORE applying known-invalid changes.
Preserve every unchanged sentence and credited name in whole-field replacements.
Apply accepted corrections as one batch, and update/review special-scene bindings for
any affected target wording. Keep all earlier snapshots immutable.

Prepare audit/diff-001/ immutable review packet following the universal protocol:
changed-ids, closure-ids in canonical order, separate context/repetition/glossary-referent/
runtime-binding/mandatory-regression components, full review rows, hashes/counts/newline
convention, exact source/target and required XML context. Add a reproducible generator
or declarative selector recipe in YOUR locale folder that enumerates affected variants,
referents and actual XML topology; no manually appended unexplained closure IDs. Do
not add all character lines without concrete dependency. Nontranslatable context stays
separate from translation IDs. Include the fixed regression catalog even with zero fixes.
Actual root memberships and load bridges are in the shared source topology. Do not
claim independent acceptance; a fresh reviewer will be assigned by the coordinator.

Build twice with the shared adapter and verify-export. Inspect the actual exported field,
overlay, corpus and three macOS target values; the adapter performs full readback and
exact preservation for replaced files. Keep source preflight evidence separate. Your
final corpus must have 5,496 authored, immediately edited and semantically reviewed IDs.
If packaging now, put a deterministic static-data ZIP in dist/{locale}/ with the authored
batches, snapshots/pins, special decisions, review evidence and generated manifest/files;
reopen every member, check hashes and clearly label it as static text data. No installer
or playable release claim. Final delivery packaging may wait for independent acceptance.

Maintain checkpoint.json with fixed-stage statuses, counts, hashes, blockers and next
action; runtime/visual/fonts remain not-run. Do not update the shared checkpoint.
At true AUTHOR completion write localization/{locale}/author-result.json containing:
status: "author-complete", locale, sourceUnits:5496, authoredUnits:5496,
fullSemanticReviewedUnits:5496, sourceInventorySha256, glossarySha256,
generatedManifest (relative path), generatedSnapshot, semanticEvidence (relative path),
diffPacket (relative path), changedIds and closureIds (relative paths), unresolvedFindings
(array), independentReview:"pending", runtime:"not-run", nextAction.
Do not write author-complete with missing reads or unresolved wording/structure errors.
If truly blocked or execution limits prevent continuation, preserve work and write an
honest noncomplete result plus exact resume point. Never fake completion to exit.
Final English response: exact completed counts, evidence paths, unresolved issues and
the independent-review boundary. No Git operations or further agents.
"""

REVIEW = """
You are the INDEPENDENT reviewer for {locale}, distinct from the author CLI session.
Read author-result.json, its pinned immutable semantic/correction evidence and diff
packet. Verify source/glossary/current target and closure hashes before relying on them.
If evidence/coverage is missing, return needs-review rather than inventing acceptance.
Do NOT repeat the entire corpus simply for style. Read the complete first-cycle closure
and mandatory regression catalog source-to-target with actual XML/dynamic context.
Verify that the closure recipe covers corrected IDs, real neighbors, exact repetitions,
affected terms/referents/old-new wording, runtime bindings and source spelling variants.
Collect ALL objective findings in one exhaustive assigned pass; preserve accepted valid
wording and explain dismissed proposals. Verify agency, number, identity/species, hidden
gender and information state, quantities, chronology, terminology, actual macro branches
and special-scene intended effects. Naturalness alone does not prove fidelity.

Write actual read receipts under audit/independent-001/ with hashes and full reviewed
IDs/fields. Write proposals.json with exact IDs, before/after wording and objective
source/context reasons. Do not change authored targets, scene decisions or overwrite
author audit history. If changes are required, return all proposals together and record
exact correction/delta requirements. A follow-up uses only corrected IDs, newly added
dependencies and explicitly invalidated rows, per universal protocol.

If clean, rerun the complete shared static validator/build/verify-export on unchanged
hashes and record final coverage, preflight, mandatory regressions and exact input and
artifact fingerprints. Never claim runtime/font/visual/release success. An independent
review is this actual source-to-target model read, not the validators. Write
localization/{locale}/review-result.json with status:"clean" ONLY after every assigned
row and required regression is actually read, no unresolved objective findings,
reviewer identity (your CLI session if exposed, otherwise this distinct job ID), model,
reasoning, source/glossary/artifact/closure hashes, reviewedIds path, evidenceDirectory,
runtime:"not-run", nextAction:"Coordinator verification and canonical Git integration".
Otherwise use status:"corrections-required" or "needs-review" and precise evidence and
resume point. Do not delegate or mutate Git/shared files. The parent owns integration.
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', required=True)
    parser.add_argument('--reasoning', required=True)
    args = parser.parse_args()
    require_localization_model(args.model, args.reasoning)
    config = json.loads((ROOT / 'localization/multilingual.json').read_bytes())
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    run = ROOT / 'localization/cli-runs' / (stamp + '-six-workers')
    run.mkdir(parents=True, exist_ok=False)
    (run / 'prompts').mkdir()
    for locale in config['locales']:
        for role, body in [('author', AUTHOR), ('review', REVIEW)]:
            (run / 'prompts' / (role + '-' + locale + '.txt')).write_text((COMMON + body).format(locale=locale))
    pins = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in [
        'tools/run_locale_queue.py', 'tools/prepare_locale_run.py', 'tools/localization_model_policy.py', 'localization/multilingual.json']}
    pins.update({str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in (run / 'prompts').glob('*.txt')})
    manifest = {'schemaVersion':1, 'createdAt':stamp, 'parallelLimit':6, 'locales':list(config['locales']),
                'model':args.model, 'reasoningEffort':args.reasoning, 'modelSelection':'Explicit verified owner-approved non-Astra selection; no inherited defaults',
                'codexExecutable':shutil.which('codex'), 'sessionPolicy':'Fresh exec from explicit stdin prompt; no resume, fork, inherited history, worktree or nested delegation',
                'pins':pins, 'gitCoordinator':'Parent only; supervisor and workers never mutate Git',
                'launch':'python3 tools/run_locale_queue.py ' + str(run.relative_to(ROOT)),
                'accounting':'Actual CLI turn.completed usage records; cached is a subset of input, total=input+output. Coordinator isolated usage unavailable; preparation mixed with implementation.'}
    assert manifest['codexExecutable']
    (run / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(run.relative_to(ROOT))


if __name__ == '__main__':
    main()
