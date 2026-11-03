#!/usr/bin/env python3
"""Guard one native mixed-script probe and independently restore the product.

Reuse the established ACL/save guard and QA archive replacement. Freeze every
later-read helper and the dylib before starting; never edit a live run version.
No game copy, locale source edit, installer launch, or published resource.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'dist/validation/native-script-probe-20261026'
RUN = BASE / 'run-001'
sha = lambda b: hashlib.sha256(b).hexdigest()


def main():
    assert not RUN.exists(), 'Reconcile existing run identity and restoration; never overwrite it'
    sys.path.insert(0, str(ROOT / 'tools'))
    import ru_acl_runtime_review as active_guard
    assert not active_guard.pids(), 'Existing game is outside this QA run'
    RUN.mkdir(parents=True)
    frozen = RUN / 'frozen'
    frozen.mkdir()
    for name in ['ru_acl_runtime_review.py', 'ru_punctuation_runtime_review.py', 'build_ru_probe.py']:
        shutil.copyfile(ROOT / 'tools' / name, frozen / name)
    shutil.copyfile(BASE / 'FTLCoreTextProbe.dylib', frozen / 'FTLCoreTextProbe.dylib')
    shutil.copyfile(ROOT / 'native/qa/FTLCoreTextProbe.mm', frozen / 'FTLCoreTextProbe.mm')
    shutil.copyfile(ROOT / 'native/qa/script-sample.txt', frozen / 'script-sample.txt')
    # The frozen proven runner adds only explicitly task-owned child env.
    guard_path = frozen / 'ru_acl_runtime_review.py'
    source = guard_path.read_text()
    before = "command = ['/usr/bin/open', '-n', '-g', '--env', 'HOME=' + str(QA_HOME),"
    after = "command = ['/usr/bin/open', '-n', '-g', '--env', 'DYLD_INSERT_LIBRARIES=' + str(RUN.parent / 'frozen/FTLCoreTextProbe.dylib'), '--env', 'FTL_QA_CORETEXT_PROBE=1', '--env', 'FTL_QA_CORETEXT_LOG=' + str(RUN.parent / 'coretext.log'), '--env', 'HOME=' + str(QA_HOME),"
    assert source.count(before) == 1
    guard_path.write_text(source.replace(before, after))
    del sys.modules['ru_acl_runtime_review']
    sys.path.insert(0, str(frozen))
    import ru_acl_runtime_review as native
    import ru_punctuation_runtime_review as qa
    from build_ru_probe import pkg_entries, replace_members
    native.ROOT = ROOT
    native.RUN = RUN / 'native'
    native.QA_HOME = native.RUN / 'profile-home'
    native.PROFILE = native.QA_HOME / 'Library/Application Support/FasterThanLight'
    product_path = native.GAME / 'Contents/Resources/ftl.dat'
    lock = (native.GAME.parent / '.vnrevival-ftl-ru/install.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    product = product_path.read_bytes()
    manifest = json.loads((ROOT / 'Sources/FTLTranslationInstaller/Resources/ModPayload/manifest.json').read_bytes())
    expected = manifest['expectedInstalledArchiveSha256']
    assert sha(product) == expected, 'Installed artifact differs from current supported product'
    native_plan = json.loads((ROOT / 'App/native-locale-patch.json').read_bytes())
    native_hash = sha((native.GAME / 'Contents/MacOS/FTL').read_bytes())
    assert native_hash == native_plan['patchedExecutableSha256'], 'Unsupported native executable'
    product_backup = RUN / 'product-ftl.dat'
    try:
        os.link(product_path, product_backup)
    except OSError:
        shutil.copyfile(product_path, product_backup)
    assert sha(product_backup.read_bytes()) == expected
    selected, tip_evidence = qa.select_tip(product)
    members = pkg_entries(selected)
    misc = members['data/text_misc.xml']['data']
    tree = ET.fromstring(misc)
    matches = [node for node in tree.findall('text') if node.get('name') == 'text_TIPS_LIST_PC_3' and node.get('language') == 'ru-vnrevival']
    assert len(matches) == 1
    node = matches[0]
    old = ET.tostring(node, encoding='utf-8')
    assert misc.count(old) == 1
    node.text = (frozen / 'script-sample.txt').read_text().rstrip('\n')
    new = ET.tostring(node, encoding='utf-8')
    changed_misc = misc.replace(old, new, 1)
    ET.fromstring(changed_misc)
    probe = replace_members(selected, {'data/text_misc.xml': changed_misc})
    actual = pkg_entries(probe)
    product_members = pkg_entries(product)
    differences = {name for name in actual if actual[name]['data'] != product_members[name]['data']}
    assert differences == {'data/text_misc.xml', 'data/newEvents.xml'}
    probe_hash = sha(probe)
    receipt = dict(productSha256=expected, probeSha256=probe_hash, nativeExecutableSha256=native_hash,
        productBackup=str(product_backup), selector=tip_evidence,
        sample=str(frozen / 'script-sample.txt'),
        boundary='Only existing PC_3 tip selector/text changes in QA archive; original native fonts remain. CoreText handles marked probe text in memory only.',
        frozenFiles={p.name: sha(p.read_bytes()) for p in frozen.iterdir() if p.is_file()})
    (RUN / 'fixture.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
    qa.atomic_replace(probe, product_path, expected)
    del product, selected, probe, members, actual, product_members
    try:
        native.main()
    finally:
        assert not native.pids(), 'Owned game remains live; preserve guard/fixture for reconciliation'
        assert sha(product_backup.read_bytes()) == expected
        qa.atomic_replace(product_backup.read_bytes(), product_path, probe_hash)
        assert sha(product_path.read_bytes()) == expected
        (RUN / 'archive-restoration.json').write_text(json.dumps(dict(productArchiveRestored=True,
            sha256=expected, gameStopped=True, probeNotDelivered=True), indent=2) + '\n')
        print('Exact product archive restored; script probe was QA-only.', flush=True)


if __name__ == '__main__':
    main()
