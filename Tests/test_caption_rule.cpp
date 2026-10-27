#include "../native/FTLCaptionRule.hpp"
#include <cassert>
#include <cstdio>

int main() {
    FTLCaptionRule weapon{"Same weapon title", "", 88, false, {12}};
    assert(weapon.matches("Same weapon title", 12));
    assert(!weapon.matches("Same weapon title", 24));
    assert(!weapon.matches("Same weapon title extended", 12));
    FTLCaptionRule setting{"Autopause: ", " enabled", 360, true, {}};
    assert(setting.matches("Autopause: window enabled", 12));
    assert(!setting.matches("Autopause: window disabled", 12));
    assert(!setting.matches("Autopause: enabled", 12));
    FTLCaptionRule dynamicOnly{"", "", 138, true, {12}};
    assert(dynamicOnly.matches("الصوت Sonic 12/34", 12));
    assert(!dynamicOnly.matches("الصوت Sonic 12/34", 24));
    FTLCaptionRule scoped{"WEAPONS", "", 88, false, {24}};
    scoped.runtimeCodes={"bg-vnrevival"};
    assert(scoped.matches("WEAPONS",24,"bg-vnrevival"));
    assert(!scoped.matches("WEAPONS",24,"sr-vnrevival"));
    assert(!scoped.matches("WEAPONS",12,"bg-vnrevival"));
    assert(weapon.matches("Same weapon title",12,"bg-vnrevival"));
    std::puts("PASS: exact captions, assembled states and shared weapon/title roles stay distinct.");
}
