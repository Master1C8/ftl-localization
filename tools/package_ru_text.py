#!/usr/bin/env python3
"""Package the verified text-only review handoff reproducibly, without installation."""
import argparse
import json
import os
from pathlib import Path
import tempfile
import zipfile

import localize_text as text
import review_context as context

ROOT = text.ROOT
OUT = ROOT / 'dist/ftl-1.6.13-ru-text-review.zip'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-review', action='store_true',
                        help='Create the versioned owner-requested self-review handoff; preserve the previous ZIP')
    args = parser.parse_args()
    output = ROOT / 'dist/ftl-1.6.13-ru-text-self-reviewed-001.zip' if args.self_review else OUT
    rows, aliases, translations, batches = text.load()
    text.verify_scene_bindings(translations)
    binding = text.export_binding(rows, translations, batches)
    resources = text.OUT / 'generated'
    export = text.verify_exports(resources, binding)
    packet = ROOT / 'localization/ru/audit/diff-001'
    audit = json.loads((packet / 'manifest.json').read_text())
    assert audit['inputs'] == binding and audit['counts']['changed'] == 318
    members = {'README.md': (text.OUT / 'TEXT-HANDOFF.md').read_bytes()}
    for path in sorted(resources.rglob('*')):
        if path.is_file():
            members['resources/' + str(path.relative_to(resources))] = path.read_bytes()
    for path in sorted(packet.iterdir()):
        assert path.is_file()
        members['review/diff-001/' + path.name] = path.read_bytes()
    for name in ['en.json', 'ru.json', 'manifest.json', 'working-reference.json']:
        members['glossary/' + name] = (ROOT / 'localization/glossary' / name).read_bytes()
    for name in ['INDEPENDENT-REVIEW.md', 'REVIEW-RECIPE.md', 'regressions.json', 'closure-spec-001.json']:
        members['review/' + name] = (ROOT / 'localization/ru/audit' / name).read_bytes()
    semantic = ROOT / 'localization/ru/audit/semantic-001'
    for name in ['baseline.json', 'rows.jsonl', 'all-ids.txt', 'proposal-review.json',
                 'crew-followup-read-01.json', 'crew-followup-read-02.json']:
        members['review/semantic-001/' + name] = (semantic / name).read_bytes()
    for folder in ['reads', 'adjudication', 'supplementary-findings']:
        for path in sorted((semantic / folder).glob('*.json')):
            members['review/semantic-001/' + folder + '/' + path.name] = path.read_bytes()
    for name in ['plan.json', 'application-tests.json']:
        members['review/correction-001/' + name] = (ROOT / 'localization/ru/audit/correction-001' / name).read_bytes()
    members['review/source-findings.json'] = (ROOT / 'localization/source-findings.json').read_bytes()
    members['review/special-scene-decisions.json'] = (text.OUT / 'special-scene-decisions.json').read_bytes()
    if args.self_review:
        run = text.OUT / 'audit/self-review-001'
        result = json.loads((run / 'result.json').read_text())
        assert result['reviewedUnits'] == result['closureUnits'] == 4648
        assert result['acceptedCorrections'] == 0 and result['resourceSnapshot'] == export['snapshot']
        assert result['toolSha256'] == context.sha((ROOT / 'tools/self_review_ru.py').read_bytes())
        for name, digest in result['evidence'].items():
            assert context.sha((ROOT / name).read_bytes()) == digest
        for path in sorted(run.rglob('*')):
            if path.is_file():
                members['review/self-review-001/' + str(path.relative_to(run))] = path.read_bytes()
    for name, pin in audit['components'].items():
        assert context.sha(members['review/diff-001/' + name]) == pin['sha256']
    manifest = {'schemaVersion': 1, 'game': 'FTL 1.6.13 / Steam 4710954', 'locale': 'ru',
                'units': len(rows), 'changedAfterFullAuthorRead': 318,
                'resourceSnapshot': export['snapshot'], 'inputs': binding,
                'editorial': 'Full author read and corrections complete; independent review pending',
                'runtime': 'Unverified under owner text-only decision; no game launch or installation',
                'publication': 'Not performed', 'archiveType': 'Text-stage review and integration handoff',
                'members': {name: {'sha256': context.sha(data), 'bytes': len(data)}
                            for name, data in sorted(members.items())},
                'selfHashRule': 'Every member except PACKAGE-MANIFEST.json is hashed here; the whole ZIP is hashed externally.'}
    if args.self_review:
        manifest['editorial'] = 'Full 5496-unit author audit and 318 corrections; owner-requested 4648-unit author reread clean. Independent review not performed.'
        manifest['selfReviewResultSha256'] = context.sha((run / 'result.json').read_bytes())
    members['PACKAGE-MANIFEST.json'] = context.encode(manifest)
    output.parent.mkdir(exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix='.ru-text-package-', suffix='.zip', dir=output.parent)
    os.close(descriptor)
    temporary = Path(temporary)
    try:
        with zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name, data in sorted(members.items()):
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        with zipfile.ZipFile(temporary) as archive:
            assert archive.testzip() is None
            assert len(archive.namelist()) == len(members) == len(set(archive.namelist()))
            assert set(archive.namelist()) == set(members)
            assert all(archive.read(name) == data for name, data in members.items())
            actual = list(map(json.loads, archive.read('resources/corpus.jsonl').decode().splitlines()))
            assert [(r['id'], r['translation']) for r in actual] == [(r['id'], translations[r['id']]) for r in rows]
        digest = context.sha(temporary.read_bytes())
        if output.exists():
            assert context.sha(output.read_bytes()) == digest, 'Existing delivery differs; preserve it and reconcile'
        else:
            os.replace(temporary, output)
        receipt = {'path': str(output.relative_to(ROOT)), 'sha256': digest, 'bytes': output.stat().st_size,
                   'members': len(members), 'units': len(rows), 'resourceSnapshot': export['snapshot'],
                   'packageManifestSha256': context.sha(members['PACKAGE-MANIFEST.json']),
                   'checks': 'Every ZIP member read back, CRC checked, complete canonical corpus compared; deterministic timestamps/order/modes',
                   'editorial': manifest['editorial'], 'runtime': manifest['runtime']}
        path = text.OUT / ('package-self-review-001.json' if args.self_review else 'package.json')
        content = context.encode(receipt)
        if path.exists():
            assert path.read_bytes() == content, 'Existing package receipt differs'
        else:
            path.write_bytes(content)
        print(json.dumps(receipt))
    finally:
        if temporary.exists():
            temporary.unlink()

if __name__ == '__main__':
    main()
