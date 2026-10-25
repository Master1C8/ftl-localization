#!/usr/bin/env python3
"""Read FTL progress without changing locale files or launching models.

Checkpoint counters may be top-level or inside `counts`. Recognize both; a
missing field is unknown, not zero. Prefer a current checkpoint to an older
author result, and flag conflicting counters instead of taking their maximum.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def semantic_counter(checkpoint, author, legacy_status, total, no_work=False):
    values = []
    for label, value in [('checkpoint.fullSemanticReviewedUnits', checkpoint.get('fullSemanticReviewedUnits')),
                         ('checkpoint.counts.fullSemanticReviewedUnits', checkpoint.get('counts', {}).get('fullSemanticReviewedUnits'))]:
        if type(value) is int and 0 <= value <= total:
            values.append((value, label))
    if values:
        if len({value for value, label in values}) != 1:
            return None, 'conflicting checkpoint counters'
        return values[0]
    value = author.get('fullSemanticReviewedUnits')
    if type(value) is int and 0 <= value <= total:
        return value, 'author-result.fullSemanticReviewedUnits'
    legacy = legacy_status.get('fullSemanticAudit', '')
    if isinstance(legacy, str) and legacy.startswith('Author-complete:') and ('all ' + str(total) + ' units read') in legacy:
        return total, 'legacy status: explicit complete author audit'
    if no_work:
        return 0, 'not started: no locale directory'
    return None, 'semantic counter unavailable'


def snapshot(root=ROOT):
    config = json.loads((root / 'localization/multilingual.json').read_bytes())
    total = config['source']['units']
    source = [json.loads(line) for line in (root / config['source']['inventory']).read_text().splitlines()]
    source += [json.loads(line) for line in (root / 'localization-assets/platform-macos.jsonl').read_text().splitlines()
               if json.loads(line)['locale'] == 'en']
    assert len(source) == total
    aliases = {row.get('attributes', {}).get('name') if row['file'].startswith('data/text_')
               else row.get('key', 'u' + str(i).zfill(5)) for i, row in enumerate(source, 1)}
    assert len(aliases) == total
    result = []
    for locale in ['ru', *config['locales']]:
        folder = root / 'localization' / locale
        seen, errors = set(), []
        for path in sorted((folder / 'batches').glob('*.json')):
            try:
                pairs = json.loads(path.read_bytes())
                assert isinstance(pairs, list)
            except (OSError, ValueError, AssertionError):
                errors.append('Unreadable/in-flight batch: ' + str(path.relative_to(root)))
                continue
            for pair in pairs:
                if not isinstance(pair, list) or len(pair) != 2:
                    errors.append('Invalid authored pair: ' + path.name)
                    continue
                alias, target = pair
                if alias not in aliases or alias in seen or not isinstance(target, str) or not target.strip():
                    errors.append('Unknown/duplicate/empty authored alias: ' + str(alias))
                    continue
                seen.add(alias)
        documents = {}
        for name in ['checkpoint.json', 'author-result.json', 'status.json', 'review-result.json']:
            path = folder / name
            try:
                documents[name] = json.loads(path.read_bytes()) if path.exists() else {}
            except (OSError, ValueError):
                documents[name] = {}
                errors.append('Unreadable/in-flight status: ' + str(path.relative_to(root)))
        reviewed, provenance = semantic_counter(documents['checkpoint.json'], documents['author-result.json'],
                                                documents['status.json'], total, not folder.exists())
        independent = documents['review-result.json'].get('status')
        pinned_manifest = documents['review-result.json'].get('artifactManifestSha256')
        manifest = folder / 'generated/manifest.json'
        if independent == 'clean' and pinned_manifest and manifest.exists():
            if hashlib.sha256(manifest.read_bytes()).hexdigest() != pinned_manifest:
                independent = 'needs-review: artifact changed'
        translated = len(seen) if not errors else None
        result.append({'locale': locale, 'totalUnits': total, 'translatedUnits': translated,
                       'translationPercent': round(100 * translated / total, 1) if translated is not None else None,
                       'authorReviewedUnits': reviewed,
                       'authorReviewPercent': round(100 * reviewed / total, 1) if reviewed is not None else None,
                       'counterProvenance': provenance, 'independent': independent,
                       'authorStatus': documents['author-result.json'].get('status'), 'errors': errors})
    new = [row for row in result if row['locale'] != 'ru']
    known = all(row['translatedUnits'] is not None for row in new)
    authored = sum(row['translatedUnits'] for row in new) if known else None
    return {'sourceUnitsPerLocale': total, 'locales': result, 'newLocaleCount': len(new),
            'newAuthoredUnits': authored,
            'newTranslationPercent': round(100 * authored / (len(new) * total), 1) if known else None,
            'boundary': 'Stored authored inputs and saved review reports only; percentages are not renderer, installer or release acceptance.'}


if __name__ == '__main__':
    print(json.dumps(snapshot(), ensure_ascii=False, indent=2))
