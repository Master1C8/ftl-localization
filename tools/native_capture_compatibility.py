"""Verify narrowly scoped reuse of actual captures; never create visual judgments."""
import copy
import hashlib
import json
from pathlib import Path

SHA=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def artifacts(manifest):
    return {k:manifest[k] for k in ['rendererSha256','registrySha256','textArchiveSha256','nativeExecutableSha256']}

def capture_artifacts(record):
    return dict(rendererSha256=record['runtimeFiles']['FTLMultilingual.dylib'],
                registrySha256=record['runtimeFiles']['multilingual-native.json'],
                textArchiveSha256=record['archiveSha256'],nativeExecutableSha256=record['executableSha256'])

def verify_header_equivalence(before,after):
    marker='inline CFAttributedStringRef FTLAttributedParagraph('
    old=before[before.index(marker):];new=after[after.index(marker):]
    assert old.replace('if(rtl) {','if(FTLParagraphUsesRTL(text,rtl)) {')==new,'Unchanged non-RTL paragraph body not established'
    assert 'if(!rtlLocale)return false;' in after,'Missing immediate non-RTL return'

def verify_config_equivalence(before,after,locales):
    def projected(value):
        value=copy.deepcopy(value)
        codes={value['locales'][locale]['runtimeCode'] for locale in locales}
        for locale in locales:
            assert value['locales'][locale]['paragraphDirection']!='rtl','Affected RTL locale cannot reuse its old renderer'
        for rule in value['uiCaptionBudgets'].values():
            rule.pop('evidence',None)
            if 'minimumCapByRuntimeCode' in rule:
                rule['minimumCapByRuntimeCode']={key:cap for key,cap in rule['minimumCapByRuntimeCode'].items() if key in codes}
        return value
    assert projected(before)==projected(after),'Runtime configuration changed for a retained locale'

def compose_proofs(steps):
    assert len(steps)>=2,'A compatibility chain needs at least two actual boundaries'
    eligible=set(steps[0]['unaffectedLocales'])
    for before,after in zip(steps,steps[1:]):
        assert before['toArtifacts']==after['fromArtifacts'],'Compatibility boundaries do not join'
        eligible.intersection_update(after['unaffectedLocales'])
    result={'fromArtifacts':steps[0]['fromArtifacts'],'toArtifacts':steps[-1]['toArtifacts'],
            'unaffectedLocales':sorted(eligible)}
    if any('unaffectedScenes' in step for step in steps):
        scenes={'settings','hangar','event','equipment'}
        for step in steps:scenes.intersection_update(step.get('unaffectedScenes',scenes))
        result['unaffectedScenes']=sorted(scenes)
    return result

def load_proof(reference,cache):
    path=Path(reference['path']);key=(str(path),reference['sha256'])
    assert path.is_absolute() and path.is_file() and not path.is_symlink()
    assert SHA(path)==reference['sha256'],'Capture compatibility receipt changed'
    if key in cache:return cache[key]
    proof=json.loads(path.read_bytes());assert proof['schemaVersion']==1
    if proof['kind']=='native-capture-compatibility-chain':
        combined=compose_proofs([load_proof(step,cache) for step in proof['steps']])
        for name,value in combined.items():assert proof[name]==value,'Declared compatibility chain scope differs'
        cache[key]=proof;return proof
    assert proof['kind'] in ['native-capture-compatibility','native-archive-capture-compatibility','native-renderer040-capture-compatibility','native-renderer041-capture-compatibility','native-hangar-placement-capture-compatibility']
    parts={}
    for name,item in proof['components'].items():
        p=Path(item['path']);assert p.is_absolute() and p.is_file() and not p.is_symlink() and SHA(p)==item['sha256'],name
        parts[name]=p
    if proof['kind'] in ['native-renderer040-capture-compatibility','native-renderer041-capture-compatibility','native-hangar-placement-capture-compatibility']:
        import importlib.util
        spec=importlib.util.spec_from_file_location('ftl_pinned_renderer_equivalence',parts['verifier'])
        verifier=importlib.util.module_from_spec(spec);spec.loader.exec_module(verifier)
        old,new=proof['fromArtifacts'],proof['toArtifacts']
        assert old['textArchiveSha256']==new['textArchiveSha256'] and old['nativeExecutableSha256']==new['nativeExecutableSha256']
        assert verifier.verify_builds(parts['oldBuild'],parts['newBuild'],proof['unaffectedLocales'])
        for name,expected in [('oldBuild',old),('newBuild',new)]:
            build=json.loads(parts[name].read_bytes())
            assert build['dylibSha256']==expected['rendererSha256']
            assert build['sourceHashes']['multilingual-native.json']==expected['registrySha256']
        excluded={'ar','fa','he','bg','sr','id'} if proof['kind']=='native-renderer040-capture-compatibility' else ({'bg'} if proof['kind']=='native-renderer041-capture-compatibility' else set())
        assert set(proof['unaffectedLocales']).isdisjoint(excluded)
        if proof['kind']=='native-hangar-placement-capture-compatibility':
            assert set(proof['unaffectedScenes'])=={'settings','event','equipment'},'Hangar placement requires fresh hangar originals'
        cache[key]=proof;return proof
    if proof['kind']=='native-archive-capture-compatibility':
        old,new=proof['fromArtifacts'],proof['toArtifacts']
        assert all(old[name]==new[name] for name in old if name!='textArchiveSha256'),'Archive-only reuse changed the renderer'
        assert SHA(parts['oldArchive'])==old['textArchiveSha256'] and SHA(parts['newArchive'])==new['textArchiveSha256']
        assert SHA(parts['registry'])==new['registrySha256']
        config=json.loads(parts['registry'].read_bytes());data=json.loads(parts['dataResult'].read_bytes())
        assert data['oldArchiveSha256']==old['textArchiveSha256'] and data['newArchiveSha256']==new['textArchiveSha256']
        assert data['otherMembersByteExact'] is True and data['namesByteExact'] is True and data['imageMembersByteExact']==2837
        codes={config['locales'][locale]['runtimeCode'] for locale in config['locales'] if locale not in proof['unaffectedLocales']}
        assert data['changedTextSlots'] and all(row['language'] in codes for row in data['changedTextSlots']),'Archive change affects a retained locale'
        cache[key]=proof;return proof
    old=json.loads(parts['oldBuild'].read_bytes());new=json.loads(parts['newBuild'].read_bytes())
    assert old['dylibSha256']==proof['fromArtifacts']['rendererSha256'] and new['dylibSha256']==proof['toArtifacts']['rendererSha256']
    assert set(old['sourceHashes'])==set(new['sourceHashes'])
    changed={name for name in old['sourceHashes'] if old['sourceHashes'][name]!=new['sourceHashes'][name]}
    assert changed <= {'FTLCoreTextParagraph.hpp','multilingual-native.json'} and 'FTLCoreTextParagraph.hpp' in changed,'Broader renderer change cannot use this proof'
    for build,record in [(parts['oldBuild'].parent,old),(parts['newBuild'].parent,new)]:
        assert SHA(build/'FTLMultilingual.dylib')==record['dylibSha256']
        for name,digest in record['sourceHashes'].items():assert SHA(build/'source'/name)==digest
    verify_header_equivalence((parts['oldBuild'].parent/'source/FTLCoreTextParagraph.hpp').read_text(),(parts['newBuild'].parent/'source/FTLCoreTextParagraph.hpp').read_text())
    oldcfg=json.loads(parts['oldConfig'].read_bytes());newcfg=json.loads(parts['newConfig'].read_bytes())
    assert SHA(parts['oldConfig'])==proof['fromArtifacts']['registrySha256'] and SHA(parts['newConfig'])==proof['toArtifacts']['registrySha256']
    verify_config_equivalence(oldcfg,newcfg,proof['unaffectedLocales'])
    test=json.loads(parts['paragraphResult'].read_bytes());assert test['allAttributedStringsExact'] is True and test['units']==98928 and test['fontCases']==197856
    assert SHA(parts['paragraphTestHeader'])==new['sourceHashes']['FTLCoreTextParagraph.hpp'],'Equivalence test used a different header'
    data=json.loads(parts['dataResult'].read_bytes());assert data['oldArchiveSha256']==proof['fromArtifacts']['textArchiveSha256'] and data['newArchiveSha256']==proof['toArtifacts']['textArchiveSha256']
    assert data['otherMembersByteExact'] is True and data['namesByteExact'] is True and data['imageMembersByteExact']==2837
    affected_codes={newcfg['locales'][locale]['runtimeCode'] for locale in newcfg['locales'] if locale not in proof['unaffectedLocales']}
    assert all(row['language'] in affected_codes for row in data['changedTextSlots']),'Retained locale text changed'
    assert proof['fromArtifacts']['nativeExecutableSha256']==proof['toArtifacts']['nativeExecutableSha256']
    cache[key]=proof;return proof

def verify_retained_capture(record,manifest,cache):
    retained=record['retainedCapture']
    if capture_artifacts(record)!=artifacts(manifest):
        proof=load_proof(retained['compatibility'],cache)
        assert record['locale'] in proof['unaffectedLocales'],'Affected locale must be recaptured'
        assert record['requestedScene'] in proof.get('unaffectedScenes',['settings','hangar','event','equipment']),'Affected scene must be recaptured'
        assert artifacts(manifest)==proof['toArtifacts'] and capture_artifacts(record)==proof['fromArtifacts']
    else:
        assert 'compatibility' not in retained,'Same-artifact reuse needs only its actual source receipt'
    path=Path(retained['sourceRecord']['path']);assert path.is_file() and not path.is_symlink() and SHA(path)==retained['sourceRecord']['sha256']
    source=json.loads(path.read_bytes());image=Path(source['path'])
    assert image.is_file() and not image.is_symlink() and SHA(image)==source['sha256']==record['sha256']
    expected={**source,'path':record['path'],'retainedCapture':retained}
    assert expected==record,'Retained capture differs from its actual source receipt'
