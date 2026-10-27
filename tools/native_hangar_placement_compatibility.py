"""Exact source boundary for native large-name bearing inside hangar rendering.

This establishes applicability of existing non-hangar captures, not pixel QA.
All hangar originals require fresh actual captures and visual judgments.
"""
import copy
import hashlib
import json
SHA=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def verify_sources(before,after):
    old=(before/'FTLMultilingual.mm').read_text()
    new=(after/'FTLMultilingual.mm').read_text()
    edits=[
        ('#include "FTLNativeFontPlacement.hpp"\n',''),
        ('bool renderingNativeHangar=false;\n',''),
        ('struct Block { int texture=0, width=0, height=0; float advance=0, lineHeight=0, baseline=0,inkAbove=0,inkBelow=0; int lines=0; int maxAlpha=0,maxAlphaX=0,maxAlphaY=0; };',
         'struct Block { int texture=0, width=0, height=0; float advance=0, lineHeight=0; int lines=0; int maxAlpha=0,maxAlphaX=0,maxAlphaY=0; };'),
        ('struct Role { float cap, nativeHeight; bool bold; float topInset=0; };',
         'struct Role { float cap, nativeHeight; bool bold; };'),
        ('void qaHangar(void *self){\n    struct Restore {bool old;~Restore(){renderingNativeHangar=old;}} restore{renderingNativeHangar};\n    renderingNativeHangar=true;\n    if(qaScenesEnabled)qaObserved(qaOriginalHangar,self,QAHangar);\n    else qaOriginalHangar(self);\n}',
         'void qaHangar(void *self){qaObserved(qaOriginalHangar,self,QAHangar);}'),
        ('    qaOriginalHangar=(QARender)hook(0x1001014f0,(void*)qaHangar,equipment,sizeof(equipment));\n',''),
        ('    qaOriginalChoice=(QARender)hook(0x1000adc00,(void*)qaChoice,choice,sizeof(choice));',
         '    qaOriginalHangar=(QARender)hook(0x1001014f0,(void*)qaHangar,options,sizeof(options));\n    qaOriginalChoice=(QARender)hook(0x1000adc00,(void*)qaChoice,choice,sizeof(choice));'),
        ('            roles()[font->id]={float(record[9]),float(bytes[5]),record[9]>=11,\n                float(FTLNativeLargeNameInset(font->nativeSize,font->size,font->baseline,\n                    bytes[5],record[9],int8_t(record[10])))};',
         '            roles()[font->id]={float(record[9]),float(bytes[5]),record[9]>=11};'),
        ('        if(renderingNativeHangar&&role.topInset>0&&wrap==0) {\n            auto attributes=FTLAttributedParagraph((__bridge CFStringRef)string,face,rtlLocales().count(activeLocale()));\n            auto line=CTLineCreateWithAttributedString(attributes);\n            CGRect ink=CTLineGetImageBounds(line,nullptr);\n            if(ink.size.height>32) {\n                auto fitted=CTFontCreateCopyWithAttributes(face,CTFontGetSize(face)*31.9/ink.size.height,nullptr,nullptr);\n                CFRelease(face);face=fitted;\n            }\n            CFRelease(line);CFRelease(attributes);\n        }\n',''),
        ('        double widest=0,ascent=0,descent=0,inkAbove=0,inkBelow=0;',
         '        double widest=0,ascent=0,descent=0;'),
        ('            CGRect ink=CTLineGetImageBounds(line,nullptr);\n            if(!CGRectIsNull(ink)) {\n                inkAbove=std::max(inkAbove,double(CGRectGetMaxY(ink)));\n                inkBelow=std::max(inkBelow,-double(CGRectGetMinY(ink)));\n            }\n',''),
        ('        result.baseline=ascent;\n        result.inkAbove=inkAbove;result.inkBelow=inkBelow;\n',''),
        ('    auto nativeRole=roles().find(font.id);\n    if(renderingNativeHangar&&nativeRole!=roles().end()&&nativeRole->second.topInset>0)key+=":native-name-field";\n',''),
        ('    auto nativeRole=roles().find(font.id);\n    float nativeInset=!renderingNativeHangar||nativeRole==roles().end()||nativeRole->second.topInset==0?0:\n        FTLNativeNameBaseline(font.baseline,image.inkAbove,image.inkBelow)-image.baseline;\n    float top=y-4+nativeInset+rtlCaptionMetrics(font,text).second+placement.first,right=left+image.width,bottom=top+image.height;',
         '    float top=y-4+rtlCaptionMetrics(font,text).second+placement.first,right=left+image.width,bottom=top+image.height;'),
    ]
    for new_value,old_value in edits:
        assert new.count(new_value)==1,'Declared hangar-only source boundary missing or ambiguous'
        new=new.replace(new_value,old_value)
    assert new==old,'Unexplained change outside native hangar placement'
    assert SHA(after/'FTLNativeFontPlacement.hpp')=='f48ec66b7a3c249c9ea6f413a6ee1c408a530220faf836530c605aaed0a9d221'

def verify_configs(before,after,locales):
    assert locales and len(locales)==len(set(locales))
    def projected(config):
        result=copy.deepcopy(config)
        result['locales']={locale:result['locales'][locale] for locale in locales}
        return result
    assert projected(before)==projected(after),'Configuration changed for retained locale'

def verify_builds(old_path,new_path,locales):
    old=json.loads(old_path.read_bytes());new=json.loads(new_path.read_bytes())
    assert set(new['sourceHashes'])==set(old['sourceHashes'])|{'FTLNativeFontPlacement.hpp'}
    assert {key for key in old['sourceHashes'] if old['sourceHashes'][key]!=new['sourceHashes'][key]}<={'FTLMultilingual.mm','multilingual-native.json'}
    for path,record in [(old_path,old),(new_path,new)]:
        assert SHA(path.parent/'FTLMultilingual.dylib')==record['dylibSha256']
        for name,digest in record['sourceHashes'].items():assert SHA(path.parent/'source'/name)==digest
    verify_sources(old_path.parent/'source',new_path.parent/'source')
    verify_configs(json.loads((old_path.parent/'source/multilingual-native.json').read_bytes()),json.loads((new_path.parent/'source/multilingual-native.json').read_bytes()),locales)
    return True
