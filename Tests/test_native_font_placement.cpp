#include "../native/FTLNativeFontPlacement.hpp"
#include <cassert>
#include <cmath>
#include <cstdio>

int main() {
    assert(FTLButtonCaptionShift(10,40,30,50)==-10);
    assert(FTLButtonCaptionShift(10,40,20,40)==0);
    // The same correction translates both lines, retaining native line spacing.
    assert(FTLButtonCaptionShift(100,80,125,175)==-10);
    assert(FTLButtonCaptionShift(10,0,30,50)==0);
    assert(FTLButtonCaptionShift(10,40,30,30)==0);
    // Actual c&cnew bitmap/header and native font_data values. Native print
    // starts at y7, adds baseline36 and subtracts A bearing7 *57/19.
    auto inset=FTLNativeLargeNameInset(36,57,36,19,7,7);
    assert(inset==15);
    assert(7+inset==7+36-7*57.0/19);
    assert(FTLNativeLargeNameInset(24,38,24,19,7,7)==0);
    assert(FTLNativeLargeNameInset(36,36,27,12,8,7)==0);
    assert(FTLNativeLargeNameInset(36,57,36,19,11,11)==0);
    assert(FTLNativeLargeNameInset(36,57,36,19,7,6)==0);
    assert(FTLNativeNameBaseline(36,21,0)==36);
    assert(FTLNativeNameBaseline(36,31,0)==40); // Tall marks remain below upper border.
    assert(FTLNativeNameBaseline(36,21,6)==35); // Tail retains bottom clearance.
    std::puts("PASS: native large-name bearing yields15px inset; neighboring font roles unchanged.");
}
