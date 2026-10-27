#pragma once
#include <CoreText/CoreText.h>

// CoreText treats a zero-length typesetter range as the entire remaining
// paragraph. A blank game line must instead contain no glyphs. Preserve its
// separate layout slot while retaining CoreText ownership conventions.
inline CTLineRef FTLCreateTextLine(CTTypesetterRef setter, CFIndex position, CFIndex count) {
    if (count > 0) return CTTypesetterCreateLine(setter, CFRangeMake(position, count));
    CFAttributedStringRef empty = CFAttributedStringCreate(kCFAllocatorDefault, CFSTR(""), nullptr);
    CTLineRef line = CTLineCreateWithAttributedString(empty);
    CFRelease(empty);
    return line;
}
