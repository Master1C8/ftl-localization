#!/usr/bin/env python3
"""Structural fixtures for the shared locale adapter; no translation acceptance."""
import json
from pathlib import Path
import tempfile

import localize_locale as adapter


def main():
    config, selected, out, rows, aliases, targets, batches = adapter.load('es-419')
    assert len(rows) == 5496
    for invalid in ['ru', 'es', '../ru', 'unknown']:
        try:
            adapter.load(invalid)
        except AssertionError as error:
            assert 'Unknown or unconfigured locale' in str(error)
        else:
            raise AssertionError('Unknown locale accepted: ' + invalid)
    # Source-valued structural fixture, never installed as authored translations.
    fixture = {r['id']: r['source'] for r in rows}
    inputs = {'locale': 'es-419', 'totalUnits': len(rows), 'translatedUnits': len(rows),
              'complete': True, 'testFixture': 'source values; NOT linguistic evidence'}
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        first = adapter.build(root, rows, fixture, 'es-419', inputs)
        before = (root / 'generated').readlink()
        second = adapter.build(root, rows, fixture, 'es-419', inputs)
        assert first == second
        changed = dict(fixture)
        changed[rows[0]['id']] += ' STATIC FIXTURE'
        updated = {**inputs, 'testRevision': 2}
        try:
            adapter.build(root, rows, changed, 'es-419', updated, fail_after=2)
        except RuntimeError as error:
            assert str(error) == 'Injected export failure after write 2'
        else:
            raise AssertionError('Injected failure did not occur')
        assert (root / 'generated').readlink() == before
        adapter.legacy.verify_exports(root / 'generated', inputs)
        adapter.readback(root / 'generated', rows, fixture, 'es-419')
        # Successful continued use after failure and first-application postcondition.
        final = adapter.build(root, rows, changed, 'es-419', updated)
        adapter.readback(root / 'generated', rows, changed, 'es-419')
        assert (root / 'generated').readlink() != before
        assert adapter.build(root, rows, changed, 'es-419', updated) == final
        corpus = root / 'generated/corpus.jsonl'
        content = corpus.read_bytes()
        parsed = [json.loads(line) for line in corpus.read_text().splitlines()]
        parsed[0]['translation'] = 'DELIBERATE WRONG READBACK'
        corpus.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in parsed))
        try:
            adapter.readback(root / 'generated', rows, changed, 'es-419')
        except AssertionError:
            pass
        else:
            raise AssertionError('Wrong target accepted')
        corpus.write_bytes(content)
        adapter.readback(root / 'generated', rows, changed, 'es-419')
    print(json.dumps({'status': 'pass', 'fixtureUnits': 5496, 'outputs': len(first['outputs']),
                      'checks': ['explicit unknown locale rejection before writes', 'full source-valued fixture exported/read back',
                                 'reproducible first build', 'failure between writes retains previous selected snapshot',
                                 'readback after failure', 'successful subsequent application preserves all other fixture rows',
                                 'reproducible changed build', 'deliberately wrong target rejected; restored positive control passes'],
                      'boundary': 'Shared parsing/reinsertion/export/readback only; fixture values are English source. No semantic, native renderer, gameplay or installer evidence.'}, indent=2))


if __name__ == '__main__':
    main()
