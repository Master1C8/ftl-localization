// Exercise the actual CoreText zero-range boundary and production wrapper.
#include "../native/FTLCoreTextLine.hpp"
#include <cassert>
#include <cstdio>

int main() {
    CFAttributedStringRef string = CFAttributedStringCreate(kCFAllocatorDefault, CFSTR("one\n\ntwo"), nullptr);
    CTTypesetterRef setter = CTTypesetterCreateWithAttributedString(string);
    CTLineRef first = FTLCreateTextLine(setter, 0, 3);
    CTLineRef blank = FTLCreateTextLine(setter, 4, 0);
    CTLineRef last = FTLCreateTextLine(setter, 5, 3);
    CTLineRef oldBehavior = CTTypesetterCreateLine(setter, CFRangeMake(4, 0));
    assert(CTLineGetGlyphCount(first) == 3);
    assert(CTLineGetGlyphCount(blank) == 0);
    assert(CTLineGetGlyphCount(last) == 3);
    assert(CTLineGetGlyphCount(oldBehavior) > 0); // intended negative boundary
    CFRelease(oldBehavior); CFRelease(first); CFRelease(blank); CFRelease(last);
    CFRelease(setter); CFRelease(string);
    std::puts("Real CoreText: nonempty positive controls and empty-line regression passed.");
}
