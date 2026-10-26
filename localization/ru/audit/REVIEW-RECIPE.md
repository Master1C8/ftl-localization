# FTL static review context recipe

The universal audit algorithm remains authoritative. These project checks make its
context and regression selectors reproducible; they do not replace a human/model read.

For fixed-width equipment UI, reconcile selectors against actual blueprint title
references, including inline/test fields; checking only the reported item misses
other names sharing the same field. Store/augmentation regression:
`python3 tools/check_ru_store_layout.py` and
`python3 -m unittest discover -s Tests -p test_ru_store_layout.py`.
The original med-bot title measures 259px in the shipped JustinFont12Bold while
the native field is about 235px wide; keep a 220px text budget. Preserve the
full descriptions and contextual event names when abbreviating display titles.
Keep `FIX 1` and `FIX ALL` distinct, and check the complete sale heading at
outline scale. Static width success is separate from native final-frame review.

`tools/review_context.py` builds all 2,543 actual top-level XML roots, including
1,325 without direct display fields and 183 text-free load bridges. Resolve `event`
and outcome loads to event/eventList roots, text loads to textList roots, ship loads
to ship roots, and weapon/drone lists to blueprintList roots. Preserve the direct
display-ID memberships; compare memberships as sets, since original lexical ordering
and source root ordering differ without changing membership. This graph does not
claim every compiled native consumer or every engine lookup is an explicit load.

Regression: `REBEL_PULSAR` has no direct display ID but loads its text list and ship.
Filtering out that root loses the caller. Species-qualified choices must include
inline text such as `ENGI_REFUGEES` and loaded outcomes such as `MADMAN_SLUG`.
`STATION_SICK_LIST` event[2] has a fixed male rescued NPC and explicit Human boarders;
event[3] affects a variable existing player crewmember. Flattened row proximity or a
source `he` alone cannot distinguish those references.

Before classifying a common-looking item name as a semantic error, check its full
approved glossary record and real consumer. Regression: `Ракеты «Артемида»` is the
approved launcher title, so installing that named item is valid. Do not remove part
of the name merely to make its grammatical number resemble the English shorthand.
Likewise distinguish a formal system title from a clear descriptive shorthand.

Do not neutralize a person into a collective or a physical action into an impersonal
event. Regression: one rescued survivor is one new crewmember, not unspecified
`пополнение`; the quarry casualty must still fall and die, with the second participant
retaining the successful alliance/control outcome. Fixed source-evidenced kinship,
NPC identities and meaningful ambiguity remain intact.

Write Russian wording as UTF-8 artifact data through a literal file patch; use ASCII
scripts to transfer it. Two inline shell/Python attempts failed UTF-8 decoding before
executing. They wrote no translation data. Keep physical JSON newlines distinct from
the game's literal backslash-n control. Regression: the iPad selection help retains
two literal backslash-n tokens, never two decoded physical newline characters.

`tools/apply_ru_corrections.py` preserves before/after input snapshots, preflights the
entire candidate, and tests failure after the third real file replacement. It preserves
permission modes, rolls back caught failures and verifies first-application postconditions
before crediting an unchanged repeat. It is not a global filesystem transaction.
After abrupt interruption, reconcile the journal, lock PID and each exact file state;
the helper rejects mixed inputs instead of silently overwriting them.

`closure-spec-001.json` is the canonical selector for this correction cycle. Its
generator includes actual containing/neighboring exchanges, text-free bridges,
source/target repetitions, spelling/inflection concept families, variable crew,
shared template/scene bindings and mandatory regressions. Nontranslatable context
and synthetic substitutions have separate hashes and never inflate corpus coverage.
