#include "../native/FTLLocaleGrid.hpp"
#include <cassert>
#include <iostream>
#include <set>

int main() {
    for(int count=17;count<=32;count++) {
        std::set<std::pair<int,int>> positions;
        for(int i=0;i<count;i++) {
            auto p=FTLLocaleGridPosition(i,count);
            assert(p.x>=0 && p.y>=0 && p.x+256<=1280 && p.y+26<=720);
            assert(p.column>=0 && p.column<2 && p.row<p.rowsInColumn);
            assert(positions.emplace(p.x,p.y).second);
        }
    }
    for(int count : {0,16,33}) {
        bool rejected=false;
        try { FTLLocaleGridPosition(0,count); } catch(const std::invalid_argument&) { rejected=true; }
        assert(rejected);
    }
    std::cout << "PASS: every supported 17-32 entry layout stays in the 1280x720 viewport; original small lists are excluded.\n";
}
