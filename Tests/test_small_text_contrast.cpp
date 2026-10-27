#include "../native/FTLTextContrast.hpp"
#include <cassert>
#include <cmath>
#include <cstdio>
int main(){
    std::array<float,4> faint{.2f,.2f,.2f,.4f};
    auto visible=FTLReadableSmallTextColor(faint,.55f,true);
    assert(std::abs(visible[0]-.55f)<.0001f&&visible[3]==faint[3]);
    for(auto color:{std::array<float,4>{.8f,.8f,.8f,1},
                    std::array<float,4>{.8f,.05f,.05f,1},
                    std::array<float,4>{0,0,0,1},
                    std::array<float,4>{.2f,.2f,.2f,0}})
        assert(FTLReadableSmallTextColor(color,.55f,true)==color);
    assert(FTLReadableSmallTextColor(faint,.55f,false)==faint);
    assert(FTLReadableSmallTextColor(faint,0,true)==faint);
    auto red=FTLReadableSmallTextColor({.3f,.05f,.05f,.7f},.55f,true);
    assert(std::abs(red[0]/red[1]-6)<.0001f&&red[3]==.7f);
    auto cyan=FTLReadableSmallTextColor({.098f,.192f,.2f,1},.75f,true);
    assert(std::abs(cyan[0]/cyan[2]-.49f)<.0001f&&std::abs(cyan[2]-.75f)<.0001f);
    std::puts("PASS: faint small text brightens without changing hue/alpha; bright, black, hidden and ordinary-role inputs stay exact. Native readability is separate.");
}
