#!/usr/bin/env python3
"""Prove byte-exact locale applicability after a text-only archive delta."""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from build_ru_probe import pkg_entries
from native_capture_compatibility import artifacts,load_proof

SHA=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
WRITE=lambda p,x:p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')

def prepare(batch,text,output,changed_locales):
    assert not output.exists()
    settings=json.loads((batch/'manifest.json').read_bytes())
    before=Path(settings['textArchiveDirectory'])/'ftl.dat';after=text/'ftl.dat'
    registry=Path(settings['rendererDirectory'])/'source/multilingual-native.json'
    config=json.loads(registry.read_bytes())
    assert SHA(before)==settings['textArchiveSha256'] and SHA(registry)==settings['registrySha256']
    old,new=pkg_entries(before.read_bytes()),pkg_entries(after.read_bytes())
    assert old.keys()==new.keys()
    assert all(old[name]['data']==new[name]['data'] for name in old if name!='data/text_misc.xml')
    images=[name for name in old if name.startswith('img/')]
    assert len(images)==2837
    def rows(entries):
        values={}
        for node in ET.fromstring(entries['data/text_misc.xml']['data']):
            key=(node.tag,node.get('name'),node.get('language'))
            assert key not in values
            values[key]={'attributes':dict(node.attrib),'text':node.text,'children':len(node)}
        return values
    a,b=rows(old),rows(new);assert a.keys()==b.keys()
    changed=[{'name':key[1],'language':key[2],'before':a[key],'after':b[key]} for key in a if a[key]!=b[key]]
    codes={config['locales'][locale]['runtimeCode'] for locale in changed_locales}
    assert changed and {row['language'] for row in changed}==codes
    assert all(row['before']['attributes']==row['after']['attributes'] and row['before']['children']==row['after']['children']==0 for row in changed)
    output.mkdir()
    data={'oldArchiveSha256':SHA(before),'newArchiveSha256':SHA(after),'otherMembersByteExact':True,
          'namesByteExact':True,'imageMembersByteExact':len(images),'changedTextSlots':changed}
    WRITE(output/'data-result.json',data)
    parts={name:{'path':str(path),'sha256':SHA(path)} for name,path in
        [('oldArchive',before),('newArchive',after),('registry',registry),('dataResult',output/'data-result.json')]}
    proof={'schemaVersion':1,'kind':'native-archive-capture-compatibility',
        'fromArtifacts':artifacts(settings),'toArtifacts':{**artifacts(settings),'textArchiveSha256':SHA(after)},
        'unaffectedLocales':[locale for locale in settings['locales'] if locale not in changed_locales],
        'affectedLocales':changed_locales,'components':parts,
        'decision':'Renderer, registry and executable exact; all archive members except listed named text values exact. Only excluded locales require recapture. Every retained original still needs its actual same-slot visual judgment.'}
    WRITE(output/'proof.json',proof)
    reference={'path':str(output/'proof.json'),'sha256':SHA(output/'proof.json')}
    load_proof(reference,{})
    return reference

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-batch',type=Path,required=True);p.add_argument('--text-directory',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--changed-locales',nargs='+',required=True)
    a=p.parse_args();print(json.dumps(prepare(a.source_batch.resolve(),a.text_directory.resolve(),a.output.resolve(),a.changed_locales)))
