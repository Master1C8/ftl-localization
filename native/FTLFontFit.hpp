#pragma once
#include <stdexcept>

// Keep a verified feasible size across discontinuous line-wrap transitions.
// This bounded search does not claim a global optimum for arbitrary hinting.
template<class Fits> double FTLFitFontSizeByBisection(double ceiling,Fits fits) {
    if(fits(ceiling))return ceiling;
    double low=0,high=ceiling;
    for(int i=0;i<18;++i){double middle=(low+high)/2;if(fits(middle))low=middle;else high=middle;}
    if(low<=0||!fits(low))throw std::runtime_error("No feasible caption font size");
    return low;
}
