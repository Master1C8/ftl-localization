#import <Foundation/Foundation.h>
#include "../native/FTLCoreTextFit.hpp"
#include "../native/FTLFontFit.hpp"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>

double height(CFStringRef text,double cap,double wrap,double nativeHeight,double ceiling) {
    auto font=FTLCreateFittedFont(CFSTR("Helvetica-Bold"),cap,text,0);
    const void *keys[]={kCTFontAttributeName};const void *values[]={font};
    auto attrs=CFDictionaryCreate(nullptr,keys,values,1,&kCFTypeDictionaryKeyCallBacks,&kCFTypeDictionaryValueCallBacks);
    auto attributed=CFAttributedStringCreate(nullptr,text,attrs);
    auto setter=CTTypesetterCreateWithAttributedString(attributed);
    CFIndex position=0,length=CFStringGetLength(text);int lines=0;double ascent=0,descent=0;
    while(position<length) {
        CFIndex count=CTTypesetterSuggestLineBreak(setter,position,wrap);assert(count>0);
        auto line=CTTypesetterCreateLine(setter,CFRangeMake(position,count));
        double a,d;CTLineGetTypographicBounds(line,&a,&d,nullptr);
        ascent=std::max(ascent,a);descent=std::max(descent,d);position+=count;++lines;CFRelease(line);
    }
    double result=lines*std::max(nativeHeight*cap/ceiling,std::ceil(ascent+descent+1));
    CFRelease(setter);CFRelease(attributed);CFRelease(attrs);CFRelease(font);return result;
}
int main(){@autoreleasepool{
    auto artemis=CFSTR("아르테미스");
    assert(height(artemis,10,55,15,10)>30);
    auto fits=[&](double cap){return height(artemis,cap,55,15,10)<=30;};
    double selected=FTLFitFontSizeByBisection(10,fits);
    assert(fits(selected)&&selected>8.8&&selected<10);
    double ratio=10*30/height(artemis,10,55,15,10);
    assert(ratio<selected-.5); // the old proportional step over-shrank after a wrap transition
    auto burst=CFSTR("점사 레이저 II");
    double burstCap=FTLFitFontSizeByBisection(10,[&](double cap){return height(burst,cap,55,15,10)<=30;});
    assert(height(burst,burstCap,55,15,10)<=30);
    auto close=CFSTR("बंद करें");
    double closeCap=FTLFitFontSizeByBisection(24,[&](double cap){return height(close,cap,360,32,24)<=32;});
    assert(height(close,closeCap,360,32,24)<=32&&closeCap>12);
    double unchanged=FTLFitFontSizeByBisection(8,[&](double cap){return height(artemis,cap,55,15,10)<=30;});
    assert(unchanged==8);
    std::printf("PASS: actual CoreText Korean wrap transition fits at cap%g (proportional%g); burst%g, Hindi close%g. Complete strings retained. Native GL/container verification remains separate.\n",selected,ratio,burstCap,closeCap);
}}
