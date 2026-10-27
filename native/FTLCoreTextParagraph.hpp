#pragma once
#include <CoreText/CoreText.h>
#import <Foundation/Foundation.h>
#include <stdexcept>

// Force the locale direction for actual RTL content even after a Latin prefix.
// Pure Latin/Greek names and numeric controls retain their natural LTR suffixes.
inline bool FTLParagraphUsesRTL(CFStringRef text,bool rtlLocale) {
    if(!rtlLocale)return false;
    static NSRegularExpression *strong=[[NSRegularExpression alloc]
        initWithPattern:@"[\\p{Bidi_Class=R}\\p{Bidi_Class=AL}]" options:0 error:nil];
    if(!strong)throw std::runtime_error("Strong RTL Unicode property unavailable");
    return [strong firstMatchInString:(__bridge NSString*)text options:0
        range:NSMakeRange(0,CFStringGetLength(text))]!=nil;
}
inline CFAttributedStringRef FTLAttributedParagraph(CFStringRef text, CTFontRef font, bool rtl) {
    CFMutableDictionaryRef attributes=CFDictionaryCreateMutable(nullptr,0,
        &kCFTypeDictionaryKeyCallBacks,&kCFTypeDictionaryValueCallBacks);
    CFDictionarySetValue(attributes,kCTFontAttributeName,font);
    if(FTLParagraphUsesRTL(text,rtl)) {
        CTWritingDirection direction=kCTWritingDirectionRightToLeft;
        CTParagraphStyleSetting setting={kCTParagraphStyleSpecifierBaseWritingDirection,sizeof(direction),&direction};
        CTParagraphStyleRef paragraph=CTParagraphStyleCreate(&setting,1);
        CFDictionarySetValue(attributes,kCTParagraphStyleAttributeName,paragraph);
        CFRelease(paragraph);
    }
    CFAttributedStringRef result=CFAttributedStringCreate(nullptr,text,attributes);
    CFRelease(attributes);
    return result;
}
