#pragma once
#include <algorithm>

// Center the complete caption ink block, including multiple native print calls,
// inside the actual TextButton rectangle. Never center individual glyphs.
inline double FTLButtonCaptionShift(double buttonY,double buttonHeight,
                                    double inkTop,double inkBottom) {
    if(buttonHeight<=0 || inkBottom<=inkTop)return 0;
    return buttonY+buttonHeight/2-(inkTop+inkBottom)/2;
}

// The large c&cnew name role has native blank space above its capitals.
// freetype::print adds font.baseline; SIL subtracts the bitmap glyph bearing
// scaled by font.size / bitmapHeight. Preserve that actual native top inset
// when replacing its bitmap with a top-aligned CoreText block. Other font
// roles retain their independently reviewed placement.
inline double FTLNativeLargeNameInset(double nativeSize, double size,
                                     double baseline, double bitmapHeight,
                                     double capitalHeight, double capitalBearing) {
    if(nativeSize!=36 || bitmapHeight!=19 || capitalHeight!=7 || capitalBearing!=7)
        return 0;
    return std::max(0.0,baseline-capitalBearing*size/bitmapHeight);
}

// Supported native name field: print anchor y7, border interior y14..50.
// Preserve two pixels of clearance. Prefer the native baseline; actual script
// ink may require a bounded shift (Thai marks above, Cyrillic tails below).
inline double FTLNativeNameBaseline(double nativeBaseline,double inkAbove,double inkBelow) {
    double low=9+inkAbove,high=41-inkBelow;
    if(low>high)return (low+high)/2; // Caller fits ink height to32px first.
    return std::max(low,std::min(nativeBaseline,high));
}
