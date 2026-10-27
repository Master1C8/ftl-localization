#pragma once
#include <CoreText/CoreText.h>

inline double FTLTextAdvance(CTFontRef font, CFStringRef text) {
    const void *keys[] = {kCTFontAttributeName};
    const void *values[] = {font};
    CFDictionaryRef attributes = CFDictionaryCreate(kCFAllocatorDefault, keys, values, 1,
        &kCFTypeDictionaryKeyCallBacks, &kCFTypeDictionaryValueCallBacks);
    CFAttributedStringRef attributed = CFAttributedStringCreate(kCFAllocatorDefault, text, attributes);
    CTLineRef line = CTLineCreateWithAttributedString(attributed);
    double advance = CTLineGetTypographicBounds(line, nullptr, nullptr, nullptr);
    CFRelease(line); CFRelease(attributed); CFRelease(attributes);
    return advance;
}

// Fit the whole logical string, retaining every character and its shaping.
// Both measurement and drawing use this same retained font instance.
inline CTFontRef FTLCreateFittedFont(CFStringRef family, double cap, CFStringRef text, double budget) {
    CTFontRef unit = CTFontCreateWithName(family, 1, nullptr);
    double points = cap / CTFontGetCapHeight(unit);
    CTFontRef face = CTFontCreateCopyWithAttributes(unit, points, nullptr, nullptr);
    if (budget > 0) {
        double width = FTLTextAdvance(face, text);
        if (width > budget) {
            CFRelease(face);
            face = CTFontCreateCopyWithAttributes(unit, points * budget / width, nullptr, nullptr);
        }
    }
    CFRelease(unit);
    return face;
}
