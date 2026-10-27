#pragma once
#include <algorithm>
#include <array>

// Preserve alpha and hue by scaling RGB together. Black labels, already bright
// colors and ordinary roles retain their exact input values.
inline std::array<float,4> FTLReadableSmallTextColor(std::array<float,4> value,float floor,bool small) {
    float low=std::min({value[0],value[1],value[2]});
    float high=std::max({value[0],value[1],value[2]});
    if(!small||value[3]<=0||high<0.08f||high>=floor)return value;
    float scale=floor/high;
    for(int i=0;i<3;++i)value[i]*=scale;
    return value;
}
