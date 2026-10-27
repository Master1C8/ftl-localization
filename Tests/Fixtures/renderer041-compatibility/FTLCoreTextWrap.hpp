#pragma once
#import <Foundation/Foundation.h>
#include <CoreText/CoreText.h>
#include "FTLCoreTextFit.hpp"

// Keep an isolated Roman equipment tier with its preceding word in a narrow
// RTL HUD caption. Text, glyphs and the original native wrapping width stay
// intact; only the earlier legal word boundary changes.
inline CFIndex FTLKeepRomanTierWithWord(CFStringRef text, CTTypesetterRef setter,
    CFIndex position, CFIndex take, CFIndex paragraphEnd, double width, bool enabled) {
    if(!enabled)return take;
    NSString *value=(__bridge NSString*)text;
    NSRange range=NSMakeRange(position,paragraphEnd-position);
    static NSRegularExpression *suffix=[[NSRegularExpression alloc]
        initWithPattern:@"[ \\t]+[IVXLCDM]+$" options:0 error:nil];
    NSTextCheckingResult *match=[suffix firstMatchInString:value options:0 range:range];
    if(!match)return take;
    NSUInteger roman=match.range.location;
    NSCharacterSet *spaces=[NSCharacterSet whitespaceCharacterSet];
    while(roman<NSUInteger(paragraphEnd)&&[spaces characterIsMember:[value characterAtIndex:roman]])++roman;
    CFIndex boundary=position+take;
    if(boundary<CFIndex(match.range.location)||boundary>CFIndex(roman))return take;
    NSUInteger word=match.range.location;
    while(word>NSUInteger(position)&&[spaces characterIsMember:[value characterAtIndex:word-1]])--word;
    while(word>NSUInteger(position)&&![spaces characterIsMember:[value characterAtIndex:word-1]])--word;
    if(word<=NSUInteger(position))return take;
    CTLineRef group=CTTypesetterCreateLine(setter,CFRangeMake(word,paragraphEnd-word));
    double advance=CTLineGetTypographicBounds(group,nullptr,nullptr,nullptr);
    CFRelease(group);
    return advance<=width ? CFIndex(word)-position : take;
}

// A narrow alphabetic caption must not leave its last letter on a second
// line. Consume the owned face only when fitting this single complete word.
inline CTFontRef FTLFitAlphabeticCaptionWord(CTFontRef font,CFStringRef text,double width,bool enabled) {
    if(!enabled)return font;
    NSString *value=(__bridge NSString*)text;
    static NSRegularExpression *word=[[NSRegularExpression alloc]
        initWithPattern:@"^[\\p{Latin}\\p{Cyrillic}\\p{Greek}\\p{M}]+$" options:0 error:nil];
    if(![word firstMatchInString:value options:0 range:NSMakeRange(0,value.length)])return font;
    double advance=FTLTextAdvance(font,text);
    if(advance<=width)return font;
    CTFontRef fitted=CTFontCreateCopyWithAttributes(font,CTFontGetSize(font)*(width-.5)/advance,nullptr,nullptr);
    CFRelease(font);
    return fitted;
}
