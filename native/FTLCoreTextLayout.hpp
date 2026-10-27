#pragma once
#include <CoreText/CoreText.h>
#include <algorithm>

inline double FTLParagraphWidth(double natural, int wrap, double captionBudget, bool rtl) {
    // Native measure() returns actual ink advance, not its wrapping ceiling.
    // FTL also passes9999/1000 for effectively unbounded measurement. Expanding
    // an RTL bitmap/advance to that ceiling moves controls offscreen and poisons
    // tooltip sizing. Align short lines to the longest actual line instead.
    (void)wrap;(void)captionBudget;(void)rtl;
    return natural;
}

inline double FTLLineOffset(CTLineRef line, double containerWidth, bool rtl) {
    return rtl ? CTLineGetPenOffsetForFlush(line, 1, containerWidth) : 0;
}
