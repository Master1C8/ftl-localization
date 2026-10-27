"""Reproduce narrowly declared renderer040 applicability for unchanged locales."""
import copy
import hashlib
import json
import re
from pathlib import Path

SHA=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def verify_sources(before,after):
    old=(before/'FTLMultilingual.mm').read_text();new=(after/'FTLMultilingual.mm').read_text()
    def remove(value,count=1):
        nonlocal new
        assert new.count(value)==count,'Unexpected source delta multiplicity'
        new=new.replace(value,'')
    remove('#include "FTLCoreTextWrap.hpp"\n')
    remove('int qaDriveState=0;\nbool qaPaused=false,qaJumpCaptionPainted=false;\nauto& qaJumpCaption(){static std::string value;return value;}\n')
    new=new.replace('minimumCapByRuntimeCode; std::vector<std::string> runtimeCodes; };','minimumCapByRuntimeCode; };')
    remove('const std::string& activeLocale();\n')
    assert new.count(',found->second.runtimeCodes})')==2
    new=new.replace(',found->second.runtimeCodes})','})')
    new,count=re.subn(r'\.matches\((value|text),int\(font.nativeSize\),activeLocale\(\)\)',r'.matches(\1,int(font.nativeSize))',new)
    assert count==5
    remove('    if(qaScenesEnabled) {\n        if(key=="button_jump")qaJumpCaption()=value;\n        if(collectingDrive&&key=="ftl_ready")qaDriveState=2;\n        if(collectingDrive&&key=="ftl_charging")qaDriveState=1;\n    }\n')
    new=new.replace('qaPaused=at<bool(*)(void*)>(0x1000bf470)(self);qaObserved(qaOriginalGameplay,self,QAGameplay);','qaObserved(qaOriginalGameplay,self,QAGameplay);')
    remove('        if([action isEqualToString:@"space"]&&!at<bool(*)(void*)>(0x1000bf470)(*reinterpret_cast<void* const*>(app+0x10))) {\n            ack(next,"rejected","Unpause command requires actual native paused gameplay");return;\n        }\n')
    new=new.replace('s.action=="1"?49:s.action=="space"?32:105','s.action=="1"?49:105')
    new=new.replace('qaWeaponTooltip=false;qaDriveState=0;qaPaused=false;qaJumpCaptionPainted=false;++qaFrames;','qaWeaponTooltip=false;++qaFrames;')
    remove(r'\"ftlState\":%d,\"paused\":%s,\"jumpCaptionPainted\":%s,')
    remove(',qaDriveState,qaPaused?"true":"false",qaJumpCaptionPainted?"true":"false"')
    remove('            take=FTLKeepRomanTierWithWord((__bridge CFStringRef)string,setter,position,take,next,wrap,\n                budget>0&&wrap==55&&int(font.nativeSize)==12&&rtlLocales().count(activeLocale()));\n')
    remove('        if(collectingDrive&&!qaJumpCaption().empty()&&text==qaJumpCaption())qaJumpCaptionPainted=true;\n')
    remove('            for(NSString *code in entry[@"runtimeCodes"]) {\n                if(!runtimeCodes().count(code.UTF8String))fatal("Invalid caption locale scope");\n                spec.runtimeCodes.push_back(code.UTF8String);\n            }\n')
    assert old==new,'Renderer has an unexplained source change'
    old=(before/'FTLCaptionRule.hpp').read_text();new=(after/'FTLCaptionRule.hpp').read_text()
    new=new.replace('    std::vector<std::string> runtimeCodes;\n','')
    new=new.replace('int nativeSize, const std::string& runtimeCode="") const','int nativeSize) const')
    new=new.replace('        if (!runtimeCodes.empty() && std::find(runtimeCodes.begin(), runtimeCodes.end(), runtimeCode) == runtimeCodes.end()) return false;\n','')
    assert old==new,'Caption matcher has an unexplained source change'
    old=(before/'FTLQAInput.hpp').read_text();new=(after/'FTLQAInput.hpp').read_text()
    assert new.replace('(action=="i"||action=="space")','action=="i"')==old
    wrap=(after/'FTLCoreTextWrap.hpp').read_text()
    assert SHA(after/'FTLCoreTextWrap.hpp')=='6e5c14949127dde80d007bfee7e74b98aba41d3316cd451012276691c80699dd','Unreviewed wrap helper version'
    assert wrap.index('if(!enabled)return take;')<wrap.index('NSString *value=')
    assert 'budget>0&&wrap==55&&int(font.nativeSize)==12&&rtlLocales().count(activeLocale())' in (after/'FTLMultilingual.mm').read_text()

def verify_configs(before,after,locales):
    def projected(value):
        value=copy.deepcopy(value)
        value['locales']={key:row for key,row in value['locales'].items() if key in locales}
        assert len(value['locales'])==len(locales)
        assert all(row['paragraphDirection']=='ltr' for row in value['locales'].values()),'RTL wrap change needs new native captures'
        codes={row['runtimeCode'] for row in value['locales'].values()}
        rules={}
        for key,row in value['uiCaptionBudgets'].items():
            if row.get('runtimeCodes') and not codes.intersection(row['runtimeCodes']):continue
            row.pop('evidence',None)
            if 'minimumCapByRuntimeCode' in row:row['minimumCapByRuntimeCode']={code:cap for code,cap in row['minimumCapByRuntimeCode'].items() if code in codes}
            rules[key]=row
        value['uiCaptionBudgets']=rules
        return value
    assert projected(before)==projected(after),'Retained locale effective configuration changed'

def verify_builds(old_path,new_path,locales):
    old=json.loads(old_path.read_bytes());new=json.loads(new_path.read_bytes())
    expected={'FTLMultilingual.mm','FTLCaptionRule.hpp','FTLQAInput.hpp','multilingual-native.json'}
    assert set(new['sourceHashes'])-set(old['sourceHashes'])=={'FTLCoreTextWrap.hpp'}
    assert set(old['sourceHashes'])-set(new['sourceHashes'])==set()
    assert {key for key in old['sourceHashes'] if old['sourceHashes'][key]!=new['sourceHashes'][key]}==expected
    for path,record in [(old_path,old),(new_path,new)]:
        assert SHA(path.parent/'FTLMultilingual.dylib')==record['dylibSha256']
        for name,digest in record['sourceHashes'].items():assert SHA(path.parent/'source'/name)==digest
    verify_sources(old_path.parent/'source',new_path.parent/'source')
    verify_configs(json.loads((old_path.parent/'source/multilingual-native.json').read_bytes()),json.loads((new_path.parent/'source/multilingual-native.json').read_bytes()),locales)
    return True
