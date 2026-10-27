#import <Foundation/Foundation.h>
#include <CoreText/CoreText.h>
#include "../native/FTLCoreTextFit.hpp"
#include "../native/FTLCoreTextParagraph.hpp"
#include "../native/FTLNativeFontPlacement.hpp"
#include <cassert>
#include <cstdio>
int main(int argc,char**argv){@autoreleasepool {
    assert(argc==2);
    NSData*data=[NSData dataWithContentsOfFile:[NSString stringWithUTF8String:argv[1]]];
    NSDictionary*fixture=[NSJSONSerialization JSONObjectWithData:data options:0 error:nil];
    NSDictionary*names=fixture[@"names"];assert(names.count==21);
    int oldCollisions=0,adjusted=0;
    for(NSString*locale in names){
        NSDictionary*row=names[locale];NSString*text=row[@"text"];
        auto font=FTLCreateFittedFont((__bridge CFStringRef)row[@"font"],21,(__bridge CFStringRef)text,0);
        auto attrs=FTLAttributedParagraph((__bridge CFStringRef)text,font,[row[@"rtl"] boolValue]);
        auto line=CTLineCreateWithAttributedString(attrs);
        double ascent,descent,leading;CTLineGetTypographicBounds(line,&ascent,&descent,&leading);
        CGRect ink=CTLineGetImageBounds(line,nullptr);
        double above=std::max(0.0,double(CGRectGetMaxY(ink))),below=std::max(0.0,-double(CGRectGetMinY(ink)));
        assert(above+below<=32); // These actual21 names do not need font shrink.
        double nativeBaseline=FTLNativeNameBaseline(36,above,below);
        double top=7+nativeBaseline-above,bottom=7+nativeBaseline+below;
        assert(top>=16-0.001 && bottom<=48+0.001);
        if(nativeBaseline!=36)++adjusted;
        if(7+15+ascent+below>48 || 7+15+ascent-above<16)++oldCollisions;
        std::printf("%s top=%.3f bottom=%.3f nativeBaseline=%.3f\n",locale.UTF8String,top,bottom,nativeBaseline);
        CFRelease(line);CFRelease(attrs);CFRelease(font);
    }
    assert(oldCollisions>0 && adjusted>0);
    std::printf("PASS:21 actual names, native baseline with script ink clearance; prior15px offset reproduces%d unsafe cases. Font metrics only, no native pixel acceptance.\n",oldCollisions);
}}
