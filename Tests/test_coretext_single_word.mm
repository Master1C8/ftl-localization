#import <Foundation/Foundation.h>
#include <CoreText/CoreText.h>
#include <cassert>
#include <cstdio>
#include "../native/FTLCoreTextWrap.hpp"
#include "../native/FTLCoreTextParagraph.hpp"
int main(){@autoreleasepool {
    NSString *name=@"Артемида";
    auto originalFont=FTLCreateFittedFont(CFSTR("Helvetica-Bold"),9,(__bridge CFStringRef)name,88);
    assert(FTLTextAdvance(originalFont,(__bridge CFStringRef)name)>55);
    assert(FTLFitAlphabeticCaptionWord(originalFont,(__bridge CFStringRef)name,55,false)==originalFont);
    auto fitted=FTLFitAlphabeticCaptionWord(originalFont,(__bridge CFStringRef)name,55,true);
    assert(FTLTextAdvance(fitted,(__bridge CFStringRef)name)<55);
    auto one=FTLAttributedParagraph((__bridge CFStringRef)name,fitted,false);
    auto oneSetter=CTTypesetterCreateWithAttributedString(one);
    assert(CTTypesetterSuggestLineBreak(oneSetter,0,55)==name.length);
    assert(FTLFitAlphabeticCaptionWord(fitted,CFSTR("two words"),55,true)==fitted);
    assert(FTLFitAlphabeticCaptionWord(fitted,CFSTR("阿爾忒彌斯"),55,true)==fitted);
    CFRelease(oneSetter);CFRelease(one);CFRelease(fitted);
    std::puts("PASS: complete alphabetic caption fits native55px; disabled, multiword and CJK paths unchanged.");
}}
