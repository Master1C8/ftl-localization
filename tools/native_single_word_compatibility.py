"""Exact040→041 source boundary: only Bulgarian narrow-word fitting is enabled."""
import copy
import hashlib
import json
from pathlib import Path
SHA=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def verify_sources(before,after):
    old=(before/'FTLMultilingual.mm').read_text();new=(after/'FTLMultilingual.mm').read_text()
    edits=[
        'auto& singleWordFitLocales() { static std::unordered_set<std::string> value; return value; }\n',
        '        face=FTLFitAlphabeticCaptionWord(face,(__bridge CFStringRef)string,wrap,\n            budget>0&&wrap==55&&singleWordFitLocales().count(activeLocale()));\n',
        '            if([entry[@"fitSingleWordCaptions"] boolValue])singleWordFitLocales().insert([entry[@"runtimeCode"] UTF8String]);\n']
    for edit in edits:assert new.count(edit)==1;new=new.replace(edit,'')
    assert new==old,'Unexplained renderer041 source delta'
    wrap=(after/'FTLCoreTextWrap.hpp').read_text()
    assert SHA(after/'FTLCoreTextWrap.hpp')=='80ff5ce46b58e2ef146d33b9d67bbab5459ae1a9ac74ff62382f52b35b35103b'
    prefix=wrap.split('\n// A narrow alphabetic caption',1)[0].replace('#include "FTLCoreTextFit.hpp"\n','')
    assert prefix==(before/'FTLCoreTextWrap.hpp').read_text(),'Existing RTL wrapping changed'
    assert 'bool enabled) {\n    if(!enabled)return font;\n' in wrap

def verify_configs(before,after,locales):
    assert len(locales)==len(set(locales)) and 'bg' not in locales
    assert all(not after['locales'][locale].get('fitSingleWordCaptions',False) for locale in locales)
    def projected(value):
        value=copy.deepcopy(value)
        value['locales']={key:row for key,row in value['locales'].items() if key in locales}
        assert len(value['locales'])==len(locales)
        return value
    assert projected(before)==projected(after),'Retained locale configuration changed'

def verify_builds(old_path,new_path,locales):
    old=json.loads(old_path.read_bytes());new=json.loads(new_path.read_bytes())
    assert old['sourceHashes'].keys()==new['sourceHashes'].keys()
    assert {key for key in old['sourceHashes'] if old['sourceHashes'][key]!=new['sourceHashes'][key]}=={'FTLMultilingual.mm','FTLCoreTextWrap.hpp','multilingual-native.json'}
    for path,record in [(old_path,old),(new_path,new)]:
        assert SHA(path.parent/'FTLMultilingual.dylib')==record['dylibSha256']
        for name,digest in record['sourceHashes'].items():assert SHA(path.parent/'source'/name)==digest
    verify_sources(old_path.parent/'source',new_path.parent/'source')
    verify_configs(json.loads((old_path.parent/'source/multilingual-native.json').read_bytes()),json.loads((new_path.parent/'source/multilingual-native.json').read_bytes()),locales)
    return True
