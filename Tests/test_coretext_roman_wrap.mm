#import <Foundation/Foundation.h>
#include <CoreText/CoreText.h>
#include <cassert>
#include <cstdio>
#include "../native/FTLCoreTextWrap.hpp"
#include "../native/FTLCoreTextParagraph.hpp"
#include "../native/FTLCoreTextFit.hpp"

int main(){@autoreleasepool {
    NSString *value=@"לייזר מטח II";
    // Native height fitting selects this cap: the smaller face changes the
    // legal break and previously orphaned II after both Hebrew words.
    auto font=FTLCreateFittedFont(CFSTR("Helvetica-Bold"),8.41941,(__bridge CFStringRef)value,88);
    auto attributed=FTLAttributedParagraph((__bridge CFStringRef)value,font,true);
    auto setter=CTTypesetterCreateWithAttributedString(attributed);
    auto original=CTTypesetterSuggestLineBreak(setter,0,55);
    auto selected=FTLKeepRomanTierWithWord((__bridge CFStringRef)value,setter,0,original,value.length,55,true);
    std::fprintf(stderr,"native regression breaks: original=%ld selected=%ld\n",long(original),long(selected));
    assert(original==10&&selected==6);
    assert([[value substringFromIndex:selected] isEqualToString:@"מטח II"]);
    auto group=CTTypesetterCreateLine(setter,CFRangeMake(selected,value.length-selected));
    assert(CTLineGetTypographicBounds(group,nullptr,nullptr,nullptr)<=55);
    assert(FTLKeepRomanTierWithWord((__bridge CFStringRef)value,setter,0,original,value.length,55,false)==original);
    assert(FTLKeepRomanTierWithWord((__bridge CFStringRef)value,setter,selected,value.length-selected,value.length,55,true)==value.length-selected);
    // A group wider than the actual field cannot move the break backward.
    assert(FTLKeepRomanTierWithWord((__bridge CFStringRef)value,setter,0,original,value.length,5,true)==original);
    assert(FTLKeepRomanTierWithWord((__bridge CFStringRef)value,setter,0,4,value.length,55,true)==4);
    CFRelease(group);CFRelease(setter);CFRelease(attributed);CFRelease(font);
    std::puts("PASS: actual RTL CoreText orphan tier grouped at a legal fitting word boundary; text and disabled path exact.");
}}
