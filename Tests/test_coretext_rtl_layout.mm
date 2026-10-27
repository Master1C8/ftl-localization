#import <Foundation/Foundation.h>
#include "../native/FTLCoreTextLayout.hpp"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <vector>

int main() {
    @autoreleasepool {
        for(NSString *text in @[@"الصوت Sonic 12/34",@"صدا Sonic 12/34",@"צליל Sonic 12/34"]) {
            CTFontRef font=CTFontCreateWithName(CFSTR("Helvetica"),14,nullptr);
            auto attributed=[[NSAttributedString alloc] initWithString:text attributes:@{(__bridge NSString*)kCTFontAttributeName:(__bridge id)font}];
            CTLineRef line=CTLineCreateWithAttributedString((__bridge CFAttributedStringRef)attributed);
            double advance=CTLineGetTypographicBounds(line,nullptr,nullptr,nullptr);
            double container=FTLParagraphWidth(advance,300,0,true);
            assert(container==advance);
            assert(FTLLineOffset(line,container,false)==0);
            assert(std::abs(FTLLineOffset(line,300,true)+advance-300)<1);
            assert(FTLLineOffset(line,300,true)>100);
            assert(FTLParagraphWidth(advance,400,360,true)==advance);
            assert(FTLParagraphWidth(advance,400,360,false)==advance);
            assert(FTLParagraphWidth(advance,0,244,true)==advance); // centered picker stays natural
            assert(FTLParagraphWidth(advance,9999,0,true)==advance); // native unbounded ceiling
            assert(FTLParagraphWidth(advance,1000,360,true)==advance); // caption budget isn't ink width
            NSRange latin=[text rangeOfString:@"Sonic"];
            auto runs=CTLineGetGlyphRuns(line);bool checkedLatin=false;
            for(CFIndex i=0;i<CFArrayGetCount(runs);++i) {
                auto run=(CTRunRef)CFArrayGetValueAtIndex(runs,i);
                std::vector<CFIndex> indices(CTRunGetGlyphCount(run));
                CTRunGetStringIndices(run,CFRangeMake(0,0),indices.data());
                std::vector<CFIndex> selected;
                for(auto index:indices)if(index>=latin.location&&index<NSMaxRange(latin))selected.push_back(index);
                if(!selected.empty()) {
                    assert(!(CTRunGetStatus(run)&kCTRunStatusRightToLeft));
                    assert(std::is_sorted(selected.begin(),selected.end()));checkedLatin=true;
                }
            }
            assert(checkedLatin);CFRelease(line);[attributed release];CFRelease(font);
        }
    }
    std::puts("PASS: RTL lines right-align within actual paragraph advance, preserve native natural width under9999/1000 ceilings, and keep Sonic LTR.");
}
