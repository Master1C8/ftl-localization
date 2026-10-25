#!/usr/bin/env python3
"""Build exact special-scene groups and check their shipped XML branch contracts."""
import collections
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'localization-assets'
RAW = ROOT / 'resource-inspection/source-data'
sha = lambda b: hashlib.sha256(b).hexdigest()
rows = [json.loads(line) for line in (OUT / 'english.jsonl').read_text().splitlines()]
keys = {r['attributes']['name']: r for r in rows if r['file'].startswith('data/text_')}
definitions = collections.defaultdict(list)
for path in sorted((RAW / 'data').glob('*.xml')):
    if path.name.startswith('text'):
        continue
    tree = ET.fromstring(path.read_bytes())
    counts = collections.Counter()
    for node in tree:
        counts[node.tag] += 1
        name = node.attrib.get('name')
        if name:
            definitions[name].append((str(path.relative_to(RAW)), '/' + tree.tag + '[1]/' + node.tag + '[' + str(counts[node.tag]) + ']', node))


def group(start_names):
    queue, seen, nodes, refs, external = list(start_names), set(), [], set(), set()
    while queue:
        name = queue.pop(0)
        if name in seen:
            continue
        seen.add(name)
        if name not in definitions:
            external.add(name)
            continue
        for file, locator, node in definitions[name]:
            nodes.append({'name': name, 'file': file, 'locator': locator, 'fileSha256': sha((RAW / file).read_bytes()),
                          'subtreeSha256': sha(ET.tostring(node, encoding='utf-8'))})
            for elem in node.iter():
                if elem.tag in {'text', 'name', 'title', 'short', 'desc', 'tooltip', 'class', 'unlock', 'crewMember'} and elem.attrib.get('id') in keys:
                    refs.add(elem.attrib['id'])
                for attr in ['load', 'event']:
                    if elem.tag in {'event', 'text', 'ship', 'quest'} and attr in elem.attrib:
                        queue.append(elem.attrib[attr])
    return nodes, refs, external


def case(case_id, title, category, starts, selector, invariant, route, positive, negative):
    dependencies, refs, external = group(starts)
    selected = [r for r in rows if selector(r) or r['attributes'].get('name') in refs or
                any(r['file'] == d['file'] and r['locator'].startswith(d['locator'] + '/') for d in dependencies)]
    assert selected, case_id + ': empty group'
    return {'id': case_id, 'title': title, 'category': category,
            'occurrences': [{'id': r['id'], 'sourceSha256': sha(r['source'].encode())} for r in selected],
            'dependencyNodes': dependencies, 'externalOrUnresolvedLoads': sorted(external),
            'invariant': invariant, 'adaptationRoute': route,
            'acceptance': {'positive': positive, 'negative': negative},
            'status': {'sourceAnalysis': 'passed-static-XML', 'localeEditorial': 'needs-review-before-translation',
                       'adapter': 'not-run', 'runtime': 'not-run'},
            'completenessLimits': 'Exact listed XML groups and their reachable named XML loads; compiled consumer and runtime reachability not verified.',
            'localeDecisions': {}}


cases = [
    case('ftl-password-abadoth', 'Remembered password and near-spelling distractors', 'password',
         ['BATTLEFIELD_SURVIVOR', 'SECRET_WORD_ABADOTH', 'SECRET_WORD_ABADOTH_CONCLUSION'],
         lambda r: any(x in r['attributes'].get('name', '') for x in ['BATTLEFIELD_SURVIVOR', 'SECRET_WORD_ABADOTH']),
         'ABADOTH in the clue matches the reward choices; ANODYNE and ABATODH remain distinct. Engi-gated and ordinary ABADOTH are separate choices. XML choice identity controls reward/fight, not free-text entry.',
         'Translate the whole clue/answer/feedback group; retain the three opaque words exactly as in the approved glossary. Preserve req=engi and every choice/event identity.',
         'Choices 2 (with Engi) and 4 reward; choices 1, 3 and 5 activate hostile ZOLTAN_SHIP.',
         'Changing ABATODH to ABADOTH, deduplicating equal labels, or changing choice targets fails.'),
    case('ftl-slug-moons', 'Moon-count quiz, four clue variants', 'numeric-quiz',
         ['SLUG_DISTRESS_QUESTION', 'SLUG_DISTRESS_QUESTION_LIST', 'SLUG_DISTRESS_QUESTION_TRUE', 'SLUG_DISTRESS_QUESTION_FALSE'],
         lambda r: 'SLUG_DISTRESS_QUESTION' in r['attributes'].get('name', ''),
         'Four clue variants specify five/six/seven/eleven moons. The matching answer index is respectively 1/2/3/4. Success recruits one Slug; failure steals resources.',
         'Translate all clues, answer labels and feedback together; preserve number meaning and branch targets; retain Slug sibilant speech in a usable locale form.',
         'For each of four variants, the matching answer reaches TRUE; all twelve other pairings reach FALSE.',
         'A clue/answer number mismatch or changed TRUE/FALSE target fails.'),
    case('ftl-lanius-miscommunication', 'Faulty translator and the living Translator reveal', 'deliberate-broken-language-and-reveal',
         ['LANIUS_SCARED_CIVILIAN', 'LANIUS_SCARED_CIVILIAN_LIST', 'LANIUS_TRADER_TRANSLATOR',
          'LANIUS_BEACON_EATER', 'LANIUS_DISTRESS_FIGHT', 'LANIUS_GROUP_AUTO',
          'LANIUS_RESEARCHER_CONTACT', 'LANIUS_ROCK_DISTRESS', 'LANIUS_SOLO_SALVAGE',
          'LANIUS_FIGHT_TEXT', 'LANIUS_SURRENDER_TEXT', 'LANIUS_TRADER_TEXT'],
         lambda r: any(x in r['attributes'].get('name', '') for x in ['LANIUS_SCARED_CIVILIAN', 'LANIUS_TRADER_TRANSLATOR', 'name_Translator']),
         'Translator failure, ambiguity and the solder insult are intentional across the listed groups. Preserve broken output and the difference between translated and understood Lanius dialogue. The purchased translator is revealed as a Lanius person only after purchase; do not disclose that in earlier device wording. Price remains 40 scrap.',
         'Grouped editorial adaptation; preserve branch identities and the device/person ambiguity. No texture adapter required by the XML group.',
         'Civilian variants retain trade/no-resolution/hostile outcomes; buying the translator removes 40 scrap and adds class=anaerobic, id=name_Translator.',
         'Correcting the nonsense into clear speech, replacing solder with soldier, or naming a person before the reveal fails.'),
    case('ftl-dynamic-crew', 'Dynamic crew names and case-sensitive pronoun macros', 'dynamic-agreement',
         ['CREW_BOUNTY', 'NEBULA_NOTHING'], lambda r: r['file'] == 'data/nameEvents.xml',
         'Percent macros are case-sensitive engine tokens; names and gendered substitutions are selected by runtime state. Do not translate or normalize token spelling.',
         'Preserve each exact macro; adapt surrounding agreement after renderer/runtime feasibility is established. Legacy event reachability remains unverified.',
         'Each source macro retains multiplicity and spelling; surrounding prose can be replaced without altering XML control values.',
         'Changing %req_He into %req_he or translating %crew_him fails.'),
    case('ftl-ui-format', 'Parameterized UI labels and literal newline escapes', 'format-templates', [],
         lambda r: bool(r.get('protectedTokens')) and r['file'] != 'data/nameEvents.xml',
         'Backslash-number placeholders are engine formatting arguments; literal backslash-n is a formatting control. Keep token spelling and multiplicity.',
         'Translate the full template; preserve exact tokens. Native wrapping, RTL and argument assembly remain a later runtime check.',
         'Escaped XML substitution preserves all format arguments and the exact control skeleton.',
         'Dropping or renumbering an argument, or converting a literal escape into unrelated text, fails.'),
    case('ftl-slug-hiss', 'Slug sibilants and a legacy hiss-only text list', 'speech-typography',
         ['BOARDERS_PIRATE', 'NEBULA_SLUG_CHOOSE_DEATH', 'NEBULA_SLUG_FAKE_STORE'],
         lambda r: bool(re.search(r's{3,}', r['source'], re.I)),
         'Sibilant spellings mark Slug speech; the legacy hiss-only list is not ordinary text and its reachability is unknown.',
         'Choose a readable locale speech convention consistently; keep labels distinct from event IDs. No image output is in scope.',
         'The moon-quiz feedback and other Slug dialogue retain a consistent recognizable voice.',
         'Silently treating the hiss-only string as a lookup key or normalizing every deliberate hesitation fails.'),
    case('ftl-names-wordplay', 'Names, ship labels and achievement titles', 'names-and-wordplay', [],
         lambda r: (r['file'] in {'data/text_achievements.xml', 'data/names.xml'} or
                    r['attributes'].get('name', '').startswith(('name_', 'ship_PLAYER_'))),
         'Source key identity and named-entity consistency must survive descriptive names, references and achievement wordplay; use accepted glossary renderings.',
         'Terminology/editorial group, not a state adapter. Resolve only genuinely new choices under the current authorized translation workflow.',
         'Repeated named entities agree with the approved locale glossary and relevant clue/reveal groups.',
         'Reinventing an approved name independently or changing a technical blueprint/name-list selector fails.'),
    case('ftl-crystal-translator', 'Crystal store translator grammar and duplicate variants', 'deliberate-broken-language',
         ['STORE_CRYSTAL'], lambda r: r['attributes'].get('name', '').startswith('text_STORE_CRYSTAL_'),
         'Variants 4 and 6 use deliberately broken translator grammar; the source differs by no necessary versus necessary. All six distinct keys survive, including similar merchant offers.',
         'Prepare all six store variants together; retain awkward speech without fixing it into fluent translation or merging keys.',
         'Both grammatical failures retain their source distinction; ordinary merchant variants remain coherent.',
         'Merging variants 4/6 or normalizing every translator line into fluent speech fails.'),
    case('ftl-engi-union', 'Ship union mistaken for a collision', 'innuendo-and-delayed-reveal',
         ['ENGI_SEX', 'ENGI_SEX_SHIP', 'ENGI_SEX_SHIP_DONE'], lambda r: 'ENGI_SEX' in r['attributes'].get('name', ''),
         'Initial apparent collision remains ambiguous. Engi dialogue reveals a personal union through euphemism and embarrassment; only post-combat explanation describes constructing a new vessel. Both destroyed and deadCrew lead to the same explanation.',
         'Translate the complete setup, choices, Engi explanation and aftermath without adding explicit sexual detail or revealing the ship-building purpose early.',
         'Engi-gated peaceful choice retains its reward; destructive and crew-defeat paths retain their common aftermath.',
         'Prematurely calling the initial scene reproduction, removing the euphemism, or altering branch/reward controls fails.'),
    case('ftl-zoltan-peace-test', 'Peace dialogue test and disguised Rebel encounter', 'branch-dependent-dialogue',
         ['ZOLTAN_PEACE_QUEST', 'ZOLTAN_PEACE_QUEST2', 'ZOLTAN_PEACE_QUEST_REWARD'],
         lambda r: 'ZOLTAN_PEACE_QUEST' in r['attributes'].get('name', ''),
         'Listen at the first encounter. At the second, hail, propose reconciliation without war, then affirm progress without bloodshed. Exile, threat and unity demands remain distinct losing answers; do not reveal the disguise early.',
         'Prepare the complete conversation, four hostile alternatives, reveal, rewards and reachable ship aftermath together. Preserve reward variants and neutral Envoy identity.',
         'The one reconciliation/bloodshed route reaches the reward; both reward variants unlock ship 7, and the second recruits name_Envoy.',
         'Making the unity demand equivalent to reconciliation or exposing the Zoltan disguise before the source reveal fails.'),
    case('ftl-robert-bug-reveal', 'Debugging misunderstanding and Robert Smith identity', 'technical-wordplay-and-reveal',
         ['CONFUSED_MANTIS', 'CONFUSED_MANTIS_DEFAULT', 'CONFUSED_MANTIS_HOME'],
         lambda r: 'CONFUSED_MANTIS' in r['attributes'].get('name', ''),
         'Engi initially suggest a technical bug/debugging problem; the next line reveals a Mantis who believes he is human. Preserve his reported belief, Robert Smith name, family/older-brother information and class=mantis recruitment.',
         'Use Russian computer-fault vocabulary before the reveal and Engi clinical wording afterwards; do not turn the Mantis into an object or rationalize away the human-family account.',
         'The refusal still concerns programming; Human contact reassures him, Mantis contact causes fear, and home recruitment remains name_RobertSmith/class=mantis.',
         'Revealing an insect in the opening debugging request, presenting his self-identification as narrator-confirmed biology, or changing his species fails.'),
    case('ftl-zoltan-delirium', 'Nonsensical Zoltan transmission and combat', 'deliberate-nonsense',
         ['ZOLTAN_FIGHT'], lambda r: r['attributes'].get('name', '') == 'text_ZOLTAN_FIGHT_1',
         'Rotational day, emaciated fever and interrupted reason are deliberate incoherence. The following narration identifies a fictional condition before the attack.',
         'Preserve semantic nonsense and the interrupted sentence; coherent neighbouring variants and aftermath remain coherent.',
         'The nonsensical quote is still inexplicable in Russian and still followed by an attack.',
         'Repairing it into a sensible astronomical or medical explanation fails.'),
    case('ftl-great-eye', 'Great Eye prophecy and divergent consequences', 'prophetic-register-and-feedback',
         ['NEBULA_ZOLTAN_EYE'], lambda r: 'NEBULA_ZOLTAN_EYE' in r['attributes'].get('name', ''),
         'Just deserts promises deserved consequences rather than a guaranteed gift. Preserve the scriptural refusal, healing, scrap and reverse-aging disappearance, with cloning still unavailable.',
         'Translate the entire approach/refusal/feedback group; retain prophetic register, ambiguity of the monolith and neutral elder identity.',
         'All four listed consequences keep their distinct meaning; no future and no physical existence remain separate outcomes.',
         'Promising only a beneficial reward, treating reverse aging as normal aging, or reviving the vanished crewmember fails.')
]

# The exact shipped logic is the test subject; these checks are not a game simulation.
conclusion = definitions['SECRET_WORD_ABADOTH_CONCLUSION'][0][2]
choices = conclusion.findall('choice')
assert len(choices) == 5
assert [i for i, c in enumerate(choices, 1) if c.find('event/autoReward') is not None] == [2, 4]
assert choices[1].attrib['req'] == 'engi'
for i in [0, 2, 4]:
    assert choices[i].find('event/ship').attrib == {'load': 'ZOLTAN_SHIP', 'hostile': 'true'}
assert ['ABADOTH' in keys[c.find('text').attrib['id']]['source'] for c in choices] == [False, True, False, True, False]
quiz = definitions['SLUG_DISTRESS_QUESTION_LIST'][0][2]
for index, event in enumerate(quiz.findall('event')):
    answers = event.findall('choice/event/choice')
    assert len(answers) == 4
    assert [a.find('event').attrib['load'] for a in answers] == [
        'SLUG_DISTRESS_QUESTION_TRUE' if j == index else 'SLUG_DISTRESS_QUESTION_FALSE' for j in range(4)]
names = ['Five.', 'Six.', 'Seven.', 'Eleven.']
assert [keys[a.find('text').attrib['id']]['source'] for a in answers] == names
for index, event in enumerate(quiz.findall('event')):
    assert names[index].lower().rstrip('.') + ' moons' in keys[event.find('text').attrib['id']]['source']
translator = definitions['LANIUS_TRADER_TRANSLATOR'][0][2]
purchase = translator.findall('choice')[2].find('event/choice/event')
assert purchase.find('crewMember').attrib == {'amount': '1', 'class': 'anaerobic', 'id': 'name_Translator'}
assert purchase.find('item_modify/item').attrib == {'type': 'scrap', 'min': '-40', 'max': '-40'}
union = definitions['ENGI_SEX'][0][2]
assert len(union.findall('choice')) == 3
assert union.findall('choice')[2].attrib == {'req': 'engi'}
assert union.findall('choice')[2].find('event/choice/event/autoReward').attrib == {'level': 'MEDIUM'}
union_ship = definitions['ENGI_SEX_SHIP'][0][2]
assert [union_ship.find(tag + '/choice/event').attrib['load'] for tag in ['destroyed', 'deadCrew']] == ['ENGI_SEX_SHIP_DONE'] * 2
store_list = next(node for _, _, node in definitions['STORE_CRYSTAL'] if node.tag == 'textList')
assert [n.attrib['id'] for n in store_list] == ['text_STORE_CRYSTAL_' + str(i) for i in [1, 2, 3, 4, 1, 2, 5, 6]]
peace = definitions['ZOLTAN_PEACE_QUEST2'][0][2]
talk = peace.findall('choice')[1].find('event')
assert len(talk.findall('choice')) == 3
reconcile = talk.findall('choice')[0].find('event')
assert len(reconcile.findall('choice')) == 2
assert reconcile.findall('choice')[1].find('event/choice/event').attrib == {'load': 'ZOLTAN_PEACE_QUEST_REWARD'}
hostile = [peace.findall('choice')[0].find('event'), reconcile.findall('choice')[0].find('event')]
hostile += [c.find('event') for c in talk.findall('choice')[1:]]
assert all(node.find('ship').attrib == {'hostile': 'true'} for node in hostile)
peace_rewards = definitions['ZOLTAN_PEACE_QUEST_REWARD'][0][2].findall('event')
assert [e.find('unlockShip').attrib for e in peace_rewards] == [{'id': '7'}] * 2
assert peace_rewards[1].find('crewMember').attrib == {'amount': '1', 'class': 'energy', 'all_skills': '2', 'id': 'name_Envoy'}
robert = definitions['CONFUSED_MANTIS_HOME'][0][2]
assert robert.findall('choice')[0].find('event/crewMember').attrib == {'amount': '1', 'class': 'mantis', 'id': 'name_RobertSmith'}

# Replace illustrative unknown starts with actual complete named roots from nameEvents.xml.
dynamic = next(c for c in cases if c['id'] == 'ftl-dynamic-crew')
dynamic_starts = [name for name, nodes in definitions.items() if any(file == 'data/nameEvents.xml' for file, _, _ in nodes)]
dynamic['dependencyNodes'], dynamic_refs, unresolved = group(dynamic_starts)
dynamic['externalOrUnresolvedLoads'] = sorted(unresolved)
dynamic['occurrences'] = [{'id': r['id'], 'sourceSha256': sha(r['source'].encode())} for r in rows if
                          r['file'] == 'data/nameEvents.xml' or r['attributes'].get('name') in dynamic_refs]

registry = {'schemaVersion': 1, 'game': 'FTL 1.6.13 / Steam build 4710954',
            'sourceInventory': 'english.jsonl', 'sourceInventorySha256': sha((OUT / 'english.jsonl').read_bytes()),
            'discovery': {'method': 'Complete archive/family and XML schema inventory; display/control classification; candidate searches followed by complete named XML dependency-group inspection. Not a full line-by-line literary audit.',
                          'inspectedFamilies': ['all 189 data files', 'English tables', 'inline event/blueprint text', 'localized crew-name pools', 'official overlay key sets', 'macOS startup strings', 'font/resource references'],
                          'excluded': ['textures and video by owner scope', 'audio: music and sound-effect resources; not extracted'],
                          'pending': ['compiled engine behavior and runtime reachability', 'renderer shaping/bidi/wrapping', 'potential additional subtle literary effects during full editorial reading'],
                          'translationGate': 'needs-review: locale-specific wording/solutions must be settled before ordinary translation'},
            'cases': cases,
            'structuralChecks': {'passwordBranches': 'passed: choices 2/4 reward, 1/3/5 fight',
                                 'moonQuiz': 'passed: 4 positive and 12 negative XML branch pairings',
                                 'translatorPurchase': 'passed: living Lanius recruit and -40 scrap',
                                 'engiUnion': 'passed: Engi-gated reward and two shared aftermath routes',
                                 'crystalStore': 'passed: all six keys and original eight-entry weighting',
                                 'peaceDialogue': 'passed: one reward route, four hostile alternatives, two ship-7 reward variants',
                                 'robertRecruitment': 'passed: name_RobertSmith remains class=mantis',
                                 'runtime': 'not-run'}}
# Supporting official wording is evidence, never the replacement English source.
comparison_keys = ['event_SECRET_WORD_ABADOTH_CONCLUSION_c2_choice',
                   'event_SECRET_WORD_ABADOTH_CONCLUSION_c3_choice',
                   'event_SECRET_WORD_ABADOTH_CONCLUSION_c4_choice',
                   'event_SECRET_WORD_ABADOTH_CONCLUSION_c5_choice',
                   'event_LANIUS_SCARED_CIVILIAN_LIST_2_text', 'name_Translator', 'bullet']
official_samples = {}
for locale in ['ru', 'ja', 'de']:
    table = {e.attrib['name']: e.text or '' for e in ET.parse(RAW / 'data' / ('text-' + locale + '.xml')).getroot()}
    official_samples[locale] = {key: table[key] for key in comparison_keys}
ru = official_samples['ru']
assert ru['event_SECRET_WORD_ABADOTH_CONCLUSION_c4_choice'] == ru['event_SECRET_WORD_ABADOTH_CONCLUSION_c5_choice']
registry['officialReferenceFinding'] = {
    'id': 'official-ru-password-label-collision', 'locale': 'ru', 'file': 'data/text-ru.xml',
    'sourceKeys': ['event_SECRET_WORD_ABADOTH_CONCLUSION_c4_choice', 'event_SECRET_WORD_ABADOTH_CONCLUSION_c5_choice'],
    'observation': 'The Russian overlay displays the same answer label for English ABADOTH (reward) and ABATODH (fight). Keep both IDs and use English plus the accepted glossary; do not copy this defect.',
    'runtime': 'not-run', 'officialFileModified': False}
(OUT / 'official-reference-analysis.json').write_text(json.dumps({'schemaVersion': 1,
    'samples': official_samples, 'finding': registry['officialReferenceFinding'],
    'technicalConclusions': ['Each official translation is a keyed language overlay, not a translated event-control graph.',
                            'names.xml holds separate runtime-language crew-name pools and display abbreviations.',
                            'pt is the installed runtime token for the site pt-BR language; zh-Hans is the installed token for site zh.',
                            'Only Japanese has a nonempty font_dotgothic credit; most overlays include an empty value and Chinese omits the key.',
                            'Runtime fallback order and native renderer behavior were not executed.']}, ensure_ascii=False, indent=2) + '\n')
for c in cases:
    ids = [r['id'] for r in c['occurrences']]
    assert len(ids) == len(set(ids))
(OUT / 'special-scenes.json').write_text(json.dumps(registry, ensure_ascii=False, indent=2) + '\n')
(OUT / 'SPECIAL-SCENES.md').write_text('# FTL special-scene index\n\n'
    'Source discovery is static. Locale adaptation and game runtime remain pending. '
    'The registry states discovery limits; it does not claim an exhaustive literary audit.\n\n'
    + '\n'.join('- `' + c['id'] + '` — ' + c['title'] + ': ' + str(len(c['occurrences'])) + ' source fields.' for c in cases) + '\n')
print(json.dumps({'cases': len(cases), 'checks': registry['structuralChecks'],
                  'externalLoadsByCase': {c['id']: c['externalOrUnresolvedLoads'] for c in cases}}, indent=2))
