#include "../native/FTLQAInput.hpp"
#include <cassert>
#include <cstdio>
int main() {
    assert(FTLQAInputAllowed("menu","click",1105,538));
    assert(FTLQAInputAllowed("menu","click",1078,365));
    assert(FTLQAInputAllowed("hangar","click",1160,52));
    assert(FTLQAInputAllowed("hangar","hover",494,548));
    for(int x:{420,315,525,210,630,735})assert(FTLQAInputAllowed("equipment","hover",x,190));
    assert(FTLQAInputAllowed("settings","escape",0,0));
    assert(FTLQAInputAllowed("event","1",0,0));
    assert(FTLQAInputAllowed("gameplay","i",0,0));
    assert(FTLQAInputAllowed("gameplay","space",0,0));
    assert(!FTLQAInputAllowed("equipment","space",0,0));
    assert(!FTLQAInputAllowed("event","space",0,0));
    // Matching positive controls above satisfy unrelated guards. Change only
    // scene, position or action to reject dangerous/unknown navigation.
    assert(!FTLQAInputAllowed("equipment","click",1105,538));
    assert(!FTLQAInputAllowed("menu","click",1106,538));
    assert(!FTLQAInputAllowed("menu","hover",1105,538));
    assert(!FTLQAInputAllowed("hangar","click",494,548));
    assert(!FTLQAInputAllowed("equipment","click",420,190));
    assert(!FTLQAInputAllowed("event","i",0,0));
    assert(!FTLQAInputAllowed("gameplay","1",0,0));
    for(const char *action:{"quit","save","load","type","space","o"})
        assert(!FTLQAInputAllowed("menu",action,0,0));
    puts("PASS: finite native QA input route; native delivery/rendering remain runtime checks.");
}
