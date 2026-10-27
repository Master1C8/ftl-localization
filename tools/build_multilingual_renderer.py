#!/usr/bin/env python3
"""Build a signed renderer from an immutable source/configuration snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ['FTLMultilingual.mm', 'FTLProfileIO.mm', 'FTLProfileRouting.hpp',
           'FTLCoreTextLine.hpp', 'FTLCoreTextFit.hpp', 'FTLCaptionRule.hpp', 'FTLCoreTextLayout.hpp', 'FTLCoreTextParagraph.hpp', 'FTLCoreTextWrap.hpp', 'FTLLocaleGrid.hpp', 'FTLUTF8Tail.hpp', 'FTLUTF8TailThunk.hpp', 'FTLTextContrast.hpp', 'FTLFontFit.hpp', 'FTLQAInput.hpp', 'FTLNativeFontPlacement.hpp']
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def build(destination,binary_from=None,registry=None):
    destination = destination.resolve()
    assert destination.is_relative_to(ROOT / 'dist') and not destination.exists()
    source = destination / 'source'
    source.mkdir(parents=True)
    for name in SOURCES:
        shutil.copyfile(ROOT / 'native' / name, source / name)
    registry=(registry or ROOT/'App/multilingual-native.json').resolve()
    assert registry==ROOT/'App/multilingual-native.json' or registry.is_relative_to(ROOT/'dist'), 'Use canonical configuration or an explicit owned QA registry'
    registry_hash=sha(registry)
    shutil.copyfile(registry, source / 'multilingual-native.json')
    pins = {p.name: sha(p) for p in source.iterdir()}
    config = json.loads((source / 'multilingual-native.json').read_bytes())
    assert len(config['locales']) == 21
    output = destination / 'FTLMultilingual.dylib'
    command = ['/usr/bin/clang++', '-std=c++17', '-arch', 'x86_64', '-dynamiclib', '-O2',
               '-framework', 'Foundation', '-framework', 'CoreText', '-framework', 'CoreGraphics',
               str(source / 'FTLMultilingual.mm'), str(source / 'FTLProfileIO.mm'), '-o', str(output)]
    binary_reference=None
    if binary_from is None:
        subprocess.run(command, check=True)
        subprocess.run(['/usr/bin/codesign', '--force', '--sign', '-', str(output)], check=True)
    else:
        binary_from=binary_from.resolve()
        prior=json.loads((binary_from/'build.json').read_bytes())
        assert {key:value for key,value in pins.items() if key!='multilingual-native.json'}=={key:value for key,value in prior['sourceHashes'].items() if key!='multilingual-native.json'},'Runtime configuration revision must retain every compiled source byte'
        for name,digest in prior['sourceHashes'].items():assert sha(binary_from/'source'/name)==digest
        assert sha(binary_from/'FTLMultilingual.dylib')==prior['dylibSha256']
        shutil.copyfile(binary_from/'FTLMultilingual.dylib',output)
        binary_reference={'path':str(binary_from/'build.json'),'sha256':sha(binary_from/'build.json'),'dylibSha256':prior['dylibSha256']}
        command=None
    subprocess.run(['/usr/bin/codesign', '--verify', '--strict', str(output)], check=True)
    assert {p.name: sha(p) for p in source.iterdir()} == pins
    assert sha(registry)==registry_hash
    record = {'kind': 'immutable-multilingual-renderer-build', 'architecture': 'x86_64',
              'sourceHashes': pins, 'command': command, 'dylibSha256': sha(output),
              'locales': list(config['locales']), 'codesign': 'ad-hoc-verified',
              'runtime': 'not-run', 'visual': 'not-run', 'installed': False}
    record['registryInput']={'path':str(registry),'sha256':registry_hash}
    if binary_reference:record['runtimeConfigurationOnly']={'binaryBuild':binary_reference,'boundary':'Exact signed binary reused; only its external runtime JSON configuration changed. No compilation claimed.'}
    (destination / 'build.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--runtime-config-from',type=Path)
    parser.add_argument('--registry',type=Path,help='Explicit owned QA registry; canonical source is the default')
    args=parser.parse_args();build(args.output,args.runtime_config_from,args.registry)
