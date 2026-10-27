#include "../native/FTLProfileRouting.hpp"
#include <cassert>
#include <iostream>

int main() {
    const std::string original="/owner/FasterThanLight",isolated="/qa/FasterThanLight";
    assert(FTLRouteProfilePath(original,original,isolated)==isolated);
    assert(FTLRouteProfilePath(original+"/continue.sav",original,isolated)==isolated+"/continue.sav");
    assert(FTLRouteProfilePath(original+"/settings.ini",original+"/",isolated+"/")==isolated+"/settings.ini");
    assert(FTLRouteProfilePath(original+"Other/continue.sav",original,isolated)==original+"Other/continue.sav");
    assert(FTLRouteProfilePath(isolated+"/continue.sav",original,isolated)==isolated+"/continue.sav");
    assert(FTLRouteProfilePath("/assets/ftl.dat",original,isolated)=="/assets/ftl.dat");
    assert(FTLRouteProfilePath(isolated+"/continue.sav",isolated,original)==original+"/continue.sav");
    char tiny[2];errno=0;
    assert(FTLRouteProfilePathBuffer((original+"/continue.sav").c_str(),original.c_str(),isolated.c_str(),tiny,sizeof(tiny))==nullptr);
    assert(errno==ENAMETOOLONG);
    std::cout << "PASS: exact profile routing, sibling rejection and both directions preserve unrelated paths.\n";
}
